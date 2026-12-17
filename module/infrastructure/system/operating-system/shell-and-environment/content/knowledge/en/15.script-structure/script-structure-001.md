# Choosing a Language and Interpreter

A script might run when you type `bash deploy.sh` but fail if invoked as `sh deploy.sh`. A `cleanup.ps1` file might work in PowerShell 7 yet fail on Windows PowerShell 5.1. Changing file extensions, installing another terminal, or adding `#!/bin/bash` does not automatically solve every case. **The scripting language**, **the interpreter that actually executes the code**, and **the launch environment** are three distinct decisions.

In the **Script Structure** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson guides you in choosing between POSIX shell, Bash, PowerShell, and languages such as Python; identifying the interpreter, version, CWD, `PATH`, and environment variables; and validating arguments, I/O streams, and exit codes. The goal is to write safe, easily verifiable scripts when moving between terminals, IDEs, CI/CD, containers, and servers.

After this lesson, you will be able to:

- Choose a language based on platform, portability requirements, data structures, and complexity.
- Distinguish between an interactive shell, a scripting language, an interpreter/runtime, and an external program.
- Understand the `#!` shebang mechanism on Unix and how it differs from invoking an interpreter explicitly.
- Compare `#!/bin/sh`, `#!/bin/bash`, and `#!/usr/bin/env bash`.
- Check runtime version, executable path, execution permissions, CRLF/BOM, and common errors.
- Invoke PowerShell 5.1 or PowerShell 7+ properly and understand the role of `.ps1`/`.cmd` on Windows.
- Preserve argument boundaries, environment configuration, stdout/stderr, and exit codes when a script invokes other programs.

## 1. Separating the Four Components of a Script Invocation

| Component | Example | Question to Answer |
| --- | --- | --- |
| **Language** | POSIX `sh`, Bash, PowerShell, Python | Which syntax and libraries is the source code using? |
| **Interpreter** | `dash`, `bash`, `pwsh`, `powershell.exe`, `python3` | Which program actually reads the code? |
| **Launch environment** | Terminal, IDE, CI, WSL, container | What creates the process and provides CWD, PATH, and env? |
| **Commands called by the script** | `git`, `curl`, `grep`, or the `Get-ChildItem` cmdlet | Which tools does the script depend on? |

Example on Linux:

```bash
bash ./report.sh
```

Bash is the **interpreter**, while `report.sh` is the script file read by Bash. If the script calls `git`, Bash must also resolve `git` to the corresponding program or command implementation.

Example on Windows:

```powershell
pwsh -NoProfile -File .\report.ps1
```

`pwsh` is the PowerShell 7+ executable, while `report.ps1` is the code it executes. Windows PowerShell 5.1 uses the conventional `powershell.exe` executable, which is not the same runtime.

**A file extension describes a convention; it does not guarantee that the right interpreter will be selected.**

## 2. The Path from File to Process

```mermaid
flowchart TD
    A["Source code: script.sh / script.ps1 / script.py"] --> B["Invocation method"]
    B --> C["Explicit interpreter invocation"]
    B --> D["Shebang or file association"]
    C --> E["Actual interpreter"]
    D --> E
    E --> F["Syntax parsing and version"]
    F --> G["Receive argv, CWD, PATH, environment"]
    G --> H["Invoke builtin / cmdlet / external program"]
    H --> I["Write stdout, stderr, and exit code"]
```

On Unix, a script can be executed via **a shebang and execution permission**, or read directly by an interpreter. On Windows, PowerShell scripts are typically invoked via `pwsh` or within a PowerShell session, not via the same Unix kernel shebang mechanism.

Choosing an interpreter is not just choosing syntax: it also affects builtins, quoting, arrays, pipelines, error handling, libraries, and version compatibility.

## 3. Choosing POSIX `sh` for Minimal, Portable Unix Scripts

POSIX shell is suitable for small Unix automation tasks coordinating standard tools, files, environment variables, redirection, and pipelines; it is especially useful in containers and minimal systems.

Example `hello-sh.sh`:

```sh
#!/bin/sh

name=${1:-Guest}
printf 'Xin chào, %s\n' "$name"
```

Run:

```sh
sh ./hello-sh.sh "Minh Anh"
```

Output:

```text
Xin chào, Minh Anh
```

To keep the script truly portable, do not put Bash-specific features into `#!/bin/sh`:

| Feature | Bash | POSIX `sh` |
| --- | --- | --- |
| `[[ ... ]]` | Yes | Not standard |
| Arrays `a=(x y)` | Yes | No |
| `source file` | Yes | Use `. file` |
| `<<< "$text"` | Yes | Not standard |
| `<(command)` | Yes | Not standard |
| `mapfile` | Available on supporting Bash versions | No |
| `(( expression ))` as arithmetic command | Yes | Not part of POSIX |
| `$(( expression ))` as arithmetic expansion | Yes | Yes |

