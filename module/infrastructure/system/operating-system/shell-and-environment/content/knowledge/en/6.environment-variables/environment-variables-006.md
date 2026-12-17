# Inspecting Variables with `env`, `printenv`, or the Corresponding Provider

A command-line program can work properly in your terminal yet fail when moved to CI/CD, cron, Windows Task Scheduler, or an SSH session because **the environment variables of the process running it differ**. For example, `PATH` may be missing the directory containing a tool, `LANG` may be unsuitable, or a required setting like `APP_MODE` may not have been passed to the child program.

In the **Environment Variables** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson guides you through **observing and verifying environment variables** using `env` and `printenv` on Unix systems, the **Environment provider** (`Env:`) in PowerShell, and `set` in Command Prompt. This is a practical skill for mastering the shell, paths, I/O streams, and automating work with Bash or PowerShell. The examples prioritize **reading state**, creating illustrative variables only in scoped test blocks to avoid altering machine settings.

## 1. What Is an Environment Variable and Who Owns It?

An **environment variable** is a **string name–value** pair provided to a process by the operating system, typically through the process environment inherited when a child process is created. Examples:

| Name | Common meaning | Notes |
| --- | --- | --- |
| `PATH` | List of directories searched for programs | Separator differs between Unix and Windows |
| `HOME` | User's home directory on many Unix systems | Not present by default on every Windows program |
| `USERPROFILE` | Windows user profile directory | Value depends on the running account |
| `TEMP` / `TMP` | Temporary directory per environment | Can vary by platform and process |
| `LANG` / `LC_ALL` | Locale configuration on many Unix systems | Not all systems use the same variable set |
| `CI` | Variable commonly set by CI systems | Name and value are platform-defined; no universal standard |
| `APP_MODE` | Example custom application variable | Exists only if set by the environment or a script |

When a shell launches a program, the new program typically receives an **initial environment copy** from the calling process. The child program can read that copy and modify **its own** environment, but doing so does not automatically alter the parent process's environment.

```text
Terminal / Task Scheduler / CI Runner
                    |
                    v
             Bash / PowerShell shell
                    |
       Shell process's environment
                    |
          Launches child program
                    |
                    v
          Child process environment copy
                    |
          env / printenv / application
```

**Key point to remember:** an environment-inspection command reports **the environment visible from the process executing the check**. It is not an immutable system-wide config table, nor does it prove every terminal window or service holds the same values.

## 2. Where Do Shell Variables and Environment Variables Differ?

In Bash, a variable assigned with standard syntax may exist only in the current shell. Only when **exported** is its value passed into the environment of child processes launched afterward.

```bash
# Test inside a subshell so no variables remain in the current session.
(
  LESSON_LOCAL='only-in-shell'
  export LESSON_EXPORTED='visible-to-child'

  printf 'Shell sees LOCAL: %s\n' "$LESSON_LOCAL"
  printf 'Shell sees EXPORTED: %s\n' "$LESSON_EXPORTED"

  sh -c 'printf "Child sees LOCAL=[%s]\n" "$LESSON_LOCAL"'
  sh -c 'printf "Child sees EXPORTED=[%s]\n" "$LESSON_EXPORTED"'
)
```

Typical output:

```text
Shell sees LOCAL: only-in-shell
Shell sees EXPORTED: visible-to-child
Child sees LOCAL=[]
Child sees EXPORTED=[visible-to-child]
```

`LESSON_LOCAL` and `LESSON_EXPORTED` are for lesson use only. If an outer shell/process has already exported names with the same spelling, output reflects the actual environment state; test in a clean session.

Because `env` and `printenv` are **external programs** on many Unix systems, they receive the environment passed by the shell. They normally **cannot see unexported shell variables**. This is a common reason why `echo "$VAR"` prints a value yet `printenv VAR` finds nothing.

## 3. `env` on Unix: Viewing the Environment Passed to a Process

The `env` command is available on Unix systems and is part of the POSIX toolset. When invoked **with no arguments**, it typically prints the environment entries visible from the `env` process:

