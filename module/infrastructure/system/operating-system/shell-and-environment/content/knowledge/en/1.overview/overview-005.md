# Flow from Typed Command to Executed Program

## 1. Lesson Objectives

A seemingly simple command line, such as `cat report.txt` or `Get-Content .\report.txt`, actually passes through multiple system layers before producing output. Understanding this journey tells you **which component is processing the command**, why “command not found” happens, why quotes change the outcome, and how to debug when a program does not run as expected.

After this lesson, you can:

- Distinguish **terminal**, **shell**, **operating system**, **process**, and **program**.
- Describe the path from pressing Enter until the shell displays the next prompt.
- Explain how the shell parses syntax, expands variables, locates commands, configures I/O streams, and invokes programs.
- Recognize differences between internal commands and external programs, and between Bash and PowerShell.
- Choose the appropriate check based on the stage where an error occurs.

This is part of the overview for module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, where you learn to master the shell, paths, quoting, environment variables, pipelines, exit codes, and scripts for verifiable automation. This lesson builds the overall map for those skills; later specialized lessons dive into each stage.

## 2. Participating Components

| Component | Role | Examples |
|---|---|---|
| **Terminal** | Captures keystrokes, renders characters and output; provides the interactive interface. | Windows Terminal, GNOME Terminal, IDE integrated terminal. |
| **Shell** | Reads the command line, understands its own syntax, and decides how to execute it. | Bash, PowerShell, Zsh. |
| **Internal command** | Functionality provided by the shell itself; many commands execute without starting an external program. | `cd` in Bash; `Set-Location` in PowerShell. |
| **External program** | Executable file or script invoked by the shell through OS mechanisms. | `git`, `python`, `grep`, `ping`. |
| **Operating system** | Provides mechanisms for processes, memory, files, permissions, and data streams. | Linux, Windows, macOS. |
| **Process** | A specific running instance of a program with its own identity, state, and resources. | One run of `python app.py`; two runs create two separate processes. |

**The terminal is not the shell.** You can open PowerShell and Bash inside the same terminal application, yet each shell has its own syntax and execution rules. Likewise, a shell can run in a terminal, inside a script, or be invoked by another program without a separate terminal window.

Picture the interactive command lifecycle as follows:

```mermaid
flowchart TD
    A["User types command and presses Enter"] --> B["Terminal forwards input to shell"]
    B --> C["Shell reads and parses syntax"]
    C --> D["Expand expressions and prepare arguments"]
    D --> E["Resolve command and arrange redirects / pipelines"]
    E --> F{"Executed by shell?"}
    F -->|"Yes"| G["Shell executes internal command"]
    F -->|"No"| H["Shell asks OS to run program"]
    H --> I["Process runs and exits"]
    G --> J["Shell collects output and status"]
    I --> J
    J --> K["Terminal displays output; shell is ready for next command"]
```

This is a generalized model. A command can involve multiple processes in a pipeline; expression expansion can also run subcommands; and a shell can run background jobs and display the prompt while work continues.

## 3. Stage 1: Shell Receives and Parses the Command Line

Consider the Bash command:

```bash
printf 'Xin chào, %s\n' "$USER" > greeting.txt
```

The shell does not send this raw string to the operating system for the OS to “figure out.” First, Bash reads the command's structure:

- `printf` is the command name.
- `'Xin chào, %s\n'` is the format argument; single quotes preserve the literal contents inside.
- `"$USER"` is an expression retrieving the `USER` variable inside double quotes.
- `>` is the output redirection operator; `greeting.txt` is the target receiving the data.

In this example, `>` has meaning to the **shell**, not as an argument passed to `printf`. The shell opens the destination file and connects the output stream to it before executing `printf`.

An equivalent intent in PowerShell can be written as:

```powershell
$name = $env:USERNAME
"Xin chào, $name" | Set-Content -LiteralPath .\greeting.txt -Encoding utf8
```

