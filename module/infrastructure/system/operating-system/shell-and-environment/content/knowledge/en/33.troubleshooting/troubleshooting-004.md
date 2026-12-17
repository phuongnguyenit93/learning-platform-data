# Checking a Required Set of Variables Without Exposing All Secrets

## 1. Scenario: "Are the Environment Variables Configured?"

A deployment job needs three environment variables: a service address, a runtime mode, and an authentication token. When the job fails due to missing configuration, the first check that comes to mind is:

```sh
# DO NOT RUN in an environment with secrets:
# env
# printenv
# export -p
```

These commands can display **every environment variable visible to the process**. Alongside harmless values like `LANG` or `PATH`, there may be access tokens, passwords, database connection strings, service keys, and internal metadata. If the output goes into CI logs, a shared terminal, or a support ticket, a "quick debug" action can turn into a data-exposure incident.

This lesson belongs to the **Troubleshooting** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The overall module goal is to master shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, processes, and differences between Bash and PowerShell to write safe, testable automation. Here, we tackle a narrow yet critical task: **check an exact list of required variables and report present/missing/invalid status without printing sensitive values**.

This is a guide to preventing secret leakage, not a method to confirm whether a token actually has permission to access a service. "Variable exists" and "credential works" are **two different conclusions**.

### 1.1. Learning Objectives

After this lesson, you can:

- Explicitly define the **allowed set of variable names to check** instead of listing the entire environment.
- Distinguish **undeclared (*unset*)**, **declared but empty**, **present**, and **format-invalid** values.
- Display **only status**, without showing the content, prefix, suffix, length, or fingerprint of a secret unless required.
- Write safe checks in POSIX `sh`, Bash, PowerShell, CMD/batch, and Python.
- Understand child process **environment inheritance** and why a variable in a terminal is not guaranteed to exist in a job/container.
- Avoid leak vectors via `set -x`, `Write-Debug`, logging, exceptions, arguments, CI job outputs, and artifacts.
- Check remotely over Docker/SSH without "dumping" the container's or host's environment.
- Design exit codes, error messages, and status tables easy to automate without putting secrets into logs.
- Create safe mock test cases, including values with spaces, special characters, or unexported variables.

### 1.2. Operating Principle

**Check known names; do not discover all values.** A good diagnostic command looks like:

```text
service_endpoint: PRESENT
runtime_mode: PRESENT
service_credential: MISSING
configuration_check: FAILED
```

The labels above are **approved business aliases**, not variable contents. The output contains no passwords, tokens, or URLs with embedded credentials.

Do not turn a missing-configuration check into a secret-displaying mechanism; what is usually needed to fix the error is simply **which variable needs to be added and why the current process cannot see it**.

## 2. Environment Belongs to Each Process, Not a Global Secret Store

Environment variables are **name -> value** pairs attached to a process's environment. When a process spawns a child process, it can pass a new environment set or let the child inherit the existing environment. The environment is **not** a system-wide key/value table that every process sees identically.

### 2.1. Diagram of a Variable's Path

```mermaid
flowchart TD
    A["Secret manager / operator configuration"] --> B["Launcher or CI runner"]
    B --> C["Parent process: shell / application"]
    C --> D{"Is variable passed to child?"}
    D -->|"Yes"| E["Child process sees name and value"]
    D -->|"No"| F["Child process lacks that variable"]
    E --> G["Check exact variable name"]
    F --> G
    G --> H["Output status only: PRESENT / EMPTY / MISSING"]
    H --> I["Exit code + minimal diagnostics"]
```

**Diagnostics must run in the context of the process needing the fix.** Typing `echo "$TOKEN"` in a personal terminal does not prove that a service launched by systemd, Task Scheduler, a container, or a CI runner received that variable.

### 2.2. Shell Variables Differ from Exported Environment

In a POSIX/Bash shell:

```sh
LOCAL_ONLY=example
export EXPORTED_VALUE=example
```

`LOCAL_ONLY` is a shell variable; `EXPORTED_VALUE` is marked to be passed to child processes when the shell launches programs normally.

A shell may know the value of `LOCAL_ONLY`, yet a child Python/Node process usually **will not receive** it if it has not been exported. Therefore, checking **in the shell** and checking **in the program actually consuming the variable** can yield different results.

### 2.3. One Process Does Not Automatically See Another Process's Changes

If a shell already launched a job and you then edit the environment in another terminal, the running job usually **will not receive that update**. Nor can a child process "export back" its environment into the parent shell after it exits.

For a new variable to take effect, **configure the launcher** and restart/reload the process according to the service's lifecycle when appropriate. Do not try to fix it by dumping all variables and manually copying secrets into a terminal.

### 2.4. Windows and Unix Environments Are Not Completely Identical

| Aspect | Unix/POSIX shell | Windows/PowerShell/CMD |
| --- | --- | --- |
| Common reference form | `$NAME` or `${NAME}` | PowerShell `$env:NAME`; CMD `%NAME%` |
| Case sensitivity of names | Usually case-sensitive | Windows usually compares environment names case-insensitively |
| Passing to child | `export`ed variables | Process/launcher environment block |
| Distinguishing unset and empty | Shell has appropriate parameter expansion | Environment/runtime APIs may represent empty differently |
| Startup/profile | Interactive/login/noninteractive differ | Process/User/Machine scopes and startup hosts differ |
| Checking secrets | Check status, do not print value | Same; avoid full `Get-ChildItem Env:` |

**Do not rely on a single case-sensitivity rule** when moving scripts across Linux, macOS, Windows, and containers.

## 3. Precisely Define "Required Variables" Before Writing Commands

More important than syntax is the **checking contract**. A service might need three different kinds of variables:

| Kind | Example Name | Minimum Condition | Should Value Be Printed? |
| --- | --- | --- | --- |
| Credential | `SERVICE_TOKEN` | Present, usually non-empty | **No** |
| Endpoint | `SERVICE_URL` | Present, URL compliant with policy | Do not print raw URL if it contains query/credentials |
| Mode | `APP_MODE` | One of `dev`, `test`, `prod` | Print only if approved; status is best |
| Path | `WORK_DIR` | Present, under allowed root, proper permissions | May be sensitive; do not print arbitrarily |
| Boolean flag | `FEATURE_ENABLED` | `true` or `false` per contract | May print `VALID/INVALID` status |
| Optional setting | `HTTP_PROXY` | May not exist | Do not treat absence as error if optional |

### 3.1. Suggested Status Set

A check can produce these statuses:

- **MISSING:** variable name does not exist in the environment of the running context.
- **EMPTY:** name exists, yet value is empty (where the runtime distinguishes it).
- **PRESENT:** name exists and value is non-empty.
- **INVALID:** has a value, yet fails format/domain rules.
- **UNVERIFIED:** could not verify due to API error, permissions, launcher, or an environment unable to distinguish.

For credential variables, **PRESENT does not mean AUTHENTICATED**. Testing actual authentication over the network may require a separate step with proper permissions, timeouts, and safe logging.

### 3.2. Empty Differs from Whitespace

The values `""` (zero-length string) and `"  "` (two spaces) are not the same. Some applications treat whitespace-only as invalid, while others allow spaces as valid data.

Do not arbitrarily **trim a secret and print it to inspect**. If policy requires "nonblank," evaluate the condition in memory and report only `INVALID`; be mindful of Unicode whitespace and target-language rules.

### 3.3. Variable Name Set Must Be Restricted

The check list should be an **allowlist defined by the operations team**:

```text
required:
  - SERVICE_TOKEN
  - SERVICE_URL
  - APP_MODE
optional:
  - LOG_LEVEL
```

This is an illustrative example, not a file to create. Avoid scanning all names and printing a list of "variables that look like password/token," because even variable names can reveal internal technology or topology.

### 3.4. Decide Output Format Beforehand

If the script is used by CI as a gate, specify:

1. Print **at most approved labels**.
2. Return **exit 0 when all requirements pass**.
3. Return a **fixed nonzero code** when missing or invalid.
4. Never emit secrets to stdout, stderr, exceptions, command lines, or artifacts.
5. If MISSING and EMPTY cannot be distinguished, **report the limitation explicitly** rather than guessing.

### 3.5. Do Not Turn Logs into an Authentication Source

A line `SERVICE_TOKEN: PRESENT` only proves "there is a value under that name at check time." The token can still be **expired, wrong scope, revoked, or pointing to the wrong environment**.

When validity must be verified, call a safe check endpoint using an HTTP client that **does not print credentials or embed them into URLs or command-line arguments**, and classify connection errors, auth errors, and server errors separately. Do not paste credentials into debug tools just to test arbitrarily.

## 4. POSIX `sh`: Checking Fixed Names Without Printing Values

In POSIX shells, parameter expansion provides a way to check **whether a name is set** without listing the entire environment.

### 4.1. Two Basic Tests

For a **fixed** variable name:

```sh
# If variable is unset: result is empty.
# If set, even to empty string: result is x.
[ "${SERVICE_TOKEN+x}" = x ]

# If variable has at least one character: condition is true.
[ -n "${SERVICE_TOKEN-}" ]
```

Explanation:

- `${SERVICE_TOKEN+x}` returns literal `x` if the name is **set** in the shell, even when its value is empty.
- `${SERVICE_TOKEN-}` returns the value if set; if unset, it returns an empty string **without failing under `set -u`**.
- These expressions can be used **inside conditionals**, without printing or storing the real value in logs.
- `[ -n ... ]` only checks **nonzero length**; it does not prove the value is valid.

Do not write `echo "SERVICE_TOKEN=$SERVICE_TOKEN"` before the check just to see whether it exists.

### 4.2. Full Pattern for Three Known Names

The example below is a **POSIX sh script**. It writes none of the variable values to output. The first two names are treated as potentially sensitive; `APP_MODE` is checked against an allowed domain.

