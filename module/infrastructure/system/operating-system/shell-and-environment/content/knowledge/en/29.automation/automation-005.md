# Explicitly Declare Working Directory, Tools, and Required Configuration

## 1. Why Does a Script Work on a Laptop Yet Fail in CI?

Suppose you open a terminal in the project directory, have `git` and `python3` installed, and keep a personal `.env` file. A script containing just:

```bash
python3 scripts/build.py
cp output/report.json reports/
```

may run fine in your session yet fail when invoked from `cron`, a service, a container, or CI. The hidden assumptions include:

- The **current working directory** is the project root.
- The shell resolves the **exact right version** of `python3` via `PATH`.
- `scripts/build.py` and `output/report.json` resolve relative to where you expect.
- The tool already has its required config, filesystem permissions, locale, and environment variables.
- The `reports/` directory exists, is writable, and does not live on an ephemeral volume about to be discarded.
- If the first command fails, the second might still run and publish a stale result.

The goal of the lesson **"Explicitly Declare Working Directory, Tools, and Required Configuration"** is turning those assumptions into a **verifiable execution contract**.

This lesson belongs to the **Automation** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module: mastering the shell, quoting, paths, environment variables, streams/pipelines, exit codes, process control, and running safely and testably across Bash, PowerShell, and different operating systems. Examples in this lesson illustrate principles only; they do not ask you to alter machine permissions, install tools, or modify system configurations.

After completing this lesson, you will be able to identify a job's required inputs, build a preflight check with clear errors, invoke the exact tool via trusted paths, select the right working directory, deliver config/secrets per policy, and reproduce a job in a minimal environment.

## 2. What Does an Automation Execution Contract Include?

| Component | Must Be Explicitly Declared | Failure If Left Implicit |
|---|---|---|
| **Working directory (cwd)** | A valid, accessible absolute path | Relative paths read/write the wrong location |
| **Executable/tool** | Name, location, version, or compatible range | PATH resolves wrong binary, host lacks tool |
| **Arguments** | Separate arguments, syntax, and valid inputs | Shell splitting/injection |
| **Configuration** | Config file, required variables, format, valid values | Uses wrong defaults or someone else's config |
| **Environment** | PATH, locale, timezone, home/temp, runtime-specific vars | Behaves differently across users/hosts |
| **Identity/permissions** | Account, groups/ACLs, permitted read/write volumes | Permission denied, data exposure |
| **Input/output** | Input source, output folder, stdout/stderr, exit status | Overwritten outputs, masked errors |
| **Lifecycle** | Timeout, retry, cleanup, idempotency, artifact retention | Hung job, bad reruns, lost results |
| **Observability** | Job ID, version, config source, sanitized errors | Impossible to trace root causes |

**Explicitly declaring** does not necessarily mean hardcoding every value. You can accept **passed-in parameters**, provided you state the data type, intentional defaults, validation rules, and how missing values fail.

## 3. Three Places Commonly Confused: cwd, Script Directory, and Home

A process may run with:

```text
Executable/script: /opt/example/jobs/build.sh
Working directory: /srv/workspaces/project-a
User home:         /home/job-runner
Config:            /etc/example/build.toml
Output:            /var/lib/example/reports
```

These are **five independent roles**:

- **cwd**: where certain relative paths resolve.
- **Script directory**: where source code/scripts are stored; not writable by default.
- **User home**: tied to the account or launcher environment; not cwd by default.
- **Config location**: may be operator-supplied, separately versioned/secret-managed.
- **Output location**: must have write permissions and an appropriate lifecycle.

In Bash, `pwd -P` inspects physical cwd; in PowerShell, `Get-Location` inspects the current PowerShell location. Neither tells you where the script file itself resides.

## 4. Where Are Relative Paths Resolved?

Commands typically evaluate a relative path from the process cwd:

```bash
# If cwd=/srv/project-a:
python3 scripts/build.py
# Typically resolves /srv/project-a/scripts/build.py
```

When a caller runs from `/tmp`, the same syntax may look for `/tmp/scripts/build.py`, even though the wrapper script sits in `/opt/jobs`.

Some programs **have their own rules**: config files may resolve relative to parent files, repository root, home, or current directory. Never replace tool documentation with a guess that "all relative paths always follow cwd".

Distinguish:

1. Relative paths opened by **the shell/OS runtime**.
2. Relative paths interpreted by **the target program itself**.
3. Relative paths inside a **config file**, which may resolve relative to the config file's directory.
4. Relative paths of **artifacts/CI**, usually relative to the runner-supplied workspace.

## 5. Why Is cwd Unstable Across Launch Methods?

| Launcher | Where cwd May Come From | Do Not Assume |
|---|---|---|
| Bash/PowerShell terminal | Directory the user happened to stand in | Every run starts from project root |
| `cron` | Job/user/scheduler environment | Automatically changes into script directory |
| `systemd` | `WorkingDirectory=` or unit manager default | Defaults to user's home |
| Windows Task Scheduler | "Start in (optional)"/launcher default | Automatically uses the `.ps1` folder |
| Container runtime | Image `WORKDIR` or runtime override | Matches host cwd |
| CI | Runner workspace/step config | Matches laptop cwd |
| Python `subprocess` | Parent's cwd or `cwd=` parameter | Follows the executable path |
| .NET `ProcessStartInfo` | Policy/`WorkingDirectory`/OS launch mode | Identical semantics in every mode |

You cannot verify a service's environment merely by running `pwd` in a personal terminal: you must inspect **the actual process/job** or its launcher configuration.

## 6. Choose One of Three Working Directory Strategies

**Strategy A — Explicit cwd in the launcher.** Use parameters like `cwd=`, `WorkingDirectory=`, `working-directory:`, or "Start in" when supported by the launcher. Suitable when a program invokes many relative paths designed around a single workspace.

**Strategy B — Resolve all critical paths to absolute paths.** Often more resilient for data, config, and artifacts; you can use `Join-Path`/`os.path`/`Path.Combine`. Changing global cwd becomes unnecessary.

**Strategy C — Change cwd inside a narrow scope.** When an executable insists on reading files relative to cwd, set cwd **only for that child** or inside a subshell/`try/finally` so other stages remain unaffected.

There is no single choice for every app; the goal is **one documented, consistent, testable choice**.

## 7. Execution Flow With Preflight Before Side Effects

```mermaid
flowchart TD
    A["Receive job + config"] --> B["Check required variables"]
    B --> C["Validate paths, permissions, and format"]
    C --> D["Verify executable/version"]
    D --> E["Set child cwd and environment"]
    E --> F{"Preflight passed?"}
    F -->|"No"| G["Clear error, nonzero exit"]
    F -->|"Yes"| H["Run command with separate args"]
    H --> I["Capture stdout/stderr and exit status"]
    I --> J{"Succeeded per contract?"}
    J -->|"No"| K["Do not publish output, clean up"]
    J -->|"Yes"| L["Verify output, publish atomically if needed"]
```

**Preflight** should occur before any write/delete/push operations. Passing preflight does not mean resources **can never change**: paths can shift, volumes fill up, tokens expire, or networks drop mid-run. Runtime errors still need handling.

## 8. "Required" Differs From "Optional With Default"

Configuration items should be clearly categorized:

| Setting | Category | Appropriate Handling |
|---|---|---|
| `WORKSPACE_DIR` | Required | Fail immediately if unset/empty/not a directory |
| `CONFIG_FILE` | Required | Fail if path invalid or unreadable |
| `TOOL_EXECUTABLE` | Required or resolved from allowlist | Fail if missing/not executable |
| `REPORT_DIR` | Required if writing artifacts | Verify ownership and output policy |
| `LOG_LEVEL` | Optional | Default `INFO` and validate against allowlist |
| `TZ`/`LC_ALL` | Deployment rule | Set when formatting depends on locale/time zone |
| `API_TOKEN` | Required for corresponding service | Validate presence; never log value |

A required variable **must never silently default to a production directory** just to keep the command running. "Missing configuration" may be the signal that the job must **fail fast**, rather than writing data to the wrong place.

## 9. Through Which Channels Should Configuration Be Supplied?

Common channels:

1. **Arguments:** suited for non-secret paths and parameters; command-line logs may expose values.
2. **Environment variables:** convenient for processes/CI; manage inheritance and secret exposure.
3. **Config files:** suited for structured/versioned configuration; define path, format, permissions, merging.
4. **Secret manager/credential store:** suited for tokens/passwords; apps receive secrets via authorized channels.
5. **Service/container/CI declarative config:** managed via IaC and deployment policy.
6. **Application APIs:** for tools running in-process rather than spawning subprocesses.

There is no mandatory configuration precedence shared by all tools. Read the contract of the **exact executable version**, including how it merges flags, environment, project config, user config, and system config.

## 10. Distinguish Environment Variables From OS Identity and Settings

`HOME`, `USER`, `LOGNAME`, `PATH`, `TMPDIR`, and `TZ` are environment data or shell state; they do not grant filesystem access permissions by themselves. Setting `USER=root` does not give a process EUID 0; setting `HOME=/root` does not make files inside it readable.

A job may also use a service account with no interactive home or shell profile. **Never use personal shell profiles as mandatory automation dependencies.**

For file permissions, inspect identity/tokens, groups/ACLs, mounts, and the target directory itself; for config, inspect source/priority; for tool lookup, inspect `PATH` and executables. These are **different root causes**—do not fix all of them by escalating privileges.

## 11. Session Settings Do Not Retroactively Affect Running Processes

