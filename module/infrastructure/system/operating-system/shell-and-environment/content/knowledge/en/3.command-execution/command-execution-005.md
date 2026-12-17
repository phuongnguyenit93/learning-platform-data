# Process Creation and Argument Passing

When you enter `git status --short`, run a Bash script file, or call `subprocess.run` in Python, the operating system can create a **new process** to execute the program. A critical part of this flow is **passing arguments** from the caller to the launched program. Without understanding the boundary between the shell, the process, and arguments, you can easily hit bugs with paths containing spaces, options starting with a hyphen, quotes, environment variables, or user input.

In the **Command Execution** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module, this lesson focuses on how a program is launched and receives data. This knowledge is foundational for using shells, configuring `PATH`, handling exit codes, working with pipelines, and writing safe, testable automation scripts on Bash and PowerShell.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish a **command line**, a **process**, an **executable program**, and an **argument list**.
- Describe the flow from shell parsing to the OS launching a program and the program reading its arguments.
- Explain the roles of `argv`, `argv[0]`, quoting, variable expansion, and `PATH`.
- Distinguish **spawning a child process** from **replacing the current process** with `exec` in Bash.
- Pass arguments containing spaces and special characters correctly in Bash, PowerShell, and Python.
- Recognize fundamental differences between POSIX/Linux and Windows in process creation.
- Avoid bugs caused by concatenating command strings or feeding untrusted input to a shell.

## 2. From a Command Line to a Running Program

An **executable program** is code and data stored in a file or executable form that the operating system can load. A **process** is a running instance of a program, with its own state such as PID, environment, working directory, memory, I/O streams, and exit code.

A **command line** is the text you type or send to a shell. That line may contain many elements belonging to **shell syntax** that are not necessarily passed verbatim to the program. **Arguments** are the discrete values the program receives when launched.

Example in Bash:

~~~bash
git -C "/home/lan/my project" status --short
~~~

The shell must locate the `git` program, keep `/home/lan/my project` as **one argument**, and pass the components in order to Git. The double quotes are shell syntax; they do not become part of the path Git receives.

General model:

~~~mermaid
flowchart TD
    A["User / script issues command"] --> B["Shell parses syntax and expands values"]
    B --> C["Determine command: builtin, function, or external program"]
    C -->|Builtin / function| D["Shell handles within its own context"]
    C -->|External program| E["Operating system launches program"]
    E --> F["Process receives arguments and environment"]
    F --> G["Process executes, writes stdout / stderr"]
    G --> H["Process exits, caller receives exit code"]
~~~

The diagram shows the typical case. An application such as Python can launch a program **directly via OS APIs** without requiring a shell to parse an intermediate text line. In Bash, certain commands like `cd` and `export` are **builtins** handled inside the shell itself, without spawning an external program process the way `git` does.

## 3. What Is Each Layer Responsible For?

Consider:

~~~bash
grep -n -- "$pattern" "$log_file" > matches.txt 2> errors.txt
~~~

| Component | Handler | Effect |
| --- | --- | --- |
| `grep` | Shell finds and launches the program; `grep` then runs the task | Selects the program to run |
| `"$pattern"` | Shell expands the variable into **one argument** | Search pattern value |
| `"$log_file"` | Shell expands the variable into **one argument** | Filename, even if it contains spaces |
| `-n`, `--` | `grep` | Option to print line numbers and end option parsing |
| `> matches.txt` | Shell sets up redirection | Redirects stdout to a file |
| `2> errors.txt` | Shell sets up redirection | Redirects stderr to a file |

What matters is **two different kinds of parsing**:

1. The shell parses **its own language**: whitespace word separation, quotes, variable expansion, command substitution, redirections, pipelines, and operators.
2. The launched program reads the **passed arguments**, then decides for itself which strings are options, filenames, subcommands, or data.

For instance, `--short` has meaning to `git status` but is not a Bash keyword. Likewise, `|` is normally a shell pipeline operator and is not automatically appended to the program's argument list.