```bash
env
```

A trimmed example output:

```text
HOME=/home/lan
LANG=vi_VN.UTF-8
PATH=/usr/local/bin:/usr/bin:/bin
APP_MODE=demo
```

This is illustrative data only. On a real system, names, ordering, and values depend on the environment; `HOME`, `LANG`, or `APP_MODE` may be absent. `env` usually prints each pair as `NAME=VALUE`, but **guarantees no stable ordering**.

**Caution when using `env`:** this command can print tokens, passwords, and sensitive application data. Avoid running `env` and posting the full output to CI logs or public support channels. If you only need to inspect one variable, use the **lookup-by-name** approach in the next section.

### 3.1. Can `env` Be Used to Inspect a Single Name?

The syntax `env NAME` **does not mean print the variable `NAME`**. To `env`, arguments after `NAME=VALUE` declarations are normally interpreted as the **program to execute**.

Example:

```bash
# Print the entire environment of the env program:
env

# Run a command with a variable scoped only to that call:
env LESSON_MODE=demo sh -c 'printf "Child mode=%s\n" "$LESSON_MODE"'
```

In the second command, `env` places `LESSON_MODE` in the environment for `sh` and runs `sh`. This value is not permanently written to the calling shell's environment.

If you just want to print the value of one name, use `printenv NAME` or reference the variable directly in the shell once you understand the shell-variable vs. environment-variable distinction.

### 3.2. Additional `env` Utilities

Some systems support `env -i` to launch a program with an initially emptied environment. This feature is useful for detecting hidden environment dependencies, but **it is not a way to inspect current state** and can prevent a program from finding required tools or configuration.

The following example is for understanding the concept only; do not run it on critical tasks:

```bash
env -i LESSON_MODE=demo /usr/bin/env
```

This example assumes `/usr/bin/env` exists; not every Unix system places the file at the same path. Output usually contains only `LESSON_MODE=demo` or a few variables added by the program/system. In real work, check the executable path and the documentation for your installed `env` version.

## 4. `printenv`: Viewing Exactly One or Several Environment Variables

`printenv` is a common utility on Linux/macOS and many Unix systems, though **it is not guaranteed in every minimal POSIX environment**. Its strength is looking up environment variable values by **name**.

```bash
printenv PATH
printenv HOME
printenv LANG
```

Each command typically prints the value of the requested variable if present. If the variable does not exist, `printenv` normally prints nothing and returns a non-`0` exit code.

Dependency-check example:

```bash
if printenv APP_MODE >/dev/null 2>&1; then
  printf 'APP_MODE exists in environment\n'
else
  printf 'APP_MODE is not available in environment\n' >&2
fi
```

Here:

- `printenv APP_MODE` queries for the environment entry named `APP_MODE`.
- `>/dev/null` discards the value so its contents are not exposed.
- `2>&1` discards any error output from the utility as well.
- `if` checks the **exit code**, rather than guessing from whether characters appeared on screen.

Ensure the target machine has `printenv`; otherwise, the missing command itself can make the check fail. In scripts requiring high portability, you can inspect via shell parameter expansion after confirming the variable has been exported to the environment.

### 4.1. How Does `printenv` Differ from `echo "$NAME"`?

```bash
LESSON_ONLY_SHELL='alpha'
printf '%s\n' "$LESSON_ONLY_SHELL"
printenv LESSON_ONLY_SHELL
```

`printf` expands the variable in the **current Bash**, so it prints `alpha`. `printenv` receives the **child process's** environment and does not see unexported variables. Thus, **a shell value can exist without being an environment variable**.

To verify the environment rather than internal Bash variables, prefer `printenv` (if available) or run a child program that checks the exported value.

### 4.2. A Variable Exists with an Empty Value

A variable can be exported with an empty value:

```bash
(
  export LESSON_EMPTY=''
  printenv LESSON_EMPTY
  printf 'printenv exit code: %s\n' "$?"
  printf 'Length in shell: %s\n' "${#LESSON_EMPTY}"
)
```

