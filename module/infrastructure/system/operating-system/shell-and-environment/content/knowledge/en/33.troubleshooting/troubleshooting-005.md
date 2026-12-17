# Finding the Configuration Source That Set or Overrode a Value

A script works fine when you open Bash in a terminal, yet when CI runs, `python` points to a different interpreter. In PowerShell, you just set `$env:APP_MODE='test'`, yet the application still uses `production`. You edit `~/.bashrc` yet the `cron` task does not change; or you update an environment variable in Windows Settings yet an already-open IDE still picks up the old value. These symptoms usually share a single diagnostic question: **where did the value the process actually uses come from, when was it assigned, and which layer overrode it?**

In the **Troubleshooting** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson builds a method for tracing **configuration provenance** across shells, applications, CI runners, services, and Windows/Linux systems. This is an essential skill when mastering paths, quoting, environment variables, `PATH`, I/O streams, pipelines, exit codes, and automation with Bash or PowerShell.

**After this lesson, you can:**

- Distinguish **default values**, **config files**, **environment**, **command-line options**, **profiles**, **runtime overrides**, and **cached configuration**.
- Ask the right questions about **process ID, shell, user, working directory, launch time**, and configuration load order.
- Trace **who set a variable** and **who overrode it**, even with multiple startup files or child processes.
- Use Bash, PowerShell, and read-only diagnostic tools to isolate the source.
- Distinguish Windows **Process/User/Machine** environments from Linux/WSL process environments.
- Diagnose configuration differences among terminal, SSH, `sudo`, `cron`, `systemd`, IDE, CI, and containers.
- Produce a *provenance report* without leaking secrets and propose fixes at the **right layer**, rather than patching the wrong place.

> **Safety:** Examples use dummy variables and values like `DEMO_MODE=testing`. Do not print entire environments, API tokens, connection strings, or raw command arguments into public logs. When inspecting a sensitive value, check **source, scope, and presence** instead of writing raw values to stdout/stderr.

## 1. First: Configuration Is Not a Single Global Variable

A "configuration" can live in many places:

| Storage Location | Example | Who Reads It and When? |
| --- | --- | --- |
| Code default | `timeout=10` | When the application initializes |
| System-wide file | `/etc/...` or file under `ProgramData` | According to application rules |
| Per-user file | `~/.config/...` or profile | When the tool/shell loads |
| Per-project file | `.env`, `config.json`, repo config | When the launcher/app decides to read it |
| Process environment | `APP_MODE=testing` | When the process is created or reads the variable |
| CLI flags | `--mode staging` | When the parser reads `argv` |
| Runtime/API override | App calls `set_option` | During process lifetime |
| Remote/managed config | Secret manager, feature flag service | When the client fetches/caches/refreshes |

There is no universal precedence order such as "**CLI always beats env, env always beats file**." Each application can define different precedence, even changing by version or **subcommand**.

**The first step is finding the exact application's configuration contract**, then comparing it against the layers actually present in the failing run.

## 2. Tracing Model: Value, Source, Scope, Time

A diagnostic record should answer four questions:

```text
key       : APP_MODE
value     : testing                    # Dummy non-sensitive data only
source    : process environment
scope     : child process PID 1234
loaded_at : when child was created
```

If you only record `APP_MODE=testing` without **source/scope/time**, you do not yet know:

- Was it a variable in the current terminal?
- Was the child process created **before** you changed the variable?
- Did a CLI option override that value?
- Had the app already **cached** configuration at startup?
- Did the log capture the value **after** another override step or before?

Therefore provenance needs at least: key name, source, precedence order, time applied, process/scope, and **confidence level of the evidence**.

## 3. Distinguishing "Configured Value" from "Effective Value"

Example application:

```text
defaults:      APP_MODE=production
config file:   APP_MODE=development
environment:   APP_MODE=testing
CLI argument:  --mode staging
effective:     APP_MODE=staging  (if the application defines CLI as winning)
```

Reading `printenv APP_MODE` only proves **the process environment holds that value**, not that the app uses that value as its final config. The app may:

- Prioritize a CLI flag.
- Take the value from a different config.
- Reject an invalid value and fall back.
- Read the environment **once at startup**.
- Allow runtime config to change after loading.

**"Where was it set?"** and **"Which one actually wins?"** are two separate investigations.

## 4. Diagram of Layers That Can Override

```mermaid
flowchart TD
    A["Application default"] --> F["App resolver / precedence"]
    B["System config"] --> F
    C["User / project config"] --> F
    D["Process environment"] --> F
    E["CLI flags / API override"] --> F
    F --> G["Effective value"]
    G --> H["Cache / runtime object"]
    H --> I["Actual behavior"]
    J["Shell startup / launcher / CI"] --> D
```

The arrows **do not mean every layer always beats the previous layer**. Actual order is determined by application design. Do not infer precedence from label ordering in the diagram.

Special case: a variable can be assigned multiple times **within the very same layer**. For example, `PATH` is set in `/etc/profile`, appended in `~/.profile`, replaced in `~/.bashrc`, and finally overridden by a launcher/IDE.

## 5. Confirming the Exact Failing Process

Before opening config files, capture a **non-sensitive** snapshot of the process:

| Field | Purpose |
| --- | --- |
| Runtime/OS | Bash, PowerShell, Windows executable, Linux/WSL |
| Process ID | Distinguish multiple live sessions |
| Parent/launcher | Terminal, IDE, SSH, service manager, CI runner |
| User/identity | Windows token or Unix UID/GID |
| CWD | Relative config paths may pick a different file |
| Executable path/version | Is the right runtime/tool being used? |
| Effective config source | Reported by the app's resolver if supported |
| Startup time | Before or after the config change? |

Do not inspect config in **terminal A** and assume it represents **service B**. Even the same user account can spawn multiple processes with different environments and `cwd`s.

## 6. Minimal Steps: Reconstructing a Value's Timeline

A practical method:

1. Identify the **specific symptom**: wrong output, command not found, different endpoint, different timeout.
2. Identify the **process observing the symptom** and tool version.
3. Pick **one key** to trace; avoid dumping the entire environment.
4. List **every valid source** the real application could read.
5. Determine **precedence** and load timing for that exact version.
6. Inspect sources starting with the **least side effects** (read-only, dummy data).
7. Isolate the **last effective assignment/override**.
8. Fix at the owning source, restarting/reloading the right process if needed.
9. Verify behavior after the fix and save **provenance, not secrets**.

Do not edit multiple startup files at once: doing so increases variables and makes it hard to prove **which change resolved the root cause**.

## 7. Do Not Use "Current Value" as Historical Proof

Example:

```bash
APP_MODE=alpha
export APP_MODE
APP_MODE=beta
printf '%s\n' "$APP_MODE"
```

Output shows only `beta` **at read time**. It does not tell whether `alpha` ever existed, who set `alpha`, or whether a child spawned between the two assignments received `alpha`.

Tools like `printenv`, `Get-ChildItem Env:`, or `Get-Variable` usually show the **current snapshot**, not *assignment history*.

To know history, reproduce the **initialization path**, inspect source files, safe logs/traces, or instrument assignment points (in code you own). Never claim a value "was never set" just because it is absent in the current snapshot.

## 8. Linux Process Environment: Child Receives a Copy at Creation

On Linux/POSIX, a parent can spawn a child and pass a set of environment variables. In Bash:

```bash
export DEMO_MODE=first
env DEMO_MODE=second sh -c 'printf "child mode=%s\n" "$DEMO_MODE"'
printf 'parent mode=%s\n' "$DEMO_MODE"
```

Expected output:

```text
child mode=second
parent mode=first
```

`env DEMO_MODE=second` only overrides the **environment for the child command**; it does not alter the parent shell's value.

An already-launched child process does not automatically receive later parent changes. Likewise, a child editing its own environment does not automatically update the parent that created it. This is why **processes under the same account can hold different values**.

## 9. Bash: Shell Variables and Environment Variables Are Not Identical