**Note on arithmetic:** POSIX syntax is the **expansion** `$((expression))` with a `$` sign immediately preceding the double opening parentheses; the **Bash arithmetic command** `((expression))` (without `$`) is not part of POSIX `sh`. The two expressions look similar but are not the same syntactic construct.

POSIX `sh` supports constructs such as `[ ... ]`, `case`, `"$@"`, `printf`, and arithmetic expansion `$((...))`. However, options of **external utilities** such as `sed`, `find`, or `date` may still differ between GNU and BSD even when the shell code is POSIX-compliant.

## 4. Choosing Bash When Arrays and Unix Tooling Are Needed

Bash is suitable for scripts combining multiple Unix utilities, using argument arrays, functions, conditional checks, and pipeline handling.

```bash
#!/usr/bin/env bash

set -o pipefail
files=("$@")

for file in "${files[@]}"; do
  if [[ -f $file ]]; then
    printf 'FILE=<%s>\n' "$file"
  else
    printf 'NOT_FOUND=<%s>\n' "$file" >&2
  fi
done
```

Run:

```bash
bash ./inspect-files.bash "./Báo cáo cuối kỳ.txt" "./notes.txt"
```

The `files=("$@")` array preserves the boundary of each argument, including paths with spaces or empty strings. `[[ -f $file ]]` is Bash syntax and should not be copied verbatim into a POSIX `sh` script.

Check the **Bash version** before using newer features:

- Some macOS machines ship with Bash 3.2 by default, which lacks Bash 4+ associative arrays (`declare -A`).
- `mapfile`/`readarray` appeared in Bash 4 and should not be assumed on Bash 3.x.
- `lastpipe` appeared in Bash 4.2 and only works under appropriate conditions, not as a portable guarantee.

If a project requires Bash 4/5+, declare and verify that requirement in deployment documentation and CI.

## 5. Choosing PowerShell for Object Pipelines and Windows Administration

PowerShell is suitable for Windows administration, using Microsoft cmdlets/modules, or when you want pipelines to pass **objects** rather than just text. PowerShell 7+ runs cross-platform, though not every cmdlet or module is cross-platform.

Example `report.ps1`:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Path
)

$item = Get-Item -LiteralPath $Path -ErrorAction Stop
[pscustomobject]@{
    Name = $item.Name
    Length = $item.Length
    FullName = $item.FullName
}
```

Run in PowerShell:

```powershell
.\report.ps1 -Path '.\Báo cáo cuối kỳ.txt'
```

Or invoke the interpreter explicitly:

```text
pwsh -NoProfile -File ./report.ps1 -Path "./Báo cáo cuối kỳ.txt"
```

| Runtime | Common Executable | Notes |
| --- | --- | --- |
| Windows PowerShell 5.1 | `powershell.exe` | Uses .NET Framework; many legacy Windows modules |
| PowerShell 7+ | `pwsh` or `pwsh.exe` | Cross-platform, modern .NET, improved native argument handling |

Installing PowerShell 7 does not make `powershell.exe` automatically switch to PowerShell 7. Do not assume a script runs in the intended runtime solely because of its `.ps1` extension.

## 6. Choosing Python for Data Processing or Complex Logic

If the problem requires JSON/CSV handling, HTTP APIs, data structures, functional testing, or complex process management, Python can be more suitable than a long shell script.

Example `summarize.py`:

```python
#!/usr/bin/env python3

import argparse
import json
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--file", required=True)
args = parser.parse_args()

try:
    with open(args.file, encoding="utf-8") as stream:
        payload = json.load(stream)
    print(json.dumps({"items": len(payload)}, ensure_ascii=False))
except (OSError, ValueError, TypeError) as exc:
    print(f"ERROR: {exc}", file=sys.stderr)
    sys.exit(1)
```

Run:

```text
python3 ./summarize.py --file "./data.json"
```

Python includes standard libraries for JSON, CSV, paths, arguments, and subprocesses. When spawning child programs, prefer `subprocess.run([...], shell=False)` to preserve the **argument list**, rather than concatenating a string and executing it through a shell.

Other languages such as Node.js, Ruby, or Go are also reasonable if the system already uses them and has stable runtimes and dependencies. **Choose the right tool for the job, not just the most familiar one.**

## 7. Language Selection Matrix

| Need | Usually Reasonable Choice | What to Check |
| --- | --- | --- |
| Minimal Unix bootstrap | POSIX `sh` | Portable shell syntax; external utilities |
| Linux/macOS script with arrays, pipes, Unix utilities | Bash | Bash version and runtime environment |
| Windows administration, object pipelines | PowerShell | `powershell.exe` vs `pwsh`; modules and OS |
| Cross-platform, JSON/CSV/API, testable logic | Python | Version, libraries, and virtual environment |
| Very short, one-off task | Direct shell command | Whether a separate script is even needed |
| Long-lived, multi-component application | Appropriate application language | Packaging, testing, maintenance, operations |

Key criteria: target operating system, available runtime, maintainability, dependency count, portability, data processing needs, error-checking capability, and security requirements.

## 8. The `#!` Shebang on Unix-Like Systems

A shebang is the special **first** line of an executable file:

