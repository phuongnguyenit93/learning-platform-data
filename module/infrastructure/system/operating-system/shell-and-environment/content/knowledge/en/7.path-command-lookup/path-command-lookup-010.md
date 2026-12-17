# Using Absolute Paths to Explicitly Identify Programs

When entering `git`, `python`, `node`, or `tool`, the shell must determine **which command** will run. On the same machine, multiple programs sharing the same name can exist in different `PATH` directories; a shell alias or function can also shadow the real executable. When moving a script from a terminal into CI/CD or a container, such differences easily cause failures or run the wrong program version.

In the **PATH and Command Lookup** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson focuses on **absolute paths** to explicitly specify executables in **Bash, PowerShell, and Command Prompt**. You will learn how to locate the right path, check execution prerequisites, distinguish path identity from program integrity, handle spaces, understand shebangs, and handle safe, verifiable automation scenarios.

> Locations such as `/usr/bin/git`, `/opt/tools/bin/report`, and `C:\Program Files\Git\cmd\git.exe` in examples are **purely illustrative**. Never assume a program definitely exists at those paths on your machine.

## 1. What problem does an absolute path solve?

Suppose Bash has the environment:

```text
PATH=/opt/company/bin:/usr/local/bin:/usr/bin

/opt/company/bin/git
/usr/bin/git
```

If both programs exist and are allowed to execute, the command:

```bash
git --version
```

usually chooses one definition according to shell rules and search order. A change in `PATH` can switch which version gets chosen.

Conversely:

```bash
/usr/bin/git --version
```

specifies that **Bash must try to run the file at `/usr/bin/git`**. The shell does not use `PATH` to look up a bare name `git` for that invocation. Therefore, absolute paths help when you want to avoid selecting the wrong executable and keep outcomes reproducible.

However, it **does not guarantee** that the file at that location has the right version, has not been replaced, or has sufficient execute permissions. Those require separate verification steps.

## 2. Recognizing absolute, relative, and bare-name paths

| Environment | Example syntax | Type | Characteristics |
| --- | --- | --- | --- |
| Bash/Unix | `/usr/bin/git` | Absolute | Starts from root directory `/` |
| Bash/Unix | `./bin/git` | Relative | Starts from current directory |
| Bash/Unix | `../bin/git` | Relative | Starts from parent directory |
| Bash/Unix | `git` | Bare name | Resolved by shell, possibly via `PATH` |
| Windows | `C:\Tools\git.exe` | Drive-absolute | Has drive letter and `\` indicating root |
| Windows | `C:Tools\git.exe` | Drive-relative | Does **not** mean `C:\Tools\git.exe` |
| Windows | `\Tools\git.exe` | Rooted to current drive/provider | Does not specify the drive |
| Windows | `.\Tools\git.exe` | Relative | Based on current directory |
| Windows | `\\fileserver\team\tool.exe` | Full UNC | Network resource path |

The most common Windows confusion:

```text
C:\Tools\app.exe     full path from root of drive C
C:Tools\app.exe      relative to current directory on drive C
\Tools\app.exe       from root of current drive (in FileSystem context)
.\Tools\app.exe      from current working directory
```

Therefore, never treat `C:Tools\app.exe` or `\Tools\app.exe` as substitutes for `C:\Tools\app.exe` in a script requiring determinism.

## 3. Bare names and rooted paths are handled differently

Conceptual diagram for Bash:

```text
          Command input
              |
      +-------+--------+
      |                |
      v                v
     git         /usr/bin/git
      |                |
      v                |
Alias / func / builtin |
and PATH lookup        |
      |                |
      v                v
 Pick executable    Specified file path
      |                |
      +--------+-------+
               |
               v
     OS attempts execution
```

For a **name containing `/`** in Bash, the shell treats it as a path and does not look up a bare name through `PATH`. With an absolute path, the location is fixed from the filesystem root; with `./tool` or `../tool`, the path still depends on the working directory.

An absolute path also avoids accidentally invoking an alias or function sharing the **bare name** of the executable. However, the running program **can still invoke child programs via `PATH`**: bypassing name lookup for the main executable does not disable `PATH` entirely.

## 4. In Bash: locating the executable path before invoking

Useful tools:

```bash
command -v git
command -V git
type -a git
type -P git
```

| Command | Purpose | Limitations |
| --- | --- | --- |
| `command -v git` | Checks whether Bash recognizes `git` | Can return alias, function, builtin, not only an executable |
| `command -V git` | Describes what the recognized name is | Intended for human inspection |
| `type -a git` | Lists definitions/candidates with the same name | Depends on current shell and environment |
| `type -P git` | Finds external executable along `PATH` | Option specific to **Bash**, not every `sh` |

When requiring **an executable file** rather than just any command name, `type -P` is usually more suitable than `command -v`. Example:

```bash
git_exe=$(type -P git) || {
  printf 'ERROR: cannot find external git executable\n' >&2
  exit 127
}