In Bash:

```bash
DEMO_ONLY_SHELL=alpha
printf 'current shell=%s\n' "$DEMO_ONLY_SHELL"
sh -c 'printf "child=<%s>\n" "${DEMO_ONLY_SHELL-unset}"'

export DEMO_ONLY_SHELL
sh -c 'printf "exported child=<%s>\n" "${DEMO_ONLY_SHELL-unset}"'
```

The first assignment creates a **shell variable**; without `export`, a new child normally **does not see it in its environment**. After `export`, the shell puts the variable into the environment of subsequently spawned external commands.

**Note:** `sh` may be provided by a different shell, yet `${VAR-unset}` is standard POSIX parameter expansion. This demo uses dummy values; do not print real credentials.

A value can exist in the shell yet **not be in the child process's environment**. Check both **whether it is set** and **whether it is exported**.

## 10. Bash: `local`, Global, and Function Shadowing

A variable inside a function can **shadow** an outer value:

```bash
#!/usr/bin/env bash
DEMO_MODE=global

show_mode() {
    local DEMO_MODE=local
    printf 'inside=%s\n' "$DEMO_MODE"
}

show_mode
printf 'outside=%s\n' "$DEMO_MODE"
```

Output:

```text
inside=local
outside=global
```

In Bash, `local` belongs to the function scope; an assignment without `local` inside a function can touch a visible outer-scope variable. Hence **searching a file for `DEMO_MODE=` is insufficient**: you must see which function runs, which scope is used, and which branch executes the assignment.

Bash has `declare`, `readonly`, `export`, and dynamic scoping for certain local variables. When debugging tricky bugs, inspect **variable attributes**, not just name and value.

## 11. Bash: Distinguishing Unset, Empty String, and Default Value

```bash
unset DEMO_COLOR
printf 'unset fallback=<%s>\n' "${DEMO_COLOR-default}"

DEMO_COLOR=''
printf 'empty fallback with - =<%s>\n' "${DEMO_COLOR-default}"
printf 'empty fallback with :- =<%s>\n' "${DEMO_COLOR:-default}"
```

Output:

```text
unset fallback=<default>
empty fallback with - =<>
empty fallback with :- =<default>
```

`${VAR-default}` uses the default only when the variable is **unset**, whereas `${VAR:-default}` uses the default when the variable is unset **or empty**. This explains a config that is "set yet still falls back to default."

Another difference: `${VAR:=default}` can **assign the variable** upon reference, whereas `${VAR:-default}` only produces an expansion result. **Do not swap `:-` to `:=` during diagnostics** unless intentionally mutating shell state.

## 12. Temporary Assignment Before an Executable

In POSIX/Bash shells, a command:

```bash
DEMO_MODE=temporary sh -c 'printf "%s\n" "$DEMO_MODE"'
```

puts `DEMO_MODE=temporary` into the environment of **this invocation**, which does not mean `~/.bashrc` or any persistent environment was edited.

In Bash:

```bash
export DEMO_MODE=parent
DEMO_MODE=temporary sh -c 'printf "child=%s\n" "$DEMO_MODE"'
printf 'parent=%s\n' "$DEMO_MODE"
```

outputs `temporary` then `parent`. That creates an **override source right on the command invocation line**, often overlooked when searching only config files.

When tracing CI/shell scripts, check `VAR=value command`, `env VAR=value command`, and wrappers setting environment before spawning.

## 13. `source` Differs from Running a File as a New Process

Suppose a test file `demo-config.sh` contains only:

```bash
DEMO_MODE=from_file
export DEMO_MODE
```

In Bash:

```bash
# If test file exists and is trusted:
# source ./demo-config.sh
# printf '%s\n' "$DEMO_MODE"
```

`source` (or `.` in supporting shells) **executes the file's contents in the current shell**, so variable assignments persist after the command finishes.

Conversely:

```bash
# If the file is an executable script:
# bash ./demo-config.sh
```

spawns a child shell; assignments inside the child **do not propagate back to the parent shell**. If a child script needs to return results to the parent, use **structured stdout, files, or IPC**, rather than expecting the parent's environment to be modified.

**Warning:** `source` executes **code**, not just reading `KEY=VALUE` pairs. Do not source untrusted files or files controlled by user input to load config.

## 14. Bash Startup: Login, Interactive, and Non-Interactive

Which files get read depends on **Bash's startup mode**:

| Common Context | Typically Relevant Config Sources |
| --- | --- |
| Bash login shell | `/etc/profile` and the appropriate user profile file |
| Bash interactive non-login | `~/.bashrc` and files it explicitly sources |
| Normal non-interactive Bash | Does not read `~/.bashrc` by default; may use `BASH_ENV` per Bash rules |
| Bash invoked as `sh` | `sh`-compatibility startup mechanism differs |

For a login shell, Bash typically looks for the **first existing and readable file** in `~/.bash_profile`, `~/.bash_login`, `~/.profile`—not automatically reading **all three**.

Many machines have `~/.bash_profile` explicitly sourcing `~/.bashrc`; that is a **machine configuration convention**, not something every Bash login shell must do.

Do not arbitrarily edit profile files before knowing **what mode the shell running the failing command started in**.

## 15. Identify the Running Bash Mode Instead of Guessing from the Terminal

In Bash:

```bash
case $- in
    *i*) printf '%s\n' 'interactive=yes' ;;
    *)   printf '%s\n' 'interactive=no' ;;
esac

if shopt -q login_shell; then
    printf '%s\n' 'login=yes'
else
    printf '%s\n' 'login=no'
fi
```

`$-` contains shell option flags; `i` indicates interactive mode. `shopt -q login_shell` is a **Bash-specific** check.

A new terminal is not automatically a login shell; `ssh host command` is not necessarily an interactive shell; `bash -c` is a different mode than `bash -l` or `bash -i`. If a CI script runs non-interactively, editing `~/.bashrc` may have **no effect** as expected.

**Tracing rule:** record the exact launcher command actually invoked (e.g., `bash -lc`, `bash -c`, SSH command) and confirm the corresponding startup files.

## 16. Not Only Bash: Zsh and Other Shells Have Their Own Startup

On macOS, the interactive shell may be **Zsh**; on other Unix systems it may be dash, fish, or another shell. Startup rules **cannot be carried over verbatim from Bash**.

Common Zsh examples:

| Zsh File | Primary Context (with exceptions/config) |
| --- | --- |
| `~/.zshenv` | Almost all Zsh invocations |
| `~/.zprofile` | Login shell |
| `~/.zshrc` | Interactive shell |
| `~/.zlogin` | After other login startup steps |

Corresponding system files and `ZDOTDIR` can change where Zsh searches for user startup files. **Do not casually put logic with output or side effects into `~/.zshenv`**, as it can be read in many non-interactive invocations.

To investigate, first check the shell executable in use, startup mode, and actually loaded files. Do not edit `~/.bashrc` when the command runs in Zsh and conclude "configuration has no effect."

## 17. Finding Potential Assignments Without Exposing Secrets

For a non-sensitive key like `DEMO_MODE`, a **read-only** step can search **known startup files you have permission to read**:

```bash
# Only on exact files; do not scan all of home/system.
grep -n 'DEMO_MODE' "$HOME/.profile" "$HOME/.bashrc" 2>/dev/null
```

**Limitations:** either file may not exist; output prints the entire assignment line, which could expose a secret if used on a sensitive key. In production, it is better to check **filenames and line numbers** with safe tools or editors, and never paste sensitive content into logged terminals.

Other possible locations: `/etc/profile`, `/etc/profile.d/*`, `~/.bash_profile`, `source`d files, script launchers, IDE configs, CI variables. Do not scan all of `/etc`, home, and the repository without bounds just to find one key.

A match in a file is a **candidate source**; it does not yet prove that the file executed or that the assignment sits in an executed branch.

## 18. Tracing the Source Chain: Startup Files Can Call Other Files

Example configuration:

```bash
# ~/.bash_profile — possible example:
if [ -f "$HOME/.bashrc" ]; then
    . "$HOME/.bashrc"
fi
```

and `~/.bashrc` in turn has:

```bash
# Example, not recommended to source untrusted files:
if [ -r "$HOME/.config/shell/project-env.sh" ]; then
    . "$HOME/.config/shell/project-env.sh"
fi
```

In this case, the **true origin of `DEMO_MODE`** may lie in the third file, even if inspecting the first profile does not show the assignment line.

To diagnose, map out the **load path**:

```text
login Bash
  -> ~/.bash_profile
      -> ~/.bashrc
          -> ~/.config/shell/project-env.sh
              -> DEMO_MODE=...
```

The crucial rule is **execution order**, not just how many files contain the same key. A file later in the execution chain can override; an un-sourced file has no impact.

## 19. Bash `BASH_ENV` Can Alter Non-Interactive Script Environments

Non-interactive Bash can read a file pointed to by `BASH_ENV` per Bash rules. For example, a shell given `BASH_ENV=/trusted/path/ci-env.sh` by a launcher can receive extra assignments even when `~/.bashrc` is not read.

**To investigate safely**:

```bash
if [[ ${BASH_ENV+x} == x ]]; then
    printf '%s\n' 'BASH_ENV is set'
else
    printf '%s\n' 'BASH_ENV is unset'
fi
```

`${BASH_ENV+x}` checks whether the variable is set without printing its value, even if the value is an empty string. `[[ ... ]]` is **Bash syntax**, not POSIX `sh`. Newer Bash versions also have `[[ -v BASH_ENV ]]`. Do not print the raw value of `BASH_ENV` if internal paths are considered sensitive.

**Security:** `BASH_ENV` can make Bash execute code at startup. Never allow untrusted input to specify `BASH_ENV` for a privileged process.

## 20. Use Purposeful Log Insertion Instead of Global `xtrace`

When you **own the script source** and need to find the final assignment site, you can insert status logs of **source names** right after assignment points:

```bash
#!/usr/bin/env bash
DEMO_MODE=from_default
printf 'source=default set=yes\n' >&2

if [[ -v APP_CONFIG_MODE ]]; then
    DEMO_MODE=$APP_CONFIG_MODE
    printf 'source=APP_CONFIG_MODE set=yes\n' >&2
fi
```

In the example, only **source** is logged, not potentially sensitive values. In real investigations, logs should identify **execution branch, PID/trace ID, key, and precedence step**; use dummy data when testing.

`set -x`/`bash -x` can print **commands after expansion**, leaking passwords, tokens, or sensitive filenames. Therefore do not enable global tracing in production/CI to find a secret's source; instrument only safe points, or use a test environment with dummy config.

## 21. `PATH` Is an Example Easily Modified by Multiple Layers

`PATH` can be:

- Set by the login/shell system.
- Appended to by system profile files.
- Overridden by user startup files.
- Prepended to by a virtual environment, SDK manager, or IDE terminal.
- Trimmed/replaced by a CI wrapper.
- Set per-child via `PATH=/tmp/tool/bin command`.

Because `PATH` affects **which program runs**, diagnosis must check both its **value and lookup result**.

In Bash, run test lookups:

```bash
type -a python3
command -v python3
```

In PowerShell:

```powershell
Get-Command python -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source
```

Do not print full `PATH` to public logs if paths contain internal data. If comparison is needed, log **entry count, relative position of permitted directories**, or an HMAC checksum per policy—never treat path hashes as automatically public data.

## 22. `PATH` Changes and Shell Command Hash/Cache

Some shells, including Bash, remember the paths of located executables. In Bash:

```bash
hash
type -a python3
```

`hash` (without arguments) lists cached commands. `hash -r` clears the lookup cache in the current shell, yet it **mutates shell state**—use it only when intentionally testing/remediating after identifying the root cause.

Beyond shell caching, an application or IDE can **hold onto an executable path from startup**. Changing `PATH` afterward does not automatically update mappings in existing processes.

Do not conclude PATH hijacking simply because `type -a` shows multiple results. You must know **which tool was actually chosen when the job ran**, and write permissions on each directory in the lookup chain.

## 23. Checking Where the App Reads Config Files Based on CWD

Many tools read `.env`, `config.yaml`, or `settings.json` from the **working directory** or walk up parent directories.

In Bash:

```bash
pwd -P
printf 'PWD variable set: %s\n' "${PWD+yes}"
```

In PowerShell:

```powershell
(Get-Location).ProviderPath
```

**Note:** the `PWD` variable may not equal a filesystem check after directories or symlinks change; `pwd -P` provides the physical path per shell semantics, yet does not prove a config was loaded.

A `./config.json` in terminal A and `./config.json` in IDE B can be **two different files**, despite having the same name. Determine the absolute path the application actually opened, not just the filename in the command.

## 24. Prefer the Application's Own Config-Provenance API When Available

If a tool provides a command explaining configuration provenance, prefer it. For example, Git:

```bash
# Query only a non-sensitive key; it may not be set.
git config --show-origin --show-scope --get core.autocrlf
```

Output can indicate the **scope** and file/source Git uses for that key. When multiple values exist, `--get-all` or appropriate options show candidate values; not every `git config` option is supported on older versions.

**Do not run `git config --list --show-origin` into public logs** if repository/user configs contain credentials or internal details. Git also has environment and command-line overrides; a single file source line does not prove the full decision in every invocation.

General principle: tools with `explain`, `config get --origin`, `show effective config`, or filtered debug modes outperform grepping hundreds of files. Still, use only **commands and options supported by that version's documentation**.

## 25. PowerShell: Environment Differs from PowerShell Variables

In PowerShell:

```powershell
$DemoMode = 'powershell-variable'
$env:DEMO_MODE = 'process-environment'

Write-Output ("PS variable: {0}" -f $DemoMode)
Write-Output ("Environment: {0}" -f $env:DEMO_MODE)
```

`$DemoMode` is a PowerShell variable following PowerShell scope rules; `$env:DEMO_MODE` is an environment entry of the **PowerShell process**, inheritable by native children.

Do not assume `$DemoMode='x'` automatically creates environment key `DEMO_MODE`. Conversely, an environment variable does not automatically create a PowerShell variable of the same name.

When diagnosing a **native CLI**, prioritize checking the environment the native process actually receives; when diagnosing a **PowerShell function/script**, also inspect PowerShell variable scopes, parameters, and preference variables.

## 26. PowerShell Scopes: `local`, `script`, `global`, and `private`

PowerShell has a scope system; a variable can share the same name across multiple scopes:

```powershell
$script:DemoMode = 'script-level'

function Show-DemoMode {
    $local:DemoMode = 'function-local'
    Write-Output ("inside={0}" -f $DemoMode)
}

Show-DemoMode
Write-Output ("outside={0}" -f $script:DemoMode)
```

This is a **scope example inside a test script**; creating `$global:DemoMode` in a shared session just to debug is not recommended.

Modifiers such as `$script:Name`, `$global:Name`, `$local:Name`, and `$private:Name` have distinct semantics. A function can resolve a value from a parent scope or have a local variable shadow it.

For a non-sensitive key:

```powershell
Get-Variable -Name DemoMode -ErrorAction SilentlyContinue |
    Select-Object Name, Visibility
```

**Note:** a `PSVariable` object does not have a `Scope` property directly representing where it was declared. In real investigations, pass `-Scope Local/Script/Global` **explicitly** to `Get-Variable` to know which scope is queried; do not trust an unqualified view to prove original scope.

## 27. PowerShell: Tracing Variables by Scope with Read-Only Commands

Example for a dummy variable in a test script:

```powershell
Get-Variable -Name DemoMode -Scope Local  -ErrorAction SilentlyContinue
Get-Variable -Name DemoMode -Scope Script -ErrorAction SilentlyContinue
Get-Variable -Name DemoMode -Scope Global -ErrorAction SilentlyContinue
```