```bash
#!/usr/bin/env bash
printf 'Xin chào từ Bash\n'
```

When a file is executed via an OS mechanism that supports shebangs, the first line specifies the interpreter. It is not a regular Bash command executed before `printf`.

Points to remember:

- The `#!` bytes must start at the very **beginning of the file**; a preceding UTF-8 BOM can prevent the shebang mechanism from recognizing it.
- CRLF on the shebang line can cause errors because the `\r` character becomes part of the interpreter name or argument.
- The shebang must point to an interpreter that actually exists.
- `.sh`, `.bash`, and `.py` extensions **do not replace a shebang or execution permission**.
- **Explicitly invoking an interpreter usually overrides interpreter selection from the shebang**: `sh script.sh` uses `sh` even if the first line says `#!/usr/bin/env bash`.

Therefore, a script using `[[ ... ]]` but invoked via `sh script.sh` can still fail despite having a Bash shebang.

## 9. Comparing `#!/bin/sh`, `#!/bin/bash`, and `#!/usr/bin/env bash`

| Shebang | Meaning | Pros | Limitations |
| --- | --- | --- | --- |
| `#!/bin/sh` | Runs the interpreter at `/bin/sh` | Common on minimal Unix systems | Not guaranteed to be Bash |
| `#!/bin/bash` | Runs Bash at a fixed path | Explicit; no need to search `PATH` for Bash | Path or version may not exist as expected |
| `#!/usr/bin/env bash` | Runs `env`, searching `PATH` for Bash | Flexible across installation locations | Depends on `/usr/bin/env` and `PATH`; may pick the wrong version |

A script requiring Bash 5 cannot simply use `#!/usr/bin/env bash` and assume Bash 5 will be found. If a fixed runtime is required, you must control the environment, version, and executable source.

**Security:** when `PATH` contains an untrusted directory early in the list, `env bash` may select an unintended program with the same name. An `env`-based shebang is not an interpreter verification mechanism.

## 10. Explicit Interpreter Invocation or Direct Execution?

Suppose `hello.sh` has a Bash shebang. The following three invocations have different meanings:

```bash
bash ./hello.sh
sh ./hello.sh
./hello.sh
```

1. `bash ./hello.sh`: Bash reads and executes the contents; the file must be readable, but typically **does not require the executable bit**.
2. `sh ./hello.sh`: `sh` reads and executes; **a Bash shebang does not force `sh` to switch to Bash**. If there are Bashisms, the script may fail.
3. `./hello.sh`: the shell asks the OS to execute the file; typically requires **execution permission** and an appropriate shebang to select the interpreter.

If you type only `hello.sh` (without `./`), the shell usually looks up the **command name via `PATH`**. CWD is not in `PATH` by default. That is a command lookup error, distinct from a syntax error caused by the wrong interpreter.

**Sourcing is not the same as executing a script:**

```bash
source ./hello.sh
# Or, in POSIX sh/Bash:
. ./hello.sh
```

These two forms read code in the **current shell environment** and generally do not use the shebang to select an interpreter. They can modify variables, CWD, or settings of the active session. Only source **trusted** code that is compatible with the current shell, when the actual goal is to modify the caller's session environment.

## 11. Read and Execute Permissions on Unix

To run a script directly:

```bash
chmod u+x ./hello.sh
./hello.sh
```

`chmod u+x` adds execute permission for the owner. However, effective access still depends on ACLs, parent directories, `noexec` mounts, and system policies.

When running:

```bash
bash ./hello.sh
```

Bash opens and reads the file itself, so the file normally does not need the executable bit, though it must be **readable**. Do not fix every `Permission denied` error with `chmod 777`. Identify the actual cause and grant only minimal permissions.

Inspect:

```bash
ls -l ./hello.sh
test -r ./hello.sh && printf 'Có quyền đọc\n'
test -x ./hello.sh && printf 'Có quyền thực thi\n'
```

`ls -l` here is meant to **observe the permissions of a single file**, not serve as a structured data source for parsing in a script. The displayed permission format and actual conditions still depend on the system and authorization mechanisms.

## 12. Windows Does Not Execute Scripts Based on Unix Shebangs

Windows does not use `#!` via the same Unix kernel mechanism. Extensions like `.ps1`, `.cmd`, `.bat`, and `.py` typically hint at content and may relate to file associations or launcher tools, but they are not a guarantee that the right interpreter will be used in an IDE or CI.

In PowerShell:

```powershell
.\report.ps1 -Path '.\Báo cáo cuối kỳ.txt'
& 'C:\Scripts\report.ps1' -Path 'C:\Work Files\report.txt'
```

