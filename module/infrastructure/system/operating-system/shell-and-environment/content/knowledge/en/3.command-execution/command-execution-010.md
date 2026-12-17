# Observing the Program Name and Actual Arguments Received

In the **Command Execution** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, a foundational skill is distinguishing **the command line you type** from **the program and arguments the process actually receives**. Understanding this difference lets you pinpoint the cause of issues such as a path with spaces splitting in two, a `*` turning into multiple filenames, a parameter starting with `-` being mistaken for an option, or a script behaving differently between Bash and PowerShell.

A command line passes through multiple stages: the shell reads the text, parses syntax, and performs applicable expansions; it then resolves the command to invoke, prepares arguments, environment, and data streams, and executes the command. These steps underpin reliable scripting, `PATH` configuration, pipeline usage, and exit-code checking.

After this lesson, you will be able to:

- Distinguish the **typed command name**, the **executed binary/program**, and the **name/arguments observed by the program**.
- Print each actual argument to inspect spaces, quotes, empty arguments, and special characters.
- Explain core differences in argument passing between Bash and PowerShell.
- Separate program arguments from stream redirection, pipelines, environment variables, and shell-handled constructs.
- Diagnose command-invocation bugs using a repeatable, verifiable process.

## 1. From Typed Command Line to Running Process

Look at a Bash command line:

```bash
python3 inspect_argv.py --output "bao cao.txt"
```

You see a text string; the shell interprets it into components. `python3` is the command name to locate, `inspect_argv.py` is an argument passed to the Python interpreter, `--output` is the next argument, and `bao cao.txt` is one argument containing a space. The double quotes tell the shell to keep `bao cao.txt` together as one argument; they are usually **not part of the final argument value**.

Conceptual diagram:

```mermaid
flowchart TD
    A[User enters command line] --> B[Shell parses syntax]
    B --> C[Expand variables, handle quotes and shell rules]
    C --> D[Resolve command name or program path]
    D --> E[Prepare arguments, environment, CWD, and streams]
    E --> F[Launch program or execute built-in command]
    F --> G[Program processes data and returns result]
```

This diagram is simplified for learning. In practice, parsing, expansion, and resolution depend on the command type, shell, and operating system. For instance, a shell built-in does not necessarily spawn a new process; a pipeline can create multiple processes.

Core point: **what you type is not necessarily verbatim what the program receives**.

## 2. Command Name, Executable File, and `argv` Are Not the Same

When typing `python3 script.py`, distinguish three layers of information:

| Concept | Meaning | Example |
| --- | --- | --- |
| Shell command name | Word typed by the user to request execution | `python3` |
| Executable program | Binary or program actually launched by the system | `/usr/bin/python3` or the Python path inside a virtual environment |
| Program arguments | Values accompanying the invocation used by the program | `script.py`, `--output`, `bao cao.txt` |

On Unix-like systems, a typical execution call passes an array of argument strings, commonly called **`argv`**. By convention, `argv[0]` describes the name used to invoke the program, and `argv[1]`, `argv[2]`, ... are subsequent arguments. However, `argv[0]` does not have to be the absolute path to the executable file; the caller can supply another value.

On Windows, the `CreateProcess` API normally takes a **command-line string** rather than a Unix-style `argv` array. Runtimes and programs then split that string into arguments according to their own rules. Hence there is no single quote-and-backslash interpretation shared across every Windows program.

For a Python program, `sys.argv` is the parameter list **provided by the Python interpreter to the script**; it is not a raw snapshot of every OS-level argument used to start Python. For example, when running `python3 -O script.py`, the `-O` option belongs to the interpreter and normally does not appear in the script's `sys.argv`.

To isolate exactly which layer has an issue, ask concrete questions: *Which program did the shell resolve? What argument strings did that program receive? How did the script or library parse those arguments?*

## 3. Creating a Simple Argument-Inspection Program

To verify behavior directly, create a test file named `inspect_argv.py`:

```python
import os
import sys

print("Python executable:", sys.executable)
print("Working directory:", os.getcwd())
print("sys.argv[0]:", repr(sys.argv[0]))
print("Argument count:", len(sys.argv) - 1)

for index, value in enumerate(sys.argv[1:], start=1):
    print(f"sys.argv[{index}] = {value!r}")
```

This script prints the actual Python interpreter path used, working directory, script name per `sys.argv[0]`, count of user arguments, and a representation of each argument. `repr()` makes empty strings (`''`), spaces, and characters like `\n` clearly visible.

In Bash, navigate to the script's directory and run:

```bash
python3 inspect_argv.py alpha "two words" '--mode=fast'
```

In PowerShell, if Python is available as `python`, run:

```powershell
python .\inspect_argv.py alpha 'two words' '--mode=fast'
```

The key part of expected output:

```text
sys.argv[0]: 'inspect_argv.py'           # or corresponding path
Argument count: 3
sys.argv[1] = 'alpha'
sys.argv[2] = 'two words'
sys.argv[3] = '--mode=fast'
```

The Python executable path and `sys.argv[0]` depend on how you launched the script. If Python is not installed, you can use another language or runtime capable of printing each argument; the goal is observing argument-passing results, not depending specifically on Python.

**Important detail:** The quotes around `two words` on the command line define the argument boundary. Python receives the content `two words`, not the two quote characters as part of the string. The quotes shown in `repr()` output are Python's formatting when printing strings.

## 4. Quick Argument Inspection Without Creating a File

If Python is installed, you can use `-c` to print the argument list right in the terminal. For example, in Bash:

```bash
python3 -c 'import sys; print(repr(sys.argv))' alpha "two words" '*.txt'
```

In PowerShell:

```powershell
python -c 'import sys; print(repr(sys.argv))' alpha 'two words' '*.txt'
```

With these calls, typical output is:

```text
['-c', 'alpha', 'two words', '*.txt']
```

In `python -c` mode, Python sets `sys.argv[0]` to `'-c'`; the trailing strings are arguments forwarded to the Python snippet. This verifies **what Python sees**, allowing rapid analysis of quoting and parameter passing. It does not show every OS-level argument received by the Python interpreter itself.

When debugging an existing command, keep the suspect arguments unchanged and substitute the target program with a compatible argument-printing helper. Do not assume that results in one runtime fully represent every program, especially given custom command-line parsing rules on Windows.

## 5. Spaces, Quoting, and Empty Arguments

Boundaries between arguments are typically established during shell parsing. Spaces can separate words; quotes can hold multiple characters inside a single argument.

Example in Bash:

```bash
python3 inspect_argv.py one two
python3 inspect_argv.py "one two"
python3 inspect_argv.py ""
```

Corresponding results for **user arguments**:

| Command | Arguments Passed to Script |
| --- | --- |
| `... one two` | Two arguments: `'one'`, `'two'` |
| `... "one two"` | One argument: `'one two'` |
| `... ""` | One empty argument: `''` |

An empty argument is completely different from omitting an argument. This matters when a program allows configuring an empty value or needs to distinguish "user passed an empty string" from "user omitted the parameter."

In PowerShell, argument-passing rules for **native programs** differ between older and newer versions. PowerShell 7.3+ introduced updated native argument-passing mechanics governed by `$PSNativeCommandArgumentPassing`; Windows PowerShell 5.1 and `Legacy` mode can handle embedded quotes and empty arguments differently than expected. If an example with `''` behaves differently between versions, check your PowerShell version and native argument-passing setting rather than assuming the Python script is broken.

In Bash, you can also inspect directly with a built-in command without Python:

```bash
bash -c 'printf "Argument count: %s\n" "$#"; i=1; for value in "$@"; do printf "argv[%s]=<%s>\n" "$i" "$value"; i=$((i+1)); done' _ alpha "two words" ""
```

In `bash -c 'snippet' name_for_0 arg_1 ...`, `_` becomes `$0` of the child shell, and the next three values become `$1`, `$2`, and `$3`. The `<>` brackets in the output help spot empty arguments.

## 6. Variable Expansion: A Critical Difference Between Bash and PowerShell

Consider this Bash example:

```bash
name='bao cao.txt'
python3 inspect_argv.py $name
python3 inspect_argv.py "$name"
```

In default Bash, expanding `$name` **without quotes** can trigger `IFS` word splitting, turning `bao` and `cao.txt` into two arguments. If the value contains wildcards, pathname expansion can also occur. Using `"$name"` preserves the entire value as one argument (including when the value is empty).

In PowerShell:

```powershell
$name = 'bao cao.txt'
python .\inspect_argv.py $name
python .\inspect_argv.py "$name"
```

A string variable like `$name` is typically passed as **one argument** in both lines. This difference frequently trips up people porting Bash habits to PowerShell. Conversely, an array in PowerShell can expand into multiple arguments when passed to an external program; observe actual output rather than guessing from text representation.

In Bash, use `"$variable"` whenever you want to pass a variable's value as exactly one argument. For paths, treat preserving the whole string as the default behavior to aim for. If you intentionally want to split a value into multiple arguments, use an appropriate data structure instead of relying on uncontrolled word splitting.

## 7. `*`, `?`, and Filename Expansion

In Bash, unquoted wildcard characters can expand into matching filenames:

```bash
python3 inspect_argv.py *.txt
python3 inspect_argv.py '*.txt'
```

