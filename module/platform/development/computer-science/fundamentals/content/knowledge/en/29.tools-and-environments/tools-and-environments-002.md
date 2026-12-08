# Terminal, Shell, Arguments, Exit Codes, and Environment Variables

When programming, we often open a command-line window to run programs, install libraries, run tests, manage files, or deploy applications. Behind that seemingly simple action lie several concepts: the **terminal** displays interaction, the **shell** parses commands, the operating system spawns **processes**, programs receive **arguments** and **environment variables**, and then report results via **exit codes** and data streams. Understanding these boundaries helps run commands accurately, diagnose errors, and design programs that are easy to automate.

This lesson belongs to the **Tools and Environments** chapter in **COMPUTER_SCIENCE_FUNDAMENTALS**. This knowledge connects computational thinking, string and number representation, conditional logic, and algorithms to how programs actually operate on the operating system, network, and databases.

After this lesson, learners will be able to:

- Distinguish terminals, shells, programs, and processes.
- Explain why a command line turns into a list of arguments and how the shell can alter the meaning of special characters.
- Use the current directory, absolute/relative paths, and locate commands via `PATH`.
- Distinguish standard input, standard output, and standard error; use pipes and redirection appropriately.
- Read and inspect a command's exit code and use it to control subsequent steps.
- Understand how environment variables are provided to child processes and how to configure them without leaking secrets.
- Identify fundamental differences between POSIX/Bash-style shells and PowerShell.
- Write small scripts with clear input validation, result checking, and error reporting.

## 1. How do terminal, shell, and program differ?

Three components frequently appear together yet play different roles:

| Component | Role | Examples |
| --- | --- | --- |
| **Terminal / terminal emulator** | Provides the interface for entering commands, displaying characters, scrolling, text selection, keyboard interaction | Windows Terminal, integrated terminal in VS Code, GNOME Terminal |
| **Shell** | Reads the command line, parses syntax, performs character expansions, manages redirection, and invokes programs | `sh`, Bash, Zsh, PowerShell |
| **Program** | Executes specific work from the received arguments and data | `git`, `python`, `node`, `curl`, custom-written applications |

In a typical interactive session:

~~~mermaid
flowchart LR
    U["User"] --> T["Terminal"]
    T --> S["Shell"]
    S --> P["Program / process"]
    P --> O["stdout / stderr / exit code"]
    O --> S
    S --> T
    T --> U
~~~

This is a conceptual diagram. On Unix operating systems, a terminal emulator and shell use mechanisms such as pseudo-terminals; actual input/output also depends on foreground process groups and how the OS controls the terminal. When connecting over SSH, the terminal renders on your local machine while the shell may be running **on the remote server**.

**A terminal is not a shell.** Switching from Bash to PowerShell inside the same terminal window changes command grammar, how variables are read, and how certain characters are handled, even though the window looks nearly identical.

**A shell is also a program.** The shell reads input, can invoke other programs, spawns child processes, waits for them to finish, and inspects their results.

### 1.1. Built-in commands and external programs

Some commands are shell **builtins**, such as `cd` in Bash or PowerShell. Others are standalone programs on disk, such as `git`.

Example in Bash:

~~~bash
type cd
type git
~~~

In PowerShell:

~~~powershell
Get-Command Set-Location
Get-Command git
~~~

Why is `cd` usually executed by the shell itself? Because **the current directory is state belonging to the shell process itself**. A child process cannot directly change its parent shell's current directory by calling a directory-change operation inside its own process.

## 2. How is a command processed?

Consider a command line in a POSIX-style shell:

~~~bash
python3 report.py --format csv --output "ket qua.csv"
~~~

General form:

~~~text
command_name  arg_1  arg_2  arg_3 ...
~~~

The shell reads the character line and applies shell language rules, including word splitting, recognizing special characters, performing expansions, setting up redirections, and locating the program to run. Afterward, the program is invoked with **a sequence of arguments**. It does not necessarily see the verbatim command line typed by the user.

For the example above, the Python program typically receives corresponding strings:

~~~text
argv[0] = "report.py"
argv[1] = "--format"
argv[2] = "csv"
argv[3] = "--output"
argv[4] = "ket qua.csv"
~~~

In Python, `sys.argv` begins with the script path/name (how the system records the name can vary). At the OS interface, a **process's** `argv[0]` is usually the name/path of the invoked executable. Therefore, distinguish a Python script's `sys.argv` from the argument array passed to the Python interpreter.

The double quotes around `"ket qua.csv"` **do not become part of the file name**; they tell the shell that the space lies inside a single argument.

### 2.1. Spaces and shell syntax

Example in Bash:

~~~bash
mytool --file "ho so.txt"
~~~

The two elements `--file` and `ho so.txt` are two separate arguments. If you omit the quotes:

~~~bash
mytool --file ho so.txt
~~~

then the shell may pass three arguments after the program name: `--file`, `ho`, and `so.txt`.

Parameter names are not necessarily interpreted the same way by every program. Whether `--file=abc`, `--file abc`, `-f abc`, or other forms are accepted is decided by the program's **command-line interface (CLI)**. The shell only converts tokens into arguments.

## 3. Command-line arguments: positional, options, and data

There are two common kinds:

- **Positional arguments:** position carries meaning, such as `git log` or a file name at the end of a command.
- **Options (flags):** typically start with `-` or `--`, such as `--verbose`, `--output result.txt`.

Example:

~~~bash
python3 convert.py input.json --output result.csv --verbose
~~~

The application might specify:

| Component | Meaning per CLI contract |
| --- | --- |
| `input.json` | Input file, required |
| `--output result.csv` | Output path |
| `--verbose` | Enable verbose logging |
| `--help` | Print usage instructions |
| `--` | Usually marks the end of options if supported by the program |

**The `--` convention is followed by many programs and argument-parsing libraries**, not a guarantee that every command supports it.

If you need to pass a file name starting with a dash, `--` can separate data from flags:

~~~bash
# For programs that support the -- marker.
mytool -- --strange-filename
~~~

If not supported, you can use an explicit path like `./-data.txt` in Unix environments and consult the program's documentation. Avoid letting untrusted data be interpreted as control options.

### 3.1. Demonstrating argument reception in Python

~~~python
# args_demo.py
import sys

print("Number of sys.argv elements:", len(sys.argv))
for index, value in enumerate(sys.argv):
    print(index, repr(value))
~~~

When run using Bash:

~~~bash
python3 args_demo.py --name "Nguyen Van A"
~~~

typically prints:

