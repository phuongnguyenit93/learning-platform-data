# Creating a Minimal Environment for a Process

A command that succeeds in your personal terminal yet fails in CI, a container, or on a colleague's machine often fails not because the command itself changed. The cause can lie in **the environment the process received**: a different `PATH`, a different locale, leftover config variables, an automatically inherited proxy, or the program accidentally reading a secret key present in your working session.

In the **Environment Variables** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson teaches how to launch **a process with an explicitly selected set of environment variables**. The focus is on `env -i` in Bash/Linux/macOS and `ProcessStartInfo` in PowerShell, along with differences on Windows/CMD. The goal is to make CLI operations and scripts **testable, reproducible, and less dependent on implicit configuration**.

## 1. Learning Outcomes

After this lesson, you will be able to:

- Explain how environment variables are **inherited at process creation** and how they differ from shell-local variables.
- Identify the exact set of variables a program truly needs, rather than copying the entire machine environment.
- Use `env -i` to run a command in a nearly empty environment on Unix systems, then selectively add `PATH`, locale, and application variables as needed.
- Use PowerShell/.NET to spawn a **child process with a controlled set of environment variables** on Windows, Linux, or macOS.
- Distinguish **sanitizing a process environment** from altering the entire terminal's environment, modifying profiles, or creating a security sandbox.
- Inspect output, exit codes, and handle failures when a process lacks an essential variable.

## 2. What Is a Process's Environment Actually?

Environment variables are **name → string-value** pairs that the operating system and process-launch mechanism allow passing to a child process. Examples:

```text
PATH=/usr/bin:/bin
LANG=C
APP_MODE=demo
```

When a shell launches a program, the program normally receives a **copy of the environment exported by the shell for child processes at launch time**:

```text
Terminal / Bash / PowerShell (parent process)
  PATH, HOME, LANG, TOKEN, ...
                  |
                  | Normal launch:
                  | inherits environment variables
                  v
             Child process
       PATH, HOME, LANG, TOKEN, ...

Terminal / Bash / PowerShell (parent process)
  PATH, HOME, LANG, TOKEN, ...
                  |
                  | Create new selective environment
                  v
             Child process
           PATH, LANG, APP_MODE
```

Key points:

- **Ordinary shell variables are not necessarily environment variables.** In Bash, `name='Lan'` creates a shell variable; `export name` puts it into child processes' environments. In PowerShell, `$name` is a PowerShell variable; `$env:NAME` is an environment variable.
- **Modifying a child process's environment does not modify the parent process's environment.** The child can change its own `PATH`, yet the calling shell does not receive that change.
- **The environment is not everything about a process.** Current working directory, command-line arguments, OS privileges, open files, and stdin/stdout/stderr streams are separate components.
- A program or child shell **may itself add, modify, or derive environment variables** after startup. Thus, "environment passed at process invocation" and "variables the program prints after startup" do not always match completely.

### 2.1. Why Narrow Down the Environment?

Creating a minimal environment is useful when:

1. **Reproducing bugs:** eliminate implicit local developer machine configuration when running build/test tools.
2. **Automation:** explicitly fix the tool version resolved via `PATH`, locale, and application mode.
3. **Testing:** verify that the application fails properly when a required variable is missing.
4. **Reducing unnecessary exposure:** avoid inadvertently passing tokens, proxies, or internal settings to child programs that do not need them.
5. **Deployment:** pinpoint the exact configuration that must be declared in CI, containers, or services.

**Limitation to understand:** clearing environment variables **does not create a security sandbox**. The process still holds file, network, and resource permissions per its user account and OS rules. Never use this step as a substitute for access controls, isolation, or secret management.

## 3. "Minimal" Means Just Enough for a Specific Program

There is no single minimal environment variable list valid for every program and platform. A small native utility may run with very few variables, whereas a compiler, package manager, GUI app, or networked tool needs more context.

