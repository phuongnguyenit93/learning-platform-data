# Difference Between Running a Program Directly and Through a Shell

## 1. Why Can Two Ways of Running "the Same Command" Give Different Results?

Suppose you want to run a tool to process a file named `december report.txt`. When you type the command in Bash, the shell parses quotes, recognizes operators, and passes processed arguments to the program. When an application runs a program **directly** via a process-creation API, it can pass the program name and each argument individually, without asking a shell to parse a command string. Conversely, if the application hands a **command string** to a shell, the shell interprets the string's syntax before invoking the program.

This difference affects quoting, paths, environment variables, wildcards, pipelines, redirection, exit codes, and especially how untrusted input is handled.

This lesson belongs to the **Command Execution** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, focusing on mastering shells, paths, environment variables, I/O streams, pipelines, and automation with Bash or PowerShell. After this lesson, you will be able to:

- Distinguish direct program invocation, executing a line in an already open shell, and **spawning an additional shell** to interpret a command string.
- Describe which data is passed verbatim as arguments and which data is interpreted by the shell.
- Choose the appropriate execution method for a program, script, pipeline, or built-in command.
- Control quoting, paths, environment, working directory, stdout/stderr, and exit codes.
- Identify the root cause of "works in the terminal, fails when invoked from code" errors and prevent **shell injection**.

## 2. Terminology and Execution Model

| Concept | Meaning | Example |
|---|---|---|
| **Executable program** | A file containing executable code or a program loaded by an appropriate interpreter | `git`, `python`, `node`, `tool.exe` |
| **Process** | One running instance of a program, with its own PID, environment, and data streams | One execution of `python app.py` |
| **Arguments** | Data a program receives upon startup | `["--output", "my file.txt"]` |
| **Shell** | Parser and executor of a command language | Bash, `/bin/sh`, PowerShell, `cmd.exe` |
| **Built-in command** | Operation provided by the shell or shell environment | Bash `cd`; PowerShell `Set-Location` |
| **Direct invocation** | A program invokes a process-creation mechanism without an intermediate shell parsing a *command string* | Python `subprocess.run([...], shell=False)` |
| **Invocation via shell** | A shell receives a command snippet, parses syntax, and performs the necessary actions | `bash -c '...'`, `cmd.exe /c ...`, `pwsh -Command '...'` |

**Important distinction:** If you **type** `git status` at a Bash prompt, Bash still parses that line and locates `git`. After parsing, Bash runs `git` as an external program without spawning an extra `bash -c`. In this lesson, "direct invocation" mainly refers to an **application invoking a program via an API** using an executable name/path and argument list; "via a shell" means explicitly asking a **command interpreter** to evaluate a command snippet.

An API call with `shell=False` can still deliberately run `bash` or `pwsh`; in that case **the invoked program itself is a shell**, and the string passed after `-c`/`-Command` will still be parsed by that shell. The `shell=False` option merely states that the library does not automatically insert an intermediate shell for the initial call.

```mermaid
flowchart TD
    A["Application wants to run an operation"] --> B{"How is it called?"}
    B -->|"Directly"| C["Select program and pass arguments"]
    C --> D["OS process-creation API"]
    D --> E["Program receives arguments and runs"]
    B -->|"Via shell"| F["Hand command snippet to shell"]
    F --> G["Shell parses operators, variables, quoting..."]
    G --> H["Built-in command / pipeline / external program"]
    H --> D
    E --> I["Output, streams, and exit status"]
    H --> I
```

This diagram is a general model. A built-in command handled by a shell may not spawn an external process; a pipeline may spawn multiple processes, and each operating system has different APIs.

## 3. Criterion-by-Criterion Behavior Comparison

