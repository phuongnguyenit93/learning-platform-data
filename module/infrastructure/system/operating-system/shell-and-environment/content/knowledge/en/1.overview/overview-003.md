# Distinguishing Command Line, CLI Program, and Scripting Language

When someone types `git status` into a terminal, calls `git` from a `.sh` file, or writes a Python program accepting a `--verbose` flag, all three involve the command-line environment. However, a **command line**, a **CLI program**, and a **scripting language** describe three different aspects. Distinguishing them helps you read errors accurately, pick the right tool, handle paths and environment variables properly, and automate work safely with Bash or PowerShell.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the differences among **terminal**, **shell**, **command line**, **CLI**, **scripting language**, and **script file**.
- Identify which parts of a command are parsed by the **shell** and which parts are handled by the **CLI program**.
- Use scripts to coordinate CLI commands, variables, conditionals, loops, pipelines, I/O streams, and exit codes.
- Recognize critical differences between Bash and PowerShell to avoid copying invalid syntax across them.

## 2. Three Core Concepts

| Concept | Definition | Examples | Question answered |
| --- | --- | --- | --- |
| **Command line** | A line of text representing an execution request: command name, arguments, possibly with shell syntax | `git status --short` | **How is the request entered?** |
| **CLI (Command-Line Interface)** | An interface for controlling a program using commands, options, and parameters | Git, Docker, Python, `curl` CLIs | **What operations does the program support?** |
| **Scripting language** | A language for expressing multiple operations and control logic: variables, branches, loops, functions, error handling | Bash, PowerShell, Python | **How do we automate the workflow?** |

**The three concepts are not mutually exclusive.** A script can construct and execute many command lines; each command line can call a program with a CLI. A CLI can be built in Python, Go, C, or Rust. At the same time, not every Python program has a CLI, and typing a single command does not mean you have written a script.

### Commonly Confused Components

- **Terminal** (or terminal emulator) is where output is displayed and input is captured—for example, Windows Terminal, GNOME Terminal, or Terminal on macOS. The terminal itself does not define Bash's `if` syntax.
- **Shell** is the program that reads, parses, and runs commands—for example, Bash, Zsh, PowerShell, `cmd.exe`. A shell typically also provides a **scripting language**.
- **Shell builtin** is a command handled directly by the shell itself—for example, `cd` in Bash. Not every command that looks like a program name is an external executable file.
- **Program with a CLI** is a program that exposes a command-line interface, such as `git`. It may simultaneously provide other interfaces, such as an API or GUI.
- **Script** is a file or text block containing instructions in a scripting language, such as `check.sh`, `report.ps1`, or `report.py`.

Common execution model:

~~~mermaid
flowchart TD
    A["Type request in terminal"] --> B["Shell reads and parses"]
    H["Bash or PowerShell script file"] --> B
    B --> C{"Command type?"}
    C -->|Builtin / function| D["Shell executes directly"]
    C -->|External program| E["Launch CLI process"]
    D --> F["Output and status"]
    E --> G["stdout / stderr / exit code"]
    G --> F
~~~

Applications can launch processes directly **without a shell**. In that case, the `|` operator, `>` redirection, and shell variable expansion will not work automatically unless the application implements them or explicitly invokes a shell to process them.

## 3. Dissecting a Concrete Command Line

Consider the Bash example:

~~~bash
git -C "$project_dir" status --short > status.txt 2> errors.txt
~~~

| Component | Processing unit | Role |
| --- | --- | --- |
| `git` | Shell locates and launches the Git program | Command/program name |
| `"$project_dir"` | Shell expands variable, strips syntactic quotes | Argument representing a single path, even if it has spaces |
| `-C` | Git | Option to select the working directory |
| `status`, `--short` | Git | Subcommand and formatting option |
| `> status.txt` | Shell | Redirects stdout to a file |
| `2> errors.txt` | Shell | Redirects stderr to a file |

**Git does not receive the raw string above to parse `>` and the quotes itself.** The shell handles the syntactic elements belonging to it, configures the streams, and then passes the resolved arguments to Git.

A command line can also invoke multiple CLIs:

~~~bash
grep -i "error" app.log | sort | uniq -c
~~~

In this pipeline, `grep` selects matching lines, `sort` sorts them, and `uniq -c` counts adjacent duplicate lines. The `|` symbol is set up by the shell to connect **stdout** of the preceding process to **stdin** of the next process. `grep` itself has no knowledge of how to orchestrate the entire pipeline.