A variable set in a new terminal **does not flow backward** into an already-running service/CI job. Similarly, editing User PATH/Machine PATH on Windows does not immediately update existing running processes.

```bash
# Bash illustration: change a variable for a single child command only.
LOG_LEVEL=DEBUG /usr/bin/env | grep '^LOG_LEVEL='
```

This is a read example; never print the full environment to public logs because it may hold secrets. In production, logging **variable names, config sources, and masked values** suffices; never dump raw environments.

To update configuration in an active service, use a **controlled reload/restart** or the application's own runtime API. Never assume `export` in a personal terminal updates a service.

## 12. How to Read `PATH`: Search Order Affects Outcome

In Bash/Unix, `PATH` is normally a `:`-separated list of directories; in Windows CMD and PowerShell on Windows, it normally uses `;`.

```bash
printf 'PATH=<%s>\n' "${PATH-}"
command -v python3 || :
command -v git || :
```

A command name may resolve to an alias/function/builtin instead of an executable. `command -v` shows how the shell interprets the name, **not proof of a trusted absolute binary path in all cases**.

Production scripts can accept a validated tool path from config, or pin toolchains via controlled images/runtimes. **Never place a directory writable by untrusted users at the front of PATH in a privileged job.**

## 13. "Tool Exists" Is Not Enough: You Need the Right Version and Capabilities

Two environments may both have `python3`, yet one runs Python 3.8 and the other Python 3.12. Similarly:

- GNU `sed` and BSD `sed` have different options.
- `date -d` is GNU syntax, not portable BSD/macOS syntax.
- `grep -P` is absent on many Unix systems.
- Windows PowerShell 5.1 differs from PowerShell 7+ in native argument passing and several cmdlets.
- GNU `bash` differs from POSIX `/bin/sh`; `[[...]]` and arrays are Bash-specific.
- `node`/`npm`, `git`, `kubectl`, and `docker` change CLI behavior across versions.

A good preflight checks **required capabilities**, not merely whether the tool exists. Where permitted, inspect version output, enforce minimum versions, or use pinned containers/toolchains.

## 14. Executable Paths Can Be Safer Than Bare Command Names

Example configuring the target tool as an absolute path:

```text
TOOL_EXECUTABLE=/opt/toolchains/example-cli/bin/example-cli
WORKSPACE_DIR=/srv/projects/reporting
CONFIG_FILE=/etc/reporting/job.toml
```

These are illustrative paths. In real operations, binaries must actually exist there; do not copy these paths onto a machine and expect them to work automatically.

Advantage: an absolute path prevents another command of the same name earlier in PATH from shadowing it. Still, an **absolute path alone does not prove a binary is trustworthy**; you must also control ownership/permissions, signatures/checksums, deployment sources, and write permissions on parent directories.

Ideally, a job explicitly identifies its tool source: package manager, image, toolchain lockfile, or managed installation.

## 15. Never Depend on Terminal Aliases or Personal Functions

Suppose a developer's terminal defines:

```bash
alias deploy='my-cli --profile personal'
```

A script running via `cron`, `/bin/sh`, a container, or a programmatic process API **is not guaranteed to have that alias**. Likewise, do not rely on personal shell functions in `.bashrc`.

Instead, the script should invoke the real executable with explicit args, e.g., `my-cli --profile ci` under the job's identity/credentials. For shared logic, package it as a managed script library, verify versions, and source intentionally.

## 16. Bash: Script Directory Is Not Necessarily cwd

Inside a **currently executing Bash file**, `BASH_SOURCE[0]` can find the file's directory:

```bash
#!/usr/bin/env bash
script_dir="$(
  cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
  pwd -P
)" || exit 1
printf 'script_dir=%s\n' "$script_dir"
printf 'current_directory=%s\n' "$PWD"
```

`$(...)` runs in a subshell here so the `cd` inside does not alter the parent shell's cwd. Note that this example **does not automatically resolve symlinks on the script file itself**, is not portable to POSIX `sh`, and has caveats when `source`d via unusual paths. If the repository root differs from the script directory, configure that relationship explicitly instead of assuming every script lives in a fixed layout.

## 17. Bash: Scoping cwd Changes to a Subshell

```bash
workspace="/path/to/project"
if [ ! -d "$workspace" ]; then
  printf 'Workspace unavailable: %s\n' "$workspace" >&2
else
  (
    cd -- "$workspace" || exit 1
    printf 'Inside: %s\n' "$PWD"
    # Invoke verified tools only when a real project exists.
  )
  printf 'Outside: %s\n' "$PWD"
fi
```

This is an observation example; `/path/to/project` is illustrative. `cd` inside the subshell does not pollute the caller's working directory. For an application spawning multiple children, prefer passing **cwd per child** via the process API when available, instead of mutating global cwd.

## 18. Bash: Fail Fast When Required Config Variables Are Missing

Bash supports parameter expansion to fail fast:

```bash
: "${WORKSPACE_DIR:?WORKSPACE_DIR is required}"
: "${CONFIG_FILE:?CONFIG_FILE is required}"
: "${REPORT_DIR:?REPORT_DIR is required}"
```

The `:?` form fails when the variable is unset **or empty**. It does not verify path existence, file readability, ownership, or content validity.

`set -u` catches many unset variable references, yet does not block empty strings. Therefore, you need **three distinct checks**: presence, format/type, and actual accessibility.

Never provide default secrets or production destinations just to keep a script from failing when configuration is missing.

## 19. Bash: Verify Directory, Config, and Executable Before Running

```bash
#!/usr/bin/env bash
set -euo pipefail

: "${WORKSPACE_DIR:?}"
: "${CONFIG_FILE:?}"
: "${TOOL_EXECUTABLE:?}"

[[ "$WORKSPACE_DIR" = /* && -d "$WORKSPACE_DIR" &&
   -x "$WORKSPACE_DIR" ]] || {
  printf 'Invalid WORKSPACE_DIR\n' >&2
  exit 2
}

[[ "$CONFIG_FILE" = /* && -f "$CONFIG_FILE" &&
   -r "$CONFIG_FILE" ]] || {
  printf 'CONFIG_FILE must be a readable absolute file\n' >&2
  exit 2
}

[[ "$TOOL_EXECUTABLE" = /* && -f "$TOOL_EXECUTABLE" &&
   -x "$TOOL_EXECUTABLE" ]] || {
  printf 'TOOL_EXECUTABLE must be an executable absolute file\n' >&2
  exit 2
}

printf 'Basic preflight checks passed\n'
```

This template targets **Bash on Unix**: absolute paths start with `/`; `-x` on a directory tests traverse permission. `-f`/`-r` are point-in-time checks; mounts, ACLs, symlinks, races, or permission changes can still cause the real operation to fail.

**An absolute executable path alone does not prove a trusted source**: also verify ownership/permissions, provenance, checksums/signatures, or image provenance per policy.

## 20. Bash: Job Entrypoint Pattern With an Explicit Contract

Skeleton example running `scripts/build.py`, assuming the tool accepts `--config` and `--output`. Use these flags only if the real application supports them:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

: "${WORKSPACE_DIR:?Set WORKSPACE_DIR}"
: "${CONFIG_FILE:?Set CONFIG_FILE}"
: "${REPORT_DIR:?Set REPORT_DIR}"
: "${PYTHON_EXECUTABLE:?Set PYTHON_EXECUTABLE}"

fail() {
  printf 'job error: %s\n' "$1" >&2
  exit 2
}