| Criterion | Direct Program Invocation | Passing a Command String to a Shell |
|---|---|---|
| Call data | Pick program file, pass individual arguments (or equivalent API representation) | Pass a command snippet in the shell's syntax |
| Spaces and quoting | No need to add **shell-syntax** quotes around argument elements; on Windows the library must still encode arguments into a native command line | The shell must parse quotes and escape characters |
| `*`, `?`, `~`, shell variables | Do not automatically trigger Bash/PowerShell expansion | Can be interpreted depending on shell and syntactic position |
| `\|`, `>`, `&&` | Usually literal argument data if passed directly | Can act as pipeline, redirect, and conditional operators |
| Built-in commands | Cannot run directly as an executable if no corresponding binary exists | The shell can execute its builtins, functions, aliases/cmdlets |
| Environment / working directory | Application configures directly when creating the process or uses inherited values | The shell also receives environment/working directory and can alter them during interpretation |
| Streams, exit code | Collected from the invoked process | Collected from the shell; return code may reflect shell or pipeline rules |
| Untrusted data | Easy to keep data as a single intact argument | Risk of data being interpreted as command syntax if strings are concatenated unsafely |
| Portability | Less tied to shell grammar; still depends on the program and OS | Depends on the shell, version, quoting rules, and available utilities |

Not every program understands globs, variables, or `~` paths on its own. With direct invocation, if expansion is desired, the application **must perform it itself** using a library or delegate to a program designed for it.

## 4. What Happens at the Operating System Layer?

### 4.1. Unix Systems and the Program + `argv` Model

On Linux and Unix systems, direct program execution typically involves the `execve` API family, passing an executable path, an argument array `argv`, and an environment `envp`. An application spawning a child process typically combines process-creation and image-loading mechanisms such as `fork`/`exec` or `posix_spawn`.

Conceptually:

```text
program = "/usr/bin/example"
argv    = ["/usr/bin/example", "--name", "December report"]
env     = {...}

The operating system loads the program.
The program receives one --name argument and one value containing spaces.
```

There is no automatic step interpreting `|` or `>` as shell operators. Those characters carry special meaning only if the program itself parses them.

When handing a command snippet to `/bin/sh -c`, the shell receives the string, recognizes operators, expands values per its grammar, and launches the required programs. `/bin/sh` is not guaranteed to offer all **Bash**-specific features, such as `[[ ... ]]`, Bash arrays, or `set -o pipefail`.

### 4.2. On Windows: No Exact Copy of `execve`

Windows provides APIs such as `CreateProcessW`. For native Windows programs, this API receives executable info and **a single command-line string**; splitting that string into `argv`-equivalent elements depends on the target program's conventions and runtime. Many high-level libraries, such as Python's `subprocess`, convert an **argument list** into a native command line formatted per standard conventions for the target program.

Consequently, "direct" on Windows **does not mean the kernel receives a POSIX-style `argv` array**. It means the application requests native process creation without asking `cmd.exe` or PowerShell to interpret shell syntax. Batch files `.bat`/`.cmd` deserve special attention: depending on the API and launch method, they may be processed via `cmd.exe` even when calling code did not explicitly request a shell.

When passing a string like `dir & echo done` to `cmd.exe /c`, `cmd.exe` interprets `&` according to its syntax. Passing that same string as an argument to another program delivers literal data only.

## 5. Analyzing an Example: Command String vs. Argument List

Suppose a program must receive exactly two arguments:

1. `--name`
2. `December report`

In Python, the explicit way to pass them is:

```python
import subprocess
import sys

subprocess.run(
    [
        sys.executable,
        "-c",
        "import sys; print(repr(sys.argv[1:]))",
        "--name",
        "December report",
    ],
    check=True,
    shell=False,  # default; written explicitly for illustration
)
```

Expected output:

```text
['--name', 'December report']
```

Each element in the list specifies **one logical argument**. The space in `December report` does not split the value into two arguments in Bash or PowerShell, because Python does not hand this command to a shell parser.

If using a shell, you must express a valid command snippet **in that specific shell's syntax**. Example for Unix with `/bin/sh`:

```python
import subprocess

subprocess.run(
    "printf '<%s>\\n' 'December report'",
    shell=True,
    check=True,
)
```

Here single quotes are `sh` syntax to keep the space inside one argument; the shell parses first and then runs `printf`. Expected output: `<December report>`.

**Do not treat the two examples as a one-to-one drop-in replacement:** the first invokes Python directly, while the second executes a shell snippet. The goal is to contrast **argument-passing mechanics**.

