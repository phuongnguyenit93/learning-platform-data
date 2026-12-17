# Case Sensitivity Differences Across Platforms

A script runs fine on Windows yet reports a missing environment variable when moved to Linux. You check and see that the application reads `APP_MODE`, whereas the configuration set `app_mode`. On Windows, differences in letter case within an **environment variable name** normally do not change lookup results. On Linux and macOS, these are normally **two distinct variable names**. A tiny difference in casing can cause a program to read the wrong configuration, fail to find a tool, or run with unexpected defaults.

In the **Environment Variables** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, understanding case-sensitivity rules helps you use shells, paths, quoting, `PATH`, I/O streams, pipelines, exit codes, and scripts consistently across platforms. This lesson focuses on how operating systems, Bash, PowerShell, and child programs view variable names, and shows how to test directly rather than guessing based on a familiar environment.

After this lesson, you will be able to:

- Distinguish **variable names** from **variable values**, and accurately explain case-sensitivity rules on Windows, Linux, and macOS.
- Understand why `PATH`, `Path`, and `path` can produce different results depending on OS and shell.
- Run experiments in Bash, PowerShell, and Python to observe variable names passed to child processes.
- Diagnose configuration errors when moving scripts across Windows, WSL, Linux containers, Unix servers, and CI/CD.
- Apply consistent naming conventions, validate required variables, and avoid name collisions differing only in letter case.

## 1. What Does Case Sensitivity Apply To?

When saying a system is **case-sensitive**, you must specify which kind of data is being compared. In this lesson, the primary subject is **environment variable names**.

Suppose a process reads `APP_MODE`:

```text
APP_MODE=development
app_mode=production
App_Mode=testing
```

These three lines show name–value pairs. The question is whether the system treats `APP_MODE`, `app_mode`, and `App_Mode` as **the same name** or **three separate names**.

Do not confuse these three scopes:

| Scope | Example | What determines case handling |
| --- | --- | --- |
| **Environment variable name** | `APP_MODE` vs. `app_mode` | Platform environment rules and APIs used |
| **Variable value** | `APP_MODE=Prod` vs. `APP_MODE=prod` | How the application interprets the string |
| **File path** | `Report.txt` vs. `report.txt` | Operating system, filesystem, and storage configuration |

Even when a Windows environment treats two **variable names** as equivalent, that does **not** mean an application must treat the **values** `Prod` and `prod` as equivalent. Similarly, filename rules do not govern environment variable naming rules.

## 2. General Rules Across Platforms

| Environment | Names `APP_MODE` and `app_mode` | Practical notes |
| --- | --- | --- |
| Windows with standard environment APIs | Normally treated as the same name, case-insensitive | `Path` and `PATH` usually access the same variable |
| Linux and many Unix systems | Two distinct names, case-sensitive | Can coexist with two independent values |
| macOS in Unix-style process environments | Two distinct names, case-sensitive | Independent of whether the disk volume is case-sensitive |
| Bash running on Unix/Linux/macOS | Bash variable names are case-sensitive | `$APP_MODE` differs from `$app_mode` |
| PowerShell running on Windows | Environment variable access is typically case-insensitive | `$env:APP_MODE` and `$env:app_mode` refer to the same name |
| PowerShell running on Linux/macOS | Environment variable access is case-sensitive | The two spellings can hold different values |

This table describes typical process environment behavior. Programs or libraries may apply additional rules when reading configuration. For example, an application might intentionally normalize variable names it reads; that is application logic, not a change to Unix case-sensitivity rules.

## 3. Why Are Variable Names Case-Sensitive on Linux and macOS?

On Linux and standard Unix environments, a process's environment consists of name–value pairs passed to the program. When looking up a variable by name, programs normally match the name **by exact character sequence**. Therefore, `SERVICE_PORT` and `service_port` are two distinct names.

In a Bash terminal on Linux, try:

```bash
export LESSON_CASE_009='UPPER'
export lesson_case_009='lower'

printf 'Uppercase name: %s\n' "$LESSON_CASE_009"
printf 'Lowercase name: %s\n' "$lesson_case_009"
```