In the current PowerShell session, results can vary depending on **which scope the command is invoked from**. Called inside a function, `Local` is the function scope; at the top level of a script file, `Script` has its own meaning.

**Do not log the `Value` field of sensitive variables.** For secret diagnostics, report only `present=true` and the scope checked, or use APIs reading non-value attributes.

PowerShell modules have their own **module session state**; a variable inside a module is not necessarily accessible with the same scope query from a caller. When an error occurs inside a module, inspect the module implementation and exported command parameters, not just global variables.

## 28. PowerShell Profiles Have Multiple Paths and Scopes

PowerShell supports profiles for combinations of **All Users/Current User** and **All Hosts/Current Host**. In PowerShell:

```powershell
$PROFILE | Format-List *

$PROFILE.CurrentUserAllHosts
$PROFILE.CurrentUserCurrentHost
$PROFILE.AllUsersAllHosts
$PROFILE.AllUsersCurrentHost
```

Not every session has a profile file; paths vary across Windows PowerShell vs PowerShell 7+, hosts, and operating systems.

Crucially, `pwsh -NoProfile` or `powershell.exe -NoProfile` can **skip profile loading**, so values set in profiles will be absent. An IDE integrated terminal may use a different host/profile than a standalone PowerShell console.

**Do not source every profile just to "make the variable appear"**: profiles can run code, alter `PATH`, or have side effects. Identify the **host, edition, and launch mode** responsible.

## 29. PowerShell: Setting a Variable for a Child Does Not Alter the Parent Process

A safe example using modern PowerShell (when `pwsh` is available):

```powershell
$env:DEMO_MODE = 'parent'

# Illustrative only for newly launched child:
# & 'C:\Program Files\PowerShell\7\pwsh.exe' -NoProfile -Command '$env:DEMO_MODE'

Write-Output ("parent={0}" -f $env:DEMO_MODE)
```

For child environments, inheritance happens **at process creation**. A new child can read the snapshot, yet if the parent modifies the variable later, a live child does not auto-sync.

To pass a specific environment set in .NET programs, you can use `System.Diagnostics.ProcessStartInfo.Environment` on supported runtimes. **Do not place secrets in PowerShell `-Command` strings** just to pass them to a child; pick variables/IPC/secret channels with clear policies.

If you need to change an environment variable **only for one task block in the current session**, save the prior value and restore it in `try/finally`, especially when commands might fail/timeout. Avoid altering `PATH` or shared variables in concurrent multi-task environments without isolation.

## 30. Windows: `Process`, `User`, and `Machine` Environments Are Three Distinct Sources

Windows exposes environment targets via .NET APIs:

| Target | Meaning |
| --- | --- |
| `Process` | Value present in the current process |
| `User` | Persistent user environment configuration per Windows mechanism |
| `Machine` | Persistent machine-level environment configuration per Windows mechanism |

In Windows PowerShell:

```powershell
$key = 'DEMO_MODE'
foreach ($scope in @('Process','User','Machine')) {
    $value = [Environment]::GetEnvironmentVariable($key, $scope)
    [pscustomobject]@{
        Scope = $scope
        Present = $null -ne $value
    }
}
```

Prints **presence** only; does not log raw values. This snippet does not modify the registry or machine variables.

**`Process` is not an automatically merged live view of `User`/`Machine`** on every read. A process's environment is constructed when the launcher starts it and may have been altered by parent, script, or application.

When both `User` and `Machine` define a key, check how Windows/the launcher **builds the environment block** per version/context, rather than guessing "`User` always beats `Machine`" for every variable (notably, `Path` uses merging behavior).

## 31. Windows Settings Changed, Yet an Old Terminal Still Uses the Old Value

**Scenario:** an administrator updates User/Machine environment via Settings or management tools, yet a previously opened IDE does not update `PATH`.

Common cause: the IDE/terminal already holds its **own environment block** from startup. A new process launched by the IDE can **inherit the old IDE's environment**, rather than re-reading all user/machine settings.

**How to check:**

1. Read `Process` environment inside the IDE's terminal.
2. Read `User/Machine` targets solely to confirm persistent config.
3. Compare **presence/path of a permitted entry**, without dumping secrets.
4. Launch a fresh process/shell from the appropriate launcher, if needed.
5. Restart the IDE only as required after saving work; do not use a system reboot as a default first step.

Changing a variable via an API in session A **does not guarantee** running application B sees the change immediately.

## 32. CMD: `set` Is the Current Environment, Not Persistence

In CMD:

```bat
set "DEMO_MODE=cmd-session"
echo DEMO_MODE was set
```

`set "NAME=value"` modifies the environment of the **running CMD session**, without editing persistent User/Machine variables.

`setlocal` scopes environment changes inside a batch script:

```bat
@echo off
set "DEMO_MODE=outside"
setlocal
set "DEMO_MODE=inside"
echo Value is configured inside local scope
endlocal
echo Value is configured after local scope
```

In secret-free test environments, you can print the exact variable to observe `outside` vs `inside`. In production logs, it is safer to log only **scope/source** rather than raw values.

Do not confuse `setx` with `set`: `setx` modifies persistent variables for **subsequently spawned processes**, not the running CMD's environment; it also has string-length/handling limits and should never be used to overwrite `PATH` just to test.

## 33. Reading a Config File Does Not Prove the App Is Using That File

Suppose a project contains:

```text
./config.json
./.env
~/.config/myapp/config.json
/etc/myapp/config.json
```

You open `./config.json` and see `mode=testing`, yet the app still runs in `production`. Possibilities:

- The app runs with a **different CWD**, so `./config.json` is another file.
- CLI flag `--config` specified another file.
- The app loads user/system configs in a different order.
- The `.env` file **is not actually auto-loaded** by the tool (not every shell or OS auto-loads `.env`).
- Config was loaded earlier and **cached in memory**.
- A runtime/remote config override occurred after startup.

If the tool offers `--show-config-source`, `--print-effective-config`, or an equivalent option, use it per **actual documentation** and avoid printing secrets. If not, instrument **opened file path, load time, and source field** in code you own.

Do not `cat` real configs containing credentials and paste the full output into public tickets.

## 34. `.env` Is a Tool Format/Convention, Not an Automatic OS Feature

A file:

```dotenv
DEMO_MODE=testing
DEMO_REGION=lab
```

does not automatically affect every process just because it is named `.env`. There must be a **launcher, shell script, dotenv library, or framework** actively reading it.

Furthermore, library parsers differ on:

- Quoting, escaping, comments, and newlines.
- `$VAR` or `${VAR}` expansion.
- Whether to override an existing environment key.
- How same-named files across multiple directories are chosen.
- Empty/unset rules and encoding.

**Never unconditionally `source .env`**: the shell executes file contents as code. When the file is untrusted or uses non-shell formatting, that is both semantically wrong and a security risk.

A dotenv library with `override=False` preserves the existing environment; another library or flag can overwrite values. Read the contract of the **exact library version** in use and document the behavior.

## 35. Python: Example Resolver Recording Provenance per Override

A small pattern illustrating **application-defined precedence**: default -> config dictionary -> environment -> CLI. It reads no system files automatically:

```python
import argparse
import os

DEFAULT = "production"
allowed = {"production", "staging", "testing"}

parser = argparse.ArgumentParser()
parser.add_argument("--mode", choices=sorted(allowed), default=None)
args = parser.parse_args()

config = {"mode": "staging"}  # Validated dummy data.
mode, source = DEFAULT, "default"

if "mode" in config:
    candidate = config["mode"]
    if candidate not in allowed:
        raise ValueError("Invalid mode in config")
    mode, source = candidate, "config_dictionary"

if "DEMO_MODE" in os.environ:
    candidate = os.environ["DEMO_MODE"]
    if candidate not in allowed:
        raise ValueError("Invalid DEMO_MODE in environment")
    mode, source = candidate, "environment"

if args.mode is not None:
    mode, source = args.mode, "command_line"

print({"effective_mode": mode, "source": source})
```

