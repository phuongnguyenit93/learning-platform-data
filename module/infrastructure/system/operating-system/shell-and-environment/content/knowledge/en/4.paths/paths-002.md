# Current Directory and the Effects of Changing Directories

> **Chapter:** Paths  
> **Goal:** Understand what the current working directory (**CWD**) is, how shells and programs use CWD to resolve relative paths, what actually changes when calling `cd` or `Set-Location`, and how to control CWD in Bash/PowerShell scripts so automation is predictable and testable.

## 1. What Will You Be Able to Do After This Lesson?

You will be able to:

1. Distinguish between **current directory**, **home directory**, **script directory**, **root directory**, and the **PATH** variable.
2. Predict where a relative path will point before and after changing directories.
3. Use `pwd` / `cd` in Bash and `Get-Location` / `Set-Location` in PowerShell; check for errors and return to the previous location.
4. Explain why `./file.txt`, `../config.yml`, redirection paths like `> output.log`, or program names like `./tool` change meaning when CWD changes.
5. Distinguish directory-change effects within the **same shell session**, a **subshell/child process**, and a **script**.
6. Write scripts that know explicitly where files are read/written, handle paths with spaces, and restore the working location when needed.

**Scope:** Examples focus on Bash and PowerShell. The conceptual parts apply broadly across operating systems, while command syntax, program lookup, and path handling vary by shell, platform, and version.

## 2. CWD Is Session State, Not a File Attribute

The **current working directory** (CWD) is the directory a process uses as the starting point for many operations with **relative paths**. When you open a new shell, you are usually already standing in some directory. The shell lets you navigate without typing an absolute path every time.

Example project structure:

~~~text
/home/lan/project/                   (Unix example)
├── README.md
├── config/
│   └── app.yml
├── src/
│   ├── main.sh
│   └── helper.sh
└── logs/
    └── run.log
~~~

If CWD is `/home/lan/project`:

| Path used | Target when CWD = `/home/lan/project` |
|---|---|
| `README.md` or `./README.md` | `/home/lan/project/README.md` |
| `./config/app.yml` | `/home/lan/project/config/app.yml` |
| `src/main.sh` | `/home/lan/project/src/main.sh` |
| `../project/README.md` | Goes up to `/home/lan` then back into `project`. |
| `/home/lan/project/README.md` | Absolute path; does not depend on CWD. |

After running `cd src` (Bash), CWD becomes `/home/lan/project/src`. Now:

| Path written the exact same way | New target |
|---|---|
| `README.md` | `/home/lan/project/src/README.md`, which may **not exist**. |
| `./main.sh` | `/home/lan/project/src/main.sh`. |
| `../README.md` | `/home/lan/project/README.md`. |
| `../config/app.yml` | `/home/lan/project/config/app.yml`. |
| `/home/lan/project/README.md` | Still the original file because absolute paths do not depend on CWD. |

**CWD changes how relative paths are interpreted; it does not move files.** `README.md` stays in its old location. The path `README.md` simply no longer points to that file after CWD changes.

### 2.1. Common Symbols