Expected output:

```text
Uppercase name: UPPER
Lowercase name: lower
```

Both variables coexist and can hold two different values. When no longer needed, remove them from your test Bash session:

```bash
unset LESSON_CASE_009 lesson_case_009
```

This rule also applies to variable names that a child program reads via standard environment APIs. If the program specifically looks for `LESSON_CASE_009`, setting only `lesson_case_009` is insufficient.

> Practice in a test terminal session and use variables with a distinct prefix such as `LESSON_CASE_009`. Avoid directly modifying critical variables like `PATH` just to experiment with case sensitivity.

## 4. Observing Accurately with `env` and `printenv` on Unix

In a Unix environment with `env` and `printenv`, you can observe both variable names by passing them temporarily to a program:

```bash
env LESSON_CASE_009=UPPER lesson_case_009=lower \
    printenv LESSON_CASE_009

env LESSON_CASE_009=UPPER lesson_case_009=lower \
    printenv lesson_case_009
```

The outputs are `UPPER` and `lower`, respectively. Using `env` this way supplies values only for the child program invocation, avoiding persistent changes to your account configuration.

If you create a Bash variable **without exporting it**, external programs normally do not receive it:

```bash
LESSON_CASE_009=UPPER
printf '%s\n' "$LESSON_CASE_009"
printenv LESSON_CASE_009
```

In a session where this variable was not previously exported, `printf` prints `UPPER`, while `printenv` may print nothing. That is the difference between a **shell variable** and an **environment variable passed to a child process**. This distinction is independent of casing: a program may fail to see a variable because it was not exported, even if the spelling and case are exact.

## 5. On Windows, Environment Variable Names Are Typically Case-Insensitive

With standard Windows environment APIs, `APP_MODE`, `app_mode`, and `App_Mode` are normally different spellings of **the same variable name**. Reassigning the variable using another casing can replace the previous value.

Try this in a PowerShell session **on Windows**:

```powershell
$env:LESSON_CASE_009 = 'UPPER'
$env:lesson_case_009 = 'lower'

Write-Output "Uppercase name: $env:LESSON_CASE_009"
Write-Output "Lowercase name: $env:lesson_case_009"

Remove-Item Env:LESSON_CASE_009 -ErrorAction SilentlyContinue
```

Typical output on Windows:

```text
Uppercase name: lower
Lowercase name: lower
```

The later assignment overwrote the earlier one, because both spellings refer to one variable in the Windows environment. This modifies only the **current PowerShell process** and subsequent processes launched from it if they inherit its environment; it does not automatically update all running applications.

In Command Prompt (`cmd.exe`), variable lookups via percent syntax are also typically case-insensitive:

```bat
set LESSON_CASE_009=UPPER
set lesson_case_009=lower
echo %LESSON_CASE_009%
echo %lesson_case_009%
set LESSON_CASE_009=
```

In a dedicated `cmd.exe` session, both `echo` commands normally print `lower`. The final `set NAME=` command deletes the variable from that Command Prompt session's environment.

This does not mean every API or library simulates a case-insensitive variable store in memory. If an application parses its own JSON, YAML, or key–value configuration map, key comparison rules depend on the application itself.

## 6. PowerShell Itself Can Behave Differently Between Windows and Unix

PowerShell is a cross-platform shell, yet **environment variable** access follows the rules of the underlying platform where it runs.

The following snippet runs in PowerShell on Windows, Linux, and macOS:

```powershell
$env:LESSON_CASE_009 = 'UPPER'
$env:lesson_case_009 = 'lower'

Write-Output "Upper = $env:LESSON_CASE_009"
Write-Output "Lower = $env:lesson_case_009"

Remove-Item Env:LESSON_CASE_009 -ErrorAction SilentlyContinue
Remove-Item Env:lesson_case_009 -ErrorAction SilentlyContinue
```

Expected output:

| Platform running PowerShell | Upper | Lower |
| --- | --- | --- |
| Windows | `lower` | `lower` |
| Linux/macOS | `UPPER` | `lower` |