| Common variable | Purpose | When it may be needed |
| --- | --- | --- |
| `PATH` | Directories searched for programs invoked **by name** | When the process or child shell spawns helper programs |
| `HOME` | User home directory on Unix; user config location | Tools reading config/cache in home |
| `LANG` | Default locale | Programs handling localization or data formatting |
| `LC_ALL` | Overrides standard locale categories | When testing or pinning locale, e.g., `C` |
| `TZ` | Time zone as interpreted by many runtimes | Programs performing timezone-dependent date/time calculations or display |
| `TMPDIR` / `TEMP` / `TMP` | Temporary file directory per program/platform conventions | When the program needs to create temporary files |
| `SystemRoot` | Windows system directory | Needed by certain Windows programs/system components to run properly |
| `USERPROFILE` / `APPDATA` / `LOCALAPPDATA` | Windows user profile and app data folders | Windows software reading user config or storing state |
| `HTTP_PROXY` / `HTTPS_PROXY` / `NO_PROXY` | Proxy configuration read by many network tools | Only when network policy and the app require it |
| `SSL_CERT_FILE` / other certificate variables | Certificate store settings for certain tools | Only when TLS applications use those variables |
| `APP_MODE`, `APP_CONFIG`... | Application-specific configuration | Per the software's configuration contract |

**Selection workflow:** start from the specific program, read its configuration requirements, test with a small set, and add **one variable at a time with clear justification**. Do not mechanically copy `PATH`, `HOME`, tokens, or proxies from the parent environment if your goal is to isolate against them.

For stable results, pick an intentional `PATH` and consider invoking critical tools by **absolute path**. An arbitrary `PATH`, or one containing `.`/empty segments, can cause a program to execute an unintended file from the working directory.

## 4. Bash/Linux/macOS: Creating a New Environment with `env -i`

On Unix systems, the `env` utility lets you set up an environment before running a program. The **`-i`** flag starts with an empty environment and adds only the specified `NAME=value` pairs.

### 4.1. Basic Experiment: Passing Only One Variable

```bash
# Check the path of the env program being used
command -v env

# On many Linux/macOS machines, env is at /usr/bin/env
env -i DEMO_MODE='sandbox' /usr/bin/env
```

If `/usr/bin/env` exists, the command runs a fresh `env` instance in an environment containing only `DEMO_MODE=sandbox`. Output is typically:

```text
DEMO_MODE=sandbox
```

If `command -v env` returns a path other than `/usr/bin/env`, **use the real path** in your examples or check tool locations first. Do not assume every Unix places tools in identical locations.

Key detail: the first `env` program is resolved by the current shell **before** the new environment is applied to the target program. When you must strictly control which executable runs, use **verified absolute paths** for both the launcher and the target program.

### 4.2. Running a Child Shell with Chosen `PATH` and Locale

```bash
env -i \
  PATH='/usr/bin:/bin' \
  LC_ALL='C' \
  DEMO_MODE='test' \
  /bin/sh -c '
    printf "DEMO_MODE=%s\n" "$DEMO_MODE"
    printf "PATH=%s\n" "$PATH"
    printf "LC_ALL=%s\n" "$LC_ALL"
    command -v ls
  '
```

What this does:

1. `env -i` discards the inherited environment.
2. `PATH='/usr/bin:/bin'` specifies a clean search path instead of the parent machine's `PATH`.
3. `LC_ALL='C'` selects the standard C locale for predictable test output; if Unicode/UTF-8 is required, choose a locale actually installed on the machine.
4. `/bin/sh` is the **absolute path to the target shell**; `-c` tells the shell to execute the command string.
5. `command -v ls` checks whether the helper tool can be found under the new `PATH`.

**Output note:** `/bin/sh` may itself initialize variables such as `PWD` after startup. Printing the environment from inside a child shell may show more than just the three variables passed; that does not mean `env -i` failed to clear old inherited variables.

### 4.3. No Child Shell Needed When Invoking a Program Directly

```bash
# /usr/bin/env illustrates receiving the new environment
env -i PATH='/usr/bin:/bin' APP_MODE='demo' /usr/bin/env
```

When no shell operators, pipelines, globs, or builtins need interpretation, **invoking the target program directly** is simpler than spawning `/bin/sh -c`. It also avoids an extra quoting layer and shell startup side effects.

If you need to pass arguments containing spaces, pass them as **separate arguments**:

```bash
file='final report.txt'

# Example using /usr/bin/printf as an external program, if that file exists
env -i LC_ALL=C /usr/bin/printf '<%s>\n' "$file"
```

Do not concatenate a long string to feed into `sh -c` merely to pass arguments to a tool. In Bash, use arrays and `"${args[@]}"` when a program takes multiple arguments.