`.\` explicitly targets a file in the current directory; `&` invokes a file or command stored in a string or variable, which is convenient for paths with spaces.

If a specific PowerShell 7 runtime is needed:

```powershell
pwsh -NoProfile -File '.\report.ps1' -Path '.\Báo cáo cuối kỳ.txt'
```

`-NoProfile` reduces reliance on personal profile configuration, though it **does not by itself make a script safe**. A script can still depend on modules, execution policy, environment variables, or the OS.

In `cmd.exe`, `.cmd`/`.bat` scripts use a different syntax:

```bat
@echo off
echo Hello from cmd.exe
exit /b 0
```

Do not turn a batch file into Bash by renaming `.bat` to `.sh`. Mechanisms such as `%VAR%`, quoting, delayed expansion, and exit codes must be handled according to the batch language.

## 13. PowerShell Execution Policy and Script Origin

On Windows, running a `.ps1` script may trigger a message stating that execution is restricted by the **execution policy**. This is a mechanism controlling how PowerShell loads and runs scripts in certain environments; it is **not a complete security boundary** and does not replace verifying the script's contents.

Check in a PowerShell session:

```powershell
Get-ExecutionPolicy
Get-ExecutionPolicy -List
```

When a script is blocked, determine:

- Does the file come from a trusted source?
- Which policy scope is in effect? Is there an organization-managed Group Policy?
- Does the script have a signature, origin metadata, or specific administrative requirements?
- Are `pwsh` and `powershell.exe` using the same configuration and platform?

**Do not bypass organizational policy arbitrarily** just to make a test work. When you need to run a script, use an approved mechanism and verify the file's origin. On Linux/macOS, execution also follows file permissions and platform protections; you cannot assume Windows execution policy applies identically.

## 14. Verifying the Selected Interpreter and Actual Version

Before writing a script that uses specific features, check which interpreter **is actually present in the target environment**.

In Bash:

```bash
command -v bash
bash --version
printf 'Bash hiện tại: %s\n' "${BASH_VERSION-<not-in-bash>}"
```

`bash --version` inspects the `bash` executable found via `PATH`; `BASH_VERSION` reports the Bash instance running the code snippet when that variable is present.

In POSIX `sh`:

```sh
command -v sh
printf 'Đang chạy một đoạn mã POSIX-compatible\n'
```

POSIX `sh` is not universally guaranteed to support `sh --version`, so do not rely on it as a mandatory check. Even if `command -v sh` locates a file, that alone does not prove the current script is being parsed by that exact file.

In PowerShell:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
Get-Command pwsh, powershell -ErrorAction SilentlyContinue
```

In Python:

```python
import sys
print(sys.version)
print(sys.executable)
```

`sys.executable` helps identify the running Python interpreter; do not confuse it with `sys.argv[0]`, which is the script name or path according to how Python was launched.

Check the version **inside the script or inside the actual runner**, not merely in a different terminal on the same machine.

## 15. Scripts Running in IDEs, CI, and Containers May Use Different Interpreters

A common scenario: a script works in the integrated IDE terminal but fails when clicking the **Run** button. The terminal might use Bash 5 while the Run task uses `/bin/sh`; or the terminal has `pwsh` while the runner chooses `powershell.exe`.

In CI:

```yaml
# Illustrative example of a runner configuration concept,
# not universal syntax across all CI systems.
steps:
  - name: run script
    shell: bash
    run: bash ./scripts/build.sh
```

Use only the real configuration schema suitable for your CI tool; fields like `steps`, `shell`, and `run` are not a universal standard. Specifying the interpreter in the invocation still helps express intent.

Minimal containers may only provide `/bin/sh` via BusyBox `ash` or Dash; `bash` and `python3` may not be installed. On WSL, a script runs inside a Linux environment with its own paths, `PATH`, permissions, and command resolution, which is not automatically equivalent to PowerShell on the Windows host.

**Verification workflow for each environment:**

1. Which program launches the script? Is the interpreter explicitly specified?
2. At what path is it located, and what version is it?
3. What are the CWD, `PATH`, environment variables, and locale?
4. Which shell interprets the quoting and operators of the invocation command?
5. Where are stdin/stdout/stderr connected? What reads the exit code?

Observe **from inside the actual task**, rather than inferring from personal terminal settings.

## 16. Avoid Relying on Personal Profiles or Aliases in Scripts

In interactive sessions, shells may automatically load configuration files:

- Bash: `.bashrc`, `.bash_profile`, or other files depending on login/interactive mode.
- PowerShell: `$PROFILE` files corresponding to the edition and host.
- IDEs/terminals may add aliases, modules, functions, and `PATH` entries.

Non-interactive scripts typically **do not load the same configuration**. As a result, an alias like `mydeploy` that works when typed manually may not exist in CI.

In Bash, use actual tools or functions defined inside the script:

```bash
#!/usr/bin/env bash

check_dependency() {
  command -v "$1" >/dev/null 2>&1
}

if ! check_dependency git; then
  printf 'Thiếu git trong PATH\n' >&2
  exit 127
fi
```

If the workflow depends on a specific `git` version or location, verify that information as well. `command -v` only checks how the shell resolves a **name**; it does not verify the executable's origin or safety.

In PowerShell, `Import-Module` or explicit module paths may need to be specified to avoid relying on modules preloaded by a profile. Always consider module portability between Windows PowerShell and PowerShell 7.