~~~text
Number of sys.argv elements: 3
0 'args_demo.py'
1 '--name'
2 'Nguyen Van A'
~~~

This is a simple example to see argument boundaries. For CLIs with multiple parameters, use an argument parser such as `argparse` (Python), and define errors for missing arguments, wrong types, or unsupported flags.

### 3.2. Arguments differ from standard input

A program can receive:

1. Arguments to specify **what to do**.
2. Data from **stdin** to process, especially when reading long data or passing through a pipeline.
3. **Environment variables** to receive process configuration.

For example, `mytool --mode strict` uses arguments to choose operating mode; JSON data may arrive via stdin, while a service endpoint may arrive via an environment variable. Each channel has a different purpose and security boundary.

## 4. Shell expansion before running a program

Some characters are not sent verbatim to the program because the shell treats them as syntax.

In Bash or POSIX shells, for example:

~~~bash
echo "$HOME"
echo '*.txt'
echo *.txt
~~~

Meaning:

- `"$HOME"`: the shell replaces `$HOME` with the variable's value, while double quotes preserve the value as **one argument**.
- `'*.txt'`: single quotes keep the asterisk literal, so the program usually receives the string `*.txt`.
- `*.txt`: the shell may expand this into names of matching files in the current directory.

The result of a glob pattern when no files match **differs across shells/configurations**; for example, Bash by default may keep the pattern literal. Never write critical scripts relying on unspecified behavior.

### 4.1. Single quotes and double quotes

In Bash:

| Expression | Role |
| --- | --- |
| `'text $HOME'` | Preserves characters inside literally, no variable expansion |
| `"text $HOME"` | Expands variables while preserving whitespace within one word |
| `"$filename"` | Uses the file name value as a single argument |
| `$(command)` | Runs command substitution and uses its output as part of the command |
| `\` before a special character | Typically used to escape one character depending on context |

Example:

~~~bash
name="An Binh"

printf '%s\n' '$name'
# Prints literally: $name

printf '%s\n' "$name"
# Prints: An Binh
~~~

**Important rule:** in Bash/POSIX scripts, you should usually write `"$variable"` when passing **one string** as **one argument**.

Example:

~~~bash
file="bao cao 2026.csv"

cat "$file"   # A single path containing spaces.
cat $file     # Can be split into multiple arguments.
~~~

This advice does not mean every variable must be quoted in every syntax construct. Operators, arrays, arithmetic expressions, and special constructs have their own rules; what matters is understanding **how many words** the shell expands an expression into.

### 4.2. Command substitution and the risk of unintended execution

In Bash:

~~~bash
today=$(date +%Y-%m-%d)
printf 'Date: %s\n' "$today"
~~~

The shell **actually executes** `date` and substitutes its stdout into the expression. Double quotes do not turn `$(...)` into literal text; it is still executed.

When entering commands taken from documentation or untrusted sources, inspect special characters such as `$(...)`, backticks, `;`, `|`, `&&`, and `>` because they can execute additional programs or modify files unexpectedly.

## 5. Current directory and paths

The **current working directory (CWD)** is the process's current directory. The CWD determines how many relative paths are resolved.

POSIX example:

~~~bash
pwd
cd project
ls
~~~

PowerShell example:

~~~powershell
Get-Location
Set-Location .\project
Get-ChildItem
~~~

Suppose the CWD is `/home/student/project`:

| Path | Interpretation |
| --- | --- |
| `src/main.py` | `/home/student/project/src/main.py` |
| `./src/main.py` | Also in the current directory, with `./` prefix |
| `../notes.txt` | File in the parent directory `/home/student/notes.txt` |
| `/etc/hosts` | Absolute path on Unix systems |
| `~` (in appropriate shell context) | The user's home directory |

On Windows, paths can include a drive letter like `C:\Projects\demo`; PowerShell uses commands such as `Get-Location` and works with Windows paths. Do not manually concatenate `/` and `\` in cross-platform code when the language's path library handles it accurately.

### 5.1. Why does running a file by bare name fail?

In Bash or PowerShell, command names are searched in locations according to command resolution rules. The current directory **does not necessarily lie in the search path**. In typical environments, calling a local script may require:

~~~bash
./my-script.sh
~~~

or:

~~~powershell
.\my-script.ps1
~~~

How it runs depends not only on the path: whether the file has execute permission, whether the interpreter exists, and the environment's execution policy also take effect.

## 6. Three standard streams: stdin, stdout, and stderr

Command-line programs usually work with three logical channels:

| Channel | Common descriptor number on Unix | Role |
| --- | ---: | --- |
| **stdin** | 0 | Input data |
| **stdout** | 1 | Normal output results |
| **stderr** | 2 | Error or diagnostic messages |

Example in Python:

~~~python
import sys

text = sys.stdin.readline().rstrip("\n")
print("Received:", text)
print("Diagnostic message", file=sys.stderr)
~~~

A program can read from the keyboard when stdin is connected to a terminal, or read data from a file/pipeline when stdin is redirected. Similarly, stdout can appear on screen or be directed into a file.

**Exit codes are not inside stdout/stderr.** A program can print "success" yet exit with a non-zero code; or print nothing yet finish successfully. Shells and automation tools must check both data and status.

### 6.1. Redirection in Bash/POSIX

~~~bash
# Read data from a file into stdin:
mytool < input.txt

# Write stdout to a file, overwriting old contents:
mytool > output.txt

# Append stdout:
mytool >> output.txt

# Write stderr to a file:
mytool 2> error.log

# Write both stdout and stderr to the same file:
mytool > combined.log 2>&1
~~~

In the last command, the redirection order **matters**: redirect stdout to the file first, then send stderr to the same destination. Writing `mytool 2>&1 > combined.log` can leave stderr pointing at stdout's earlier destination before stdout is redirected to the file; the two commands are not equivalent.

Do not redirect over an important file with `>` without checking whether old contents may be overwritten. If output must be saved safely, design a step that writes a temporary file and replaces the target via an appropriate workflow.

### 6.2. Pipes: turning output into input

In Bash:

~~~bash
printf 'apple\nbanana\napricot\n' | grep '^a'
~~~

`printf` outputs three lines; `grep` selects only lines starting with `a`, so the output is:

~~~text
apple
apricot
~~~

The `|` character creates a **pipeline**: the stdout of the preceding command becomes the stdin of the following command. By default, stderr does not automatically enter the pipe like stdout, unless explicitly redirected.

This illustrates the principle of **composability**: many small programs, each doing one thing clearly, can be combined into a larger workflow without modifying their source code directly.

### 6.3. PowerShell has an object pipeline

PowerShell has a similar pipe syntax, but in many situations passes **.NET objects** between cmdlets:

~~~powershell
Get-Process | Where-Object { $_.CPU -gt 10 } |
    Select-Object ProcessName, CPU
~~~

Do not assume PowerShell pipelines are always byte streams like pipelines between native Unix programs. When communicating between cmdlets and native programs, PowerShell applies text-conversion rules; exact results depend on the PowerShell version and how commands are invoked.

## 7. Running and waiting for commands

When a shell launches an external program, the operating system provides that process with:

- The program to execute.
- The list of arguments.
- The environment (relevant environment variables).
- The current directory, input/output streams, and allocated resources.
- Process identity and permissions according to the platform.

Normally, the shell waits for a foreground program to finish and receives its status. You can run a job in the background if supported by the shell; for example, in Bash:

~~~bash
long_task &
pid=$!
wait "$pid"
printf 'Status: %s\n' "$?"
~~~

`$!` in Bash stores the PID of the most recently created background job; `wait` waits for and returns the completion status of the awaited job. A background process can still share stdout/stderr and print to the terminal; running in the background **does not mean** complete isolation.

In server applications, process lifecycle management is usually handled by a service manager, container orchestrator, or deployment workflow. Do not rely on keeping a terminal window open forever to run a production service.

## 8. What is an exit code/status?

When a program finishes, it typically returns an **exit status code** to its parent process. This is an important channel for automation tools to know whether the step just executed succeeded.

By common convention on Unix and across many CLI tools:

- **0:** success according to the program's contract.
- **Non-zero:** an outcome not considered normal success; the specific code must be read in the documentation.

Example:

~~~bash
python3 build.py
printf 'Exit code: %s\n' "$?"
~~~

In Bash/POSIX, the special variable **`$?`** holds the status of the most recently completed pipeline/command. Because a new command updates this status, you must read or save it **immediately after the command being monitored**:

~~~bash
python3 build.py
status=$?
printf 'Build exit code: %s\n' "$status"
~~~

If another command is inserted before capturing `$?`, the result will be the status of that newer command rather than the build.

### 8.1. Exit codes are not error messages

A program might print an error to stderr yet return code 0 due to an implementation bug; or print info to stdout and return code 1 because a business rule was not satisfied. **Do not rely on log wording to determine success** if the CLI defines an exit code contract.

Some familiar examples:

| Situation | Typical status | How to interpret |
| --- | --- | --- |
| `true` in POSIX shell | 0 | Command intentionally succeeds |
| `false` in POSIX shell | 1 | Command intentionally fails |
| `grep` finds matching lines | 0 | Match found |
| `grep` finds no matching lines | 1 | Not found, not necessarily a system error |
| `grep` encounters read/option error | Usually 2 | Error performing the operation |
| Compiler encounters syntax error | Non-zero | Build failed |
| Program interrupted by Ctrl+C | Often 130 in Bash | Shell convention code, depends on environment |

Codes **126** (not executable) and **127** (command not found) usually carry special meaning in POSIX-style shells. Code **128 + signal number** is a common representation when a program is terminated by a signal on Unix, though details depend on the shell/OS. On Windows, process exit codes follow different conventions; do not impose the Unix table on every tool.

**A non-zero code does not always mean a software bug.** With `grep`, code 1 can be a valid answer to the question "are there any matching lines?" Test pipelines must interpret exit codes according to **each command's semantics**.

### 8.2. Setting exit codes in your own script

Python script example:

~~~python
# check_file.py
import argparse
import pathlib
import sys

parser = argparse.ArgumentParser()
parser.add_argument("path")
args = parser.parse_args()

path = pathlib.Path(args.path)
if not path.is_file():
    print(f"ERROR: file does not exist: {path}", file=sys.stderr)
    sys.exit(2)

print(f"OK: {path}")
sys.exit(0)
~~~

If the file does not exist, the script writes a diagnostic message on **stderr** and returns code 2. On success, it prints a message on **stdout** and returns code 0. This is an **illustrative convention defined by the script**; not every application is required to use code 2 for a missing file.

A good CLI contract should document stable exit codes. You do not need hundreds of hard-to-remember codes; use a small set of clearly categorized codes and provide structured detailed messages when needed.

## 9. Controlling flow with exit codes

In POSIX/Bash shells, status codes can determine subsequent steps.

### 9.1. `if`, `&&`, `||`

~~~bash
if python3 check_file.py report.csv; then
    printf 'Valid input\n'
else
    printf 'Please check the path again\n' >&2
fi
~~~

In `if`, the shell evaluates **command status**: code 0 is a true condition, and non-zero is a false condition per shell convention. There is no need to compare printed output strings.

~~~bash
npm test && npm run build
~~~

The build command runs **only if** `npm test` succeeds.

~~~bash
mkdir -p reports || exit 1
~~~

With POSIX syntax, the part after `||` runs when the preceding command fails. This example assumes `mkdir` and `exit` are valid in the corresponding context.

### 9.2. Differences among `;`, `&&`, and `||`

| Bash/POSIX syntax | Meaning |
| --- | --- |
| `A; B` | Run A, then run B regardless of what code A returns |
| `A && B` | Run B only if A succeeds |
| `A || B` | Run B only if A fails |
| `if A; then B; else C; fi` | Branch according to the exit status of A |

A dangerous deployment pipeline might look like:

~~~bash
run_tests
deploy
~~~

Without checking status, `deploy` still runs when tests fail. Writing it explicitly is safer:

~~~bash
if run_tests; then
    deploy
else
    printf 'Tests failed; stopping deployment\n' >&2
    exit 1
fi
~~~

Depending on the CI/CD framework, a step may stop the job based on its own exit code handling; do not assume every system will stop properly if a script intentionally masks status codes.

### 9.3. Be careful with `set -e`

In many Bash scripts, people write:

~~~bash
set -e
~~~

to instruct the shell to exit in certain failure cases. However, **`set -e` has exceptions and subtle semantics** inside `if`, `while`, pipelines, `&&`/`||` chains, command substitutions, and across different shells. Do not treat it as a complete error-handling mechanism.

For critical operations, writing **explicit failure checks** is easier to verify:

~~~bash
if ! python3 verify.py; then
    printf 'Verification failed\n' >&2
    exit 1
fi
~~~

Note that `!` negates the evaluated status, so when you need to preserve the **original error code**, use an `if ... else` branch and capture `$?` inside the `else` block, or record the status before using the negation operator.

## 10. Pipeline exit codes and `pipefail`

In Bash/POSIX, the status of a **pipeline** defaults to the status of **the last command**, unless a shell option alters this calculation. Thus:

~~~bash
false | cat
printf 'Pipeline status: %s\n' "$?"
~~~

In default mode, `cat` can succeed and the pipeline returns **0**, even though the first command `false` returned **1**. This is dangerous when an important earlier step fails while the final command still finishes cleanly.

Bash supports:

~~~bash
set -o pipefail
~~~

When enabled, the pipeline status is the non-zero code of **the rightmost failing command**, or 0 if all succeed. Example:

~~~bash
set -o pipefail
false | cat
status=$?
printf 'Pipeline status: %s\n' "$status"
~~~

In this example, the pipeline status is 1.

**`pipefail` is not part of POSIX `sh`**, so do not assume it works in every shell. If Bash is required, declare Bash as the script's interpreter; if POSIX `sh` compatibility is required, design error-checking flow for POSIX instead of copying Bash syntax directly.

### 10.1. Status of each pipeline element

Bash has a special array `PIPESTATUS` containing the status of each command in the **most recent** pipeline:

~~~bash
false | true | false
statuses=("${PIPESTATUS[@]}")
printf 'First=%s Second=%s Third=%s\n' \
    "${statuses[0]}" "${statuses[1]}" "${statuses[2]}"
~~~

You must **copy the array immediately**: running another command replaces the previous status array. This is **Bash** syntax, not a POSIX `sh` array.

## 11. What is an environment variable?

**Environment variables** are name–value pairs supplied to a process's execution environment, commonly represented as strings. They frequently carry runtime configuration, tool paths, locale settings, service endpoints, or references to secrets.

Examples:

| Name | Common role |
| --- | --- |
| `PATH` | List of directories searched for programs |
| `HOME` | User home directory on many Unix systems |
| `USER` / `USERNAME` | Username information depending on platform |
| `LANG`, `LC_ALL` | Locale settings affecting processing/display |
| `TZ` | Time zone convention when supported by applications |
| `APP_ENV` | Application environment: development, test, production |
| `DATABASE_URL` | Database connection address (may contain sensitive info) |
| `LOG_LEVEL` | Logging verbosity level |

Not every variable in this table exists on every platform. Names and formats depend on the operating system, shell, and application. **Environment variables are not automatically validated**; the program must define how to read them, their types, defaults, and behavior when missing.

### 11.1. Shell variables vs. exported variables

In Bash/POSIX:

~~~bash
message="hello"
printf '%s\n' "$message"
~~~

Here `message` exists in the shell, but a child program **does not yet receive** it via the environment unless it is exported.

~~~bash
export message
python3 -c 'import os; print(os.environ.get("message"))'
~~~

Once exported, child programs launched afterward can receive the value of `message`.

You can create and export in one step:

~~~bash
export APP_ENV=development
~~~

Or supply a variable for **a single command** in POSIX shell syntax:

~~~bash
APP_ENV=test python3 app.py
~~~

This inline prefix assignment has no direct syntactic equivalent in PowerShell 5.1; PowerShell syntax is covered in a later section.

### 11.2. Environment propagates from parent to child

~~~mermaid
flowchart TD
    P["Parent shell: APP_ENV=test"] --> C["Launch child program"]
    C --> E["Child process receives environment copy"]
    E --> M["Child can modify its own environment"]
    M -. "Does not modify parent's environment" .-> P
~~~

On ordinary systems, when a process creates a child process, it supplies an initial set of environment variables based on the parent's environment, possibly with adjustments. Afterward, each process manages its own environment. **A child cannot directly alter its parent process's environment variables by assigning variables inside the child.**

Therefore, running a script as a child process does not make variables exported inside the script become variables of the open shell. If you want a script to modify the current shell's state, syntax like `source` (Bash) or `.` in POSIX shells serves that purpose, though **only trusted content should be sourced** because the code executes in the current shell's context.

### 11.3. Reading variables in Python

~~~python
import os

app_env = os.environ.get("APP_ENV", "development")
print("Environment:", app_env)
~~~

`os.environ.get()` returns the string value if present, or the default if absent. The value `""` (empty string) differs from **the variable being absent**; check explicitly if distinguishing them is required.

### 11.4. Do environment variables have data types?

On many platforms, environment variables are represented as **strings**. If `PORT=8080`, the application does not automatically receive the integer 8080; it receives a string and must parse it.

Python example:

~~~python
import os

raw = os.environ.get("PORT", "8080")
if not raw.isdecimal():
    raise ValueError("PORT must be an unsigned integer")

port = int(raw)
if not 1 <= port <= 65535:
    raise ValueError("PORT is outside 1..65535")
~~~

Even when a value parses as a number, you must still validate **valid range**, units, and meaning. Do not let configuration mistakes surface late as "cannot open port" when they can be caught at startup.

## 12. Scope, lifetime, and where environment variables are stored

Not every way of setting a variable has the same scope:

| Provisioning method | Typical scope | When it expires |
| --- | --- | --- |
| Unexported shell variable assignment | Current shell | When shell exits / variable is unset |
| `export NAME=value` | Shell and subsequently launched child processes | When shell exits or variable changes |
| `NAME=value command` (POSIX) | The invoked command and its child environment | When command finishes |
| Set in a CI job | Job/step per CI configuration | When the granted scope ends |
| Set in a container | Container processes per runtime config | When container is replaced/recreated |
| Deployment secret store | Authorized processes | Per provisioning/rotation lifecycle |

Always ask: **who provides the variable, who can read it, when is it provided, does it propagate to child processes, and could it be written into artifacts/logs?**

### 12.1. Unsetting variables and avoiding stale values

In Bash/POSIX:

~~~bash
unset APP_ENV
~~~

This removes the variable from the **current shell**. It does not revoke values already copied into running child processes. For an exposed secret, `unset` does not replace proper **revocation and rotation**.

In PowerShell:

~~~powershell
Remove-Item Env:APP_ENV
~~~

If using default configuration, the program must clearly specify: is a missing variable allowed to fall back to a default, or must it fail? Never set a default production password.

## 13. `PATH`: how the shell finds programs

When you enter a command like `python3`, the shell must determine which program to run. One common source is the **`PATH`** variable, containing directories where the system searches for executables. A shell may prioritize builtins, aliases, functions, or previously hashed commands before searching executables; details depend on the shell.

On many Unix systems, directories in `PATH` are separated by **`:`**:

~~~bash
printf '%s\n' "$PATH"
command -v python3
type python3
~~~

On Windows, directories in `PATH` are typically separated by **`;`**. In PowerShell:

~~~powershell
$env:PATH
Get-Command python
~~~

You cannot take Unix `PATH` syntax verbatim for Windows.

### 13.1. Adjusting `PATH` when needed

Bash/POSIX example:

~~~bash
export PATH="$HOME/.local/bin:$PATH"
~~~

This prepends a directory to the **front** of the list. Order matters: if multiple directories contain commands with the same name, the one found first may be chosen. Ensure the added directory is **trusted** and cannot be written to by unauthorized users.

In PowerShell, an example of prepending a directory to `PATH` for the **current PowerShell process**:

~~~powershell
$env:PATH = "C:\Tools;" + $env:PATH
~~~

This does not permanently alter the user's or system-wide `PATH`.

### 13.2. Never trust a command name blindly

On machines with multiple Python/Node/Java versions, the same name `python` can point to different binaries. When behavior looks strange, check:

- Which shell is running?
- Which executable will the shell resolve?
- What version is the chosen program?
- Have `PATH` or aliases/functions been altered?
- Does the current directory affect configuration files or inputs?

Using an explicit path to a tool or a project version-management mechanism can reduce ambiguity in build environments.

## 14. Configuring applications with environment variables

Environment variables are often suitable for supplying **settings that vary by runtime location**, while keeping source code unchanged.

For example, a web service might need:

| Variable | Expected type | Rules |
| --- | --- | --- |
| `APP_ENV` | Enum string | `development`, `test`, `production` |
| `PORT` | Integer | 1–65535 |
| `DATABASE_URL` | URL | Required, right database type and security policy |
| `LOG_LEVEL` | Enum | `debug`, `info`, `warn`, `error` |
| `REQUEST_TIMEOUT_MS` | Integer | 100–60000 milliseconds |

Design a clear **configuration contract**:

1. Variable name and meaning.
2. Data type after parsing, measurement unit, and valid range.
3. Whether the variable is required or has a default.
4. How the system reacts when missing or invalid.
5. Which variables are sensitive and which provisioning sources are allowed.
6. When changes take effect: before startup, on restart, or reloadable.

Checking that `PORT` is a string of digits is not enough: `99999` is still outside typical TCP/UDP port ranges. Likewise, `REQUEST_TIMEOUT_MS=5` might be misunderstood as 5 seconds if the author forgets the millisecond unit.

### 14.1. `.env` is not a default feature of every shell

Many projects include `.env` or `.env.example` to list configuration. However, **not every shell or runtime automatically reads `.env` files**. Loading them depends on the launcher, library, or runtime version chosen.

Example template containing only non-sensitive development values:

~~~dotenv
APP_ENV=development
PORT=3000
LOG_LEVEL=debug
REQUEST_TIMEOUT_MS=5000
~~~

You can commit `.env.example` in Git as guidance, while real `.env` files containing secrets must be handled separately per security procedures. **Do not assume `source .env` parses every dotenv format properly**: a dotenv file does not necessarily follow shell syntax, and `source` executes contents as code inside the current shell.

### 14.2. Secrets do not become safe merely by living in environment variables

Environment variables can hold tokens or passwords, yet still carry risks:

- Printed into logs or debug output.
- Included in error reports, crash dumps, screens, or screenshots.
- Inherited by child processes that do not need access.
- Recorded in CI configs, scripts, or shell history if typed directly.
- Readable by tools with process-inspection privileges in some environments.

Supply secrets through a secret manager or deployment-platform support, restrict access permissions, and mask values when logging. Environment variables are **a configuration channel**, not a comprehensive secret security system.

Also distinguish: **command-line arguments** may appear in process listings or logs, while secrets in environment variables may be read by process-inspection mechanisms with appropriate privileges. Do not claim any single delivery method is unconditionally secure.

## 15. Bash/POSIX and PowerShell: similar names, different grammar

Commands can look alike across terminals yet be processed differently by each shell. For instance, **Windows PowerShell 5.1** has a different language and pipeline from Bash; PowerShell 7 also has changes compared to PowerShell 5.1 when invoking native programs.

| Need | POSIX shell / Bash | PowerShell |
| --- | --- | --- |
| View current directory | `pwd` | `Get-Location` |
| Change directory | `cd project` | `Set-Location .\project` |
| List items | `ls` | `Get-ChildItem` |
| Read environment variable | `printf '%s\n' "$APP_ENV"` | `$env:APP_ENV` |
| Set shell variable | `APP_ENV=test` | `$env:APP_ENV = 'test'` |
| Provide to child process | `export APP_ENV=test` | `$env:APP_ENV = 'test'` then invoke program |
| Remove environment variable | `unset APP_ENV` | `Remove-Item Env:APP_ENV` |
| Check if command exists | `command -v python3` | `Get-Command python` |
| Did last command succeed? | `$?` is numeric status code | `$?` is Boolean value of last PowerShell operation |
| Native program exit code | `$?` immediately after command | `$LASTEXITCODE` |
| Run local file | `./script.sh` | `.\script.ps1` (subject to execution policy) |

This table describes **common behavior**, not an exact syntax substitution guide: `ls` in PowerShell 5.1 may be an alias for `Get-ChildItem`, yet its parameters, output objects, and filtering differ from Unix `ls`.

### 15.1. Reading exit codes in PowerShell

Example:

~~~powershell
& python .\check_file.py .\report.csv

$code = $LASTEXITCODE
Write-Output "Exit code: $code"

if ($code -ne 0) {
    Write-Error "The check failed."
    exit $code
}
~~~

In PowerShell:

- `$LASTEXITCODE` usually holds the exit code of the most recently run **native** program. Capture it immediately after the command being evaluated.
- `$?` is a **Boolean** indicating whether the most recent operation succeeded as evaluated by PowerShell. It is not the numeric code of every program.
- Cmdlets may report errors via *error records* or exceptions; catching and halting errors depends on PowerShell error handling, such as `-ErrorAction Stop` where appropriate.
- Do not use `$LASTEXITCODE` to infer the status of a **cmdlet** just executed, because it may still hold the value from an earlier native program.

For reliable PowerShell steps, distinguish **native programs** from **cmdlets** and check the appropriate error channel.

### 15.2. Quoting and invoking paths in PowerShell

Bash and PowerShell both have single and double quotes, yet **not all rules are identical**.

PowerShell example:

~~~powershell
$name = 'Lan Anh'

Write-Output '$name'
# Prints literally: $name

Write-Output "$name"
# Prints: Lan Anh
~~~

When the path to a program contains spaces, PowerShell uses the **call operator `&`**:

~~~powershell
& "C:\Program Files\Example\tool.exe" --help
~~~

This is an illustrative example and does not assert that the path exists. For native commands with special argument syntax, consult documentation for the **PowerShell version** in use rather than copying Bash escaping patterns.

### 15.3. `cmd.exe` is also different

Windows Command Prompt (`cmd.exe`) uses syntax like `%PATH%`, `set NAME=value`, and `%ERRORLEVEL%` in many contexts; these **are not PowerShell syntax**. When documentation says "open a terminal on Windows," you still need to know whether the actual shell is `cmd`, Windows PowerShell, or PowerShell 7.

## 16. Writing predictable command-line scripts

For repetitive operations, scripts turn manual workflows into testable programs.

### 16.1. A POSIX script reading arguments and returning clear codes

Example script `count-lines.sh`, assuming `/bin/sh` and the `wc` utility are available:

~~~sh
#!/bin/sh

# Require variables to be initialized.
set -u

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s FILE\n' "$0" >&2
    exit 64
fi

input=$1

if [ ! -f "$input" ]; then
    printf 'Input is not a regular file: %s\n' "$input" >&2
    exit 2
fi

if ! wc -l < "$input"; then
    printf 'Failed to read input: %s\n' "$input" >&2
    exit 1
fi
~~~

Explanation:

- `#!/bin/sh` is the **shebang** specifying the interpreter on supporting systems.
- `$0` is usually the name/path used to invoke the script; `$#` is the number of positional arguments.
- `$1` is the first positional argument.
- `"$input"` preserves paths containing spaces.
- `>&2` sends messages to stderr.
- `exit 64`, `exit 2`, `exit 1` represent errors defined by **the script itself**.
- `wc -l < "$input"` reads data via stdin and prints the count of newline characters; a file whose last line lacks a trailing newline may report one fewer than the lines visible in an editor.