PowerShell parses strings, variables, and pipelines according to its own grammar. `Set-Content` is a PowerShell cmdlet; the data flowing through the pipeline here consists of .NET objects written out as text at the destination.

### Why Does Quoting Matter?

In Bash:

```bash
file='báo cáo tháng 12.txt'
printf '<%s>\n' "$file"
printf '<%s>\n' $file
```

The first line passes **one argument** including spaces. The second line can be split by Bash into multiple words and undergo wildcard expansion (`*`, `?`) if present. Therefore, when passing paths or variable values in Bash, `"$file"` is usually the safe form.

In PowerShell:

```powershell
$file = 'báo cáo tháng 12.txt'
Get-Content -LiteralPath $file
```

The `$file` variable is passed as a single argument to the cmdlet; PowerShell does not apply Bash-style word splitting to variables in this case. `-LiteralPath` instructs the cmdlet to treat the path strictly as the provided characters without interpreting wildcards. **Quoting and value expansion depend on both the shell and the type of command invoked**; rules cannot be mechanically copied from Bash to PowerShell.

## 4. Stage 2: Expression Expansion and Argument Preparation

After recognizing the structure, the shell evaluates parts needing expansion before running the main command. In Bash, common mechanisms include:

| Mechanism | Example | Effect |
|---|---|---|
| Variable expansion | `"$HOME"` | Retrieves the variable's value. |
| Command substitution | `"$(date +%Y)"` | Runs a subcommand and uses its output as a value. |
| Pathname expansion | `*.txt` | Finds filenames matching the pattern, if any. |
| Tilde expansion | `~/notes` | Where applicable, replaces `~` with the home directory. |
| Word splitting | Unquoted `$value` | Can split the expanded result into multiple arguments. |

Expansion order in Bash follows specific rules and context-dependent exceptions; the table above only indicates *what can happen*, not the complete ordering of every expansion type. For instance, the following command performs two distinct actions:

```bash
printf 'Năm hiện tại: %s\n' "$(date +%Y)"
```

Bash executes `date +%Y` in command substitution, captures its output, and uses that value when calling `printf`. Hence, there is not always only a single execution inside one command line.

PowerShell has expressions such as `$env:TEMP`, `$name`, `$(...)`, and interpolation inside double-quoted strings. However, PowerShell handles arguments differently depending on expression/argument parsing mode and distinguishes cmdlets from native programs. For example:

```powershell
$year = (Get-Date).Year
Write-Output "Năm hiện tại: $year"
```

In both shells, you must distinguish **what the user typed**, **shell-evaluated expressions**, and the **final argument list** received by the target command. Many bugs that look like “the program ran wrong” are actually arguments altered before the program even started.

## 5. Stage 3: Shell Determines Which Command Will Run

After parsing and expanding, the shell needs to resolve the target for the command name. Names like `cd`, `git`, or `python` do not by themselves tell you for sure whether they refer to an internal command, function, alias, or external program.

In Bash, language constructs and aliases are handled during the appropriate parsing stage; when executing a simple command name without `/`, Bash typically checks shell functions, builtins, and then external commands via `PATH` (along with lookup rules like the path hash table). You can inspect this with:

```bash
type -a cd
type -a printf
type -a git
command -v git
```

In PowerShell, precedence order is typically **alias → function → cmdlet → external command**. `Get-Command` shows what will actually be invoked:

```powershell
Get-Command cd -All
Get-Command Get-Content
Get-Command git -All
```

### Role of `PATH`

`PATH` is the list of directories the shell searches for **external programs** when a user types only a command name. It does not contain all shell builtins and does not guarantee that a found program has execute permission.

```bash
# Bash: view PATH string and where a program is found
printf '%s\n' "$PATH"
command -v python3

# Run a file in the current directory using a relative path
./tool.sh
```

```powershell
# PowerShell: view PATH item by item
$env:Path -split [IO.Path]::PathSeparator
Get-Command python -All

# Run a file in the current directory using an explicit path
.\tool.exe
```