## 17. Reading Arguments in Scripts: Language-Dependent Syntax

Bash reads positional arguments with `$1`, `$2`, and forwards them intact with `"$@"`:

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
  printf 'Usage: %s FILE\n' "$0" >&2
  exit 2
fi

input=$1
printf 'Input: <%s>\n' "$input"
```

PowerShell uses `param`:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath
)

Write-Output "Input: <$InputPath>"
```

Python commonly uses `argparse` or `sys.argv`. All three examples receive similar information, but their **invocation parsing rules and error messages** differ.

Specifically, in Bash:

```bash
args=(--input "$input" --mode fast)
"$program" "${args[@]}"
```

Arrays keep each argument as a separate element. Do not concatenate multiple arguments into a single string and execute it with `eval`. In PowerShell, likewise use arrays/splatting and the `&` call operator; avoid `Invoke-Expression` with untrusted data.

## 18. Environment Variables and CWD Are Not Inside the Script Source

A script can use the exact same source code yet receive different values depending on the environment:

```bash
APP_MODE=dev bash ./run.sh
APP_MODE=prod bash ./run.sh
```

In Bash, an assignment directly before a command supplies the environment variable to that external invocation; `export APP_MODE=dev` is used when multiple child processes need to inherit it.

In PowerShell:

```powershell
$env:APP_MODE = 'dev'
pwsh -NoProfile -File .\run.ps1
```

A regular PowerShell variable `$APP_MODE` does not automatically become the environment variable `$env:APP_MODE`.

Additionally, a relative path such as `./data/input.json` is usually resolved against the **process CWD**, not necessarily the directory containing the script. Consequently, scripts launched from an IDE or CI may fail to find files.

In Bash, when you genuinely need the script's directory, a common approach relies on `BASH_SOURCE`, though you must understand its limitations with symlinks and sourcing:

```bash
script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
printf 'Script directory: %s\n' "$script_dir"
```

This is a Bash-specific example; do not use `BASH_SOURCE` in POSIX `sh`. For PowerShell script files, `$PSScriptRoot` typically represents the directory containing the script file; in Python, you can use `__file__` with `pathlib.Path` depending on the situation.

## 19. Quoting Must Match the Interpreter Parsing the Code

A path containing spaces may require quoting in all three languages, but **escape rules differ**.

| Purpose | Bash/POSIX `sh` | PowerShell |
| --- | --- | --- |
| Literal string | `'C:\Data Files\input.txt'` | `'C:\Data Files\input.txt'` |
| Variable expansion in string | `"$file"` | `"$file"` |
| Environment variable | `$HOME` or `${HOME}` | `$env:HOME` |
| Concatenating variable with suffix | `"${prefix}-suffix"` | `"${prefix}-suffix"` or `+` operator |
| Escaping in double quotes | Backslash depending on character | PowerShell backtick |
| Passing argument with spaces intact | `"$file"` | `& $program @arguments` with array elements |

**Note on variable boundary syntax:** in Bash, to append `suffix` after variable `prefix`, write `"${prefix}-suffix"`. In PowerShell, a variable can be wrapped in `${prefix}` syntax when disambiguation is needed; the two shells look similar here but differ in many rules.

Bash example:

```bash
file='./Báo cáo cuối kỳ.txt'
printf 'Path: <%s>\n' "$file"
```

PowerShell:

```powershell
$file = '.\Báo cáo cuối kỳ.txt'
Write-Output "Path: <$file>"
```

When **one script invokes another through a secondary shell**, you must know **which shell processes which quoting layer**. Avoid packing both a program and its arguments into one string and passing it to `bash -c`, `eval`, or `Invoke-Expression` with untrusted data.

## 20. I/O Streams and Exit Codes Must Have a Clear Contract

Picking the right interpreter is not enough. An automation script must define:

- **stdin:** does it read data from a pipe, a file, or a terminal?
- **stdout:** is it result data for another program, or a report for a human reader?
- **stderr:** are errors and diagnostics separated from data?
- **Exit code:** what signals success, and what signals failure?

Bash template:

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
  printf 'Usage: %s FILE\n' "$0" >&2
  exit 2
fi

if [[ ! -f $1 ]]; then
  printf 'ERROR: missing file: %s\n' "$1" >&2
  exit 1
fi

printf '%s\n' "$1"
exit 0
```

PowerShell template:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$InputPath
)

if (-not (Test-Path -LiteralPath $InputPath -PathType Leaf)) {
    [Console]::Error.WriteLine("ERROR: missing file: $InputPath")
    exit 1
}

Write-Output $InputPath
exit 0
```

In Bash, `$?` holds the status of the most recently executed command; read it immediately. For native programs in PowerShell, `$LASTEXITCODE` typically holds the exit code of the last native program, whereas PowerShell cmdlets have their own error mechanisms. Calling `exit` in a PowerShell script can terminate the session/process under certain invocation modes; use it deliberately rather than blindly copying Bash examples.

**Output that looks right does not prove a script succeeded**: a script can print partial data and still return a non-zero exit code.