Thus, **the exact same PowerShell script** can behave differently across platforms. When writing cross-platform code, never assume "since it is PowerShell, variable names are always case-insensitive."

Also distinguish ordinary PowerShell variables `$name` from environment variables `$env:NAME`. PowerShell's internal variable scoping rules do not override each operating system's process environment lookup behavior.

## 7. Bash Is Case-Sensitive Even for Shell Variable Names

Not only exported environment variables, **Bash's own variables** also have case-sensitive names:

```bash
UserLabel='Alice'
userlabel='Bob'

printf '%s\n' "$UserLabel"
printf '%s\n' "$userlabel"
```

Output:

```text
Alice
Bob
```

In Bash, `$UserLabel` and `$userlabel` are two separate references. This holds even before you run `export`. To pass variables into a child program's environment, export the **exact name**:

```bash
export UserLabel
export userlabel
```

Note: **Bash on Windows via a compatibility layer** sits at the intersection of Bash variable rules and the Windows process environment. Do not assume a child environment will behave identically to Bash on Linux; inspect the actual environment received by the program and how the compatibility layer translates variables.

## 8. Distinguishing Variable Names from Variable Values

Suppose an application reads `APP_MODE`:

```text
APP_MODE=Production
```

Even on Windows, where `app_mode` may reference the same variable name, the **value** `Production` is still a string whose handling is decided by the application. If the application accepts only exact `production`, a value with a capital `P` may be rejected.

Python example:

```python
import os

mode = os.environ.get("APP_MODE", "development")
if mode == "production":
    print("Production mode")
else:
    print("Other mode")
```

In this example, Python's `mode == "production"` comparison is case-sensitive. If the value is `Production`, the check does not match regardless of operating system.

If an application intentionally permits case-insensitive values, it may normalize the **value** before comparing—for instance, `mode.lower()`. Do this only according to the application's configuration contract; never arbitrarily normalize values like passwords, tokens, paths, or identifiers where letter case is meaningful.

## 9. `PATH` and `Path`: The Most Important Example

`PATH` is the environment variable used by shells and many program-lookup mechanisms to search directories for executables. On Linux and macOS, the system specifically cares about the exact name `PATH`.

In Bash on Unix:

```bash
printf 'PATH=%s\n' "$PATH"
printf 'path=%s\n' "$path"
```

These two lines reference **two distinct names**. `path` may be unset and print empty on the second line; it does not act as an alias for `PATH`. Some other shells have special variables or tied-name mechanisms, but do not project those rules onto Bash.

In PowerShell on Windows:

```powershell
$env:PATH
$env:Path
$env:path
```

These spellings normally access the same environment variable. Windows often displays the name as `Path` in some interfaces, yet you can still access it via `PATH`.

Why does this matter? On Linux, running:

```bash
path='/opt/my-tools'
export path
```

**does not** alter the `PATH` variable Bash uses to find programs. A script that mistakenly configures `path` instead of `PATH` can leave tools unfindable even though assignment and `export` report no errors.

To check which program is resolved:

```bash
# Bash
type -a git
```

```powershell
# PowerShell
Get-Command git -All
```

Results also depend on aliases, functions, builtins, and shell-specific resolution rules; do not assume every entry in the output is an executable file path.

## 10. Checking Existing Variable Names Without Guessing

On Bash/Unix, check each exact name:

```bash
printenv APP_MODE
printenv app_mode
```

If one command produces no output, that spelling may be unexported or absent. Avoid relying solely on whether a program prints an empty string: an absent variable and an empty-valued variable can mean different things to an application.

In PowerShell, list variable names:

```powershell
Get-ChildItem Env: |
    Where-Object { $_.Name -like '*MODE*' } |
    Select-Object Name
```

This prints **variable names only**, reducing the risk of accidentally exposing sensitive values. PowerShell's `-like` operator matches case-insensitively by default; if you need to inspect casing differences on Linux/macOS, use `-clike` (case-sensitive), such as `$_.Name -clike '*MODE*'`.

