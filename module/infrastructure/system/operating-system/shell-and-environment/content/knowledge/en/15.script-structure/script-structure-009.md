# Managing a Script's Working Directory

> **Chapter:** Script Structure
>
> **Module:** `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` — Mastering the command-line environment via shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes. Practicing scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, easily verifiable automation.

A script succeeds when run from the project directory, yet fails when invoked from your home directory, CI, or a scheduler. `cat data/events.log` suddenly fails to find the file; `> report.txt` writes results into an unexpected folder. Such incidents usually come from confusing the **current working directory** (CWD) with the **script directory** or the **project root**.

In a shell, a relative path is not automatically calculated from the `.sh` file's location. It is resolved relative to the **CWD of the process using the path**. Consequently, a reliable script must define an explicit path policy, check `cd` failures, limit the scope of directory changes, and account for differences among POSIX `sh`, Bash, PowerShell, and CMD.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish CWD, script directory, project root, data directory, and HOME.
2. Explain how absolute paths, relative paths, `.`, and `..` behave.
3. Use `pwd`, `pwd -P`, `$PWD`, `cd`, `$OLDPWD`, and `CDPATH`.
4. Check `cd` exit codes and avoid reading, writing, or deleting files in the wrong directory.
5. Use a subshell `(...)` to run tasks in another directory without altering the caller's CWD.
6. Understand the roles and limits of `$0`, `dirname`, `${BASH_SOURCE[0]}`, PATH, and symlinks.
7. Distinguish **executing a script** from **sourcing a script** and its consequences for CWD.
8. Write scripts accepting an explicit project root and using absolute paths for data.
9. Manage output, temporary directories, and concurrent child processes safely.
10. Apply `$PSScriptRoot`, `$PWD`, `Get-Location`, `Set-Location`, and `Push-Location` in PowerShell.
11. Apply `%CD%`, `%~dp0`, `cd /d`, and `pushd`/`popd` in CMD/batch.
12. Test the same script from multiple CWDs and CI, cron, or Task Scheduler environments.

## 2. Distinguishing Fundamental Locations

Consider an illustrative directory tree:

```text
/work/projects/report-app/
├── scripts/
│   └── generate.sh
├── config/
│   └── settings.conf
├── data/
│   └── events.log
└── output/
```

A user standing in `/home/mai` invokes:

```sh
sh /work/projects/report-app/scripts/generate.sh
```

When the script starts:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Current working directory** | `/home/mai` | Default anchor for resolving relative paths. |
| **Script directory** | `/work/projects/report-app/scripts` | Directory containing `generate.sh`. |
| **Project root** | `/work/projects/report-app` | Logical root of the project holding `config`, `data`, `output`. |
| **Data directory** | `/work/projects/report-app/data` | Location storing data; not automatically CWD. |
| **HOME** | `/home/mai` | Account home directory; not project root by default. |

If the script runs:

```sh
cat data/events.log
```

it usually looks for `/home/mai/data/events.log`, **not** `/work/projects/report-app/data/events.log`.

**Rule:** Where a script file is saved does not determine the CWD of the process executing that file.

## 3. CWD Belongs to the Process

When a parent shell spawns a program, the child process normally **inherits the parent shell's CWD** at process creation time. The child program can change its own CWD, yet that change does not directly alter the parent's CWD.

```mermaid
flowchart TD
    A["Parent shell: CWD=/home/mai"] --> B["Launch report.sh"]
    B --> C["Child script: CWD=/home/mai"]
    C --> D["cd /work/projects/report-app"]
    D --> E["Child script: CWD=/work/projects/report-app"]
    A --> F["Parent shell remains at /home/mai"]
```

Try:

```sh
printf 'Before: '
pwd

sh -c 'cd / && pwd'

printf 'After: '
pwd
```

The middle line usually prints `/`; the outer two print the calling shell's CWD. If they ever differ in a special case, verify whether you *sourced* a script or which shell you are running in.

## 4. Absolute Paths, Relative Paths, and Special Components

On Unix-like systems:

- `/work/projects/report-app/data/events.log` is an **absolute** path, independent of CWD.
- `data/events.log` is a **relative** path anchored at CWD.
- `./data/events.log` is also relative: `.` means the current directory.
- `../data/events.log` starts from the parent directory.
- `~/data` in eligible syntactic positions is **expanded by the shell** using the home directory; filesystem APIs themselves do not interpret `~` that way by default.

Example:

```sh
cd '/work/projects/report-app' || exit 3

cat './data/events.log'
cat '/work/projects/report-app/data/events.log'
```

If the file exists, both commands read the same data. However, the first form relies on the preceding `cd` succeeding.

### Program Paths Also Follow Their Own Rules

```sh
./scripts/generate.sh
generate.sh
```

The first form contains `/`, pointing explicitly to a file relative to CWD. The second is normally resolved by the shell through `PATH` and command-lookup rules. Never assume CWD is in `PATH`.

## 5. Observing CWD with `pwd` and `$PWD`

In POSIX `sh` or Bash:

```sh
printf 'Variable PWD: %s\n' "$PWD"

printf 'pwd: '
pwd

printf 'Physical pwd: '
pwd -P
```