## 6. Quoting, Variables, and Wildcards: Who Is Responsible for Interpreting Them?

In interactive Bash, when you type:

```bash
filename='december report.txt'
printf 'Argument: <%s>\n' "$filename"
```

Bash expands `"$filename"` into **one argument**. When passing this value to a program through a direct API, the application can supply the raw string `december report.txt` as a single argument without wrapping it in Bash quotes.

Comparing strings passed **directly** as arguments:

| Literal Argument | Direct Call Usually Passes | Handed to Bash as a Command Snippet |
|---|---|---|
| `*.txt` | String `*.txt` | Can expand into a list of matching files |
| `$HOME` | String `$HOME` | Can expand into the value of `HOME` |
| `a b` | One argument if it is a single element of the argument list | If written unquoted, usually two words |
| `~/notes` | String `~/notes` | Bash can expand `~` in eligible positions |
| `a; echo b` | One argument containing a semicolon | If interpolated raw into shell code, `;` can separate two commands |

In PowerShell, syntax and expansion rules differ from Bash:

```powershell
$name = 'December report'
Write-Output "Name: $name"     # interpolates variable inside double-quoted string
Write-Output 'Name: $name'     # preserves literal characters $name
```

PowerShell has separate argument-passing rules for cmdlets and native programs; behavior depends on version and native argument-passing mode. Do not take quoting rules from `cmd.exe`, Bash, or PowerShell and apply them blindly to another shell.

**Rule:** Quoting solves a problem at a specific parsing layer. Quotes **can become literal data characters** if passed verbatim to a program directly instead of being stripped by a shell during parsing.

## 7. Running Commands in Bash: Three Easily Confused Contexts

### 7.1. Typing Directly at the Prompt

```bash
git --version
```

The open Bash session parses the command, finds `git` (e.g., via `PATH`), prepares the `--version` argument, and asks the OS to run the executable. No extra Bash instance is needed to re-parse a command string.

### 7.2. Explicitly Invoking a New Bash Instance

```bash
bash -c 'printf "Child shell: %s\\n" "$BASH_VERSION"'
```

The **current** Bash parses the outer statement and launches the `bash` program. The **child** Bash receives the snippet after `-c` and parses it again. The outer single quotes prevent the parent Bash from expanding `$BASH_VERSION` early; the inner double quotes are processed by the child Bash.

This involves two parsing layers and easily causes bugs when nesting multiple levels of quotes or variables.

### 7.3. Running a Script vs. Sourcing a Script

```bash
bash ./task.sh     # runs script in a separate Bash process
./task.sh          # executes file directly if permissions and interpreter allow
source ./task.sh   # loads and executes inside the current Bash session
```

These three commands are not equivalent in state lifecycle. `bash ./task.sh` invokes a specific interpreter; `./task.sh` relies on file execution mechanics (typically a shebang for scripts on Unix); `source` runs the contents directly in the current Bash session, so it can alter variables, aliases, functions, options, or the session's working directory.

Inside a shell script, if you invoke a program like `git` directly, the script is still read by Bash, yet `git` does not receive Bash's raw command line. Bash parses the syntax and passes the processed arguments.

## 8. PowerShell and `cmd.exe`: Two Shells with Different Languages

### 8.1. Running Native Programs from PowerShell

In a PowerShell session:

```powershell
$git = (Get-Command git -CommandType Application).Source
& $git --version
$exitCode = $LASTEXITCODE
Write-Output "Native exit code: $exitCode"
```

`&` is PowerShell's call operator; it invokes an executable from a path stored in a variable. PowerShell parses what you type, but running a native program **does not implicitly spawn `cmd.exe`** to interpret the command as a string.

To see what a command name points to:

```powershell
Get-Command git -All
Get-Command dir -All
```

`dir` in PowerShell is usually an alias for `Get-ChildItem`, whereas `dir` in `cmd.exe` is an internal command of `cmd`. When two shells share a name, behavior can differ significantly.

### 8.2. Explicitly Asking `cmd.exe` to Parse a Snippet

```powershell
cmd.exe /c "echo Hello from cmd & echo Second command"
```