## 5. How Do `env -i`, `env -u`, `export`, and Prefix Assignment Differ?

These mechanisms serve different purposes:

| Bash/Unix syntax | Primary effect | Clears all inherited variables? |
| --- | --- | --- |
| `env -i A=1 command` | Runs command with a fresh environment starting empty | **Yes**, before adding `A=1` |
| `env -u A command` | Runs command without variable `A` while keeping other variables | **No** |
| `A=1 command` | Sets `A` for a single command invocation (per shell rules) | **No** |
| `export A=1` | Places `A` into the environment for subsequent child processes | **No** |
| `unset A` | Removes variable from current shell and future exported env | **No**, removes only that name |

Example safe to run in Bash without persistently altering the parent terminal's environment:

```bash
(
  export DEMO_PARENT='value from parent'

  env -i DEMO_CHILD='selected value' /bin/sh -c '
    printf "Child=%s\n" "$DEMO_CHILD"
    printf "Parent=%s\n" "${DEMO_PARENT-unset}"
  '
)
```

Illustrative output:

```text
Child=selected value
Parent=unset
```

**Why wrap in outer `(...)`?** That creates a Bash *subshell*, so `export DEMO_PARENT` leaves no lingering changes in the parent shell after the example ends. The inner `env -i` then strips `DEMO_PARENT` when building the target process's environment.

If your goal is simply to drop one variable:

```bash
env -u DEMO_PARENT /usr/bin/env
```

This command **retains all other variables from the parent process**. Hence, it is a selective exclusion, **not a minimal environment**. Support for `-u` can vary by `env` implementation; verify with `env --help` or `man env` on your target system.

## 6. Building a Launcher with Explicit Configuration in Bash

When a program must be run repeatedly, pick an allowlist of variables and organize them in a readable script:

```bash
#!/usr/bin/env bash
set -euo pipefail

# Paths and locale are examples for Linux/Unix systems with matching files.
app='/usr/bin/env'
base_path='/usr/bin:/bin'
mode='demo'

if [[ ! -x "$app" ]]; then
  printf 'Demo program not found: %s\n' "$app" >&2
  exit 1
fi

env -i \
  PATH="$base_path" \
  LC_ALL='C' \
  APP_MODE="$mode" \
  "$app"
```

Principles demonstrated:

- Set `PATH` to a **chosen** value; avoid blindly writing `PATH="$PATH"` if you want to avoid host-machine dependencies.
- Quote `"${name}"` or `"$name"` when expanding values that might contain spaces; e.g., `APP_MODE="$mode"` stays a single name–value argument.
- Use an absolute path for the target program when you must be sure not to invoke an identically named binary elsewhere.
- Never use `eval` to construct commands from strings containing program names, arguments, or user data.
- Check the target program's exit code when orchestrating builds/tests, and handle missing variables per the app's contract.

### 6.1. Caution with `set -e` and Exit Codes

A program may return a non-`0` exit code. When you want to handle errors yourself rather than letting `set -e` abort early, use an explicit conditional context:

```bash
if env -i PATH='/usr/bin:/bin' /bin/sh -c 'exit 7'; then
  printf 'Success\n'
else
  status=$?
  printf 'Target process failed, exit code %s\n' "$status" >&2
fi
```

`$?` must be captured **immediately inside the `else` branch**, before another command alters it. If you are building a real wrapper, decide whether to **propagate the child's exit code** back to the caller of your script.

### 6.2. Cases Where a Program Needs Additional Variables

If the target program writes cache files in home, lacking `HOME` may make it fail or fall back unexpectedly. If it invokes a compiler outside `/usr/bin:/bin`, the example `PATH` is insufficient. If it communicates over TLS or a proxy, omitting network config variables can change behavior.

The fix is to **add back only justified variables** and re-test:

```bash
env -i \
  PATH='/usr/bin:/bin' \
  HOME="$HOME" \
  LC_ALL='C' \
  APP_MODE='test' \
  /bin/sh -c 'printf "HOME=%s; mode=%s\n" "$HOME" "$APP_MODE"'
```

Here, `HOME="$HOME"` **intentionally inherits only `HOME` from the parent**. That works if the program truly needs the user's home, though it reduces cross-machine reproducibility. For strictly isolated workflows, create a dedicated config/cache directory and set `HOME` per the tool's contract instead of passing your personal home directory.