This is an **illustrative precedence design**, not the order of every Python app. If run as `DEMO_MODE=testing python demo.py --mode staging` in an environment supporting that shell syntax, CLI wins because the code evaluates the CLI branch last.

Log only `source` for sensitive keys; `effective_mode` in the example belongs to a safe dummy enum, whereas for tokens/passwords **never print the effective value**.

## 36. Check Type Conversion and Fallbacks Before Concluding the Wrong Source

Scenario:

```dotenv
RETRY_COUNT=0
DEBUG=false
```

Environment variables are **strings**; if the application uses:

```python
# Wrong example:
# debug = bool(os.environ.get("DEBUG"))
```

then `bool("false")` evaluates to `True`. The symptom looks like an override, yet the real bug is the **value parser**.

A clear parser:

```python
raw = os.environ.get("DEBUG", "false").strip().lower()
if raw not in {"true", "false"}:
    raise ValueError("DEBUG must be true or false")
debug = raw == "true"
```

For integers, check negative numbers, bounds, and parse errors. For paths, check OS path semantics. An application may silently fall back to a default when config is invalid; log the **validation error code + source**, never raw secrets or sensitive input.

## 37. `systemd` Services: Unit and Service Manager Are a Separate Config Source

On Linux with `systemd`, a service process can receive environment from:

- `Environment=` in the unit.
- `EnvironmentFile=` per `systemd` contract.
- Supported manager/default environment mechanisms.
- Drop-in overrides.
- A wrapper or the executable itself at launch.

**Do not assume an interactive terminal's environment is passed into a system service.** A service can run under a different user, different CWD, and never load `~/.bashrc`.

Common read-only queries on systems you administer:

```bash
# Only when authorized to read the unit and knowing the exact service name:
# systemctl cat myapp.service
# systemctl show myapp.service -p User -p WorkingDirectory
```

**Caution:** `systemctl cat` or `systemctl show ... -p Environment` can print secrets if the unit configuration contains credentials. Select only log-safe properties and do not copy raw units containing secrets to wide-access channels.

After modifying a unit/drop-in, the service may require a manager reload and restart to pick up changes per operational instructions; **that operation can disrupt service**, so never do it as a first diagnostic step in production.

## 38. `cron`: A Job Is Not an Open Terminal Session

A cron job runs with an environment provided by the scheduler; it **does not by default load interactive Bash startup files**.

Illustrative crontab example:

```text
SHELL=/bin/sh
PATH=/usr/bin:/bin
0 2 * * * /opt/approved/bin/job
```

Cron's `PATH`, `SHELL`, CWD, timezone, and environment can differ from a terminal. Crontab may define its own variables or commands may have inline assignments.

When investigating, inspect the **exact crontab owning the job**, user, scheduler, executable path, supplied environment variables, and safe logs. Avoid repeatedly editing crontab before reproducing the error in a minimal environment.

For critical scripts, specify executable/config paths explicitly and do not rely on a user's `~/.bashrc`.

## 39. SSH: Remote Commands and Interactive Logins Can Differ

An interactive SSH session and an invocation like:

```bash
# Illustrative syntax only, do not connect to unauthorized hosts:
# ssh approved-host 'command -v python3'
```

can create different shell contexts. `ssh host command` is normally a non-interactive remote command with its own command-string handling rules; it does not necessarily read the same startup files as a login terminal opened via SSH.

**Important boundaries:**

- The **local** shell can parse/expand before sending the command string.
- The SSH server picks the account/shell/remote execution context.
- The **remote** shell can parse the command string a second time.
- Environment forwarding (e.g., `SendEnv`/`AcceptEnv`) depends on both client and server policies.

Do not interpolate raw input into SSH remote command strings. When parameterization is needed, use protocols with separate arguments/transfers or managed remote scripts, checking quoting on both sides.

## 40. `sudo`, `su`, and Identity Switching Can Reset Environment

A command run via `sudo` or `su` can have a different environment than its parent:

```bash
# Illustrative only; do not run with elevated privileges just to debug:
# sudo /opt/approved/bin/tool
# sudo -i
# su - username
```

`sudo` enforces policies such as `env_reset`, `secure_path`, or environment allowlists depending on config. `su -` creates a login environment different from plain `su`.

Thus if `PATH` or a variable disappears under `sudo`, do not immediately edit the current user's `~/.bashrc`: inspect the **identity-switching command's policy**, target user, and loaded profiles.

**Security:** `sudo -E` or preserving the entire environment is not recommended as a default fix. Keeping untrusted `PATH`/plugin/loader variables across a privilege boundary creates serious risk. Pass only truly required variables per policy.

## 41. IDE: Integrated Terminal and Run Button Can Have Different Sources

Inside an IDE, at least two workflows can run:

```text
IDE process
    +-- Integrated terminal -> interactive shell -> manual command
    +-- Run/Debug launcher -> native process or debug adapter -> application
```

The integrated terminal may load `~/.bashrc` or a PowerShell profile; the Run configuration may pass environment directly to the process **without going through an interactive shell**. IDEs also have project settings such as executable path, virtual environment, working directory, runtime arguments, and separate `.env` files.

**Scenario:** the IDE terminal runs `python3 -V` with the right version, yet the Run button uses a different interpreter. Check:

1. Executable path selected by the Run configuration.
2. Debuggee's CWD.
3. Environment variables in the Run configuration.
4. Project interpreter/SDK/venv.
5. When the IDE was opened relative to User/Machine environment changes.
6. Terminal profile vs Run/Debug launcher.

Do not change machine-wide `PATH` when the error lies solely in one project's Run configuration.

## 42. CI: Repository Variables, Secrets, and Per-Step Overrides

A CI runner can assemble configuration from:

- Organization/project/repository variables.
- Job/workflow-level variables.
- Step-level environment.
- Secret stores and credential injection.
- Config files in the repository.
- Container image or runner default environment.
- CLI flags in scripts calling tools.

**Override order depends on the CI system, runner, and how the job is written.** A step-level variable can override job-level, yet reserved names or protected variables are handled specially. Never take one provider's rules and assume the same in another CI.

When investigating, compare **scopes and sources configured in CI UI/YAML you are allowed to read**, without printing all variables to build logs. If a key is a secret, check whether the step **was granted the key**, without printing its raw value.

For workflows from untrusted pull requests, keep **secret scope and runner permissions** minimal; never add a debug job printing the environment "to see everything."

## 43. Docker/Containers: Image `ENV`, Runtime `ENV`, and App Config

A container can receive configuration from Dockerfile `ENV`, runtime flags/settings like `-e` or `--env-file`, Compose service environment, orchestration layers, and app config.

```text
Docker image defaults (ENV)
       + runtime/Compose/Kubernetes environment injection
       + entrypoint/wrapper shell assignments
       + application config + command-line flags
       -> effective value according to the app
```

Items to check:

- Which container image/tag/digest is actually running?
- Was the environment injected **at container creation**, or does the app fetch dynamic remote config?
- Does the entrypoint script alter variables or `PATH`?
- Are multiple containers/pods running different configuration versions?
- Does the config live in the image, service definition, or secret manager?

Do not assume editing `Dockerfile ENV` changes variables in an **already-running container**; build/deploy per procedure. Nor should you assume every orchestration layer shares the same precedence, since the app can still override via CLI.

**Security:** inspection commands like `docker inspect` can display environments containing secrets. Do not paste raw outputs into tickets, chat, or public logs.

## 44. WSL: Windows Environment Does Not Auto-Sync with Linux Environment

On Windows you can set `DEMO_MODE=windows`; inside a WSL distro's Bash you have `DEMO_MODE=linux`. These are **two process contexts** and two sets of startup/config files.

WSL has mechanisms like `WSLENV` to intentionally pass selected variables across the Windows–Linux boundary, with path-conversion rules per flags. However:

- Not every Windows user/machine variable automatically crosses into every WSL process.
- Changing environment in current PowerShell does not update an already-running Bash process.
- WSL Bash startup files are not PowerShell profiles.
- Linux `PATH` can include converted Windows directories if interop configuration permits.
- Windows IDE Run and WSL shell can select two different interpreters.

To test, use a **dummy variable** in the Windows -> WSL or WSL -> Windows direction via documented WSL mechanisms. Never use a real API token to test forwarding.

**Do not edit `/etc/wsl.conf` or `.wslconfig` carelessly**; those changes can affect the entire distro/instance and require a restart to take effect.

## 45. Network Configuration: Editing Local Files May Not Suffice

Many applications read configuration from APIs, service discovery, feature-flag services, or secret managers. A key may flow:

```text
local default -> env -> remote config -> in-memory cache
```

and the cache has a TTL, watch channel, or manual refresh. If an operator changed a remote value, **all replicas do not necessarily update simultaneously**.

Trace:

1. Authorized endpoint/service and account queried.
2. Key/namespace/environment/version (non-sensitive metadata).
3. Last fetch/refresh timestamp.
4. Cache TTL or reload trigger event.
5. Which replica/process is using which snapshot.
6. Fallback if the network fails.

Do not expose secret contents when inspecting source. If values are managed by a rollout mechanism, also check **user cohort/region/feature-flag targeting** before concluding a process overrode it incorrectly.

## 46. Values Can Change via Application Logic, Not Only Startup

Suppose an application uses:

```text
if request.is_admin:
    timeout = 60
else:
    timeout = 10
```

No file sets `TIMEOUT` in the environment, yet the **effective timeout** changes per request. This is a **runtime override**.

Other sources:

- API setters called after startup.
- Feature flags evaluated per tenant/user.
- Retry policies adjusting timeout while budget remains.
- Temporary per-request options.
- A library/SDK reading the environment and freezing a config object at import time.
- Live reload swapping config objects when a file changes.

When comparing, record **request/job ID, timestamp, config version, and process instance**. Do not just search shell files for `TIMEOUT=` and ignore compiled logic.

## 47. Recording Provenance Safely: Prioritize Source and Status Codes

A structured diagnostic event:

```json
{
  "event": "config_resolved",
  "key": "APP_MODE",
  "source": "command_line",
  "scope": "process_startup",
  "config_version": "demo-v3",
  "value_logged": false,
  "fallback_used": false
}
```

Fields such as **source, scope, has_value, accepted, fallback_used, and config_version** are usually enough to investigate without logging raw secrets.

For sensitive keys, do not log an unsalted `hash(value)` and assume it is anonymized: guessable values can be dictionary-attacked, and a stable digest becomes a tracking identifier. If you need to detect whether a secret changed, use a **security-approved solution** with HMAC/rotation, clear scope, and retention.

When an app lacks provenance tracking, design a **single centralized resolver function** so individual modules do not read config by different rules and obscure the source.

## 48. Layer-by-Layer "Where Did This Value Come From?" Matrix

| Layer to Check | Appropriate Observation | Do Not Jump to Conclusions |
| --- | --- | --- |
| Current shell | Shell/export variables, scope, startup mode | Child already has the same snapshot |
| Child environment | Child API/process instrumentation | App definitely uses that key |
| PowerShell variables | `Get-Variable -Scope` | Native command reads PS variable |
| Windows User/Machine | `GetEnvironmentVariable` per target | Live terminal already received changes |
| App config files | File path actually loaded | Existing file is the effective file |
| CLI flags | Received argument vector | Flag always beats every source |
| systemd/cron/SSH | Unit/job/server launcher context | Equivalent to interactive session |
| IDE/CI | Run config, step scope, runner image | Equivalent to personal terminal |
| Docker/WSL | Image/runtime/distro/interop config | Host and container/distro stay in sync |
| Remote config | Version, fetch/cache metadata | Every replica has refreshed |

This is an **investigation map**, not a mandatory checklist of files to read. Work outward from the failing process toward **likely loaded sources**; that is faster than scanning the entire system.

## 49. Case Study: `PATH` Right in Terminal, Wrong in `cron`

**Symptom:** developer runs `python3 script.py` successfully; cron job reports `python3` not found or uses a different interpreter.

**Hypotheses to test:**

- Cron uses `SHELL=/bin/sh`, a short `PATH`, and does not load `~/.bashrc`.
- Interactive terminal activated a virtualenv or prepended an SDK folder to PATH.
- Cron job runs with a different CWD/user; relative config paths may change.

**Workflow:**

1. Inspect the crontab configured for the **exact user and job**.
2. Log **tool path/version** safely from an authorized test job, without printing the full environment.
3. Compare `command -v python3` in the interactive shell against the cron context using a mock job.
4. Set an **explicit absolute executable path** and deliberate CWD in the cron job.
5. Do not use `source ~/.bashrc` as a default patch; profiles can contain interactive prompts or side effects.

A valuable conclusion states clearly: **which source set PATH and which process received it**, not merely "cron is missing a variable."

## 50. Case Study: Edited `~/.bashrc`, Yet SSH Remote Command Unchanged

**Symptom:** commands run during interactive SSH into the server use `APP_MODE=staging`, yet `ssh host 'myapp --status'` still uses `production`.

**Possible causes:** the two invocations create different shell contexts; remote commands can be non-interactive with a different startup path. Or SSH environment forwarding excludes the key, or an `myapp` wrapper overrides the value.

**Method:**

1. Record the remote shell/command launcher name and mode, without relying on prompts.
2. Inspect startup files for the **exact mode**.
3. Confirm the key exists in the remote child when authorized, without passing test secrets.
4. Check `myapp` flags and config resolver.
5. Supply official environment/config to the remote job, avoiding reliance on interactive user profiles.

Never interpolate user input into `ssh host "..."` for debugging: remote command text gets parsed again and can lead to injection.

## 51. Case Study: Windows Settings Updated, Yet IDE Still Picks Old SDK

**Symptom:** user updates Windows User `Path`, opens a new PowerShell and sees the new tool version, while the integrated IDE still uses the old version.

**Trace path:**

```text
Windows User/Machine environment
       |
       +-- New terminal process -> new environment
       |
       +-- IDE opened earlier -> old environment snapshot
                +-- Integrated terminal / Run process
```

**Remediation:** check IDE process start time, terminal profile, Run configuration, and actual tool path; then start a fresh process from the proper launcher. If restarting the IDE is needed, save work and follow policy.

**Do not edit the registry or append duplicate Machine `Path` entries** when the cause is only an old process; adding duplicates makes lookup results harder to predict.

## 52. Case Study: PowerShell Profile Overrides an Environment Key

**Symptom:** `DEMO_MODE` appears properly in Windows User environment, yet after opening PowerShell it becomes a different value.

**Sources to inspect:** one or more `$PROFILE.*` files, scripts imported by profiles, PowerShell modules, or code in the terminal host. Comparing a **new PowerShell process with `-NoProfile`** against a normal process (on an authorized test machine) helps narrow it down.

If `-NoProfile` preserves the User environment value while the profiled session changes it, there is evidence the **startup/profile chain** warrants further inspection. Still, a difference **does not pinpoint which line** overrode it; inspect actually sourced files, scopes, and process launches.

Do not edit all PowerShell profiles or wipe config before knowing the exact file and exact host. Do not print raw profile contents that may contain secrets.

## 53. Case Study: Updated `ENV` in Dockerfile, Yet Value Unchanged in Container

**Symptom:** Dockerfile source was updated to `ENV DEMO_MODE=testing`, yet the app inside the container still runs `production`.

**Independent possibilities:**

- New image was not built/deployed; old container is still running.
- Runner/deployment still references an old image tag/digest.
- Runtime/Compose/orchestrator overrides `DEMO_MODE`.
- Entrypoint script rewrites the value.
- App CLI flag or remote config beats environment.
- App process cached configuration from an earlier startup.

