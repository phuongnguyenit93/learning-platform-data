# Program Name, Argument List, and Environment Variables

When you run `python3 app.py --mode production`, you are not simply "typing a command." The shell must determine which program to run, prepare the **argument list**, and provide an **execution environment** for the process. These are three distinct channels of information. Confusing them makes scripts prone to running the wrong tool version, splitting paths containing spaces, dropping empty arguments, or reading unexpected configuration.

Within the **Parameters and Arguments** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson analyzes these three input channels from the perspectives of Bash, PowerShell, and the invoked program. Understanding them is foundational for using the shell, paths, quoting, environment variables, `PATH`, pipelines, exit codes, and process management for safe, verifiable automation.

After this lesson, you will be able to:

- Distinguish the **entered command name**, the **selected executable**, the **argument list**, and **environment variables**.
- Understand positional arguments, flags/options, script parameters, `argc`, and `argv`.
- Preserve individual argument boundaries, including empty strings, spaces, and wildcard characters.
- Pass and read configuration via the process environment in Bash and PowerShell.
- Observe what a program actually receives, and inspect stdout/stderr and exit codes.
- Recognize differences between process launch mechanisms on Unix and Windows, along with security risks when passing data.

## 1. The Three Input Channels of a Program

Example in Bash:

```bash
APP_MODE=testing python3 ./app.py --port 8080 "Báo cáo tháng 12.txt"
```

We can classify the components as follows:

| Component | Data Type | Role |
| --- | --- | --- |
| `python3` | Command name | Resolved by the shell to the appropriate Python program |
| `./app.py` | Interpreter argument | Python interprets this as the script file to run |
| `--port` | Argument | The application can interpret this as an option name |
| `8080` | Argument | The application can interpret this as the value for `--port` |
| `"Báo cáo tháng 12.txt"` | Single argument | Data path; quotes preserve the spaces |
| `APP_MODE=testing` | Temporary environment variable | Bash provides this value to the external program invocation |

The author of `app.py` can receive the script's arguments and read `APP_MODE` from the environment, but it does **not** receive the raw original command-line text exactly as the user typed it. The shell has already performed parsing steps beforehand.

A conceptual model:

```mermaid
flowchart TD
    A[Command line entered by user] --> B[Shell: quoting, variables, wildcards, operators]
    B --> C[Program resolution]
    B --> D[Argument preparation]
    B --> E[Environment preparation]
    C --> F[Process launch]
    D --> F
    E --> F
    F --> G[Program reads args and env]
    G --> H[Program processes and outputs result]
```

Not every command creates an external process: `cd` is typically a shell builtin; PowerShell has cmdlets such as `Get-Location`. The model above is especially useful when running programs like `python`, `git`, or `node`.

## 2. A Command Name Is Not Necessarily an Executable Path

In a terminal, `git` might be an external program name found via `PATH`, whereas another name could be an alias, function, builtin, or cmdlet.

In Bash:

```bash
type -a python3
type -a git
command -v python3
```

In PowerShell:

```powershell
Get-Command python -All
Get-Command git -All
```

`type -a` and `Get-Command -All` let you inspect candidates sharing the same name. `command -v` can print a path, but it can also return a builtin or function, depending on the queried name.

If you specify the executable path directly:

```bash
/usr/bin/python3 ./app.py
```

```powershell
& 'C:\Tools Folder\python.exe' '.\app.py'
```

then you have explicitly designated the executable file rather than letting the shell look up a bare name in the usual way. These paths are examples only and must be replaced with locations that actually exist.

**`PATH` is used to find programs, not to fix data file paths.** In `python3 ./app.py`, resolving `./app.py` normally depends on the current working directory (CWD), not on `PATH`.

## 3. Distinguishing Arguments, Parameters, and Options

Three terms often appear together:

- **Argument:** a value passed at call time, such as `report.txt`, `8080`, `--verbose`.
- **Parameter:** an element declared by a program/script to receive data, such as `input_file` or a parameter named `--port`.
- **Option/flag:** a CLI syntax convention defined by the application, often starting with `-` or `--` on many Unix tools.