```sh
#!/bin/sh
# Run as a standalone script, do not source into the working shell.
# Do not run with shell tracing (-x).
set -u

failed=0

if [ "${SERVICE_TOKEN+x}" != x ]; then
    printf 'service_credential: MISSING\n' >&2
    failed=1
elif [ -z "$SERVICE_TOKEN" ]; then
    printf 'service_credential: EMPTY\n' >&2
    failed=1
else
    printf 'service_credential: PRESENT\n'
fi

if [ "${SERVICE_URL+x}" != x ]; then
    printf 'service_endpoint: MISSING\n' >&2
    failed=1
elif [ -z "$SERVICE_URL" ]; then
    printf 'service_endpoint: EMPTY\n' >&2
    failed=1
else
    printf 'service_endpoint: PRESENT\n'
fi

if [ "${APP_MODE+x}" != x ]; then
    printf 'runtime_mode: MISSING\n' >&2
    failed=1
else
    case "$APP_MODE" in
        dev|test|prod)
            printf 'runtime_mode: VALID\n'
            ;;
        *)
            printf 'runtime_mode: INVALID\n' >&2
            failed=1
            ;;
    esac
fi

if [ "$failed" -ne 0 ]; then
    printf 'configuration_check: FAILED\n' >&2
    exit 2
fi

printf 'configuration_check: PASSED\n'
exit 0
```

**Security observations:**

1. Output contains only **fixed labels** and **statuses**, no token strings or URLs.
2. The script uses `set -u` yet never reads an unset variable because it checks `${NAME+x}` first.
3. `case` inspects `APP_MODE` in memory yet outputs only status; it does not print invalid raw input to stderr.
4. `failed=1` accumulates errors to report **all names needing attention**, rather than stopping at the first variable.
5. Exit code `2` is an **example convention** of this script, not a universal standard error code across all software.

A URL can be "PRESENT" yet invalid; in this example we **only** check that the URL exists and is non-empty, without parsing scheme/host. If the contract requires a valid URL, add a check inside the application using a URL parser API.

### 4.3. Why Avoid `set -x` for Diagnostics?

Shell tracing can print **commands after parameter expansion**. A harmless-looking condition:

```sh
# DO NOT enable tracing when handling secrets:
# set -x
# [ -z "$SERVICE_TOKEN" ]
```

can cause the contents of `SERVICE_TOKEN` to appear in trace lines on stderr. **Even if the script has no `echo`**, values can still leak through tracing.

For scripts handling secrets, ensure tracing is not enabled **before accessing variables**, do not run with `sh -x`, do not enable `set -x` in a wrapper/CI step, and do not pass expressions with secrets through similar verbose modes. Turning tracing off after leaking data **does not erase already-written logs**.

### 4.4. `set -u` Failure with Unset Variables

The snippet:

```sh
#!/bin/sh
set -u
# NOT ROBUST: script may abort if unset.
# if [ -z "$SERVICE_TOKEN" ]; then ...; fi
```

can trigger an expansion error when the variable is unset and abort **before printing a safe status**. Use `${SERVICE_TOKEN-}` or check presence with `${SERVICE_TOKEN+x}` first.

Do not put token contents into the developer-written message of `${VAR:?message}`; best to use a static message without values or raw input.

### 4.5. `${VAR?}` and `${VAR:?}` Differ

In POSIX shell parameter expansion:

- `${VAR?message}` raises an error if the variable is **unset**.
- `${VAR:?message}` raises an error if the variable is **unset or empty**.
- `${VAR+x}` checks **set** status without returning the value.

Compact checks are useful when a script only needs to fail fast, whereas a diagnostic needing to **list multiple variables** and distinguish MISSING/EMPTY should generally use explicit `if/elif` blocks as above.

### 4.6. This Checks Inside the Shell, Not Whether Exported

If you **source** this script into an interactive shell, it may see unexported shell variables. An external executable invoked afterward **may not inherit that variable**.

Therefore:

- For **environment variables a service must receive**, run the script as **an actual child process** inside the same launcher/context as the service.
- For sourced library functions, check export status separately or have the launcher execute a child probe.
- Do not equate "the current shell knows the variable" with "every application will receive the variable."

## 5. Bash: Checking Multiple Names via an Allowlist Without `eval`

Bash offers list features like arrays and variable-existence checks. Using a **fixed allowlist** lets code scale without repeating 20 `if` blocks.

### 5.1. `[[ -v name ]]` and Indirect Parameter Expansion

On Bash versions supporting `[[ -v ]]` (e.g., Bash 4.2+), `[[ -v VAR ]]` checks whether a variable exists. Indirect expansion `${!name}` retrieves the **value of the variable named inside `name`**.

Example:

```bash
#!/usr/bin/env bash
set -u

name='SERVICE_TOKEN'  # Literal from allowlist, not from user.

if [[ ! -v "$name" ]]; then
    printf 'service_credential: MISSING\n' >&2
elif [[ -z "${!name}" ]]; then
    printf 'service_credential: EMPTY\n' >&2
else
    printf 'service_credential: PRESENT\n'
fi
```

**Limitation:** `[[ -v ]]` checks **variables in the current Bash**. Thus, the script should be **executed as a separate process**, not sourced into the parent shell if the goal is to confirm the variable is exported to child programs.

**Do not use arbitrary external variable names** with indirect expansion, `eval`, or array-subscript references. In this context the list of names is a **developer-controlled literal** consisting solely of simple identifiers.

### 5.2. A Check Loop Keeping Names and Labels Separate

```bash
#!/usr/bin/env bash
set -u
# Bash >= 4.2. Do not enable xtrace during checks.

required_names=(SERVICE_TOKEN SERVICE_URL)
public_labels=(service_credential service_endpoint)
failed=0

for i in "${!required_names[@]}"; do
    name="${required_names[i]}"
    label="${public_labels[i]}"

    if [[ ! -v "$name" ]]; then
        printf '%s: MISSING\n' "$label" >&2
        failed=1
    elif [[ -z "${!name}" ]]; then
        printf '%s: EMPTY\n' "$label" >&2
        failed=1
    else
        printf '%s: PRESENT\n' "$label"
    fi
done

if (( failed )); then
    printf 'configuration_check: FAILED\n' >&2
    exit 2
fi

printf 'configuration_check: PASSED\n'
```

The two arrays `required_names` and `public_labels` correspond positionally. In production you can use a reviewed mapping structure, yet **never take a list from a user request and automatically query arbitrary variable names**.

### 5.3. Bash and POSIX Compatibility

`[[ ... ]]`, indexed arrays, `${!name}`, and `(( ... ))` are Bash syntax, **not universal POSIX sh**. Default macOS on many versions ships Bash 3.2; if such compatibility is needed, use the **POSIX sh example in Section 4** or deliberately select a sufficiently new Bash runtime.

Do not change the shebang from `#!/usr/bin/env bash` to `#!/bin/sh` while keeping array syntax.

### 5.4. Dynamic Variable Names Do Not Need `eval`

Avoid the pattern:

```bash
# DO NOT USE:
# eval "printf '%s\n' \$$name"
```

It both creates another parsing pass and easily prints the raw secret. If you need to read a name **already in an allowlist**, Bash indirect expansion (used only inside the test) or the application language's environment API suffices.

### 5.5. Checking `whitespace-only`

For some non-secret configs, policy may require values not to consist solely of whitespace. **Do not use `echo` to peek at credentials.** For secrets, first consider whether trimming is even appropriate: spaces can be valid characters in secrets on some systems.

If you need to validate a value, perform **in-memory validation** and output only `VALID/INVALID`. Avoid running regex validation over `env`/`printenv` output written to logs or temporary files.

## 6. Proving the Variable Actually Reaches Child Processes: Do Not Check Only in the Shell

A classic bug: a variable appears in the current shell, yet a Java/Python/Node program does not see it because it **was not exported** or the launcher supplies a different environment.

### 6.1. Safe Experiment with Demo Variables

**Do not use real tokens.** In Bash:

```bash
#!/usr/bin/env bash
set -u

DEMO_LOCAL_ONLY=local
export DEMO_EXPORTED=visible_to_child

printf 'Shell variable present: '
if [[ -v DEMO_LOCAL_ONLY ]]; then
    printf 'YES\n'
else
    printf 'NO\n'
fi

# A child process only sees the exported environment.
python3 -c '
import os
print("child sees DEMO_LOCAL_ONLY:", "DEMO_LOCAL_ONLY" in os.environ)
print("child sees DEMO_EXPORTED:", "DEMO_EXPORTED" in os.environ)
'
```

Expected output when run in a clean environment with Python 3 available:

```text
Shell variable present: YES
child sees DEMO_LOCAL_ONLY: False
child sees DEMO_EXPORTED: True
```

This example checks only **demo names** and prints the value of no variable. If `DEMO_LOCAL_ONLY` was already exported from the parent environment before the script began, reassigning it does not necessarily remove the **export attribute**. Thus, run in a clean/separate shell or use unique demo names to observe the difference accurately.

### 6.2. Child Environments Can Be Replaced by Launchers

An application may spawn a child process with a **custom environment** instead of inheriting by default. Even if exported in the parent shell, a wrapper can drop or override variables when invoking:

- Python `subprocess.run(..., env=custom_mapping)`.
- Node `spawn(..., {env: customObject})`.
- .NET `ProcessStartInfo.Environment`.
- Docker/Compose/Kubernetes with container-specific environments.
- systemd, Task Scheduler, or supervisor with service-specific configs.

To diagnose accurately, run the probe **with the exact same launcher and context** as the real program, without modifying service code to print the entire environment.

### 6.3. Do Not Inspect Environment Lists by Dumping

Error-prone patterns:

```sh
# DO NOT DO THIS:
# env | grep TOKEN
# printenv | sort
# set | grep -E '(KEY|PASSWORD)'
```

Even when looking only for names, the output can contain **raw values** or pass through unintended log collectors. A command like `env | grep NAME` already pipes the **entire environment** through `grep`, instead of checking only permitted names.

Prefer checking each variable directly as in Sections 4–5, or querying the environment API by an **exact list of names** and printing only status.

## 7. PowerShell: Checking Exact Names via the Environment API

In PowerShell, environment variables can be accessed via `$env:NAME`, the `Env:` provider, or .NET's `System.Environment` API. When diagnosing secrets, using the **single-variable API** is a clear choice because it avoids enumerating the entire provider.