`PWD` is normally maintained by the shell and represents the **logical path**. Depending on the shell, `pwd` may default to the logical path or equivalent behavior; `pwd -P` requests the **physical** path after resolving symlinks in directory components.

| Form | Purpose |
| --- | --- |
| `$PWD` | Reads the shell's logical path variable. |
| `pwd -L` | Prefers logical path, potentially retaining symlink components. |
| `pwd -P` | Retrieves physical path to CWD. |
| `$OLDPWD` | Usually stores the logical path prior to the last directory change. |

Symlink example:

```text
/home/mai/current -> /work/projects/report-app
```

After `cd /home/mai/current`, `pwd -L` may display `/home/mai/current`, whereas `pwd -P` may display `/work/projects/report-app`.

**Distinguish carefully:** Resolving symlinks in a **directory path** via `pwd -P` is not the same as resolving a symlink of the **script file itself**.

## 6. `cd` Can Fail: Never Continue Blindly

`cd` is a shell builtin for changing CWD:

```sh
cd "$project_root"
```

If `$project_root` does not exist, is not a directory, or lacks access permission, the command can return non-zero. If the script ignores the failure, subsequent relative paths resolve **in the old directory**.

Dangerous pattern:

```sh
cd "$project_root"
printf '%s\n' 'new data' > output/report.txt
```

Safer pattern:

```sh
cd "$project_root" || {
    printf 'Cannot enter project root: %s\n' "$project_root" >&2
    exit 3
}

printf '%s\n' 'new data' > output/report.txt
```

Keep in mind `>` can **overwrite an existing file**; the example solely illustrates catching `cd` failures. In practice, prefer paths inside isolated folders and specify whether overwriting is allowed.

### Why Not Rely Solely on `set -e`?

`set -e` has exceptions in `if`, `&&`, `||`, pipelines, and functions. Never let path safety hinge solely on a shell option. For operations changing where reads/writes happen, **`cd "$dir" || exit ...`** expresses intent explicitly.

## 7. `CDPATH` Makes `cd` Unpredictable

`CDPATH` lets the shell search base directories besides CWD for `cd` targets. For instance, an interactive environment might set:

```sh
CDPATH='/home/mai/projects:/work/projects'
```

When running `cd report-app`, the shell can resolve the project via `CDPATH`, and some shells also **print the chosen path**.

This is especially dangerous in:

```sh
root=$(cd "$relative_dir" && pwd)
```

If `cd` prints an extra line due to `CDPATH`, `root` may contain **two lines of paths**, no longer a single value.

### More Reliable Directory Resolution Pattern

```sh
root=$(
    CDPATH= cd -P "$project_dir" &&
    pwd -P
) || {
    printf 'Cannot resolve directory: %s\n' "$project_dir" >&2
    exit 3
}
```

- `CDPATH=` clears user search-path influence for this `cd` call.
- `cd -P` selects the physical directory path.
- `pwd -P` outputs the absolute physical path.
- `$(...)` runs inside a subshell, **leaving the main script's CWD unchanged**.
- `||` detects failure and exits deliberately.

Note that relative paths still resolve against the **input CWD**. If true independence from CWD is required, the caller must pass an absolute root or the script must derive from a defined anchor.

## 8. `cd -` and `OLDPWD` Do Not Replace State Management

In interactive shells, `cd -` usually returns you to the previous directory via `OLDPWD`. Yet multi-branch scripts should not assume "a single `cd -` restores initial state."

```sh
original_dir=$PWD

cd "$project_root" || exit 3
# Process data here.

cd "$original_dir" || exit 3
```

The snippet above states intent more clearly, yet if an error branch calls `exit` before restoring, returning via `cd` never runs. When a directory change is only **temporary**, a **subshell** yields simpler, less stateful code.

## 9. Subshells `(...)` vs. Brace Groups `{ ...; }`

In POSIX shell, CWD changes inside parentheses do not leak to the outer shell:

```sh
printf 'Before: '
pwd

(
    cd '/work/projects/report-app' || exit 3
    printf 'Inside: '
    pwd
)

printf 'After: '
pwd
```

Conversely, curly braces normally run in the **current shell**:

```sh
{
    cd '/work/projects/report-app' || exit 3
    pwd
}
```

After the brace group, CWD may have changed.

| Technique | After Group Completes | Best Used When |
| --- | --- | --- |
| `( cd "$dir" && command )` | Outer CWD **unchanged**. | Running a temporary task in another directory. |
| `{ cd "$dir" && command; }` | Current CWD **can change**. | Intentionally changing the current shell's state. |
| `cd "$dir"; command` | CWD stays in the new directory. | Script has one fixed root from the start. |

To capture the subshell's exit code:

```sh
(
    cd "$project_root" || exit 3
    sh './scripts/check.sh'
)
code=$?

printf 'Status=%s\n' "$code"
```

`code` is captured **immediately after the subshell**, before any other commands can alter `$?`.

## 10. Choosing a Working-Directory Contract for Your Script

Not every script should change into its own directory. Four sound strategies exist:

| Strategy | How It Works | Suitable Scenarios |
| --- | --- | --- |
| **Keep caller's CWD** | Relative input paths resolve from where the user stands. | CLIs handling arbitrary files, formatters, linters. |
| **Use script directory** | Resources are placed next to the script file. | Scripts packaged with private templates/configs. |
| **Use explicit project root** | Accepts `--project-dir` or root argument and derives all paths from it. | CI, nightly jobs, multi-repo tooling. |
| **Use temporary workspace** | Creates an isolated directory per run, processes, then exports results. | Intermediate work or concurrent runs. |

**Design rule:** Users must know which relative paths resolve against the caller's CWD, which against the script directory, and which against the project root. Never let code decide by accident.

### A More Explicit Contract

Instead of:

```sh
sh build.sh
```

hoping it guesses the project root, use:

```sh
sh build.sh '/work/projects/report-app'
```

Then the script validates the root and computes internal paths consistently regardless of where `build.sh` resides.

## 11. `$0` Is Not Always the Physical Path of the Script File

In an executed POSIX script, `$0` is typically the name or path used to invoke the file. For example:

```sh
#!/bin/sh
printf 'argv0=<%s>\n' "$0"
```

When run as:

```sh
sh /work/projects/report-app/scripts/run.sh
```

`$0` usually holds `/work/projects/report-app/scripts/run.sh`. Yet if the script is invoked via `PATH`, a wrapper, or a symlink, `$0` may be a bare name, a relative path, or the symlink path.

This short snippet has limitations:

```sh
script_dir=$(dirname "$0")
```

`dirname` only manipulates the **string** `$0`; it does not guarantee:

- Converting a relative path into an absolute path.
- Finding the file when `$0` is just a bare command name.
- Resolving symlinks of the script file.
- Staying meaningful if the script already changed CWD before computing it.

**Rule:** If you must locate resources beside the script, determine the path right when the script starts and document how `PATH` and symlink invocations are handled.

## 12. POSIX Example: Getting the Directory of the Invoked Script Path

The pattern below **only accepts `$0` containing a `/`**. It does not guess that a bare name sits in CWD:

```sh
#!/bin/sh

case $0 in
    *'/'*)
        parent=${0%/*}
        ;;
    *)
        printf 'Cannot determine script directory from %s\n' "$0" >&2
        exit 2
        ;;
esac

# If the script sits directly under /, trimming may yield empty string.
[ -n "$parent" ] || parent='/'

# Guard relative directory names starting with '-'.
case $parent in
    /*|./*|../*)
        ;;
    *)
        parent="./$parent"
        ;;
esac

script_dir=$(
    CDPATH= cd -P "$parent" &&
    pwd -P
) || {
    printf 'Cannot resolve script parent directory\n' >&2
    exit 3
}

printf 'Script directory: %s\n' "$script_dir"
```

How it works:

1. Uses `*'/'*` to check for a slash.
2. `${0%/*}` strips the portion from the last slash onward.
3. Handles scripts located directly under `/`.
4. Prepends `./` to relative folders so names starting with `-` are not parsed as flags.
5. `CDPATH=` blocks external search-path interference.
6. `cd -P` and `pwd -P` obtain the physical directory path.
7. Command substitution keeps the outer script's CWD untouched.
8. Fails explicitly if unresolvable instead of guessing wrong.

**Important limitation:** If the invoked file is a **symlink to a script elsewhere**, this yields the directory **containing the symlink**, not the target file's directory. If `$0` has no slash, it errors intentionally. Those cases need dedicated deployment policies.

## 13. Bash: `${BASH_SOURCE[0]}` and Script Directory

Bash provides the special `BASH_SOURCE` array. In many scenarios:

```bash
#!/usr/bin/env bash

printf 'BASH_SOURCE[0]=<%s>\n' "${BASH_SOURCE[0]}"
printf 'argv0=<%s>\n' "$0"
```

`${BASH_SOURCE[0]}` helps identify the Bash file being executed or **sourced**. It is preferable to `$0` when a file is sourced from another script, since `$0` typically remains the caller's name.

Bash pattern for getting the directory when the source path can be resolved from the current CWD:

```bash
script_dir=$(
    CDPATH= cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
    pwd -P
) || {
    printf 'Cannot resolve Bash script directory\n' >&2
    exit 3
}
```

**Do not misunderstand:** `--` utility flags and `${BASH_SOURCE[0]}` are not portable POSIX `sh` syntax. This pattern also **does not resolve file symlinks automatically**, and if `BASH_SOURCE[0]` is a bare name resolved via PATH, `dirname` yields `.` rather than the file's real directory.

### When a Script Is Invoked via PATH

A script called by bare name:

```sh
run-report
```

can be resolved via PATH. Never guess its location with `pwd`. `command -v` shows how the shell resolves the command name, yet is not a guaranteed API for finding physical file paths across aliases, functions, or wrappers. When execution depends on install location, prefer an explicit **install root** or **project root**.

## 14. Directory Symlinks Differ from Script File Symlinks

Suppose:

```text
/home/mai/current-project -> /work/projects/report-app

/work/current/run.sh -> /work/releases/v2/scripts/run.sh
```

- `cd /home/mai/current-project && pwd -P` usually returns the physical path `/work/projects/report-app`.
- Yet `cd /work/current && pwd -P` **does not resolve the file symlink** `run.sh` to `/work/releases/v2/scripts/run.sh`.