Consider:

```bash
tool --format json --output "kết quả cuối.json" input.csv
```

The shell can pass five arguments **after the program name**:

| Position | Argument String |
| --- | --- |
| 1 | `--format` |
| 2 | `json` |
| 3 | `--output` |
| 4 | `kết quả cuối.json` |
| 5 | `input.csv` |

The application may interpret `--format json` and `--output "kết quả cuối.json"` as two option–value pairs; `input.csv` may be a positional argument. However, **the shell does not know** that `--output` requires a value: the application must parse that itself.

Some tools accept `--option=value`, some accept `/option`, and others only use positional arguments. Always check the documentation for the specific tool instead of assuming every CLI follows a single pattern.

## 4. An Argument List Has Boundaries, Not Self-Splitting Strings

In Bash:

```bash
mytool "Báo cáo A.txt" "" '*.csv'
```

After the shell processes this, the external program typically receives three elements after the program name:

```text
arg[1] = "Báo cáo A.txt"
arg[2] = ""
arg[3] = "*.csv"
```

The first element contains spaces but is not split. The second element is an **empty argument**, which is different from "no argument." The third element contains the literal `*` character because the pattern was quoted.

If you omit quoting:

```bash
mytool Báo cáo A.txt *.csv
```

Bash may split `Báo cáo A.txt` into three words and expand `*.csv` into one or more filenames depending on directory contents. **The number of arguments can change** even when the program and working directory remain the same.

Quoting is how you specify data boundaries **at the shell layer**. After receiving a string, the application can still interpret characters like `*`, `?`, or `:` according to its own rules.

## 5. Creating an Input-Inspection Program in Python

Create a file `inspect_inputs.py` in your practice directory. This program simply prints the arguments and a couple of test environment variables:

```python
import os
import sys

print("Python executable:", repr(sys.executable))
print("Program/script label:", repr(sys.argv[0]))
print("Working directory:", repr(os.getcwd()))

arguments = sys.argv[1:]
print("Argument count:", len(arguments))
for index, value in enumerate(arguments, start=1):
    print(f"arg[{index}] = {value!r}")

for name in ("LESSON_MODE", "LESSON_PORT"):
    if name in os.environ:
        print(f"env[{name}] = {os.environ[name]!r}")
    else:
        print(f"env[{name}] = <unset>")
```

Explanation:

- `sys.executable` typically shows the path to the currently running Python interpreter.
- `sys.argv[0]` is the script label/path as recognized by Python; in modes such as `-c` or `-m`, its value can follow specific rules.
- `sys.argv[1:]` is the list of arguments seen by the Python script.
- `os.getcwd()` is the process's current working directory.
- `os.environ` is the environment Python received, not all internal variables of the calling shell.

**Do not confuse a Python script's `sys.argv[0]` with the Python executable.** In the invocation `python3 ./inspect_inputs.py`, the Python interpreter is the program launched by the shell, while `./inspect_inputs.py` is the script file processed by Python.

The test program does not print all environment variables because they may contain sensitive information.

## 6. Experiment in Bash: Argument Count and Two Environment Variables

On Linux/macOS or a suitable Bash environment with Python:

```bash
LESSON_MODE=testing LESSON_PORT=8080 \
  python3 ./inspect_inputs.py --input "Báo cáo A.txt" "" '*.csv'
```

Key lines of output:

```text
Argument count: 4
arg[1] = '--input'
arg[2] = 'Báo cáo A.txt'
arg[3] = ''
arg[4] = '*.csv'
env[LESSON_MODE] = 'testing'
env[LESSON_PORT] = '8080'
```

The paths printed for `Python executable` and `Working directory` depend on the machine. This example demonstrates:

1. `--input` is an argument string; the test program does not interpret or strip it automatically.
2. `"Báo cáo A.txt"` produces one argument despite containing spaces.
3. `""` still occupies a position in the list.
4. `'*.csv'` is not automatically expanded by Bash into a file list.
5. The two assignments `LESSON_MODE=...` and `LESSON_PORT=...` preceding the command are supplied to the external program invocation.

The test program still receives the string `Báo cáo A.txt` even if **that file does not exist**. Passing arguments accurately is a separate concern from checking whether a file can be opened.

## 7. Experiment in PowerShell

In PowerShell, you can set process environment variables and then run Python:

```powershell
$env:LESSON_MODE = 'testing'
$env:LESSON_PORT = '8080'

python .\inspect_inputs.py --input 'Báo cáo A.txt' '' '*.csv'
```

With modern PowerShell and Python installed, the core output is typically also:

```text
Argument count: 4
arg[1] = '--input'
arg[2] = 'Báo cáo A.txt'
arg[3] = ''
arg[4] = '*.csv'
env[LESSON_MODE] = 'testing'
env[LESSON_PORT] = '8080'
```

**Version caveat:** Windows PowerShell 5.1 and some legacy native argument passing mechanisms may drop empty arguments or handle embedded quotes differently than PowerShell 7.3 and later. Therefore, if the printed list differs from expectations, check the PowerShell version and the values the program **actually received**, rather than looking only at command syntax.

After testing, you can remove the two custom variables created for the exercise:

```powershell
Remove-Item Env:LESSON_MODE -ErrorAction SilentlyContinue
Remove-Item Env:LESSON_PORT -ErrorAction SilentlyContinue
```

Only delete them this way if they did not hold prior values you need to preserve. In real scripts, if a variable already existed, you should save and restore the old value.

## 8. Bash: Shell Variables and Environment Variables Have Different Scopes

A variable assigned in Bash is not necessarily passed to child processes:

```bash
LESSON_MODE=local
printf 'Shell sees: %s\n' "$LESSON_MODE"
python3 ./inspect_inputs.py
```

In a session where `LESSON_MODE` does not have the export attribute, Python will normally report the variable as **unset in the environment**. To export the variable:

```bash
export LESSON_MODE=development
python3 ./inspect_inputs.py
```

To set it solely for **one external program**:

```bash
LESSON_MODE=testing python3 ./inspect_inputs.py
```

Or via `env`:

```bash
env LESSON_MODE=testing python3 ./inspect_inputs.py
```

To remove the variable from the Bash session:

```bash
unset LESSON_MODE
```

**An empty variable differs from an absent variable.** `export LESSON_MODE=''` normally passes an existing variable with an empty value, whereas `unset LESSON_MODE` removes that variable name from the environment of subsequent child commands.

When evaluating correctness, distinguish **values living in the shell** from **values received by the child process**.

## 9. PowerShell: `$name` Is Not `$env:NAME`

In PowerShell:

```powershell
$LESSON_MODE = 'local-only'
$env:LESSON_MODE = 'development'

Write-Output "PowerShell variable: $LESSON_MODE"
Write-Output "Environment variable: $env:LESSON_MODE"
```

Regular PowerShell variables do not automatically become environment variables. A native program normally reads the environment via process APIs rather than reading PowerShell variables directly.

To supply a variable temporarily and then **restore the previous value**:

```powershell
$previous = [System.Environment]::GetEnvironmentVariable(
    'LESSON_MODE', 'Process'
)

try {
    $env:LESSON_MODE = 'testing'
    python .\inspect_inputs.py
}
finally {
    if ($null -eq $previous) {
        Remove-Item Env:LESSON_MODE -ErrorAction SilentlyContinue
    }
    else {
        $env:LESSON_MODE = $previous
    }
}
```

This is a pattern for isolating changes within a PowerShell session; rules for representing empty versus non-existent variables can vary across PowerShell/.NET versions. In all cases, modifying the parent shell environment **after** a child process is running does not automatically update the child's environment.

## 10. A Child Process Receives Its Environment at Launch Time

Example:

```bash
export LESSON_MODE=parent

LESSON_MODE=child python3 ./inspect_inputs.py

printf 'Parent shell: %s\n' "$LESSON_MODE"
```

Python prints `env[LESSON_MODE] = 'child'`, while the parent shell still prints `parent`. The external command receives the environment provided by Bash for **that specific invocation**.

A child process can modify its own environment and pass the new environment to grandchild processes, but those modifications normally do not propagate back up to the parent shell. Distinguish this from `source` in Bash or dot-sourcing in PowerShell: they execute code within the context/scope of the calling session according to their own rules, without necessarily creating an independent OS process.

This explains why when you set a variable in an IDE's integrated terminal, the **Run/Debug** button is not guaranteed to receive that variable: the Run/Debug task may be launched by the IDE from a different process branch.

## 11. Options Are Conventions of the Receiving Program

The shell only prepares string values. The program itself decides whether `--verbose` is a flag, whether `--output` requires a value, or whether `-x` is a filename.

Example:

```bash
tool --verbose --output result.txt
```

With many Unix tools, `--` means the end of the option list:

```bash
cat -- '-draft.txt'
```

Here, `--` is still an **argument passed to the program**; `cat` itself interprets its meaning. Without `--`:

```bash
cat '-draft.txt'
```

quoting preserves the string but does not prevent the program from interpreting `-draft.txt` as an option.

You can specify a relative path explicitly:

```bash
cat ./-draft.txt
```

Not every CLI supports `--`. In PowerShell, `-LiteralPath` is a parameter of **many cmdlets**, not a universal option for all external applications.

## 12. In Bash, `"$@"` Forwards the Argument List Properly

A Bash script can read positional parameters with `$1`, `$2`, ...; `$#` counts the arguments, while `"$@"` expands into **each individual element**.

Create `show_args.sh`:

```bash
#!/usr/bin/env bash

printf 'Argument count: %s\n' "$#"
index=1
for argument in "$@"; do
    printf 'arg[%s] = <%s>\n' "$index" "$argument"
    ((index += 1))
done
```

Run:

```bash
bash ./show_args.sh "file one.txt" "" '*.txt'
```

Output:

```text
Argument count: 3
arg[1] = <file one.txt>
arg[2] = <>
arg[3] = <*.txt>
```

The difference between `"$@"` and `"$*"`:

- `"$@"` keeps **each positional parameter as a separate argument**, including empty elements.
- `"$*"` typically joins all parameters into **a single string**, using the first character of `IFS` as the separator.

When writing a wrapper that forwards arguments to another program:

```bash
some_program "$@"
```

If you need to build arguments dynamically, use an array:

```bash
arguments=(--input "Báo cáo A.txt" --verbose)
some_program "${arguments[@]}"
```

Arrays preserve each element's boundaries. Do not concatenate all arguments into a single string and expect the shell to re-split them; paths with spaces, globs, and empty strings will break that approach.

## 13. In PowerShell, Scripts Have `param` and `$args`

PowerShell supports declared and typed script/cmdlet parameters. Example file `receive.ps1`:

```powershell
param(
    [string]$InputFile,
    [int]$Port = 8080
)

Write-Output "InputFile=<$InputFile>"
Write-Output "Port=<$Port>"
```

Invoke:

```powershell
.\receive.ps1 -InputFile 'Báo cáo A.txt' -Port 9090
```

PowerShell binds the data to the two parameters and attempts to convert `Port` to an integer. If you pass `-Port not-a-number`, the binding step may report an error before the script body runs.

In certain functions/scripts, the automatic variable `$args` supplies arguments not yet bound to declared parameters. It is **not a verbatim copy** of a C-style `argv` array; in particular, bound parameters and named parameter handling have their own semantics.

If you need to pass argument strings as a list to a **native program** from PowerShell:

```powershell
$arguments = @('--input', 'Báo cáo A.txt', '--port', '9090')
& 'C:\Tools\tool.exe' @arguments
```