## 4. `argc`, `argv`, and Argument Boundaries

On POSIX systems, a C program typically uses an entry point like:

~~~c
int main(int argc, char *argv[])
{
    /* argc: number of argument elements.
       argv: array of strings, final element argv[argc] is NULL. */
    return 0;
}
~~~

By common convention:

- `argc` is the number of elements in `argv`, **including `argv[0]`**.
- `argv[0]` is usually the name or path used by the caller to identify the program; **do not assume it is always the true absolute path**.
- `argv[1]`, `argv[2]`, ... are subsequent arguments in the exact order supplied by the caller.
- An argument containing spaces remains **a single element** if the caller passed it as one element.
- On POSIX, argument strings cannot contain NUL bytes because NUL terminates C strings.

Example:

~~~bash
python3 show_args.py alpha "two words" --mode=fast
~~~

With `show_args.py` as:

~~~python
import sys

for index, value in enumerate(sys.argv):
    print(f"argv[{index}] = {value!r}")
~~~

Output looks like:

~~~text
argv[0] = 'show_args.py'
argv[1] = 'alpha'
argv[2] = 'two words'
argv[3] = '--mode=fast'
~~~

Here `"two words"` is **one argument**. The program does not need to know which quotes the user used to keep it intact.

In some environments, how `argv[0]` is populated depends on the language, launcher, or platform. The example above is a Python program invoked directly in the standard way; do not rely on `argv[0]` as sole proof of a program's actual binary path.

### Quotes Protect Boundaries, They Are Not Necessarily Passed Along

In Bash, if:

~~~bash
file="/tmp/log files/app.log"
python3 show_args.py "$file"
~~~

then Python receives one argument `/tmp/log files/app.log`. Double quotes are used by Bash to prevent word splitting and unwanted filename expansion, and are then **removed** while preparing arguments.

If you omit quotes:

~~~bash
python3 show_args.py $file
~~~

Bash normally splits the variable value into multiple arguments wherever `IFS` delimiter characters appear. Thus `/tmp/log files/app.log` can become two elements. This is an **argument-preparation bug in the shell**, not a bug in the Python program.

## 5. How Bash Processes a Command Before Calling a Program

At a high level, Bash performs steps such as parsing, word expansion, syntactic quote removal, and redirection setup. For a simple command, the end result is the command name and the argument list used for execution.

Key mechanisms to recognize:

| Bash Mechanism | Example | Effect on Arguments |
| --- | --- | --- |
| Variable expansion | `"$dir"` | Passes variable value as one argument when double-quoted |
| Command substitution | `"$(pwd)"` | Uses command output as value; double quotes prevent word splitting |
| Globbing | `*.log` | Pattern can be expanded by the shell into multiple filenames |
| Word splitting | unquoted `$value` | Can turn a single value into multiple words |
| Quote removal | `"a b"` | Passes `a b` as one argument without syntactic quotes |
| Redirection | `> out.txt` | Configures streams, not ordinary arguments |

Example:

~~~bash
printf '<%s>\n' "one two"
printf '<%s>\n' one two
~~~

Output:

~~~text
<one two>
<one>
<two>
~~~

Both invoke `printf`, yet **the number of arguments** differs, producing different output.

### Single Quotes and Double Quotes

~~~bash
name="Lan Nguyen"

printf '%s\n' "$name"  # Expands variable; preserves spaces.
printf '%s\n' '$name'  # Prints literal $name.
~~~

In Bash, single quotes normally prevent expansions; double quotes allow certain expansions such as variables while protecting argument boundaries. Rules have exceptions and context-specific details; do not assume all quotes behave identically across every shell.

### Forwarding All Script Arguments with `"$@"`

Suppose you need a wrapper that forwards arguments intact to Git:

~~~bash
#!/usr/bin/env bash
set -euo pipefail
exec git "$@"
~~~