If resources must be found **beside the target file**, you must also resolve the real file path. Some systems have `readlink -f`, though `readlink -f` **is not a required POSIX utility/option** and support differs across Linux, macOS, and BSD.

**Design choice:** Document explicitly whether config files sit beside the **invoked symlink**, beside the **target script**, or under a supplied **project root**. Passing an explicit config root is usually far more maintainable than writing complex symlink-resolution logic purely in shell.

## 15. Execution vs. Sourcing a Script

Two statements with different meanings:

```sh
sh './setup.sh'
. './setup.sh'
```

The first spawns a child shell to execute the file. The dot `.` is POSIX **sourcing**, running contents inside the current shell.

Bash also supports:

```bash
source './setup.sh'
```

though `source` is not a guaranteed builtin in every POSIX `sh`.

Suppose `setup.sh` contains:

```sh
cd '/work/projects/report-app'
```

If a user runs `. ./setup.sh` at their prompt, **their active shell's CWD** changes. If the file contains `exit`, it can close the interactive session depending on context.

**For files designed to be sourced:**

- Avoid changing CWD silently unless it is part of the documented contract.
- Use functions or subshells to isolate directory-scoped work.
- Never use `exit` for ordinary error returns where it could kill the caller's shell; use `return` in appropriate contexts.
- In Bash, `${BASH_SOURCE[0]}` helps more than `$0`, though relative paths and symlinks still matter.

## 16. Function Running a Command in a Directory Without Changing the Caller

A POSIX function can use a subshell body:

```sh
run_in_dir() (
    target=$1
    shift

    CDPATH= cd -P "$target" || {
        printf 'Cannot enter: %s\n' "$target" >&2
        exit 3
    }

    "$@"
)
```

Call:

```sh
run_in_dir '/work/projects/report-app' \
    sh './scripts/check.sh'
```

The function changes CWD **only inside the subshell**. `"$@"` preserves command arguments, including spaces. Once finished, the outer shell stays in its original CWD.

Additional check needed for library use: verify at least one directory argument and at least one command remain after `shift`; otherwise `"$@"` would be empty. Never use `eval "$*"` to run a user-concatenated string, as that re-evaluates data as shell syntax.

## 17. Prefer Explicit Paths Over Script-Wide CWD Changes

Many tasks can run without calling `cd` at all:

```sh
project_root='/work/projects/report-app'

config="$project_root/config/settings.conf"
input="$project_root/data/events.log"
output="$project_root/output/report.txt"

# Read-only; assumes files exist.
cat "$config"
cat "$input"
```

Benefits:

- Independent of where the user invoked the script.
- No need to remember restoring CWD.
- Logs state exact data paths.
- Easier to test under cron or CI.
- Lower risk of writing `report.txt` into a random directory.

If a build tool requires running inside CWD, isolate the directory change to a subshell:

```sh
(
    cd "$project_root" || exit 3
    ./tools/build-project
)
status=$?

printf 'Build status: %s\n' "$status"
```

The paths and program names above are **illustrative** and not assumed to exist on your machine.

## 18. Paths with Spaces, Wildcards, and Leading Hyphens

A path is **data**, not shell code. Always quote path variables:

```sh
project_root='/work/projects/report app'

CDPATH= cd "$project_root"
```

Pattern to avoid:

```sh
# Wrong if root contains spaces, globs, or special characters:
# cd $project_root
```

When a name starts with `-`, programs may interpret it as an option. Where supported, pass `--` before the filename; in pure POSIX situations, an explicit `./-filename` path also distinguishes it from an option.

### Do Not Use Text Splitting on Arbitrary File Lists

Unix filenames can contain spaces, tabs, and newlines. Avoid:

```sh
# Do not use for arbitrary filenames:
# for file in $(find . -type f); do ...; done
```

In Bash, you can iterate over a glob and store each path as an array element:

```bash
files=()

for file in "./data/"*.log; do
    [ -e "$file" ] || continue
    files+=("$file")
done

printf 'Count=%s\n' "${#files[@]}"
```

Here `*.log` stays unquoted intentionally for glob expansion, while the resulting values are quoted when used. Broken symlinks and other edge cases require additional policy.

## 19. CWD and Output Operations That Risk Overwriting

A line like:

```sh
printf '%s\n' 'Done' > report.txt
```

writes `report.txt` relative to **CWD**, not the script directory. `>` also **truncates any existing file**.

Clearer design:

```sh
output_dir='/work/projects/report-app/output'

if [ ! -d "$output_dir" ]; then
    printf 'Missing output directory: %s\n' "$output_dir" >&2
    exit 3
fi

printf '%s\n' 'Done' > "$output_dir/report.txt"
```

Using an absolute path alone does not prevent overwrites: you must define **whether replacing the target file is allowed**, check directory permissions, handle symlinks, and account for concurrent runs.

**Especially avoid** `rm`, `mv`, or `cp` with relative paths when CWD is uncontrolled. Even if you checked the path beforehand, a directory or symlink can change afterward if other processes can interfere.

## 20. Temporary Directories: Create One Per Execution

For intermediate files, create a dedicated workspace so concurrent jobs do not collide. Many Unix-like systems provide `mktemp`:

```sh
#!/bin/sh

tmp_root=${TMPDIR:-/tmp}
tmp_dir=$(mktemp -d "$tmp_root/script-work.XXXXXXXX") || {
    printf 'Cannot create temporary directory\n' >&2
    exit 3
}

printf 'Temporary directory: %s\n' "$tmp_dir"
printf '%s\n' 'demo' > "$tmp_dir/example.txt"

# Intentionally retained for inspection; does not auto-delete data.
```

`mktemp -d TEMPLATE` is widespread on GNU/BSD, though **not a universally guaranteed POSIX interface**. When supporting minimal environments, verify available utilities.

### Why Not Pick a Fixed Name Under `/tmp`?

Concurrent script runs can collide; a fixed folder could also be pre-created by another user or replaced with a symlink. A unique workspace created via a safe API reduces those risks.

When designing automated cleanup:

- Delete only the directory created by **the current run**.
- Verify the target variable is non-empty, not `/`, and inside the intended scope.
- Retain logs/artifacts on failure when useful for diagnosis.
- Preserve the main job's exit status; cleanup must not turn failure into success.
- Never run recursive deletion on unvalidated paths.

## 21. Symlinks, `..`, and Project Root Boundary Checks

Suppose an application permits operations only under `/work/app`. A string check like "path starts with `/work/app`" is **insufficient**:

```text
/work/app/data/file.txt
/work/application/other.txt
```

Both strings start with `/work/app`, yet the second path sits in **another project**.

Other risks include:

- `..` segments escaping outside the intended root.
- Symlinks inside the root pointing elsewhere.
- Files or symlinks swapped between check time and open time.
- A same-named directory recreated mid-job pointing to a different target.

For **existing directories**, you can obtain the physical path:

```sh
trusted_root='/work/projects/report-app'
candidate='/work/projects/report-app/data'

root_phys=$(CDPATH= cd -P "$trusted_root" && pwd -P) || exit 3
candidate_phys=$(CDPATH= cd -P "$candidate" && pwd -P) || exit 3
```

Boundary comparisons afterward must respect **path component boundaries**, not simple string prefixes. Still, even post-resolution comparisons **do not stop race conditions** between check and use.

**If directories are controlled by untrusted sources**, pure shell scripts cannot guarantee full safety. For privileged tasks or critical data, rely on file-descriptor filesystem APIs, permissions, and proper sandboxing.

## 22. PowerShell: `$PWD` and `Get-Location`

PowerShell manages **locations**:

```powershell
Get-Location
$PWD
```

Unlike POSIX `$PWD` which is typically a string, `$PWD` in PowerShell is a **`PathInfo` object**. To get the path string:

```powershell
$current = (Get-Location).Path
Write-Output "Current location: $current"
```

Changing location:

```powershell
Set-Location -LiteralPath 'C:\Work\Report App'
Get-Location
```

PowerShell supports non-filesystem providers such as the Windows Registry. Thus, the current location may be a provider path, **not a valid filesystem CWD for a native executable**. When invoking native programs, ensure the location is on the filesystem and specify the working directory clearly.

### `-LiteralPath` Differs from `-Path`

A path containing `[` or `]` can be treated by `-Path` as a wildcard pattern. When you mean an exact literal path:

```powershell
Set-Location -LiteralPath 'C:\Work\[Archive] Project'
```

Here quotes protect the string at the PowerShell language layer, while `-LiteralPath` prevents wildcard matching at the cmdlet layer.

## 23. PowerShell: `$PSScriptRoot` and `$PSCommandPath`

Inside a `.ps1` file, commonly used automatic variables include:

| Variable | Role |
| --- | --- |
| `$PWD` | Current location of the PowerShell session. |
| `$PSScriptRoot` | Directory containing the running script in context. |
| `$PSCommandPath` | Full path of the running script file in context. |
| `$HOME` | User home directory, not script directory. |

Example:

```powershell
Write-Output "CWD: $((Get-Location).Path)"
Write-Output "Script root: $PSScriptRoot"
Write-Output "Script path: $PSCommandPath"

$config = Join-Path -Path $PSScriptRoot -ChildPath 'config\settings.json'
Write-Output "Config path: $config"
```

`$PSScriptRoot` fits resources placed **beside the `.ps1`**. Yet if the script lives inside a project's `scripts` subfolder, `$PSScriptRoot` is not the project root: derive its parent or accept an explicit root parameter.

In cross-platform PowerShell, use `Join-Path` to combine path segments instead of manually inserting `\` or `/` based on platform assumptions.

## 24. PowerShell: `Push-Location`, `Pop-Location`, and `try/finally`

PowerShell maintains a location stack. When a temporary directory switch is needed:

```powershell
$root = 'C:\Work\Report App'

Push-Location -LiteralPath $root -ErrorAction Stop

try {
    Write-Output "Inside: $((Get-Location).Path)"
    # Work inside project root.
}
finally {
    Pop-Location
}
```

`finally` restores the location even if a **terminating error** occurs during work. Notice `Push-Location` sits **before** `try`; if pushing fails, never unconditionally call `Pop-Location` when nothing was pushed onto the stack.

You can validate early:

```powershell
if (-not (Test-Path -LiteralPath $root -PathType Container)) {
    throw "Missing project directory: $root"
}
```

Still, an existence check does not stop the directory from changing afterward, so the actual push must also handle errors.

### Running a Native Command and Capturing Exit Code

```powershell
Push-Location -LiteralPath $root -ErrorAction Stop