[[ "$WORKSPACE_DIR" = /* && -d "$WORKSPACE_DIR" ]] ||
  fail "WORKSPACE_DIR must be an absolute directory"
[[ "$CONFIG_FILE" = /* && -f "$CONFIG_FILE" && -r "$CONFIG_FILE" ]] ||
  fail "CONFIG_FILE must be a readable absolute file"
[[ "$REPORT_DIR" = /* && -d "$REPORT_DIR" && -w "$REPORT_DIR" ]] ||
  fail "REPORT_DIR must be a writable absolute directory"
[[ "$PYTHON_EXECUTABLE" = /* && -f "$PYTHON_EXECUTABLE" &&
   -x "$PYTHON_EXECUTABLE" ]] ||
  fail "PYTHON_EXECUTABLE must be an absolute executable file"

source_path="$WORKSPACE_DIR/scripts/build.py"
[[ -f "$source_path" && -r "$source_path" ]] ||
  fail "Required script missing in WORKSPACE_DIR"

(
  cd -- "$WORKSPACE_DIR" || exit 2
  printf 'workspace=%s\n' "$PWD" >&2

  if "$PYTHON_EXECUTABLE" "$source_path" \
    --config "$CONFIG_FILE" \
    --output "$REPORT_DIR/report.json"; then
    printf 'job succeeded\n' >&2
  else
    rc=$?
    printf 'tool failed with exit=%s\n' "$rc" >&2
    exit "$rc"
  fi
)
```

Paths and programs here are an **illustrative contract**, not pre-existing files. Paths are quoted as separate arguments; cwd changes only inside the subshell; native status is captured in the error branch.

`-w` does not guarantee writes will succeed (quotas, ACLs, read-only filesystems, races). This template lacks atomic publishing, version pinning, concurrent locking, or timeouts—add those when real applications require them.

## 21. Bash: `set -euo pipefail` Does Not Replace Error Handling

| Option | Effect | Limitations |
|---|---|---|
| `set -e` | Exits on many command failures | Exceptions in `if`, `while`, `&&`, pipelines, functions |
| `set -u` | Errors when reading unset variables in many cases | Does not check empty strings or schemas |
| `set -o pipefail` | Surfaces failures from earlier pipeline stages | Not portable across all POSIX `sh` |
| `trap ... EXIT` | Cleanup on catchable exit paths | Does not run after `SIGKILL` or power loss |

Never treat `set -e` as a guarantee that all errors abort cleanly: use `if`/`case` around critical operations, and distinguish setup errors, config errors, tool failures, and publish failures.

## 22. Bash: Capture Exit Codes at the Right Moment

`$?` is the exit status of the most recently completed command/pipeline:

```bash
if /path/to/trusted-tool --check; then
  printf 'Validation succeeded\n'
else
  code=$?
  printf 'Validation failed; exit=%s\n' "$code" >&2
  exit "$code"
fi
```

The tool path is illustrative; **do not run without an authorized executable**. For pipelines, `$?` semantics depend on the shell and `pipefail`.

Never write `if ! tool; then code=$?` expecting `code` to hold the original error; `!` negates the truth value, causing the subsequent status no longer to match the original command's exit code.

## 23. Config Files Are Data, Not Automatically Shell Code

Bash `source config.env` or `. config.env` **executes the file as shell code**. If the file comes from an untrusted source, "loading config" with `source` becomes arbitrary code execution.

When you need a data format:

1. Choose a proper parser (JSON/TOML/YAML/dotenv via a vetted library).
2. Validate allowed keys, types, defaults, and required fields.
3. Explicitly specify the config path via CLI/launcher.
4. Control ownership/permissions and config deployment sources.
5. Avoid `eval` or splicing file contents into shell command text.
6. Report invalid key names clearly without printing secret values.

Some organizations intentionally use a config file **governed as trusted shell code**; that is a controlled exception, not proof that `.env` files are safe to source.

## 24. Configuration Precedence Is an Application-Specific Contract

A CLI may pull from multiple sources:

```text
--config /etc/example/job.toml
APP_CONFIG=/etc/example/job.toml
$HOME/.config/example/job.toml
./example.toml
built-in defaults
```

Precedence order, merging behavior, and override rules **vary by tool and version**. Never assume CLI flags always override system policy, or environment always replaces project config.

To reproduce a job, pass the config path explicitly via the tool's API, use introspection commands if supported, and record the **effective config source**. Never copy personal `~/.config`/credential directories onto a runner.

## 25. Required Secrets: Fail Fast, Never Create Dangerous Fallbacks

Examples **not to use**:

```bash
# DO NOT USE in production:
# API_TOKEN="${API_TOKEN:-default-password}"
# DATABASE_URL="${DATABASE_URL:-production-host}"
```

A "default" pointing accidentally to production or a shared password can cause severe damage. Instead:

```bash
if [[ -z "${API_TOKEN-}" ]]; then
  printf 'Missing required secret: API_TOKEN\n' >&2
  exit 2
fi
# Never print API_TOKEN or enable Bash xtrace when using secrets.
```

Secrets should be supplied through organization-approved channels: keyring, secret manager, runner-scoped masked secret, identity federation, or properly permissioned file descriptors/volumes. A non-empty variable **does not prove the token is unexpired or valid**.

## 26. Per-Child Environment Differs From Session-Wide `export`

In Bash, prefix assignment scopes a variable to a single invocation:

```bash
RUN_MODE=example /usr/bin/env | grep '^RUN_MODE='
```

This prints `RUN_MODE=example` without persisting `RUN_MODE` across the parent terminal. Note that `/usr/bin/env` in the pipeline emits many variables: here `grep` filters only the needed output; **never enable shell xtrace or send raw env to public logs**.

For multiple commands, use a subshell:

```bash
(
  export RUN_MODE=example
  printf 'Subshell RUN_MODE=%s\n' "$RUN_MODE"
)
printf 'Parent RUN_MODE=<%s>\n' "${RUN_MODE-}"
```

When using process APIs from other languages, pass a **dedicated environment dictionary to each child**. That is safer and far easier to reproduce than mutating the global environment of a multi-request process.

## 27. `env -i` Helps Uncover Hidden Dependencies

```bash
# Only launches a child printing metadata; changes no identity or files:
env -i PATH=/usr/bin:/bin LANG=C /bin/sh -c '
  printf "cwd="
  pwd
  printf "PATH=<%s>\n" "${PATH-}"
  printf "HOME=<%s>\n" "${HOME-}"
'
```

If a tool works only when inheriting many variables from a developer's terminal, testing with a tiny environment **can expose undeclared dependencies**. However, `env -i` is not a sandbox and can strip needed variables like `HOME`, `TMPDIR`, proxies, certificates, and locales.

Do not push an empty environment into production blindly: the goal is a **minimal environment sufficient for the contract**, not deleting as many variables as possible.

## 28. Locale, Timezone, and Encoding Are Also Input Configuration

The same date can render differently depending on locale, `TZ`, and formatter. In Bash/Unix with a compatible `date`:

```bash
LC_ALL=C TZ=UTC0 date -u '+%Y-%m-%dT%H:%M:%SZ'
```

This formats UTC for a single invocation without changing the system clock. Yet `LC_ALL=C` does not guarantee UTF-8 handling in applications: choose an explicit encoding policy per data source and runtime.

For automation parsing CSV, JSON, timestamps, or decimals, declare delimiters, encoding, decimal/date formats, and timezone semantics explicitly instead of relying on the runner terminal's defaults.

## 29. `umask` and Temp Directories Are Part of the File-Writing Contract

`umask` is Unix process state, not an environment variable:

```bash
(
  umask 077
  printf 'Scoped umask: '
  umask
)
printf 'Parent umask: '
umask
```

A job can create world-readable files if mode/umask is wrong. Another tool might leave root-owned files in user home when run via sudo. For sensitive files, enforce strict permissions at creation time and avoid fixed shared temp paths.

`TMPDIR` may run out of space or be wiped; use `mktemp -d` or a private workspace API with lifecycle cleanup. **Never use temp storage as the sole copy of critical artifacts.**

## 30. Declare Outputs and Retention, Not Just Input Paths

A job creating `report.json` in `/tmp` and printing its filename does not ensure the report survives after the container/CI job finishes.

An output contract should include:

- Permitted writable directory and storage lifecycle.
- Filename convention, overwrite/append/idempotency rules.
- JSON/schema/checksum validation or record counts.
- Rules for uploading/publishing to an artifact store or durable volume.
- Cleanup of temporary files created by the job itself.
- Error reporting if write/upload fails.
- Distinguishing rebuildable caches from business data requiring backups.

**Success** is not merely "tool returned 0": it can require the output to be validated and published per contract.

## 31. PowerShell: `$PSScriptRoot`, `Get-Location`, and `$HOME` Differ

Inside a `.ps1` file:

```powershell
Write-Output "Script directory: $PSScriptRoot"
Write-Output "PowerShell location: $(Get-Location)"
Write-Output "User home: $HOME"
```

- `$PSScriptRoot` represents the current script directory in file/module contexts; **may be empty at an interactive prompt**.
- `Get-Location` is PowerShell's current location, which can be on the filesystem provider or another provider.
- `$HOME` is an automatic variable reflecting user home per host/OS.

Never use `$PSScriptRoot` as an output directory if the script is deployed in `Program Files` or a read-only image. Never equate `$HOME` with project root.

## 32. PowerShell: Path Handling With `Join-Path` and `-LiteralPath`

```powershell
# Read-only / path-computation example:
$projectRoot = 'C:\Work Area\Project A'
$configPath = Join-Path -Path $projectRoot -ChildPath 'config\job.json'
Write-Output "Candidate config file: $configPath"

if (Test-Path -LiteralPath $configPath -PathType Leaf) {
    Write-Output 'Config file exists'
}
```

`Join-Path` joins paths per provider/OS; `-LiteralPath` prevents cmdlets from interpreting `[`, `]`, or `*` as wildcards. This checks existence only; **it does not prove the file is valid or trusted**.

On Windows, `C:folder` differs from `C:\folder`: the former can be relative to drive C's current directory. In cross-platform scripts, use runtime path APIs and explicitly verify **fully qualified paths** rather than merely checking for a `:` character.

## 33. PowerShell: Resolving the Right Executable and Avoiding Alias/Function Shadowing

`Get-Command` can return aliases, functions, cmdlets, scripts, or applications:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source, Path
```

When a native executable is required, use `Get-Command -CommandType Application` and inspect the selected command's `Source`/`Path`, while still verifying version and installation source. Never assume the first hit on `PATH` is trusted simply because `Get-Command` returned a result.

Once a tool has an absolute executable path from config, invoke it with the `&` call operator:

```powershell
# Structural example; run only when the real executable exists and is verified:
# $tool = 'C:\Program Files\Example\tool.exe'
# & $tool --version
```

Never use `Invoke-Expression` to concatenate executables, arguments, and user values into a command string.

## 34. PowerShell: Checking Required Parameters, Path Types, and Permissions

A `.ps1` script can use `param(...)` to accept explicit inputs. Preflight example without running any tool:

```powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$WorkspaceDir,

    [Parameter(Mandatory = $true)]
    [string]$ConfigFile,

    [Parameter(Mandatory = $true)]
    [string]$ToolExecutable
)

$ErrorActionPreference = 'Stop'

foreach ($pair in @(
    @{ Name = 'WorkspaceDir'; Value = $WorkspaceDir },
    @{ Name = 'ConfigFile'; Value = $ConfigFile },
    @{ Name = 'ToolExecutable'; Value = $ToolExecutable }
)) {
    if ([string]::IsNullOrWhiteSpace($pair.Value)) {
        throw "Missing required parameter: $($pair.Name)"
    }
}

if (-not (Test-Path -LiteralPath $WorkspaceDir -PathType Container)) {
    throw 'WorkspaceDir must name an existing directory.'
}
if (-not (Test-Path -LiteralPath $ConfigFile -PathType Leaf)) {
    throw 'ConfigFile must name an existing file.'
}
if (-not (Test-Path -LiteralPath $ToolExecutable -PathType Leaf)) {
    throw 'ToolExecutable must name an existing file.'
}

Write-Output 'Preflight OK (presence and path types only).'
```

`Parameter(Mandatory)` enforces argument supply, yet **does not ensure paths are fully qualified, files are readable, binaries are trusted, or configs pass schema validation**. Where applications need those guarantees, check them during preflight and in the real operations.

## 35. PowerShell: Limiting cwd Changes With `Push-Location`

When a native tool insists on resolving relative paths against cwd:

```powershell
$workspace = 'C:\Work Area\Project A'

if (Test-Path -LiteralPath $workspace -PathType Container) {
    Push-Location -LiteralPath $workspace
    try {
        Write-Output "Within workspace: $(Get-Location)"
        # Invoke the tool only when the real executable is verified.
    }
    finally {
        Pop-Location
    }
}
else {
    Write-Error 'Workspace does not exist.'
}
```

`finally` restores the PowerShell location on catchable errors, though not after process kills or power loss. With multiple jobs sharing one host process, **global working directory is shared state**: prefer passing cwd per child via a dedicated process API.

PowerShell providers are not restricted to the filesystem. Before calling native executables, verify the selected location is a **filesystem path** usable as a process working directory.

## 36. PowerShell: Entrypoint Pattern With Required Parameters and Native Exit Status

In `run-report.ps1`, illustrating a tool accepting `--config` and `--output`:

```powershell
param(
    [Parameter(Mandatory = $true)] [string]$WorkspaceDir,
    [Parameter(Mandatory = $true)] [string]$ConfigFile,
    [Parameter(Mandatory = $true)] [string]$ReportDir,
    [Parameter(Mandatory = $true)] [string]$ToolExecutable
)

$ErrorActionPreference = 'Stop'

if (-not (Test-Path -LiteralPath $WorkspaceDir -PathType Container)) {
    throw 'WorkspaceDir must be an existing directory.'
}
if (-not (Test-Path -LiteralPath $ConfigFile -PathType Leaf)) {
    throw 'ConfigFile must be an existing file.'
}
if (-not (Test-Path -LiteralPath $ReportDir -PathType Container)) {
    throw 'ReportDir must be an existing directory.'
}
if (-not (Test-Path -LiteralPath $ToolExecutable -PathType Leaf)) {
    throw 'ToolExecutable must be an existing executable path.'
}

$workspace = (Resolve-Path -LiteralPath $WorkspaceDir).ProviderPath
$config = (Resolve-Path -LiteralPath $ConfigFile).ProviderPath
$outDir = (Resolve-Path -LiteralPath $ReportDir).ProviderPath
$tool = (Resolve-Path -LiteralPath $ToolExecutable).ProviderPath
$outputFile = Join-Path $outDir 'report.json'

Push-Location -LiteralPath $workspace
try {
    & $tool '--config' $config '--output' $outputFile
    $nativeExitCode = $LASTEXITCODE
    if ($nativeExitCode -ne 0) {
        throw "Report tool exited with code $nativeExitCode"
    }
}
finally {
    Pop-Location
}
Write-Output 'Report job completed successfully.'
```

This pattern requires the real tool to accept those flags. `Resolve-Path` generates a full path **after resolving the input against the current location**; if the caller passes relative paths, the result still depends on the initial cwd. A strict contract should **require callers to pass fully qualified paths** and validate them with OS APIs before `Resolve-Path`. `Path.IsPathFullyQualified` does not exist in every .NET Framework used by Windows PowerShell 5.1, so do not use it blindly.

This sample checks presence/type; it does not yet verify binary trust, ACLs, config content/schema, output permissions, or atomic publishing. PowerShell 7+ includes `$PSNativeCommandUseErrorActionPreference` and version-specific native error behaviors; nonzero codes may throw terminating errors before the check, yet `finally` still restores location.

## 37. PowerShell: `$LASTEXITCODE` Is Not `$?`

These two variables serve different purposes:

- `$?`: Boolean status of the previous operation per PowerShell.
- `$LASTEXITCODE`: numeric exit code updated by native executables and certain script invocations.
- `$ErrorActionPreference` governs many cmdlet errors but does not replace checking native exit status across all versions.

```powershell
# Structure; invoke only a verified executable:
# & $ToolExecutable '--validate' $ConfigFile
# $nativeExitCode = $LASTEXITCODE
# if ($nativeExitCode -ne 0) {
#     throw "Validation failed: $nativeExitCode"
# }
```

Capture the exit code immediately after the native call. `$LASTEXITCODE` can retain an old value across ordinary cmdlets, while `$?` gets overwritten by the next statement. **Never use a stale status** at the end of a script to draw conclusions.

## 38. PowerShell: Invoke Native Tools With `&` and Separate Arguments

```powershell
$tool = 'C:\Program Files\Example Tool\report.exe'
$config = 'C:\Work Area\Project A\job config.json'

# Run only when the real tool has been verified:
# & $tool '--config' $config '--mode' 'report'
```

`&` invokes an executable path containing spaces. Arguments are passed separately in PowerShell, though native argument passing differs between Windows PowerShell 5.1 and PowerShell 7+, especially with quotes, empty strings, and embedded backslashes. Verify the target tool's received argv when passing complex values.

**Never use `Invoke-Expression` to concatenate executable paths, config paths, or user input.**

## 39. PowerShell `Start-Process -WorkingDirectory` and Process APIs

`Start-Process` supports `-WorkingDirectory` to choose cwd when spawning a child:

```powershell
# Illustrative structure on Windows:
# $proc = Start-Process -FilePath 'C:\Tools\example.exe' -WorkingDirectory 'C:\Work Area\Project A' -ArgumentList '--check' -Wait -PassThru
# Write-Output "exit=$($proc.ExitCode)"
```

`-PassThru` returns a process object; after the process finishes per API, you can read `ExitCode`. However, `-ArgumentList` follows PowerShell and Windows process-joining/quoting rules; it does not always preserve arbitrary argv boundaries for complex strings. When exact argument control is required, use `System.Diagnostics.ProcessStartInfo` with runtime-compatible APIs and test thoroughly.

A child's cwd is normally fixed **at spawn time**, and does not change if the parent switches directories later.

## 40. CMD/Batch: `%CD%`, `%~dp0`, and Current Directory

In a Windows batch file:

```bat
@echo off
setlocal DisableDelayedExpansion

echo Current directory: %CD%
echo Batch script directory: %~dp0
echo User profile: %USERPROFILE%

endlocal
```

`%CD%` reflects the CMD process's current directory, whereas `%~dp0` is the batch file's drive/path per CMD rules. They **do not automatically match**.

Note that `setlocal` scopes batch environment changes rather than initializing project configs, permissions, or tool versions. In CMD, inputs containing `%`, `!`, `^`, `&`, and quotes can undergo multiple expansion passes; never construct raw command lines from untrusted input.

## 41. CMD: `pushd`/`popd`, Status, and Exact Executables

A Windows skeleton using **illustrative** paths:

```bat
@echo off
setlocal DisableDelayedExpansion

set "WORKSPACE_DIR=C:\Work Area\Project A"
set "TOOL_EXE=C:\Tools\Example\report.exe"

if not exist "%WORKSPACE_DIR%\" (
    echo Workspace missing 1>&2
    exit /b 2
)
if not exist "%TOOL_EXE%" (
    echo Tool missing 1>&2
    exit /b 2
)

pushd "%WORKSPACE_DIR%"
if errorlevel 1 exit /b 2

"%TOOL_EXE%" --check
set "tool_exit=%ERRORLEVEL%"

popd
endlocal & exit /b %tool_exit%
```

This template applies only when the real executable exists and supports `--check`; it is not auto-run in this lesson. It demonstrates reversible cwd switching and capturing `ERRORLEVEL` immediately after the native tool.

Inside CMD parenthesized blocks, `%VAR%` may expand **when the parser reads the entire block**, so it may not reflect updates made inside the block; `!VAR!` follows delayed expansion rules instead. When writing batch automation with loops, plan variable expansion timing carefully and avoid corrupting paths containing `!`.

## 42. Cron: Declare Shell, PATH, and cwd in the Command Job

On Unix with a compatible cron implementation, an example crontab (illustration only, **do not add to schedule**):

```text
SHELL=/bin/sh
PATH=/usr/bin:/bin

# Job structure; uncomment only for an authorized deployment:
# 0 2 * * * cd /srv/reporting && /usr/bin/python3 /srv/reporting/jobs/report.py
```

Cron typically uses a minimal environment and a non-interactive shell, without reading the developer's `~/.bashrc`. Explicitly specify the executable version, config path, execution account, logging/output, and scheduler timezone if the job is time-sensitive.

Remember that `%` in the command field of many cron implementations has **special meaning**; prefer calling a script file rather than putting overly complex command strings in crontab. Never put raw secrets in visible commands or logs.

## 43. Systemd: `WorkingDirectory=` and `ExecStart=` Have Their Own Contract

Service unit illustration, do not deploy:

```ini
[Unit]
Description=Example report job

[Service]
Type=oneshot
User=reportbot
WorkingDirectory=/srv/reporting
Environment=LANG=C
EnvironmentFile=/etc/reporting/report.env
ExecStart=/usr/bin/python3 /srv/reporting/jobs/report.py
```

Explanation:

- `User=` sets identity, **without opening a login shell/profile** by default.
- `WorkingDirectory=` sets the service's cwd.
- `Environment=`/`EnvironmentFile=` supply environment in systemd syntax, **not Bash `source`**.
- `ExecStart=` is not shell-parsed by default; if shell syntax is required, opt into it deliberately and control inputs.
- Persistent storage can use `StateDirectory=`/`CacheDirectory=`/`RuntimeDirectory=` per systemd version and deployment policy.

Never put secrets directly in `Environment=` when platform credential mechanisms exist. The mere existence of `EnvironmentFile` does not prove all required keys exist or match schema: the app still needs preflight checks.

## 44. Windows Task Scheduler: "Start in" Differs From Program Path

When creating a task running PowerShell/native CLIs, separate clearly:

1. **Program/script:** the executable to launch.
2. **Arguments:** e.g., `-NoProfile`, `-File`, and the `.ps1` path.
3. **Start in (optional):** initial working directory of the process.
4. **Security options:** account, elevation status, and logon mode.
5. **Config path/secret location:** independent of desktop user profiles and mapped drives.

If "Start in" is omitted, a relative path like `.\report.json` may resolve in the task's default cwd, **not next to the script**. Use `$PSScriptRoot` to locate files packaged with the script, yet avoid writing output to the script directory if it is read-only.

`-NoProfile` reduces reliance on personal PowerShell profiles; if a tool previously worked only because of a profile, declare the dependency formally instead of re-enabling profiles carelessly.

## 45. CI Workflow: Explicitly Specify Working Directory and Tool Version

**GitHub Actions** syntax illustrating context verification, not a deployed workflow:

```yaml
name: Example validation
on: workflow_dispatch

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Check tool and directory
        working-directory: .
        shell: bash
        run: |
          set -euo pipefail
          test -d scripts
          command -v python3
          python3 --version
          printf 'cwd=%s\n' "$PWD"
```

`working-directory` is scoped to the step; jobs must specify the right subdirectory if sources live elsewhere. `ubuntu-latest` is a rolling runner label, **not a full toolchain pin**. For pipelines requiring reproducibility, use setup actions/tool caches/controlled images, version locks, and dependency checksums.

For secrets, use CI secrets/env mechanisms per policy rather than hardcoding tokens in YAML or printing `env` to logs. Config files must also be explicitly supplied or checked out cleanly.

## 46. Containers: `WORKDIR` Does Not Provision All Runtime Dependencies

**Conceptual** Dockerfile example:

```dockerfile
FROM example-base-image:version-pinned
WORKDIR /app
COPY ./app /app
USER 10001:10001
CMD ["/app/bin/worker", "--config", "/app/config/job.toml"]
```

These illustrative lines do not assume a real image exists; they serve only to practice reading configuration:

- `WORKDIR` sets the default cwd for subsequent instructions and container processes, though runtime can override it.
- `USER` selects the default UID/GID without automatically creating a home directory or passwd entry.
- Exec-form `CMD` avoids inserting an extra shell parser for arguments.
- `COPY` puts files into the image from the build context; config files may be mounted differently at runtime.
- Persistent data must use durable volumes/storage rather than relying solely on the container's writable layer.

Never bake secrets into `Dockerfile` `ENV` or build layers when policy requires a secret store. Having `WORKDIR=/app` in a container does not prove `/app` is writable by the selected UID.

## 47. Kubernetes: `workingDir`, `command`, `args`, and Config Injection

A container in a pod can be configured as:

```yaml
# Illustrative container spec snippet, not a complete Pod manifest:
name: report-worker
image: example/report-worker:pinned-version
workingDir: /work
command: ["/app/bin/worker"]
args: ["--config", "/etc/example/job.toml"]
env:
  - name: LOG_LEVEL
    value: "INFO"
```

`workingDir` and `command/args` serve **two distinct input roles**. Image contents, volume mounts, `securityContext`, and the runtime environment determine whether config files/working directory exist and are accessible.

Kubernetes ConfigMap/Secret mounts, `envFrom`, and `valueFrom` supply configuration depending on the use case, while still requiring permission controls, rotation, update semantics, and avoiding secret logging. `runAsUser` does not automatically make volumes writable.

## 48. Python `subprocess.run`: Pass `cwd`, `env`, and Args Explicitly

A Python application can pass a dedicated context to each child:

```python
import os
from pathlib import Path
import subprocess
import sys

workspace = Path("/srv/reporting")
script = workspace / "jobs" / "report.py"
config = Path("/etc/reporting/job.toml")

if not workspace.is_dir():
    raise RuntimeError("Workspace directory missing")
if not script.is_file():
    raise RuntimeError("Required job script missing")
if not config.is_file():
    raise RuntimeError("Config file missing")

# sys.executable ensures launching the same active Python runtime.
# Copying environment intentionally: use only with trusted children.
child_env = os.environ.copy()
child_env["REPORT_CONFIG"] = str(config)

result = subprocess.run(
    [sys.executable, str(script), "--config", str(config)],
    cwd=str(workspace),
    env=child_env,
    stdin=subprocess.DEVNULL,
    capture_output=True,
    text=True,
    encoding="utf-8",
    check=False,
    timeout=60,
)

if result.returncode != 0:
    raise RuntimeError(f"Job exited {result.returncode}")
```

**None of the paths in this example are required to exist on the learner's machine.** Before running for real, provision valid paths, permissions, and tool contracts. The snippet uses `os.environ.copy()` assuming the child is trusted code; if the child is untrusted, copying the whole environment can leak secrets. When needed, build an OS/runtime-appropriate allowlist instead of blindly stripping vital system variables.

`check=False` lets the app branch on `returncode` itself; `check=True` raises `CalledProcessError` on nonzero. `capture_output` buffers output in memory: for large output, use streaming, quotas, and drain both streams.

## 49. .NET `ProcessStartInfo`: Same Application, Per-Child Context

A .NET application can configure `ProcessStartInfo.WorkingDirectory`, `FileName`, `ArgumentList`, and `Environment`/`EnvironmentVariables` depending on runtime version.

```csharp
using System.Diagnostics;

var info = new ProcessStartInfo
{
    FileName = "/usr/bin/python3",
    WorkingDirectory = "/srv/reporting",
    UseShellExecute = false,
    RedirectStandardOutput = true,
    RedirectStandardError = true
};
info.ArgumentList.Add("/srv/reporting/jobs/report.py");
info.ArgumentList.Add("--config");
info.ArgumentList.Add("/etc/reporting/job.toml");
info.Environment["LOG_LEVEL"] = "INFO";

// This only configures ProcessStartInfo; it does not launch anything in this example.
```

`ArgumentList`/`Environment` syntax applies to modern .NET versions and **does not automatically exist identically on legacy .NET Framework**. When redirecting stdout/stderr, the parent must read both concurrently if output can be large; calling `WaitForExit` first and reading afterward can deadlock.

A child process **does not change cwd** when the parent changes location after spawning. Do not enable `UseShellExecute=true` just to make a shell "auto-find config", as launch/redirect semantics differ.

## 50. Toolchain Pinning: Command Name Is Not Version

A job specifying `python3`, `node`, or `git` **has not fully declared its toolchain**. There are at least three layers:

| Layer | Example | What Needs Locking/Verification |
|---|---|---|
| Executable | `/usr/bin/python3` | Exact binary path and install source |
| Version/runtime | Python 3.x, Node.js LTS, PowerShell 7.x | Minimum/compatible range and feature set |
| Dependencies | Package files, libraries, plugins, CLI plugins | Lockfile, checksums, repository, and cache policy |

Checking only `command -v python3` can still execute a version lacking syntax required by the project. Pinning an absolute binary path can still see its version drift if packages update underneath.

**Reproducibility comes from executable paths, versions, and dependencies together**, not just a command-lookup check.

## 51. How to Check Versions Without Drawing False Conclusions

A read-only example:

```bash
python3 --version
git --version
```

These commands are meaningful only once tools are installed at a known path; they may print version info to stdout or stderr depending on the program/version. Never parse them with a single universal regex across all CLIs.

If automation requires a specific API (such as a Python package or PowerShell cmdlet), **check feature availability** or declare a minimum version per tool docs. Never compare versions lexicographically as strings (`"3.9" > "3.10"`); parse versions into structured numeric components.

In CI/containers, use lockfiles, image digests, reproducible setups, and verify install outcomes; **`latest` is not a pinned version**.

## 52. Config Schema, Path, and Permissions Are Three Separate Checks

A path can be valid while the file violates schema:

```text
CONFIG_FILE=/etc/reporting/job.toml

Validations:
  1) Path is absolute and readable
  2) TOML content parses successfully
  3) Required fields are present and correctly typed
  4) Endpoint/job mode is allowlisted
  5) Referenced files/credentials are available
```

"File exists" does not ensure `output_format` is in the supported list or that secret references resolve.

When schema validation fails, report the **filename or key name** (if non-sensitive) and the specific error; never print the entire config. For configs holding secrets, redact/mask values before logging.

## 53. Command Running Does Not Guarantee Output Is Actually Right

This sequence can fail silently:

```text
child returns exit_code=0
parent prints "SUCCESS"
old output/report.json remains unchanged
downstream publishes stale artifact
```

Define business success conditions: new file created at the expected path, valid schema, matching timestamp/generation ID, valid record count, verified checksum, and successful publish/upload.

For critical outputs, use a **job-owned staging path**, validate, and then publish/rename **within filesystem and atomicity guarantees supported by the OS/API**. Never assume cross-filesystem renames are atomic or that every network filesystem mirrors local POSIX semantics.

## 54. Idempotency: Re-Runs Must Not Duplicate Side Effects

When a job times out, the caller may not know whether the child committed. Blind retries can generate duplicate reports, send emails twice, or double-update records.

An automation contract should include:

- Job/run ID or idempotency key.
- "Output already exists" policy (skip, atomic overwrite, versioned path).
- Distinguishing **transient errors** from permanent configuration errors.
- Bounded retries and controlled backoff.
- Separating computation from publishing/external side effects where possible.
- Checking whether an earlier run already completed.

**Never auto-retry** on `CONFIG_FILE missing` or `unsupported tool version`: those errors require fixing inputs, not hammering retries.

## 55. Timeouts, Cancellation, and Cleanup Belong to the Process Contract

Writing `tool --run` and hoping it stops on its own is insufficient:

1. Define maximum wait time or deadline.
2. Distinguish timeout, kill, nonzero exit code, and user cancellation.
3. Manage stdin/stdout/stderr if redirected; drain pipes to prevent deadlocks.
4. Ensure children/grandchildren are not orphaned, using platform-supported APIs.
5. Clean up temp files created by the job without **deleting another job's data**.
6. Record the final outcome rather than declaring success merely because the parent stopped waiting.

`SIGKILL`/power loss can bypass `trap`/`finally`. For leftover temp files, maintain a separate retention/cleanup policy tied to ownership and age.

## 56. Never Let Logs Leak Config and Secrets

Scripts easily leak secrets when `set -x`, `$DebugPreference`, verbose native tools, or `env` printing are enabled.

Log only essential metadata:

```text
job_id=weekly-2026-01
workspace=/srv/reporting
tool=report-cli
tool_version=2.x
config_source=/etc/reporting/job.toml
secret_source=managed-credential
exit_code=0
```

This is an illustrative log, not a real execution output. Never log token values, passwords, private keys, cookies, raw arguments containing credentials, or entire configs. Even home/project paths can expose usernames; tune log detail to the environment.

In pipelines where stdout carries JSON/CSV, send diagnostics to stderr/dedicated logs so downstream data stays uncorrupted.

## 57. Path Traversal, Symlinks, and PATH Hijacking at Trust Boundaries

User-supplied `WORKSPACE_DIR` or `TOOL_EXECUTABLE` variables are inputs. If a job has elevated privileges or touches sensitive data:

- Paths with `..` can escape the intended directory.
- Symlinks/reparse points can redirect reads/writes to other resources.
- Directories can be swapped after preflight (**TOCTOU**).
- Untrusted directories at the front of `PATH` can host same-named trojan executables.
- Config files can reference plugins/hooks that execute code automatically.
- Relative output paths can write elsewhere when cwd changes.

Merely checking "the path starts with `/srv/app`" **does not prove** it stays inside the trusted tree after resolving symlinks. Where strong guarantees are required, use safe APIs based on directory handles/canonicalization, owner/ACL checks, allowlists, and OS privilege separation.

Never run entire automation workflows as root/Administrator just to bypass an unexplained permission error.

## 58. Running as Another User Does Not Automatically Bring That User's Home, PATH, or Config

`sudo -u target_user program`, `sudo -i`, `su -`, and Windows `runas` produce different environments depending on launcher/policy. Service accounts may lack interactive login shells or writable home directories.

Therefore, the contract must specify:

- Which identity/token executes.
- Which directories that user may read/write.
- Where tool binaries live and who is permitted to modify them.
- Which config files/secret stores belong to that identity.
- Which environment is constructed by the launcher rather than personal profiles.

**Never use `sudo -E` reflexively** to keep the whole developer environment: it can carry secrets, loader variables, and untrusted PATH entries across a security boundary.

## 59. Varying the Environment Without Changing the Program: Matrix Testing

To uncover hidden dependencies, hold source code and inputs fixed while **intentionally varying** one layer at a time:

| Test Variable | Question |
|---|---|
| Cwd outside project | Does the script still locate the right config/sources? |
| Different Home | Does it read personal files or miss caches? |
| Minimal PATH | Which tools genuinely need to be declared? |
| `C` locale vs. UTF-8 | Are parsing, sorting, and text output stable? |
| UTC vs. local timezone | Are schedules/timestamps interpreted cleanly? |
| Different tool version | Does the script catch incompatible versions? |
| Missing configuration | Does it fail fast before writing data? |
| Invalid config schema | Does it error clearly without leaking secrets? |
| Read-only output dir | Does it stop cleanly without publishing fake success? |
| Non-interactive stdin | Does the job ever wait for a prompt? |
| Parallel job runs | Do they overwrite temp/artifacts? |
| Child returns nonzero | Does the status propagate to scheduler/CI? |

Do not alter system-wide locale/timezone/machine permissions to run lab exercises. Test those variables **strictly inside a child/subshell** or inspect mock fixtures.

## 60. Minimal Environment Does Not Equal Dropping Privileges or Sandboxing

A child launched with `env -i` or a custom PowerShell process environment may have very few variables, yet still run with the **same security identity** and resource permissions as its parent/launcher.

Likewise, a container with `WORKDIR` and `USER` does not automatically block all host access; sandboxing also involves namespaces, capabilities, mounts/ACLs, SELinux/AppArmor, process isolation, and other policies.

Thus separate:

- **Reproducibility:** inputs, cwd, tools, config, time, version.
- **Authorization:** user/token/groups/ACLs.
- **Isolation:** container sandboxes, security profiles, network policies.
- **Reliability:** timeouts, retries, output validation, cleanup.
- **Auditability:** log metadata, secret redaction, tracing.

An environment tweak can improve reproducibility, yet **never replaces** security controls.

## 61. Practice A — Distinguishing cwd, HOME, and PATH in Bash

In Bash/Unix, run:

```bash
printf 'Current working directory: '
pwd -P
printf 'HOME environment: <%s>\n' "${HOME-}"
printf 'PATH environment: <%s>\n' "${PATH-}"

if command -v python3 >/dev/null 2>&1; then
  printf 'python3 command found\n'
else
  printf 'python3 is not found in this shell\n'
fi
```

**Task:** explain why `HOME`, cwd, and Python's path do not need to live in the same folder. If you open a new terminal in a different directory, which values can change? If the tool is absent, **do not install it for this exercise**: the goal is practicing failure and diagnosis.

Do not paste full `PATH` into public support tickets if paths reveal account names or private details.

## 62. Practice B — Detecting Missing Required Variables in a Subshell

```bash
(
  unset WORKSPACE_DIR
  if [[ -z "${WORKSPACE_DIR-}" ]]; then
    printf 'Missing required config: WORKSPACE_DIR\n' >&2
  fi
)
printf 'Parent WORKSPACE_DIR=<%s>\n' "${WORKSPACE_DIR-}"
```

**Expected:** the missing-variable message prints from the subshell, while `WORKSPACE_DIR` in the parent **is not erased** by the inner `unset`. This lets you practice preflight checks without touching real configs.

Try writing a similar branch for `CONFIG_FILE`. Do not point it at a production directory just to pass validation.

## 63. Practice C — Inspecting Tool Resolution Without Using Aliases as Proof

```bash
if command -v git >/dev/null 2>&1; then
  printf 'Resolution reported by shell:\n'
  type -a git
else
  printf 'git unavailable\n'
fi
```

Bash `type -a` lists aliases/functions and executable versions found. A non-interactive pipeline/CI job will not necessarily have those aliases.

**Question:** if an alias `git` points to a custom function in a personal terminal, what must a script needing the real Git executable do? Answer: use a verified path or explicit toolchain setup and check the target binary's version/behavior.

## 64. Practice D — Safe Scoped Temporary Workspaces per Invocation

On Bash/Unix with `mktemp`, `rm`, and `rmdir`, this lab creates **a private directory** and cleans it up:

```bash
(
  set -e
  umask 077
  temp_base="${TMPDIR:-/tmp}"
  [[ -d "$temp_base" ]] || {
    printf 'No temporary directory available\n' >&2
    exit 2
  }

  job_tmp="$(mktemp -d "$temp_base/automation-lab.XXXXXXXX")"
  cleanup() {
    rm -f -- "$job_tmp/sample.txt"
    rmdir -- "$job_tmp"
  }
  trap cleanup EXIT

  printf 'temporary report\n' > "$job_tmp/sample.txt"
  printf 'Result from temporary workspace: '
  cat -- "$job_tmp/sample.txt"
)
```

**Expected:** prints `temporary report`. The lab does not delete `$TMPDIR`, `$HOME`, or any existing directory. `rmdir` refuses to delete a directory still containing other files; that is an intentional safety boundary.

In production, traps do not run after `SIGKILL` or power loss; add cleanup retention policies and handle write/close errors per storage contract.

## 65. Practice E — Changing cwd Only Inside a Subshell

```bash
printf 'Before: '
pwd -P
if [[ -n "${HOME-}" && -d "$HOME" ]]; then
  (
    cd -- "$HOME" || exit 2
    printf 'Inside subshell: '
    pwd -P
  )
fi
printf 'After: '
pwd -P
```

**Observation:** directories at `Before` and `After` must match unless the caller changed directories concurrently, even though the subshell moved to home. Never leave `cd "$HOME"` unquoted; spaces, Unicode, and special characters in paths must remain **a single argument**.

Compare this with calling `subprocess.run(..., cwd=...)`: there the child gets its cwd at spawn time without ever altering the parent's cwd.

## 66. Practice F — Minimal Environment Without Changing Identity

On typical Linux with `env` and `/bin/sh`:

```bash
env -i PATH=/usr/bin:/bin LANG=C /bin/sh -c '
  printf "cwd="
  pwd
  printf "PATH=<%s>\n" "${PATH-}"
  printf "HOME=<%s>\n" "${HOME-}"
  id -u
'
```

This is a **child process** with no caller-supplied `HOME`, yet the UID remains the user's OS-assigned UID under current policy. On some OSes/minimal containers, `/bin/sh` or `id` paths may differ: treat the exercise conceptually if a binary is absent.

**Question:** should an empty environment be treated as a security sandbox? No: environment and process identity/ACLs are separate layers.

## 67. Practice G — PowerShell Inspecting Three Types of Directories

```powershell
Write-Output "PowerShell location: $(Get-Location)"
Write-Output "Script directory: <$PSScriptRoot>"
Write-Output "User home: $HOME"
Write-Output "Process PATH: $env:PATH"
```

`$PSScriptRoot` can be empty at an interactive prompt, so this lab never uses it as a path to write files. If `python` or `git` is installed, you can inspect `Get-Command -All`, without installing anything new.

**Task:** explain why the same script can read config from a different location when run by Task Scheduler if the app resolves relative paths against cwd.

## 68. Practice H — PowerShell In-Memory Preflight

```powershell
$required = @{
    WorkspaceDir = 'C:\Example Workspace'
    ConfigFile = ''
    ToolExecutable = 'C:\Example Tools\tool.exe'
}

foreach ($name in @('WorkspaceDir', 'ConfigFile', 'ToolExecutable')) {
    if ([string]::IsNullOrWhiteSpace($required[$name])) {
        Write-Output "Missing required setting: $name"
    }
    else {
        Write-Output "Provided: $name"
    }
}
```

This exercise creates/modifies no files or processes. Expect a missing report for `ConfigFile`; the other two values are illustrative strings and **do not prove files exist**.

Further thought: after presence checks, validate path types, fully qualified paths, permissions, binary trust, or config schemas. Never log raw secret values—log only key names or sources.

## 69. Practice I — PowerShell Reversible Location Change

```powershell
$before = Get-Location
Write-Output "Before: $before"

if (Test-Path -LiteralPath $HOME -PathType Container) {
    Push-Location -LiteralPath $HOME
    try {
        Write-Output "Within scoped location: $(Get-Location)"
    }
    finally {
        Pop-Location
    }
}

Write-Output "After: $(Get-Location)"
```

**Expected:** the ending location matches the starting one. If `$HOME` is not an accessible directory on the host, the `if` branch skips changing location.

This tests **PowerShell scoping**, without altering machine PATH or profiles. For native programs run in parallel, pass `WorkingDirectory` per child instead of relying on global cwd.

## 70. Practice J — Compare Two Job Descriptions and Spot Hidden Dependencies

Consider **Job A**:

```text
command: python3 build.py
working_directory: implicit
configuration: implicit
output: ./report.json
tool_version: any
```

And **Job B**:

```text
command: /opt/toolchains/python/bin/python3
arguments: [/srv/reporting/build.py, --config, /etc/reporting/job.toml]
working_directory: /srv/reporting
required_configuration: [/etc/reporting/job.toml, REPORT_DIR]
output: /var/lib/reporting/report.json
tool_version: checked against supported range
exit_status: propagated and verified
```

Tasks:

1. In A, where does `build.py` resolve from? Unknown without cwd.
2. Is A guaranteed to run the right Python? No, depends on PATH and environment.
3. Is B automatically completely secure? No; you still must verify binary provenance, ACLs, config schema, secrets, output policy, version, and runtime failures.
4. If B runs in a container as a non-root UID, are those paths enough? Not yet; verify mounts/ownership/permissions.
5. If B's output must survive pod restarts, what is needed? Persistent storage/artifact store per contract.

**Lesson:** a more detailed job specification is not merely "longer"; it makes assumptions testable and auditable.

## 71. Diagnostic Matrix When Automation Scripts Behave Differently Across Environments

| Symptom | Common Cause | How to Verify/Fix |
|---|---|---|
| Script runs in IDE yet fails in cron | Different cwd/env/PATH | Print cwd, declare explicit PATH and executable |
| `./config.json` not found | Relative path against different cwd | Use absolute path, declare root explicitly |
| Tool reports "command not found" | PATH lacks binary | Check lookup inside **target process** |
| Right tool name yet behaves differently | Different binary/version | Check full executable path and version |
| Alias works in terminal yet fails in CI | Alias is not an executable dependency | Invoke binary with explicit args |
| `/bin/sh` reports `[[: not found` | Script uses Bash syntax under POSIX sh | Use Bash shebang and matching launcher |
| `date -d` fails on macOS | GNU-specific option on BSD tool | Use runtime API or check platform |
| `WORKSPACE_DIR` set yet job fails | Empty/relative/lacks permissions | Check type, absolute path, existence, ACLs |
| `CONFIG_FILE` path valid yet app fails | Invalid config content/schema/precedence | Parse/validate schema, check real source |
| Config overwritten by another file | Project/user/system config precedence | Check tool's override policy |
| Service reads admin's config | `HOME`/`USERPROFILE` differs by identity | Supply config path per service account |
| Job cannot find secret | Secret not injected into process | Check source/permissions, never print token |
| Job reads wrong environment's secret | Default value/hardcoded fallback | Fail fast, separate env and credentials |
| CMD fails on paths with spaces | Missing quotes/nested parsing | Preserve arg boundaries, use trusted paths |
| PowerShell `Get-Command` returns function | Name shadowed by alias/function | Use `-CommandType Application`/explicit path |
| `$LASTEXITCODE` holds old command's error | Stale native status variable | Capture immediately after native invocation |
| `if ! tool` loses original status | `!` negates exit status in Bash | Use `if tool; then ... else rc=$?` |
| `set -e` skips stopping in a branch | Shell context exception | Check errors explicitly |
| Cron job runs outside expected timezone | Scheduler timezone differs from job timezone | Check scheduler/cron implementation |
| `set -u` aborts on unset variable | Required env not passed | Validate variables before invocation |
| `$PSScriptRoot` empty at prompt | Not inside a script/module file context | Use explicit path or script file |
| Windows task writes file to wrong place | "Start in" unconfigured | Specify cwd/output path explicitly |
| Windows service misses mapped drive | Different logon session/identity | Use policy-approved path/network auth |
| Same binary runs yet Vietnamese text garbled | Encoding/locale mismatch | Declare encoding, test UTF-8 |
| Artifact gets different date on CI runner | Different timezone/local date default | Use UTC or explicit business timezone |
| Python runs yet misses libraries | Different interpreter/venv/dependencies | Invoke pinned toolchain Python |
| Node CLI fails after update | Toolchain/dependency version drift | Pin versions/lockfiles |
| `sudo -E` "fixes" error yet leaks secrets | Inherited untrusted environment | Supply only required variables per policy |
| Root-owned cache blocks user | Earlier tool run used different UID | Check owner and fix within authorized scope |
| `/tmp/report.json` vanishes | Temp/CI/container lifecycle | Publish to durable artifact store/volume |
| Output file exists yet contains stale data | Checked only exit code or file existence | Check freshness, schema, checksum |
| Partial upload succeeds | No commit/publish policy | Validate staging, idempotent retry |
| Retries send two emails/transactions | Missing idempotency key | Classify retryable errors, use idempotency |
| Child hangs in CI | Inherited stdin/prompt or full output pipe | Use DEVNULL/pipes with timeouts, drain outputs |
| Timeout hits yet child keeps running | Canceled wait without terminating tree | Apply proper reap/kill policy |
| Tool returns nonzero yet CI turns green | Exit status overwritten/ignored | Capture/propagate status |
| Pipeline reports success when earlier stage failed | Shell takes last-stage status | Check pipeline/`pipefail` per shell |
| Container runs as new `USER` and loses write access | UID/GID mismatches volume | Inspect mounts, ACLs, and security context |
| Parallel jobs overwrite output | Fixed path, missing locking/versioning | Per-run scratch and controlled publish |
| Config exists yet changes mid-run | Symlink/TOCTOU or concurrent deploy | Control path handles/ownership/reload |
| Env changed yet running service keeps old value | Process keeps env snapshot | Reload/restart via proper mechanism |
| Absolute executable still replaced | Writable parent directory/untrusted source | Directory permissions, checksum/signature/pinning |
| Logs leak tokens | `set -x`/verbose/env dump/args | Redaction and logging policy |
| Unreproducible on another machine | Missing version/config/source details | Record input manifest and runtime metadata |

**Recommended debug sequence:** identify **which process actually failed** → read **identity + cwd** → verify **executable path/version** → check **required config/secret sources** → verify **input/output paths and permissions** → inspect **stderr/exit status** → check **timeouts/retries/lifecycle**. Change only **one causal layer** per iteration to preserve reproducibility.

## 72. Operational Checklist for Jobs With Explicit Environments

1. **Record job name/purpose** and business success criteria.
2. **Identify the launcher**: terminal, cron, systemd, Task Scheduler, CI, or container.
3. **Choose explicit account/service identity**; never default to root/Administrator.
4. **Specify full cwd** or a single root path for resolving all relative paths.
5. **Never confuse cwd with the script directory or home**.
6. **Use absolute paths for critical configs/artifacts**.
7. **Verify required paths are fully qualified** per OS, not just existing.
8. **Verify directory/file types exist** at preflight.
9. **Verify read/write/traverse permissions** under the real identity, not just environment vars.
10. **Expect runtime I/O failures** even when preflight passed.
11. **Declare executables** and controlled installation/toolchain sources.
12. **Never use personal aliases/functions** as job dependencies.
13. **Check exact tool versions and required features**.
14. **Pin dependencies/lockfiles/image digests** for reproducibility.
15. **Avoid untrusted directories at the front of PATH** in privileged processes.
16. **Pass arguments separately**, never building shell command text from user input.
17. **Quote Bash paths** containing spaces, Unicode, globs, or leading dashes.
18. **Use `-LiteralPath` in PowerShell** when filenames must be treated literally.
19. **Understand CMD parse-time and delayed expansion**, never splicing raw input.
20. **Distinguish Bash, POSIX sh, PowerShell, and CMD** per running interpreter.
21. **Declare all required environment variables** and their meanings.
22. **Separate required vars from intentional optional defaults**.
23. **Fail fast when a required var is unset/empty** before any side effects.
24. **Never guess default secrets or production endpoints**.
25. **Validate config schema/types/allowlists**, not just file existence.
26. **Verify config precedence** against docs for the exact app version.
27. **Never `source`/`eval` untrusted configs** as shell code.
28. **Never pass raw secret values on the command line when safer channels exist**.
29. **Never print entire environment, args, or configs in logs**.
30. **Specify locale/timezone/encoding explicitly** when data depends on them.
31. **Create per-run temp workspaces** via safe creation APIs.
32. **Separate caches, state, output artifacts, and temporary data**.
33. **Grant proper output permissions/ACLs**; never use `chmod 777` as a blanket fix.
34. **Define overwrite/versioning/retention** for outputs.
35. **Validate outputs before publishing**, rather than trusting exit codes alone.
36. **Never use temp storage to hold the sole copy** across job/container restarts.
37. **Enforce timeouts and resource limits on child processes** to prevent infinite hangs.
38. **Drain stdout/stderr properly** when using process APIs with redirection.
39. **Capture exit status immediately after the tool**, before cmdlets/logs overwrite it.
40. **Distinguish config errors, tool failures, timeouts, and cancellations** when reporting errors.
41. **Classify retries by error type**, never retrying endlessly.
42. **Use idempotency keys** when jobs have side effects or can be retried.
43. **Clean up only job-owned resources**, never wiping workspaces/volumes blindly.
44. **Test from a cwd outside the project** and with a minimal environment.
45. **Test under the actual scheduler/CI/container** before declaring deployment complete.
46. **Test paths with spaces, Unicode, and special characters**.
47. **Test missing config, invalid schema, and incompatible tool versions** to verify fail-fast.
48. **Record version, config source, job ID, and sanitized exit status** with secrets redacted.
49. **Establish controlled config reload/update mechanisms** for long-running services.
50. **Have rollback and post-deploy monitoring** when changing tools, images, permissions, or data formats.

## 73. Self-Check Questions and Hints

1. Are working directory and script directory identical by default?
2. Is a relative path always resolved against the shell's cwd or by application-specific rules?
3. Why might a `cron` job fail to find `./config.toml`?
4. Does having `WORKSPACE_DIR` set prove the directory exists and is writable?
5. Why must project root and user home be kept distinct?
6. In Bash, is `BASH_SOURCE[0]` portable to `/bin/sh`?
7. Why is `cd` inside a subshell safer to control than changing cwd in a sourced shell?
8. Does a child process change cwd if the parent runs `cd` after spawning?
9. What does `PATH` govern when invoking an executable name containing no slashes?
10. Does `command -v` always prove a trustworthy executable binary path?
11. Why shouldn't personal aliases/functions be CI dependencies?
12. Does having a tool on PATH prove its version is compatible?
13. Why shouldn't version strings be compared lexicographically as text?
14. Does an absolute executable path by itself prove the binary is trusted?
15. Under what conditions does Bash `${REQUIRED:?message}` fail?
16. Does `set -u` catch a required var set to an empty string?
17. Does `[[ -f config ]]` guarantee the config schema is valid?
18. Why can `source config.env` execute arbitrary code?
19. Is there one universal config precedence order across all CLIs?
20. Why can a default production endpoint be dangerous?
21. When config holds a token, should logs print the key name or the raw value?
22. Why is `sudo -E` not a universally safe environment fix?
23. Does `env -i` change user IDs or create a sandbox?
24. Do `LC_ALL`, `TZ`, and encoding concern one issue or three separate issues?
25. Is `umask` an environment variable or process state?
26. When a tool writes successfully to `/tmp`, will the artifact definitely survive after a CI job?
27. Why is process exit code 0 insufficient to prove a new report was published?
28. Why does `if ! tool; then rc=$?` lose the original error code in Bash?
29. Does `set -e` automatically abort on every failing command?
30. Is PowerShell `$PSScriptRoot` always the working directory?
31. What three concepts are `$HOME`, `Get-Location`, and `$PSScriptRoot`?
32. Why are `Join-Path` and `-LiteralPath` useful for paths with spaces/wildcards?
33. When can `Get-Command` return a function instead of a native executable?
34. In PowerShell, how do `$LASTEXITCODE` and `$?` differ?
35. Can `Resolve-Path` make a relative path independent of the initial cwd?
36. Why shouldn't `Invoke-Expression` be used to join a tool path and config path?
37. How do CMD `%CD%` and `%~dp0` differ?
38. Why can delayed expansion in CMD corrupt paths containing `!`?
39. Which contract does `WorkingDirectory=` in systemd belong to?
40. Is systemd `EnvironmentFile=` a Bash source file by default?
41. What is the "Start in" property in Windows Task Scheduler for?
42. Why does PowerShell `-NoProfile` sometimes expose hidden dependencies?
43. Does `working-directory:` in CI pin Python/Node versions automatically?
44. Does `WORKDIR` in a Dockerfile ensure the output directory is writable?
45. Does Kubernetes `workingDir` automatically mount configs or secrets?
46. In Python `subprocess.run`, what do `cwd=` and `env=` affect?
47. What risk comes from passing `os.environ.copy()` to an untrusted child?
48. Why can retrying a timed-out job cause duplicate side effects?
49. Is testing "the job produced an output file" enough to prove the artifact was freshly updated?
50. Describe the diagnostic order for a job that fails only in CI while working in a terminal.

**Short answer hints:** (1) no; (2) depends on which layer resolves it; (3) cron cwd and environment differ; (4) no; (5) distinct storage roles and sources; (6) no; (7) leaves caller cwd untouched; (8) no, stays unchanged; (9) command lookup; (10) no, due to aliases/functions and provenance; (11) absent in non-interactive shells; (12) no; (13) `3.10` must not compare as text against `3.9`; (14) no, owner/provenance still matter; (15) unset or empty; (16) no; (17) no; (18) file executes as shell statements; (19) no; (20) can write to production unintentionally; (21) sanitized key name/source; (22) inherits secrets/untrusted PATH; (23) no; (24) separate locale, timezone, and byte encoding; (25) process state; (26) no; (27) may be stale/unvalidated output; (28) `!` negates status; (29) no; (30) no; (31) script directory, user home, and cwd; (32) preserves paths and avoids wildcard interpretation; (33) command shadowing; (34) Boolean vs. numeric native exit; (35) no, relative inputs still resolve from cwd; (36) shell/code injection; (37) cwd vs. batch file directory; (38) CMD parse/expansion; (39) service cwd; (40) no; (41) sets task cwd; (42) profile masked the dependency; (43) no; (44) no; (45) no; (46) child cwd and environment; (47) leaks secrets/loader vars; (48) missing idempotency/commit detection; (49) no, check freshness/schema/checksum; (50) process/identity → cwd → executable/version → config/secret → paths/permissions → exit/outputs/timeout.

## 74. Summary

Resilient automation starts with a **verifiable execution contract**: a job must know which directory it runs in, which exact executable/version it calls, where required configuration comes from, under which identity it runs, and where outputs belong. **No promise of "it works on my machine" can substitute for that contract.**

With Bash, validate required variables, paths, tools, and error codes before writing data, and scope cwd changes in subshells where appropriate. With PowerShell, distinguish `$PSScriptRoot`, `$HOME`, and `Get-Location`, invoke native tools via verified paths, and check `$LASTEXITCODE`. With CMD/batch, master `%CD%`, `%~dp0`, and expansion timing. In Python/.NET applications, pass explicit `cwd`, `env`, and argument lists per child. For cron, systemd, Task Scheduler, containers, and CI, declare context at **the exact launcher layer** without relying on personal shell profiles.

When a job fails, **do not rush to escalate privileges or copy an entire environment**. Inspect identity, cwd, tool paths and versions, config schemas/secrets, output permissions, execution status, and artifact lifecycles. Applying these `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` principles lets you build pipelines and scripts that are readable, secure, reproducible, and verifiable across environments.