On Windows, finding native programs also involves file extensions and OS mechanisms (such as `PATHEXT`). On Unix systems, the shell normally does not search the current directory unless `.` is in `PATH`; use `./tool` to specify the path explicitly. PowerShell also requires an explicit path, such as `.\tool.exe`, when the file is not found via `PATH`.

If two directories in `PATH` contain programs with the same name, ordering and lookup rules may cause you to run a different version than expected. Therefore, checking command resolution should happen **before** investigating logic inside the program.

## 6. Stage 4: Shell Sets Up Input, Output, and Pipelines

A process typically interacts with three standard streams:

| Stream | Common Unix file descriptor | Meaning |
|---|---:|---|
| `stdin` | `0` | Input data. |
| `stdout` | `1` | Normal output. |
| `stderr` | `2` | Error/diagnostic messages. |

By default, many interactive commands read from the terminal and print to the terminal. The shell can reconnect those streams to files or other commands:

```bash
printf 'alpha\nbeta\n' | grep beta > selected.txt
```

Bash creates a pipe connecting `stdout` of `printf` to `stdin` of `grep`. `stdout` of `grep` is connected to `selected.txt`, so the output does not appear directly on the terminal. In a standard pipeline, stages can run concurrently; the shell orchestrates the data flow between them.

Separating normal output and errors in Bash:

```bash
bash -c 'printf "OK\n"; printf "Loi minh hoa\n" >&2' > output.txt 2> error.txt
```

`>` redirects `stdout`, while `2>` redirects `stderr`. The `2>&1` operator sends the error stream to the target that `stdout` **currently points to at the moment of processing**. Thus, the order of redirections can change the outcome:

```bash
some-command > combined.txt 2>&1   # both stdout and stderr go to the file
some-command 2>&1 > output.txt     # stderr keeps the old stdout target
```

The two lines above merely illustrate stream wiring; replace `some-command` with an actual command when testing.

PowerShell has a fundamental difference: pipelines between **cmdlets** pass .NET objects, not just byte streams. For example:

```powershell
Get-Process | Where-Object CPU -GT 1 | Select-Object -First 3 Name, CPU
```

Each stage receives objects with properties such as `Name` and `CPU`. When PowerShell invokes a native program like `git`, the program's standard output is text/bytes handled through native interop mechanisms; it does not automatically become structured process objects. PowerShell also has dedicated *streams* for output, error, warning, verbose, and debug; do not apply Unix file descriptor rules to all PowerShell streams.

## 7. Stage 5: Internal Command Runs or OS Creates a Process

**Internal commands:** In Bash, `cd` changes the working directory of the current shell session itself. If `cd` merely ran in an independent child process and exited, the parent shell's directory would remain unchanged. This is a classic example of why internal commands exist.

```bash
pwd
cd /tmp
pwd
```

In PowerShell, `Set-Location` similarly changes the working location of the PowerShell session. A cmdlet executes within the PowerShell environment, which does not mean every cmdlet call creates a new OS process.

**External programs:** The shell must rely on the operating system to start the program, allocate resources, and pass the required arguments/environment. On Unix systems, shells typically use a pattern of creating a child process and calling an `exec`-family function to load the program (or an optimized mechanism like `posix_spawn`). On Windows, native process creation typically goes through `CreateProcess` and related APIs. These are two different implementation models; do not describe PowerShell on Windows by assuming `fork()` exists.

The new process typically receives:

- A program to execute and the argument list prepared by the shell.
- The current working directory, environment variables passed to the child process, permission info, and needed resources.
- Connections for `stdin`, `stdout`, `stderr`, or corresponding handles/streams.

The operating system checks permissions and file format, sets up the address space/memory, loads executable code and required libraries, and schedules the program to run. A script file may need an appropriate interpreter: in Bash, a `#!/usr/bin/env bash` line in the script can specify the interpreter when the file is executed directly on Unix; running `bash ./script.sh` specifies Bash explicitly.