PowerShell parses the outer call, and then `cmd.exe` reads the snippet and interprets `&` as a command separator. Running `cmd.exe /c` can be useful for batch files or `cmd`-specific syntax, but do not use it as a default wrapper for running arbitrary executables.

### 8.3. Explicitly Asking a Child PowerShell to Run a Snippet

```powershell
pwsh -NoProfile -Command 'Write-Output "Hello from child PowerShell"'
```

`pwsh` is the executable for modern PowerShell (PowerShell 7+). On systems with only Windows PowerShell, the executable may be `powershell.exe`. `-Command` asks the child PowerShell to parse the snippet; `-NoProfile` skips loading personal profiles on startup.

When automating from another program and needing to run cmdlets, **invoke PowerShell explicitly**; do not assume a library's `shell=True` option picks PowerShell.

### 8.4. `Start-Process` Is Not Synonymous with "Run a Shell String"

```powershell
$proc = Start-Process -FilePath 'notepad.exe' -PassThru -Wait
Write-Output "Exited with code: $($proc.ExitCode)"
```

`Start-Process` primarily launches a process. It provides options for window handling, waiting, working directory, or stream redirection. Its `-ArgumentList` parameter has joining/quoting rules that must be checked carefully when arguments contain spaces. For simple native calls in PowerShell, `&` and explicit argument passing are usually easier to follow.

## 9. Pipelines, Redirection, and Conditional Operators

Choose a shell when you need constructs belonging to **the shell language**.

Bash example:

```bash
printf 'one\ntwo\n' | grep two > selected.txt
```

Bash recognizes:

- `|`: connects stdout of the upstream part to stdin of the downstream part;
- `>`: opens the target file and redirects stdout;
- single-quoted strings: preserve literal content in `printf` arguments.

`grep` **does not receive `|` as an argument** here. The shell wires the streams before the programs process data.

If invoked directly like this:

```python
subprocess.run(
    ["grep", "two", "|", "cat", ">", "selected.txt"],
    shell=False,
)
```

`grep` treats `|`, `cat`, `>`, and `selected.txt` as pattern/filename arguments, likely failing because those files do not exist. **No pipeline or redirection** is created automatically.

### Building Pipelines Without a Shell

An application can still wire streams between processes itself:

```python
import subprocess

producer = subprocess.Popen(
    ["printf", "one\\ntwo\\n"],
    stdout=subprocess.PIPE,
)
consumer = subprocess.run(
    ["grep", "two"],
    stdin=producer.stdout,
    capture_output=True,
    text=True,
)
producer.stdout.close()
producer.wait()

print(consumer.stdout, end="")
```

This example targets Unix where `printf` and `grep` are available. It explicitly creates a pipeline using application APIs without needing a shell to parse `|`. In production code, design error handling for **both** processes and collect statuses/streams properly, especially with large outputs.

PowerShell cmdlet example:

```powershell
Get-Process | Where-Object CPU -GT 1 | Select-Object -First 3 Name, CPU
```

Pipelines between cmdlets pass **PowerShell objects**, not just bytes. You cannot assume a direct process-spawning library creates PowerShell-style object pipelines automatically. To use that syntax from another application, invoke `pwsh -Command ...` or use appropriate PowerShell hosting APIs.

## 10. Built-in Commands, Aliases, and Functions: Not Everything Is an Executable

Calling `["cd", "/tmp"]` directly will not necessarily find an executable file named `cd`. In Bash, `cd` is a builtin because it must change the working directory of the shell itself; in PowerShell, `Set-Location` is a cmdlet. These are features of the shell environment, not standalone native executables callable by arbitrary process-creation APIs.

Compare:

```bash
cd /tmp             # changes directory of the running Bash session
bash -c 'cd /tmp'   # changes directory inside child Bash, which then exits
pwd                 # parent shell keeps its old directory
```

The final command shows that the child Bash's change does not propagate back to change the parent Bash's directory. If an application wants to run a program in a specific directory, the right approach is configuring the **child process's working directory**.

In Python:

```python
from pathlib import Path
import subprocess
import sys

subprocess.run(
    [sys.executable, "-c", "import os; print(os.getcwd())"],
    cwd=Path.cwd(),  # replace with the intended target directory as needed
    check=True,
)
```

