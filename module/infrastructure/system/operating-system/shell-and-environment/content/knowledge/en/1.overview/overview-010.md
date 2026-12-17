# Core Terminology and Recommended Learning Sequence for Shell & Environment

> **Scope:** Overview of the shell and command-line environment in the operating system. This lesson provides the vocabulary, mental model, and learning roadmap needed to safely work with paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, processes, and `PATH`. Examples place **Bash** (common on Linux/macOS) alongside **PowerShell** (common on Windows and also cross-platform).

## 1. What Will You Be Able to Do After This Lesson?

You will be able to:

1. Explain the differences among **terminal**, **shell**, **command**, **process**, **script**, and **environment**.
2. Break a command down into its parts: command name, arguments, options, paths, quotes, redirection operators, and pipelines.
3. Understand why the **current working directory**, variable expansion, command lookup via **PATH**, and exit codes directly affect outcomes.
4. Recognize the fundamental difference between Bash (pipelines generally pass text/byte streams) and PowerShell (pipelines pass .NET objects between cmdlets).
5. Follow a learning sequence with clear completion gates, practice independently, and self-diagnose common misconceptions.

This lesson builds the knowledge map. Complex syntax and edge-case handling are covered in depth in the specialized lessons that follow.

## 2. Which Components Does a Command Actually Pass Through?

Simple model:

~~~text
User enters a command
        |
        v
Terminal (input and display window/application)
        |
        v
Shell (Bash, PowerShell, ...)
  | parses syntax, quoting, variables, operators
  | identifies built-in, function, alias, or external program
        |
        v
Executed command / process (when invoking a program)
  | receives input, accesses OS-managed resources
  | produces output and success/failure status
        |
        v
Shell handles result --> Terminal displays it to the user
~~~

**Terminal is not synonymous with shell.** Windows Terminal, GNOME Terminal, or iTerm2 are applications providing the UI; inside them, Bash, PowerShell, or another shell can run. The shell is the command interpreter that supplies syntax rules. Thus, inside the very same terminal window, switching shells changes how commands, variables, and pipelines are written and processed.

Example:

~~~bash
# Bash: print current working directory
pwd
~~~

~~~powershell
# PowerShell: equivalent task, written explicitly
Get-Location
~~~

In PowerShell, `pwd` is commonly an alias for `Get-Location`; that does not mean Bash and PowerShell handle all syntax identically.

### 2.1. Anatomy: Reading a Command Line

~~~bash
grep -n "ERROR" "./log app.txt" > matches.txt
~~~

| Component | Meaning |
|---|---|
| `grep` | Name of the program to invoke. |
| `-n` | Option requesting matching line numbers. |
| `"ERROR"` | Argument containing the search pattern, enclosed in quotes. |
| `"./log app.txt"` | Relative path to a file containing a space; must be kept as a single argument. |
| `> matches.txt` | Redirects **standard output** to a file; if the file already exists, its contents are typically overwritten. |

A PowerShell example close to the intent above:

~~~powershell
Select-String -LiteralPath './log app.txt' -Pattern 'ERROR' |
    ForEach-Object { "$($_.LineNumber):$($_.Line)" } |
    Set-Content -LiteralPath './matches.txt'
~~~

The two examples illustrate how intent is expressed; output and semantics are not always completely identical, especially since PowerShell handles objects and file encodings by version.

## 3. Core Glossary of Terms

### 3.1. Interface, Commands, and Syntax