try {
    & .\tools\build.exe
    $exitCode = $LASTEXITCODE
}
finally {
    Pop-Location
}

if ($exitCode -ne 0) {
    throw "Native build failed: $exitCode"
}
```

This example assumes the executable exists. `$LASTEXITCODE` reads the numeric code from a **native** program, not every cmdlet's status. When launching a new process via `Start-Process`, you can pass `-WorkingDirectory` and read `ExitCode` from the process object appropriately for your version.

## 25. CMD: `%CD%` and `cd /d`

In Windows CMD:

```bat
@echo off
echo CWD: %CD%
```

`%CD%` expands to CWD. Running `cd` without arguments also prints the current location.

To change both **drive** and **directory**:

```cmd
cd /d "D:\Work\Report App"
```

The `/d` flag is crucial because CMD tracks a separate current directory per drive. Running `cd D:\Work` while on drive `C:` does not switch the **active drive** in every scenario users expect.

### Checking for Failure

```bat
@echo off
setlocal EnableExtensions

cd /d "D:\Work\Report App"
if errorlevel 1 (
    echo Cannot enter directory. 1>&2
    endlocal & exit /b 3
)

echo Now in: %CD%
endlocal & exit /b 0
```

An important **exit-code** detail here: `if errorlevel 1` means status **greater than or equal to 1**, not strict equality to 1. Never insert `setlocal` between an important command and its status check, because `setlocal` can alter `ERRORLEVEL`.

## 26. CMD: `%~dp0` Is Not `%CD%`

Inside a batch file:

```bat
@echo off
echo Caller CWD: %CD%
echo Batch directory: %~dp0
```

`%~dp0` extracts the **drive and path** from batch parameter `%0`, typically yielding the directory of the `.bat`/`.cmd` file itself with a trailing `\`.

It does **not** automatically change CWD. To switch to the batch file's directory:

```bat
@echo off
setlocal EnableExtensions

cd /d "%~dp0"
if errorlevel 1 (
    echo Cannot enter batch directory. 1>&2
    endlocal & exit /b 3
)

echo Working at: %CD%
endlocal & exit /b 0
```

If the batch file resides under `scripts` while the project root is its parent folder, compute the parent intentionally and verify it rather than assuming `%~dp0` is the root.

### UNC Paths and `pushd`

CMD has limitations with UNC paths such as:

```text
\\server\share\project
```

With command extensions enabled, `pushd` can map a UNC path to a temporary drive letter as CWD, and `popd` restores the previous state:

```bat
@echo off
setlocal EnableExtensions

pushd "\\server\share\project"
if errorlevel 1 (
    echo Cannot enter network folder. 1>&2
    endlocal & exit /b 3
)

echo CWD: %CD%

popd
endlocal & exit /b 0
```

This illustrates syntax only; do not assume the network share exists. In production, capture the main task's error code **before `popd`**, since logging and cleanup can also alter status.

## 27. CI, Cron, systemd, Task Scheduler, and Containers

CWD in automated environments often differs from interactive terminals:

| Environment | What to Control | Reliable Practice |
| --- | --- | --- |
| **cron** | Minimal environment and CWD, not necessarily project root. | Use absolute root or explicit checked `cd`. |
| **systemd** | Can configure `WorkingDirectory` in the unit. | Specify working directory or absolute paths. |
| **CI/CD** | Runner checks out repo into workspace; steps can set working directory. | Use documented workspace variables / `working-directory`. |
| **Task Scheduler** | **Start in** field may be blank or not the script directory. | Set Start in or use `%~dp0` / explicit root. |
| **Docker** | `WORKDIR` in image or runtime container flags. | Do not infer container paths from host CWD. |
| **IDE** | Run/debug configurations may choose their own CWD. | Inspect actual config and test outside the IDE. |

Explicit cron example:

```sh
cd '/work/projects/report-app' &&
    /bin/sh './scripts/nightly.sh'
```

A systemd service may use:

```ini
[Service]
WorkingDirectory=/work/projects/report-app
ExecStart=/bin/sh /work/projects/report-app/scripts/nightly.sh
```

This shows unit snippets only; full configuration requires user, permissions, environment, service type, and policy settings.

**Remember:** External working-directory configuration helps, yet your script should still **verify preconditions itself** when relying on CWD for important data.

## 28. POSIX Script Example Independent of Caller CWD

Problem: a script accepts **a project root** and reads a fixed file `logs/events.log` to count lines containing `ERROR`. The script never overwrites, modifies, or deletes data.

Exit-code contract:

| Code | Meaning |
| --- | --- |
| `0` | Read and counted successfully, including a count of `0`. |
| `2` | Wrong number of arguments. |
| `3` | Unable to enter root, or log file missing/unreadable. |
| `4` | Text-processing error. |

Save as `count-errors.sh`:

```sh
#!/bin/sh

if [ "$#" -ne 1 ]; then
    printf 'Usage: sh %s PROJECT_ROOT\n' "$0" >&2
    exit 2
fi

root_input=$1

root=$(
    CDPATH= cd -P "$root_input" &&
    pwd -P
) || {
    printf 'Cannot access project directory: %s\n' "$root_input" >&2
    exit 3
}