Distinguish **program** from **process**: `/usr/bin/python3` is the program file; each run of `python3 app.py` can create a new process. A process can spawn child processes; conversely, a shell builtin can run without spawning an independent external process.

## 8. Stage 6: Program Finishes, Shell Receives Status

When a program exits, the operating system records its exit status so the parent process (usually the shell) can collect it. A shell running a foreground command normally waits for the program to finish before returning the prompt; with background commands, the shell can continue accepting commands before the job finishes.

In Bash, check a command's status **immediately after running it**:

```bash
grep 'missing-pattern' /dev/null
printf 'Exit status: %s\n' "$?"
```

`$?` holds the status of the most recently completed command: by convention, `0` usually means success; non-zero values indicate an unsuccessful condition and must be interpreted per command. For `grep`, `1` means no matching lines were found, distinct from operational errors which typically return `2`. In Bash, code `127` usually means command not found, and `126` usually means found but not executable. These are Bash error conventions, not a mandatory universal code set for every program.

For a Bash pipeline, the default pipeline status is the status of the last command; the `pipefail` option changes that rule:

```bash
set -o pipefail
producer | consumer
printf 'Pipeline status: %s\n' "$?"
```

`producer` and `consumer` are placeholders; replace them with real commands when practicing. To inspect the status of each stage in a Bash pipeline, use the `PIPESTATUS` array immediately after the pipeline, before running another command.

In PowerShell, distinguish:

```powershell
git --version
$commandSucceeded = $?        # immediately save success status of last command
$nativeExitCode = $LASTEXITCODE # save exit code of native program
Write-Output "PowerShell success: $commandSucceeded; native exit code: $nativeExitCode"
```

The snippet above saves `$?` immediately after `git --version` because any subsequent PowerShell command can overwrite it. `$LASTEXITCODE` is especially useful for native programs, whereas `$?` is PowerShell's command status variable and is not a general copy of OS exit codes. Non-terminating cmdlet errors are also governed by PowerShell error-handling rules.

A common misconception: **printing an “error” message does not guarantee a non-zero exit code**; a program decides what to print to stderr and which status code to return on exit. Reliable automation must inspect output, error output, and the appropriate completion status for the command type.

## 9. Tracing a Command End to End

Practice in a test directory with Bash:

```bash
name='Lan'
printf 'Xin chào, %s\n' "$name" > hello.txt
cat hello.txt
printf 'Exit status: %s\n' "$?"
```

What happens?

1. The shell receives the assignment `name='Lan'` and stores the variable in the Bash session.
2. The shell parses `printf`, receives the format argument, and expands `"$name"` to `Lan`.
3. Bash processes `> hello.txt` by opening/creating the file and connecting `stdout` to it; an existing file with the same name will be overwritten.
4. `printf` is normally a Bash builtin, so it can run directly in the shell (with the redirection applied temporarily).
5. `cat` is a common external program: Bash searches `PATH`, invokes the program, and lets it read `hello.txt` and write the contents to the terminal.
6. Bash collects the status from `cat`; the final `printf` prints that status before `$?` is overwritten by a new command.

Practice with the same goal in PowerShell:

```powershell
$name = 'Lan'
"Xin chào, $name" | Set-Content -LiteralPath .\hello.txt -Encoding utf8
Get-Content -LiteralPath .\hello.txt
$succeeded = $?
Write-Output "Lệnh đọc file thành công: $succeeded"
```

Here, `Set-Content` and `Get-Content` are PowerShell cmdlets; reading and writing the file occur within the PowerShell environment. `$?` is saved immediately after `Get-Content` to reflect the command being checked. Both examples create and read `hello.txt`, yet they go through different parsing and pipeline mechanisms.

## 10. Locating Errors by Stage