### 7.1. `GetEnvironmentVariable` and `Process` Scope

```powershell
$name = 'SERVICE_TOKEN'
$value = [System.Environment]::GetEnvironmentVariable(
    $name,
    [System.EnvironmentVariableTarget]::Process
)

if ($null -eq $value) {
    Write-Output 'service_credential: MISSING'
}
elseif ($value.Length -eq 0) {
    Write-Output 'service_credential: EMPTY'
}
else {
    Write-Output 'service_credential: PRESENT'
}

$value = $null
```

This reads the value into an **in-memory** variable to perform the test. It **does not print the value**. Setting `$value = $null` only drops the reference in scope; it **does not guarantee wiping every copy of the secret from RAM**, the environment block, or garbage-collected memory.

In runtimes that support distinguishing them, `$null` usually corresponds to an absent variable, while an empty string has `Length = 0`. However, **how empty variables are stored/set** varies by PowerShell version, .NET, and OS. If the API/runtime does not preserve empty variables, a `MISSING` report cannot be taken as proof that the operator never set the variable to an empty string.

### 7.2. Multi-Name Check Pattern Without Reading All of `Env:`

```powershell
# Run as an independent script in the process to diagnose.
$required = @(
    @{ Name = 'SERVICE_TOKEN'; Label = 'service_credential' },
    @{ Name = 'SERVICE_URL';   Label = 'service_endpoint' }
)

$failed = $false

foreach ($item in $required) {
    $name = [string]$item.Name
    $label = [string]$item.Label
    $value = [Environment]::GetEnvironmentVariable(
        $name,
        [EnvironmentVariableTarget]::Process
    )

    if ($null -eq $value) {
        Write-Output ("{0}: MISSING" -f $label)
        $failed = $true
    }
    elseif ($value.Length -eq 0) {
        Write-Output ("{0}: EMPTY" -f $label)
        $failed = $true
    }
    else {
        Write-Output ("{0}: PRESENT" -f $label)
    }

    $value = $null
}

$mode = [Environment]::GetEnvironmentVariable(
    'APP_MODE', [EnvironmentVariableTarget]::Process
)

if ($null -eq $mode) {
    Write-Output 'runtime_mode: MISSING'
    $failed = $true
}
elseif (@('dev', 'test', 'prod') -ccontains $mode) {
    Write-Output 'runtime_mode: VALID'
}
else {
    Write-Output 'runtime_mode: INVALID'
    $failed = $true
}

if ($failed) {
    Write-Output 'configuration_check: FAILED'
    exit 2
}

Write-Output 'configuration_check: PASSED'
exit 0
```

**Notable points:**

- `$required` contains two **fixed names** and two **public labels**, no values.
- Does not use `Get-ChildItem Env:`, `dir Env:`, `Get-Item Env:SERVICE_TOKEN`, or expressions printing `$env:SERVICE_TOKEN`.
- `-ccontains` performs a **case-sensitive** domain check for `APP_MODE` in the example. This is an application-level policy, distinct from how the OS compares **environment variable names**.
- Exit code is explicitly set at the end of the script; `Write-Output` lines contain no secrets.

### 7.3. `Process`, `User`, and `Machine` Scopes Do Not Substitute for One Another

On Windows, PowerShell/.NET can access environment settings persisted at User or Machine scope. Yet a **running service** uses the environment of its **specific process**, and does not automatically sync in real time with every registry or user profile change.

When verifying "did the current app receive the variable?", use **Process scope**, running in the exact app/launcher context. A value stored in User/Machine scope **does not guarantee** that an earlier-started process or one running under another service account sees it.

### 7.4. Case and Empty-Value Differences on Windows

On Windows, environment lookups are usually **case-insensitive** on variable names, whereas Unix is usually case-sensitive. Some PowerShell versions treat `$env:NAME = ''` as unset, while other runtimes retain empty values.

Therefore, **do not rely on a "set empty then check" trick** without checking versions, and when `MISSING` is reported, also inspect how the launcher passes variables—not just the check logic.

### 7.5. PowerShell Commands to Avoid When Secrets Are Present

```powershell
# DO NOT RUN in terminals/logs with secrets:
# Get-ChildItem Env:
# Get-Item Env:SERVICE_TOKEN
# $env:SERVICE_TOKEN
# [Environment]::GetEnvironmentVariables()
# Get-ChildItem Env: | Out-File diagnostic.txt
```

`Get-ChildItem Env:` lists variables along with their values. `Get-Item Env:SERVICE_TOKEN` can display the value as an object property. Even if you only glance at it visually, transcripts, screen sharing, or CI logs can record the contents.

When diagnosing in PowerShell, do not use `Format-List *` or output objects containing secrets hoping the formatter will redact them. **Construct a new status object** containing only labels and statuses.

### 7.6. Tracing and Transcripts

PowerShell has logging mechanisms such as transcripts, verbose/debug streams, and script/block logging depending on organizational policy. A command handling secrets can be recorded by host or auditing mechanisms; **not calling `Write-Output $secret` does not absolutely guarantee no copy exists in environment logs**.

Diagnostic design should avoid building command lines containing values, avoid verbose/debug output revealing data, and comply with organizational logging/secrets policies. Do not disable system auditing just to "make evidence vanish"; instead, reduce sensitive data passing through recorded surfaces.

## 8. CMD/Batch: Check `if defined` Instead of Printing `set`

CMD is still used in legacy scripts or Windows CI. It has different expansion syntax than Bash/PowerShell and limitations distinguishing set-but-empty variables.

### 8.1. A Batch Script Printing Only Status

```bat
@echo off
setlocal DisableDelayedExpansion
set "FAILED=0"

if defined SERVICE_TOKEN (
    echo service_credential: PRESENT
) else (
    echo service_credential: MISSING_OR_EMPTY
    set "FAILED=1"
)

if defined SERVICE_URL (
    echo service_endpoint: PRESENT
) else (
    echo service_endpoint: MISSING_OR_EMPTY
    set "FAILED=1"
)

if "%FAILED%"=="0" (
    echo configuration_check: PASSED
) else (
    echo configuration_check: FAILED
)

endlocal & exit /b %FAILED%
```

**Technical note:** Inside a parenthesized block, CMD can **expand `%VAR%` when the whole block is parsed**. The example sets/reads `%FAILED%` in separate blocks to avoid timing pitfalls, though real batch scripts must be carefully tested when adding loops/nesting.

**More importantly:** `if defined NAME` in batch checks per CMD semantics, and `set "NAME="` typically **unsets** the variable. You cannot assume it distinguishes an empty environment entry from an absent one like Unix APIs; hence the output explicitly says `MISSING_OR_EMPTY`.

### 8.2. Do Not Use `set NAME` to Check Presence

```bat
@echo off
rem DO NOT USE:
rem set SERVICE_TOKEN
rem echo %SERVICE_TOKEN%
```

`set SERVICE_TOKEN` can **print all values** of variables whose names start with that string. It can match more variable names than expected. Do not use it to debug secrets.

### 8.3. Why Disable Delayed Expansion in the Example?

Delayed expansion handles `!NAME!` syntax at a different phase and can alter how CMD interprets strings containing `!`. This check pattern **does not need to expand secret values**, so keeping `DisableDelayedExpansion` is a lower-risk choice.

This does not mean `setlocal DisableDelayedExpansion` is a security sandbox or fixes all batch quoting issues. If distinguishing MISSING/EMPTY or handling complex Unicode variables is required, **PowerShell/.NET or an application with a clear environment API** is usually better suited.

### 8.4. Batch Should Not Return Raw Values via Exit Code

Exit codes are solely process status, not for encoding secret values. A script using `exit /b 0` on pass or `exit /b 1` on missing lets CI check **without needing to know the credential**.

In problems with multiple config errors, printing labels `credential: MISSING_OR_EMPTY` and `endpoint: PRESENT` gives operations enough info to know what to fix.

## 9. Python: Use `os.environ` with a Predefined List of Names

In Python, `os.environ` provides the environment mapping of the **current Python process**. You can check `name in os.environ` to distinguish **absent names** from **empty values**, insofar as the OS/runtime supports representing empty.

### 9.1. Function Returning Status, Not Secret Values

```python
import os

REQUIRED = {
    "SERVICE_TOKEN": "service_credential",
    "SERVICE_URL": "service_endpoint",
}

def state_of(name: str) -> str:
    if name not in os.environ:
        return "MISSING"
    if os.environ[name] == "":
        return "EMPTY"
    return "PRESENT"

failed = False
for name, public_label in REQUIRED.items():
    state = state_of(name)
    print(f"{public_label}: {state}")
    if state != "PRESENT":
        failed = True

mode = os.environ.get("APP_MODE")
if mode is None:
    mode_status = "MISSING"
elif mode in {"dev", "test", "prod"}:
    mode_status = "VALID"
else:
    mode_status = "INVALID"

print(f"runtime_mode: {mode_status}")
if mode_status != "VALID":
    failed = True

print("configuration_check:", "FAILED" if failed else "PASSED")
raise SystemExit(2 if failed else 0)
```

**Contract:** the program outputs only **labels and statuses**. It does not output secret contents and does not need `dict(os.environ)` or `os.environ.items()`. Even though `state_of` reads the value, it is used solely to compare against the empty string.

### 9.2. Do Not Dump `os.environ` in Exceptions/Reports

Dangerous patterns during diagnostics:

```python
# DO NOT RUN when secrets exist:
# print(dict(os.environ))
# logger.debug("Environment: %r", os.environ)
# json.dump(dict(os.environ), open("env-debug.json", "w"))
```

These can save credentials into stdout, log aggregators, CI artifacts, or backed-up files. Adding a `base64` layer, URL encoding, or `repr` **is not redaction**.

### 9.3. Application-Level Validation Differs from Shell-Level Probes

If a Python service reads environment variables directly, it is best to validate **right at service startup**, inside that exact process. A Bash wrapper might pass its check, yet the service launched via another launcher, custom env, or sandbox might still miss the value.

Conversely, if a Bash script is the consumer using the environment to invoke CLIs, checking in the shell first helps fail fast. **Placing the probe close to the consumer** is the strategy that reduces context mismatches.

