# Distinguishing Current Environment from Persistent Configuration

## 1. Goal: Knowing Where and How Long a Change Takes Effect

You set an environment variable in the terminal:

```bash
export APP_MODE=development
```

A program launched from that terminal sees `APP_MODE=development`, yet after closing and reopening the terminal, the variable may be gone. If you add a line to a configuration file, a new shell session can pick up that value, while an already-running process keeps its old environment. These two behaviors do not contradict each other: **the currently running environment** and **configuration for future launches** are two different things.

This lesson belongs to the **Environment Variables** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. While mastering the shell, paths, quoting, I/O streams, pipelines, exit codes, `PATH` configuration, processes, and Bash/PowerShell scripts, distinguishing these two kinds of state helps make your automation safe, reproducible, and easy to diagnose.

After this lesson, you will be able to:

- Explain what a process's environment is, when a child process receives a copy, and why you cannot implicitly propagate changes backward into a parent process's environment.
- Distinguish **shell variables**, **current environment variables**, **shell startup configuration**, and **OS persistent environment settings**.
- Modify and inspect temporary variables in Bash or PowerShell while avoiding changes outside the practice scope.
- Choose the right persistent configuration location on Linux/macOS and Windows, accounting for shell type, login sessions, services, or background tasks.
- Troubleshoot common issues such as "new terminal does not see variable," "application still uses old `PATH`," and "script works interactively but fails in a service/CI."
- Recognize the security implications of storing paths, access keys, or secrets in environment variables and profile files.

## 2. Three-Layer Model: Current Values, Inherited Environment, and Source Configuration

An environment variable is a **name → value** pair existing in the environment of **a single process**. When creating a child process, the parent process typically passes the child an environment at initialization time; the child may receive a full copy, a modified copy, or an explicitly specified environment.

By contrast, a profile file or Windows User/Machine settings are **sources for initializing future state**. Writing to that configuration source does not automatically update in-memory values across all existing processes.

```mermaid
flowchart TD
    A["On-disk configuration / OS settings"] -->|"loaded during appropriate startup"| B["Parent shell or application"]
    B --> C["Environment existing in parent process"]
    C -->|"when creating child process"| D["Environment copy passed to child process"]
    D --> E["Child application uses or modifies its own environment"]
    E -. "changes do not flow back automatically" .-> C
    A -. "writing config does not auto-update" .-> C
    A -->|"new session reads appropriate config"| F["New session environment"]
```

A timeline example:

1. At 09:00, Terminal A starts with `APP_MODE=dev`.
2. At 09:05, the user saves a new setting `APP_MODE=test` in a configuration source.
3. Terminal A **normally still** keeps `dev` unless it reloads configuration or modifies the variable itself.
4. Terminal B, opened in a way that reads the new setting, can receive `test`.
5. A child process created from Terminal A at 09:10 can still receive `dev` if it inherits A's environment.

Thus, "saved persistently" does not mean "applied everywhere immediately"; similarly, "assigned in a terminal" does not mean "saved for future sessions."

## 3. Four Concepts Commonly Lumped Together as "Environment Variables"

| Concept | Actual scope | Persists after closing shell? | Example |
|---|---|---|---|
| **Ordinary shell variable** | State managed by a single shell | No | Bash `project='demo'`; PowerShell `$project = 'demo'` |
| **Current process environment variable** | Process environment, passable to child processes | No, if modified only in memory | Bash `export APP_MODE=test`; PowerShell `$env:APP_MODE='test'` |
| **Setting in a shell startup file** | Commands run by the shell when the right startup mode reads the file | Yes, on disk; effect depends on whether the file is read | `export ...` line in `~/.bashrc`; `$env:...` line in PowerShell profile |
| **OS or service persistent configuration** | Environment source for groups of processes/sessions per platform rules | Yes, until edited or deleted | Windows User environment; service or application environment config |

**Distinguish "saved persistently" from "applied system-wide."** A setting saved in a user-owned file may still only be read by one shell or one application. Likewise, Windows User configuration is not Machine configuration, and editing Machine settings usually requires appropriate privileges.

`PATH` is an important example: it is both a process environment variable and a setting that can be assembled from multiple sources when a session starts. The `PATH` value a process currently holds determines where it looks up programs at query time; updating a profile file does not automatically fix `PATH` for already-running processes.