**How to investigate:** verify **image digest/version, container creation time, runtime env provenance, entrypoint, and application resolver**. Do not dump full `docker inspect` if the environment holds secrets.

Each case requires a different fix: rebuild/redeploy, fix runtime source, fix code precedence, or trigger a reload. **Do not mass-restart containers** as a casual test if it disrupts service.

## 54. Case Study: `DEBUG=false` Turns On Debug Logging

**Symptom:** env and config both say `DEBUG=false`, yet the app emits verbose debug logs.

**There may be no override at all.** If code runs `bool(os.environ["DEBUG"])`, the string `"false"` has truth value `True`.

**Investigate:** check **what data type** the value was parsed into, when defaults apply, whether the variable is empty/unset, and whether invalid input falls back.

**Fix:** parse booleans via an explicit enum (e.g., only `true`/`false`), fail on unrecognized input, and log source/validation status instead of raw payload. Do not edit `.bashrc` or CI env before checking the parsing code.

## 55. Case Study: Git Config Reports Differently Between Two Repositories

**Symptom:** the same user runs Git in projects A and B, yet effective `core.autocrlf`/`core.editor` differs.

**Explanation:** Git has multiple config layers; local repo, global, system, command-line, and include/conditional include mechanisms can all interact. A `.git/config` inside a repository can differ, and CWD determines **which repo** is evaluated.

**Diagnosis with a harmless key only:**

```bash
git config --show-origin --show-scope --get-all core.autocrlf
```

If the key is absent, the command may exit nonzero; that means **config is unset**, not necessarily a broken Git. Verify your Git version supports the flags.

Never run `git config --list` and post the whole output to public forums; some keys can contain URLs or credentials. Identify the exact **scope/source of the specific key**.

## 56. Case Study: Same Key in Shell and Application Object, Yet App Uses Old Value

**Symptom:** Bash changed `APP_MODE=testing` and the application can read that variable, yet the app continues operating under `staging`.

**Possible timeline:**

```text
T0: APP_MODE=staging in parent environment
T1: app process is created and loads APP_MODE into config object
T2: parent shell assigns APP_MODE=testing
T3: app process keeps using cached config = staging
```

The app is not "ignoring" the new assignment. The parent **cannot alter the environment snapshot and object cache of a running process** by setting a variable in the shell.

**Remediation:** check supported app mechanisms (config reload, controlled restart, API update, or per-request override). If no reload exists, a **new process must be started** with the right environment, per availability policy. Do not edit file values before confirming whether the app reads that file.

## 57. Symptom-Based Diagnostic Decision Tree

```mermaid
flowchart TD
    A["Effective value is wrong"] --> B{"Right process, user, cwd, executable?"}
    B -->|No| C["Re-identify target and launcher"]
    B -->|Yes| D{"Does app report config source?"}
    D -->|Yes| E["Read source/precedence for exact key"]
    D -->|No| F["Isolate file/env/CLI/runtime sources"]
    E --> G{"Right source yet wrong value?"}
    F --> G
    G -->|Yes| H["Check parsing, type, empty/unset, validation"]
    G -->|No| I["Check override order and startup chain"]
    H --> J{"Process created before change?"}
    I --> J
    J -->|Yes| K["Check cache/reload or controlled restart"]
    J -->|No| L["Fix right owning source, test in same context"]
    K --> M["Verify effective value/source"]
    L --> M
```

This is an **investigation diagram**, not an automated script. Decisions rely on evidence; an app can combine multiple sources—for instance, a config file selecting the endpoint while a runtime API adjusts per-request timeouts.

Following this sequence avoids disruptive actions like restarting services, editing the registry, changing permissions, or modifying runner secrets without evidence linking them to the issue.

## 58. Checklist for Pinpointing the Configuration Source That Set/Overrode a Value

1. **Symptom:** which key and which behavior show the effective value is wrong?
2. **Process:** which PID/job ID is actually failing?
3. **OS/runtime:** Windows, Linux, WSL, container, Bash, Zsh, PowerShell, or CMD?
4. **Identity:** what is the process's user/UID/token?
5. **Executable:** which tool/interpreter path and version?
6. **Launcher:** terminal, SSH, IDE Run, cron, systemd, CI, or API call?
7. **CWD:** what is the absolute working directory; does it affect relative config paths?
8. **Timeline:** did the process start before the configuration change?
9. **Key semantics:** unset, empty, invalid, default, or explicit value?
10. **Precedence:** which app version defines defaults/config/env/CLI/runtime order?
11. **Environment:** was the key set in parent or child, with `export`/forwarding?
12. **Shell scope:** do global/local/script/module scopes shadow each other?
13. **Startup mode:** login/interactive/noninteractive—which profile files were actually read?
14. **Source chain:** which startup file sources/imports another file?
15. **One-shot override:** is there a `VAR=value command`, `env VAR=value`, or launcher injection?
16. **PATH lookup:** are there venvs, SDK managers, symlinks, hash/cache, or duplicate tools?
17. **Windows scope:** are Process/User/Machine distinguished; has the IDE/service restarted?
18. **Config file:** is the right file loaded, not just the file open in your editor?
19. **Dotenv:** does the library actually read the file, and does it override process env?
20. **Parser:** are boolean/number/path types, validation errors, and fallbacks clear?
21. **Services:** do systemd/cron/SSH/sudo have environment policies differing from interactive shells?
22. **CI/container:** which runner/image/job/step/entrypoint sets the key?
23. **Remote config:** were cache TTL, version, namespace/region, and refresh checked?
24. **Security:** were any secrets printed via env dumps, xtrace, transcripts, or inspection commands?
25. **Evidence:** do you have verified source, time, scope, and permitted status logs?
26. **Minimal change:** did you modify only the single owning source rather than many files at once?
27. **Regression:** was it tested in the real target context including unset/empty/invalid values?
28. **Rollback:** is there a way to revert config if the edit breaks something?

A sound diagnostic conclusion takes the form: **"In process P at time T, key K was taken from source S, after which rule R overrode/normalized it to effective value V (or value source withheld if sensitive)."**

Do not conclude "the machine cached it" or "wrong profile" just because a restart made the symptom disappear. Identify the **mechanism** so the error does not recur in CI and production.

## 59. Practice Exercises

All exercises use **dummy variables, dummy files, and test processes you own**. On real servers/CI, never print entire environments, sensitive config files, tokens, or process arguments. If an environment lacks PowerShell/WSL/systemd/Docker, describe expected outcomes and test plans instead of installing or altering services.

**Exercise 1 — Source and effective value.** An app has default `production`, config file `staging`, env `testing`, and CLI `--mode production`. Explain why you cannot conclude which layer wins without knowing the application's precedence.

**Exercise 2 — Provenance record.** Design a record containing `key`, `source`, `scope`, `loaded_at`, `config_version`, and `value_logged=false`. Why add a non-sensitive process/job ID?

**Exercise 3 — Assignment history.** A shell sets `DEMO_MODE=alpha` and then `DEMO_MODE=beta`. Do current `printenv`/`echo` outputs prove `alpha` was never set? What evidence is needed?

**Exercise 4 — Parent/child.** Test `export DEMO_MODE=first` and then `env DEMO_MODE=second sh -c ...` with dummy variables. Explain why the parent still has `first`.

**Exercise 5 — Shell variable vs exported environment.** Set `DEMO_ONLY_SHELL=alpha`, try reading it from a child `sh -c` before and after `export DEMO_ONLY_SHELL`. How do the results differ?

**Exercise 6 — Bash local shadowing.** Write a function with `local DEMO_MODE=inside` while global is `outside`. Point out which source/scope is actually read inside and outside the function.

**Exercise 7 — Unset/empty.** Compare `${DEMO_MODE-default}` and `${DEMO_MODE:-default}` when the key is unset, empty, and non-empty. Why does this look like "override failed" even though it is not a startup bug?

**Exercise 8 — One-shot override.** Compare `DEMO_MODE=testing command`, `env DEMO_MODE=testing command`, and `export DEMO_MODE=testing` in Bash. Which scope is modified?