| Term | Short definition | Self-check question |
|---|---|---|
| **CLI** (command-line interface) | Text-based command control interface. | Am I operating with commands or buttons? |
| **Terminal / terminal emulator** | Application passing input/output between the user and a command-line session. | Which window is displaying the prompt? |
| **Shell** | Program that reads, interprets, and executes commands or scripts. | Is the current syntax Bash or PowerShell? |
| **Prompt** | Indicator showing the shell is ready for input; may display location, user, or status. | Which part is the prompt, and which part did I type? |
| **Command** | Request to perform a task, which may be a built-in, function, alias/cmdlet, or external program. | What am I actually invoking? |
| **Argument** | Value passed to a command, such as a filename or search string. | How many arguments did the command receive? |
| **Option / parameter** | Way to modify command behavior. Bash commonly uses `-n`, `--help`; PowerShell uses named parameters like `-Path`. | Which command's syntax does this option belong to? |
| **Built-in / cmdlet / external program** | Command provided by the shell, PowerShell cmdlet, or external executable program. | Does the command require searching `PATH` for an executable? |
| **Alias / function** | Shorthand name or defined command block invoking another action. | Is an alias shadowing another command name? |
| **Parsing** | Step where the shell determines token boundaries and operator meanings. | Were spaces and quotes parsed as intended? |
| **Expansion / interpolation** | Shell replaces variables, symbols, or patterns with corresponding values per its rules. | Does `$` represent a value or a literal character? |
| **Quoting / escaping** | Rules for preserving strings literally or protecting special characters. | Was the path with spaces kept as a single argument? |

**Do not memorize command names before learning syntax.** For example, `|` can pass output to the next command, while quotes determine which values are actually passed. Understanding command structure lets you read even unfamiliar tools.

### 3.2. Filesystem and Location

| Term | Definition | Examples |
|---|---|---|
| **Filesystem** | How the operating system organizes files and directories. | A project directory containing code, logs, and docs. |
| **Working directory / CWD** | Current working directory of the shell/process, the anchor for relative paths. | `pwd` or `Get-Location`. |
| **Absolute path** | Path specified from the root of the hierarchy or drive. | `/home/lan/project`; `C:\Users\Lan\project`. |
| **Relative path** | Path interpreted relative to the current directory. | `./notes.txt`; `../data`. |
| **Root** | Top of the directory tree; on Unix usually `/`; Windows uses drive roots like `C:\`. | `/etc` or `C:\Windows`. |
| **Home directory** | User's personal directory; exact location depends on account and OS. | `$HOME` in Bash, `$HOME` in PowerShell. |
| **Separator** | Character separating path components. | Unix uses `/`; Windows commonly uses `\`. |
| **Glob / wildcard** | Pattern matching multiple filenames, like `*.txt`; expansion rules vary by shell and command. | Match files ending in `.txt`. |
| **Permission** | Rights to read, write, execute, or access a resource. | “Permission denied” may be about permissions, not a wrong path. |

In Bash, `.` is the current directory, `..` is the parent directory, and `~` typically expands to the home directory in the right context. In PowerShell, `.` and `..` also work in filesystem paths; however, PowerShell also has **providers** such as `Env:` and `Alias:`, so a “location” does not always point to an on-disk file.

### 3.3. Variables, Environment, and Command Lookup

| Term | Definition | What to distinguish |
|---|---|---|
| **Shell variable** | Variable belonging to the current shell's state. | Not every shell variable is automatically passed to child programs. |
| **Environment variable** | Name/value pair in the environment that a process can pass to child processes. | Typically text-based; not an unconditionally secure vault for secrets. |
| **Scope / lifetime** | Visibility scope and lifespan of a value. | Assigning in one shell session does not persist into a brand-new session by default. |
| **PATH** | Environment variable listing directories searched to locate programs by name. | Not a path to a single specific file. |
| **Executable** | Program or script that can be run according to platform rules. | A file existing does not guarantee it can be executed. |
| **Command resolution** | Process of locating a command via alias, function, built-in/cmdlet, or external program, depending on the shell. | Identical names can resolve to different entities. |
| **Profile / startup file** | Shell configuration loaded based on session type and launch mode. | `~/.bashrc` and `$PROFILE` are not the same file. |
| **Subprocess / child process** | A process launched by another process. | Child typically inherits a copy of the environment passed at creation. |

Examples for checking how a command is resolved:

~~~bash
# Bash
command -v python3
printf '%s\n' "$PATH"
~~~

~~~powershell
# PowerShell
Get-Command python
$env:PATH
~~~

Results depend on the machine: Python may not be installed, the executable name may differ, or multiple versions may exist. `command -v` / `Get-Command` is more reliable than guessing installation paths. In PowerShell on Windows, `PATH` typically uses semicolons `;` to separate directories; on Unix, the `PATH` separator is a colon `:`.

### 3.4. Data Streams, Status, and Control

| Term | Meaning | Role in automation |
|---|---|---|
| **stdin** (standard input) | Standard input of a program. | Can receive data from the keyboard or from a pipeline/redirection. |
| **stdout** (standard output) | Standard output. | Can be displayed, piped, or written to a file. |
| **stderr** (standard error) | Standard error stream, separate from stdout in the standard process model. | Keeps valid output separate from error diagnostics. |
| **Redirection** | Changing the destination/source of an I/O stream. | Save results to a file or feed input from a file. |
| **Pipe / pipeline** | Connecting output of the previous step to input of the next step. | Build multi-step processing workflows. |
| **Filter** | Command selecting/transforming passing data. | Extract lines, match patterns, or filter objects. |
| **Exit status / exit code** | Termination status value of a program; convention is `0` for success, non-zero for other conditions/failures per each command's contract. | Scripts and CI use it to decide the next step. |
| **Process / PID** | Running instance of a program and its process ID. | Monitor, wait on, or diagnose running work. |
| **Foreground / background** | Whether a job is attached to the interactive session or running detached/in the background. | Know when to wait, monitor, or terminate. |
| **Script** | Collection of commands saved in a file for repeated execution. | Reproducible and inspectable automation. |
| **Shebang** | Opening `#!` line in a Unix script specifying the interpreter when supported by the OS. | Does not make a file runnable if execute permissions or the environment are missing. |