## 4. Bash: Values That Exist Only in the Current Session

### 4.1. Regular Variables vs. Exported Variables

```bash
project='lesson-08'
export APP_MODE='practice'

printf 'Shell variable: %s\n' "$project"
printf 'Environment variable: %s\n' "$APP_MODE"
```

In Bash, `project` is merely an ordinary shell variable; `APP_MODE` is marked `export`, so Bash includes it in the environment passed to child programs under standard rules.

To observe the child process clearly:

```bash
project='lesson-08'
export APP_MODE='practice'

bash -c 'printf "Child sees APP_MODE=<%s>\n" "$APP_MODE"; printf "Child sees project=<%s>\n" "${project-<missing>}"'
```

Expectedly, the child Bash sees `APP_MODE=practice` but not `project`, unless that name was exported from another source. Specifying a single variable name to inspect is safer than printing the entire environment, because the environment may contain sensitive data.

You can check a specific environment variable:

```bash
printenv APP_MODE
```

`printenv` exists on many Unix systems, though it is not a Bash builtin. In Bash, you can view an exported variable with `declare -p APP_MODE` or the exported list with `export -p`; avoid putting the full list into public logs.

### 4.2. Temporary Assignment for One Call Without Persistently Altering the Parent Session

If you only want a single run to use a specific value:

```bash
APP_MODE=test bash -c 'printf "Child uses: %s\n" "$APP_MODE"'
```

In a normal external command invocation, an assignment placed directly before the command name puts that value into **the environment for that invocation**. It does not require adding a lingering `export APP_MODE=test` line in the parent shell.

To avoid affecting the current session while practicing, you can also use a subshell:

```bash
(
  export APP_MODE='isolated'
  printf 'Inside: %s\n' "$APP_MODE"
)
printf 'Outside: %s\n' "${APP_MODE-<unset>}"
```

If `APP_MODE` already existed in the parent shell, the final line prints **the old value**; if not, it prints `<unset>`. The subshell receives initial state, but its variable changes do not flow back to the parent shell.

### 4.3. Deleting or Changing a Variable in the Current Session

```bash
export LP_LESSON_MODE=demo
printf '%s\n' "$LP_LESSON_MODE"
unset LP_LESSON_MODE
```

`unset` removes the variable from the running Bash; child processes created **before deletion** retain their own environment copies. Another shell is not modified merely because you ran `unset` here.

## 5. Bash: Startup Configuration Is Read Only in the Appropriate Context

To have a variable set automatically in future sessions, place the assignment in a shell configuration file **actually read by the shell**. For Bash, which file is read depends on *login/non-login* and *interactive/non-interactive* modes.

| Common Bash mode | Startup files Bash typically reads | What to remember |
|---|---|---|
| Login shell | `/etc/profile`, then **the first readable file** among `~/.bash_profile`, `~/.bash_login`, `~/.profile` | Bash does not read all three user files by default |
| Interactive non-login shell | `~/.bashrc` | Many Linux terminals open this type of session |
| Non-interactive shell | Usually does not read `~/.bashrc` normally; uses `BASH_ENV` when applicable | Scripts do not necessarily see aliases/variables from interactive sessions |
| Bash with `--noprofile`/`--norc` | Skips the corresponding files | Useful for verifying profile dependencies |

This table describes common Bash behavior, while OS, terminal, SSH, or distribution configurations may add other initialization steps. Notably, a login shell may **explicitly source `~/.bashrc` from `~/.bash_profile`**, though that depends on the profile file's contents rather than being a mandatory rule on every machine.

### Example Persistent Setting in a User File

If you decide a **non-sensitive** value should be present in every interactive Bash that reads `~/.bashrc`, you can place the following line in that file after reviewing its contents:

```bash
# Example configuration line in ~/.bashrc:
export LP_LESSON_THEME='light'
```

This line represents **intended config file content**; seeing it in documentation does not change your system. Once saved in the right file, Bash sessions that read that file execute the command to set up the environment.

In an already-open session, you can explicitly reload an **inspected and trusted file**:

```bash
if [[ -r ~/.bashrc ]]; then
  source ~/.bashrc
fi
```

`source` executes the file's contents **in the current shell**, so it can alter variables, the working directory, aliases, functions, or options. It does not automatically alter the environments of other already-running applications. Also, if a profile appends to `PATH` via unchecked concatenation, running `source` multiple times can create duplicate `PATH` entries.