| Symbol / term | How to understand it |
|---|---|
| `.` in a path | Current directory. |
| `..` in a path | Parent directory. |
| `./notes.txt` | File `notes.txt` relative to the current directory. |
| `../notes.txt` | File in the parent directory. |
| `/` on Unix | Root of the directory tree; paths starting here are absolute. |
| `C:\` on Windows | Root of drive C; not the same as Unix `/`. |
| `~` | Symbol commonly representing the home directory in an appropriate shell context, not synonymous with CWD. |
| `$HOME` | Typically represents the home directory in Bash; PowerShell also provides the automatic variable `$HOME`, though environment variable syntax differs. |
| `$PWD` in Bash | Shell-maintained variable for CWD, usually following the logical path. |
| `$PWD` in PowerShell | Automatic variable returning the current location object (`PathInfo`). |

**Do not confuse "current directory" with "PATH".** CWD is your current location; `PATH` is the list of directories used when searching for programs by **command name**. Changing CWD does not add the new directory to PATH.

## 3. Where Does CWD Live in the Execution Model?

~~~text
Terminal A                           Terminal B
    |                                     |
    v                                     v
Shell A (CWD = project/src)          Shell B (CWD = project)
    |                                     |
    | runs program                        | changes directory
    v                                     v
Child process (initially usually     Shell B (CWD = project/logs)
inherits CWD from Shell A)
    |
    +-- opens "./file.txt" relative to its own CWD
~~~

Each ordinary process has its own CWD state. When a shell launches an external program, the child process usually starts with the CWD passed/inherited from the parent shell. If the child process changes its CWD, that change **does not propagate back** to change the parent shell's CWD.

Changing directories in one terminal generally does not change the location of another open terminal. However, shells, applications, and integrated tools may actively synchronize locations via their own mechanisms; do not assume two terminals always share the same CWD.

### 3.1. Why Must `cd` Act on the Running Shell?

In Bash, `cd` is a **shell builtin**. If the shell simply spawned a child process named "cd" and that child changed its directory, once the child exited the parent shell would still be in the old spot. Therefore, `cd` must be executed by the shell processing the command so the current session's location changes.

PowerShell provides the `Set-Location` cmdlet to change the PowerShell session's location. The `cd` alias usually points to this cmdlet. An important difference is that PowerShell has **providers** such as FileSystem, Registry, and Environment, so a "location" can be a position inside a provider rather than a real directory on disk.

### 3.2. CWD Differs from the Script's Directory

Suppose you are in:

~~~text
/home/lan/project/
~~~

and run:

~~~bash
bash ./src/main.sh
~~~

Inside the script, `./config/app.yml` is usually resolved from the CWD **/home/lan/project**, not automatically from `/home/lan/project/src`. Where the script is **stored** and where the process is **standing** are two independent pieces of information. The same applies when running a PowerShell script from another directory.

## 4. Bash: Viewing, Changing, and Restoring the Current Directory

### 4.1. Basic Commands

~~~bash
pwd               # Print current directory.
cd /tmp           # Change to /tmp (if it exists and is accessible).
pwd               # Verify position after changing.
cd ..             # Go up to parent directory.
cd "$HOME"        # Go to home.
cd -              # Go back to previous directory; Bash usually prints the new location.
~~~

Not every system has `/tmp` with the exact same meaning. The lines above illustrate syntax in a Unix/Bash environment; when practicing, use a directory you have access permissions for.

In Bash, `cd` with no arguments usually changes to the user's home directory, if environment variables and configuration are valid:

~~~bash
cd
pwd
~~~

Common conventions:

| Bash | Meaning |
|---|---|
| `pwd` | Display CWD. |
| `cd ./folder` | Enter subdirectory `folder` relative to CWD. |
| `cd ../folder` | Go up to parent directory, then into `folder`. |
| `cd /absolute/path` | Use an absolute path. |
| `cd -` | Switch to the previous directory remembered by Bash in `OLDPWD`. |
| `cd "$HOME"` | Switch to the home stored in the variable. |
| `pushd ./folder` / `popd` | Enter a directory and later return using the **directory stack**. |

### 4.2. Quoting When Changing Directories

~~~bash
cd "/home/lan/my projects"
~~~

Quotes keep the entire path containing spaces as **one argument**. Do not write:

~~~bash
# Wrong when the directory name actually contains spaces:
cd /home/lan/my projects
~~~

In Bash, `my` and `projects` may be parsed as two separate arguments. For a path held in a variable, prefer:

~~~bash
target_dir="./my projects"
cd -- "$target_dir"
~~~

`--` tells Bash to stop reading options, preventing a path name starting with `-` from being mistaken for a `cd` flag. It does not replace quoting: quotes are still needed to preserve spaces and wildcard characters in the value.

**Distinguishing `~` from `"~"`:** in Bash, tilde expansion normally occurs only when `~` is unquoted in an eligible position. Thus `cd ~` typically goes home, whereas `cd "~"` may try to find a directory literally named `~`.

### 4.3. What If Changing Directories Fails?

~~~bash
cd -- "./not-existing" || {
  printf '%s\n' 'Cannot change directory' >&2
  exit 1
}
~~~

In a **Bash script**, if `cd` fails and is not checked, subsequent commands may still run in the **old CWD** and read/write the wrong files. Checking the status or using conditional chaining like `cd ... && command` helps prevent continuing under false assumptions.

Example when you only want to run one step in another directory:

~~~bash
( cd -- "./subproject" && pwd )
pwd
~~~

Parentheses in Bash create a **subshell**. `cd` inside the group only changes the subshell's location; the outer `pwd` still reports the parent shell's CWD. This is very useful for temporarily working in a subproject.

### 4.4. Logical and Physical Paths with Symbolic Links

In Bash, you may encounter:

~~~bash
pwd -L   # Show logical path, possibly retaining symbolic link names.
pwd -P   # Show physical path, resolving symbolic links.
cd -P ./linked-dir
~~~

When a directory is a symbolic link pointing elsewhere, the logical path you traversed may differ from the actual physical path. This affects `..` if you need exact physical semantics, especially when scripts follow links. For working inside ordinary directory trees, knowing that the two displays can differ is sufficient at this stage.

## 5. PowerShell: Location, FileSystem Provider, and Changing Directories

### 5.1. Basic Commands

~~~powershell
Get-Location                   # Check the PowerShell session's location.
Set-Location -Path './docs'    # Enter docs directory if it exists.
Get-Location                   # Verify the new location.
Set-Location -Path '..'        # Go up to the parent directory.
Set-Location -LiteralPath $HOME
~~~

PowerShell has the aliases `pwd` for `Get-Location` and `cd` for `Set-Location` in common configurations. When writing documentation/scripts, using explicit cmdlet names reduces ambiguity compared to commands of the same name on Unix.

| PowerShell | Meaning |
|---|---|
| `Get-Location` | Returns the current location object (`PathInfo`). |
| `$PWD.Path` | Extracts the path string from the current location object. |
| `Set-Location -Path './docs'` | Moves to the matching location; may process wildcards per provider. |
| `Set-Location -LiteralPath './my [draft] docs'` | Treats the path literally, protecting characters like square brackets. |
| `Set-Location -Path '..'` | Moves up to the parent location in the current provider. |
| `Push-Location -Path './docs'` | Saves current location onto the stack and switches into `docs`. |
| `Pop-Location` | Restores location from the directory/location stack. |

`Get-Location` returns an **object**, whereas `pwd` in Bash normally prints a path string. When you need to manipulate the path in PowerShell, use the appropriate property such as `(Get-Location).Path` or `$PWD.Path`.

### 5.2. Why Use `-LiteralPath`?

~~~powershell
Set-Location -LiteralPath './report [2026]'
Get-ChildItem -LiteralPath './summary [final].txt'
~~~

In PowerShell, many cmdlets treat `-Path` as a pattern that may contain wildcards. Characters `[` and `]` can be interpreted with pattern semantics. If a directory/file name contains those characters and you want to target that exact existing name, `-LiteralPath` is usually the right choice.

Paths with spaces still need quoting:

~~~powershell
$target = './my projects'
Set-Location -LiteralPath $target -ErrorAction Stop
~~~

`-ErrorAction Stop` turns a cmdlet's non-terminating error into a terminating error catchable by `try/catch`, useful for scripts that must halt subsequent steps if changing directories fails.

### 5.3. A PowerShell Location Is Not Always a Disk Directory

PowerShell has **providers** that expose path-like interfaces even for data outside the filesystem. For example:

~~~powershell
Get-PSDrive
Get-Location
~~~

Providers can represent `Env:` or `Alias:` as path-structured data stores. Thus `Set-Location Env:` (in an appropriate session) can switch PowerShell's location to the Environment provider—it does not mean the process is standing in a physical directory named `Env:` on disk.

When invoking external programs, filesystem APIs and PowerShell providers may handle locations differently. For scripts that call native tools, work with an explicit filesystem path such as `C:\work\project` on Windows or `/home/lan/project` on Unix, and verify the location before running.

### 5.4. Returning Safely to the Previous Location

~~~powershell
Push-Location -Path './subproject' -ErrorAction Stop
try {
    Get-Location
    # Perform intended work inside subproject.
}
finally {
    Pop-Location
}
~~~

`try/finally` ensures `Pop-Location` executes when the `try` block finishes or throws an error. Place `Pop-Location` in `finally` **only after** `Push-Location` has succeeded, so you do not pop an unrelated location from the stack.

## 6. Real Effects of Changing Directories

The same command or path can yield different results solely because the CWD differs. The table below illustrates these effects:

| Operation | When CWD = `project` | After changing to `project/src` |
|---|---|---|
| Open `./config/app.yml` | Points to `project/config/app.yml`. | Points to `project/src/config/app.yml`, which may not exist. |
| Write `> output.log` | Creates/writes `project/output.log`. | Creates/writes `project/src/output.log`. |
| Read `../README.md` | Points to a file in the **parent directory of project**. | Points to `project/README.md`. |
| Run `./tool` | Looks for `project/tool`. | Looks for `project/src/tool`. |
| List `.` | Lists contents of `project`. | Lists contents of `project/src`. |
| Run a script via absolute path | The script path still points to the right script. | The script path still points to the right script, but relative files **inside the script** still depend on the actual CWD. |

### 6.1. File Read and Write Operations

Suppose a Bash script has the line:

~~~bash
printf '%s\n' 'started' > run.log
~~~

`run.log` is resolved according to the CWD when the redirection executes. If the script runs from an unexpected directory, the log file may be created **in the wrong place**, or fail due to missing permissions. The same issue appears with:

~~~bash
cat ./input.txt
grep -F 'READY' ./status.txt
~~~

and PowerShell:

~~~powershell
Get-Content -LiteralPath './input.txt'
Set-Content -LiteralPath './run.log' -Value 'started'
~~~

**Only relative paths depend on CWD.** Absolute paths have their own anchor, though they can still be affected by permissions, symbolic links, mounts, drives, or file existence.

### 6.2. Finding Programs to Run: CWD Is Not PATH

In Bash:

~~~bash
./tool
tool
~~~

- `./tool` is a **relative path** to a program in the CWD; the shell does not need to scan the PATH directory list to find this name.
- `tool` is a command name without `/`; the shell resolves it across builtins, functions, aliases, or directories in PATH, depending on configuration.

On a typical Unix system, merely having a program in the current directory **does not mean** typing `tool` will find it; you need `./tool` or an appropriate path. Adding `.` to PATH to automatically search the CWD creates a risk of accidentally running an unintended program of the same name, so do not use it as a default fix.

In PowerShell, for a script in the current directory, the explicit syntax is:

~~~powershell
./script.ps1
~~~

PowerShell normally requires specifying a path such as `./` or `.\` when running scripts/programs from the CWD to prevent unexpectedly resolving programs from elsewhere. Execution still depends on permissions, execution policy, and the actual program.

### 6.3. Glob/Wildcards Change the Selected Set of Files

In Bash:

~~~bash
printf '%s\n' ./*.txt
~~~

The expression `./*.txt` is expanded by Bash based on `.txt` files in the **current directory** (specific behavior depends on glob settings). Changing CWD changes the resulting set.

In PowerShell:

~~~powershell
Get-ChildItem -Path './*.txt'
~~~

The cmdlet/provider interprets wildcards in `-Path` relative to the current location. If you want a file whose name contains `*` or `[`, use `-LiteralPath` where supported.

### 6.4. Running Multiple Commands Sequentially

~~~bash
cd ./src
cat ./config.yml
~~~

The second line looks for `config.yml` inside `src`, not in the directory where you stood before the first line. If `cd` fails, the shell may continue executing the next line in the **old** location. Always check the directory-change status.

~~~bash
cd -- "./src" && cat "./config.yml"
~~~

The `&&` form ensures `cat` is called only if `cd` succeeds; if you want to preserve the parent session's CWD, wrap the group in a subshell:

~~~bash
( cd -- "./src" && cat "./config.yml" )
~~~

PowerShell can write:

~~~powershell
Set-Location -LiteralPath './src' -ErrorAction Stop
Get-Content -LiteralPath './config.yml'
~~~

However, if you need to work temporarily and restore the location, use `Push-Location` / `Pop-Location` with `try/finally`.

## 7. Change Boundaries: Parent Shell, Child Shell, Functions, and Scripts

This is the part that most often causes confusion in automation.

### 7.1. Bash: Changing Directories in an Interactive Session

~~~bash
pwd
cd -- "./project"
pwd
~~~

`cd` runs in the current shell session, so the subsequent `pwd` reflects the new location.

### 7.2. Bash: A Subshell Does Not Change the Parent Shell's CWD

~~~bash
pwd
( cd -- "./project" && pwd )
pwd
~~~

The two `pwd` calls outside the parentheses show the same parent shell CWD, assuming no other changes occurred. `cd` inside affects only the subshell.

### 7.3. Bash: Scripts Run as Child Processes

Suppose `change-dir.sh` contains:

~~~bash
#!/usr/bin/env bash
cd -- "/tmp" || exit 1
pwd
~~~

Run:

~~~bash
bash ./change-dir.sh
pwd
~~~

The script runs in a child Bash process; its `cd` to `/tmp` **does not change the parent shell's CWD**. Conversely, if you **source** the script with `. ./change-dir.sh` or `source ./change-dir.sh`, its commands execute in the current shell and can change the active session's CWD.

**Be careful with sourcing:** sourcing an untrusted script also executes its commands directly in your current shell, affecting variables, functions, location, and other state. Only source files you trust and understand.

### 7.4. PowerShell: Session Location vs. Separate Process

`Set-Location` changes the location of the PowerShell session executing the command; functions and scripts running in the same session can affect session location in ways you need to control. For temporary operations, save/restore the location via the stack or `try/finally`, rather than assuming a script restores it automatically.

When launching a **separate PowerShell process** from another process (e.g., running `pwsh -File ...`), changing CWD inside the child process does not change the parent process's CWD. This is an OS process boundary, distinct from script variable scoping within the same session.

### 7.5. Functions and Command Grouping

A **Bash function** running in the current shell can change the caller's CWD:

~~~bash
enter_project() {
    cd -- "./project" || return
}
~~~

A command in a subshell grouped with `(...)` does not. Choose the mechanism based on the goal: **actually move the caller** or **just run an operation in another directory momentarily**.

## 8. CWD and Script Path: Two Types of Anchors

Suppose we have the project tree:

~~~text
project/
├── data/
│   └── input.txt
└── scripts/
    └── import.sh
~~~

You are standing in `project` and run:

~~~bash
bash ./scripts/import.sh
~~~

If `import.sh` contains:

~~~bash
cat ./data/input.txt
~~~

the operation may succeed when CWD is `project`. However, if an automated runner starts in `project/scripts` and runs the script, `./data/input.txt` will point to `project/scripts/data/input.txt`, where the file may not exist.

### 8.1. Three Design Strategies

| Strategy | Approach | When appropriate |
|---|---|---|
| **Accept absolute path** | Caller supplies `/path/to/input.txt` or `C:\work\input.txt`. | Tools processing files from arbitrary locations. |
| **Accept project root** | Script accepts `--workspace` or `Workspace` and joins subpaths from that root. | Workflows involving multiple related files inside a workspace. |
| **Derive script directory** | Use shell mechanisms to locate where the script lives, then build paths from it. | Config files or resources packaged alongside the script. |

No single strategy fits every case. The key is to **choose a clear anchor** and use it consistently, instead of relying on the caller's incidental CWD.

### 8.2. Bash: Script Paths and Their Limitations

In a Bash script, `$0` typically represents the script's name/invocation, though it may be a relative path and is insufficient to determine the script's location in every situation. Bash provides the `BASH_SOURCE` array to access script/function source info; however, obtaining an accurate physical path still requires accounting for symbolic links, sourcing, and the environment.

Illustrative example of getting the directory containing a script file **in a simple scenario**, without handling all symbolic link edge cases:

~~~bash
#!/usr/bin/env bash
script_dir=$(cd -- "$(dirname -- "$0")" && pwd -P) || exit 1
printf 'Script directory: %s\n' "$script_dir"
~~~

This snippet assumes `$0` points to the script file in a way that `dirname` can determine the running script's directory. If the script is invoked via PATH, sourced, or involves symlinks, evaluate further rather than treating this as a universal recipe.

### 8.3. PowerShell: `$PSScriptRoot` and `$PWD`

In a `.ps1` file:

~~~powershell
Write-Output "Working location: $($PWD.Path)"
Write-Output "Script directory: $PSScriptRoot"

$inputPath = Join-Path -Path $PSScriptRoot -ChildPath '../data/input.txt'
Get-Content -LiteralPath $inputPath
~~~

`$PSScriptRoot` represents the directory containing the executing script in a valid script context. `$PWD` represents the session's current location. `Join-Path` combines path segments but **does not guarantee the file exists**. When reading an actual file, use `Test-Path`, `Get-Item`, or read operations with error handling as needed.

## 9. Designing Scripts Independent of Incidental CWD

A reliable script should make clear which location it relies on. If it accepts a workspace path argument, verify that it exists and is a directory before use. There are two approaches: **do not change CWD** and always operate via normalized root paths, or **change CWD in a controlled way** and restore it when returning to the prior session.

### 9.1. Bash: Run Work in a Subshell to Preserve the Caller's CWD

Example file `inspect-workspace.sh`:

~~~bash
#!/usr/bin/env bash
# Run: bash inspect-workspace.sh "/path/to/project"

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s WORKSPACE_DIR\n' "$0" >&2
    exit 2
fi

workspace_dir=$1

if [ ! -d "$workspace_dir" ]; then
    printf 'Not a directory: %s\n' "$workspace_dir" >&2
    exit 1
fi

(
    cd -- "$workspace_dir" || exit 1
    printf 'Inspecting: %s\n' "$PWD"

    if [ -f './README.md' ]; then
        printf '%s\n' 'README.md exists'
    else
        printf '%s\n' 'README.md not found in this workspace'
    fi

    # The relative paths above are now anchored at workspace_dir.
)
~~~

Because the work block is inside `(...)`, the `cd` inside does not affect the parent shell's CWD, even if this script were sourced in the current session. The script checks the directory-change status before reading the file.

In the snippet above, if `workspace_dir` is a relative path, it is resolved from the CWD **before** changing; that is intentional because the argument was provided by the caller. To run reliably from multiple places against the same data, the caller should pass an absolute path or a defined project root.

### 9.2. PowerShell: Validate Location and Restore Afterward

Example file `Inspect-Workspace.ps1`:

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Workspace
)

if (-not (Test-Path -LiteralPath $Workspace -PathType Container)) {
    [Console]::Error.WriteLine("Not a directory: $Workspace")
    exit 1
}

$previousLocation = Get-Location

try {
    Set-Location -LiteralPath $Workspace -ErrorAction Stop
    Write-Output "Inspecting: $($PWD.Path)"

    if (Test-Path -LiteralPath './README.md' -PathType Leaf) {
        Write-Output 'README.md exists'
    }
    else {
        Write-Output 'README.md not found in this workspace'
    }
}
catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    throw
}
finally {
    Set-Location -LiteralPath $previousLocation.Path -ErrorAction Stop
}
~~~

**Error handling note:** in the example above, `finally` executes to restore the location even if an error is thrown inside `try`. In real scripts, if the initial location is a special provider or a drive gets disconnected mid-run, restoring the location can also fail and requires appropriate handling. When managing multiple nested location changes, `Push-Location` and `Pop-Location` are often more convenient than a single variable.

## 10. Common Errors and How to Diagnose Them

### 10.1. "File Exists, Yet the Command Says Not Found"

Ask yourself: **where is the command looking for the file relatively?** Check CWD, then compare against the directory actually containing the file.

~~~bash
pwd
ls -l -- "./config.yml"
~~~

~~~powershell
Get-Location
Get-Item -LiteralPath './config.yml' -ErrorAction Stop
~~~

If the file is in the parent directory, change the path to `../config.yml` or switch to the proper absolute path.

### 10.2. "Script Works Manually, Fails in CI/Cron/Scheduler"

An automated task may launch with a different CWD than your terminal. For example, CI configurations, cron, Windows Task Scheduler, IDEs, and service processes each have their own initial directory selection. Do not guess where it starts; log the CWD at the start of the run, check the job's **working directory** setting, and use an explicit root path.

### 10.3. "Command Worked Before `cd`, Then Stopped Working"

If you called `./tool`, changing CWD makes it point to a different file. If you called `tool` without `/`, command resolution depends on PATH, aliases, functions, or cmdlets. In Bash, check:

~~~bash
pwd
command -v tool
~~~

In PowerShell, check:

~~~powershell
Get-Location
Get-Command tool -ErrorAction SilentlyContinue
~~~

Do not blindly edit PATH when the error may simply be calling the wrong relative path.

### 10.4. "Changing Directories Had No Effect After the Script Ended"

In Bash, running a script as a child process differs from sourcing it into the active shell. A child script cannot change the parent shell's CWD. If your intent is to **move the interactive session**, type `cd` directly or call a function defined in that session; do not expect a child script to alter the parent shell.

### 10.5. "Changing Directories Failed, Yet the Task Still Wrote Files"

In Bash, you might forget to check the exit status of `cd`. In PowerShell, you might mishandle a non-terminating error or omit `-ErrorAction Stop` in a script. When changing directories is a required step, treat its failure as a **halt condition**, especially before file-writing commands.

### 10.6. "Directory Names Contain Spaces or `[` / `]` Characters"

Always quote Bash paths stored in variables:

~~~bash
cd -- "$target_dir"
~~~

In PowerShell, use `-LiteralPath` if a name contains characters that could be interpreted as wildcards:

~~~powershell
Set-Location -LiteralPath $targetDir -ErrorAction Stop
~~~

Quoting and literal paths solve **two layers of problems**: quoting preserves argument boundaries; literal path preserves literal filename interpretation.

### 10.7. "`pwd` Prints a Different Name Than the Physical Path"

The path may traverse a symbolic link. Bash has `pwd -L` / `pwd -P`. In PowerShell, `Resolve-Path` resolves an existing path through the provider; symbolic link interpretation and display depend on platform and version. Do not compare a logical path string with a physical path and conclude they are different files without checking links.

## 11. Bash Lab: Observing the Effects of Changing CWD

**Preparation:** choose a working directory where you have write permission. Ensure a `cwd-lab` directory **does not yet exist** there; the lab creates fresh sample data. Run the entire block in Bash; admin privileges are not required. The outer parentheses keep your interactive session's CWD safe if any step fails.

~~~bash
(
# 1. Record the starting location.
starting_dir=$PWD
printf 'Start: %s\n' "$starting_dir"

# 2. Create the workspace and subdirectories.
mkdir -- cwd-lab || exit 1
cd -- cwd-lab || exit 1
mkdir -- docs logs || exit 1
printf '%s\n' 'demo input' > docs/input.txt

# 3. Read data from the lab root.
pwd
cat ./docs/input.txt

# 4. Enter docs, observe the same relative path.
cd -- docs || exit 1
pwd
cat ./input.txt
cat ../docs/input.txt

# 5. Write to logs using a path from docs.
printf '%s\n' 'processed' > ../logs/output.txt

# 6. Return to the lab root, verify where the file was actually created.
cd .. || exit 1
pwd
cat ./logs/output.txt

# 7. Try changing directories temporarily in a subshell.
( cd -- ./logs && printf 'Inside subshell: %s\n' "$PWD" )
printf 'Outside subshell: %s\n' "$PWD"

# 8. Restore the exact starting location.
cd -- "$starting_dir" || exit 1
pwd
)
~~~

**What to observe:**

- At the lab root, `./docs/input.txt` reads `demo input`.
- Inside `cwd-lab/docs`, both `./input.txt` and `../docs/input.txt` point to the same file in the lab.
- `output.txt` actually resides in `cwd-lab/logs` because `..` is evaluated from `docs`.
- Inside the subshell, `$PWD` is `cwd-lab/logs`; after the subshell exits, the parent shell's `$PWD` is still `cwd-lab`.
- At the final step, you return to the pre-lab location by saving `starting_dir`; the outermost parentheses also guarantee the parent shell is not moved.

**If the lab hits an error:** check your CWD with `pwd` before typing the next command. Do not try to fix it by recursively deleting a path before verifying your current location.

### 11.1. Mini-Lab: Paths with Spaces

Run while standing at the lab root directory (if you already finished the lab, `cd` back into `cwd-lab` first):

~~~bash
mkdir -- "folder with spaces"
( cd -- "folder with spaces" && pwd )
pwd
~~~

Try explaining in your own words: what did quotes do to argument boundaries? If you replace the directory name with a variable, how should you quote the variable?

## 12. PowerShell Lab: Session Location and Relative Paths

**Preparation:** open PowerShell in a writable directory that does not yet have a `cwd-lab` subdirectory. This is an **alternative branch** to the Bash lab; do not run both branches on the same directory tree without checking existing data.

~~~powershell
# 1. Record the starting location.
$startingLocation = Get-Location
Write-Output "Start: $($startingLocation.Path)"

# 2. Create sample directories.
New-Item -ItemType Directory -Path './cwd-lab' -ErrorAction Stop | Out-Null
Set-Location -LiteralPath './cwd-lab' -ErrorAction Stop
New-Item -ItemType Directory -Path './docs' -ErrorAction Stop | Out-Null
New-Item -ItemType Directory -Path './logs' -ErrorAction Stop | Out-Null
Set-Content -LiteralPath './docs/input.txt' -Value 'demo input'

# 3. Observe paths from the lab root.
Get-Location
Get-Content -LiteralPath './docs/input.txt'

# 4. Enter docs and read the file via two relative paths.
Set-Location -LiteralPath './docs' -ErrorAction Stop
Get-Location
Get-Content -LiteralPath './input.txt'
Get-Content -LiteralPath '../docs/input.txt'

# 5. Write a file in logs using a relative path from docs.
Set-Content -LiteralPath '../logs/output.txt' -Value 'processed'

# 6. Return to the lab root and verify the file.
Set-Location -LiteralPath '..' -ErrorAction Stop
Get-Location
Get-Content -LiteralPath './logs/output.txt'

# 7. Try Push/Pop to preserve session location.
Push-Location -Path './logs' -ErrorAction Stop
try {
    Write-Output "Inside: $($PWD.Path)"
}
finally {
    Pop-Location
}
Write-Output "Outside: $($PWD.Path)"

# 8. Restore the starting location.
Set-Location -LiteralPath $startingLocation.Path -ErrorAction Stop
Get-Location
~~~

**What to observe:** `input.txt` is inside `docs`, and `output.txt` is inside `logs`. `Get-Location` changes when `Set-Location` is called. `Push-Location` / `Pop-Location` lets you temporarily enter `logs` and return to the lab root, even if work inside the `try` block throws an error.

### 12.1. Mini-Lab: Directory Names Containing Square Brackets

Run while standing in the lab root directory:

~~~powershell
New-Item -ItemType Directory -Path '.' -Name 'report [final]' -ErrorAction Stop | Out-Null
Set-Location -LiteralPath './report [final]' -ErrorAction Stop
Get-Location
Set-Location -LiteralPath '..' -ErrorAction Stop
~~~

Try explaining why `-LiteralPath` is a better choice than `-Path` when the actual name contains `[` and `]`. If the creation command encounters an existing-name conflict, verify first rather than overwriting or deleting unfamiliar data.

## 13. Comprehension Exercises and Answers

### Questions

1. What is CWD? Does it belong to a file, a directory, or a process/session?
2. When CWD is `project/src`, where does `../config/app.yml` point?
3. Does running `cd logs` move the `logs` directory?
4. If Bash is in `project` and calls `bash scripts/task.sh`, from where is `./data/input.txt` inside the script normally resolved?
5. Why can't `bash change-dir.sh` change the parent Bash terminal's CWD after it finishes?
6. In Bash, what syntax lets you run inside a subdirectory without leaving a CWD change in the parent shell?
7. In PowerShell, what kind of information is `$PWD`? How do you get the path as a string?
8. What does `-LiteralPath` help with when a directory name contains `[` and `]`?
9. Why shouldn't you conclude "the script can't run because PATH is wrong" when invoking `./script.sh`?
10. Why is `Set-Location -ErrorAction Stop` useful in a script with `try/catch`?
11. Give one scenario where `> output.log` creates the log in the wrong directory.
12. Explain the difference between `$PSScriptRoot` and `$PWD` in a PowerShell script file.

### Suggested Answers

1. CWD is the current location used by a shell/process when resolving many relative paths; it is execution state, not a file attribute.
2. `project/config/app.yml`; `..` goes up from `src` to `project`.
3. No. It only changes the shell session's location to the existing `logs` directory if the command succeeds.
4. From `project`, assuming that is the launching process's CWD and the script does not change CWD before the read command.
5. Because the script runs in a child process with its own CWD; a child process does not modify the parent process's CWD.
6. Use a subshell, e.g., `( cd -- './subproject' && pwd )`.
7. `$PWD` is a location object; `$PWD.Path` retrieves the path property.
8. It prevents the provider/cmdlet from interpreting the path as a wildcard pattern, targeting the exact literal name.
9. `./script.sh` points relative to the CWD, so changing CWD can make the path point to a different file; permission errors or interpreter issues are separate possibilities.
10. So a directory-change error is thrown and the script can halt execution rather than accidentally continuing in the old CWD.
11. A job runs from the scheduler's default directory instead of the project root; `output.log` is written to the job directory rather than the script's directory.
12. `$PSScriptRoot` represents the directory containing the script in an appropriate script context, while `$PWD` is the session's current location at runtime.

## 14. Checks Before Running CWD-Dependent Commands

For any command snippet that opens/writes files using relative paths, you should be able to answer these questions:

| Check question | Corresponding action |
|---|---|
| **Which shell is executing?** | Confirm Bash vs. PowerShell before using shell-specific syntax. |
| **What is the exact CWD?** | Bash: `pwd`; PowerShell: `Get-Location`. |
| **Where is the relative path anchored?** | Mentally join CWD + path; use `..` intentionally. |
| **Does the name have spaces/wildcards?** | Bash: quote the path; PowerShell: consider `-LiteralPath`. |
| **Could changing directories fail?** | Bash: check exit status; PowerShell: use `-ErrorAction Stop` when appropriate. |
| **Do you need to return to the prior location?** | Bash: subshell or save CWD; PowerShell: Push/Pop and `try/finally`. |
| **Where is the script invoked from?** | Distinguish CWD from the script's directory; design a path anchor. |
| **Which file is the command about to write to?** | Verify the target before using `>`, `Set-Content`, or delete/overwrite operations. |

**Takeaway:** `cd` and `Set-Location` change the starting point for subsequent relative paths. Therefore, simply changing CWD can cause the exact same command line to read a different file, write logs elsewhere, select a different set of files, or no longer find a script. Reliable automation starts with explicitly confirming the CWD, checking the result of directory changes, and choosing a consistent path anchor.