### 9.4. Do Not Use Real Secrets in Unit Tests

Unit tests should construct a **mock environment** (mapping) and call pure status-checking functions. There is no need to call `printenv` or use production tokens just to test MISSING/PRESENT.

The lab section separates `check_required(env_mapping)` logic from the OS environment to test with demo dictionaries containing no real secrets.

## 10. Node.js and .NET: Checking via the Application's Own API

If the application consumes environment variables directly, the most accurate place is **startup validation inside the application process**. This avoids cases where an external shell script has a different environment.

### 10.1. Node.js: `process.env` Against an Allowed List

```javascript
// Node.js: do not print process.env to logs.
const required = [
  ['SERVICE_TOKEN', 'service_credential'],
  ['SERVICE_URL', 'service_endpoint'],
];

let failed = false;

for (const [name, label] of required) {
  const exists = Object.prototype.hasOwnProperty.call(
    process.env, name
  );

  let state;
  if (!exists) {
    state = 'MISSING';
  } else if (process.env[name] === '') {
    state = 'EMPTY';
  } else {
    state = 'PRESENT';
  }

  console.log(label + ': ' + state);
  if (state !== 'PRESENT') failed = true;
}

const mode = process.env.APP_MODE;
const modeState = mode === undefined
  ? 'MISSING'
  : ['dev', 'test', 'prod'].includes(mode) ? 'VALID' : 'INVALID';

console.log('runtime_mode: ' + modeState);
if (modeState !== 'VALID') failed = true;

console.log('configuration_check: ' +
            (failed ? 'FAILED' : 'PASSED'));
process.exitCode = failed ? 2 : 0;
```

**Note:** `process.env` is the Node process's environment API. Distinguishing empty/missing also depends on the OS and whether the launcher can create an empty environment entry. Do not assign a variable to `undefined` or `null` and treat that as a portable way to simulate unset; use a separate mock environment in unit tests or runtime-supported APIs.

Do not use:

```javascript
// DO NOT RUN on processes with secrets:
// console.log(process.env);
// logger.debug(JSON.stringify(process.env));
```

### 10.2. .NET/C#: `Environment.GetEnvironmentVariable`

```csharp
using System;

class EnvironmentCheck
{
    static int Main()
    {
        string[] names = { "SERVICE_TOKEN", "SERVICE_URL" };
        string[] labels = { "service_credential", "service_endpoint" };
        bool failed = false;

        for (int i = 0; i < names.Length; i++)
        {
            string? value = Environment.GetEnvironmentVariable(
                names[i],
                EnvironmentVariableTarget.Process
            );
            string state = value is null
                ? "MISSING"
                : value.Length == 0 ? "EMPTY" : "PRESENT";

            Console.WriteLine(labels[i] + ": " + state);
            if (state != "PRESENT") failed = true;
        }

        string? mode = Environment.GetEnvironmentVariable("APP_MODE");
        bool validMode =
            mode == "dev" || mode == "test" || mode == "prod";

        Console.WriteLine("runtime_mode: " +
            (validMode ? "VALID" : mode is null ? "MISSING" : "INVALID"));
        if (!validMode) failed = true;

        Console.WriteLine("configuration_check: " +
            (failed ? "FAILED" : "PASSED"));
        return failed ? 2 : 0;
    }
}
```

This is a C# example using **nullable reference types** in modern .NET/C#. On older projects without nullable annotations enabled, adjust `string?` per compiler settings. Comparing against `null` and empty strings depends on the OS/runtime environment contract.

**Do not record `value` in exceptions or structured logs.** When an exception occurs, report the **missing label/configuration name** rather than a message containing the full connection string.

### 10.3. Why Is Application-Level Checking Usually Better Than External `printenv`?

The application knows:

- Which configuration names are **actually used**.
- Which values are required for the current mode.
- Which formats are valid per business logic.
- Which environment the process is running with.
- When to fail startup before opening network sockets.

A `printenv` command in a terminal lacks those guarantees. Good diagnostics both **prevent leaks** and **check the exact usage context**.

### 10.4. Not Every System Should Print Individual Labels

In multi-tenant systems or sensitive infrastructure, even the name `SERVICE_TOKEN` can reveal integration names. You can replace labels with approved configuration codes:

```text
required_01: PRESENT
required_02: MISSING
validation: FAILED
```

These codes must have an internal mapping for authorized operators. Do not derive codes from a hash of the **secret value** just to avoid printing variable names.

## 11. CI/CD: Checking Secrets Without Turning Job Logs into a Credential Store

In CI, a log line is typically readable by more people and systems than a personal terminal. Be especially careful with diagnostics enabled on job failure.

### 11.1. Workflow Example Passing Secrets via Environment

This is a GitHub Actions-style structural example. Run only in repositories/jobs where you have permission and have verified secret policies:

```yaml
jobs:
  check-config:
    runs-on: ubuntu-latest
    env:
      SERVICE_TOKEN: ${{ secrets.SERVICE_TOKEN }}
    steps:
      - name: Validate required environment
        shell: bash
        run: |
          # Do not enable set -x or print variables.
          if [[ -z "${SERVICE_TOKEN-}" ]]; then
            printf 'service_credential: MISSING_OR_EMPTY\n' >&2
            exit 2
          fi
          printf 'service_credential: PRESENT\n'
```

The example illustrates one variable in one job; the YAML snippet must be placed in a corresponding complete workflow. The program prints only **status**. It does not pass the token as a command argument like `tool --token "$SERVICE_TOKEN"`, and does not dump the environment.

**Do not assume every CI job receives secrets:** fork events, untrusted pull requests, environment protection rules, or org policies may withhold secrets. In that case **MISSING_OR_EMPTY** is a signal to check the environment, not an invitation to print the entire context looking for the token.

### 11.2. CI Masking Does Not Replace Not Printing Secrets

Many CI platforms mask certain secrets in logs, yet masking must not be relied upon as the sole line of defense:

- Secrets can be transformed (encoding, splitting, substrings, checksums) so masking fails to match.
- A token appearing in an external tool's error message may differ from its original format.
- Artifacts, caches, process arguments, temporary files, or logs on other systems may not apply masking.
- Partial prefixes/suffixes/lengths of a secret can still be sensitive information.

**The safest approach is never to emit values to output in the first place.**

### 11.3. `set -x` in CI and Shell Wrappers

In Bash, `set -x` makes logs show commands after expansion. When a debug workflow enables xtrace for an entire step, even an expression merely checking a secret can produce logs containing the value.

To reduce risk:

1. Do not enable xtrace in steps handling credentials.
2. Do not copy a generic debug template with `set -x` into a secret-checking step.
3. Do not pass secrets into `-c` script sources or command-line arguments.
4. Audit whether shell wrappers/CI runners automatically enable tracing.
5. If logs are suspected of exposing a secret, follow the **secret revocation/rotation and log-control procedure**, not just deleting the line on the next run.

### 11.4. Do Not Write Secrets to Job Outputs

A CI step can produce job outputs or artifacts for subsequent steps. If you only need to confirm configuration, write only:

```text
configuration_check=passed
```

Do not write `SERVICE_TOKEN=<value>` into output files, exported env files, artifacts, or caches. Checking status does not require **copying the credential to another channel**.

### 11.5. Structured Logging, Not Environment Map Logging

Approved output example:

```json
{
  "check": "required_environment",
  "service_credential": "PRESENT",
  "service_endpoint": "PRESENT",
  "runtime_mode": "VALID",
  "result": "PASSED"
}
```

This is an **example payload**; it must not be generated by serializing `process.env` and deleting some keys afterward. **Construct a fresh status object containing only permitted labels.**

### 11.6. When Actual Authentication Testing Is Needed

A token can exist yet be expired. A separate health/auth probe step can test an authorized endpoint using an HTTP client with safe credential handling, provided:

- Never put tokens in URL query parameters or shell command-line strings.
- Never enable verbose/debug HTTP header dumps.
- Never log response headers containing `Set-Cookie`/tokens or request `Authorization` headers.
- Use deadlines, retry policies, least privilege, and an approved test endpoint.
- Return **AUTH_OK**, **AUTH_DENIED**, or **NETWORK_ERROR** without printing the credential.

Separating **PRESENCE_CHECK** from **CREDENTIAL_VALIDATION** helps operators avoid misidentifying the cause.

## 12. Containers and Kubernetes: Checking the Right Process Without Printing the Environment

Containers typically receive environment from images, runtimes, Compose, Kubernetes, or secret managers. Config locations on the host do not guarantee the service process inside has the right variables.

### 12.1. Avoid Common Dumps

```bash
# DO NOT USE on containers with secrets:
# docker exec app-container env
# docker exec app-container printenv
# docker inspect app-container
# kubectl exec app-pod -- env
```

`env`/`printenv` outputs can reveal secrets. Even metadata from `inspect` or a Pod manifest can contain **inline** environment variables, paths, or secret references that need protection. Do not share raw outputs just to "ask someone to take a look."

### 12.2. Fixed-Name Probe in a Linux Container with `sh`

Example on a **Bash host** targeting a running Linux container with `/bin/sh`:

```bash
docker exec app-container sh -c '
  if [ "${SERVICE_TOKEN+x}" != x ]; then
    printf "service_credential: MISSING\n"
    exit 2
  elif [ -z "$SERVICE_TOKEN" ]; then
    printf "service_credential: EMPTY\n"
    exit 2
  fi
  printf "service_credential: PRESENT\n"
'
```

Notes:

- Outer single quotes protect `$SERVICE_TOKEN` from the **host Bash shell**; the check occurs inside the **container's shell**.
- The command string contains **fixed code**, no credential values.
- Does not print secrets; prints only status and returns an exit code.
- Do not run without verifying the exact container/context and access permissions.

**Caveat:** `docker exec` creates a **new process**. The environment received by the new process comes from container/exec config and does not necessarily reflect runtime changes PID 1 made in memory. Hence a passing `docker exec` probe **does not replace validation inside the application itself**.

### 12.3. Images Without a Shell

