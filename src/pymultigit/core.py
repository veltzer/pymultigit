"""
core.py
"""

import glob
import os
import os.path
import subprocess
import sys
from typing import TYPE_CHECKING

import git

from pymultigit.configs import ConfigDebug, ConfigGrep, ConfigMain, ConfigOutput, ConfigPull
from pymultigit.utils.subprocess import check_call_ve

if TYPE_CHECKING:
    from collections.abc import Callable, Generator

DISABLE = ".build.disable"


def projects() -> Generator[str]:
    """
    the method yields all project folders [project_dir]
    """
    if ConfigMain.use_glob:
        if os.path.isdir(".git"):
            repos_list = [os.getcwd()]
        else:
            repos_list = [os.path.dirname(x) for x in glob.glob("*/.git")]
            if not repos_list:
                repos_list = [os.path.dirname(x) for x in glob.glob("*/**/.git")]
    else:
        repos_list = ConfigMain.folders
    if ConfigMain.sort:
        repos_list.sort()
    yield from repos_list


def run(args: list[str], *, do_exit: bool = True) -> tuple[str, str, int]:
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
        (res_out_b, res_err_b) = p.communicate()
        res_out = res_out_b.decode()
        res_err = res_err_b.decode()
        if p.returncode:
            print(f"errors while running [{args}]...")
            print(res_out, end="", file=sys.stderr)
            print(res_err, end="", file=sys.stderr)
            if do_exit:
                sys.exit(p.returncode)
    return res_out, res_err, p.returncode


def do_count(
    fnc: Callable[[git.Repo], bool],
    attr_name: str,
    not_attr_name: str,
    attr_plural: str,
    *,
    print_attr: bool,
    print_not_attr: bool,
) -> None:
    count = 0
    count_attr = 0
    for project_dir in projects():
        count += 1
        repo = git.Repo(project_dir)
        attr = fnc(repo)
        if attr:
            count_attr += 1
        if attr:
            if print_attr:
                if ConfigOutput.terse:
                    print(project_dir)
                else:
                    print(f"project [{project_dir}] {attr_name}")
        elif print_not_attr:
            if ConfigOutput.terse:
                print(project_dir)
            else:
                print(f"project [{project_dir}] {not_attr_name}")
    if ConfigOutput.stats:
        print(f"scanned [{count}] projects")
        print(f"[{count_attr}] projects {attr_plural}")


def do_for_all_projects(fnc: Callable[[], object]) -> None:
    orig_dir = os.getcwd()
    for project_dir in projects():
        if ConfigOutput.output:
            print(f"[{project_dir}]...")
        os.chdir(project_dir)
        try:
            fnc()
        except Exception:
            if ConfigMain.stop:
                raise
        os.chdir(orig_dir)


def is_git_folder(directory: str) -> bool:
    return os.path.isdir(directory) and os.path.isdir(os.path.join(directory, ".git"))


def print_projects_that_return_data(fnc: Callable[[], object]) -> None:
    """
    In this function we are sure that the directories we get a real git folders
    since we get them from the `projects` function. There is no need to check this.
    """
    orig_dir = os.getcwd()
    have_projects = False
    for project_dir in projects():
        have_projects = True
        os.chdir(project_dir)
        data = fnc()
        if data is not None:
            if ConfigOutput.terse:
                print(project_dir)
            else:
                print(f"project [{project_dir}]...")
                print(data, end="")
        os.chdir(orig_dir)
    if ConfigMain.print_no_projects and not have_projects:
        print("no projects found")


def is_dirty(repo: git.Repo) -> bool:
    return repo.is_dirty()


def has_untracked_files(repo: git.Repo) -> bool:
    return len(repo.untracked_files) > 0


def non_synchronized_with_upstream(_repo: git.Repo) -> bool:
    return False


def disable() -> bool:
    if os.path.isfile(DISABLE):
        if ConfigOutput.print_not:
            print(f"build is disabled with file [{DISABLE}]")
        return True
    return False


def do_build_bootstrap() -> None:
    if disable():
        return
    if not os.path.isfile("bootstrap"):
        if ConfigOutput.print_not:
            print("not a boostrap folder (bootstrap not there)")
        return
    subprocess.check_call(["./bootstrap"])