| Symptom | Where to check first | Suggested tools |
|---|---|---|
| Shell reports syntax error or missing quote | Command parsing stage; quotes, brackets, escape characters. | Review the exact syntax of Bash or PowerShell. |
| Command name not recognized | Command name, alias/function, `PATH`, current directory. | Bash: `type -a command_name`; PowerShell: `Get-Command command_name -All`. |
| Wrong program version runs | Command lookup order and `PATH`. | Check all results of `type -a` or `Get-Command -All`. |
| File exists but cannot run | Execute permissions, file format, shebang/interpreter, relevant script execution policy. | Unix: `ls -l ./script.sh`; PowerShell: `Get-ExecutionPolicy`. |
| Path with spaces gets split into multiple arguments | Quoting and argument preparation step. | Bash: wrap variables in `"..."`; PowerShell: use `-LiteralPath` where appropriate. |
| Command runs but output file is empty or nothing appears on terminal | Redirection, pipeline output, working directory. | Check `pwd`/`Get-Location`, `>`, `2>`, pipeline. |
| Program reports an error even though the command was found | Program logic, parameters, resource permissions, `stderr`, exit code. | Bash: `$?`; PowerShell native: `$LASTEXITCODE`. |
| Script stops or continues unexpectedly | Error-handling rules, pipeline status, foreground/background. | Bash: `set -o pipefail`; PowerShell: `$ErrorActionPreference` and appropriate error handling. |

When diagnosing, follow a short series of questions: **Did the shell understand the command line? What are the final arguments? Where did the command name resolve? Did the OS allow it to run? Which streams did data flow through? What was the exit status?** Checking in this order avoids fixing the wrong layer.

## 11. Limitations and Safe Practices

- **Paths and quoting:** Data containing spaces, quotes, or special characters must follow the active shell's rules. When building scripts, pass data via arguments/variables instead of concatenating strings and passing them to `eval` (Bash) or `Invoke-Expression` (PowerShell).
- **Process environment:** Environment variables received by a child process are typically inherited from the parent process at launch time. Modifying variables inside a child process does not automatically modify the parent shell's environment.
- **Permissions and program location:** A program found via `PATH` is not guaranteed to be trustworthy or executable. For critical tasks, verify the actual path before executing.
- **Redirection modifies files:** The `>` operator can create or overwrite a file before the command finishes executing. Only use test filenames while learning redirection.
- **Internal commands do not always run in the parent shell:** Subshells, command groups, and pipelines can alter the execution environment. Do not assume variables or directories modified inside a pipeline persist outside the pipeline.
- **Platform-dependent syntax:** Bash's `./tool.sh` and PowerShell's `.\tool.ps1` express the same idea of a “relative path” but differ in invocation, permission checks, and environment.

## 12. Self-Check Questions

1. When typing `cd ..` in Bash, why doesn't the shell need to run an external program to change the current directory?
2. In `printf '%s\n' "$HOME" > path.txt`, which parts are handled by the shell and which parts are arguments to `printf`?
3. Why might the `tool` command report not found even though a `tool` file exists in the current directory?
4. Are `cmd > a.txt 2>&1` and `cmd 2>&1 > a.txt` equivalent? Explain using how `stdout` and `stderr` are wired.
5. Why does PowerShell's `Get-Process | Where-Object ...` differ from Bash's `ps | grep ...` even though both use `|`?
6. A program prints an error and exits with code `0`. Why might a script that checks only the exit code treat that operation as successful?

**Suggested answers:** (1) `cd` must modify the state of the current shell; (2) the shell expands the variable and performs redirection, while `printf` receives the format string and expanded value; (3) the current directory may not be in `PATH`, so you must specify `./tool`; (4) no, because stream target duplication depends on order; (5) PowerShell passes objects between cmdlets whereas Bash typically passes byte streams; (6) because exit codes are decided by the program and `0` is conventionally treated as success.

Once you grasp the journey **input command → parse → expand → resolve command → configure streams → execute → collect status**, you can reason about shell behavior before writing complex scripts and know where to inspect when automation fails.