### When Should You Avoid Relying on `~/.bashrc`?

If an application is started by a service manager, cron, container, or CI runner, it might not open an interactive Bash and therefore will not read `~/.bashrc`. In those cases, configure the environment using **the service/task's own mechanism** rather than editing a profile expecting "every application" to see the variable.

## 6. Linux and macOS: Persistent Locations Depend on How the Session Is Created

There is no single file on Unix read by every program. Identify **who creates the process** and **which configuration source that mechanism loads**.

| Scenario | Suitable configuration source | Limitations to remember |
|---|---|---|
| User's interactive Bash | `~/.bashrc` or corresponding login file | Applies only to Bash instances that actually read the file |
| User login session | Login/profile files or OS session manager mechanisms | Desktop/SSH mechanisms may differ |
| systemd service | `Environment=`, `EnvironmentFile=`, or corresponding manager settings | Does not automatically read `~/.bashrc` |
| cron job | Environment declared in crontab or designated wrapper/script | Usually starts with a minimal environment |
| Container | Environment declared at container creation or orchestrator config | Editing external config files does not auto-update running containers |
| CI runner | Variables declared in workflow/job/runner config or supported secret store | Variables apply only within the appropriate job/step scope |
| GUI application | Environment passed by session manager/launcher | Does not necessarily inherit variables exported in a separate terminal |

### Several Points to Distinguish on Linux

On some Linux systems, `/etc/environment` is parsed by login/PAM mechanisms as a **variable assignment list**, not a Bash script. Do not put `export VAR=...` lines or expect shell command substitutions to work there; exact parsing depends on the component reading the file.

With systemd, a service unit can declare:

```ini
[Service]
Environment="APP_MODE=production"
```

This snippet illustrates only part of a **service unit** configuration. After editing a real service's configuration, follow the proper service management workflow (typically reloading unit definitions when needed and restarting the service) so the new service process receives the environment. Editing a unit file does not alter the environment of an already-running service process.

Some systemd setups also support `environment.d` files or user-manager environments, with their own rules and scopes; they are not identical to how Bash reads `.bashrc`.

**macOS also has distinct cases:** the default shell on modern macOS versions is typically Zsh, not necessarily Bash. Terminals, GUI applications, and `launchd` services can receive environments from different sources. If you are using Zsh, do not copy `.bashrc` rules as though it were Zsh's startup file.

## 7. PowerShell: `$env:NAME` Modifies the Current Process Environment

In PowerShell, `$env:NAME` accesses environment variables through the **Environment provider** of the running PowerShell process.

```powershell
$env:LP_LESSON_MODE = 'practice'
Write-Output "In PowerShell: $env:LP_LESSON_MODE"
Get-Item Env:LP_LESSON_MODE
```

A native program or child PowerShell session spawned **afterward** normally receives this value via the inherited environment. However, assigning `$env:...` **does not write** to Windows User/Machine settings or a profile file.

You can inspect the current process's environment using the .NET API:

```powershell
[Environment]::GetEnvironmentVariable('LP_LESSON_MODE', 'Process')
```

To delete an existing environment variable:

```powershell
Remove-Item Env:LP_LESSON_MODE
```

If the variable previously held a value worth preserving, save and restore that exact value in your practice exercise. Do not use shared names like `PATH`, `TEMP`, or `HOME` for deletion experiments, because other programs in the session may depend on them.

### Ordinary PowerShell Variables Differ from Environment Variables

```powershell
$lessonMode = 'shell-state'
$env:LP_LESSON_MODE = 'process-environment'

Write-Output $lessonMode
Write-Output $env:LP_LESSON_MODE
```

`$lessonMode` is a variable in PowerShell's scope system; `$env:LP_LESSON_MODE` is a process environment variable. Ordinary PowerShell variables do not automatically become environment entries for executables you invoke.

A subtle point: a **PowerShell child scope** (such as a script block invoked with `& { }`) has its own local variables, yet it still runs in the **same PowerShell process**, so edits to `$env:...` inside a child scope persist after the block finishes. **PowerShell variable scoping and process boundaries are two separate mechanisms.**

## 8. Windows: Persistent User/Machine Configuration Differs from Process