The program `C:\Tools\tool.exe` is an example and must exist on the machine. The `&` operator invokes the program; the `@arguments` syntax passes the array elements as proper arguments, rather than concatenating a command string for re-parsing.

## 14. Shell Operators Are Not Necessarily Program Arguments

Compare two Bash commands:

```bash
python3 ./inspect_inputs.py --input report.txt > out.txt 2> err.txt

python3 ./inspect_inputs.py '--input' 'report.txt' '>' 'out.txt'
```

In the first command, `> out.txt` and `2> err.txt` are **redirection syntax** handled by Bash before running Python. Python does not receive them as ordinary argument values.

In the second command, `>` is inside single quotes, so it becomes **argument data**. The test program will print `arg[3] = '>'` and `arg[4] = 'out.txt'` separately.

Similarly:

```bash
producer | consumer
first_command ; second_command
```

`|` is the pipeline operator and `;` separates commands; they are not argv elements passed directly to the program by the shell.

PowerShell also has pipeline/redirection operators, but pipelines between PowerShell cmdlets typically pass **objects** rather than byte streams of text like Unix program pipelines. Do not assume operators that look alike have identical semantics across the two shells.

## 15. A Process's Output Differs from Its Inputs

After receiving arguments and environment, a program can read stdin, print to stdout/stderr, and return an **exit code**. This data is not part of the input argument list.

In Bash:

```bash
python3 ./inspect_inputs.py --mode testing
status=$?
printf 'Exit status = %s\n' "$status"
```

`$?` represents the exit status of the command just executed; read it immediately before another command changes its value. Typically `0` indicates success, while non-zero values indicate an error condition defined by the program.

In PowerShell:

```powershell
python .\inspect_inputs.py --mode testing
$nativeExitCode = $LASTEXITCODE
Write-Output "Native exit code = $nativeExitCode"
```

`$LASTEXITCODE` typically holds the exit code of the last native program. For PowerShell cmdlets, errors are also represented through error records and `$?`, meaning not every cmdlet updates `$LASTEXITCODE` the same way.

A command can produce stdout and still fail, or return `0` without printing anything. **Do not infer success from whether an output string is empty or not.**

## 16. POSIX `argv` Differs from the Windows Command-Line Mechanism

On POSIX-like systems, interfaces such as `execve` pass the program an **executable path**, an **argument string array**, and an **environment array**. In C, the argument list is commonly called `argv` with element count `argc`.

By convention, `argv[0]` usually holds the invocation name or label of the program, yet it is **not reliable proof of the actual executable path**: the process spawner can decide that string's content. When Python runs a script, `sys.argv[0]` is usually the script path while `sys.executable` indicates the interpreter.

On Windows, the `CreateProcess` API uses the concepts of an application, a **command-line string**, and an environment block. Many runtimes parse this command-line string into an argument list for the program. Rules for parsing quotes and backslashes can depend on the runtime and how the program was launched.

Key consequences:

- Do not assert that every native Windows application directly receives an argument array identical to `execve`.
- Windows PowerShell 5.1 and PowerShell 7.3+ can differ in how they preserve empty arguments and embedded quotes when invoking native applications.
- When high precision is required, use launch APIs that accept an **argument list** instead of concatenating a command-line string and escaping it manually.
- Verify on the actual target OS and shell version; do not test only on a development machine.

At the CLI programming level, the ultimate question remains: **did the program receive the exact number of elements and exact content of each element?**

## 17. Process Environment and Differences Between Windows and Linux

On Linux/macOS, environment variable names are typically **case-sensitive**. `LESSON_MODE` and `lesson_mode` can coexist:

```bash
export LESSON_MODE=UPPER
export lesson_mode=lower

printenv LESSON_MODE
printenv lesson_mode
```

On Windows, standard environment APIs are case-insensitive for variable names. In PowerShell on Windows:

```powershell
$env:LESSON_MODE = 'UPPER'
$env:lesson_mode = 'lower'
```