When you need to inspect a specific value, restrict output to variables without secrets:

```powershell
$env:APP_MODE
```

Reading via `$env:...` shows the value in the current PowerShell's environment. It does not prove that a process launched from another IDE Run/Debug branch received the same variable.

## 11. Checking Inside a Program Using Python

To find out which variables a child process receives, inspect directly inside the program. Python is convenient because it reads the environment via `os.environ`.

Create `case_env_probe.py`:

```python
import os
import platform

names = ("LESSON_CASE_009", "lesson_case_009")
print("Platform:", platform.system())
for name in names:
    value = os.environ.get(name)
    print(f"{name} -> {value!r}")
```

In Bash on Linux/macOS, try passing **two differently cased variables** to a single process:

```bash
env LESSON_CASE_009=UPPER lesson_case_009=lower \
    python3 case_env_probe.py
```

Typical output:

```text
Platform: Linux
LESSON_CASE_009 -> 'UPPER'
lesson_case_009 -> 'lower'
```

On macOS, the platform line is normally `Darwin`, yet the two values still differ.

In PowerShell on Windows:

```powershell
$env:LESSON_CASE_009 = 'UPPER'
$env:lesson_case_009 = 'lower'
python .\case_env_probe.py
Remove-Item Env:LESSON_CASE_009 -ErrorAction SilentlyContinue
```

Typical output:

```text
Platform: Windows
LESSON_CASE_009 -> 'lower'
lesson_case_009 -> 'lower'
```

In Python on Windows, accessing `os.environ` normally follows the Windows environment's case-insensitive variable naming rules. On Unix, both names can coexist. If Python is unavailable, you can use another program capable of printing environment variable values from inside the child process.

**Experiment limitation:** final values still depend on how the environment is passed, runtime version, and launch method. The goal is to verify the **environment observed by the child process**, not to treat one shell's output as representative of every IDE task.

## 12. Windows Host, WSL, and Linux Containers Do Not Share the Same Rules

Many users work on Windows yet run commands via WSL, Docker, or SSH into Linux hosts. In those cases, the process's actual execution environment may **not be a Windows environment**:

| Where the program executes | Rule to expect | What to check |
| --- | --- | --- |
| PowerShell/cmd running directly on Windows | Environment variable names are usually case-insensitive | `$env:APP_MODE` or `%APP_MODE%` |
| Bash inside a WSL Linux distribution | Linux process environment is case-sensitive | `printenv APP_MODE` and `printenv app_mode` |
| Application inside a Linux container | Environment inside the Linux container is case-sensitive | Actual variables passed when creating the container |
| Shell on a Linux machine via SSH | Remote session's Unix environment is case-sensitive | Variables supplied/permitted to forward to that session |
| PowerShell on macOS | Unix-style process environment is case-sensitive | `$env:APP_MODE` and `$env:app_mode` |

For example, a PowerShell script on Windows can read `$env:APP_MODE` even if the launcher set `app_mode`. Yet if you move that script into PowerShell running **inside a Linux container**, `$env:APP_MODE` will be empty if the container was given only `app_mode`.

Do not infer rules from the terminal window title or the OS hosting your IDE. Identify **where the process is actually running**.

## 13. CI/CD Configuration Can Hide Casing Bugs

In a CI/CD pipeline, environment variables can be supplied by the CI platform, runner, job, container, or startup scripts. The same configuration can behave differently when a runner switches from Windows to Linux.

Illustrative scenario:

1. Task configuration declares `build_mode=release`.
2. A Bash script on Linux checks `BUILD_MODE`.
3. Because the names do not match exactly, the script misses the value and uses a default or exits with an error.
4. On Windows, another program using case-insensitive environment APIs might still read the variable.

To prevent subtle bugs, standardize a single spelling from configuration source to application:

```text
BUILD_MODE=release
```

When diagnosing, inspect **the exact process running the task**, not just variables displayed in the CI settings UI. Some platforms pass variables through intermediate config layers with their own rules that do not necessarily preserve every name/value verbatim like a shell.