## 7. PowerShell: Session Variables Are Not a Fresh Process Environment

In PowerShell, `$env:NAME` reads or modifies environment variables of the **current PowerShell process**:

```powershell
$env:APP_MODE = 'demo'
$env:APP_MODE
```

This assignment affects child processes launched **later** (if they inherit the environment), yet also modifies the current PowerShell session itself. Even inside `& { ... }`, edits to `$env:APP_MODE` persist after the script block ends.

To change the environment for **only a single launch** without modifying the parent PowerShell's environment, use a process-creation API with a preconfigured variable list.

## 8. PowerShell/.NET: Spawning a Child Process with a Selective Environment

`System.Diagnostics.ProcessStartInfo` supports setting **an executable, arguments, and dedicated environment variables for a child process**. The pattern below works in PowerShell on Windows or Unix, choosing an illustrative program per platform.

```powershell
$psi = New-Object System.Diagnostics.ProcessStartInfo
$psi.UseShellExecute = $false
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true

# By default ProcessStartInfo may contain inherited environment variables.
# Clear first, then add only the variables you actually want to pass.
$psi.EnvironmentVariables.Clear()
$psi.EnvironmentVariables['DEMO_MODE'] = 'test'

$onWindows = [Environment]::OSVersion.Platform -eq [PlatformID]::Win32NT
if ($onWindows) {
    $systemRoot = [Environment]::GetEnvironmentVariable('SystemRoot', 'Process')
    if ([string]::IsNullOrEmpty($systemRoot)) {
        throw 'Unable to determine SystemRoot on Windows.'
    }

    # Use absolute path to cmd.exe to inspect the process environment.
    $psi.FileName = Join-Path $systemRoot 'System32\cmd.exe'
    $psi.Arguments = '/d /c set'
    $psi.EnvironmentVariables['SystemRoot'] = $systemRoot
}
else {
    # Verify path before using in a real Unix environment.
    $psi.FileName = '/usr/bin/env'
}

$process = [System.Diagnostics.Process]::Start($psi)
try {
    $stdout = $process.StandardOutput.ReadToEnd()
    $stderr = $process.StandardError.ReadToEnd()
    $process.WaitForExit()

    $stdout
    if ($process.ExitCode -ne 0) {
        throw "Process returned exit code $($process.ExitCode): $stderr"
    }
}
finally {
    $process.Dispose()
}
```

This code creates **a new process** to list its environment without writing files or altering `$env:...` in the parent PowerShell session. On Unix, `/usr/bin/env` is a common path; if the tool is located elsewhere, substitute the right executable path.

On Windows, `cmd.exe /d /c set` prints the environment variables of the **child CMD session**. `SystemRoot` is passed deliberately as a platform variable required by some Windows components. The OS or child program may add runtime variables; focus on verifying your intended custom variables and confirming unwanted parent variables **were not inherited**.

### 8.1. Why Is `UseShellExecute = $false` Required?

When configuring a custom environment and capturing output streams with .NET `ProcessStartInfo`, `UseShellExecute = $false` is essential. It launches the process directly via API rather than through the OS shell and enables `RedirectStandardOutput`/`RedirectStandardError`.

`EnvironmentVariables.Clear()` clears current entries from **the configuration of the process about to start**. It does not delete `$env:PATH`, `$env:HOME`, or any variable from the terminal's active environment.

Newer PowerShell versions add process-launch options, yet you should not assume an environment parameter automatically **clears all inherited variables**. For a truly selective environment, verify your version's merge/replace behavior or use an API that explicitly calls `Clear()` as shown above.

### 8.2. When Invoking Real External Programs

In automation scripts, set `FileName` to the **absolute path of the target program**, configure `Arguments` or an argument list mechanism supported by your runtime, and add only required variables. For arguments with spaces or special characters, verify **Windows/Unix quoting rules and .NET version behavior**, since `ProcessStartInfo.Arguments` is a single string parsed by its own rules.

Some tools require `PATH`, temp folders, home, locale, or loader variables. Stripping them completely can cause startup failures; treat that as a cue to check **documented dependencies**, not a reason to restore the entire parent environment.

## 9. CMD and Windows: `setlocal` Does Not Mean Clearing the Environment

In CMD, `set` changes variables for the CMD session; `setlocal` only **scopes edits so they revert when the batch file exits**, and **does not remove inherited variables**:

```bat
@echo off
setlocal
set "APP_MODE=demo"

REM A child CMD invoked here still inherits other variables from the parent CMD.
cmd /d /c set APP_MODE

endlocal
```

This is useful in short batch scripts, yet it **does not create a minimal environment**. To precisely control the set of variables a Windows process receives, use a process launcher with dedicated environment configuration such as `ProcessStartInfo` above, or a verified launcher tool.

Windows environments are typically **case-insensitive when looking up variable names**—for example, `PATH` and `Path` usually refer to the same variable. On Unix, variable names are typically **case-sensitive**. Therefore, cross-platform scripts should standardize variable names and avoid pairs differing only in letter case.

On Windows, some components require `SystemRoot`, `TEMP`/`TMP`, `USERPROFILE`, `COMSPEC`, or directories in `PATH` depending on the program. **There is no single universal minimal Windows variable set** suitable for every executable; real testing on the target OS version and application is required.

## 10. Minimal Environments Do Not Bypass Shell, Arguments, or Path Rules

### 10.1. A Program Not Found in `PATH`

```bash
# Finds ls using the supplied PATH:
env -i PATH='/usr/bin:/bin' /bin/sh -c 'command -v ls'

# With a PATH missing the directory containing helper tools, this can fail:
env -i PATH='/nonexistent-path' /bin/sh -c 'command -v ls'
```

In both cases, `/bin/sh` still launches because an **absolute path** was used. However, `ls` is looked up via the child shell's `PATH`. This is a frequent reason scripts work in normal terminals yet break under restricted environments.

### 10.2. Shebang `#!/usr/bin/env` Also Needs a Valid `PATH`

A script beginning with:

```bash
#!/usr/bin/env python3
```

relies on `/usr/bin/env` locating `python3` via the invoked process's `PATH`. Running that script in an environment whose `PATH` lacks Python can fail even though Python is installed on the machine.

Conversely, `#!/bin/sh` specifies the interpreter path more explicitly; still, the script itself may need `PATH` to invoke child commands. Choose shebangs and `PATH` for the **target environment**, not based on what happens to exist in your development shell.

### 10.3. Quoting and Redirection Are Still Handled by the Parent Shell

```bash
output_file='test results.txt'
env -i APP_MODE=demo /usr/bin/env > "$output_file"
```

Here, `> "$output_file"` is **redirection performed by the parent Bash**, not an environment variable sent to `env`. Bash expands the path and opens the output file **before or while preparing to launch** the target program. This command can create or overwrite the file; practice only with files you deliberately choose.

If the target involves a pipeline:

```bash
env -i APP_MODE=demo /usr/bin/env | grep '^APP_MODE='
```

The parent Bash still sets up `|` to connect the first program's stdout to the second program's stdin. **`grep` on the right side of the pipeline is a separate process** that normally inherits the parent Bash's environment, not the minimal environment of `env -i` on the left.

If the entire chain needs a selective environment, run the pipeline **inside a child shell**:

```bash
env -i PATH='/usr/bin:/bin' APP_MODE=demo /bin/sh -c '
  /usr/bin/env | grep "^APP_MODE="
'
```

Commands invoked by that child shell now inherit the child shell's environment (unless a command alters it further). The trade-off is an extra layer of syntax and quoting; never interpolate untrusted external input into `sh -c` strings via unchecked concatenation.

## 11. Verifying the Environment a Process Actually Receives

### 11.1. On Unix

Compare the regular environment with a selective one:

```bash
# Count lines displayed by the current environment:
env | wc -l

# Supply a single explicit variable to an environment-reading program:
env -i APP_MODE=demo /usr/bin/env
```

Do not treat line count as an absolute metric; an environment variable can contain newline characters, so line count does not always equal variable count. When verifying specifics, check the **presence or absence of key variable names**.

Verify that a parent variable is not passed to the child:

```bash
(
  export DEMO_FROM_PARENT='should not pass'
  env -i APP_MODE='demo' /bin/sh -c '
    printf "APP_MODE=%s\n" "$APP_MODE"
    printf "DEMO_FROM_PARENT=%s\n" "${DEMO_FROM_PARENT-unset}"
  '
)
```

Running inside subshell `(...)` avoids leaving `DEMO_FROM_PARENT` behind in the parent session.