Save as `git-wrapper.sh` and invoke:

~~~bash
bash git-wrapper.sh -C "/home/lan/my project" status --short
~~~

In Bash:

- `"$@"` expands to **each positional parameter as a separate argument**, even when spaces are present; if there are no parameters, it produces zero arguments.
- `"$*"` inside double quotes normally joins parameters into **a single string**, so it cannot replace `"$@"` when boundaries must be preserved.
- Unquoted `$@` allows positional parameters to undergo word splitting and globbing again.
- `exec` here replaces the shell process with Git if launch succeeds; this is explained in detail in section 8.

**Useful rule:** A Bash wrapper forwarding all arguments to an external program should normally use `"$@"`, not `$*`.

## 6. How Does the Operating System Create Processes and Load Programs?

### POSIX/Linux: `fork`, `exec`, and `posix_spawn`

On Unix/Linux, the traditional model consists of two operations:

1. **`fork()`** creates a child process from the current process; parent and child continue execution from the corresponding point after the call. The OS manages resources and the parent/child relationship; memory details are typically optimized with copy-on-write.
2. **`execve()`** or another `exec`-family function **replaces the running program image** of the calling process with the new program image. This is not "creating another new PID"; when successful, the old code does not continue after `exec`.

Some APIs also provide **`posix_spawn()`** to launch new programs differently; shells or libraries may use different implementation strategies. Thus, saying "every external command always calls `fork` then `exec`" is a useful learning model, **not a mandatory rule for every shell, version, or operating system**.

~~~mermaid
flowchart TD
    A["Running shell (parent PID)"] --> B{"Need to run external program"}
    B --> C["Create child process context / spawn"]
    C --> D["Prepare argv, env, cwd, I/O streams"]
    D --> E["Load executable program"]
    E --> F["Run main / entry point"]
    F --> G["Exit with exit status"]
    G --> H["Shell can wait and read status"]
~~~

In the POSIX model, the execution call takes an **argument array** `argv` and **environment** `envp`. Standard streams and inheritable file descriptors are also part of the process context. `execve` does not search for program names along `PATH` by itself; helper functions like `execvp` or the shell's invocation layer perform that search.

### Windows: Process Launch and Native Command Lines

On Windows, the common API for launching a process is **`CreateProcessW`**. Unlike `execve` on POSIX, this API takes **a command-line string** for the new process. The target program or its runtime decides how to split that string into `argv`-style arguments.

This has important consequences:

- **Windows does not mandate a single `argv` parsing algorithm for all native programs.** Many C/C++ programs follow CRT rules, while applications built on other runtimes may parse differently.
- PowerShell must translate user-entered data into a command line for native programs; quoting/argument-passing behavior varies by PowerShell version and compatibility mode.
- A syntactically valid Bash command **does not automatically** translate to PowerShell, `cmd.exe`, or an application calling `CreateProcessW` directly.

The goal in cross-platform scripting is to **preserve argument boundaries** for each API/command host, rather than copying a raw text command line across different environments.

## 7. What Does a Child Program Inherit?

When creating a new process, besides the program path and argument list, the caller configures or lets the child inherit several context elements:

| Component | Role | How to Inspect |
| --- | --- | --- |
| **PID, PPID** | Process identity and parent/child relationship | `ps` on Unix; `Get-Process` in PowerShell |
| **Working directory (cwd)** | Base for resolving relative paths | `pwd`; `Get-Location` |
| **Environment variables** | Configuration info such as `PATH`, `HOME`, locale | `env`; `$env:PATH` |
| **argv** | Positional parameters and options | `sys.argv` in Python, program parameters |
| **stdin/stdout/stderr** | Standard communication channels | Redirection, pipelines |
| **Inheritable resources** | File descriptors/handles per configuration | Depends on process creation API |

Not **every shell variable** automatically becomes an environment variable:

~~~bash
local_value="only-in-shell"
export shared_value="available-to-children"