Aliases and functions normally exist only in the shell session that defined them. A fresh shell may lack the interactive session's aliases/functions, especially when started non-interactively or without loading profiles. This explains errors where a command works manually at the keyboard yet fails inside a background job.

## 11. Environment and `PATH`: Why Can Both Approaches Find Different Commands?

Every process has its own environment, working directory, and permissions. Direct calls typically configure them explicitly; calls via a shell add that shell's command-lookup rules, profiles, and environment initialization.

Example passing an environment variable only to a child program in Python:

```python
import os
import subprocess
import sys

child_env = os.environ.copy()
child_env["APP_MODE"] = "test"

subprocess.run(
    [
        sys.executable,
        "-c",
        "import os; print(os.environ['APP_MODE'])",
    ],
    env=child_env,
    check=True,
    shell=False,
)
```

Expected output: `test`. This creates a modified environment copy for the child process without mutating `APP_MODE` in the parent application.

In Bash, `PATH` affects finding external commands by name; in PowerShell and Windows, name resolution also depends on aliases, functions, cmdlets, search directories, and native executable rules. When determinism matters, pick a **specific executable path**.

Common real-world causes of divergence:

| Works Interactively, Fails in Code | Where to Check |
|---|---|
| `git`, `python`, or another tool not found | `PATH`, executable path, service/IDE environment |
| Alias works in terminal but missing in automated job | Alias/function belongs to interactive session or profile |
| Command depends on `~`, `$HOME`, `$env:TEMP` | Whether any shell performs expansion; which shell's syntax is used |
| Relative path points to the wrong file | Child process working directory |
| Filename with spaces splits incorrectly | Use a direct argument list or shell-appropriate quoting |
| Unix script fails to run directly | Execute permissions, shebang, interpreter, file format |
| `.ps1` fails with an executable-launching API | Need `pwsh`/`powershell.exe` or appropriate PowerShell execution mechanism |
| Name collides with builtin/alias/function | Bash: `type -a`; PowerShell: `Get-Command -All` |

**Note:** Different startup files may be loaded for interactive vs. non-interactive shells; `bash -c` does not by default read every configuration file that interactive Bash reads. Verify the exact launch environment instead of relying on terminal habits from one machine.

## 12. Exit Codes, stdout/stderr, and Error Handling

Running directly lets an application observe the target process's status:

```python
import subprocess
import sys

result = subprocess.run(
    [sys.executable, "-c", "import sys; sys.exit(7)"],
    capture_output=True,
    text=True,
    check=False,
)
print(result.returncode)  # 7
```

Setting `check=True` makes Python raise `CalledProcessError` if the process exits non-zero. If the executable does not exist, a direct call can raise `FileNotFoundError` **during process creation**, before any target exit code exists.

When running **via a shell**, the application observes the exit status of the **invoked shell**. The shell may forward the last command's status or apply different rules for pipelines, conditionals, and syntax errors. Example with `/bin/sh`:

```python
import subprocess

result = subprocess.run(
    "false; true",
    shell=True,
    check=False,
)
print(result.returncode)  # typically 0 from the final command's status
```

This example targets POSIX; on Windows, `shell=True` typically uses `cmd.exe`, where these commands/keywords do not share the same meaning. In Bash, default pipeline status comes from the last command; enabling `pipefail` changes that aggregation. Do not assume `/bin/sh` supports `pipefail`.

When writing applications, separate three failure modes:

1. **Cannot create process:** executable missing, insufficient permissions, or invalid path.
2. **Shell cannot parse snippet:** quoting error, syntax error, or unsupported operator.
3. **Program ran but reported failure:** non-zero exit code, error messages on `stderr`, or business-logic failure.

`stdout` and `stderr` are separate streams; a shell can redirect them before starting the program. Python offers `capture_output=True` to collect both streams. For programs emitting large outputs, consider streaming incrementally rather than buffering everything in memory. Do not conclude a program succeeded merely because `stdout` has content, or failed merely because `stderr` has output; the program defines its exit code.

## 13. Shell Injection and the Boundary Between Data and Syntax

