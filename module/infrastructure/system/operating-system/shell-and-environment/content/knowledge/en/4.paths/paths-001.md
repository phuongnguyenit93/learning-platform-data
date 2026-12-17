# Absolute Paths and Relative Paths

When working with a shell, a command often needs to know **where to read a file, which directory to write results to, or which program to run**. We provide that location using a *path*. The two most common representations are an **absolute path** and a **relative path**.

The difference is not just `/` or `\`: a relative path must be interpreted from a **reference point**, usually the *current working directory (CWD)*; an absolute path has a starting point defined by the conventions of the system or path provider. Understanding this helps you use `cd`, `pwd`, `PATH`, quoting, scripts, pipelines, and exit codes properly on Bash, PowerShell, Linux, macOS, and Windows.

## 1. How Do Paths Describe Locations?

Suppose we have an illustrative directory tree on a Unix-like system:

~~~text
/home/lan/
├── projects/
│   └── shop/
│       ├── README.md
│       ├── data/
│       │   └── customers.csv
│       ├── scripts/
│       │   └── report.sh
│       └── reports/
└── downloads/
    └── import.csv
~~~

If you are working in `/home/lan/projects/shop`, you can refer to the same file in two ways:

- **Absolute:** `/home/lan/projects/shop/data/customers.csv`.
- **Relative:** `data/customers.csv` or `./data/customers.csv`.

The first path starts from the **root directory** `/`. The second path is interpreted from the **CWD** of the process running the command. In this example, both point to `customers.csv`.

Note: a path-like string **does not guarantee** that the file exists, that you have access permissions, or that it is actually a file rather than a directory. To verify, use inspection tools and check the result of the operation.

## 2. Absolute Paths

On Linux and many Unix-like systems, an absolute path typically **starts with `/`**:

~~~text
/etc/hosts
/var/log/app.log
/home/lan/projects/shop/data/customers.csv
~~~

The leading `/` is the **root directory**. An absolute path does not need to rely on the CWD to locate a position within the same filesystem namespace; therefore, changing the CWD with `cd` does not change the meaning of that path.

Example in Bash:

~~~bash
# The two commands below both reference /etc/hosts,
# regardless of the current working directory (on a system that has this file).
cat /etc/hosts
cd /tmp
cat /etc/hosts
~~~

**Absolute does not mean invariant across machines.** `/home/lan/...` may only exist on Lan's machine; containers, WSL, or SSH servers have different directory trees. An absolute path can also traverse symbolic links, mount points, or modified volumes; the term "absolute" only refers to the starting point when resolving a path.

### Absolute Paths on Windows

On Windows, an absolute filesystem path typically has a **drive letter and root separator**:

~~~text
C:\Users\Lan\Documents\report.txt
D:\work\project\data.csv
~~~

A network path can use **UNC** (*Universal Naming Convention*) format:

~~~text
\\fileserver\shared\reports\2026.csv
~~~

These are path forms with a complete starting point. Windows has many rules regarding drives, UNC, and device paths; you should not mechanically take a Linux `/home/...` pattern and replace `/` with `\`.

In PowerShell, you can also work with **PSDrives/providers** such as filesystem, registry, or certificate store. Therefore, a PowerShell path can refer to a **provider item**, not just a physical file. This lesson focuses on **filesystem paths**; when operating on other providers, apply the corresponding rules.

## 3. Relative Paths

A relative path does not specify the full location from the root; it needs a **base directory** to resolve. For most filesystem commands in a shell, that base is the **CWD of the process executing the command**.

Suppose Bash is currently at `/home/lan/projects/shop`:

~~~bash
pwd
# /home/lan/projects/shop

cat data/customers.csv
cat ./data/customers.csv
cat ../shop/data/customers.csv
~~~

In the example directory tree, all three `cat` commands reference the same file. If you change the CWD:

~~~bash
cd /home/lan
cat data/customers.csv
~~~

The last command now looks for `/home/lan/data/customers.csv`, **not** `/home/lan/projects/shop/data/customers.csv`. If the new file does not exist, `cat` will report an error and return a non-zero exit code.

### Single Dot `.` and Double Dot `..`

| Symbol | Meaning in a path | Example with CWD `/home/lan/projects/shop` |
| --- | --- | --- |
| `.` | Current directory | `./README.md` → `/home/lan/projects/shop/README.md` |
| `..` | Parent directory | `../shop/README.md` → the same `README.md` file |
| `./data` | `data` directory under CWD | `/home/lan/projects/shop/data` |
| `../..` | Go up two levels | `/home/lan` |
| `../../downloads/import.csv` | Go up two levels then into `downloads` | `/home/lan/downloads/import.csv` |

`.` and `..` are **path components**, not Bash-specific commands. In the shell, `cd ..` is an operation that changes the CWD to the parent directory; `./report.sh` is a relative path pointing to a program in the current directory.

Note: `..` is resolved by the operating system according to the actual filesystem and can be affected by symbolic links, shell policies, and path state. When you need to know the physical location, use inspection tools rather than just concatenating strings and stripping `..` segments.

## 4. CWD: The Key to Relative Paths

Each process typically has its own working directory state. When a shell launches a program, that program normally **inherits the CWD at the time it is launched**. Changing the CWD in one shell **does not automatically change** the CWD of another open shell tab.

In Bash:

~~~bash
pwd           # Check current CWD.
cd /tmp       # Change CWD of the current shell.
pwd           # Usually prints /tmp.
cd -          # Return to previous directory if OLDPWD is set.
~~~

In PowerShell:

~~~powershell
Get-Location
Set-Location -Path $HOME
Get-Location

# Aliases pwd and cd can be used, but full names are clearer in scripts.
~~~

On systems using PowerShell providers, `Get-Location` is PowerShell's working location in the current provider. When a native program needs a filesystem directory, pay attention to the interaction between the PowerShell location and the process-level working directory.

### Example: Running the Same Command in Two Places

Suppose there is a file `data/customers.csv` inside the project:

~~~bash
# Tab A
cd /home/lan/projects/shop
cat data/customers.csv

# Tab B (a different shell)
cd /home/lan
cat data/customers.csv
~~~

Tab A may succeed while Tab B may fail. **The command is identical, but the CWD differs**, so the relative path points to a different location. This explains many "the command runs in my terminal but fails in the IDE or CI" errors.

## 5. Comparing Absolute and Relative Paths

| Criterion | Absolute | Relative |
| --- | --- | --- |
| Starting point | Filesystem root, drive/UNC, or convention-appropriate root | Base directory, usually CWD |
| CWD dependency | No, within the same filesystem namespace | Yes |
| Conciseness | Can be long and tied to environment | Usually short when working inside a project |
| Portability across machines | Can be poor if containing specific username, mount point, or drive | Better when anchored to a defined project location |
| Predictability | Easier to know target if environment is clear | Requires controlling CWD before running |
| Reasonable use cases | Fixed system path configs, logs, resolved paths | Scripts and docs tied to a project, navigating nearby files |

Neither option is always better. A script can use **relative paths within the project** while converting them to absolute paths **from a defined project root directory** before invoking programs. This approach keeps the project portable while avoiding dependence on wherever the user happens to be standing.

## 6. Bash: `~`, the `HOME` Variable, and Separators

In Bash, an unquoted `~` at the beginning of a word can be expanded by the shell into the user's home directory:

~~~bash
cd ~
printf 'Home: %s\n' "$HOME"
cd ~/projects
~~~

`~` **is not a filesystem root character**. It is the shell's *tilde expansion* syntax. For example:

~~~bash
printf '%s\n' ~
printf '%s\n' "~"
~~~

The first line might print `/home/lan`, while the second line prints the literal `~` character because it is quoted and tilde expansion does not occur. When writing scripts, `"$HOME/projects"` usually expresses getting the home directory from the environment variable more clearly, provided `HOME` is set properly.

One distinction to keep in mind:

~~~bash
# Bash does not treat backslash as a Unix path separator.
cd ./data

# Backslash in Bash syntax also serves to escape the next character.
# Therefore you cannot assume ".\data" works as in Windows PowerShell.
~~~

On Unix-like systems, `/` is the path separator. `\` can be a valid character in a filename, but when typing unquoted shell commands it typically acts as an escape character.

## 7. Windows: Drives, Drive-Relative Paths, and UNC

On Windows, there are strings that **look absolute** yet still require context to resolve:

| Example | Type | Meaning |
| --- | --- | --- |
| `C:\work\file.txt` | Drive-absolute | From the root of drive C |
| `D:\data\input.csv` | Drive-absolute | From the root of drive D |
| `\\server\share\file.txt` | Absolute UNC | File on a network share |
| `.\data\input.csv` | Relative | Under the current working directory |
| `..\logs\app.log` | Relative | Go up to parent directory then into `logs` |
| `data\input.csv` | Relative | Under CWD |
| `C:work\file.txt` | **Drive-relative** in Win32 semantics | Relative to the current directory of drive C, not equivalent to `C:\work\file.txt` |
| `\work\file.txt` | **Rooted** to current drive | Has the drive root but lacks the drive name; not always a fully qualified path |

PowerShell adds **PSDrive** semantics. How a string like `C:work` resolves depends on the PowerShell/provider context and should not be used when you need a reliable absolute filesystem path. For cross-environment scripts, prefer accepting explicit paths, verifying the provider/drive, and constructing paths with appropriate tools.

PowerShell example:

~~~powershell
# Check CWD.
Get-Location

# Build a child path by joining components.
$inputPath = Join-Path -Path (Get-Location).Path -ChildPath 'data\input.csv'

# Only operate when the file actually exists.
if (Test-Path -LiteralPath $inputPath -PathType Leaf) {
    Get-Content -LiteralPath $inputPath
} else {
    Write-Error "File not found: $inputPath"
}
~~~

`Join-Path` combines components according to the provider's rules. `-LiteralPath` ensures characters like `[` or `]` in the name are treated as literal characters rather than wildcard patterns.

Windows and PowerShell often accept `/` in many filesystem scenarios, though how each native program handles it may vary. Use the path format supported by **the specific tool receiving the argument**, especially when crossing into WSL, Git Bash, or containers.

## 8. Path to a Script Differs from CWD When Running the Script

A very common mistake is assuming that running `/somewhere/run.sh` automatically changes the CWD to the directory containing `run.sh`. **That is not true under normal circumstances.**

Suppose:

~~~text
/home/lan/projects/shop/
├── scripts/
│   └── report.sh
└── data/
    └── customers.csv
~~~

Hypothetical content of `scripts/report.sh`:

~~~bash
#!/usr/bin/env bash
cat data/customers.csv
~~~

If run from the project root:

~~~bash
cd /home/lan/projects/shop
bash scripts/report.sh
~~~

Then `data/customers.csv` is looked up from the project root and can succeed. However, if called from another directory using an absolute path:

~~~bash
cd /tmp
bash /home/lan/projects/shop/scripts/report.sh
~~~

The child shell running the script **inherits the CWD `/tmp`**; therefore `cat` looks for `/tmp/data/customers.csv`. Using an absolute path to **invoke the script** does not automatically fix relative paths **inside the script**.

### Two Correct Strategies

**Strategy A — Explicitly define the required CWD.** For example, a build tool must be invoked from the project root. The script must validate this condition before operating:

~~~bash
#!/usr/bin/env bash

if [ ! -f ./data/customers.csv ]; then
    printf 'Please run this script from the project root directory.\n' >&2
    exit 2
fi

# Remaining commands can use paths relative to the project root.
~~~

**Strategy B — Resolve paths relative to the script's location** when the script needs to run from any CWD. In Bash, `BASH_SOURCE` can be used to find the directory containing the script file:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

# Bash-specific: get the script file's directory and convert it to a physical
# absolute path; script_dir is computed in a subshell so it does not change
# the executing shell's CWD.
script_dir=$(
    cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
    pwd -P
)

# From scripts/, go up one level to reach project root.
project_root=$(cd -- "$script_dir/.." && pwd -P)
input_file="$project_root/data/customers.csv"

if [ ! -f "$input_file" ]; then
    printf 'Missing input file: %s\n' "$input_file" >&2
    exit 2
fi

cat -- "$input_file"
~~~

This example uses **Bash**, not POSIX `sh`; the `dirname` and `cat` utilities must be available. If the script file itself is a symbolic link, `BASH_SOURCE[0]` reflects the path used to reference the script rather than necessarily the target file path; resolving complex symlinks requires a separate strategy. This approach assumes `dirname` returns a path accessible from the initial CWD, and that the project layout matches the example.

In PowerShell scripts, the automatic variable `$PSScriptRoot` is typically the directory containing the currently running script and is well-suited for building paths bundled with the script:

~~~powershell
# Inside a .ps1 script.
$projectRoot = Split-Path -Parent $PSScriptRoot
$inputFile = Join-Path -Path $projectRoot -ChildPath 'data\customers.csv'

if (-not (Test-Path -LiteralPath $inputFile -PathType Leaf)) {
    throw "Missing input file: $inputFile"
}

Get-Content -LiteralPath $inputFile
~~~

`$PSScriptRoot` is meaningful in a script/module context, unlike typing line-by-line at an interactive prompt. In interactive PowerShell, `Get-Location` is the direct way to query the CWD. Across all platforms, the path to the script file and the CWD are **two independent sources of information** to choose from based on requirements.

## 9. Quoting: Preserving a Path Containing Spaces

The shell parses syntax **before the program receives arguments**. A path containing spaces, tabs, or special characters must be passed as **a single argument**.

In Bash, suppose a directory is named `Dữ liệu khách hàng`:

~~~bash
# Correct: quote the entire string containing spaces.
cat "./Dữ liệu khách hàng/khach hang.csv"

# Correct: quote the variable when passing it to a program.
input_file="./Dữ liệu khách hàng/khach hang.csv"
cat -- "$input_file"
~~~

If you write:

~~~bash
# Wrong when the variable contains spaces or glob characters.
cat $input_file
~~~

Bash can perform *word splitting* and *pathname expansion*, causing `cat` to receive multiple unintended arguments.

In PowerShell:

~~~powershell
$inputFile = '.\Dữ liệu khách hàng\khach hang.csv'
Get-Content -LiteralPath $inputFile
~~~

Key differences to remember:

- In Bash, `"..."` still allows several expansions such as `$variable`; `'...'` keeps the content literal (no variable expansion).
- In PowerShell, `"..."` allows `$variable` interpolation; `'...'` keeps a literal string. PowerShell has its own escape rules using the backtick.
- Quoting **does not verify that a file exists** or that the user has access permissions.
- Some native commands interpret arguments starting with `-` as options. When a tool supports it, use `--` to separate options from path values.

Bash example:

~~~bash
# Prevent a file named -report.txt from being misinterpreted as an option.
cat -- "./-report.txt"
~~~

Avoid concatenating untrusted values and calling `eval` or `sh -c`: that introduces the risk of unexpected shell syntax execution. For user-supplied paths, pass them as quoted arguments, and check permissions and allowed operation scope.

## 10. `PATH` Is Not Your "Path to a File"

Distinguish between:

- **Path:** a string describing the location of a file/directory, e.g., `./scripts/report.sh`.
- **`PATH` (environment variable):** a list of directories that the shell or command-lookup mechanism uses to find **program names** when the user does not specify an explicit path.

In Bash:

~~~bash
printf '%s\n' "$PATH"
command -v python3
~~~

On many Unix-like shells, directories in `PATH` are separated by **`:`**; on Windows, usually by **`;`**. Lookup rules also depend on the shell, builtins, functions, aliases, hash cache, and environment.

Compare:

~~~bash
./scripts/report.sh    # Runs the file at the explicitly specified relative path.
scripts/report.sh      # Also contains /, so the shell treats it as a path.
report.sh              # Bare command name: depends on PATH and command lookup.
~~~

Both forms containing `/` specify an address based on the CWD and do not search `PATH`. The first line also makes explicit the intent "the file is under the current directory". On Linux/macOS, directly running a script as a program requires execute permission and an appropriate format/shebang; `bash scripts/report.sh` is a different case because it invokes the interpreter to read the file.

In PowerShell:

~~~powershell
Get-Command git
$env:PATH

# To run a script in the current directory, specify the path explicitly.
.\build.ps1
~~~

PowerShell typically requires specifying `.\` when invoking a program in the current directory if that directory is not in `PATH`; this helps avoid accidentally running an unintended program.

Modifying `PATH` does not change the location of existing files; it changes **where the shell searches for programs**. Changing `PATH` in one tab also does not automatically update other running tabs.

## 11. Normalizing and Validating Paths

There are at least three distinct requirements:

1. **Joining paths:** constructing a string from a base directory and a filename.
2. **Converting to full form:** finding the absolute path relative to a reference point.
3. **Verifying the target:** checking whether the file/directory exists, its object type, permissions, and symbolic links.

Do not treat these three tasks as one.

### Bash/Unix-like

~~~bash
# View the CWD path as maintained by the shell.
pwd

# Query the physical path of the CWD (resolving symlink components of the CWD).
pwd -P

# Check a file.
if [ -f "./data/customers.csv" ]; then
    printf 'File exists and is a regular file.\n'
fi

# Check a directory.
if [ -d "./reports" ]; then
    printf 'The reports directory exists.\n'
fi
~~~

Some environments include the `realpath` utility:

~~~bash
realpath ./data/customers.csv
~~~

However, `realpath` is not present and does not share the same set of options on all systems; behavior for non-existent files also varies by version. `readlink -f` is a common option on GNU/Linux, but **is not equivalent by default on macOS/BSD**. If cross-platform compatibility is required, check available tools or use a programming language's path library.

### PowerShell

~~~powershell
# Build a provider-based path.
$target = Join-Path -Path (Get-Location).Path -ChildPath 'data\customers.csv'

# Check whether the file exists.
Test-Path -LiteralPath $target -PathType Leaf

# Resolve to a full provider path for an existing item.
Resolve-Path -LiteralPath $target
~~~

`Resolve-Path` normally requires the item to exist and returns the corresponding path object; do not use it as a promise that any path string is valid or that all symbolic links are resolved identically across providers.

When an application needs to create a file that **does not yet exist**, build the path based on a verified parent directory. On .NET, the `System.IO.Path` API serves filesystem paths, though you must pay attention to drive-relative paths, working directory, permissions, and platform rules.

### "Absolute" Does Not Eliminate Risk

An apparently absolute path can still contain a symlink pointing outside the intended directory. If you check a path and then operate on it, the file/symlink can change between the two steps (*time-of-check to time-of-use*, TOCTOU). For high-security tasks, appropriate filesystem access mechanisms and permission controls are needed—do not rely solely on checking strings for `..`.

## 12. Paths and I/O Streams in Pipelines

I/O redirection also uses paths:

~~~bash
# Read a file using a relative path.
sort < "./data/names.txt" > "./reports/names-sorted.txt"

# Write errors to a file in the logs directory.
some_command 2> "./logs/command.err"
~~~

Paths following the `<`, `>`, and `2>` operators are interpreted based on the **CWD of the shell performing the redirection**. The parent directory must exist and access permissions must allow the operation. The `>` operator usually creates or **overwrites the content** of the target file; be cautious with externally supplied paths.

When a command combines multiple steps:

~~~bash
# Paths used in each step are based on the corresponding CWD.
cd /home/lan/projects/shop &&
mkdir -p reports &&
grep -n 'ERROR' ./logs/app.log > ./reports/errors.txt
~~~

Because `cd` happens first, `./logs/...` and `./reports/...` are interpreted from the project root. `&&` makes the next command run only if the preceding command returns success; however, `grep` returns `1` when no lines match (not necessarily a file-read error). In critical automation, define whether "no data found" is a valid result or a business failure.

PowerShell also uses paths in pipelines and redirection, though cmdlets have `-Path` (which can support wildcards) and `-LiteralPath` (which treats names literally). For user data containing `[`, `]`, or `*`, prefer `-LiteralPath` when supported by the cmdlet.

## 13. Paths in Docker, WSL, SSH, and CI

A path only has meaning **within the filesystem namespace of the environment processing it**.

| Environment | Path example | What to check |
| --- | --- | --- |
| Linux/macOS shell | `/home/lan/project/data.csv` | Home, mounts, permissions, symlinks |
| Windows PowerShell | `C:\Users\Lan\project\data.csv` | Drive, UNC, provider, permissions |
| WSL | `/home/lan/project` or Windows mounts like `/mnt/c/...` | Distro, how drives are mounted, newline/permission differences |
| Docker/container | `/app/data.csv` | Whether the file has been copied/mounted into the container |
| SSH remote | `/srv/app/logs/app.log` | This is a path **on the remote machine** |
| CI runner | `./reports/output.txt` | Working directory of the job and step |

Example:

~~~bash
# On local machine: this is a local relative path.
cat ./config/app.yml

# Command inside SSH executes on the server, with the CWD set by the server.
ssh learner@server.example.com 'cat ./config/app.yml'
~~~

The two `./config/app.yml` strings look identical, yet they are interpreted on **two different machines with two different CWDs**. If you need a local file, you must transfer the data or copy the file using appropriate tools; you cannot assume a local path exists on the remote host.

In a container, `/app/data.csv` is an absolute path **inside the container**, not necessarily matching `/app/data.csv` on the host. In CI, a step can change the CWD (for example via a `working-directory` attribute or a `cd` command), changing the meaning of all subsequent relative paths.

## 14. Common Errors and Fixes

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `No such file or directory` | Relative path resolves from unexpected CWD; file doesn't exist yet | Print `pwd` / `Get-Location`, verify path and file |
| "Works in terminal, fails in CI" | Different CWD, mount, user, or shell | Define CWD explicitly; use project root / config variable |
| `Permission denied` | File lacks read/exec/write permission, or path traverses unprivileged directory | Check permissions on file and parent directories |
| Filename with spaces split into multiple arguments | Unquoted variable/path in Bash | Use `"$file"`; pass arguments directly |
| PowerShell treats filename with brackets as a pattern | `-Path` interprets wildcards | Use `-LiteralPath` |
| `script.sh: command not found` | Bare name not in `PATH` | Run `./script.sh` or configure `PATH` properly |
| Output file created in wrong directory | Redirection `>` relies on CWD | Use an explicit output path, check parent directory |
| Windows path fails when passed to Bash/WSL | Different path syntax and namespace | Convert using the mechanism appropriate to each environment |
| `Resolve-Path` reports file not found | Item does not exist yet or provider is inaccessible | Build path from valid parent; verify permissions and existence |
| Script run from elsewhere reports missing data | Script assumes CWD = script's directory | Enforce working directory or anchor paths to script/project root |

To diagnose, follow this order: **(1) which environment am I in → (2) what is the CWD → (3) did the shell/parser preserve the path string → (4) where does the final path point → (5) are the file, permissions, and exit code correct**.

## 15. Practice Exercises

### Exercise 1 — Same File, Two Ways to Write It

Suppose CWD is `/home/lan/projects/shop` and the directory tree is as in Section 1. Write the absolute and relative paths to `downloads/import.csv`.

**Suggested answer:**

- Absolute: `/home/lan/downloads/import.csv`.
- Relative: `../../downloads/import.csv`.

Go from `shop` up to `projects`, then up to `lan`, then into `downloads`.

### Exercise 2 — Changing CWD

Predict which file is opened:

~~~bash
cd /home/lan/projects/shop/scripts
cat ../data/customers.csv

cd /home/lan
cat projects/shop/data/customers.csv
~~~

**Expected:** in the illustrative structure, both `cat` calls open `/home/lan/projects/shop/data/customers.csv`. After each `cd`, the reference point changed, so the relative syntax must adjust accordingly.

### Exercise 3 — Debugging a Script Run from Elsewhere

A file `scripts/report.sh` reads `data/customers.csv` but only works when run from the project root. Explain the bug and propose two ways to fix it.

**Guidance:** (1) check and require the user to run from the project root; or (2) compute the project root based on the script file's location, then construct the absolute path for the data file. The two approaches serve different execution contracts.

### Exercise 4 — Bash or PowerShell?

Write a command to check for a file named `quarter [final].csv` in the `reports` directory:

~~~bash
# Bash: quote paths containing spaces and special characters.
test -f './reports/quarter [final].csv'
~~~

~~~powershell
# PowerShell: use LiteralPath to avoid wildcard interpretation.
Test-Path -LiteralPath '.\reports\quarter [final].csv' -PathType Leaf
~~~

**Expected:** both check the filename literally, without splitting arguments on spaces or treating square brackets as a wildcard pattern.

### Exercise 5 — Identifying Windows Path Forms

Classify: `C:\data\file.txt`, `C:data\file.txt`, `\data\file.txt`, `.\data\file.txt`, `\\server\share\file.txt`.

**Suggested answer:** respectively: drive-absolute, drive-relative, root-relative to current drive, relative to CWD, and absolute UNC. If an application needs a deterministic path, avoid confusing `C:foo` with `C:\foo`.

### Exercise 6 — Self-Check Questions

1. Does a path like `/var/log/app.log` still depend on `cd`? **No**, within the same filesystem namespace.
2. Why can `./run.sh` and `run.sh` behave differently? **The first points to a file in the CWD; the second is normally looked up via `PATH`**.
3. Can Tab A and Tab B both run `cat data/a.csv` and get different results? **Yes**, if their CWDs or filesystems differ.
4. Why is `~/project` not a "literal absolute path"? **Because `~` must be expanded by the shell according to the home context**.
5. Does using an absolute path eliminate all errors? **No**; you still need to check existence, permissions, mounts, symlinks, environment, and command status.

## 16. Takeaways

An **absolute path** specifies a location from a root according to the environment's conventions and **does not depend on the CWD**. A **relative path** must be resolved from a base directory, usually the **CWD of the running process**. The `.` and `..` components help navigate relatively; `~` is home-expansion syntax in some shells; and `PATH` is a variable used to find commands, not a single file path.

When writing scripts and automation, determine **where the program will run**, choose a stable **path anchor** (an enforced CWD, project root, or script location), **quote properly for Bash/PowerShell**, verify files and permissions, and handle exit codes clearly. Mastering these rules makes commands predictable across interactive terminals, CI, WSL, containers, and SSH.