**The three I/O streams and exit codes are separate concepts.** A program can print a message to stdout yet exit with failure, or print nothing and succeed. Reliable automation requires inspecting both output data and execution status.

## 4. Four Principles to Remember Before Starting Hands-On Work

### Principle 1: Always Know Where You Are and Which Shell You Are Using

In Bash, `pwd` shows CWD and `printf '%s\n' "$SHELL"` may reflect the login shell, though it **does not guarantee** the currently executing shell. In PowerShell, `Get-Location` shows the location and `$PSVersionTable` shows the PowerShell version. When in doubt, verify the actual active session rather than guessing from the terminal icon.

### Principle 2: Use Quoting to Protect Argument Boundaries

Bash example:

~~~bash
user_name="Lan Nguyen"
printf '%s\n' "$user_name"   # Print variable value as a single argument
printf '%s\n' '$user_name'   # Print literally: $user_name
~~~

PowerShell example:

~~~powershell
$userName = 'Lan Nguyen'
Write-Output "$userName"     # Expands variable
Write-Output '$userName'     # Preserves literal $userName
~~~

In **Bash**, double quotes allow certain expansions (such as variables), while single quotes preserve literal text; when expanding variables into paths or normal arguments, make a habit of writing ` "$variable" ` (without spaces inside the actual syntax). In **PowerShell**, double quotes also allow interpolation; complex expressions inside strings use `$(...)`; single quotes keep text literal. Escaping rules differ between the two shells: Bash usually uses `\`, whereas PowerShell uses the backtick in many cases.

When handling paths with spaces:

~~~bash
# Bash
grep "ERROR" "./log app.txt"
~~~

~~~powershell
# PowerShell
Select-String -LiteralPath './log app.txt' -Pattern 'ERROR'
~~~

In PowerShell, `-LiteralPath` is especially useful when filenames contain `[`, `]`, or characters that `-Path` may interpret as wildcards.

### Principle 3: Understand What Flows Through a Pipeline

Bash normally connects stdout of one process to stdin of the next, meaning byte/text data:

~~~bash
printf 'alpha\nbeta\n' | grep 'beta'
~~~

PowerShell passes **objects** between cmdlets:

~~~powershell
Get-Process | Where-Object { $_.CPU -gt 10 } |
    Select-Object -Property ProcessName, Id, CPU
~~~

The PowerShell example above filters processes by cumulative CPU time (seconds), **not instantaneous CPU percentage**; the list depends on the running machine. Data arriving at `Where-Object` consists of process objects with properties, not pre-formatted text lines printed on screen. When wiring external (native) programs in PowerShell, data may pass as text depending on version and invocation.

### Principle 4: Do Not Infer Success Just Because Output Was Printed

Bash example:

~~~bash
grep -q "READY" ./status.txt
result=$?  # Capture status of the immediately preceding command
printf 'exit code: %s\n' "$result"
~~~

With `grep -q`, code `0` usually means the pattern was found, `1` means not found, and `2` (or another value) indicates an error. Do not lump “no matches” and “command execution failed” into the same case.

In PowerShell:

~~~powershell
Get-Item -LiteralPath './status.txt' -ErrorAction Stop
$?  # Success status of the most recently run PowerShell command
~~~

`$?` is a Boolean status of the last invocation under PowerShell rules, not a direct copy of a program's numeric exit code. For **external programs** in PowerShell, use `$LASTEXITCODE` to read the exit code of the last external program run; that value is not updated by every cmdlet. In Bash, `$?` must be saved/read immediately because the next command overwrites it.

## 5. Quick Comparison Table: Bash vs. PowerShell

| Goal | Bash | PowerShell | Points to watch |
|---|---|---|---|
| View current location | `pwd` | `Get-Location` | PowerShell has a `pwd` alias. |
| Change directory | `cd ./demo` | `Set-Location ./demo` | Paths and providers differ. |
| List directory | `ls -la` | `Get-ChildItem -Force` | Do not carry Unix `-la` flags directly to cmdlets. |
| View text contents | `cat file.txt` | `Get-Content -LiteralPath ./file.txt` | Output data types differ. |
| Resolve a command | `command -v git` | `Get-Command git` | Lookup only; command may not exist. |
| View environment variable | `printf '%s\n' "$HOME"` | `$env:HOME` | On Windows, `HOME` may not be set for all programs; PowerShell also defines `$HOME`. |
| Assign regular variable | `name='Lan'` | `$name = 'Lan'` | Bash does not allow spaces around `=`. |
| Assign session environment variable | `export APP_MODE=dev` | `$env:APP_MODE = 'dev'` | Usually not persisted to system config. |
| Chain processing streams | `command1 \| command2` | `cmdlet1 \| cmdlet2` | Bash primarily passes bytes; PowerShell cmdlets pass objects. |
| Overwrite file with stdout | `command > out.txt` | `command > out.txt` | Check encoding, data type, and overwrite risk. |
| Append to file | `command >> out.txt` | `command >> out.txt` | Not a substitute for controlled logging. |
| Read command status | `$?` (numeric code) | `$?` (Boolean); `$LASTEXITCODE` (native) | Do not equate the two forms. |
| Script | `./script.sh` or `bash script.sh` | `./script.ps1` | Depends on permissions, interpreter, and execution policy. |

**Version note:** conditional operators `&&` and `||` exist in PowerShell 7+, yet **do not exist in Windows PowerShell 5.1**. Do not copy Bash command chains straight into PowerShell without checking syntax, version, and invoked programs.

## 6. Recommended Learning Sequence: From Input Data to Reliable Scripts

The sequence below is a **knowledge dependency graph**: master one layer before moving to the next layer that builds on it. The final column acts as a self-assessment “gate.”

| Stage | Priority knowledge | Prerequisites | Completed when you can… |
|---|---|---|---|
| **0. Orient tools** | Terminal, shell, prompt, CLI, help | None | Identify whether you are using Bash or PowerShell and open help for a command. |
| **1. Navigate safely** | CWD, home, root, absolute/relative paths, file listing | 0 | Enter a subdirectory, move back to the parent directory, and verify your location. |
| **2. Understand syntax** | Commands, options, arguments, quoting, escaping, wildcards | 1 | Run commands on filenames with spaces; distinguish single quotes from double quotes. |
| **3. Manage environment** | Shell variables, environment variables, `PATH`, command resolution | 0–2 | Read/set a session environment variable and explain why a program name might not be found. |
| **4. Control I/O** | stdin, stdout, stderr, redirection, pipelines, filtering | 1–3 | Save output to a file, filter results, and know when to keep stderr separate. |
| **5. Handle success/failure** | Exit codes, conditional branching, cmdlet/native errors | 2–4 | Check status right after a command and distinguish failure from empty output. |
| **6. Write small scripts** | Variables, parameters, conditionals, loops, exit codes, running scripts | 1–5 | Write a script accepting input and returning repeatable, verifiable results. |
| **7. Monitor processes** | Processes, PID, foreground/background, signals or jobs | 5–6 | Inspect a process and understand how to wait on or stop it appropriately without harming unrelated processes. |
| **8. Sustainable config and automation** | Profiles, `PATH` changes, error handling, logging, portability | 0–7 | Design scripts with explicit environment requirements, error checks, and safe re-runnability. |

### Why This Order?

- **Paths before quoting:** without understanding path arguments, you can easily mistake a filename with spaces for two separate arguments.
- **Quoting before variables:** variables can contain spaces or special characters; improper quoting alters how commands receive input.
- **`PATH` before complex scripts:** a script may work in your terminal yet fail in an automated job because the command lookup environment differs.
- **Pipelines before exit codes:** a pipeline can produce plausible-looking output even when an earlier stage failed. In Bash, default pipeline status comes from the last command; `set -o pipefail` changes how status is computed.
- **Exit codes before automation:** without defining what counts as success, a script cannot be reliably invoked from other scripts or CI.
- **Processes and profiles after fundamentals:** manipulating processes and environment config has a wider blast radius than basic file-reading commands.

This roadmap is a learning recommendation, not a claim that every shell offers identical features or configuration mechanisms.

## 7. Side-by-Side Introductory Lab

**Preparation:** open a working directory where you have permission to create files and make sure no subdirectory named `shell-basics-lab` already exists. Run **one** of the two branches matching your actual shell. The exercise creates just one folder and sample files; administrator privileges are not needed.

### 7.1. Bash Branch

~~~bash
# 1. Create the lab directory and move into it.
mkdir shell-basics-lab
cd shell-basics-lab
pwd

# 2. Create a small two-line file.
printf 'alpha\nbeta\n' > samples.txt

# 3. Read the file and search for the line containing "beta".
cat samples.txt
grep -n 'beta' samples.txt

# 4. Check search status immediately after invoking the command.
grep -q 'beta' samples.txt
match_code=$?
printf 'grep exit code = %s\n' "$match_code"

# 5. Use a pipeline and save output to another file.
cat samples.txt | grep 'alpha' > selected.txt
cat selected.txt

# 6. Inspect PATH, resolve a tool, and return to the parent directory.
printf 'PATH = %s\n' "$PATH"
command -v grep
cd ..
~~~

Explanation:

- `cd shell-basics-lab` changes CWD, so `samples.txt` points to the file inside this directory.
- `printf` generates sample data, `>` writes stdout to the file; use only on lab files you intentionally created.
- `grep -q` suppresses printing matching lines, so the **exit code** is the information to capture.
- The pipeline demonstrates text flowing between two programs. In real tasks, this can be shortened by calling `grep 'alpha' samples.txt` directly.

### 7.2. PowerShell Branch

~~~powershell
# 1. Create the lab directory and move into it.
New-Item -ItemType Directory -Path './shell-basics-lab'
Set-Location './shell-basics-lab'
Get-Location

# 2. Create a small two-line file.
@('alpha', 'beta') | Set-Content -LiteralPath './samples.txt'

# 3. Read the file and search for the line containing "beta".
Get-Content -LiteralPath './samples.txt'
Select-String -LiteralPath './samples.txt' -Pattern 'beta'

# 4. Store the match condition as an explicit Boolean result.
$found = [bool](Select-String -LiteralPath './samples.txt' -Pattern 'beta' -Quiet)
Write-Output "found beta = $found"

# 5. Filter lines using an object pipeline.
Get-Content -LiteralPath './samples.txt' |
    Where-Object { $_ -eq 'alpha' } |
    Set-Content -LiteralPath './selected.txt'
Get-Content -LiteralPath './selected.txt'

# 6. Inspect PATH, look up a built-in command, and return to the parent directory.
$env:PATH
Get-Command Get-Content
Set-Location ..
~~~

Explanation:

- `New-Item` creates the directory; `Set-Location` changes the current location.
- `Set-Content` writes data to the file; `Where-Object` receives each string emitted by `Get-Content` and filters by condition.
- `Select-String -Quiet` returns a logical result indicating whether a line matched, better suited for “found or not” than inferring from `$?`.
- `Get-Command Get-Content` shows this is a PowerShell command, not an external executable to search for in `PATH`.

**Expected result for both branches:** `samples.txt` has two lines `alpha` and `beta`; `selected.txt` contains `alpha`; searching for `beta` reports found. Displayed paths and `PATH` contents vary by machine.

### 7.3. Deliberate Experiment: Spaces in Filenames

Inside the lab directory, create a copy with spaces in its name and read it using a quoted path.

~~~bash
# Bash (run while inside shell-basics-lab)
cp samples.txt "sample with spaces.txt"
cat "sample with spaces.txt"
~~~

~~~powershell
# PowerShell (run while inside shell-basics-lab)
Copy-Item -LiteralPath './samples.txt' -Destination './sample with spaces.txt'
Get-Content -LiteralPath './sample with spaces.txt'
~~~

Then try explaining why an unquoted string can be parsed into multiple arguments in Bash, and why `-LiteralPath` avoids wildcard interpretation in PowerShell.

## 8. Places Where It Is Very Easy to Learn Wrong Habits

### 8.1. “The Terminal Is Bash”

The terminal is only the UI application; the shell inside can be different. In a project with Linux/Bash and Windows/PowerShell users, operational docs must specify which shell applies.

### 8.2. “Commands with the Same Name Are the Same”

`ls` in PowerShell on Windows is commonly an alias for `Get-ChildItem`; the cmdlet's parameters and output are not the same as Unix `ls`. When teaching or writing PowerShell scripts, prefer full cmdlet names to avoid ambiguity.

### 8.3. “Piping Transfers the Exact Text Visible on Screen”

In Bash, a standard pipeline connects byte streams between processes. In PowerShell, `Get-Process` passes **objects** to `Where-Object`, even though the terminal formats them as a table for display. This difference affects filtering, property selection, and data formatting.

### 8.4. “Variables Assigned in a Shell Appear Everywhere”

Regular variables, environment variables, and profile configurations differ in **scope**. In Bash:

~~~bash
local_note=hello
export APP_MODE=development
~~~

`local_note` is a shell variable (unless exported), whereas `APP_MODE` is placed in the environment for child programs launched from that shell session. In PowerShell:

~~~powershell
$localNote = 'hello'
$env:APP_MODE = 'development'
~~~

These assignments normally affect only the current session and eligible child processes; they do not automatically update system settings or another already-open terminal.

### 8.5. “Editing PATH Fixes Every Command-Not-Found Error”

Verify first: is the tool name right, is the tool installed, what does the command resolve to, does the program have execute permission, and which shell session are you in. Modify `PATH` only when you know the exact program directory, its effects, and precedence order. Putting an untrusted directory at the front of `PATH` can cause commands to be shadowed by another program of the same name.

### 8.6. “Printed Output Means Success”

A program can emit both normal data and errors; exit codes must be checked separately. In Bash, `$?` changes after every command. In PowerShell, `$?` is a Boolean for the last command; native programs typically use `$LASTEXITCODE`. For PowerShell cmdlets, non-terminating errors may require `-ErrorAction Stop` if you want to handle them with `try/catch`.

### 8.7. “Delete or Redirection Commands Are Always Safe to Re-Run”

`>` can overwrite files; recursive deletion can wipe an entire directory tree. Before running commands that modify data: check CWD, print target paths, start on sample files, and confirm you are in the right directory. Never concatenate untrusted input into `eval` (Bash) or `Invoke-Expression` (PowerShell), because the contents may be interpreted as executable code.

## 9. When Should You Move to Writing a Script?

When a sequence of actions has **well-defined inputs**, **well-defined success criteria**, must be repeated many times, or needs peer review, move from manual typing to a script. A basic script has these responsibilities:

1. Know which shell and programs it requires.
2. Accept parameters or environment variables explicitly; do not assume the caller's CWD.
3. Quote paths and user-supplied data properly.
4. Separate expected output from diagnostic error info.
5. Handle missing files, failed commands, or unmatched data.
6. Exit with an appropriate status code; avoid producing false-positive success.

A short Bash example illustrating an input/output contract:

~~~bash
#!/usr/bin/env bash
# Run with: bash check-file.sh /duong/dan/toi/file

if [ "$#" -ne 1 ]; then
    printf 'Usage: %s FILE\n' "$0" >&2
    exit 2
fi

if [ ! -f "$1" ]; then
    printf 'Not a regular file: %s\n' "$1" >&2
    exit 1
fi

printf 'File is present: %s\n' "$1"
exit 0
~~~

PowerShell example with the same intent:

~~~powershell
# Run with: ./check-file.ps1 -FilePath './samples.txt'
param(
    [Parameter(Mandatory = $true)]
    [string]$FilePath
)

if (-not (Test-Path -LiteralPath $FilePath -PathType Leaf)) {
    [Console]::Error.WriteLine("Not a regular file: $FilePath")
    exit 1
}

Write-Output "File is present: $FilePath"
exit 0
~~~

These are illustrative examples rather than complete production toolkits: script execution depends on the shell, permissions, and environment policies; real automation must also handle exceptions, untrusted data, and OS-specific details. The `#!/usr/bin/env bash` line fits many Unix environments that have `env`, though it does not guarantee every machine has Bash.