Many distroless/scratch images lack `sh`, `env`, or `printenv`. In those cases:

- Do not force `docker exec ... sh -c` and then conclude the service is broken.
- Prefer startup validation **right inside the application**.
- Use a designed health/status endpoint reporting configuration status without leaking values.
- Use authorized debug containers/sidecars/host observation mechanisms per policy when needed.

**Do not add a shell to production images just to dump the environment.** Adding executables alters the attack surface and fails to solve the secret problem properly.

### 12.4. `kubectl exec` When a Shell Is Available

In a test namespace, Pod `app-pod` has container `app` and `sh`:

```bash
kubectl exec app-pod -c app -- sh -c '
  if [ -n "${SERVICE_TOKEN-}" ]; then
    printf "service_credential: PRESENT\n"
  else
    printf "service_credential: MISSING_OR_EMPTY\n"
    exit 2
  fi
'
```

This command checks only non-emptiness and **does not distinguish** unset from empty. If you need to distinguish them, use the `${SERVICE_TOKEN+x}` and `${SERVICE_TOKEN-}` pattern from the POSIX sh section.

The command also reflects only the **newly exec'd process's environment**; verify the exact namespace, Pod, container, and policy. Do not use production cluster privileges to run arbitrary commands on external request.

### 12.5. Kubernetes Secrets and Runtime Changes

When a container receives variables from a Kubernetes Secret/ConfigMap via **environment injection**, values are usually determined at container startup. Editing a Secret/ConfigMap in the control plane **does not guarantee the running process's environment updates immediately**.

For dynamically updated data, consider system-provided mechanisms such as mounted secret volumes or application config reloads; each mechanism has its own update cycle and limits. Do not troubleshoot by exec'ing into the Pod and printing the secret variable to prove it "updated."

### 12.6. Docker Compose: Config Interpolation Differs from Actual Container Environment

Compose has an interpolation mechanism from `.env`/Compose-side environment and service-level `environment`/`env_file` fields with separate rules. A variable existing in `.env` **does not automatically mean it was passed into every container**.

To diagnose:

1. Check the **variable names to pass** in the service config (without printing values).
2. Verify the launcher/Compose is using the right config/project context.
3. Use an application-level probe reporting only status.
4. If missing, fix injection/config and restart per the appropriate lifecycle.

Do not post `docker compose config` verbatim if it interpolated sensitive values.

### 12.7. Docker Context and Kubernetes Context Can Point Elsewhere

A `docker exec` or `kubectl exec` command might target a **remote daemon/cluster**. Before diagnosing, verify context/namespace/container using **non-sensitive** metadata; avoid accidentally dumping the environment of an unintended environment.

When the error is **transport, permission, or resource not found**, do not jump to "variable MISSING." If the check process **could not even start**, the status should be `UNVERIFIED` or a separate infrastructure error.

## 13. SSH, Service Managers, and Scheduled Tasks: Same Name, Different Process

A variable configured on a laptop is not necessarily forwarded to a remote SSH shell. Nor does a variable set in a user profile necessarily exist in a system-launched service.

### 13.1. SSH: Fixed Command, Do Not Print Host Environment

If the target machine runs a POSIX-compatible shell and you have diagnostic authorization, you can use a **fixed remote command**:

```sh
# Example only for verified and authorized hosts.
ssh verified-host '
  if [ "${SERVICE_TOKEN+x}" != x ]; then
    printf "service_credential: MISSING\n"
    exit 2
  elif [ -z "$SERVICE_TOKEN" ]; then
    printf "service_credential: EMPTY\n"
    exit 2
  fi
  printf "service_credential: PRESENT\n"
'
```

The outer quotes on the POSIX host shell preserve `$SERVICE_TOKEN` for the remote shell to process. The credential value **is not passed from host into the remote command string** and is not printed to output.

**Important limitations:**

- SSH usually runs remote commands in the **remote account/session context**, which does not necessarily match a production service's environment.
- The remote shell may differ from POSIX sh; verify platform and shell.
- If the SSH client fails to connect, you cannot conclude the variable is missing: that is a **diagnostic/transport error**.
- Permission to run remote commands must be properly granted; do not use check scripts to bypass authorization.

### 13.2. Do Not Use `ssh host env` to "Collect Evidence"

```sh
# DO NOT USE on machines with secrets:
# ssh verified-host env
# ssh verified-host printenv
```

Output traverses the transport, client stdout, terminal, or CI logs. A shared environment listing can leak tokens, proxy credentials, and internal configuration.

If you need to report to another team, send **labels and statuses**; if configuration names themselves are sensitive, send approved configuration codes.

### 13.3. systemd Services Do Not Inherit Interactive Shells by Default

On many Linux systems using systemd, a service's environment comes from **unit configuration, `EnvironmentFile`, the service manager, and dedicated credential mechanisms**. Adding `export SERVICE_TOKEN=...` to `~/.bashrc` does not mean a systemd service will receive that variable.

Some service diagnostic commands can **print values**:

```sh
# DO NOT share verbatim output when units contain secrets:
# systemctl show ... -p Environment
# systemctl cat ...
# cat /path/to/environment-file
```

When investigating, inspect the **config source mechanism** and run validation inside the **service process or authorized wrapper**, instead of pasting raw unit/env files into chat.

After changing config, a service may need a reload/restart per administrator-designed lifecycle. Do not restart a production service just to "see if the variable is there" without authorization.

### 13.4. A File-Mounted Credential Is Not Necessarily an Environment Variable

Many secret-management mechanisms intentionally deliver credentials via **file descriptors, mounted files, or credential stores**, rather than environment variables.

If the application is configured to read `/run/credentials/...`, checking `SERVICE_TOKEN` and reporting MISSING may be **checking the wrong contract**. Know whether the service uses a **variable holding the secret**, a **variable holding only a path**, or a **credential file**.

If you only need to confirm the file was provided, check presence/permissions via appropriate APIs **without reading/printing contents**. File paths themselves can also be sensitive and need redaction.

### 13.5. Windows Task Scheduler Runs Under Its Own Account and Session

A Windows scheduled task may run under a different account, lack interactive profiles, or have a different environment than the PowerShell session you just opened. Modifying User/Machine environment and checking in the current PowerShell terminal does not prove the task received the change.

For Task Scheduler:

1. Verify the **exact task, exact account, and trigger/launch style**.
2. Check variables using a PowerShell script **invoked by Task Scheduler in a similar context**, printing only status.
3. Do not print the entire User/Machine environment or account credentials.
4. After changing configuration, verify with **a fresh run** per approved procedure.

Do not use Administrator privileges just to mask a missing-variable symptom before understanding how the launcher creates processes.

### 13.6. Startup Files and Login/Interactive Shells

Shells have multiple startup modes (login, interactive, noninteractive). A file like `.bashrc` or `.profile` may be read in one context yet skipped in another `sh -c` or service job.

**Do not "source all profiles" in CI just to get secret variables.** Profiles can also carry side effects, print to stdout, or alter PATH. Configure the environment at the **exact launcher** and place diagnostics close to the consumer.

### 13.7. Accessing Another Process's Environment Is a Sensitive Operation

On Linux, methods such as reading `/proc/<pid>/environ` or commands displaying another process's environment can reveal secrets. Depending on the system, OS permissions and security settings may restrict access, yet **being able to read it does not mean you should output its contents**.

Do not use `ps eww`, raw proc environments, or memory dumps as a default step for troubleshooting tickets. If an investigation requires them, follow security/forensics policies, access controls, encryption, and retention rules.

## 14. Designing Minimal, Machine-Usable Diagnostic Output

Do not let every script invent its own format, causing one place to print statuses and another to print raw secrets. A small, stable schema lets CI and monitoring handle results without parsing raw environments.

### 14.1. A Safe Status Object

```json
{
  "check": "required_environment",
  "items": [
    {"id": "service_credential", "state": "PRESENT"},
    {"id": "service_endpoint", "state": "PRESENT"},
    {"id": "runtime_mode", "state": "VALID"}
  ],
  "overall": "PASSED"
}
```

Do not add fields like `value`, `preview`, `last_four`, `sha256`, `length`, or `prefix` for a credential just because "we didn't print the whole secret." Even a few bytes or metadata can aid identification or guessing of secrets, especially short passwords.

### 14.2. Exit Codes and stdout/stderr Channels

An example contract:

| Outcome | Status in Output | Example Exit Code |
| --- | --- | --- |
| All required pass | `PASSED` | `0` |
| Missing/empty/invalid | `FAILED` | `2` |
| Probe failed to launch or infra error | `UNVERIFIED` | `3` |

Codes `2`/`3` are **application choices**, not mandatory universal conventions. A program may choose other codes; what matters is that callers distinguish **misconfiguration** from **unable to verify**.

Write structured output to stdout when machines must parse it; stderr carries **secret-free** technical diagnostics per separate contract. **Non-empty stderr does not prove configuration failed**, and a `PRESENT` message does not prove the credential is valid.

### 14.3. Do Not Display Information That Only "Sounds Masked"

Potentially risky choices:

```text
service_credential: starts_with=sk_...
service_credential: length=37
service_credential: sha256=abc123...
service_endpoint: https://user:pass@example.com/path
service_credential: BASE64(...)
```

**Base64 is not security encryption.** Hashing is not universal redaction, especially when secrets have low entropy and can be dictionary-attacked. For the task "is the variable set?", no value derived from the secret is needed.

### 14.4. Alias Labels Must Be Fixed, Not Taken from Values

If code writes:

```python
# DO NOT DO THIS: untrusted data can become a log label.
# logger.info("%s: PRESENT", user_supplied_label)
```

then even without printing the credential, the label could contain newlines/control sequences or sensitive contents. Use labels from a **reviewed mapping**, never an arbitrary user field.

### 14.5. Do Not Log Exceptions Containing Secrets

Some URL/credential parsing libraries include the **input value** in exception messages on error. When validating:

- Do not log `repr(value)` or `"invalid URL: <raw URL>"`.
- Report only `service_endpoint: INVALID`.
- If internal tracing is needed, use an error code, check name, or exception type containing no value.
- Audit log handlers/global exception middleware that may automatically serialize local variables.