The codes 64, 2, and 1 are merely illustrative choices in this CLI contract; another program may use a different code table.

On Unix systems, if run directly via `./count-lines.sh`, the file usually needs execute permission; if run via `sh count-lines.sh`, the shell reads the file as input to the interpreter. Invocation method and permissions must match the environment.

### 16.2. Preserving the argument list with `"$@"`

In POSIX shells, `"$@"` expands to **each positional argument**, preserving boundaries:

~~~sh
#!/bin/sh

printf 'Number of args: %s\n' "$#"

for arg in "$@"; do
    printf 'Argument: <%s>\n' "$arg"
done
~~~

Unlike unquoted `$*` or unquoted `$@`, `"$@"` prevents arguments containing spaces from being split again unexpectedly. This is the safe way for a script to forward received arguments to another program:

~~~sh
some_command "$@"
~~~

File names beginning with `-` still need proper handling by the target tool using `--` or explicit path rules, as discussed in section 3.

### 16.3. Use `bash` when Bash features are genuinely needed

Features like **Bash arrays** and `pipefail` are not required by POSIX `sh`. If a script uses those capabilities, declare the appropriate interpreter:

~~~bash
#!/usr/bin/env bash

set -o pipefail
printf 'Shell: Bash\n'
~~~

`#!/usr/bin/env bash` depends on finding Bash via `PATH`; it does not guarantee a specific Bash version. In critical build environments, also specify the shell and tool versions used.