bash -c 'printf "local=%s shared=%s\n" "$local_value" "$shared_value"'
~~~

Without special configuration, `shared_value` is inherited by the child Bash process via the environment, while `local_value` remains an unexported shell variable.

Regarding `PATH`, remember two independent concerns:

1. **Finding the program:** when calling a short name like `git`, the shell or library locates the executable per its lookup rules, usually consulting `PATH`.
2. **Passing `PATH` to the program:** when `PATH` is present in the exported environment, the child process receives a copy of that value upon launch.

The same script may work when run from a terminal yet fail in cron, CI, or a service if those parent processes provide different environment variables and working directories. The solution is to explicitly set the required environment/cwd instead of assuming every runner reads the same interactive shell configuration.

## 8. Spawning a Child Process vs. Replacing the Process with `exec`

In Bash, the following two examples look similar yet follow different process models:

~~~bash
# Run an external program as an ordinary command.
git status --short
printf 'Returned to Bash\n'
~~~

The shell normally launches/waits for the external program and continues to `printf` once the command completes.

~~~bash
# Replace Bash itself with Git.
exec git status --short
printf 'This line does not run if exec succeeds\n'
~~~

When `exec git ...` succeeds, the Bash process executing `exec` **is replaced** by Git; the following `printf` never runs. If `exec` fails, Bash handles it according to shell rules and active options, so do not assume it always continues in the same way.

**Why use `exec` in a wrapper script?** Consider a script that just prepares the environment and launches the main application:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

export APP_MODE=production
exec python3 app.py "$@"
~~~

`exec` avoids keeping an extra Bash layer waiting outside when the main application can replace it directly. This is commonly useful in container entrypoints or supervisor processes, though the script must verify all setup steps before reaching `exec`.

### Important Exceptions to Know

- `cd` is a Bash builtin: it changes the directory of **the shell itself** so no external `cd` process is needed.
- `( cd /tmp; pwd )` runs in a **subshell environment**: directory changes do not affect the parent shell; in Bash, subshell implementation details may vary due to optimizations.
- `source file.sh` or `. file.sh` runs the contents in **the current shell** and can modify variables, functions, and the current directory.
- `bash file.sh` launches **a separate Bash process** to execute the script, so variable changes do not propagate back to the parent shell.

Running commands in a subshell, running an external program, and replacing a process with `exec` are three cases you must distinguish when reading scripts.

## 9. Passing Arguments Safely from Python

When a Python program needs to invoke a CLI, prefer passing an **argument list** to `subprocess.run`:

~~~python
import subprocess

repo_dir = "/home/lan/my project"

result = subprocess.run(
    ["git", "-C", repo_dir, "status", "--short"],
    check=True,
    capture_output=True,
    text=True,
)
print(result.stdout)
~~~

List elements correspond to distinct arguments. A path containing spaces remains **one element**, without needing shell quotes inside the Python string. `check=True` causes Python to raise `CalledProcessError` when the program returns a non-zero exit code; `capture_output=True` captures stdout/stderr for inspection.

If you want to control the working directory and environment:

~~~python
import os
import subprocess

env = os.environ.copy()
env["APP_MODE"] = "test"

completed = subprocess.run(
    ["python3", "worker.py", "--file", "data file.csv"],
    cwd="/opt/project",
    env=env,
    check=False,
    capture_output=True,
    text=True,
)

print("returncode:", completed.returncode)
print("stdout:", completed.stdout)
print("stderr:", completed.stderr)
~~~

This example assumes the machine has `python3`, `/opt/project`, and `worker.py`; substitute values matching your actual environment.

**Avoid** concatenating user input into a command string with `shell=True`:

~~~python
# Bug-prone and injection-vulnerable pattern: do not use with untrusted input.
import subprocess

user_path = "data file.csv"
subprocess.run("cat " + user_path, shell=True)
~~~