printf 'Selected executable: %s\n' "$git_exe"
"$git_exe" --version
```

Here, `"$git_exe"` sits in the **command-name position**, while `--version` is a separate argument. Double quotes keep paths containing spaces as **one argument**.

### 4.1. Is the returned path truly absolute?

If `PATH` contains a **relative** directory, command lookup tools may return a result still dependent on the current location. To check **Unix syntax form**:

```bash
case "$git_exe" in
  /*) printf 'Absolute Unix path\n' ;;
  *)
    printf 'Not an absolute Unix path: %s\n' "$git_exe" >&2
    ;;
esac
```

This check proves only that the path **starts with `/`**, not that the file exists or is trustworthy. On important runners, prefer absolute `PATH` entries and organization-managed directories.

### 4.2. Same-named functions can shadow executables

Test inside a subshell to avoid polluting session configuration:

```bash
(
  git() {
    printf 'A custom git function was called\n'
  }

  git --version

  external_git=$(type -P git) || {
    printf 'External git not found\n' >&2
    exit 127
  }

  "$external_git" --version
)
```

The first `git --version` enters the **function**. The second uses the executable found along `PATH`. This demonstrates that **“Bash recognizes a command name”** differs from **“the exact executable file has been identified”**.

## 5. Invoking an absolute path and pre-checking in Bash

Example of a program configured at an explicit path:

```bash
#!/usr/bin/env bash

tool_exe='/opt/tools/bin/report'

if [[ ! -f "$tool_exe" ]]; then
  printf 'ERROR: not a regular file: %s\n' "$tool_exe" >&2
  exit 127
fi

if [[ ! -x "$tool_exe" ]]; then
  printf 'ERROR: not executable: %s\n' "$tool_exe" >&2
  exit 126
fi

"$tool_exe" --version
```

`-f` checks for a regular file, and `-x` checks execute eligibility for the current account. These checks can **pass yet execution still fail** due to a missing interpreter, missing library dependencies, wrong architecture, or security policies; the file contents could also change after the check.

In Unix, per common shell conventions, command not found corresponds to exit code `127`, while found-but-not-executable corresponds to `126`. Once the executable runs, the exit code reflects the **program's own** convention. Read `stderr` and the actual exit code before diagnosing.

### 5.1. Paths with spaces and arguments

```bash
report_exe='/opt/My Tools/bin/report'
output_file='/tmp/weekly reports/result.txt'

# Program path is one word; parameters are separate words:
"$report_exe" --output "$output_file"
```

These patterns are incorrect:

```bash
# Subject to word splitting and glob expansion:
# $report_exe --output $output_file

# Entire parameter list gets treated as part of the program name:
# "$report_exe --output $output_file"
```

When passing multiple arguments, Bash provides **arrays** to preserve individual argument boundaries:

```bash
args=(--output "$output_file" --verbose)
"$report_exe" "${args[@]}"
```

This illustrates **quoting and argument passing**; the options are valid only if the actual program supports them.

## 6. PowerShell: using the call operator with full paths

In PowerShell, a **string containing a path** does not automatically mean an executable invocation:

```powershell
# This is just a string, does not invoke the executable:
'C:\Program Files\Git\cmd\git.exe'
```

To **invoke the program**, use the `&` operator:

```powershell
& 'C:\Program Files\Git\cmd\git.exe' --version
```

This is especially important for paths containing spaces. Example with a variable:

```powershell
$gitExe = 'C:\Program Files\Git\cmd\git.exe'

if (-not (Test-Path -LiteralPath $gitExe -PathType Leaf)) {
    throw "Git executable not found: $gitExe"
}

& $gitExe --version
```

`Test-Path -LiteralPath` does not treat `[`, `]`, or `*` in paths as wildcards; it also only confirms the file is visible to the FileSystem provider, **not an integrity check**.

### 6.1. Inspecting the selected executable with `Get-Command`

```powershell
Get-Command git -All |
    Format-Table CommandType, Name, Source, Definition -AutoSize

Get-Command -Name git -CommandType Application -All
```

`Get-Command` can return **Alias, Function, Cmdlet, Application, ExternalScript**. To retrieve one application candidate:

```powershell
$gitApp = Get-Command -Name git -CommandType Application -All -ErrorAction SilentlyContinue |
    Select-Object -First 1

if ($null -eq $gitApp) {
    throw 'Git executable not found'
}

$gitPath = $gitApp.Path
Write-Output "Selected executable: $gitPath"
& $gitPath --version
```

`$gitApp.Path` is the path property of `ApplicationInfo`. This pattern **discovers the executable from the current environment** and invokes it by path. It helps avoid same-named aliases, though it **does not pin the version** if install order or `PATH` changes between runs.

### 6.2. Difference between an executable and a PowerShell script

```powershell
# Native executable:
& 'C:\Tools\reporter.exe' --version

# PowerShell script:
& 'C:\Scripts\build.ps1'
```

`.ps1` files run through the **PowerShell engine**, whereas `.exe` is a native executable. Scripts also depend on execution policies, modules, and child commands; **an absolute script path does not make it an independent native executable**.

To invoke a new PowerShell instance with an explicitly identified program:

```powershell
$pwshExe = 'C:\Program Files\PowerShell\7\pwsh.exe'
$jobFile = 'C:\Scripts\build.ps1'

if (-not (Test-Path -LiteralPath $pwshExe -PathType Leaf)) {
    throw "PowerShell executable missing: $pwshExe"
}
if (-not (Test-Path -LiteralPath $jobFile -PathType Leaf)) {
    throw "Script missing: $jobFile"
}

& $pwshExe -NoProfile -NonInteractive -File $jobFile
if ($LASTEXITCODE -ne 0) {
    throw "Script failed with exit code: $LASTEXITCODE"
}
```

Use this example only after confirming PowerShell 7 and the script actually exist. On machines with only Windows PowerShell 5.1, `pwsh.exe` may not be installed at that location.

## 7. Command Prompt (`cmd.exe`): absolute paths and double quotes

In CMD, to run an executable at a path with spaces, you typically write:

```bat
"C:\Program Files\Git\cmd\git.exe" --version
```

In a batch file, you can store the path:

```bat
@echo off
set "TOOL_EXE=C:\Tools\reporter.exe"

if not exist "%TOOL_EXE%" (
  echo ERROR: executable not found 1>&2
  exit /b 127
)

"%TOOL_EXE%" --version
exit /b %ERRORLEVEL%
```

This template uses **CMD** syntax: `%VAR%` for variable expansion, `exit /b` to exit the batch with a status code, differing from `$var` in Bash and PowerShell. When using `%ERRORLEVEL%` **inside** parenthesized blocks with commands that change status, watch CMD variable expansion rules; here the exit code is read **after** the check block.

`where git` in CMD or `where.exe git` in PowerShell helps list executables found by Windows, yet **does not automatically pin which executable runs**. Use an approved real path in scripts when targeting a specific installation.

## 8. Where an absolute path skips `PATH` and where it does not

| Concern | Bare-name invocation | Absolute executable invocation |
| --- | --- | --- |
| Look up main executable via `PATH` | Usually yes | Not needed |
| Bare-name alias/function shadows command | Possible | Usually avoided |
| Requires file to exist and execute | Yes | Yes |
| Program may invoke child commands via `PATH` | Yes | **Still yes** |
| Depends on current working directory | Possible | **Still possible** |
| Depends on application env variables | Possible | **Still possible** |
| Guarantees file version/integrity | No | **No** |
| Portable across all operating systems | No | **No** |

Example:

```bash
/opt/tools/bin/report --config ./config.json
```

The executable is an absolute path, yet `./config.json` remains **relative to the current working directory**. To pin the config file in deployment:

```bash
/opt/tools/bin/report --config /etc/acme/report.json
```

Both path strings above are illustrative. Real programs may use different options. The key point is that **program path** and **data path** are two separate concerns.

## 9. An absolute path is not an immutable content identifier

Suppose:

```text
/opt/tools/current/bin/tool
               |
               +--> /opt/tools/releases/2.4/bin/tool
```

If `current` is a **symlink**, the path remains absolute yet **the symlink target can change**. Moreover, anyone with directory write access can replace an executable without changing the path string.

Three levels can be distinguished:

1. **Bare name:** `tool` — does not specify which executable.
2. **Absolute path:** `/opt/tools/current/bin/tool` — specifies where to look up the file.
3. **Verified identity/release:** version, signature, or hash compared against a trusted source, combined with directory permissions.

Example:

```bash
/opt/tools/current/bin/tool --version
```

is a useful version check, yet **not enough** to prove the file has not been modified. On Windows:

```powershell
Get-FileHash -LiteralPath 'C:\Tools\reporter.exe' -Algorithm SHA256
```

only computes the digest. The digest must be compared against an **authenticated reference value** to verify integrity; merely computing and printing a hash does not prove safety.

**Principle:** run executables from directories with proper permissions, preventing untrusted modification; control installation sources, updates, and versions for critical tasks.

## 10. Invoking programs in CI/CD with configured paths

For CI, two strategies are common:

- **Standardize toolchain and `PATH`:** a setup step installs the exact version, then commands call `tool` by name.
- **Use a specific executable path:** a setup step outputs a resolved path or the job configures the absolute path to an approved tool.

Never hardcode a path from a developer laptop and assume every runner matches. You can accept an absolute path from configuration and validate it at runtime.

Bash example:

```bash
#!/usr/bin/env bash

tool_exe=${TOOL_EXE:-}

if [[ -z "$tool_exe" ]]; then
  printf 'ERROR: TOOL_EXE is required\n' >&2
  exit 2
fi

case "$tool_exe" in
  /*) ;;
  *)
    printf 'ERROR: TOOL_EXE must be an absolute Unix path\n' >&2
    exit 2
    ;;
esac

if [[ ! -f "$tool_exe" || ! -x "$tool_exe" ]]; then
  printf 'ERROR: unavailable executable: %s\n' "$tool_exe" >&2
  exit 126
fi

"$tool_exe" --version
```

If the required path is invalid, the script **fails explicitly** instead of silently falling back to another copy along `PATH`. Note that checking only `/*` and `-x` does not prove the path is safe; if this variable comes from an untrusted source, validate its location and permissions.

PowerShell example for environments supporting modern .NET:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string] $ToolExe
)

if (-not [System.IO.Path]::IsPathFullyQualified($ToolExe)) {
    throw "ToolExe must be fully qualified: $ToolExe"
}

if (-not (Test-Path -LiteralPath $ToolExe -PathType Leaf)) {
    throw "Executable not found: $ToolExe"
}

& $ToolExe --version
if ($LASTEXITCODE -ne 0) {
    throw "Tool failed with exit code: $LASTEXITCODE"
}
```

`[System.IO.Path]::IsPathFullyQualified` requires a .NET runtime supporting this method; do not apply it blindly to every older Windows PowerShell. A fully qualified path check **does not verify** executable trustworthiness. Ensure the program is a native executable and do not confuse a non-executable file with an application.

## 11. Scripts and shebangs may still use `PATH`

On Unix, a script file can begin with a **shebang** to specify its interpreter.

Suppose `/opt/jobs/backup.sh` contains:

```bash
#!/usr/bin/env bash
printf 'Backup job started\n'
```

When invoked as:

```bash
/opt/jobs/backup.sh
```

the script path is absolute, **yet the `bash` interpreter can still be looked up via `PATH`** because the shebang invokes `/usr/bin/env bash`.

Comparison:

| Invocation | What is fixed? | What can still vary? |
| --- | --- | --- |
| `bash /opt/jobs/backup.sh` | Script is specified | `bash` is still looked up by name |
| `/bin/bash /opt/jobs/backup.sh` | Interpreter and script are specified | File contents, child commands, other dependencies |
| `/opt/jobs/backup.sh` with shebang `#!/usr/bin/env bash` | Script has full path | `env` looks up `bash` via `PATH` |
| `/opt/tools/bin/tool` | Main executable at specified location | System dependencies and program data |

Not every Unix machine has `/bin/bash` or `/usr/bin/env` at the same location. To pin an interpreter, know the deployment environment rather than hardcoding a single common path.

On Windows, `.ps1` files are run by the PowerShell engine and can depend on modules, environment, and execution policies. **An absolute script path** does not imply an **absolute interpreter path**.

## 12. Computing an absolute path relative to the script's location

In projects shared across multiple machines, you sometimes want an executable bundled with the project without hardcoding `/opt/...` or `C:\...`.

Suppose you have this layout:

```text
project/
├── scripts/
│   └── run.sh
└── bin/
    └── reporter
```

In Bash:

```bash
#!/usr/bin/env bash

script_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P) || exit 1
project_dir=$(cd -- "$script_dir/.." && pwd -P) || exit 1
reporter="$project_dir/bin/reporter"

if [[ ! -f "$reporter" || ! -x "$reporter" ]]; then
  printf 'ERROR: reporter missing or not executable: %s\n' "$reporter" >&2
  exit 126
fi

"$reporter" --version
```

`pwd -P` returns the physical path to the entered directory. This example does not automatically resolve **every case of a symlink pointing to the script file**; projects packaged with symlinks need additional design.

In PowerShell, when code resides inside a `.ps1` file, the automatic `$PSScriptRoot` variable gives the script's directory:

```powershell
$reporter = Join-Path -Path $PSScriptRoot -ChildPath '..\bin\reporter.exe'
$reporter = [System.IO.Path]::GetFullPath($reporter)

if (-not (Test-Path -LiteralPath $reporter -PathType Leaf)) {
    throw "Reporter not found: $reporter"
}

& $reporter --version
```

With a controlled project layout, an **absolute path built from the script's location** often balances portability and executable determinism. `$PSScriptRoot` is meaningful inside scripts and does not apply identically to interactive prompt statements.

## 13. Windows UNC and WSL: “full” does not mean “safe to run”

A UNC path:

```text
\\fileserver\team\tools\reporter.exe
```

is a full network path requiring no drive letter mapping. However, executing binaries from a share introduces risks around **share permissions, connection drops, policies, server-side file changes**, and reliability. Never run an unmanaged network path simply because the string is fully qualified.

For WSL, a Windows path may correspond to a mount location:

```text
Windows:  C:\Tools\reporter.exe
WSL:      /mnt/c/Tools/reporter.exe
```

This depends on **WSL configuration and interop**, not a blind `\`-to-`/` substitution usable on every file. Windows PowerShell, WSL Bash, and Linux Bash use different path naming and execution rules.

## 14. When to use a command name vs. an absolute path?

| Scenario | Appropriate choice | Why |
| --- | --- | --- |
| Manual work in terminal | Command names like `git`, `ls` | Convenient, leverages user config |
| Cross-platform script needing portability | Command name + dependency/version checks | Install paths can differ across machines |
| Fixed runner needing an approved tool version | Controlled absolute path | Avoids picking wrong same-named executable |
| Tool bundled with a project | Absolute path derived from script location | Independent of caller's working directory |
| Multiple tool versions on a machine | Explicit path plus version verification | Avoids relying solely on `PATH` order |
| Path pointing to untrusted directory | **Do not run** until verified | Full path does not prove safety |
| Tool path provided externally | Check allowlist/trusted source before invoking | Prevents arbitrary executable execution |

**An absolute path is not an end in itself.** The goal is **picking the right executable in an explainable, verifiable way**. In cross-platform setups, toolchain configuration, version pinning, and distribution management can be more effective than hardcoding one machine's path.

## 15. When an absolute path still fails: diagnostic scenarios

| Symptom | What to examine |
| --- | --- |
| `No such file or directory` | Missing file, wrong path, or missing interpreter in shebang |
| `Permission denied` | Execute/traverse permissions, mount options, or security policy |
| `Exec format error` | Incompatible executable format, architecture, or interpreter |
| Right path yet runs unexpected version | Symlink/program was updated or replaced |
| Works in terminal yet fails in CI | Different account, environment, working directory, library dependencies |
| PowerShell only prints the path string | Forgot the call operator `&` |
| Native executable runs yet invokes wrong child tool | Child tool is still looked up via `PATH` |
| Mapped drive/UNC works locally yet fails in a service | Different account/session, missing network permissions, or policy |
| `./tool` works in one directory yet fails in another | Relative path depends on current directory |

Bash diagnostic example:

```bash
printf 'Requested executable: %s\n' "$tool_exe"
printf 'Working directory: %s\n' "$PWD"

if [[ -e "$tool_exe" ]]; then
  printf 'Path exists\n'
else
  printf 'Path missing\n' >&2
fi

if [[ -x "$tool_exe" ]]; then
  printf 'Execution permission seems available\n'
fi
```

PowerShell example:

```powershell
Write-Output "Requested executable: $ToolExe"
Get-Location
Test-Path -LiteralPath $ToolExe -PathType Leaf
```

Avoid logging sensitive data. `Test-Path = True` or `-x = True` does not guarantee the executable satisfies all security policies or functions properly.

## 16. Misconceptions to avoid

1. **“A name containing `/` is absolute.”** False: `./tool` contains `/` yet is still relative.
2. **“`C:tool.exe` is a file at the root of C.”** False: write `C:\tool.exe` for the root of drive C.
3. **“`command -v` returns only executable files.”** False: it can return aliases/functions/builtins.
4. **“An absolute path bypasses `PATH` completely.”** False: it bypasses only direct executable name lookup; child programs may still use `PATH`.
5. **“A fixed path means fixed file contents.”** False: a symlink or executable can be replaced.
6. **“A file with execute permission will definitely run.”** False: it may lack an interpreter, libraries, or hit policy blocks.
7. **“PowerShell runs a path inside single quotes.”** False: that is a string expression; `&` is needed to invoke it.
8. **“An absolute path also fixes the working directory.”** False: these are two independent factors.
9. **“A script with an absolute path uses a fixed interpreter.”** False if its shebang uses `#!/usr/bin/env bash`.
10. **“One absolute path works on every OS.”** False: paths, executable formats, and interpreters differ.

## 17. Hands-on exercises

### Exercise A — Classifying paths

```text
/usr/bin/git
./bin/git
../bin/git
C:\Tools\git.exe
C:Tools\git.exe
\Tools\git.exe
\\server\share\tools\git.exe
```

**Answer:** `/usr/bin/git` is Unix absolute; `C:\Tools\git.exe` is Windows drive-absolute; `\\server\share\tools\git.exe` is full UNC. All remaining strings are relative to the current directory, drive, or current drive root.

### Exercise B — Comparing `command -v` and `type -P`

```bash
command -v printf
type -a printf
type -P printf
```

**Observation:** `printf` is usually a Bash builtin, while a separate executable file may also exist. `type -P` finds only the external executable via `PATH` when present, whereas `command -v` can match the builtin.

### Exercise C — Function sharing an executable's name

```bash
(
  date() {
    printf 'Mock date function\n'
  }

  date

  date_exe=$(type -P date) || {
    printf 'External date not found\n' >&2
    exit 127
  }

  "$date_exe"
)
```

**Observation:** the first `date` calls the function; `"$date_exe"` attempts to run the external program. Testing runs in a subshell so the main session's functions remain unchanged.

### Exercise D — PowerShell identifying the right executable

```powershell
Get-Command -Name git -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source, Definition

Get-Command -Name git -CommandType Application -All -ErrorAction SilentlyContinue |
    Select-Object Name, Path
```

**Observation:** If Git is present, you see the executable and any other definitions; if not installed, output may be empty. No execution or machine configuration changes are needed.

### Exercise E — Paths with spaces on Windows

Suppose a trusted executable genuinely resides at `C:\Program Files\Tool Box\tool.exe`. Invocation:

PowerShell:

```powershell
& 'C:\Program Files\Tool Box\tool.exe' --version
```

Command Prompt:

```bat
"C:\Program Files\Tool Box\tool.exe" --version
```

Both commands have the **same intent** yet use different shell syntax. Do not run if the file is merely an example name and does not exist.

### Exercise F — Predicting the effect of `PATH`

Suppose:

```text
PATH=/opt/team/bin:/usr/bin
/opt/team/bin/tool
/usr/bin/tool
```

**Question:** When Bash invokes `tool` and `/usr/bin/tool`, which executable gets chosen?

**Answer:** for `tool`, assuming no other command layer shadows the name and both files can run, `PATH` generally prioritizes the copy in `/opt/team/bin`. For `/usr/bin/tool`, Bash tries the exact specified path. However, if `/usr/bin/tool` is a symlink, its underlying target can still change.

## 18. Checklist before putting a script into CI

- [ ] Distinguished external executables from aliases, functions, builtins, or scripts?
- [ ] Selected path is **truly absolute**, not `./...` or `C:...`?
- [ ] Verified the location, version, and installation source of the required executable?
- [ ] Quoted paths containing spaces using proper shell syntax?
- [ ] Identified the script's interpreter, especially if a shebang uses `env`?
- [ ] Checked process environment, working directory, config files, and child commands?
- [ ] Controlled write permissions on directories holding executables/symlinks?
- [ ] Script fails loudly instead of silently falling back to another executable if the chosen one is missing?
- [ ] Tested under the actual account/CI runner/container?

**Remember:** `/absolute/path/to/tool` in Bash and `& 'C:\absolute\path\tool.exe'` in PowerShell **explicitly specify the file the shell will try to execute**, reducing the risk of picking the wrong program due to `PATH` or duplicate command names. Yet **an absolute path does not guarantee version, integrity, execute permissions, or an isolated environment**. Combine controlled paths, proper quoting, pre-run checks, and transparent error reporting for safe, verifiable automation.