Windows has commonly referenced environment scopes:

| Scope | Meaning | Effect after changing |
|---|---|---|
| **Process** | Environment of the running process | Can immediately affect child calls from that process |
| **User** | Environment settings saved for the user account | Used when creating appropriate future session/process environments |
| **Machine** | Machine-wide environment settings | Requires appropriate privileges and change control; can affect multiple accounts in future sessions |

In Windows PowerShell or PowerShell 7 running **on Windows**, .NET provides APIs to read values by scope:

```powershell
$name = 'LP_LESSON_MODE'
[Environment]::GetEnvironmentVariable($name, 'Process')
[Environment]::GetEnvironmentVariable($name, 'User')
[Environment]::GetEnvironmentVariable($name, 'Machine')
```

These three values can **differ**. For example, Process might be `practice` while User is `production`, or one of the scopes might not exist.

If you **intentionally want to write a non-sensitive, removable value** to Windows User settings, you can use:

```powershell
# Run only after deciding to change persistent User configuration:
[Environment]::SetEnvironmentVariable('LP_LESSON_MODE', 'training', 'User')
```

This command saves the account's configuration; it **does not assign** `$env:LP_LESSON_MODE` in the current PowerShell process. To delete the User setting created by the example when no longer needed:

```powershell
# Verify this is a variable you created and can safely delete:
[Environment]::SetEnvironmentVariable('LP_LESSON_MODE', $null, 'User')
```

The `User` and `Machine` scope operations in this example apply to **Windows**. On Unix, PowerShell/.NET does not provide the same persistence mechanism via the Windows registry; configuration must match the OS.

### Why Might Opening "a New Process" Still See the Old Value?

When a child process is created, it typically **inherits its environment from the running parent process**. Consequently, after editing User settings:

- An already-open terminal or application window still holds the old environment.
- A new PowerShell launched **from that old window** can inherit the old value.
- A session opened from a launcher/session manager that has refreshed its environment can receive the new value.
- In some cases, you must restart the parent application, terminal, launcher, or sign out and sign back in to ensure the environment is built from the updated settings.

Windows provides a mechanism to broadcast notifications when environment settings change, but **that does not mean every running process automatically mutates its environment block**. Therefore, do not conclude that User configuration failed to save simply because a child shell spawned from an old window has not picked up the new value yet.

## 9. PowerShell Profile: Persistent for the Shell, Different from Windows User Settings

PowerShell has **profile scripts** that run when a matching session starts, unless the shell is launched with an option like `-NoProfile`. Multiple profiles exist by user, shell host, and scope; common paths for the current profile are exposed via `$PROFILE`.

```powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
Test-Path -LiteralPath $PROFILE
```

If you want to set a variable for **PowerShell sessions that read that profile**, you can add an explicit line to the chosen profile:

```powershell
# Example line placed in a trusted PowerShell profile:
$env:LP_LESSON_THEME = 'light'
```

This is a **PowerShell** statement executed when the profile loads, not a User/Machine setting shared across all Windows applications. Software launched elsewhere may not see this variable if it is not a child process of a PowerShell instance that ran the profile.

You can use `pwsh -NoProfile` (PowerShell 7+) or `powershell.exe -NoProfile` (Windows PowerShell) to test behavior when **skipping profiles**.

Do not assume editing `$PROFILE` is the only or best way to store variables. First ask: **does every program under this account need this value, or only PowerShell shells?** If only one application needs the value, application config or launch-time environment passing may be more suitable.

## 10. Key Case: Change `PATH` Now or Save It Persistently?

`PATH` holds the list of directories used to look up executables by name. If you install a tool in `~/tools/bin` and edit `PATH` only in the current shell, the active terminal finds the tool immediately while other terminals will not.

### Bash: Adding to the Current Session's `PATH`

```bash
tool_dir="$HOME/tools/bin"
if [[ -d "$tool_dir" ]]; then
  export PATH="$tool_dir:$PATH"
fi

command -v tool-name  # replace tool-name with an actual program
```

On Unix systems, `PATH` entries are typically separated by `:`. This snippet affects only the current Bash and child processes created afterward; it does not modify config files.

If you put the same `PATH` concatenation in a profile file and source it multiple times, entries can duplicate. In Bash, you can check whether an entry exists before prepending:

```bash
tool_dir="$HOME/tools/bin"
if [[ -d "$tool_dir" ]]; then
  case ":$PATH:" in
    *":$tool_dir:"*) ;;
    *) export PATH="$tool_dir:$PATH" ;;
  esac
fi
```

This pattern uses `:` as a simple delimiter, suitable for typical Unix paths that do not contain the `PATH` separator character. Production scripts should verify trusted path sources and tool precedence in `PATH`.

### PowerShell: Editing the Current Process's `Path`

```powershell
$toolDir = Join-Path $HOME 'tools/bin'
if (Test-Path -LiteralPath $toolDir -PathType Container) {
    $separator = [IO.Path]::PathSeparator
    $pathEntries = $env:Path -split [regex]::Escape([string]$separator)
    if ($pathEntries -notcontains $toolDir) {
        $env:Path = $toolDir + $separator + $env:Path
    }
}

Get-Command tool-name -ErrorAction SilentlyContinue
```

This example modifies the **Process Path**; `[IO.Path]::PathSeparator` selects `;` on Windows and `:` on Unix. `Get-Command` verifies the resolved command—replace `tool-name` with an actual program name. Comparing path strings here is a simple pattern; different strings can still refer to the same location, especially on Windows.

### Saving `PATH` Persistently Requires Extra Caution

Never take the entire `$env:Path` (which may have been assembled from multiple sources) and **overwrite User/Machine settings directly** without inspection. On Windows, the effective `Path` can combine Machine config, User config, and process environment; writing the merged string into User config can introduce duplicates, shadow tools, or break path expansion mechanisms.

When a persistent change is needed, choose the right config location and **add only verified directories**. Test the result from a fresh session that actually loads that configuration; when needed, use the OS environment editor or appropriate API rather than manually editing long merged strings.

## 11. Scripts, Child Processes, Services, and Automation: Scope Must Be Declared

A script often "works when typed by hand" because it inherits the terminal's environment. When moved to cron, systemd, an IDE, a Windows service, or CI, the script may not receive that variable.

Suppose a task requires `APP_MODE=production` and an executable on `PATH`. A resilient script should:

1. Obtain configuration from designated sources: arguments, application config files, job/service environment variables, or an appropriate secret store.
2. Validate required variables before processing data or causing side effects.
3. Never assume a service will automatically read `~/.bashrc` or a PowerShell profile.
4. Log helpful validation status without logging secret values.
5. Pass an explicit environment to child processes when a different environment from the parent is needed.

Bash example checking a required variable:

```bash
#!/usr/bin/env bash

if [[ -z "${APP_MODE-}" ]]; then
  printf 'Missing APP_MODE variable; stopping task.\n' >&2
  exit 2
fi

printf 'APP_MODE present; starting task.\n'
```

This requires Bash and distinguishes missing/empty variables from valid ones; it omits the value to avoid exposing configuration. If the application accepts specific valid states, validate against the exact allowed values.

In PowerShell:

```powershell
if ([string]::IsNullOrWhiteSpace($env:APP_MODE)) {
    throw 'Missing APP_MODE environment variable.'
}

Write-Output 'APP_MODE received; starting task.'
```

Even though both scripts read the name `APP_MODE`, **the supplied environment depends on the process launching them**. Writing a config file for a terminal does not guarantee a background task will receive the variable.

## 12. Creating a Dedicated Environment for a Child Program from Code

When an application needs to run a program with temporary values, the clean approach is to pass a **separate environment copy** to the child process without modifying global environments or profile files.

Python example running on Windows, Linux, or macOS:

```python
import os
import subprocess
import sys

child_environment = os.environ.copy()
child_environment["LP_LESSON_MODE"] = "child-only"

result = subprocess.run(
    [
        sys.executable,
        "-c",
        "import os; print(os.environ.get('LP_LESSON_MODE'))",
    ],
    env=child_environment,
    capture_output=True,
    text=True,
    check=True,
)

print(result.stdout.strip())  # child-only
print(os.environ.get("LP_LESSON_MODE"))  # parent process value (if any)
```

`child_environment` is a copy of the current Python environment with an entry added solely for that call. The parent Python process's `os.environ` **is not altered** by mutating the copy. Once the child finishes, no persistent configuration has been created by this code.