`printenv LESSON_EMPTY` may print only **a blank line** while still returning a success exit code. Therefore, **seeing no characters in the output** does not necessarily mean the variable is absent. Read the **exit code** and, when needed, check the length.

The exit code `$?` reflects only the **immediately preceding command**: in the example, it must be read right after `printenv`. Running another command in between before reading `$?` overwrites it.

## 5. Distinguishing *Unset*, Empty String, and Actual Value

For configuration, these three states can carry different meanings:

| State | Bash example | Meaning |
| --- | --- | --- |
| Unset | `unset LESSON_OPTION` | The variable name has no value in the current scope |
| Set but empty | `export LESSON_OPTION=''` | The name is in the environment with an empty string |
| Set with value | `export LESSON_OPTION=demo` | The name has value `demo` |

Use Bash parameter expansion to distinguish states **in the current shell**:

```bash
if [ "${LESSON_OPTION+x}" = x ]; then
  printf 'LESSON_OPTION is set in this shell\n'
else
  printf 'LESSON_OPTION is unset in this shell\n'
fi

if [ -n "${LESSON_OPTION-}" ]; then
  printf 'LESSON_OPTION is non-empty\n'
else
  printf 'LESSON_OPTION is empty or unset\n'
fi
```

The syntax `${VAR+x}` returns `x` when the variable **is set**, including an empty string. `${VAR-}` returns the variable's value or an empty string if unset. This avoids unbound-variable errors in environments with `set -u`.

**Limitation:** these expansions query **shell variables** and do not guarantee the variable has been `export`ed. If you need to know whether a child program receives the value, check inside the **child process's** environment with `printenv` or an appropriate test program.

### 5.1. When Should You Check "Exists" vs. "Non-Empty"?

For example, `APP_MODE=''` might mean "use the default value" to one application, while another treats it as an error. Do not decide based solely on the lookup tool. Choose the condition according to the configuration contract:

```bash
# Require a non-empty value in the current shell:
if [ -z "${APP_MODE-}" ]; then
  printf 'ERROR: APP_MODE must be non-empty\n' >&2
  exit 2
fi
```

If you only need to distinguish "declared" from "undeclared," `${APP_MODE+x}` is more appropriate. If the value must be passed to a child process, you must also ensure proper exporting or environment passing.

## 6. Helper Tools in Bash: `export -p`, `declare -p`, and `compgen -e`

In addition to `env` and `printenv`, Bash provides builtins to inspect variable names and attributes.

```bash
# List variables marked export in the current Bash.
export -p

# View attributes and value of a specific shell variable.
declare -p PATH

# List exported variable names via Bash completion mechanics.
compgen -e
```

| Command | What does it read? | Notes |
| --- | --- | --- |
| `export -p` | List of variables marked export in Bash | Can print sensitive values |
| `declare -p NAME` | How Bash declares a variable name and its attributes | Can describe unexported variables; Bash syntax |
| `compgen -e` | Names recognized by Bash as exported variables | Prints **names** only, better for inventory checks |
| `env` | Environment an external program receives from the shell | Can print all names and values |
| `printenv NAME` | Value of an environment variable by name | External utility, not available on every minimal system |

To inspect **names only**, without printing values:

```bash
# Bash-specific; name list can be sorted for readability.
compgen -e | sort
```

Do not treat line-splitting `env` with `cut -d=` or simple expressions as a universal environment parser for all data: **variable values can contain `=` and newline characters**, making line-based output no longer one record per line. When a script needs to read a specific value, use a **lookup-by-name** mechanism.

## 7. Environment Lifecycle Test: From Parent Shell to Child Program

The template below can be run in Bash without leaving variables behind afterward, because the entire block runs inside a **subshell**:

```bash
(
  LESSON_PARENT_ONLY='alpha'
  export LESSON_CHILD_VISIBLE='beta'

  printf '1. Parent shell value: %s\n' "$LESSON_PARENT_ONLY"

  sh -c '
    printf "2. Child local-only: [%s]\n" "$LESSON_PARENT_ONLY"
    printf "3. Child exported: [%s]\n" "$LESSON_CHILD_VISIBLE"
  '

  env LESSON_ONE_CALL='gamma' sh -c '
    printf "4. One-call: [%s]\n" "$LESSON_ONE_CALL"
  '

  printf '5. Parent one-call: [%s]\n' "${LESSON_ONE_CALL-}"
)
```

Typical output:

```text
1. Parent shell value: alpha
2. Child local-only: []
3. Child exported: [beta]
4. One-call: [gamma]
5. Parent one-call: []
```

Three mechanisms are demonstrated: regular shell variable, exported variable, and variable set by `env NAME=value command` **for that launch only**. Wrapping in a subshell reduces the risk of leaving test names behind in your interactive session. If the environment already defines conflicting names, change the illustrative prefix to avoid collisions.

## 8. PowerShell: The Environment Provider (`Env:`) Is the Corresponding Tool

On Windows, Linux, or macOS with PowerShell installed, the **Environment provider** exposes the process's environment entries under a PowerShell drive named `Env:`. General cmdlets such as `Get-ChildItem`, `Get-Item`, and `Test-Path` can operate on this provider.

### 8.1. Listing the Process Environment

```powershell
Get-ChildItem Env:
```

Output normally has two columns: `Name` and `Value`. Example:

```text
Name        Value
----        -----
APP_MODE    demo
PATH        C:\Windows\System32;C:\Tools
TEMP        C:\Users\Lan\AppData\Local\Temp
```

This is illustrative data only, **not mandatory values** on every Windows machine.

To sort output by name:

```powershell
Get-ChildItem Env: | Sort-Object Name
```

**Warning:** this command still prints **values** when PowerShell displays the default columns. When running on a runner containing secrets, avoid writing the full output to logs.

### 8.2. Looking Up One Variable by Name

```powershell
# Method 1: access directly via environment variable syntax.
$env:PATH

# Method 2: view the item from the Environment provider.
Get-Item -LiteralPath 'Env:PATH'

# Method 3: select the Name and Value properties.
Get-Item -LiteralPath 'Env:PATH' |
    Select-Object Name, Value
```

`$env:PATH` reads the value using **PowerShell environment variable syntax**; `Get-Item Env:PATH` returns the provider object, whose properties like `Name` and `Value` can be inspected. This corresponds to inspecting a single name with `printenv PATH` on Unix.

### 8.3. Checking Existence Without Printing the Value

```powershell
if (Test-Path -LiteralPath 'Env:APP_MODE') {
    Write-Output 'APP_MODE exists in process environment'
}
else {
    Write-Output 'APP_MODE is missing from process environment'
}
```

`Test-Path` returns a Boolean indicating whether the item exists in the Environment provider. When diagnosing **presence/absence**, this avoids printing potentially sensitive values.

If you need the item **without throwing a red error when the name does not exist**:

```powershell
$entry = Get-Item -LiteralPath 'Env:APP_MODE' -ErrorAction SilentlyContinue

if ($null -eq $entry) {
    Write-Output 'APP_MODE is not found'
}
else {
    Write-Output 'APP_MODE is found'
}
```

In the snippet above, the PowerShell variable `$entry` merely holds the lookup result; do not confuse it with the `APP_MODE` environment entry itself.

### 8.4. Listing Names Only and Filtering by Prefix

```powershell
# Print names only, no values.
Get-ChildItem Env: |
    Select-Object -ExpandProperty Name |
    Sort-Object

# Find names starting with APP_ (print names only).
Get-ChildItem Env: |
    Where-Object { $_.Name -like 'APP_*' } |
    Select-Object -ExpandProperty Name |
    Sort-Object
```

Filtering by **Name** reduces the data displayed. The `-like` operator uses PowerShell wildcards, not `grep` regular expressions; `*` matches any string of characters.

## 9. PowerShell: Difference Between `$env:NAME` and `$NAME`