## 17. Designing a CLI with a clear contract

A command-line tool should publish at minimum:

- **Syntax and required parameters:** names, order, types, and usage.
- **Options:** default values, effects, and conflicts between flags.
- **Input/output data:** whether it uses stdin/stdout or files; formats and encoding.
- **Exit codes:** what 0 means, and what key error codes signify.
- **Environment variables:** names, types, validation rules, and precedence relative to arguments.
- **Side effects:** creating/deleting/overwriting files, making network requests, updating databases.
- **Error-handling policy:** stable messages without leaking tokens or sensitive data.
- **Platform compatibility:** whether Bash, sh, PowerShell, or specific tool versions are needed.

Example contract for a hypothetical command `grade-report`:

~~~text
grade-report --input PATH [--output PATH] [--format csv|json]

Input:
  --input: required UTF-8 file path.
  --output: output file; if omitted, writes to stdout.
  --format: csv or json; default csv.
Environment:
  LOG_LEVEL: debug|info|warn|error; default info.
Exit:
  0: success.
  2: invalid arguments or input data.
  3: unable to read/write file.
stdout:
  report data, or empty when --output is used.
stderr:
  diagnostics and error messages, containing no secrets.
~~~

This is an **illustrative** specification, not an implemented program. Separating stdout for data and stderr for logs allows users to pipe stdout without diagnostic notices interfering.