## 21. `set -e`, `pipefail`, and Shell-Dependent Error Handling

Some Bash scripts use:

```bash
set -euo pipefail
```

The options serve these roles:

- `-e` (*errexit*) tells Bash to exit on many command failures, **but has exceptions** inside `if`, `while`, `&&`, `||`, and pipelines.
- `-u` helps catch unset variables in applicable contexts.
- `pipefail` changes how pipeline exit codes are aggregated when a stage before the last command fails.

You cannot copy `set -euo pipefail` verbatim to `#!/bin/sh`: `pipefail` is not a mandatory POSIX option, and `set -e` behavior has subtle edge cases.

For critical commands, check explicitly:

```bash
if curl --fail --silent --show-error "$url" > output.json; then
  printf 'Tải dữ liệu thành công\n' >&2
else
  status=$?
  printf 'Tải dữ liệu thất bại: %s\n' "$status" >&2
  exit "$status"
fi
```

The example assumes `url` is validly configured; `curl` is illustrative only. In shells without `pipefail`, do not rely solely on the exit status of the last pipeline command to guarantee that all upstream commands succeeded.

In PowerShell, `$ErrorActionPreference` and `-ErrorAction Stop` affect how **non-terminating errors** from cmdlets are handled. When invoking native programs, you must still check the exit code appropriately; setting `$ErrorActionPreference = 'Stop'` does not guarantee every executable returned `0`.

## 22. CRLF, UTF-8 BOM, and "Bad Interpreter" Errors

A Unix script with a shebang and execute permissions can still fail:

```text
/usr/bin/env: 'bash\r': No such file or directory
```

The common cause is that the file was saved with **CRLF** line endings: the `\r` character at the end of the shebang line can be treated as part of the interpreter argument. Another error is a UTF-8 BOM placed **before `#!`**, preventing the shebang from starting at the first byte.

In cross-platform projects:

1. Save Unix shell scripts as text with **LF**.
2. Keep `#!` at the **very beginning of the file**, with no preceding BOM.
3. Use an editor/IDE with transparent newline and encoding settings.
4. Inspect raw bytes when error messages are unclear; do not rely solely on how text looks on screen.

Example on systems with `od`:

```bash
od -An -tx1 -N 48 ./hello.sh
```

Opening bytes `23 21` correspond to `#!`; `0d 0a` is CRLF, while `0a` is LF. Other characters in the file may use UTF-8, as long as the shebang remains in the proper position.

Not all interpreter errors are caused by CRLF. `No such file or directory` can also stem from a **non-existent interpreter path**, a missing file, a broken symlink, or a misconfigured runner.

## 23. Runtime Version Is a Dependency

A script may depend on:

- A Bash version supporting associative arrays or specific builtins.
- A PowerShell version with desired cmdlets, syntax, or native argument passing behavior.
- A Python version with certain syntax features or standard library additions.
- PowerShell modules, Python packages, or external programs like `git`/`curl`.

A minimal check in Bash:

```bash
#!/usr/bin/env bash

if (( BASH_VERSINFO[0] < 4 )); then
  printf 'Cần Bash >= 4, hiện có %s\n' "$BASH_VERSION" >&2
  exit 2
fi
```

This example is **Bash-specific** and must not be parsed with `sh`. If a feature requires Bash 4.3 or 5.2, check the minor version number appropriately as well, not only the major version.

In PowerShell, a script can declare a version requirement:

```powershell
#Requires -Version 7.2

param(
    [string]$InputPath
)

Write-Output $InputPath
```

`#Requires` takes effect via PowerShell's mechanism when the script is executed; for example, requiring at least PowerShell 7.2, though it does not guarantee specific modules exist.

With Python, a **virtual environment** helps isolate dependencies:

```text
python3 -m venv .venv
```

Then invoke the **exact interpreter inside the virtual environment** for the platform, such as `./.venv/bin/python` on Unix or `.\.venv\Scripts\python.exe` on Windows. Do not rely on `python` pointing to the virtual environment when a task runner does not perform activation.

## 24. Do Not Treat Shebang or `PATH` as a Security Mechanism

A script can be compromised by:

- `PATH` containing an untrusted directory, causing the wrong `bash`, `python`, or CLI tool of the same name to be selected.
- Runtimes or packages downloaded from uncontrolled sources.
- User-supplied data concatenated into shell commands and re-evaluated with `eval`, `bash -c`, or `Invoke-Expression`.
- Tokens printed to stdout, stderr, command history, or CI logs.
- Scripts granted overly broad write or delete permissions relative to their task.

Design pattern to avoid:

```bash
input='./Báo cáo cuối kỳ.txt'
command_text="tool --input $input"

# Do not treat data as executable code:
# eval "$command_text"
```

A better approach preserves individual elements:

```bash
args=(--input "$input")
tool "${args[@]}"
```

If a specific executable must be guaranteed, use a **verified path** and appropriate permissions rather than trusting a bare command name. Never allow a script received from an untrusted source to be sourced or executed simply because it ends in `.sh` or `.ps1`.