Words like `status`, `list`, and `--short` are not universal keywords across all shells. They are defined by **each CLI**:

~~~bash
git status --short
python -m pip list
docker container ls
~~~

Many tools support `--help` or `-h`, but that is a **convention**, not a mandatory requirement for every CLI. To know a program's exact syntax, consult that program's own documentation or help output.

## 4. The Shell Both Accepts Interactive Commands and Runs Scripts

Example of two interactive commands:

~~~bash
pwd
git status --short
~~~

When you need to validate inputs and repeat the operation, move the logic into a Bash script `check-repo.sh`:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

repo_dir=.
if [[ $# -gt 0 ]]; then
  repo_dir=$1
fi

if ! git -C "$repo_dir" rev-parse --is-inside-work-tree > /dev/null 2>&1; then
  printf 'Khong phai Git repository: %s\n' "$repo_dir" >&2
  exit 2
fi

printf 'Trang thai repo %s:\n' "$repo_dir"
git -C "$repo_dir" status --short
~~~

Execution:

~~~bash
bash check-repo.sh "/path/to/my repo"
# On Unix-like systems, after granting execute permission:
chmod +x check-repo.sh
./check-repo.sh "/path/to/my repo"
~~~

Classifying the elements in the script:

1. `#!/usr/bin/env bash` is the *shebang*, used by Unix-like operating systems when executing the file directly.
2. `repo_dir`, `$1`, and `$#` are **Bash variables and parameters**.
3. `if`, `[[ ... ]]`, `exit`, and `set -euo pipefail` are **Bash control syntax**.
4. `git -C ...` is a call to an **external CLI program**.
5. `2>&1`, `> /dev/null`, and `>&2` are **shell stream redirections**.
6. `printf` in Bash is usually a **builtin**, though some systems also have a standalone `printf` program.

`set -e` and `pipefail` help catch certain errors while a script runs, but they have context-dependent exceptions in Bash; they do not replace checking results and proactive error handling. Specifically, in `if ! git ...`, Git's failure is checked intentionally rather than halting the script on the spot.

A Bash script only runs properly when executed by a **Bash-compatible interpreter**. Renaming `.sh` to `.ps1` does not convert its syntax into PowerShell.

## 5. Comparing Bash and PowerShell on the Same Task

Suppose you need to list all `.log` files inside a user-provided directory, including subdirectories.

### Bash Script

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if [[ $# -ne 1 ]]; then
  printf 'Cach dung: bash list-logs.sh THU_MUC\n' >&2
  exit 2
fi

directory=$1
if [[ ! -d "$directory" ]]; then
  printf 'Thu muc khong ton tai: %s\n' "$directory" >&2
  exit 2
fi

find "$directory" -type f -name '*.log' -print
~~~

Run: `bash list-logs.sh "./my logs"`. Double quotes protect paths containing spaces; single quotes around `'*.log'` keep the pattern for **find** to handle instead of letting the shell expand it beforehand.

### PowerShell Script

~~~powershell
param(
    [Parameter(Mandatory = $true)]
    [string]$Directory
)

if (-not (Test-Path -LiteralPath $Directory -PathType Container)) {
    throw "Thu muc khong ton tai: $Directory"
}

Get-ChildItem -LiteralPath $Directory -Filter '*.log' -File -Recurse |
    Select-Object -ExpandProperty FullName
~~~

Save the content to `list-logs.ps1`; in PowerShell you can invoke:

~~~powershell
./list-logs.ps1 -Directory "./my logs"
~~~

Here `param` defines **script parameters**. `Test-Path`, `Get-ChildItem`, and `Select-Object` are PowerShell **cmdlets**. These cmdlets accept named parameters like `-LiteralPath` and pass structured objects through the pipeline. `-LiteralPath` keeps the path literal when names contain wildcard characters such as `[` and `]`.

| Aspect | Bash | PowerShell |
| --- | --- | --- |
| Common command model | Programs and tools processing text/byte streams | Cmdlets passing .NET objects through the pipeline |
| Variable assignment/reading | `dir="logs"`, `"$dir"` | `$dir = "logs"`, `$dir` |
| Reading `PATH` env var | `$PATH` | `$env:PATH` |
| View current directory | `pwd` | `Get-Location` |
| Change directory | `cd "my dir"` | `Set-Location -LiteralPath "my dir"` |
| Branching | `if [[ -d "$dir" ]]; then ... fi` | `if (Test-Path -LiteralPath $dir) { ... }` |
| Looping | `for x in ...; do ...; done` | `foreach ($x in $items) { ... }` |
| External program exit code | `$?` is numeric | `$LASTEXITCODE` is numeric; `$?` is Boolean |
| Common file extension | `.sh` | `.ps1` |

**Note on PowerShell pipelines:** Pipelines **between cmdlets** pass objects; when invoking an external program like `git`, data flowing through standard streams is still primarily text/bytes. Do not assume every PowerShell pipeline carries structured objects.

## 6. A Scripting Language Is Not Necessarily a Shell

Python is a general-purpose language often used to write scripts, but Python **is not a shell** in the sense that Bash and PowerShell are. A Python script can process data on its own:

~~~python
from pathlib import Path

for path in Path("logs").rglob("*.log"):
    print(path)
~~~

It does not need to call the `find` CLI. Python can also drive an external CLI:

~~~python
import subprocess

result = subprocess.run(
    ["git", "status", "--short"],
    check=True,
    capture_output=True,
    text=True,
)
print(result.stdout)
~~~

`subprocess.run` accepts a **list of arguments**; the example above does not ask a shell to interpret `|` or quotes. Passing arguments separately reduces quoting bugs and avoids accidentally injecting data into shell command code.

On the other hand, a Python script can also **provide its own CLI**:

~~~python
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("--name", required=True)
args = parser.parse_args()

print(f"Xin chao, {args.name}!")
~~~

Run `python greet.py --name Lan`: the Python script now accepts CLI parameters via `argparse`. Thus, **CLI is the usage interface**, while **Python, Bash, and PowerShell are languages for implementing logic**.

## 7. Standard Streams and Exit Codes: The Bridge Between Shell and CLI

A program typically communicates through three standard streams and one status code upon exit:

| Component | Notation | Function |
| --- | --- | --- |
| Standard input | stdin, descriptor `0` | Input data |
| Standard output | stdout, descriptor `1` | Normal output data |
| Standard error | stderr, descriptor `2` | Error/diagnostic messages |
| Exit status | Exit code | Reports execution result to the caller |

Bash example:

~~~bash
git status --short > status.txt 2> errors.txt
code=$?
printf 'Ma thoat Git: %s\n' "$code"
~~~

- `>` redirects **stdout** to `status.txt`; `2>` redirects **stderr** to `errors.txt`.
- `$?` holds the exit code of the **most recently executed command**: save it immediately because the next command will overwrite its value.
- By convention, code `0` indicates success and a non-zero code indicates failure; the exact meaning of each code is defined by the CLI.

With PowerShell, when calling an **external program**:

~~~powershell
git status --short
$exitCode = $LASTEXITCODE
Write-Output "Ma thoat Git: $exitCode"
~~~

`$LASTEXITCODE` is not a general status indicator for **cmdlets**. PowerShell cmdlets have terminating and non-terminating error models; when a script needs to halt on a cmdlet error, use `-ErrorAction Stop` combined with `try/catch` as needed.

**Bash pipeline trap:** By default, a pipeline's exit code usually comes from the **last command**, which can mask failures from earlier stages. In Bash, `set -o pipefail` changes how pipeline exit codes are computed. It still does not replace checking errors inside conditional branches.

## 8. Quoting and PATH: Understanding What the Shell Does

### Quotes in Bash

~~~bash
name="Lan Nguyen"
printf '%s\n' "$name"
printf '%s\n' '$name'
~~~

The first line prints `Lan Nguyen`; the second prints literal `$name`. In Bash, double quotes allow variable expansion while preserving spaces inside the value, whereas single quotes do not expand variables.

PowerShell also has double quotes for string interpolation and single quotes for literal strings:

~~~powershell
$name = 'Lan Nguyen'
Write-Output "Xin chao $name"
Write-Output 'Xin chao $name'
~~~

However, **escaping syntax and argument passing to external programs differ**. Bash commonly uses backslash `\` to escape in appropriate contexts; PowerShell uses the backtick as its escape character. Do not copy complex quoting commands between the two shells without testing.

### PATH Is the Program Lookup Mechanism

When invoking `git` by its short name, the environment must determine whether the command is a builtin, function, alias, or executable file. **PATH** is the environment variable listing directories to search for programs, though precedence rules also depend on the shell.

~~~bash
# Bash
printf '%s\n' "$PATH"
command -v git
type -a git
~~~

~~~powershell
# PowerShell
$env:PATH
Get-Command git
Get-Command cd
~~~

When encountering errors like `command not found` or `The term ... is not recognized`, verify the command name, the path to the program, `PATH`, and the shell in use. Editing `PATH` only affects how programs are located; it does **not** turn Bash syntax into PowerShell or change Git's options.

### Quoting Does Not Guarantee Complete Safety

Bash example:

~~~bash
# A path with spaces is still passed as a single argument.
git -C "$repo_dir" status --short

# The -- marker tells grep to treat patterns starting with '-' as data.
grep -n -- "$pattern" "$file"
~~~

PowerShell example:

~~~powershell
Get-ChildItem -LiteralPath $directory
& git -C $repoDir status --short
~~~

Avoid concatenating untrusted input into a command string and running it via `eval`, `bash -c`, or `Invoke-Expression`. A CLI may interpret an argument starting with `-` as an option even when the shell passed it as a single argument. For CLIs that support it, use `--` to mark the end of options.

## 9. How to Classify Components When Reading an Unfamiliar Command

When encountering an unfamiliar command or executable file, check in order:

1. **Which shell are you in?** Bash, PowerShell, and cmd have different syntaxes.
2. **What kind of command is the name?** Use `type -a command_name` (Bash) or `Get-Command command_name` (PowerShell) to distinguish builtins, aliases, functions, and external programs.
3. **Which parts are shell operators?** Symbols like `|`, `>`, variable expansion, and quoting are typically handled by the shell.
4. **Which parts are CLI syntax?** Check the program's help/docs to understand parameters, options, subcommands, and exit codes.
5. **Are there multiple steps and conditions?** If so, write a script with input validation and error handling instead of repeating manual steps.

| Situation | Classification | Why? |
| --- | --- | --- |
| Typing `git log --oneline -3` | Command line calling a CLI | Shell invokes Git; Git parses the options |
| Typing `cd` in Bash | Command line calling a builtin | Bash changes the directory of its own shell session |
| Using a `for` loop to call Git multiple times | Scripting language + CLI | Shell schedules the operations; Git performs the work |
| Writing Python to read CSV | Python script | Data processing does not necessarily invoke a CLI |
| Writing Python using `argparse` | Script providing a CLI | The program defines parameters for callers |
| Calling `Get-Process \| Where-Object ...` | PowerShell pipeline | Cmdlets pass objects |

## 10. Reinforcement Exercises

**Exercise A — Identify syntax ownership.** Given the Bash command:

~~~bash
grep -n -- "$keyword" "$input_file" > matches.txt
~~~

Identify the CLI program, CLI options, variable expansions, and redirection. Answer: `grep` is the CLI; `-n` and `--` are interpreted by `grep`; `"$keyword"` and `"$input_file"` are expanded by Bash into arguments; `> matches.txt` is set up by Bash to redirect stdout.

**Exercise B — Identify builtins.** Try `type -a cd` and `type -a git` in Bash, then `Get-Command cd` and `Get-Command git` in PowerShell. Observe the command types; results may depend on the machine and configuration. Explain why `cd` is able to change the directory of the running shell session.

**Exercise C — Paths and exit codes.** Create a directory with spaces in its name and run the log-listing script from Section 5 with properly quoted paths. Try calling a CLI program with invalid parameters and save the exit code **immediately after running**: use `$?` in Bash or `$LASTEXITCODE` after an external program in PowerShell. Do not assume every program uses exit code `1`.

### Common Misconceptions

- **“The terminal is Bash.”** False: the terminal provides the interactive environment; Bash is one shell that can run inside it.
- **“Every command in the shell is a standalone CLI program.”** False: there are also builtins, aliases, and functions.
- **“A shell script is synonymous with a CLI.”** False: a script expresses logic; a CLI is a program's interface, although a script can implement its own CLI.
- **“PowerShell is Bash on Windows.”** False: PowerShell has its own syntax, cmdlets, and object pipeline.
- **“Once quoted, any input is safe.”** False: you must consider both how the shell parses input and how the CLI interprets parameters, especially values starting with `-`.

## 11. Takeaways

The **terminal** displays output and receives interaction; the **shell** parses and executes command lines; the **CLI** defines the operations a program supports; and a **scripting language** expresses conditionals, loops, and automation. When a command fails, classifying the issue by **shell syntax**, **CLI arguments**, or **script logic** helps you find the right documentation, fix the problem faster, and move work between Bash and PowerShell deliberately.