### 11.2. On PowerShell

In PowerShell, commands like:

```powershell
Get-ChildItem Env:
[Environment]::GetEnvironmentVariable('PATH', 'Process')
```

read the environment of the **running PowerShell process**. To see what a **child process in a selective environment** receives, have the child process itself print its variables, as in the `ProcessStartInfo` example in Section 8.

For internal tools, a simple and safe technique is logging a message containing **only present variable names**, then validating required settings. Avoid dumping the entire environment to shared logs: values may contain tokens or secrets.

### 11.3. Recording Exit Codes and Error Streams

An overly stripped environment can prevent a program from starting or cause it to exit with an error. Distinguish:

- **Process fails to start:** wrong executable path, missing permissions, missing essential runtime components; the launcher may throw an exception at launch time.
- **Process starts but reports an error:** missing config variable, helper executable not found on `PATH`, missing temp directory...; read stderr and the exit code.
- **Process runs yet produces different output:** differing locale, timezone, proxy, home, or relative paths.

When diagnosing, log **only the names of variables intentionally passed** and the target program path; avoid logging secret values. Distinguish stdout, stderr, and exit codes per the shell in use.

## 12. Designing Minimal Environments for CI, Services, and Containers

An effective minimal variable set is commonly organized into three groups:

| Group | Examples | Principle |
| --- | --- | --- |
| **Required to launch** | Program path, selective `PATH`, `SystemRoot` if needed on Windows | Add only strictly necessary entries |
| **Required for stable behavior** | Locale, timezone, temp directory, dedicated home | Pin according to test and target environment requirements |
| **Required for business logic** | `APP_MODE`, `APP_CONFIG`, endpoints, policy-compliant auth vars | Declare in config contract; avoid leaks and keep scope clear |

For instance, a CI pipeline might run tests under locale `C` to standardize messages or sort order, whereas an app testing Unicode must run under a valid UTF-8 locale. A network service may require an internal proxy, while a local file-processing test should not accidentally inherit proxy settings.

**Do not copy an entire interactive login session's environment** just because a tool fails on a missing variable. The better approach is identifying the true requirement, adding variables one by one, and documenting those choices in scripts or runner config.

### 12.1. Container Environments Are Not the Host's Environment

A container normally receives variables configured at container creation, plus defaults from the image/runtime. These can differ from the host shell. Inside a container, running `env -i` still creates a **separate environment for one child process**, without altering the running container's configuration.

Dockerfiles, entrypoints, CI runners, and process managers each construct environments in their own way; inspect **the environment at the point where the target program is actually invoked**, not just `env` in an operator's terminal.

### 12.2. Secrets and Environment Variables

Environment variables may carry API keys or credentials when allowed by tool policy. **Not passing unnecessary variables to child processes** reduces unintended exposure, yet passed variables can still be logged or read by the program, its children, or monitoring systems.

Never hardcode real secrets in examples or commits; use your organization's secret management system with appropriate permissions. Never treat `env -i` as a tool that hides secrets from the process that receives them.

## 13. Common Pitfalls

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `env -i ... command` reports command not found | `PATH` empty or missing tool directory | Invoke with absolute path or set a sufficient `PATH` |
| Script using `#!/usr/bin/env python3` fails to start | `env` cannot find `python3` in the new `PATH` | Add the appropriate Python directory |
| Tests yield different results across machines | Differing locale, timezone, home, or cache | Pin and declare the variables that actually affect behavior |
| Command works normally, fails under `env -i` | Tool implicitly depended on an inherited variable | Inspect stderr and tool docs; add justified variables |
| Used `env -u TOKEN` thinking all other variables were cleared | `-u` removes only one named variable | Use `env -i` when starting from an empty environment |
| Set `$env:APP_MODE` and it persists after a PowerShell function | Environment variables belong to the PowerShell process | Launch child process via `ProcessStartInfo`, or restore explicitly |
| Used `setlocal` in CMD, yet child CMD still sees old variables | `setlocal` only scopes changes; it does not clear inheritance | Use a launcher that constructs a clean environment |
| Some Windows programs fail with an overly empty environment | Missing `SystemRoot`, temp, home, or OS-specific vars | Supply the specific system variables required by the application |
| Used `env -i` then `grep` after `\|`, yet parent config appears | Right side of pipeline is launched separately by parent shell | Run the entire pipeline inside a child shell with selective env |
| Printing `env` to logs exposes private config | Unnecessary logging of environment values | Log only variable names or non-sensitive values |