For secrets, prefer dedicated secret-management mechanisms and input channels supported by the application; do not treat environment variables or command arguments as automatically secure secret stores.

## 25. Scenario 1: Installation Script Invoked with `sh` While Using Bash Features

**Context:** an `install.sh` script contains:

```bash
#!/bin/sh
files=("./Báo cáo A.txt" "./Báo cáo B.txt")

for file in "${files[@]}"; do
  printf 'FILE: %s\n' "$file"
done
```

This is **not a POSIX `sh` script** because it uses Bash array syntax. On systems where `/bin/sh` is Dash, the script may report a syntax error.

There are two valid fixes, depending on the **platform contract**:

**Approach A — intentionally require Bash:**

```bash
#!/usr/bin/env bash
files=("./Báo cáo A.txt" "./Báo cáo B.txt")

for file in "${files[@]}"; do
  printf 'FILE: %s\n' "$file"
done
```

Document the Bash requirement in deployment docs and **invoke with Bash** during testing:

```bash
bash ./install.sh
```

**Approach B — genuinely require POSIX `sh`:** replace the array with positional parameters:

```sh
#!/bin/sh
set -- "./Báo cáo A.txt" "./Báo cáo B.txt"

for file do
  printf 'FILE: %s\n' "$file"
done
```

In POSIX shell, `set --` sets the positional parameters for the script/function; `for file do` iterates over each parameter. This avoids Bash arrays, but note that it **replaces the current positional parameter list**. If prior arguments matter, scope them or save/forward them appropriately.

**Lesson:** changing the shebang is only right when you **deliberately change the runtime contract**. If the goal is POSIX portability, you must fix the **syntax itself**.

## 26. Scenario 2: PowerShell Script Works on a Laptop but Fails in CI

**Context:** a developer runs `build.ps1` with PowerShell 7 using features only available in newer releases. Windows CI invokes `powershell.exe` and runs it in Windows PowerShell 5.1.

Diagnose **inside the same CI task**:

```powershell
Write-Output "PSVersion: $($PSVersionTable.PSVersion)"
Write-Output "PSEdition: $($PSVersionTable.PSEdition)"
Write-Output "CWD: $(Get-Location)"
```

Then choose one of two paths:

- **Require PowerShell 7+:** install/use `pwsh` on the runner, configure the task to invoke the right executable, and verify modules and architecture.
- **Support PowerShell 5.1:** adjust syntax, APIs, modules, and argument passing; test directly on 5.1. Do not simply delete `#Requires` and hope it works.

In PowerShell 7, passing certain arguments to native executables (especially empty strings and embedded quotes) also differs from older mechanisms. For complex inputs, use a test program that prints each received argument rather than merely inspecting printed command text.

**Lesson:** the runtime is a **task dependency**, not a permanent property of the `.ps1` extension.

## 27. Scenario 3: A Python Script Picks the Wrong Virtual Environment

**Context:** `python3 ./summarize.py` works in the development terminal, but CI reports missing packages or the wrong Python version. The usual cause is **`python3` pointing to a different interpreter**.

Inside the Python process itself, inspect:

```python
import os
import sys

print("Python:", sys.version)
print("Executable:", sys.executable)
print("CWD:", os.getcwd())
```

If using a virtual environment, have the runner call the virtual environment's interpreter path directly after installing dependencies, for example:

```bash
./.venv/bin/python ./summarize.py --file ./data.json
```

On Windows, the path typically looks like `.\.venv\Scripts\python.exe`. That interpreter file must actually exist in the workspace and match the platform.

**Note:** a virtual environment created for one environment may contain absolute paths or platform-specific libraries/binaries; do not copy a `.venv` folder across operating systems and expect it to work. Recreate the environment and install dependencies from a controlled manifest file.

## 28. Workflow for Selecting a Language and Verifying the Interpreter

Before writing or running a script in a project, answer these questions in order:

1. **What does the script do?** Combine a few utilities, administer Windows, parse JSON, call APIs, or run complex logic?
2. **Where does it run?** Linux, macOS, Windows, WSL, minimal container, IDE, CI, or server?
3. **Which interpreters are available?** `sh`, Bash, `pwsh`, Windows PowerShell, Python, or another runtime? Which versions?
4. **How portable must it be?** A single fixed image, or multiple OSes and versions?
5. **Is structured data needed?** PowerShell objects, Python JSON/CSV, or plain Unix text lines?
6. **Is the launch method explicit?** Valid shebang, chosen interpreter, proper permissions, and right path?
7. **What is inherited?** CWD, `PATH`, env, locale, profile, user permissions, modules, and dependencies.
8. **Are arguments preserved?** Spaces, special characters, empty strings, and names starting with `-`.
9. **Is the output interface stable?** Stdout, stderr, JSON/CSV data, error status, and encoding.
10. **Are there security risks?** Spoofed executables, sourcing untrusted code, secrets in logs, overly broad delete/write permissions.
11. **Has it been tested in the target runtime?** Not just in the author's terminal.