If the current directory contains `a.txt` and `b.txt`, the first command typically passes two arguments `a.txt` and `b.txt`, while the second passes one literal argument `*.txt`. If no files match, default Bash normally leaves `*.txt` intact; settings such as `nullglob` or `failglob` change this behavior.

PowerShell has its own wildcard system, particularly for cmdlet parameters like `Get-ChildItem`. When passing arguments to external programs, do not assume PowerShell expands globs like Bash; many native programs receive the literal pattern and decide how to handle it themselves. Therefore, the same command containing `*.txt` can produce different argument counts depending on the shell and target program.

To be certain, use an argument-printing helper. If the command expects the application to receive a literal `*`, apply quoting appropriate for the shell you are using.

## 8. Options, Data Arguments, and `--`

For many CLI programs, strings starting with `-` or `--` are treated by **that program's own argument parser** as options:

```bash
grep -n 'ERROR' app.log
```

Here `-n` is a `grep` option, `'ERROR'` is the search pattern, and `app.log` is the file path. The shell does not understand `-n`'s application logic; it mainly forwards the processed strings to the program.

If a filename starts with a hyphen, many tools support `--` to mark the end of options:

```bash
grep -n 'ERROR' -- -input.log
```

With tools following this convention, `-input.log` is treated as a filename argument rather than an option bundle. However, **not every program supports `--`**, and behavior depends on the tool's documentation.

An easily overlooked detail: `--` is usually a convention of **the receiving program**, not a global instruction telling the shell to stop processing special characters. For example, in Bash, `tool -- *.txt` can still expand `*.txt` before `tool` is invoked.

## 9. Redirection, Pipelines, and Environment Variables Are Not Ordinary Arguments

Look at a Bash statement:

```bash
APP_MODE=dev grep -n 'ERROR' app.log > result.txt 2> errors.txt
```

Each component has a distinct role:

| Component | Primary Handler | Result |
| --- | --- | --- |
| `APP_MODE=dev` at the start | Bash | Places the environment variable in the command's execution scope |
| `grep` | Bash resolves, then launches program | Selects the program performing the search |
| `-n`, `ERROR`, `app.log` | `grep` | Functional arguments consumed by `grep` |
| `> result.txt` | Bash | Redirects the command's stdout to a file |
| `2> errors.txt` | Bash | Redirects the command's stderr to a file |

`>` and `2>` are shell stream-control operators; normally they **do not appear as arguments** received by `grep`. Similarly, in a pipeline:

```bash
grep 'ERROR' app.log | sort | uniq -c
```

Bash splits the line into multiple commands, wires stream connections, and launches each step. The `|` symbol does not become an ordinary argument to `grep`, `sort`, or `uniq`. PowerShell also has pipelines and redirection, yet typically passes **objects** between PowerShell cmdlets, while native program connections and error streams depend on version and context.

This distinction is vital when debugging: if the output file never appears, the problem may involve the path, write permissions, or shell redirection operators; if the program reports invalid parameters, inspect **the arguments the program actually received**.

## 10. Built-ins, Aliases, and Actual Program Names

Not every leading word on a command line points straight to an executable file. A shell may recognize an **alias**, function, built-in, cmdlet, or external program.

Bash example:

```bash
type -a echo
type -a python3
command -v git
```

`type -a` shows the ways Bash recognizes a command name, such as builtin, function, or program path. `command -v` helps look up commands, though its output is not always a path to an executable file since a name can be a builtin or function.

In PowerShell:

```powershell
Get-Command echo -All
Get-Command python -All
Get-Command git -All | Select-Object Name, CommandType, Source, Definition
```

PowerShell has its own command resolution rules. For instance, `echo` is normally an alias for `Write-Output`, a PowerShell cmdlet; it is not equivalent to running a standalone `echo.exe`. Likewise, `where` in PowerShell may be an alias for `Where-Object`; to run the Windows tool, specify `where.exe`.

When you know the path to an external program, you can invoke it directly to reduce reliance on `PATH`:

```bash
/usr/bin/python3 --version
```

```powershell
& 'C:\Path To Python\python.exe' --version
```

The PowerShell path above is illustrative and must be replaced with the actual installation path. PowerShell's `&` operator runs a program from a string path. Invoking by absolute path confirms which program installation you are using, especially when multiple versions or wrappers exist.

## 11. Observing a Running Process from the Operating System

Having a program print its own arguments is the clearest way to see what **application logic** receives. If a program lacks such a debug mode, you can sometimes inspect a process's command line using OS tools.

### Linux: `ps` and `/proc`

If you know the process PID, try:

```bash
ps -p 12345 -o pid=,comm=,args=
```