With string concatenation, spaces break argument boundaries; shell control characters like semicolons or `$()` can even be interpreted as extra commands. Using an argument list with `shell=False` (the default) when invoking external programs is the right choice for most tasks.

If you genuinely need shell pipelines or wildcards, design the invocation carefully; many pipelines can be replaced with language data-processing APIs or explicitly wired processes without executing user data as shell code.

## 10. Passing Arguments in PowerShell

PowerShell has its own command invocation syntax. To run an external program whose name is stored in a variable, use the **call operator `&`**:

~~~powershell
$program = 'git'
$repo = 'C:\Work\my project'

& $program -C $repo status --short
$exitCode = $LASTEXITCODE
Write-Output "Git exit code: $exitCode"
~~~

`$repo` is a string value, so spaces inside the path do not automatically create two PowerShell arguments. However, when calling **native applications**, details of how arguments and quotes are assembled and passed to Windows processes can vary across PowerShell versions. In modern PowerShell versions, `$PSNativeCommandArgumentPassing` affects native argument passing; Windows PowerShell 5.1 uses legacy handling. Test cases involving nested quotes, empty strings, or trailing backslashes on the exact target version.

### Forwarding an Argument List

PowerShell also supports **argument arrays**:

~~~powershell
$gitArgs = @('-C', 'C:\Work\my project', 'status', '--short')
& git @gitArgs
Write-Output "Exit code: $LASTEXITCODE"
~~~

Here `@gitArgs` *splats* array elements as arguments to the command, keeping code readable and the list structured. Do not confuse this with Bash `"$@"`: they belong to **two different languages**, even though both aim to preserve argument boundaries.

Note that `Start-Process` has `-ArgumentList`, but how it builds a command line for native applications follows its own rules. When passing complex values with spaces or quotes, understand how `Start-Process` joins parameters rather than assuming every `-ArgumentList` element is preserved identically to POSIX `argv`. In many cases, direct invocation with `&` and an argument array is easier to test.

### Exit Codes in PowerShell

After an **external program**, `$LASTEXITCODE` holds the most recent native exit code. `$?` is a Boolean reflecting whether the last pipeline succeeded per PowerShell's rules, so it does not directly replace `$LASTEXITCODE` when you need the integer code from a CLI.

For **cmdlets** (such as `Get-ChildItem`), PowerShell's error reporting differs from native programs: cmdlets can emit terminating or non-terminating errors, and `$LASTEXITCODE` does not measure cmdlet status.

## 11. Why Can Quoting Still Go Wrong?

Shell quotes **preserve argument boundaries**, yet the target program can still interpret a string as an **option** rather than data.

Suppose a user supplies a filename starting with `-`. If the CLI supports the `--` convention to end option parsing, you can write:

~~~bash
grep -n -- "$pattern" "$file"
~~~

`--` is received and handled by **grep**, not as a Bash operator. Some CLIs do not support `--`, in which case you must use tool-specific syntax or prefix a path appropriately so it is not mistaken for an option, such as `./-filename` on Unix.

### Common Errors and Causes

| Symptom | Possible Cause | How to Check / Fix |
| --- | --- | --- |
| Path with spaces becomes multiple parameters | Unquoted Bash variable | Use `"$path"`; inspect argument count |
| `*` expands into multiple files | Shell globbing | Quote when you want literal `*` |
| CLI treats filename `-a` as an option | CLI's own argument parser | Use `--` if supported |
| Script works in terminal but fails in CI | Different `PATH`, cwd, environment, permissions, or shell | Log environment and process state |
| Unexpected extra command executed | String concatenation executed through a shell | Use argument lists; avoid `eval` and `shell=True` with untrusted data |
| Native CLI arguments via PowerShell get misquoted | Version-specific argument passing behavior | Check `$PSVersionTable` and test with an argv-printing helper |
| Program runs and script stops continuing | `exec` replaced the process | Review the purpose of `exec`; remove `exec` if post-command work is needed |
| `command not found` error | Shell could not locate program | Check `PATH`, `command -v`, and absolute path |