If a CLI parameter and an environment variable both control `LOG_LEVEL`, document the precedence rule, such as "CLI argument overrides environment variable, which overrides default." Never leave users guessing.

## 18. Invoking programs safely: avoiding shell injection

**Shell injection** happens when untrusted data is concatenated into a command string and then parsed by a shell as control syntax.

**Unsafe** Python example:

~~~python
import subprocess

user_pattern = input("Search: ")
subprocess.run(
    f"grep {user_pattern} records.txt",
    shell=True,
)
~~~

User input can contain spaces, options, or special shell characters like `;`, `|`, and `$()`, causing the program to perform unintended actions. The risk comes from **mixing data with shell syntax**.

A safer way is passing an **explicit argument list**:

~~~python
import subprocess

user_pattern = input("Search: ")
result = subprocess.run(
    ["grep", "-F", "--", user_pattern, "records.txt"],
    capture_output=True,
    text=True,
    check=False,
)

if result.returncode == 0:
    print(result.stdout, end="")
elif result.returncode == 1:
    print("No matching lines.")
else:
    print("Search failed.", file=__import__("sys").stderr)
    raise SystemExit(result.returncode)
~~~

In this example:

- By default `subprocess.run` does not use a shell, so elements in the list are **arguments**, not parsed as a shell command line.
- `-F` tells `grep` to search for a fixed string instead of a regular expression.
- `--` marks the end of options for programs supporting this convention; data starting with `-` will not be interpreted as flags.
- Code 1 from `grep` is treated as **no matches**, while codes other than 0/1 are checked as errors per contract.

This example uses the `grep` program with those options, suited for Unix environments; pure Windows PowerShell may not have native `grep`. Do not confuse "using an argument list" with complete security: you must still validate input files, permissions, and other trust boundaries.