These two assignments typically refer to the same variable. Consequently, a script that works on Windows may report a missing variable when moved to Linux, WSL, or a Linux container if the application reads `LESSON_MODE` while the configuration only sets `lesson_mode`.

Standardize on **one canonical name** across all platforms, typically uppercase with underscores, such as `APP_MODE`, `SERVICE_PORT`. Avoid intentionally using two names differing only by case for two distinct values if the application needs to run cross-platform.

## 18. Practical Scenario: Wrong Argument Count When a Path Contains Spaces

**Problem:** a copy job reports that the source file cannot be found.

Error-prone version in Bash:

```bash
source_file='./Dữ liệu cuối kỳ.txt'
cp $source_file './Bản sao.txt'
```

Because the variable is unquoted, Bash can split `source_file` into multiple words and pass them as multiple arguments. The `cp` tool receives an unintended structure.

Fix:

```bash
source_file='./Dữ liệu cuối kỳ.txt'
cp -- "$source_file" './Bản sao.txt'
```

The quotes preserve a single argument; `--` is the end-of-options convention supported by `cp` on many systems. These are two distinct mechanisms.

In PowerShell, when using a cmdlet that supports `-LiteralPath`:

```powershell
$source = '.\Dữ liệu cuối kỳ.txt'
Copy-Item -LiteralPath $source -Destination '.\Bản sao.txt'
```

The `-LiteralPath` parameter also helps with names containing `[` and `]` characters, which `-Path` might treat as wildcards. Proper quoting and argument passing still do not replace **checking whether the file actually exists**.

## 19. Practical Scenario: Run/Debug Does Not See Variables Set in Terminal

**Problem:** in Bash, you set:

```bash
export LESSON_MODE=development
python3 ./inspect_inputs.py
```

The program prints `env[LESSON_MODE] = 'development'`. Yet when executed via the **Run** button in the IDE, the program prints `<unset>`.

Most likely the Run/Debug task was not launched from the **same terminal session** where the variable was exported. The IDE may spawn a child process directly from its Run/Debug configuration, with a different CWD, arguments, and environment.

Check in order:

1. Identify the Python executable path and CWD of the Run/Debug task.
2. Observe `LESSON_MODE` from **inside the exact Python process** launched by that task.
3. Compare the argument list between the terminal and Run/Debug.
4. Declare the variable in the environment configuration of the **exact launch branch**.
5. Re-verify the output, stderr, and exit code; avoid printing tokens or the entire environment.

This principle also applies to CI/CD, containers, background services, and SSH: **a variable existing in one terminal does not mean every process on the machine receives it**.

## 20. Security: Arguments and Environment Variables Are Not Secret Vaults

Command-line arguments can be recorded in shell history, process management tools, and CI logs. Environment variables can be inherited by child processes or observed by tools with sufficient privileges. Neither channel should be treated as secret solely because a user cannot see it on screen.

Examples of **what not to do**:

```bash
# Do not put real passwords on the command line
tool --password 'example-only-not-a-secret'

# Do not turn data into a command string and re-evaluate it
command_text="tool --input $file"
# eval "$command_text"   # Avoid with unverified data
```

In PowerShell, `Invoke-Expression` similarly risks reinterpreting input data as executable code. Instead, invoke the program explicitly and pass **individual arguments** as data. For real secrets, use your deployment environment's secret management mechanism and restrict access permissions.

Additionally, modifying `PATH` can cause names like `python` or `git` to resolve to a different program if an untrusted directory appears first. When high reliability is required, verify the path and origin of the executable.

## 21. Diagnostic Checklist When a CLI Receives Wrong Input

When a program behaves unexpectedly, inspect layer by layer:

1. **Shell and OS:** Bash or PowerShell; native Windows, WSL, or container?
2. **Program name:** what do `type -a` or `Get-Command -All` show the name resolving to?
3. **CWD and paths:** where is the process running; are relative paths interpreted properly?
4. **Actual argument list:** are spaces, empty strings, and wildcards preserved?
5. **Program CLI rules:** are options, flags, positional arguments, and `--` supported?
6. **Environment from the real process:** was the variable exported; is it running from a different terminal/IDE branch?
7. **Shell syntax:** are `>`, `|`, and `;` acting as operators or quoted as data?
8. **Execution output:** what do stdout, stderr, and the exit code indicate?
9. **Safety:** are secrets printed, is `eval`/`Invoke-Expression` used, or is an untrusted executable selected?

This checklist helps pinpoint the exact cause: **wrong program found**, **wrong arguments passed**, **wrong environment supplied**, or **program received valid input but failed during processing**.

## 22. Practice Exercises

**Exercise 1 — Data classification.** Given `APP_MODE=dev python3 app.py --port 8080 "data final.csv"`, identify the program name, Python's arguments, the arguments seen by the script, and the environment variable supplied in Bash.

**Exercise 2 — Argument boundaries.** Use `inspect_inputs.py` to compare `"a b"`, `""`, `'*.txt'`, and unquoted forms. Predict the element count before running.

**Exercise 3 — Empty arguments.** Compare `python3 ./inspect_inputs.py ""` with `python3 ./inspect_inputs.py`. Why might the two invocations produce different application behavior?

**Exercise 4 — Export.** In Bash, set `LESSON_MODE=local` and run the inspection program. Then `export LESSON_MODE` and run again. Distinguish shell variables from child process environments.

**Exercise 5 — PowerShell.** Set `$LESSON_MODE='local'` and `$env:LESSON_MODE='testing'`. Run the Python inspector. Explain why the child program reads the environment variable rather than the ordinary PowerShell variable.

**Exercise 6 — `"$@"`.** Write a Bash script printing `$#` and each element of `"$@"`. Test with a path containing spaces, an empty argument, and a quoted `*.csv` pattern. Compare with `"$*"`.

**Exercise 7 — Shell operators.** Given `python3 app.py --input data.csv > result.log 2> error.log`, identify which tokens are processed by the shell and which become arguments.

**Exercise 8 — CWD and `PATH`.** A program runs with `./tool` but fails when typing just `tool`. Explain the difference between relative paths and command name lookup.

**Exercise 9 — Names starting with a hyphen.** State how to pass `-draft.txt` to `cat` on Unix. Why is merely quoting the filename insufficient?

**Exercise 10 — IDE.** A Run/Debug task does not receive `LESSON_MODE` even though the terminal has a value. Propose how to verify the task's executable, arguments, CWD, and environment.

**Exercise 11 — Designing a CLI.** A tool needs an input file, network port, and log level. Recommend which pieces are suited to arguments and which can be configured via environment variables. Describe how the application checks presence and validity without treating either channel as a default secret store.

## 23. Key Takeaways

- **Program name, argument list, and environment variables are three distinct channels.**
- **A bare name is not always an executable path.** The shell may prioritize an alias, function, builtin, or cmdlet over an external program.
- **Arguments are separate elements.** Quoting and array structures preserve boundaries, including empty arguments and filenames with spaces.
- **Options belong to the program's interface.** The shell does not inherently understand `--port`, `--verbose`, or `--` the same way for every application.
- **The environment belongs to the process.** Bash uses `export` to pass variables to child processes; PowerShell uses `$env:NAME`.
- **`PATH` locates programs while CWD affects relative paths**, and they do not substitute for one another.
- **Stdout, stderr, and exit codes are outputs**, not the input argument list.
- **Windows and POSIX have different process creation mechanisms**; check actual values when handling empty arguments or embedded quotes.
- **Arguments and environment do not inherently protect secrets.** Avoid printing tokens, concatenating command strings for evaluation, or trusting a command name without verification.

Understanding these three input channels clearly helps you build unambiguous CLI interfaces, trace errors at the right layer, and write verifiable Bash/PowerShell scripts when moving between terminals, IDEs, CI/CD, and containers.