## 14. Practice Exercises with Solutions

### Exercise 1 — Predict Which Variables Pass in Bash

```bash
(
  export FROM_PARENT='old'
  env -i FROM_CHILD='new' /bin/sh -c '
    printf "CHILD=%s; PARENT=%s\n" "$FROM_CHILD" "${FROM_PARENT-unset}"
  '
)
```

**Question:** Why is `FROM_PARENT` absent in the child shell despite `export`?

**Answer:** `env -i` instructs clearing all inherited environment variables, then adding only `FROM_CHILD=new`. `export FROM_PARENT` in the parent shell does not survive that reset. The child shell may still create its own internal variables, yet it does not receive `FROM_PARENT=old` from the parent.

### Exercise 2 — Choosing `PATH` to Resolve Helper Tools

```bash
env -i PATH='/usr/bin:/bin' /bin/sh -c 'command -v ls'
```

**Question:** Is `PATH` required to execute `/bin/sh`? Why declare `PATH` here?

**Answer:** `/bin/sh` is an absolute path, so it does not require `PATH` lookup. Inside the child shell, however, `ls` is invoked by bare name without a path, so `PATH` is needed to find its executable.

### Exercise 3 — Is `env -u` Enough to Isolate the Environment?

```bash
env -u HTTP_PROXY /usr/bin/env
```

**Question:** Does this command remove all environment variables except `HTTP_PROXY`?

**Answer:** No. `-u HTTP_PROXY` drops only that single variable; all other variables from the parent environment are still inherited. To start from an empty set, use `env -i` and explicitly add allowed variables back.

### Exercise 4 — Distinguish Parent PowerShell from Child Process

A PowerShell script currently has `$env:APP_MODE = 'development'`. The script uses `ProcessStartInfo`, calls `.EnvironmentVariables.Clear()`, adds `APP_MODE='test'`, and launches a new program.

**Question:** What `APP_MODE` does the child program receive? After the child exits, does the parent PowerShell automatically change `APP_MODE` to `test`?

**Answer:** The child program is configured to receive `APP_MODE=test`. The parent PowerShell keeps `APP_MODE=development`, because `.Clear()` and adding variables modify only **the settings for the process about to be created**, not the parent process's environment.

### Exercise 5 — Diagnosing a Pipeline

```bash
env -i APP_MODE=demo /usr/bin/env | grep '^APP_MODE='
```

**Question:** Does `grep` automatically receive an environment containing only `APP_MODE=demo`?

**Answer:** No. The parent Bash spawns both sides of the pipeline, so `grep` is launched separately and normally inherits the parent Bash's environment. It merely **reads stdout data** from the `env` process on the left; pipeline data is not `grep`'s environment variables.

### Exercise 6 — Designing an Environment for a Build Program

A build tool needs to locate a compiler in `/opt/toolchain/bin`, write temporary files, and run in test mode. Which variables would you start with?

**Suggested answer:** Identify the target executable and dependencies, add `PATH` containing `/opt/toolchain/bin` plus required system directories, set a temp directory per the tool's contract (if needed), and add `APP_MODE=test` or the corresponding config variable. Pin locale if test output depends on locale. Run a test, inspect stderr and exit codes, and add further variables only as justified rather than inheriting the entire personal environment.

## 15. Key Takeaways

- **A process's environment** is the set of name–value pairs a program receives when created; child processes normally inherit a copy from the parent.
- **`env -i`** starts a fresh empty environment for a single Unix command run; `env -u` removes only the named variable. Neither is synonymous with `export` or `unset` in a shell session.
- **PowerShell:** Assigning `$env:NAME` alters the current PowerShell process's environment; to isolate a single invocation, use a launcher with a dedicated child environment such as `ProcessStartInfo` with `EnvironmentVariables.Clear()`.
- **Minimal variable sets depend on the program:** `PATH`, locale, home, temp, Windows system folders, proxy, and app config should appear only when explicitly needed.
- **The environment is not a sandbox** and does not replace OS permissions, quoting, argument validation, secret management, or exit-code checks. Verify directly at the target process to ensure scripts remain reproducible.