### 18.1. Avoid `eval` on external data

The `eval` statement in many shells interprets strings as **new command code**. It makes separating data from syntax difficult and dangerous, especially when strings originate from users, environment variables, or external APIs.

When behavior needs configuration, use defined data structures and control branches; when running programs, pass arguments through a proper process-spawning API instead of assembling shell command strings.

### 18.2. Environment variables are also untrusted data

A process may run in a context where `PATH`, `HOME`, `PYTHONPATH`, `NODE_OPTIONS`, or other variables are not as expected. Environment variables can affect how a program loads libraries or locates executables. Never assume a variable's value is trustworthy merely because it "comes from the environment."

For privileged tasks, control the **set of variables passed**, use explicit paths/tools, and avoid forwarding unnecessary variables from untrusted contexts into child processes.

## 19. Real-world scenario: a failing test job

Suppose a Node.js project has two steps: **running tests** and **building**. Initially the team writes:

~~~sh
npm test
npm run build
printf 'Job done\n'
~~~

Problem: if `npm test` fails, the next two steps can still run. Printing "Job done" **does not mean** the whole job succeeded. If the script finishes right after `printf` succeeds, the final exit code may be **0**, masking the earlier test failure.

A clearer version:

~~~sh
#!/bin/sh

if npm test; then
    printf 'Tests passed\n'
else
    code=$?
    printf 'Tests failed (exit %s)\n' "$code" >&2
    exit "$code"
fi

if npm run build; then
    printf 'Build passed\n'
else
    code=$?
    printf 'Build failed (exit %s)\n' "$code" >&2
    exit "$code"
fi
~~~

**Why is this better?**

1. The job only builds after tests pass.
2. Failure status is returned to the CI system instead of only printing an error.
3. Diagnostic messages go to stderr.
4. Error codes from child programs are preserved for investigation.

Printing both code and message at every step is not always necessary; a CI runner with its own step reporting can track status directly. Still, you must understand **which status the script returns**, rather than just reading logs.

### 19.1. Switching environments with the same code

Suppose a program contains this logic:

~~~python
# app.py
import os
import sys

app_env = os.environ.get("APP_ENV")
if app_env not in {"development", "test", "production"}:
    print("APP_ENV must be development, test or production", file=sys.stderr)
    raise SystemExit(2)

print("Running in", app_env)
~~~

In Bash:

~~~bash
APP_ENV=test python3 app.py
~~~

In PowerShell:

~~~powershell
$env:APP_ENV = 'test'
& python .\app.py
$code = $LASTEXITCODE
if ($code -ne 0) {
    exit $code
}
~~~

If `APP_ENV` is not provided, this example is designed to **fail fast**, preventing silently running as production or development unexpectedly. A real application can have a safe default if its contract specifies one, but that must be an intentional decision.

### 19.2. Script works locally but fails in CI

Hypotheses to inspect in a reasonable order:

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `command not found` | Tool not installed or `PATH` differs | Check `command -v`, `Get-Command`, toolchain versions |
| File not found | Different CWD or wrong relative path | Log CWD and expected path, check files |
| Argument split | Forgot quotes around path with spaces | Safely inspect argument count and values during debugging |
| Missing configuration | Variable only set in local terminal | Check variable **name** and provisioning scope in CI |
| Tests fail yet job is green | Script masks exit code, later command succeeds | Check `if`/`&&` and final exit code |
| Pipeline ignores early failure | Only takes last command's status | Use `pipefail` in Bash or check each step individually |
| Different results across machines | Different runtime, shell, locale, time zone, encoding | Check versions and influencing environment settings |
| `permission denied` | Missing execute or access permissions | Check file permissions and process identity |
| Empty log despite failure | stderr redirected away or discarded | Inspect `2>` and log collection configuration |

When diagnosing, gather the **minimum necessary evidence**: shell name, tool versions, CWD, missing variable name, exit code, and non-sensitive diagnostic errors. Do not dump all environment variables or access tokens into logs just "to be sure."

## 20. Remote terminals, containers, and process environments

A command line can execute across multiple context layers:

~~~text
Terminal on personal machine
    → Local shell
        → SSH into remote server
            → Remote shell
                → Program on server

Terminal on personal machine
    → Docker/Kubernetes command
        → Process inside container
            → Program with container environment
~~~

The same `pwd`, `python --version`, or `printenv APP_ENV` can yield different results depending on **where it is running**.

### 20.1. SSH and remote environments

Conceptual example:

~~~bash
ssh example-host 'pwd'
~~~

The command inside single quotes is sent for remote execution according to SSH and the remote shell/configuration; output comes back over the connection. It does not necessarily read the same directory, `PATH`, or environment variables as the local machine.

There are **two parsing layers** to consider when constructing complex SSH commands: the local shell and the remote shell/executor. If untrusted data passes through multiple quoting layers, shell injection risk increases. Prefer structured data-transfer protocols and proper control interfaces over assembling complex command strings.

### 20.2. Containers do not automatically inherit all host shell variables

Containers usually receive their environment from launch flags, the image, and the orchestration platform. Do not assume variables in the host shell automatically enter the container. Similarly, the CWD inside a container is the directory configured for the process/container, which may not match the host CWD.

A container launch config should explicitly state **which variables are passed**, which volumes are mounted, which ports are published, and what privileges the container process holds. Avoid passing all host secrets into a container unnecessarily.

### 20.3. Environments do not replace trust validation

Environment variables, arguments, config files, and HTTP requests are all **inputs**. Programs still need to validate types, permissions, value ranges, and business rules. For instance, `PORT=70000` is valid as an environment variable string, yet invalid as a standard network port.

## 21. How to diagnose a failing command

An effective practical workflow includes:

1. **Identify the context:** which machine, inside a container or SSH, which shell, and where is the CWD?
2. **Check whether the command is found:** builtin, alias, function, or external executable; which path was resolved?
3. **Check actual arguments:** spaces, wildcards, paths starting with `-`, quoting mistakes, or value conversions?
4. **Separate stdout and stderr:** which output is data and which is diagnostics; did a pipeline or redirect drop information?
5. **Capture the exit code immediately:** do not let a subsequent print/log command overwrite the status you need to read.
6. **Check variable names and configuration contract:** missing, empty, wrong type, wrong unit, or set in another scope?
7. **Check external dependencies:** files, permissions, network, databases, services, tool versions.
8. **Create a minimal reproduction:** run with small, non-sensitive inputs and record conditions and results.
9. **Fix the root cause and add tests:** if the bug is in a shell script, test both failure and success paths; if in configuration, add startup validation.