PowerShell has **regular PowerShell variables** and **environment variables**; they live in two separate tables.

```powershell
$LessonMode = 'shell-variable'
$env:LESSON_MODE = 'process-environment'

Write-Output $LessonMode
Write-Output $env:LESSON_MODE
```

Output:

```text
shell-variable
process-environment
```

If you launch a child program, normally only the **process environment** is passed according to OS mechanisms. `$LessonMode` does not automatically become the `LESSON_MODE` environment entry.

In PowerShell, `Get-Variable` inspects **PowerShell variables**, while `Get-ChildItem Env:` inspects the **Environment provider**:

```powershell
Get-Variable -Name LessonMode
Get-Item -LiteralPath 'Env:LESSON_MODE'
```

**Important:** `$env:NAME` can return `$null` when the environment entry does not exist. To accurately distinguish whether an item exists, use `Test-Path -LiteralPath 'Env:NAME'`. Behavior with empty-string values can depend on the PowerShell version and how the variable was created, so do not infer presence solely from a string displaying as empty.

### 9.1. Avoiding Leaving Test Variables in the Main Session

In PowerShell, you can use a script block executed via the `&` operator to create a **child scope for PowerShell variables**:

```powershell
$LessonMode = 'outside'

& {
    $LessonMode = 'local-to-scriptblock'
    Write-Output "Inner: $LessonMode"
}

Write-Output "Outer: $LessonMode"
```

However, **`$env:...` environment variables belong to the process**: using a child scope alone **does not isolate environment edits**. If you want to test modifying an environment entry without affecting the active PowerShell process, launch a **child PowerShell**, or carefully save the previous state and restore it in `finally` when justified.

For this lesson, lookup commands like `Test-Path`/`Get-Item` are sufficient to observe state without altering settings.

## 10. PowerShell on Windows: Process, User, and Machine Are Not Identical

On Windows, users can encounter environment variables at multiple configuration levels:

- **Process:** the environment currently active in the **running process**.
- **User:** values configured for the user account.
- **Machine:** machine-wide configuration values.

The `Env:` provider and `$env:NAME` primarily reflect **the environment of the current PowerShell process**. To read Windows configuration scopes via .NET, you can use:

```powershell
# Current PowerShell process environment:
[Environment]::GetEnvironmentVariable(
    'APP_MODE',
    [System.EnvironmentVariableTarget]::Process
)

# On Windows: user-scope configuration:
[Environment]::GetEnvironmentVariable(
    'APP_MODE',
    [System.EnvironmentVariableTarget]::User
)

# On Windows: machine-scope configuration:
[Environment]::GetEnvironmentVariable(
    'APP_MODE',
    [System.EnvironmentVariableTarget]::Machine
)
```

These are **read** operations. They return `$null` when the name is not set in the respective scope. `User` and `Machine` entries rely on OS-specific mechanisms and support, so **do not assume portability to PowerShell on Linux/macOS**.

**Why can the values differ?** When a process is created, it receives its environment from its launch chain. Afterward, updating User/Machine configuration does not immediately alter already-running processes. Therefore, checking `$env:APP_MODE` inside the CI process or service itself is usually more meaningful than looking at another login account's settings.

## 11. Command Prompt: Inspecting with `set` and `if defined`

In **Command Prompt** (`cmd.exe`), syntax differs from both Bash and PowerShell:

```bat
REM Print all environment entries in the current cmd session:
set

REM Print PATH:
echo %PATH%

REM Print entries whose names start with APP_:
set APP_
```

`set` with no arguments lists the environment; `set APP_` filters **by name prefix**, so it can print multiple entries such as `APP_MODE` and `APP_ROOT`. This differs from querying one exact variable with `printenv NAME`.

Checking whether a name exists **without displaying its value**:

```bat
if defined APP_MODE (
  echo APP_MODE is defined
) else (
  echo APP_MODE is not defined
)
```