def do_build_venv_make() -> None:
    if disable():
        return
    if not os.path.isfile("Makefile") or not os.path.isdir(".venv/default"):
        if ConfigOutput.print_not:
            print("not a make venv folder (either Makefile or .venv/default is not there)")
        return
    check_call_ve(
        [
            "make",
        ]
    )


def do_build_make() -> None:
    if disable():
        return
    if not os.path.isfile("Makefile"):
        if ConfigOutput.print_not:
            print("not a make folder (Makefile not there)")
        return
    subprocess.check_call(["make"])


def do_pull() -> None:
    args = ["git", "pull"]
    if ConfigDebug.git_verbose:
        args.append("--verbose")
    if ConfigPull.pull_quiet:
        args.append("--quiet")
    subprocess.check_call(args, stdout=subprocess.DEVNULL)


def do_check_workflow_exists_for_makefile() -> bool:
    return os.path.isfile("Makefile") and os.path.isfile(".github/workflows/build.yml")


def do_grep() -> None:
    project_dir = os.path.basename(os.getcwd())
    args = ["git", "grep"]
    if ConfigDebug.git_verbose:
        args.append("--verbose")
    if ConfigDebug.git_quiet:
        args.append("--quiet")
    args.append(ConfigGrep.regexp)
    if ConfigGrep.files is not None:
        args.extend(["--", ConfigGrep.files])
    with subprocess.Popen(
        args,
        shell=False,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    ) as pipe:
        assert pipe.stdout is not None  # stdout=PIPE above
        for line in pipe.stdout:
            try:
                print(f"{project_dir}/{line.decode()}", end="")
            except UnicodeDecodeError:
                print(f"{project_dir}/-- line cant be decoded --", end="")
        if pipe.returncode:
            raise subprocess.CalledProcessError(
                returncode=pipe.returncode,
                cmd=" ".join(args),
            )


def do_branch_local() -> None:
    args = ["git", "branch", "--show-current"]
    if ConfigDebug.git_verbose:
        args.append("--verbose")
    if ConfigDebug.git_quiet:
        args.append("--quiet")
    subprocess.check_call(args)


def do_branch_remote() -> None:
    args = ["git", "branch", "--remotes", "--show-current"]
    if ConfigDebug.git_verbose:
        args.append("--verbose")
    if ConfigDebug.git_quiet:
        args.append("--quiet")
    subprocess.check_call(args)


def do_branch_github() -> str:
    """
    https://stackoverflow.com/questions/28666357/git-how-to-get-default-branch
    """
    args = [
        "gh",
        "repo",
        "view",
        "--json",
        "defaultBranchRef",
        "--jq",
        ".defaultBranchRef.name",
    ]
    return subprocess.check_output(args).decode().strip()


def do_clean() -> int:
    args = ["git", "clean", "-qffxd"]
    return subprocess.check_call(args)


def do_diff() -> int:
    args = ["git", "diff"]
    return subprocess.check_call(args)


def do_status() -> str | None:
    (res_out, res_err, _) = run(
        [
            "git",
            "status",
            # porcelain is guaranteed to have parsable output and not
            # change across git versions
            "--porcelain",
            # when using --porcelain branch information is not shown,
            # this flag makes it not so, the problem with it is that
            # it produces output which should be parsed and that is
            # why we do not used it and use the "git rev-list" that follows...
            # "--branch"
            # "--short",
        ]
    )
    if res_out != "" or res_err != "":
        return res_out + res_err
    (res_out, res_err, _) = run(
        [
            "git",
            "rev-list",
            "--left-only",
            "--count",
            "@...@{upstream}",
        ]
    )
    if res_out != "0\n" or res_err != "":
        return res_out + res_err
    return None


def do_dirty() -> str | None:
    args = ["git", "status", "--porcelain"]
    if ConfigDebug.git_verbose:
        args.append("--verbose")
    if ConfigDebug.git_quiet:
        args.append("--quiet")
    output = subprocess.check_output(args, stderr=subprocess.DEVNULL).decode()
    if output != "":
        return output
    return None