**Shell injection** occurs when data is concatenated into a command string and a shell interprets that data as command-control syntax.

Illustrative example (no need to execute):

```python
import subprocess

filename_from_user = "report.txt; echo EXTRA_COMMAND"

# Injection-prone approach: data gets concatenated into shell code.
subprocess.run("cat " + filename_from_user, shell=True)

# Preserves the value as a single filename argument.
subprocess.run(["cat", filename_from_user], shell=False)
```

In the first approach on a POSIX shell, `;` can terminate `cat` and start a new `echo` command. In the second approach, `cat` receives **one filename argument** containing `;` and spaces; it may report no such file, yet it will not turn the data into a second command through a shell parser. (The `cat` example applies only where that tool exists.)

Preferred defenses:

- **Use an argument-list API** with `shell=False` when running an executable.
- Pass user values through **arguments or stdin**, rather than concatenating them into command code.
- When you need pipelines, file reads, or redirects, prefer language APIs to wire streams and manage files directly.
- When a shell is genuinely required, strictly separate **fixed syntax controlled by the developer** from data; apply escaping/quoting tailored to **that exact shell and context**, and minimize user-controlled content.
- Never use Bash `eval` or PowerShell `Invoke-Expression` on untrusted data. `shlex.quote` targets compatible POSIX quoting rules and **is not** a universal solution for `cmd.exe` and PowerShell.

**`shell=False` does not automatically make every call completely safe.** The target program can still interpret special arguments as control flags, dangerous paths, or queries. Validate data against the target program's interface: for instance, use `--` to end option parsing when supported, constrain allowed paths, and avoid opening sensitive files blindly.

## 14. When Should You Choose Each Method?

| Scenario | Recommendation | Rationale |
|---|---|---|
| Run an executable with parameters | Call directly using an argument list | Easy control over each argument; no extra shell parser needed |
| Run a program whose path contains spaces | Call directly, passing path/arguments separately | Avoids shell quoting mistakes |
| Read or write files from an application | Use the language's file/stream APIs | Easier control of encoding, errors, and file handles |
| Connect two programs in a pipeline | Use stream-wiring APIs if suitable | Inspects each process's status; avoids shell command strings |
| Run Bash `if`, loops, builtins, functions | Invoke Bash or write a Bash script | These are Bash language syntax/semantics |
| Run PowerShell cmdlets / object pipelines | Invoke PowerShell explicitly or use PowerShell hosting APIs | Cmdlets cannot be run like ordinary native executables |
| Run Windows batch scripts | Launch appropriately via `cmd.exe` with its quoting rules | `.bat`/`.cmd` files belong to the batch environment |
| Run user-supplied shell snippets | Only when explicitly required as a feature, with sandboxing and least privilege | A shell can execute arbitrary operations |
| Repeated multi-command workflows | Write an explicit script specifying interpreter and input constraints | Easier to review, test, log, and maintain |

Invoking through a shell is **the right requirement** when you genuinely need the shell language. It is not inherently "wrong" or "slow" in every situation. What matters is picking the right tool and knowing which layer parses syntax.

## 15. Practice: Observe the Differences with Self-Verifiable Examples

### Exercise A. Passing a String with Spaces and Wildcards Intact

On a machine with Python installed:

```python
import subprocess
import sys

args = ["December report", "*.txt", "a;b"]

result = subprocess.run(
    [
        sys.executable,
        "-c",
        "import sys; print(sys.argv[1:])",
        *args,
    ],
    capture_output=True,
    text=True,
    check=True,
)
print(result.stdout.strip())
```

**Expected output:** Three distinct elements are printed; `*.txt` and `a;b` remain literal data. Explanation: Python passes the argument list directly without asking a shell to expand globs or interpret semicolons.

### Exercise B. Observing Shell Pipeline Interpretation in Bash

On Linux/macOS with Bash and `grep`:

```bash
printf 'red\nblue\n' | grep blue
```

Expected output: only `blue`. Bash constructs the pipeline and connects the data stream between commands.

Compare with running a program directly from Python **without** creating a pipeline:

```python
import subprocess

# POSIX example: | and > become literal arguments to printf.
subprocess.run(["printf", "<%s>\\n", "|", ">"], check=True)
```