**Do not** use `eval` to "fix" parameter passing when you already have an argument list. Parsing a string as shell code a second time typically introduces quoting bugs and injection risks.

## 12. Step-by-Step Practice

### Exercise A — Observing Argument Boundaries

Create `show_args.py`:

~~~python
import sys

print("Argument count after script name:", len(sys.argv) - 1)
for index, value in enumerate(sys.argv):
    print(index, repr(value))
~~~

Run in Bash:

~~~bash
python3 show_args.py one "two words" "*.log"
python3 show_args.py one two words *.log
~~~

**Observation:** The first command passes `two words` as a single element and keeps `*.log` literal. The second splits `two` and `words`; `*.log` may expand to matching filenames if any exist, or stay literal depending on globbing settings. The actual argument count depends on files in the current directory.

Next, test in PowerShell:

~~~powershell
python show_args.py one 'two words' '*.log'
~~~

Quoting syntax and wildcard expansion when calling native commands in PowerShell follow different rules than Bash. Inspect the **actual `sys.argv` output** rather than assuming habits from another shell apply.

### Exercise B — Observing Parent/Child Processes

On Linux or a Unix system supporting `ps`, try:

~~~bash
printf 'Shell PID: %s\n' "$$"
bash -c 'printf "Child Bash PID: %s\n" "$$"; printf "Parent PID: %s\n" "$PPID"'
~~~

PID values change across runs. On some shells or environments, execution optimizations can affect process details; this exercise mainly illustrates the concepts of **caller** and **called process**.

In PowerShell, you can inspect the current PID:

~~~powershell
Write-Output "PowerShell PID: $PID"
Get-Process -Id $PID
~~~

To inspect specific child processes on Windows, use appropriate process-monitoring tools or management APIs instead of inferring parent/child relationships from arbitrary PIDs.

### Exercise C — Comparing Program Invocation and Process Replacement

In Bash, test from **a separate script file**:

~~~bash
#!/usr/bin/env bash

printf 'Before\n'
exec echo "Running replacement program"
printf 'After\n'
~~~

The expected output includes `Before` and `Running replacement program`, but **not** `After` if `exec` succeeds.

Then edit it to:

~~~bash
#!/usr/bin/env bash

printf 'Before\n'
echo "Running ordinary command"
printf 'After\n'
~~~

This time `After` normally appears. Never run `exec` directly in an interactive shell you are using for important work: it can **replace the shell session itself**.

### Exercise D — Safe Automation Problem

You receive a user-provided path: `/tmp/user data.txt`. Write Python code that invokes an external CLI and passes this path as **one argument** without concatenating the command into a string.

One valid solution:

~~~python
import subprocess

input_path = "/tmp/user data.txt"

result = subprocess.run(
    ["wc", "-l", "--", input_path],
    check=True,
    capture_output=True,
    text=True,
)
print(result.stdout)
~~~

The `wc`, `-l`, and `--` example fits many Unix systems; do not assume `wc` is present on every Windows machine. On systems without `wc`, substitute an actual CLI that accepts appropriate arguments.

## 13. Key Takeaways

When a shell invokes a program, **the text typed by the user is not forwarded verbatim**: the shell parses and prepares the program name, argument list, streams, and environment per its grammar. The launched program then **interprets the arguments it received**. On POSIX, APIs typically provide `argv` as an array of strings; on Windows, native command-line passing and runtime argument splitting can differ.

For reliable automation, **preserve argument boundaries** (Bash: `"$@"`, quoted variables; Python: lists with `subprocess.run`; PowerShell: direct invocation and parameter arrays), establish `PATH`/cwd/environment explicitly, check exit codes, and use `exec` only when you truly intend to replace the process. When troubleshooting, distinguish **shell argument preparation**, **OS process creation**, and **CLI argument parsing** before making fixes.