If any answer is unclear, **do not guess**. Use the corresponding shell inspection commands and a small test case to gather evidence before deploying the real task.

## 29. Practice Exercises

**Exercise 1 — Identify the four components.** Given `bash ./backup.sh -f "Báo cáo cuối kỳ.txt"`, identify the interpreter, the script file, the script arguments, and the environment-dependent elements.

**Exercise 2 — Choose POSIX or Bash.** A script uses `[[ ... ]]`, array `items=(a b)`, and `mapfile`. Will it run with `#!/bin/sh` on every Unix system? Propose two different fixes.

**Exercise 3 — Shebang.** Compare `#!/bin/sh`, `#!/bin/bash`, and `#!/usr/bin/env bash`. Which one depends on finding `bash` via `PATH`? Which one does not guarantee the runtime is Bash?

**Exercise 4 — Invocation modes.** Given a script with a Bash shebang, predict the differences between `./script.sh`, `bash script.sh`, `sh script.sh`, and `source script.sh`. Which cases require the executable bit, and which affect the current shell?

**Exercise 5 — Permissions.** Create a Unix script in a practice directory and run it with `bash ./script.sh` before adding execute permission. Then use `chmod u+x` to run it directly. Explain the roles of read permission, execute permission, and shebang.

**Exercise 6 — Versions.** Check `bash --version`, `$BASH_VERSION` in Bash, `$PSVersionTable.PSVersion` in PowerShell, and `sys.executable` in Python. Which information indicates the interpreter currently executing the code?

**Exercise 7 — Bash 3 vs Bash 4.** Why can a script with `declare -A` or `mapfile` fail on a macOS machine providing Bash 3.2 by default? Suggest ways to check the version or replace the features.

**Exercise 8 — PowerShell 5.1 vs 7+.** Explain why `powershell.exe` and `pwsh` should not be treated as the same runtime. List what needs to be verified before running a `.ps1` script in CI.

**Exercise 9 — CRLF and BOM.** A script has a valid shebang but reports `bad interpreter` or fails to recognize the interpreter. Explain how to use `od` to inspect bytes and describe the effects of `0d 0a` and a BOM before `#!`.

**Exercise 10 — Quoting.** A script calls a program with path `Báo cáo cuối kỳ.txt`. Show how to preserve a single argument in Bash and PowerShell; explain why `eval` or `Invoke-Expression` should not be used.

**Exercise 11 — CWD.** A script reading `./data/input.json` works in the terminal but fails in the IDE. Distinguish CWD, script directory, and `PATH`; describe checks in Bash, PowerShell, and Python.

**Exercise 12 — Streams and exit codes.** Write a script that outputs a single datum to stdout, an error message to stderr, and a non-zero exit code when input does not exist. Compare the implementation in Bash and PowerShell.

**Exercise 13 — Python runtime.** Create a virtual environment in a test directory (if Python is installed), invoke the interpreter inside that environment directly, and print `sys.executable`. Why should you not trust bare `python` across different terminals?

**Exercise 14 — Choosing a language.** For three tasks—minimal container bootstrap, Windows service reporting, and processing multiple JSON files with tests—choose a language/runtime and explain pros and cons.

**Exercise 15 — CI with a different shell.** A Bash script works locally, but CI defaults to `sh` and fails with `Syntax error: "(" unexpected`. Propose a workflow to find the root cause, fix the runner configuration, or convert the code to POSIX.

**Exercise 16 — Security.** A CI pipeline downloads a script from an unverified source and runs it directly with broad write permissions. List the risks regarding source origin, interpreter/`PATH`, permissions, environment variables, and logs; propose a safer workflow.

## 30. Summary

- **Language, interpreter, launch method, and process environment are distinct decisions.**
- **POSIX `sh`** fits minimal, portable Unix scripts; do not put Bashisms under `#!/bin/sh`.
- **Bash** fits scripts needing arrays, conditionals, and Unix utility orchestration, but check the version.
- **PowerShell** offers object pipelines; distinguish `powershell.exe` (Windows PowerShell) from `pwsh` (PowerShell 7+).
- **Python** is often appropriate for structured data, APIs, and thoroughly tested logic.
- **The `#!` shebang on Unix specifies the interpreter when executed via a supported mechanism**; calling `sh script.sh` will not be switched to Bash by a Bash shebang.
- **`#!/usr/bin/env bash` depends on `PATH`**, while fixed-path shebangs depend on the interpreter file actually existing there.
- **Direct execution of a Unix script normally requires execute permission**; invoking via an interpreter requires read permission and depends on interpreter rules.
- **CRLF, BOM, CWD, PATH, versions, and profiles** can cause identical source code to behave differently across terminals, IDEs, CI, and containers.
- **Good scripts establish clear contracts for arguments, environment, stdout/stderr, and exit codes**, while verifying the safety of interpreters and external programs.

Choosing **the right language and interpreter** from the start makes scripts easier to maintain, prevents environment-specific failures, and lays the foundation for safe, verifiable command-line automation across Bash, PowerShell, and other runtimes.