**Exercise 9 — `source` vs running child.** Create a test file that only sets `DEMO_MODE=from_file`; distinguish `. ./demo-config.sh` from `bash ./demo-config.sh`. Why must the file be a trusted code source?

**Exercise 10 — Bash startup matrix.** For `bash -c`, `bash -lc`, interactive non-login Bash, and login Bash, list the corresponding startup files or loading mechanisms on a test machine.

**Exercise 11 — Bash state.** Use `case $-` and `shopt -q login_shell` in Bash. Why can't the IDE terminal's result be applied directly to a cron job?

**Exercise 12 — Zsh.** Describe the different roles of `.zshenv`, `.zprofile`, and `.zshrc`. Why shouldn't you edit `.bashrc` if the command runs under Zsh?

**Exercise 13 — Source chain.** A profile sources `.bashrc`, which in turn sources `project-env.sh`. Draw the load chain and mark the last override point by execution order.

**Exercise 14 — `BASH_ENV`.** A non-interactive Bash script reads unexpected config even though `~/.bashrc` didn't change. Check for `BASH_ENV` without printing its value and explain the security risk.

**Exercise 15 — Safe diagnostics.** Write a logger that prints only `source=...` and `present=yes/no` after each resolver assignment point, without printing raw secrets. Why is `set -x` not the default approach?

**Exercise 16 — `PATH`.** Compare `command -v python3`, `type -a python3`, and output from a child running with a deliberately mocked `PATH`. Why can shell hash/cache cause differences?

**Exercise 17 — CWD.** Two jobs both open `./config.json`, yet one runs from `/srv/app` and the other from `/tmp`. How would you verify the **absolute config path actually opened**?

**Exercise 18 — Git config.** Use `git config --show-origin --show-scope --get-all core.autocrlf` in a test repo. Distinguish absent keys, multi-source keys, and effective values. Do not dump the full config.

**Exercise 19 — PowerShell variables.** In a test script, create `$DemoMode` and `$env:DEMO_MODE` with two different dummy values. Which variable will a native child see if no launcher overrides it further?

**Exercise 20 — PowerShell scopes.** Write a function where `$local:DemoMode` shadows `$script:DemoMode`. Inspect via `Get-Variable -Scope` in the appropriate context without printing sensitive info.

**Exercise 21 — PowerShell profiles.** List the fields `$PROFILE.CurrentUserAllHosts`, `CurrentUserCurrentHost`, `AllUsersAllHosts`, and `AllUsersCurrentHost`. Why can `-NoProfile` produce different results from a normal session?

**Exercise 22 — Windows Process/User/Machine.** With a dummy key, use `[Environment]::GetEnvironmentVariable` across all three targets to record **presence**. Why must you not infer that previously opened terminals update immediately?

**Exercise 23 — CMD.** In a test batch script, use `setlocal`, `set "DEMO_MODE=inside"`, and `endlocal`. Explain the difference between `set` and `setx` without writing real persistent variables.

**Exercise 24 — Dotenv.** A `.env` file has `DEMO_MODE=testing`, yet the app still reads `staging` from the environment. List the possibilities: file not loaded, wrong CWD, loader does not override, CLI or runtime wins.

**Exercise 25 — Parser.** The environment has `DEBUG=false`, yet logging stays on. Write a boolean parser allowing only `true`/`false` and erroring on other values.

**Exercise 26 — Resolver.** Extend the Python example (default -> config -> env -> CLI) to record provenance whenever a candidate is accepted. Test unset, empty, invalid, duplicate keys, and CLI overrides.

**Exercise 27 — systemd.** A service does not receive a variable placed in `~/.bashrc`. Make a read-only plan to inspect the unit, `Environment=`, `EnvironmentFile=`, drop-ins, user, CWD, and process version.

**Exercise 28 — cron.** A cron job finds a different `python` than the terminal. Outline a checklist for `SHELL`, `PATH`, CWD, user, interpreter path, and config, without invoking cron in an interactive shell as proof.

**Exercise 29 — SSH.** A command in interactive SSH receives `APP_MODE=testing`, yet `ssh host command` receives another value. Distinguish local/remote shells and `SendEnv`/`AcceptEnv`.

**Exercise 30 — sudo.** Why can `sudo` make `PATH` or variables disappear? Why is `sudo -E` a dangerous choice if variables contain untrusted runtime/loader paths?

**Exercise 31 — IDE.** A program launched from IDE Run picks a different Python than the integrated terminal. Build a plan checking interpreter path, Run config, CWD, environment, and process startup time.

**Exercise 32 — CI.** A key is set at repository, job, and step scopes. Determine the exact CI provider's precedence and design a report showing only source/scope, without logging secret values.

**Exercise 33 — Docker/WSL.** A new Docker image has `ENV DEMO_MODE=testing`, yet an old container still uses `production`; a WSL shell also has a different mode than PowerShell. Explain both types of process/environment boundaries.

**Exercise 34 — Remote/cache.** A feature-flag config changed, yet only one replica updated. Design a report containing config version, last refresh, cache TTL, instance ID, precedence, and `fallback_used`.

**Exercise 35 — Comprehensive investigation.** Design a diagnostic workflow for `APP_MODE` behaving unexpectedly: identify target PID, user, shell/executable, env presence, startup chain, actual config file opened, CLI flags, precedence, app parser, cache, time of change, and final source. Define at least five negative tests (unset, empty, invalid, override, old process), log provenance without leaking secrets, and modify only **one owning source** after obtaining evidence.

## 60. Key Takeaways

- **A value in a file or environment is not yet the effective value.** The application decides precedence, parsing, fallbacks, and caching.
- **Every process has its own environment/scope.** Assigning in a parent does not auto-update running children; changing variables in a child does not auto-update the parent.
- **Shell variables differ from environment variables.** In Bash, `export`, `local`, function scope, and `VAR=value command` determine how far an assignment reaches.
- **Unset differs from empty string:** `${VAR-default}` and `${VAR:-default}` have different semantics; a fallback can mask a config explicitly set to empty.
- **`source` alters the current shell, running a script as a child does not.** Source only trusted code/configs.
- **Startup files depend on login/interactive mode and shell.** `~/.bashrc` is not a universal mandatory source for cron, SSH remote commands, or `bash -c`; `BASH_ENV` can affect non-interactive Bash.
- **PowerShell variables/scopes differ from `Env:`.** `$PROFILE` has multiple paths, and `-NoProfile` alters the load path.
- **Windows `Process`/`User`/`Machine` differ.** Updating User/Machine environment does not update all live terminals/IDEs/services.
- **`PATH` and CWD change both the chosen executable and config file**, while lookup/cache/venv/IDE settings can cause sessions to yield different outcomes.
- **systemd, cron, sudo, SSH, IDE, CI, containers, and WSL** have their own launcher/configuration boundaries; never treat an interactive terminal as representative.
- **`.env` does not auto-load.** Frameworks/libraries govern file paths, parsers, override policies, and whether they affect the process environment or app config.
- **Runtime config can change after startup or be cached per process/replica.** Knowing the source requires config version, refresh time, and request/job context.
- **Never dump all environment variables or enable xtrace to hunt down a secret.** Log only source, scope, presence, validation result, and permitted event IDs.
- **Prefer the tool's own config-provenance API**, or instrument a centralized resolver; grepping files only builds a candidate list, not proof of the actual execution path.
- **Good diagnostics require the right target, right time, right override order, right evidence, and one minimal change.** Then re-test on the exact process/runner/service where the incident occurred.

Finding **the configuration source that set or overrode a value** is the process of reconstructing the data path from **where it was declared**, through **launchers and scopes**, to the **application's resolver** and **effective behavior**. When you state *which value, in which process, at which time, from which source, and under which winning rule*, you avoid editing the wrong profile, registry key, `PATH`, or CI secret, while building Bash/PowerShell workflows that are easy to diagnose, safe, and verifiable.