In CMD, `set NAME=value` sets a variable in the current CMD session, whereas `set NAME=` normally deletes the variable. Thus, do not assume CMD preserves or recognizes empty-string environment variables the same way every PowerShell version does.

**Pitfall with `echo %NAME%`:** if the variable does not exist, expansion can turn the command into bare `echo` with no arguments, causing CMD to print `ECHO is on/off` instead of a clear message that the variable is missing. When you only want to test presence, use `if defined`.

### 11.1. Do Not Confuse `set` and `setx`

`set` affects the environment of the **current CMD session**. `setx` is a Windows utility that writes configuration values for **processes created later** in the appropriate scope; it **does not immediately synchronize** values into the running CMD session.

This lesson only requires **inspecting variables**, so `setx` is unnecessary. Modifying User/Machine configuration should be designed carefully—especially for `PATH`, because a bad value can prevent many programs from being found.

## 12. Quick Cross-Shell Comparison Table

| Purpose | Bash/Unix | PowerShell | Command Prompt |
| --- | --- | --- | --- |
| List all names and values | `env` | `Get-ChildItem Env:` | `set` |
| Print the value of one environment entry | `printenv PATH` | `$env:PATH` or `(Get-Item Env:PATH).Value` | `echo %PATH%` |
| Check existence without printing the value | `if printenv NAME >/dev/null 2>&1; then ...` | `Test-Path -LiteralPath 'Env:NAME'` | `if defined NAME (...)` |
| List environment names only | `compgen -e` (Bash) | `Get-ChildItem Env: \| Select-Object -ExpandProperty Name` | No simple builtin equivalent that prints only names without looping/parsing |
| View unexported shell variable | `declare -p NAME` (Bash) | `Get-Variable NAME` | `set` primarily operates on the CMD environment |
| Query User/Machine configuration source | OS-specific tools/configuration | `[Environment]::GetEnvironmentVariable(..., User/Machine)` on Windows | Requires appropriate Windows tools; `set` only sees the session |
| Test passing variable only to child command | `env NAME=value command` | Configure child process environment via appropriate mechanism | CMD uses `set` within scripts/batch and its own scopes |

**You cannot copy from one column to another**: `env`/`printenv` are Unix utilities; `Env:` is a PowerShell provider; `%NAME%` and `if defined` belong to CMD. A single Windows machine can open PowerShell, Command Prompt, and Bash in WSL with three distinct inspection syntaxes.

## 13. Why Do Results Differ Across Terminal, SSH, WSL, Containers, and CI?

Suppose `printenv PATH` on your laptop includes Git's directory, yet in CI it does not. This is usually a **different process environment**, not a bug in `printenv`.

| Environment | What can cause the environment to differ |
| --- | --- |
| Interactive terminal | Shell profile, user configuration, logged-in user |
| Non-interactive script | Does not load the same startup files; unexported variables |
| SSH to remote machine | Process runs on a different machine, different account, different forwarding policy |
| Container | Image and container/runtime configuration determine initial environment |
| CI/CD | Runner, job, step, secret store, and platform-specific injection rules |
| Windows service / Task Scheduler | System account, launch timing, Process/User/Machine settings |
| WSL | Linux shell has its own Unix environment plus configurable Windows interop forwarding |

When diagnosing:

1. Identify the **exact failing process** and executing shell.
2. Check **only required variable names**, avoiding printing all values.
3. Compare differences in `PATH`, runtime names, accounts, and working directory using appropriate tools.
4. Trace where the variable is set: runner config, script, shell profile, User/Machine, or caller program.
5. Verify program behavior after fixing configuration, since a variable existing does not guarantee its value is valid.

A script reading a variable right after another process updates a setting **cannot assume** its own environment was updated; running processes normally keep their own environment.

## 14. Safety: Avoiding Leaking Secrets When Inspecting Environments

Environment variables are often used to pass configuration, which may include **tokens, passwords, API keys, or connection strings**. Placing a variable in the environment **does not automatically hide or encrypt its contents**.

Avoid actions like these in shared logs:

```bash
# Do not write everything to CI logs when the environment contains secrets:
# env
# printenv API_TOKEN
```

```powershell
# Do not print all values on a runner containing secrets:
# Get-ChildItem Env:
# Write-Output $env:API_TOKEN
```

Instead, ask **whether the variable exists** without printing its value.

Bash/Unix:

```bash
if printenv API_TOKEN >/dev/null 2>&1; then
  printf 'API_TOKEN: present\n'
else
  printf 'API_TOKEN: missing\n' >&2
fi
```

PowerShell:

```powershell
if (Test-Path -LiteralPath 'Env:API_TOKEN') {
    Write-Output 'API_TOKEN: present'
}
else {
    Write-Output 'API_TOKEN: missing'
}
```

CMD:

```bat
if defined API_TOKEN (echo API_TOKEN: present) else (echo API_TOKEN: missing)
```

This checks **presence**, without verifying whether the secret is valid, unexpired, or properly scoped. When testing connectivity, let the application authenticate against the target system and report failures safely.

Avoid enabling full command-and-value tracing like Bash's `set -x` around sections handling secrets. Never send `env` output, terminal screenshots, or logs containing private data externally without inspecting and redacting sensitive values.

## 15. Common Confusions When Using Lookup Commands

### 15.1. `echo "$MY_VAR"` Shows a Value, Yet `printenv MY_VAR` Does Not

**Common cause:** the variable was assigned in Bash without `export`.

```bash
(
  LESSON_VAR=demo
  printf 'Shell: %s\n' "$LESSON_VAR"

  if printenv LESSON_VAR >/dev/null 2>&1; then
    printf 'Exported\n'
  else
    printf 'Not exported\n'
  fi
)
```

If you need to pass the value to child programs, use `export` when setting it or `env NAME=value command` for a specific run.

### 15.2. `printenv` Prints No Characters Yet Returns Exit Code 0

**Likely cause:** the variable is set to an **empty string**. Check the exit code and configuration contract. Do not conclude "unset" merely because a blank line appeared on screen.

### 15.3. `Get-Item Env:APP_MODE` Reports Not Found, Yet `$APP_MODE` Has a Value

**Cause:** `$APP_MODE` is an **ordinary PowerShell variable**; `Env:APP_MODE` is the process environment. Giving them the same name does not automatically synchronize them.

### 15.4. Variable Exists in Windows User Settings, Yet Not in the Running Process

**Likely cause:** the process was created before the update, runs under a different account, or does not receive that setting in its execution context. Check `$env:NAME` inside the **actual process** rather than looking only at User/Machine settings.

### 15.5. `set APP` Prints Multiple Variables When You Only Wanted `APP`

**Cause:** CMD `set` with a name argument matches **by prefix**. Use `if defined APP` when only checking presence; to print one exact value, understand `%APP%` expansion rules and the unset case.

### 15.6. `env | grep '^APP_MODE='` Fails in CI Even Though the App Has Configuration

**Likely causes:** a different name, unexported value, different shell or runner, or the variable is injected directly into the application rather than the test step. Additionally, environment strings can contain newlines, so **line-by-line parsing of an `env` dump** is not rigorous enough for arbitrary data. Prefer checking by name in the exact environment where the application runs.

## 16. Safe Hands-On Exercises

### Exercise A — Compare `env` and `printenv`

On Linux/macOS or a Unix environment with `printenv`:

```bash
printenv PATH

# If you only want to check presence, avoid displaying the value:
if printenv PATH >/dev/null 2>&1; then
  printf 'PATH is present\n'
fi
```

**Expected:** in a normal shell environment, `PATH` is usually present. The first command displays `PATH`'s contents; the second confirms presence without printing the value.

### Exercise B — Is a Shell Value Exported to a Child Process?

```bash
(
  LESSON_ONLY_HERE='A'
  export LESSON_TO_CHILD='B'

  sh -c 'printf "A=[%s] B=[%s]\n" "$LESSON_ONLY_HERE" "$LESSON_TO_CHILD"'
)
```