The example illustrates how a non-shell application can still receive environment variables. Note that operating systems enforce limits on names, values, and representation; do not use the environment to transfer very large amounts of data.

## 13. Practice A: Confirming an Environment Exists Only in Child Bash

Goal: modify no profiles and create no files.

```bash
printf 'Value in parent shell before: <%s>\n' "${LP_LESSON_SCOPE-<unset>}"

LP_LESSON_SCOPE='child' bash -c '
  printf "Inside child Bash: <%s>\n" "$LP_LESSON_SCOPE"
'

printf 'Value in parent shell after: <%s>\n' "${LP_LESSON_SCOPE-<unset>}"
```

**Expected result:** child Bash prints `child`; parent Bash keeps its previous value or remains unset. No `unset` is needed at the end because the snippet never modifies `LP_LESSON_SCOPE` in the parent shell.

You can repeat this with a Bash subshell:

```bash
(
  export LP_LESSON_SCOPE='subshell'
  printf 'Inside: <%s>\n' "$LP_LESSON_SCOPE"
)
printf 'Outside: <%s>\n' "${LP_LESSON_SCOPE-<unset>}"
```

**Observation conclusion:** environments are passed/copied across process boundaries; a child modifying a variable does not alter the parent shell's environment.

## 14. Practice B: Observing PowerShell Process and Restoring State

To avoid unwanted changes in your PowerShell session, save the initial value and use `try/finally`:

```powershell
$name = 'LP_LESSON_MODE'
$before = [Environment]::GetEnvironmentVariable($name, 'Process')

try {
    $env:LP_LESSON_MODE = 'temporary'
    Write-Output "In current Process: $env:LP_LESSON_MODE"

    $persistedUserValue = if ($IsWindows -or ($PSVersionTable.PSEdition -eq 'Desktop')) {
        [Environment]::GetEnvironmentVariable($name, 'User')
    } else {
        '(not using Windows User scope)'
    }
    Write-Output "User source inspected separately: $persistedUserValue"
}
finally {
    if ($null -eq $before) {
        Remove-Item Env:LP_LESSON_MODE -ErrorAction SilentlyContinue
    }
    else {
        $env:LP_LESSON_MODE = $before
    }
    Remove-Variable name, before, persistedUserValue -ErrorAction SilentlyContinue
}
```

This pattern avoids writing User/Machine settings, modifying only Process and then restoring it. On PowerShell 7+, `$IsWindows` normally holds a Boolean indicating the platform. On Windows PowerShell 5.1, that variable may not exist, so the example adds `PSEdition -eq 'Desktop'` to detect Windows PowerShell. This is an illustrative snippet; do not rely solely on `$IsWindows` as cross-version platform detection across every PowerShell edition.

To test a child PowerShell session receiving the parent's environment, you can run `pwsh -NoProfile -Command ...` when PowerShell 7+ is available; on Windows PowerShell use `powershell.exe -NoProfile -Command ...`. Verify the executable exists before invoking it, as command availability depends on the machine.

## 15. Diagnosis: "I Configured It, Yet the Program Still Doesn't See It"

| Symptom | Hypothesis to check | Verification step |
|---|---|---|
| Set variable in Bash, lost after closing terminal | Only `export`ed in session, no persistent config source | Open a suitable fresh shell and check `printenv VAR_NAME` |
| Added to `~/.bashrc`, yet automated script does not see it | Script runs non-interactive Bash or is launched by another app | Identify parent program and which startup files are actually read |
| Sourced profile, yet existing GUI app still sees old value | GUI's environment was created earlier | Launch a fresh process from the right environment or update via app's mechanism |
| Windows User has new value, yet child PowerShell doesn't see it | Parent PowerShell still has old environment | Compare `Process` vs. `User`; try a session from a refreshed launcher |
| Updated `PATH`, yet executable still not found | Wrong directory, wrong order, or process uses a different `PATH` | Bash `command -v`; PowerShell `Get-Command -All`; inspect each `PATH` entry |
| Variable visible in terminal, missing in systemd service | Service has its own environment source | Check unit config, Environment/EnvironmentFile settings, restart appropriately |
| cron/CI task lacks variable | Job does not load user's interactive profile/session environment | Declare variable in job/runner or task configuration |
| PowerShell profile not loaded | Launched with `-NoProfile`, wrong host, or wrong profile file | Inspect `$PROFILE`, launch mode, and whether the profile exists |
| Script uses right variable name, yet value is empty | Variable not exported, or shell variable vs. env | Bash `declare -p`; PowerShell compare `$name` vs. `$env:NAME` |
| Child process variable unchanged when parent edits later | Child received environment snapshot at launch | Check process creation timing and app's own reload mechanism |