### 14.6. Minimal Information That Is Sufficiently Useful

A good report answers:

1. **In which context did the diagnostic run** (e.g., staging job, not sensitive raw host paths/hostnames)?
2. **Which required configs** belong to the label set?
3. **Which variables are MISSING/EMPTY/INVALID**?
4. **Overall result** and **exit code**?
5. **Was verification possible** or was there a permission/transport error?

You do not need to print credential contents to answer any of these questions.

## 15. When "PRESENT" Still Fails to Run: Levels of Verification

A sound diagnostic technique distinguishes the following tiers:

```mermaid
flowchart TD
    A["Check required names in right process"] --> B{"Variable exists?"}
    B -->|"No"| C["MISSING / guide launcher configuration"]
    B -->|"Yes"| D{"Empty per contract?"}
    D -->|"Yes"| E["EMPTY / fix value source"]
    D -->|"No"| F{"Valid format / domain?"}
    F -->|"No"| G["INVALID / fix config"]
    F -->|"Yes"| H["PRESENT or VALID"]
    H --> I{"Need real credential check?"}
    I -->|"No"| J["Presence check complete"]
    I -->|"Yes"| K["Separate auth probe: do not log secret"]
    K --> L["AUTH_OK / AUTH_DENIED / NETWORK_ERROR"]
```

### 15.1. Presence Check

Answers: **is the variable present in the process?**

Should be fast, deterministic, make no network calls, and need no permissions beyond reading the process's own environment.

### 15.2. Basic Validation

Answers: **does the value satisfy required format/domain rules?**

For example:

- Is `APP_MODE` in the allowlist?
- Is `PORT` an integer within valid bounds?
- Does `SERVICE_URL` have a valid scheme and host, with no embedded credentials if policy forbids them?
- Is `WORK_DIR` an allowed path that does not escape the workspace?

Print only `VALID/INVALID`. Do not echo raw input when the parser rejects it.

### 15.3. Credential Verification

Answers: **is the credential accepted by the external service for the exact operation?**

This step requires:

- An authorized safe check endpoint.
- No logging of `Authorization` headers.
- Timeouts, network error classification, and avoiding retries with side effects.
- Least-privilege credential scope.
- Never letting the caller retrieve the credential via debug output.

Do not equate `AUTH_DENIED` with `MISSING`: a present-but-wrong token has a different fix than an un-injected variable.

### 15.4. Authorization and Business Behavior

Even when an auth probe returns `AUTH_OK`, the application may still lack permission on a specific resource or have invalid input data. Presence/auth/authorization are **three tiers** that must be classified separately to avoid misdiagnosis.

### 15.5. Secret Manager or Launcher Failures

If a provider fails, scripts sometimes see empty variables. Yet **do not automatically turn every EMPTY into "secret manager unavailable"**: you need evidence from the launcher/provider (error codes, service health) handled without leaking secrets.

A check can use:

```text
provider_state: UNVERIFIED
service_credential: MISSING_OR_EMPTY
overall: FAILED
```

Only report `provider_state` when you actually have a reliable source to determine that status. Do not use speculation in operational records.

## 16. Troubleshooting Matrix for Common Environment Errors

Each row below states a **hypothesis**, not an automatic conclusion. Accurate diagnosis requires checking the right launcher, process, and OS, rather than using environment-dump commands for a "quick find."

| Symptom | Possible Cause | How to Verify Without Exposing Secrets |
| --- | --- | --- |
| Variable in terminal, service reports MISSING | Service runs under different account/manager | Run status probe inside exact service/launcher |
| Bash sees variable, Python child does not | Variable not `export`ed | Use demo name, compare parent and child presence |
| CI script reports EMPTY | Secret not injected for that event/policy | Check runner rules, env protections; do not print secret |
| systemd unit misses variable added to `.bashrc` | Service does not load interactive shell profile | Check service config sources, restart per policy |
| Scheduled Task misses new User env | Account/session/launch time differs | Probe with script in exact task context |
| Windows reports MISSING instead of EMPTY | Runtime/assignment drops empty entry | Check Environment API version and contract |
| Bash `set -u` aborts before status | Reading unset variable directly | Use `${NAME-}` or `${NAME+x}` |
| `[[ -v ]]` says present, child lacks it | Checked unexported shell variable | Run probe in child process or check export |
| Token printed to log despite no `echo` | Shell xtrace, verbose, exception, or middleware | Disable trace sources before reading secrets, audit log policy |
| `env` output has too much data | Dumped entire process environment | Replace with allowlist and status-only output |
| `printenv TOKEN` leaks | Command prints value directly | Never use stdout as an existence test |
| `Get-ChildItem Env:` leaks connection string | Provider enumerates values too | Use `GetEnvironmentVariable` for exact name |
| CMD `set TOKEN` leaks multiple variables | `set` prints all prefix-matching names | Use `if defined TOKEN` and fixed status |
| Python app gets wrong URL | URL present yet wrong format/target | Parse/validate in RAM, print only VALID/INVALID |
| Token present yet API returns 401/403 | Credential expired/wrong scope | Separate auth probe, do not log headers/token |
| Config present yet DNS/network fails | Not a presence error | Classify network errors independently |
| `docker exec` sees PRESENT, server still MISSING | Probe is new process, different env source | Validate inside the application process itself |
| K8s Secret edited, Pod still uses old value | Process env does not hot-reload automatically | Follow lifecycle/restart policy; do not dump secret |
| Distroless image lacks `sh` | Missing shell, not missing variable | App-level validation/health endpoint |
| Docker context points to wrong cluster | Probe ran in wrong environment | Verify context and non-sensitive target identity |
| SSH probe exits 255 | Transport/auth/command may have failed | Analyze error source; do not immediately infer MISSING |
| `APP_MODE` has value yet INVALID | Fails allowlist/case policy | Print INVALID; do not print raw value unless approved |
| Credential variable is whitespace-only | Policy requires nonblank | Check internally per contract; do not trim/print arbitrarily |
| File-mounted credential present, env missing | App reads file instead of env | Check the right credential source without reading contents |
| Secret leaked in support ticket | Uncontrolled copy of log/env dump | Restrict sharing, rotate/revoke per procedure |
| Job receives secret it doesn't need | Launcher inherits overly broad environment | Scope secret injection per job/step |
| Probe exits 0 yet app fails | Probe checks presence only | Add appropriate validation/auth/health checks |
| Nonzero exit misread as missing variable | Probe failed to start/transport error | Have a separate `UNVERIFIED` status |
| Tests pass yet production misses variable | Tests mock env; prod launcher differs | Run integration tests in authorized exact context |

### 16.1. Distinguish "Variable Absent" from "Unable to Check"

These are two different cases:

```text
case A: probe ran, checked name X, returned MISSING
case B: probe could not start or could not reach remote
```

Only case A permits concluding **X is absent in the probe's context**. For case B, report **UNVERIFIED**; do not invent a list of missing variables.

### 16.2. When Debugging and Asked to "Send the Full Log"

If a log might contain secrets, do not send it verbatim just because the recipient is a colleague. Provide instead:

- Job/environment name at an approved level.
- Missing configuration label, without values.
- Summary result and exit code.
- Redacted transport/launcher errors.
- Timestamp and non-sensitive correlation ID.

If a secret was previously printed into a log, treat it as a **potential data-exposure incident**, handle per incident policy, and do not forward the original log.

### 16.3. When an Expression Containing a Secret Is Evaluated Under Tracing

Suppose a script has:

```sh
# DO NOT EXECUTE:
# set -x
# [ -n "$SERVICE_TOKEN" ]
```

The **length check expression itself** can be reprinted by the shell with its **expanded value** in xtrace. Do not assume "there is no echo so it cannot leak."

Especially when using CI, shell wrappers, or testing with `bash -x`, ensure secrets **are never expanded on a traced line**. Instead of printing debug command lines, output **explicitly designed status messages**.

## 17. Secret-Safe Diagnostic Runbook

A workflow ready to include in operational docs for engineering/DevOps teams:

### Step 1. Identify Target and Sensitivity Level

Record the service/job name **at an approved level**, staging/production environment, and the entity actually consuming the configuration. Identify which variables hold **credentials** and which are non-sensitive config.

Do not paste tokens into tickets or chat to "ask someone to check if it looks right."

### Step 2. Build a Minimal Allowlist

Include only names genuinely relevant to the issue:

```text
service_credential <- SERVICE_TOKEN
service_endpoint   <- SERVICE_URL
runtime_mode       <- APP_MODE
```

This mapping can stay internal; output contains only approved labels. Do not dump the whole environment and filter visually.

### Step 3. Pick the Exact Probe Execution Context

Check:

- Interactive shell or noninteractive script?
- Service process, container PID 1, `docker exec` process, or a separate worker?
- Which user/service account, working directory, and OS?
- Is the variable injected via env, file mount, or secret manager API?
- Was the process started before or after the config changed?

A check run in the **wrong context** may be syntactically valid yet diagnostically useless.

### Step 4. Run Status Checks Without Tracing

Choose POSIX sh, Bash, PowerShell, or the appropriate app-level API. Ensure:

- No `env`/`printenv`/`set`/`Get-ChildItem Env:` dumps.
- No `set -x`, argument dumps, or debug loggers printing locals.
- No printing of values/lengths/hashes/prefixes.
- Probe reads only names on the allowlist.

### Step 5. Distinguish Each Variable's State

If **MISSING**: check injection/launcher/export/profile/Secret reference.

If **EMPTY**: check whether the config source supplies an empty string; **do not print it to prove it**.

If **PRESENT yet INVALID**: check format/domain rules with code that never outputs raw values.

If **UNVERIFIED**: fix probe/permissions/transport before discussing credentials.

### Step 6. Only Verify Actual Credentials When Necessary

If presence/format both pass yet the service still fails to connect, run a **separate auth probe** against an authorized endpoint with timeouts and redacted logs. Do not put secrets in URLs, command arguments, or HTTP debug traces.

### Step 7. Fix the Right Source, Not the Wrong Process