log_file="$root/logs/events.log"

if [ ! -f "$log_file" ] || [ ! -r "$log_file" ]; then
    printf 'Cannot read log file: %s\n' "$log_file" >&2
    exit 3
fi

if count=$(awk '
    index($0, "ERROR") > 0 { n++ }
    END { print n + 0 }
' "$log_file"); then
    printf 'Error lines: %s\n' "$count"
    exit 0
else
    printf 'Failed to process: %s\n' "$log_file" >&2
    exit 4
fi
```

### Why Is This Pattern More Reliable Than a CWD-Dependent Script?

1. **Root is an explicit parameter**, never guessed from `.sh` file placement.
2. `CDPATH= cd -P ... && pwd -P` gets the absolute root without changing the main script's CWD.
3. The log file is derived from root; no `cd` needed before reading.
4. All path variables are quoted.
5. `awk` outputs a count; the script checks the **exit status** of the processing step.
6. stdout holds only the result; stderr holds diagnostics.
7. The script performs no file deletions or overwrites.
8. When `ERROR` never appears, a count of `0` is still **success** per contract.

For paths supplied by untrusted sources or directory trees whose symlinks may mutate mid-run, this example does not replace OS-level sandboxing or secure file permissions.

## 29. Practice: Testing the Script from Multiple Directories

Create a fresh test directory with non-sensitive data:

```sh
lab='./working-dir-lab'

if ! mkdir "$lab"; then
    printf 'Cannot create fresh lab directory\n' >&2
    exit 1
fi

mkdir "$lab/logs" || exit 1

cat > "$lab/logs/events.log" <<'EOF'
INFO startup
ERROR database timeout
WARN retry
ERROR connection refused
EOF
```

The snippet stops if `working-dir-lab` already exists, avoiding writing into an old workspace. Assuming `count-errors.sh` sits in a directory you control:

```sh
sh './count-errors.sh' './working-dir-lab'
```

Output:

```text
Error lines: 2
```

Next, run again from **a different CWD**, passing two appropriate absolute paths:

```sh
sh '/absolute/path/to/count-errors.sh' '/absolute/path/to/working-dir-lab'
```

The output should still be `Error lines: 2`.

If you pass a **relative** root from another CWD, it naturally resolves to a different folder. That is not a flaw in the pattern: the contract here is **root resolves at invocation time**. To be independent of caller CWD, pass an **absolute root**.

### Edge Cases Worth Testing

- Project root containing spaces.
- Missing log file.
- Empty log or zero `ERROR` lines.
- Project root as a symlink to a real directory.
- Insufficient read permissions.
- Running inside cron/CI with a different workspace.
- Processing utility failing and returning non-zero.

## 30. Common Errors and Fixes Table

| Symptom | Cause | Solution |
| --- | --- | --- |
| Script works in repo but fails from HOME. | Relative path resolves against caller CWD. | Explicit root or documented script-dir policy. |
| `dirname "$0"` prints `.` even when installed on PATH. | `$0` is just the command name. | Do not guess location; pass root or resolve reliably. |
| `cd` errors yet script still writes files. | `cd` exit status unchecked. | `cd "$dir" || exit ...`. |
| `root=$(cd "$dir" && pwd)` spans multiple lines. | CDPATH caused `cd` to print the resolved path. | Use `CDPATH= cd -P` and `pwd -P`. |
| Sourced file changes the terminal's directory. | `cd` ran inside caller's shell. | Avoid changing CWD or wrap in a subshell. |
| `pwd` differs from `pwd -P`. | Logical vs physical paths differ due to symlinks. | Pick the appropriate path form. |
| Config beside symlink not found. | Confused symlink folder with target file folder. | Document resource and root policy. |
| PowerShell treats `[` in path as wildcard. | Used `-Path` instead of `-LiteralPath`. | Use `-LiteralPath`. |
| `$PSScriptRoot` is empty at prompt. | Not running inside a `.ps1` file context. | Use inside a script or pass root explicitly. |
| Batch fails to switch from C: to D:. | CMD `cd` omitted `/d`. | `cd /d "D:\..."`. |
| CMD cannot enter UNC path. | UNC is not a regular CMD CWD. | Use `pushd`/`popd` where supported. |
| Cron/CI writes output in unexpected place. | Launch CWD differs from terminal. | Absolute output paths, validate root. |
| Script deletes the wrong folder. | Unclear path variable, wrong CWD, or swapped symlink. | Never delete unvalidated paths; sandbox permissions. |

## 31. Self-Check Exercises

### Exercise 1 — Identify CWD

You are standing in `/home/mai` and run `/srv/app/scripts/run.sh`. Inside the script is `cat config/app.conf`.

**Answer:** Without `cd`, the command usually reads `/home/mai/config/app.conf`, not the file beside the script.

### Exercise 2 — Child Script and Parent Shell

A child script runs `cd /tmp` and exits. Does the parent terminal's CWD change to `/tmp`?

**Answer:** No, because CWD is per-process state. **Sourcing** a file can behave differently.

### Exercise 3 — `pwd -L` vs. `pwd -P`

Why might the two commands print different paths?

**Answer:** `-L` typically prints the logical path and can retain symlinks; `-P` prints the physical path with directory symlinks resolved.

### Exercise 4 — Fixing a `cd` Error

```sh
cd "$root"
cat data/events.log
```

Rewrite so it never reads the wrong directory if `cd` fails.

**Answer:**

```sh
cd "$root" || exit 3
cat data/events.log
```

### Exercise 5 — Subshell

Which form keeps the outer shell's CWD untouched?

```sh
( cd /tmp && pwd )
{ cd /tmp && pwd; }
```

**Answer:** The parenthesized form creates a subshell. The brace group normally changes the current shell's CWD.

### Exercise 6 — CDPATH

Why can `root=$(cd "$dir" && pwd)` hold more than one path?

**Answer:** With custom CDPATH, `cd` may print the matched directory. Use `CDPATH= cd -P "$dir"` and `pwd -P` inside command substitution.

### Exercise 7 — Script Invoked via PATH

Can `dirname "$0"` be guaranteed to find the true script directory?

**Answer:** No. `$0` may be just a bare name, relative path, or symlink. Establish an explicit contract or resolve appropriately.

### Exercise 8 — Bash Sourcing

When sourcing a Bash file, which syntax usually identifies the current file better than `$0`?

**Answer:** `${BASH_SOURCE[0]}`; though PATH, symlinks, and relative paths still require checks.

### Exercise 9 — PowerShell

Distinguish `$PWD` and `$PSScriptRoot`.

**Answer:** `$PWD` is the current location; `$PSScriptRoot` is the script's directory in context. They are not necessarily equal.

### Exercise 10 — PowerShell Literal Path

Why use `Set-Location -LiteralPath 'C:\Data\[Test]'` instead of `-Path`?

**Answer:** `-LiteralPath` prevents `[` and `]` from being interpreted as cmdlet wildcards.

### Exercise 11 — CMD Drives

When on drive `C:`, what must you write to change to `D:\Work\App`?

**Answer:**

```cmd
cd /d "D:\Work\App"
```

### Exercise 12 — Batch Directory

What is `%~dp0`? Does it automatically move CWD there?

**Answer:** It typically gives the drive/path of the running `.bat` or `.cmd` file. It does not automatically perform a `cd`.

### Exercise 13 — Cron and CI

Why can `./data/input.csv` work in a terminal yet fail in cron?

**Answer:** The initial CWD can differ. Specify the working directory or an absolute root, and handle errors.

### Exercise 14 — Temporary Workspace

Why can hardcoding `/tmp/my-job` be risky?

**Answer:** Concurrent runs can collide over data or the folder can be tampered with. Create a dedicated workspace per run.

### Exercise 15 — Is `cd` Required?

A script accepts `/srv/app` and reads `/srv/app/logs/events.log` by absolute path. Must it run `cd /srv/app`?

**Answer:** No. If every file is accessed via explicit paths, changing CWD is unnecessary.

### Exercise 16 — Symlinks

After `cd` into the directory holding a script's symlink, does `pwd -P` find the target script file's directory?

**Answer:** No. It resolves the current directory path, not the script file's symlink.

## 32. Pre-Deployment Checklist

- [ ] Is there an explicit contract for caller CWD, script directory, and project root?
- [ ] Is the task root passed/configured explicitly rather than guessed?
- [ ] Are important `cd` calls checked for exit status?
- [ ] Have `CDPATH` and symlink effects been considered?
- [ ] Are `pwd -L`, `pwd -P`, and `$PWD` distinguished?
- [ ] Could any sourced script alter the terminal's CWD?
- [ ] Can temporary commands in other folders be isolated in subshells?
- [ ] Are all path variables quoted and tested with spaces and special characters?
- [ ] Are all output paths explicit, free of accidental CWD dependence?
- [ ] Are overwrite, temporary file, and safe cleanup policies defined?
- [ ] Are permissions and statuses checked on actual file operations?
- [ ] For symlinks or user-supplied paths, have root-escape risks been evaluated?
- [ ] Tested invoking the script from an unrelated directory?
- [ ] Tested in actual CI, cron, Task Scheduler, and containers?
- [ ] Applied the right syntax for POSIX sh, Bash, PowerShell, and CMD?
- [ ] Does the script report errors to stderr and exit non-zero when unable to resolve directories?

## 33. Summary

**CWD is per-process state, not the directory containing the script file.** Commands using relative paths resolve against CWD at runtime, meaning the same script can read from or write to different places when launched from a terminal, CI, or cron.

In POSIX `sh` and Bash, specify the root explicitly, use `CDPATH= cd -P ...` and `pwd -P` when physical paths are needed, and **check `cd` failures before any I/O**. Use subshells to limit directory changes. `$0`, `${BASH_SOURCE[0]}`, and `dirname` are helpful, yet do not cover all PATH and symlink cases.

In PowerShell, distinguish `$PWD` from `$PSScriptRoot`, favoring `Join-Path`, `Set-Location -LiteralPath`, and `Push-Location`/`Pop-Location` where appropriate. In CMD, `%CD%` reflects CWD, `%~dp0` gives the batch file's location, and `cd /d` or `pushd` handles drives and UNC paths.

A script with an **explicit path contract**, exit-code checks, data paths independent of accidental CWD, and controlled side effects will be **easier to test, easier to maintain, and safer**.