Diagnose along the chain: **which process reads the variable → who its parent process is → when the environment was passed → which config source was actually loaded → whether edits applied to the persistent source or only the current process**.

## 16. Safe Persistence: Permissions, Secrets, and Reproducibility

Persistent configuration reduces repetitive typing, but introduces risk if scope and contents are not clearly controlled.

- **Do not place secrets in shared profiles or commit them to repositories.** Tokens, passwords, and access keys can leak via config files, logs, debug sessions, or child processes. For sensitive data, prefer secret management mechanisms and access controls suited to the runtime environment.
- **Do not print the entire environment to logs** when debugging; environment variables may hold confidential details. Log only presence status or inspected variable names when strictly necessary.
- **Avoid Machine-wide config when User or single-task scope suffices.** Broader scope increases the risk of impacting other applications.
- **Inspect before modifying `PATH`**: search order can cause the system to invoke the wrong executable of the same name from another directory. Never insert untrusted directories at the front of `PATH`.
- **Keep configuration idempotent**: avoid duplicating `PATH` entries when sourcing a profile multiple times; document how to revert if a script sets variables for users.
- **Do not rely on environment edits to "control" already-running processes.** A running program changes config only when it has a reload mechanism or is restarted in a new environment.
- **Document scope in deployment docs**: whether a variable applies to a single command, a shell, an account, a service, a container, or the whole system must be declared explicitly.
- **Separate config from shell syntax for cross-platform portability**: a `.bashrc` file is a Bash script, not a shared config file for PowerShell, `cmd.exe`, and service managers.

For automation that mutates data, validate required variables before running and check program exit codes. A variable existing does not mean its value is valid or the executable resolved via `PATH` has been verified.

## 17. Self-Check Questions

1. Why does `export APP_MODE=test` in Bash not guarantee the variable remains after opening a new terminal?
2. Why does a child process normally see the parent's environment value at launch time, yet not auto-update when the parent changes the variable later?
3. How do Bash's `project=demo` and `export APP_MODE=test` differ with respect to a child Bash?
4. If you want to supply a value for **one program invocation** without altering the parent shell, which Bash syntax should you use?
5. Why can `~/.bashrc` work when typing commands interactively yet fail in cron or a service?
6. Distinguish `$env:APP_MODE` in PowerShell from Windows `User` configuration. When writing a new `User` value, does the current `Process` automatically change?
7. If saving a Windows User environment variable succeeded, yet a child shell from an old terminal still receives the old value, what could explain this?
8. Is PowerShell's `$PROFILE` a configuration file automatically read by every Windows program?
9. Why can writing the entire current `$env:Path` back into User config cause duplicates or corrupt `PATH`?
10. Where should an application running in a systemd service or container obtain its environment variables?
11. If you need to run a child tool with `APP_MODE=temporary` without altering the parent application's environment, which mechanism should you use in Python?
12. When debugging a missing/wrong variable, why should you avoid printing all environment variables or profile contents into public logs?

**Answer hints:** (1) `export` only changes the current shell and its child processes; (2) the environment is normally copied at process creation; (3) ordinary variables are not exported automatically, while exported variables can be passed; (4) `APP_MODE=test command`; (5) those launch mechanisms do not read interactive profiles; (6) Process is current, User is persisted config, writing User does not auto-update Process; (7) the parent shell still holds the old environment; (8) no, only PowerShell reads it under matching launch modes; (9) it may already be merged from multiple sources; (10) the service/container's own configuration mechanism; (11) pass `env=...` to `subprocess.run`; (12) environments and profiles may contain secrets.

**Takeaway:** "setting a variable," "exporting a variable," "saving a variable in a profile," and "configuring User/Machine or service environments" are **distinct operations**. Identify **which process uses the value, what spawned that process, and which configuration source is loaded on the next run**. Understanding these boundaries lets you configure Bash, PowerShell, and `PATH` at the right scope, avoiding subtle discrepancies between interactive terminals and automated environments.