Update config in the secret manager/CI environment/unit/Task Scheduler/Compose/Pod per **authorized procedure**. Then trigger a **new run** or reload/restart per appropriate lifecycle.

Do not edit values directly in a shell and expect an already-running service to update itself.

### Step 8. Re-Verify and Save Non-Sensitive Results

Record:

```text
config_validation: PASSED
invalid_count: 0
credential_contents_logged: NO
```

No secret needs to be saved to prove the bug is fixed. If status still fails, report the exact label and keep cause details redacted.

### Step 9. If a Secret Was Exposed, Switch to Incident Response

If a token/password appeared in CI logs, tickets, transcripts, or artifacts, rerunning with a new script is not enough. Per organizational policy, you may need to:

1. Restrict access to affected logs/artifacts.
2. Revoke or rotate the credential.
3. Verify dependent systems updated to the new credential.
4. Review sharing scope/retention.
5. Add regression tests preventing re-exposure in the pipeline.

Do not promise you can wipe every copy in caches/log aggregators/backups simply by deleting one log line.

## 18. Safe Practice Lab

The exercises below use **demo variables and strings**, contain no real credentials, require no admin privileges, and access no production systems. They help observe statuses without printing the entire environment.

### 18.1. Practice A — POSIX sh Distinguishing Unset/Empty/Present

Run in a **separate test shell or script**:

```sh
#!/bin/sh
unset DEMO_REQUIRED

if [ "${DEMO_REQUIRED+x}" = x ]; then
    printf 'demo: SET\n'
else
    printf 'demo: MISSING\n'
fi

DEMO_REQUIRED=''
if [ "${DEMO_REQUIRED+x}" = x ] && [ -z "$DEMO_REQUIRED" ]; then
    printf 'demo: EMPTY\n'
fi

DEMO_REQUIRED='illustrative-value'
if [ -n "$DEMO_REQUIRED" ]; then
    printf 'demo: PRESENT\n'
fi
```

Expected output:

```text
demo: MISSING
demo: EMPTY
demo: PRESENT
```

This is an experiment with **demo** names/values, not an instruction to unset production variables.

### 18.2. Practice B — Bash Checking Allowlist Names

```bash
#!/usr/bin/env bash
set -u

export DEMO_PRESENT='demo'
export DEMO_EMPTY=''
unset DEMO_MISSING

for name in DEMO_PRESENT DEMO_EMPTY DEMO_MISSING; do
    if [[ ! -v "$name" ]]; then
        printf '%s: MISSING\n' "$name"
    elif [[ -z "${!name}" ]]; then
        printf '%s: EMPTY\n' "$name"
    else
        printf '%s: PRESENT\n' "$name"
    fi
done
```

Expected output in Bash supporting `-v` and on systems preserving empty env entries:

```text
DEMO_PRESENT: PRESENT
DEMO_EMPTY: EMPTY
DEMO_MISSING: MISSING
```

Variable names are literals in code. Do not take a list from a user request and perform indirect expansion on arbitrary names.

### 18.3. Practice C — PowerShell with Demo Data

```powershell
$env:DEMO_PRESENT = 'demo'

$value = [Environment]::GetEnvironmentVariable(
    'DEMO_PRESENT', [EnvironmentVariableTarget]::Process
)

if ($null -eq $value) {
    Write-Output 'DEMO_PRESENT: MISSING'
}
elseif ($value.Length -eq 0) {
    Write-Output 'DEMO_PRESENT: EMPTY'
}
else {
    Write-Output 'DEMO_PRESENT: PRESENT'
}
```

Expected output: `DEMO_PRESENT: PRESENT`. If testing with an empty variable, the outcome depends on how the runtime/OS represents empty; that itself is part of what to learn, not a bug to "fix by printing the value."

### 18.4. Practice D — Python Creating a Mock Mapping

```python
def status(env: dict[str, str], key: str) -> str:
    if key not in env:
        return "MISSING"
    if env[key] == "":
        return "EMPTY"
    return "PRESENT"

fake_env = {
    "DEMO_PRESENT": "not-a-real-secret",
    "DEMO_EMPTY": "",
}

assert status(fake_env, "DEMO_PRESENT") == "PRESENT"
assert status(fake_env, "DEMO_EMPTY") == "EMPTY"
assert status(fake_env, "DEMO_MISSING") == "MISSING"
print("Three state checks: PASS")
```

The script does not read the OS environment; it tests a **mock dictionary**. This lets you test logic without setting real secrets.

### 18.5. Practice E — Output Contains No Dummy Secret Marker

You can verify both conditions: right status and **output contains no demo value**.

```python
from contextlib import redirect_stdout
from io import StringIO

fake_value = "DEMO_CANARY_DO_NOT_LOG"
fake_env = {"SERVICE_TOKEN": fake_value}

buffer = StringIO()
with redirect_stdout(buffer):
    state = (
        "MISSING" if "SERVICE_TOKEN" not in fake_env
        else "EMPTY" if fake_env["SERVICE_TOKEN"] == ""
        else "PRESENT"
    )
    print("service_credential:", state)

output = buffer.getvalue()
assert "service_credential: PRESENT" in output
assert fake_value not in output
print("No demo secret in stdout: PASS")
```

This is a **dummy canary**, not a real credential. Such a test catches regressions if someone adds `print(value)`. Yet it **does not prove the whole system leaks no secrets** via stderr, traces, exceptions, process command lines, remote logs, or crash dumps.

### 18.6. Practice F — Paper Exercise on Wrong Context

Given:

```text
Terminal A:
  shell variable SERVICE_TOKEN set, not exported
Service process B:
  started earlier by systemd under another account
Python process C:
  started with explicit custom environment
```

**Question:** If Terminal A reports PRESENT, do B and C definitely have the token?

**Answer:** No. B has a different launcher/context; C has an explicit environment. You must probe directly inside B/C or via their exact launchers, **never treating shell A as the source of truth**.

### 18.7. Practice G — Mixing stderr and Exit Code?

A probe encounters an SSH connection error and cannot spawn the remote process. Should it print `service_credential: MISSING`?

**Answer:** No. The status is **UNVERIFIED/TRANSPORT_ERROR**, because the remote environment was never checked. A nonzero exit from the SSH client does not prove a missing variable.

### 18.8. Practice H — Secrets Coming from Files

The application reads its secret from a file mounted via a secret provider, not from `SERVICE_TOKEN`.

**Answer:** Checking `SERVICE_TOKEN` would be checking the **wrong contract**. Check the file/path via authorized mechanisms without printing contents; if the app supports it, let the application report `credential_source_available`.

## 19. Self-Check Exercises with Answers

### Exercise A — Why Not Run `env` in CI?

**Question:** A job needs to know whether `SERVICE_TOKEN` exists. An engineer proposes printing the whole environment to make it easy to see. What is the problem?

**Answer:** `env` or `printenv` can print **every variable and its value**, including credentials/connection strings, into CI logs, artifacts, or shared terminals. Check **only the exact names** and print `PRESENT/MISSING/EMPTY`. There is no need to inspect other variables.

### Exercise B — Unset and Empty Variables

In a POSIX shell:

```sh
unset DEMO_KEY
printf '%s\n' "${DEMO_KEY+x}"
DEMO_KEY=''
printf '%s\n' "${DEMO_KEY+x}"
```

**Answer:** First prints an **empty line**, second prints `x`. `${VAR+x}` distinguishes **unset** from **set-but-empty** without printing the real value.

### Exercise C — Does `${VAR-}` Print Secrets to the Terminal?

**Question:** When using `[ -n "${SERVICE_TOKEN-}" ]` without `echo`, is the secret guaranteed never to leak?

**Answer:** Under normal conditions, the expression serves only the test and **does not intentionally print the value**. However, if shell tracing `set -x`/`sh -x` is active, the command after expansion **can be written to stderr**, leaking the value. Never enable tracing in sections handling secrets; also audit wrappers/environment logging.

### Exercise D — `set -u` Failing Before Diagnostics

```sh
#!/bin/sh
set -u
# if [ -z "$SERVICE_TOKEN" ]; then echo "missing"; fi
```

**Answer:** If the variable is unset, the shell may abort with an unbound-variable error before reporting clear status. Use `${SERVICE_TOKEN-}` or `${SERVICE_TOKEN+x}` to check safely per POSIX semantics.

### Exercise E — Bash Variable Not Yet Exported

A user types:

```bash
SERVICE_TOKEN='demo-value'
```

and then runs an external Python application. Will the application definitely read that variable?

**Answer:** No. In Bash, assigning a shell variable **does not automatically mark it for export** unless it already has the export attribute. It must be exported or passed separately by the launcher. Checking inside the shell does not replace checking the Python process's environment.

### Exercise F — Bash 3.2 and `[[ -v ]]`

A script uses `[[ -v "$name" ]]` in an environment with old Bash. Should this command be treated as POSIX-portable?

**Answer:** No. `[[ ... ]]` and `-v` are Bash-specific and version-dependent. Use the POSIX `${NAME+x}` pattern with **fixed names**, or select a verified Bash runtime. Do not change the shebang to `#!/bin/sh` while keeping Bash arrays.

### Exercise G — Variable Name Coming from a Request

An API accepts an arbitrary variable name from a user, fetches its environment value, and returns it. Is there an issue even without shell injection?

**Answer:** Yes. The API can become an **environment secret oracle**, leaking both values and existence information. Allow only an approved list of names/labels, enforce authorization, and output only needed status. Never expose a "check any environment key" feature to untrusted users.

### Exercise H — PowerShell Printing Status

In PowerShell:

```powershell
$value = [Environment]::GetEnvironmentVariable(
    'SERVICE_TOKEN', [EnvironmentVariableTarget]::Process
)

if ($null -eq $value) {
    'credential: MISSING'
} else {
    'credential: PRESENT_OR_EMPTY'
}
```

**Answer:** This snippet prints no value. Yet the second branch does not distinguish empty; if the runtime supports empty entries, check `$value.Length -eq 0`. On platforms/versions that do not preserve empty, state the limitation clearly.

### Exercise I — CMD `if defined`

A batch script uses:

```bat
@echo off
if defined SERVICE_TOKEN (
    echo credential: PRESENT
) else (
    echo credential: MISSING_OR_EMPTY
)
```

**Answer:** This is an appropriate check **not printing the value** in CMD; the `MISSING_OR_EMPTY` message avoids promising empty/unset distinction like POSIX shells. Do not replace with `set SERVICE_TOKEN`, because `set` can print values and prefix-matching names.

### Exercise J — User/Machine vs Process Environment

An administrator checks and sees a variable in Windows User environment, yet the running Windows service reports MISSING. Is there a contradiction?

**Answer:** No. The service may run under a **different account**, have received its environment at startup, or use separate Process settings. Check the **environment of the service/process itself**, rather than concluding from persistent User/Machine settings in another terminal.

### Exercise K — Python `os.environ.get`

A Python application writes:

```python
value = os.environ.get("SERVICE_TOKEN")
if not value:
    print("credential: MISSING_OR_EMPTY")
```

**Answer:** This merges `None` (unset) and `""` (empty) into one branch. If you need to separate the two states, check `"SERVICE_TOKEN" in os.environ` and then compare `os.environ["SERVICE_TOKEN"] == ""`. Do not print the value to the terminal to verify yourself.

### Exercise L — Variable Present Does Not Prove Valid Credential

The probe reports `service_credential: PRESENT`, yet the API returns HTTP 401. Was the probe wrong?

**Answer:** Not necessarily. The probe only confirms the variable has a non-empty value in its context. The credential may be wrong, expired, or revoked. A **separate auth verification** that does not leak tokens is required; never turn PRESENCE into AUTH_OK.

### Exercise M — Is Logging `length=32` Completely Safe?

**Answer:** No. Length, prefixes, suffixes, and hashes of secrets can help identify/guess them or correlate data across systems. When the task only needs to know whether a variable has a value, **do not emit those secondary attributes** without a clear need and policy.

### Exercise N — `docker exec` and PID 1

A `docker exec app-container sh -c '...'` command reports the token PRESENT, yet server PID 1 reports MISSING. Can you assert the server is buggy?

**Answer:** No. `docker exec` creates a new process with runtime-provided environment; the server may read config from another source, alter its environment, or have started at another time. Check **inside the application actually using the token** or via the exact launcher.

### Exercise O — Container Without `sh`

The probe `docker exec app-container sh -c ...` reports executable `sh` does not exist. Does that mean `SERVICE_TOKEN` is missing?

**Answer:** No. **The probe could not run**, so the variable's state is `UNVERIFIED`. For distroless/scratch images, prefer application-level validation or built-in diagnostics. Do not treat a "shell not found" error as "secret missing."

### Exercise P — CI from Pull Request Does Not Receive Secrets

A test job from a fork reports the variable MISSING. Should you print the entire CI environment to see where the runner hid it?

**Answer:** No. Many CI systems intentionally **withhold secrets on untrusted events**. Review event/policy/env protection, design jobs not to require secrets on inappropriate branches, and never dump environments or leak secrets in higher-privilege jobs.

### Exercise Q — A URL Containing Credentials

`SERVICE_URL` already has a value. The operator wants to print the URL to check the host. Is that safe?

**Answer:** Not by default. URLs can contain usernames/passwords, query tokens, sensitive paths, or internal details. If you need to verify **scheme/host**, parse inside the program and print only **VALID/INVALID** or an approved host alias; avoid logging raw URLs.

### Exercise R — Configuration Names Can Also Be Sensitive

An app lets customers call an endpoint to "list all configured secret names" without returning values. Does this need access control?

**Answer:** Yes. Variable names can reveal integrations, topology, authentication strategy, or deployment maturity. Do not let untrusted users enumerate all names; provide **allowlisted status labels/codes with authorization**.

### Exercise S — SSH Error Is Not MISSING

The client fails to authenticate to the server; the diagnostic command never ran. CI records `service_credential: MISSING` because of the nonzero exit code. Where is the logic bug?

**Answer:** Failing to distinguish **probe execution failure** from **environment check result**. When the remote probe could not run, the status must be `UNVERIFIED` or an SSH transport/authentication error, never guessed as a missing variable.

### Exercise T — Designing a Check Checklist for a Deployment Job

**Requirement:** A job needs `SERVICE_TOKEN`, `SERVICE_URL`, and `APP_MODE`. List at least six controls to prevent leaking secrets.

**Sample answer:**

1. List **only the three names** in an allowlist, optionally using public labels.
2. Run the probe inside the **exact job/process/launcher** that will use the config.
3. Use APIs checking set/nonempty; never call full `env`/`printenv`.
4. Do not print value, prefix, suffix, hash, or length of the token.
5. Do not enable `set -x`, verbose/debug logging containing values, or CI command tracing.
6. Check `APP_MODE` against an allowlist; parse URL internally and print only `VALID/INVALID`.
7. Distinguish MISSING, EMPTY, INVALID, and UNVERIFIED.
8. Return clear exit codes; never use raw stderr as sole proof.
9. Never pass tokens via command-line args/URLs or write them to artifacts/logs.
10. If real credential verification is needed, use a separate auth probe with redaction/timeouts.
11. Test using a **mock** environment, asserting output contains no canary.
12. Restrict CI/service privileges, review injection scope, and enforce log retention.

This is a reference answer. Each application must select a policy matching its **actual configuration contract and environment**, without assuming every variable shares the same empty/validity rules.

### 19.1. Three Self-Check Questions Before Sending Logs

1. **Do I need to know status, or am I actually about to send a secret value out?**
2. **Is the probe running in the exact process/launcher the real application uses?**
3. **If someone reads the entire log, could they see anything derived from the secret beyond approved statuses?**

If you cannot answer yet, do not emit an environment dump just to "debug faster."

## 20. End-of-Lesson Checklist: Selective Checking Without Disclosure

### 20.1. Before Writing Commands

- **Contract:** do I know which variable names are actually required?
- **Classification:** is the variable a credential, URL, mode, path, boolean, or optional?
- **Allowed names:** is the list controlled by developers/operators, not chosen by requests?
- **Sensitivity:** do variable names or values require masking per policy?
- **Right context:** interactive shell, service, CI, container, or child process?
- **Delivery method:** export, env injection, secret volume, config file, or secret manager?
- **Empty rules:** are missing and empty distinguished in this runtime?
- **Verification level:** presence, format, credential validity, or authorization?

### 20.2. When Executing Scripts

- **No dumps:** avoid `env`, `printenv`, `set`, `Get-ChildItem Env:`, or serializing `os.environ`.
- **No tracing secrets:** avoid `set -x`/`bash -x`/debug loggers during checks.
- **Right API:** POSIX `${VAR+x}`, Bash `[[ -v ]]`, PowerShell/.NET Process environment, Python `os.environ`.
- **No printing values:** only status labels `PRESENT/EMPTY/MISSING/INVALID`.
- **No printing derivations:** no length, hash, prefix, suffix, or base64 of credentials.
- **Proper quoting:** quote paths/labels; never put secrets in command-line arguments.
- **Right exit:** separate configuration errors from probe/transport errors.
- **No transferring secrets:** do not perform status checks by copying tokens into temp files/job outputs.

### 20.3. When Diagnosing Remotely

- **Right target:** verify Docker/Kubernetes context, namespace, container, account, service.
- **Right shell:** invoke a shell only if available and authorized.
- **No printing remote env:** never use `ssh host env`, `docker exec ... env`, or `kubectl exec ... env`.
- **Do not confuse processes:** a new `exec` probe can have a different environment than PID 1.
- **Right timing:** was the process restarted after the secret/config was updated?
- **Secret source:** environment or file/credential store?
- **Infra failures:** if the probe cannot run, report `UNVERIFIED`, never infer MISSING.

### 20.4. When Reporting/Logging

- **Output schema:** contains only permitted labels and statuses.
- **No echoing:** never log raw inputs, exception messages with URLs/tokens, or HTTP headers.
- **Do not rely on masking:** CI secret masking does not replace suppressing output at the source.
- **Channels:** stdout/stderr/CI artifacts/transcripts are all access-controlled.
- **Retention:** logs have appropriate expiration and read permissions.
- **Incidents:** if a secret leaks, perform revoke/rotate per procedure instead of merely deleting a log line.
- **Guarantees:** distinguish `PRESENT` from `AUTH_OK`.

### 20.5. When Testing

- **Demo data:** use dummy variables and canaries, never production secrets.
- **Three states:** test unset, empty, and nonempty.
- **Special characters:** test whitespace, quotes, newlines, and Unicode without printing values.
- **Tracing:** verify wrappers do not accidentally enable debug printing expanded values.
- **Context:** test in an actual child process when verifying export/inheritance.
- **Windows:** test empty/unset behavior on target CMD/PowerShell/runtime.
- **CI:** test branches with and without secret injection per policy.
- **Regression:** assert **output contains no canary**.

## 21. Summary: Know Enough to Fix Errors Without Knowing the Secret

A system can diagnose **missing environment variables** without exposing all secrets. What is needed is an **allowlist of permitted variable names**, an **existence/non-empty test** tailored to the shell/runtime, and **status-only output**.

In POSIX `sh`, `${NAME+x}` distinguishes unset from set, while `${NAME-}` allows checking under `set -u`. In Bash, arrays and `[[ -v ]]` check multiple names yet carry version requirements. PowerShell/.NET provides `GetEnvironmentVariable`; CMD `if defined` should generally report `MISSING_OR_EMPTY` if it cannot distinguish. Python, Node.js, and .NET can validate right inside the application, where the environment is closest to the consumer.

**Environment state is always bound to a specific process.** A terminal, CI runner, systemd service, Scheduled Task, and a `docker exec` process can see different environments. When a probe cannot run, the right status is **UNVERIFIED**, not guessing MISSING. A **PRESENT** credential also does not mean the credential is valid or authorized for the service.

**Rule of thumb:** *Check only required variables, report only approved conditions, never print or derive secrets, and diagnose inside the exact process that will use the configuration*. Doing so makes shell scripts, PowerShell, applications, and CI/CD **safer, easier to test, and far less likely to leak secrets during incident handling**.