**Expected:** normally `A=[]` and `B=[B]`. The test runs in a subshell so neither variable persists afterward.

### Exercise C — Check Three States in Bash

```bash
(
  unset LESSON_STATE
  if [ "${LESSON_STATE+x}" = x ]; then echo set; else echo unset; fi

  export LESSON_STATE=''
  if [ "${LESSON_STATE+x}" = x ]; then echo set; else echo unset; fi

  if [ -n "$LESSON_STATE" ]; then echo nonempty; else echo empty; fi
)
```

**Expected:** the three lines are `unset`, `set`, and `empty`. The test distinguishes whether a variable name is set from whether its value is empty.

### Exercise D — List Only Environment Names in PowerShell

```powershell
Get-ChildItem Env: |
    Select-Object -ExpandProperty Name |
    Sort-Object

Test-Path -LiteralPath 'Env:PATH'
```

**Expected:** the list contains only names, without printing values. In a standard PowerShell session, `Path/PATH` is usually present; the existence check returns a Boolean.

### Exercise E — Compare CMD and PowerShell Without Modifying Variables

In Command Prompt:

```bat
if defined PATH (echo PATH present) else (echo PATH missing)
```

In PowerShell:

```powershell
Test-Path -LiteralPath 'Env:PATH'
```

**Expected:** both methods inspect the environment of their own shell process. If the two shells were opened in different contexts, variable values or presence may differ.

### Exercise F — Read Process and User Scopes on Windows

In PowerShell **on Windows**:

```powershell
[Environment]::GetEnvironmentVariable(
  'TEMP',
  [System.EnvironmentVariableTarget]::Process
)

[Environment]::GetEnvironmentVariable(
  'TEMP',
  [System.EnvironmentVariableTarget]::User
)
```

**Expected:** you may receive different values or `$null` in one of the two scopes. This is a read operation and does not alter system settings.

## 17. Self-Check Questions

1. **What does `env` with no arguments do?** Prints the environment seen by the `env` program, usually in `NAME=VALUE` form.
2. **Is `env APP_MODE` equivalent to `printenv APP_MODE`?** No. `env` treats a single name as the program to execute, not a request to print a variable.
3. **Why can a Bash variable show up in `echo` yet be missing in `printenv`?** Because the variable may not have been `export`ed.
4. **Is seeing no characters from `printenv NAME` enough to conclude `NAME` is unset?** No. The variable might be set to an empty string; check the exit code and tool contract.
5. **What does `${NAME+x}` check in Bash?** Whether the variable is set in the current shell; it does not prove the variable was exported.
6. **Which provider does PowerShell use to query the process environment?** `Env:`, via `Get-ChildItem Env:`, `Get-Item Env:NAME`, `Test-Path Env:NAME`, or `$env:NAME` syntax.
7. **Are `Get-Variable NAME` and `Get-Item Env:NAME` equivalent?** No. One queries PowerShell variables, while the other queries the environment provider.
8. **In CMD, why can `set APP` print multiple names?** Because `set` filters by prefix.
9. **Are Windows User variables and Process variables always equal?** No. A process has its own environment, which can differ due to account, launch timing, and configuration.
10. **When checking an API token's presence in CI, should you print `env` to the log?** No. Check only name/existence and redact values; presence also does not prove the token is valid.
11. **Is `printenv` guaranteed on every POSIX system?** No. It is common, but not guaranteed in every minimal environment; `env` is the standard POSIX utility.
12. **When a child process modifies its environment, does it automatically alter the parent process's environment?** Normally no; processes have separate environments.

**Takeaway:** `env` and `printenv` show the **child process environment on Unix**, while `Env:` in PowerShell and `set` in CMD read the corresponding environments on Windows. Always distinguish **unexported shell variables**, **process environment variables**, **User/Machine configuration**, and **empty vs. unset values**. In automation, inspect the right variable in the right process, use exit codes or existence checks, and keep secrets out of logs for safe, verifiable diagnostics.