Expected output includes `<|>` and `<>>` on two lines. They are merely data, not pipeline/redirect operators.

### Exercise C. Comparing Native Commands and Cmdlets in PowerShell

```powershell
Get-Command Write-Output
Get-Command pwsh -ErrorAction SilentlyContinue
Get-Command git -ErrorAction SilentlyContinue
```

Observe `CommandType`: `Write-Output` is a cmdlet, `git` (if installed) is a native application; `pwsh` is the modern PowerShell executable. If `pwsh` is absent, check `powershell.exe` on Windows.

Continue:

```powershell
& {
    $value = 'hello'
    Write-Output $value
}
```

This is a **script block executed by PowerShell in a child scope**, not a new native process. To launch a child PowerShell session, invoke the PowerShell executable (`pwsh` or `powershell.exe`) separately.

### Exercise D. Explaining a Misdirected Command Call

A Python application contains:

```python
import subprocess

subprocess.run(["cd", ".."], check=True)
```

Why might this report that the executable cannot be found? `cd` is a builtin of common shells. If the goal is to run a program in the parent directory, pass `cwd=".."` to `subprocess.run` or resolve `cwd` to an explicit path beforehand, instead of invoking `cd` as an executable.

## 16. Common Misconceptions

**"shell=False guarantees no shell is involved."** Not quite. An application can directly invoke `bash`, `sh`, `pwsh`, or `cmd.exe`; in that case the launched program itself is a shell. Windows batch files also require special consideration.

**"Passing an argument list automatically expands `*.txt`."** Normally no. Wildcard expansion is the responsibility of a shell or the application itself; you can use a glob library to collect filenames beforehand.

**"shell=True always runs Bash."** Incorrect. For Python on POSIX, the default shell is typically `/bin/sh`; on Windows, `shell=True` typically uses `cmd.exe`. The exact shell depends on the library and platform.

**"If a command runs in a terminal, the identical string will run from any API."** Not guaranteed: different shells, `PATH`, working directory, aliases/functions, profiles, permissions, and quoting layers all matter.

**"With shell=False, input validation is unnecessary."** Still needed: the target program can interpret arguments as options, file paths, or queries. Only the risk of **a shell parsing data as shell syntax** is eliminated at that layer.

**"A non-zero exit code always has one universal meaning."** No. Each program and shell has its own conventions; check documentation and distinguish process-launch errors from program errors.

## 17. Self-Check Questions

1. When you type `git status` at a Bash prompt, is a shell involved? How does that differ from calling `subprocess.run(["git", "status"], shell=False)`?
2. Why does `["tool", "a b"]` differ from a shell command string `tool a b`?
3. In a direct invocation, do `|` and `>` automatically create a pipeline or redirect output?
4. An application uses `shell=False` yet calls `["bash", "-c", "echo hello"]`. Where did a shell enter the picture?
5. Why can running `cd` directly through a process-creation API fail?
6. On Windows, why shouldn't you assume Python's `shell=True` runs PowerShell syntax?
7. What boundary is violated in shell injection? Which argument-passing style should be preferred?
8. When a command run through a shell returns 0 even though a pipeline stage failed, which rule should you check?
9. Why can an invocation that works interactively fail to find the program in a background service?

**Suggested answers:** (1) Yes, Bash parses the typed line; a direct API call does not require a shell to parse a command string; (2) the list preserves one argument containing a space, whereas a shell string can split into two; (3) no; (4) the `bash` executable is launched directly and then parses the string after `-c`; (5) `cd` is a shell builtin; (6) Windows shell execution typically involves `cmd.exe`; (7) data is concatenated into command syntax, so prefer argument lists and stdin; (8) pipeline exit-code rules, such as `pipefail` in Bash; (9) environment, `PATH`, working directory, permissions, and profiles/aliases can differ.

A sound choice of how to run a command starts with the question: **"Do I need to execute a single program with specific arguments, or do I need a shell language to interpret multiple operations?"** Once the answer is clear, selecting the right API, controlling data, and predicting behavior across Bash, PowerShell, and automation environments becomes straightforward.