Replace `12345` with the actual PID. `comm` typically shows the process-level command name; `args` typically shows the command-line representation used to start the process. Depending on the tool, terminal width, and permissions, data may be truncated, incomplete, or modified after process startup.

On Linux, `/proc/<PID>/cmdline` can hold arguments separated by NUL bytes (`\0`). Example for a test PID:

```bash
tr '\0' '\n' < /proc/12345/cmdline
```

Converting NUL to newlines allows quick inspection, though it does not clearly distinguish an empty argument from formatting newlines, nor does it handle arguments containing embedded newlines. Accurate parsing requires reading raw bytes while preserving NUL boundaries, keeping in mind that a process can overwrite its own argument display region.

### Windows: Process Command-Line Information

On Windows, PowerShell can inspect process info via CIM/WMI:

```powershell
Get-CimInstance Win32_Process -Filter 'ProcessId = 12345' |
    Select-Object ProcessId, Name, ExecutablePath, CommandLine
```

Substitute the appropriate PID. `ExecutablePath` reports the executable file path when retrievable; `CommandLine` displays the process's command-line string. Permissions and process state can leave some fields blank.

**Important limitation:** Windows `CommandLine` data is the string returned by the OS or tooling; it **does not by itself prove** how a library inside the program split that string into arguments. To know the exact values after the program processes them, observe from inside the application or actual runtime.

Never log full process command lines to public channels if they might contain passwords, tokens, access keys, or internal secrets. On many systems, process arguments are visible to users or monitoring tools with sufficient privileges. Prefer proper secret-management mechanisms rather than passing secrets on the command line.

## 12. Diagnostic Workflow When a Command Receives the Wrong Parameters

Suppose a program reports it cannot find `bao` and `cao.txt`, when you intended to process one file `bao cao.txt`. Instead of guessing syntax fixes, trace layer by layer:

1. **Identify the shell and execution mode.** Is the command running in Bash, PowerShell, an IDE task, or a script? The same string can be processed differently.
2. **Identify the actual command name.** Use `type -a` in Bash or `Get-Command -All` in PowerShell to inspect aliases, functions, cmdlets, and external programs.
3. **Check the working directory.** Use `pwd` or `Get-Location`; relative paths resolve from the process's active working context.
4. **Print every argument.** Use `inspect_argv.py`, `python -c`, or application diagnostics. Focus on argument count, empty values, spaces, wildcards, and parameter order.
5. **Check the program's rules.** A string delivered intact can still be treated by the program as an option, path, or special expression. Check documentation for `--`, escaping, and the tool's argument syntax.
6. **Check output and exit code.** Inspect stdout, stderr, and exit code right after the program to separate command-resolution errors from data-processing errors.

Example fix for spaces in a Bash path:

```bash
# Can become two arguments if the variable contains a space
file='bao cao.txt'
python3 inspect_argv.py $file

# Preserves the path as a single argument
python3 inspect_argv.py "$file"
```

If the error lies in the program name rather than the parameters, check `PATH` and the executable path first. If the command works in an external terminal yet fails inside an IDE, compare the inherited environment, selected shell, and CWD of that exact runner session.

## 13. Hands-On Exercises

**Exercise 1 — Counting arguments.** Use `inspect_argv.py` to pass `a b`, `"a b"`, and an empty argument in turn. Record the argument count and each element's value. If using older Windows PowerShell, note differences when passing an empty string.

**Exercise 2 — Variable expansion.** Create a variable containing a path with spaces in Bash and in PowerShell. Compare output when calling the argument-printing program with and without quotes around the variable. Explain why the behavior differs between the two shells.

**Exercise 3 — Wildcards.** In a test directory containing two `.txt` files, try passing `*.txt` and `'*.txt'` to the argument-inspection program. Predict the output before running and explain which component processed the `*`.

**Exercise 4 — Program names.** Inspect `echo`, `git`, or `python` with `type -a` (Bash) or `Get-Command -All` (PowerShell). Classify which names are builtins/aliases/cmdlets and which point to external programs.

**Exercise 5 — Observing a running process.** Launch a test program that stays alive long enough to inspect, grab its PID, and inspect its command line via the appropriate OS tool. Compare the OS-level information with the arguments printed by the application itself; state the limitations of each source.

**Exercise 6 — Tracing an error.** A script is invoked via `tool --input bao cao.txt > out.log` yet the application reports "unexpected argument". Identify which part was handled by the shell, which parts became arguments to `tool`, how to quote to preserve the filename with spaces, and how to verify the fix.

When analyzing CLI commands, keep the four layers distinct: **initial text → shell processing → actual program/arguments → application argument-parsing logic**. Observing each layer helps you write reliable commands, catch quoting bugs early, and automate safely in Bash, PowerShell, and integrated terminal environments.