## 10. Self-Check Questions and Advancement Criteria

Answer on your own, ideally with a short explanation or by running a test command in the lab directory:

1. How do a terminal and a shell differ? Name one terminal that can run two different shells.
2. If you are in `project/src`, where does `../README.md` point?
3. Why must the filename `log app.txt` be protected with quoting?
4. How do environment variables differ from shell variables when launching child processes?
5. What is `PATH` used for? When a program name cannot be found, what do you check before editing `PATH`?
6. How do stdout and stderr differ in purpose? Does `>` make all errors disappear from the terminal?
7. What can go wrong if an earlier command in a pipeline fails and you only look at the final step's output?
8. In Bash, what type of value is `$?`? In PowerShell, when must you use `$LASTEXITCODE`?
9. What does a PowerShell pipeline pass between cmdlets? How does that affect filtering processes?
10. When should a manually typed operation become a script? How should a script signal success/failure?

**Readiness check:** you are ready to move on to deeper hands-on lessons once you can create a lab directory yourself, use relative paths, handle filenames with spaces, filter and save outputs, and explain how to check success/failure in the shell you are using. If a step feels unclear, revisit the corresponding stage in the roadmap table instead of memorizing commands by rote.

## 11. One-Page Cheat Sheet

| If you are asking… | Think of… |
|---|---|
| “Where am I typing commands?” | Terminal, shell, prompt, and CWD. |
| “What is the shell passing to the command?” | Parsing, arguments, quoting, and expansion. |
| “Why wasn't the command found?” | Command name, command resolution, execute permissions, and `PATH`. |
| “Why does the script work on this machine yet fail on another?” | Shell, version, paths, environment, dependent programs, and permissions. |
| “Where is the data going?” | stdin, stdout, stderr, pipes, redirection, and pipeline data type. |
| “Did the command actually succeed?” | Exit code, error-reporting mechanism, data-match conditions. |
| “Can I safely automate this yet?” | Script with clear inputs, outputs, error checks, exit status, and bounded impact. |

**Recommended next step:** learn path and filesystem operations, practice quoting on data with spaces/special characters, then move on to environment variables and `PATH`. Once you have control over data streams and exit codes, chain commands into automated scripts. This is the foundation for operating Bash and PowerShell predictably, verifiably, and debuggably.