## 14. Designing Cross-Platform Scripts: Consistent Naming Conventions

A common practical convention is writing application configuration environment variable names in **UPPERCASE with underscores**, such as:

```text
APP_MODE
DATABASE_URL
LOG_LEVEL
SERVICE_PORT
```

This convention is not mandated by every OS, yet it reduces errors when configuration is shared across Bash, PowerShell, Python, containers, and CI.

Guidelines to apply:

1. **Define one canonical name** in application documentation—for instance, always `APP_MODE`.
2. **Use exact spelling everywhere** it is declared and read, even on Windows where mismatches might stay hidden.
3. **Never intentionally create two names differing only in case** such as `APP_MODE` and `app_mode` with different meanings in a cross-platform product.
4. **Validate required variables at application startup**, clearly reporting the missing name.
5. **Specify value comparison rules independently of variable names**; do not blindly lowercase all values.
6. **Scope environment edits** to a process or job when possible, avoiding modifying system-wide configuration for temporary needs.

In Bash, example checking for a required variable's presence:

```bash
if [[ ! -v APP_MODE ]]; then
    printf 'Missing APP_MODE environment variable\n' >&2
    exit 1
fi
```

Note: `[[ -v APP_MODE ]]` checks **whether the Bash variable is set in the shell**, and does not guarantee it was `export`ed to child processes. If the script must pass the variable to another program, verify that separately.

In PowerShell, you can check an environment variable via the process API:

```powershell
$mode = [System.Environment]::GetEnvironmentVariable('APP_MODE', 'Process')
if ($null -eq $mode) {
    throw 'Missing APP_MODE environment variable'
}
```

Note that different PowerShell versions and runtimes handle empty vs. absent variables differently; if the application also rejects empty strings, check that condition separately.

## 15. Do Not Automatically Uppercase or Lowercase All Variable Names

For a Linux-only application, you could intentionally define both `APP_MODE` and `app_mode` as two independent variables. If a library automatically uppercases every name before putting it into the environment, the two names **collide**.

Conversely, if configuration from a JSON map contains both `APP_MODE` and `app_mode` and is passed into a Windows environment, case-insensitive name collision can cause one value to overwrite the other.

Therefore, at cross-platform boundaries:

- **Detect duplicate names under case-insensitive matching** before passing variables to a Windows process.
- When encountering two keys differing only in letter case, prefer raising an explicit configuration error rather than silently picking one.
- Normalize names only if the application's **configuration contract** explicitly defines it.
- Never apply case conversion to **secret values** or file paths unless its semantics are explicitly verified.

For `PATH`, misspelling the name or creating a lookalike variable can prevent applications from finding programs on Unix. For tokens and passwords, altering value casing can break authentication.

## 16. When a Variable "Is on the Machine" Yet the Application Doesn't See It

A variable may be missing inside a program even though you see it in your terminal. Beyond casing, distinguish these other causes:

| Symptom | Possible cause | How to verify |
| --- | --- | --- |
| Bash prints `$app_mode`, app reading `APP_MODE` misses it | Casing mismatch | Compare exact names via `printenv` |
| Bash prints variable, child process misses it | Shell variable not `export`ed | Use `printenv NAME`, check `export` |
| Terminal sees variable, Run/Debug does not | Two process branches receive different environments | Inspect env in Run/Debug configuration |
| Works on Windows, Linux container reports missing | Relied on case-insensitive name matching | Inspect actual variable names inside the container |
| Two lookalike names coexist on Linux | Config set two separate variables | List both exact names |
| Variable name is right, app still fails | Wrong, empty, invalid, or overridden value | Inspect non-sensitive value inside the app itself |
| `git`/`node` command not found | `PATH` wrong, missing, or misspelled as `path` | Check `PATH` and program path |

Do not tweak system-wide variables randomly just to "make it run." Isolate the issue with a dedicated test variable, inspect the actual target environment, and fix the configuration at the program's launch site.

## 17. Step-by-Step Diagnostic Workflow

When you suspect a program is missing a variable due to a casing difference:

1. **Identify the platform of the failing process.** Native Windows, Linux, macOS, WSL, container, or remote host?
2. **Identify the canonical variable name.** Check application docs or source code: `APP_MODE` or `app_mode`?
3. **Inspect exact names in the shell.** On Unix, test `printenv APP_MODE` and `printenv app_mode` separately; in PowerShell, inspect present names via `Get-ChildItem Env:`.
4. **Check variable scope.** In Bash, was the variable `export`ed? In PowerShell, are you reading `$env:NAME` or just `$NAME`?
5. **Observe from inside the child process.** Use a probe script like `case_env_probe.py` or the application's debug mode to verify what is actually received.
6. **Check the launch origin.** An IDE task, CI runner, or container can receive a different environment than an interactive terminal.
7. **Fix the name at the configuration source and re-verify.** Use one consistent canonical name; do not rely on Windows tolerating mis-cased names.
8. **Read stdout, stderr, and exit codes.** If the variable is right yet the program still fails, inspect the value, permissions, and other config requirements.

For example, in Bash on Linux:

```bash
export app_mode=release

# Returns empty or not-found status if APP_MODE does not exist
printenv APP_MODE

# May print 'release'
printenv app_mode
```

If the application requires `APP_MODE`, fix it directly at the declaration site:

```bash
export APP_MODE=release
```

When using PowerShell on Windows, both spellings may return the same value, yet you should still fix the configuration source so scripts work properly when moved to Unix.

## 18. Self-Check Exercises

**Exercise 1 — Predict before running.** On Bash/Linux, set `LESSON_CASE_009=UPPER` and `lesson_case_009=lower`. Predict each variable's value and verify. Can both names coexist?

**Exercise 2 — Compare cross-platform PowerShell.** Run the Section 6 example on Windows and Linux/macOS (if available). Explain why the same PowerShell snippet prints different results.

**Exercise 3 — `PATH` misconfiguration.** A Bash script runs `export path=/opt/tools` yet cannot find the tool. Explain why and describe how to inspect `PATH` without modifying system settings.

**Exercise 4 — Variable values vs. variable names.** An application reads `APP_MODE` and compares the value strictly against `production`. If configuration sets `app_mode=Production`, what issues arise on Windows vs. Linux? Distinguish **name** errors from **value** errors.

**Exercise 5 — Observing a child process.** Run `case_env_probe.py` with two variable names differing only in case. Explain what is proven when Python prints the values, and what cannot be inferred about other Run/Debug tasks.

**Exercise 6 — Linux container on a Windows host.** A project running on Windows receives `app_token`, yet inside a Linux container the app reads only `APP_TOKEN`. Propose a shared naming convention and a sequence to verify the variable in the container without exposing the token value.

**Exercise 7 — Two conflicting config keys.** A tool converts a JSON config containing both `APP_MODE` and `app_mode` into environment variables. How do the risks differ on Windows vs. Linux? Why detect the conflict upfront?

## 19. Key Takeaways

- **Windows normally treats environment variable names case-insensitively; Linux and macOS treat them case-sensitively.**
- **PowerShell follows the underlying platform's rules:** `$env:APP_MODE` and `$env:app_mode` are normally equivalent on Windows, yet distinct on Unix.
- **Bash variable names are case-sensitive:** `$APP_MODE` and `$app_mode` are two different variables; only exported variables are normally passed to child processes.
- **`PATH` and `path` differ on Unix:** misspelling the name can prevent programs from finding tools.
- **Names and values are separate concerns:** an application can compare values case-sensitively on every operating system.
- **Where the process actually runs is what matters:** WSL, Linux containers, or SSH do not automatically inherit Windows host variable-naming rules.
- **For reliable automation, standardize a single canonical variable name, verify inside the child process, and avoid pairs of names differing only in letter case.**

Understanding this difference helps you explain "variable is set yet the program can't read it" errors, keep `PATH` under control, and write scripts that behave consistently across Bash, PowerShell, IDEs, containers, and CI/CD pipelines.