A small diagram:

~~~mermaid
flowchart TD
    A["Command does not give expected result"] --> B{"Program found?"}
    B -- "No" --> C["Check PATH, name, permissions, shell"]
    B -- "Yes" --> D{"Arguments and CWD correct?"}
    D -- "No" --> E["Check quoting, files, options"]
    D -- "Yes" --> F{"Exit code is 0?"}
    F -- "No" --> G["Read stderr, error code contract, env vars"]
    F -- "Yes" --> H["Check stdout data, side effects, and expected output"]
    G --> I["Minimal reproduction and fix root cause"]
    H --> I
~~~

Exit code 0 only indicates that the program **reported success per its contract**. You must still verify file contents, database records, HTTP responses, or user-visible behavior against requirements.

## 22. Practice exercises

### Exercise 1 — Distinguishing components

Someone opens a terminal in VS Code, selects PowerShell, and types `python app.py --port 8080`. Identify the terminal, shell, program, and arguments.

**Hint:** VS Code provides the terminal interface; PowerShell reads and parses the command; Python is the interpreter executing the script; `app.py`, `--port`, and `8080` are arguments across the respective invocation layers.

### Exercise 2 — Quoting and argument boundaries

In Bash, a program needs to read a file named `du lieu.csv`. Compare:

~~~bash
mytool --file du lieu.csv
mytool --file "du lieu.csv"
~~~

**Question:** How many arguments after the command name can the program receive in each case? Why?

**Hint:** The first case usually yields three arguments (`--file`, `du`, `lieu.csv`); the second yields two arguments (`--file`, `du lieu.csv`).

### Exercise 3 — Output and status

~~~sh
false
printf 'Complete\n'
~~~

**Question:** What can the final status of this script snippet be? How can you prevent `false`'s failure from being masked?

**Hint:** `printf` can return 0; the script exits after `printf` and thus can report success. Use `if false; then ... else exit ... fi` or `false || exit 1` depending on the contract.

### Exercise 4 — Pipelines

~~~bash
false | cat
printf '%s\n' "$?"
~~~

**Question:** Why can the output be 0 even though `false` returns 1? In Bash, what option makes the pipeline reflect earlier step failures?

**Hint:** By default it takes the status of the last command; use `set -o pipefail` when appropriate.

### Exercise 5 — Environment variables and child processes

~~~sh
APP_MODE=test
python3 app.py
~~~

**Question:** Is Python guaranteed to read `APP_MODE` via its environment? Fix how the variable is set in a POSIX shell to provide it to Python.

**Hint:** Not guaranteed because the shell variable was not exported. Use `export APP_MODE=test` or `APP_MODE=test python3 app.py`.

### Exercise 6 — Exit codes in PowerShell

A native program returns code 2 when the input file is invalid. You run:

~~~powershell
& python .\check_file.py missing.csv
Write-Output "Finished"
~~~

**Question:** Why shouldn't you simply check `$?` after `Write-Output`? Which variable should you use to save Python's exit code?

**Hint:** `$?` afterward reflects the most recent command (`Write-Output`). Capture `$LASTEXITCODE` right after Python finishes, before running another native command.

### Exercise 7 — `PATH` and tool versions

A machine has two Python installations in different directories. Typing `python` in two shell windows gives different versions. Propose three steps to find the cause.

**Hint:** Check which shell and resolved executable path are used; inspect `PATH`/aliases/virtual environments; compare versions and CWD, then document the project's toolchain clearly.

### Exercise 8 — Designing a CLI

Propose a `csv-summary` tool with an input file argument, an `--output` option, a `LOG_LEVEL` variable, and three meaningful exit codes.

**Hint:** Define the CLI contract, handling of file names with spaces, stdout for data, stderr for errors; 0 for success, a specific code for invalid arguments, and another code for file errors. Avoid placing secrets in file names or logs unnecessarily.

### Exercise 9 — Spotting a security flaw

A web server receives `filename` from an HTTP request and executes:

~~~python
import subprocess

subprocess.run("cat " + filename, shell=True)
~~~

**Question:** What problems exist? Propose a safer design.

**Hint:** User input is parsed as shell syntax. Avoid the shell, use the language's file-reading APIs, validate paths within an allowed directory, check access permissions, file types, and size limits. Even when using an argument list, these checks remain necessary.

### Exercise 10 — Tracing an error path

In CI, a file name containing spaces makes a command fail, yet the script still prints `SUCCESS` at the end and the job returns 0. Identify at least **three layers of failure**.

**Hint:** Missing quoting caused argument splitting; exit code was not checked; a final print command returning 0 masked the failure. The fix must correct both argument passing and status control.

## 23. Checklist before running a command or writing a script

- [ ] Know which terminal and shell are active, including version when relevant.
- [ ] Know whether the command is a builtin or external program, and which executable path is chosen.
- [ ] Know the current directory; use accurate paths and quote names containing spaces.
- [ ] Distinguish arguments, stdin, and environment variables; pick the right channel.
- [ ] Never concatenate untrusted data into a shell string for execution.
- [ ] Have a CLI contract: options, formats, error behavior, and exit codes.
- [ ] Separate stdout for data from stderr for diagnostics.
- [ ] Account for redirection, `2>&1` order, and pipeline status.
- [ ] Check exit codes immediately after important commands; do not let later steps mask errors.
- [ ] Determine scope and timing of environment variables provided to child processes.
- [ ] Validate configuration types, ranges, default rules, and clear error messages.
- [ ] Never print secrets into logs, shell history, or artifacts; grant minimum permissions.
- [ ] Do not apply Bash/POSIX syntax to PowerShell or vice versa without verifying.
- [ ] Test both success and failure paths of scripts.
- [ ] For automated workflows, record tool versions and required environment conditions.

## 24. Key takeaways

The **terminal** is the interactive interface; the **shell** parses commands and coordinates execution; a **program** receives an argument list, I/O streams, and a set of environment variables; upon finishing, it returns an **exit code** so the caller can decide the next step.

Real-world bugs often appear at the boundaries between these concepts: file names with spaces split into multiple arguments, unexpected shell character expansions, scripts ignoring earlier command failures, unexported environment variables, wrong tool versions resolved via `PATH`, or Bash snippets run inside PowerShell.

An effective approach is **clarify the context → pass data on the right channel → validate inputs → observe stdout/stderr and exit codes → verify actual outcomes**. That is also systems thinking in computer science: seeing inputs, state, process boundaries, and control rules, and turning manual steps into explainable, repeatable workflows.
