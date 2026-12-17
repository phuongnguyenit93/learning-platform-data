# Distinguishing Keywords, Aliases, Functions, Built-ins, and External Programs

When you type `cd`, `ls`, `if`, `git`, or `Get-ChildItem`, you see results in the terminal. However, **not every name you type is an independent program**. Some names are shell syntax elements; some are replaced by aliases; some invoke functions, built-in commands, or an executable file sitting on disk. Knowing the exact command type helps you understand **who interprets the command, where it is found, whether a new process is created, and why the same name can behave differently**.

Within the **Command Execution** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson focuses on identifying and distinguishing the five common groups in Bash and PowerShell, while also comparing them with CMD. This knowledge forms the foundation for properly using paths, quoting, environment variables, pipelines, exit codes, and writing testable automation scripts.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain the differences between **keywords**, **aliases**, **functions**, **built-in commands**, and **external programs**.
- Determine which type a command name currently resolves to in a shell, even when multiple types share the same name.
- Use `type` and `command -v` in Bash and `Get-Command` in PowerShell to inspect before running.
- Understand when execution creates an external process and when a command can modify the shell session itself.
- Diagnose cases where a command runs in a terminal but fails in a script, or behaves differently across Bash, PowerShell, and CMD.

## 2. Five Common Name Groups When Typing Commands

| Group | Nature | Bash Example | PowerShell Example |
| --- | --- | --- | --- |
| **Keyword** | Word belonging to shell grammar, used to form control structures or declarations | `if`, `then`, `for`, `do`, `done`, `function` | `if`, `else`, `foreach`, `function`, `try` |
| **Alias** | Shorthand name mapped to other content or another command | `alias ll='ls -l'` | `Set-Alias -Name list -Value Get-ChildItem` |
| **Function** | Block of commands defined by the user or environment and invoked by name | `greet() { printf 'Hello\n'; }` | `function Greet { 'Hello' }` |
| **Built-in (builtin/cmdlet)** | Functionality provided by the shell environment without invoking an OS program of that name | `cd`, `export`, `read`, `printf` | `Set-Location`, `Get-ChildItem`, `Get-Command` (cmdlet) |
| **External program** | Program file or script located and launched by the shell | `git`, `python3`, `/usr/bin/grep` | `git.exe`, `python.exe`, `pwsh`, `.ps1` scripts |

**Terminology note:** In Bash, a *builtin* is a command implemented directly inside the shell. PowerShell has **cmdlets**, which are commands executed by the PowerShell engine, usually written in .NET; a cmdlet is not strictly synonymous with a Bash builtin, though it serves a similar role in providing native commands to the PowerShell environment. PowerShell also has functions, filters, scripts, and other command types. Therefore, when using a generic term like "built-in command," you should keep each shell's specific terminology accurate.

You cannot determine the category just by looking at the name. For example, `echo` is usually a builtin in Bash, though an external `echo` program file may also exist; `ls` is usually an external program on Unix, yet it can be an alias to `Get-ChildItem` in PowerShell.

## 3. Keywords: Part of Grammar, Not Commands to Search in `PATH`

Keywords are recognized by the shell during **parsing**. They control how the shell interprets the rest of the statement:

```bash
# Bash: if, then, else, fi are keywords in the control structure
if [ -f "settings.conf" ]; then
  printf 'Configuration file exists\n'
else
  printf 'No configuration file yet\n'
fi
```

In this example, `if`, `then`, `else`, and `fi` are keywords. By contrast, `[` **is a command** (`test`), usually provided by Bash as a builtin, though an external version may also exist. Bash also has `[[ ... ]]`, which is a dedicated keyword/syntax construct and not entirely equivalent to `[ ... ]`.

PowerShell also recognizes keywords before deciding which commands to invoke:

```powershell
if (Test-Path -LiteralPath './settings.conf') {
    'Configuration file exists'
} else {
    'No configuration file yet'
}
```

`if` and `else` are PowerShell syntax; `Test-Path` is a cmdlet. **Do not use `which if` or search for `if` in `PATH`** to explain this construct. Whether a word acts as a keyword also depends on its syntactic position and the shell in use.

## 4. Aliases: Substitute Names, Handled Differently by Bash and PowerShell

### 4.1. A Bash Alias Is Text Expansion When Reading a Command

In an interactive Bash session:

```bash
alias ll='ls -lh'

# View alias definition
alias ll

# Use the alias (if the environment has the ls command)
ll

# Remove the alias after practicing
unalias ll
```

Bash inspects the name in **command position** and can replace the alias with its defined text *before* execution. Thus, `ll` is not a file named `ll` on disk and does not create an extra process merely for alias expansion; however, **the command the alias expands to** may still invoke an external program (`ls` in this example).

Bash aliases have several important limitations:

- They are usually enabled in **interactive shells**; in non-interactive Bash scripts, alias expansion is disabled by default. You can enable it via `shopt -s expand_aliases`, though writing functions or scripts is usually clearer for automation.
- Aliases are expanded when Bash **reads and parses the command line**, not while an external program is running. Defining an alias and using it immediately within the same pre-parsed construct (such as inside a function or a command group) may not produce the expected result.
- An alias replaces the recognized command portion; it **is not a function that accepts parameters with its own syntax**. When you need parameters, conditionals, and error handling, define a function.
- Quoted or escaped command names (such as `\ll`) do not undergo normal alias expansion.

### 4.2. A PowerShell Alias Maps a Name to a Command

```powershell
# Create an alias for an existing cmdlet
Set-Alias -Name list-demo -Value Get-ChildItem

# Check where the alias points
Get-Alias list-demo

# Invoke the command through the alias
list-demo

# Clean up the created alias
Remove-Item -LiteralPath Alias:list-demo
```

Unlike Bash, a PowerShell alias **references another command name**, rather than substituting an arbitrary syntactic string. Therefore, do not write `Set-Alias -Name ll -Value 'Get-ChildItem -Force'` expecting it to attach the `-Force` parameter automatically; if you need fixed parameters or custom logic, use a **function**.

Common examples in many PowerShell sessions are `cd` mapping to `Set-Location`, and `ls` often mapping to `Get-ChildItem`. Do not assume every alias always exists: profiles and PowerShell versions can change them. Query the active session with `Get-Alias` or `Get-Command`.

## 5. Functions: Naming Reusable Sequences of Operations

Functions are defined inside the shell environment and invoked like commands. Functions are well suited when you want to bundle logic, accept parameters, and manipulate the current session's state.

**Bash:**

```bash
greet_demo() {
  local person="${1:-friend}"
  printf 'Hello, %s!\n' "$person"
}

greet_demo "Minh"
type -t greet_demo   # function
unset -f greet_demo  # Remove the created function
```

**PowerShell:**

```powershell
function Greet-Demo {
    param([string]$Person = 'friend')
    "Hello, $Person!"
}

Greet-Demo -Person 'Minh'
Get-Command Greet-Demo | Select-Object Name, CommandType
Remove-Item -LiteralPath Function:Greet-Demo
```

Key distinctions:

- In Bash, **functions execute in the shell's context** (some constructs such as pipelines may run parts in a subshell). Therefore, a function can change the current session's directory with `cd`, set shell variables, and use `return` to return a status code.
- In PowerShell, **functions** can call cmdlets, run external programs, and output objects to the pipeline. Functions have their own variable scope under PowerShell rules; modifying outer session state requires understanding scopes.
- Functions normally exist only in the session where they were defined or where the script/profile defining them was loaded. Do not assume an external program or a new session automatically sees the current function.

External commands can be called *from inside* a function; therefore, a name being a function **does not mean** that everything the function does runs without creating a new process.

## 6. Built-ins: Provided by the Shell or Engine

A **Bash builtin** such as `cd`, `read`, `export`, or `printf` is implemented directly by Bash. `cd` must change the current directory of the shell itself; `export` alters how environment variables are passed to child processes. An ordinary external program cannot directly change the current directory or environment of its **parent shell** simply by altering its own process state.

```bash
# Check how Bash recognizes these commands
type -t cd
type -t export
type -t printf

# Explicitly request Bash's built-in command
builtin printf 'Using builtin: %s\n' 'success'
```

Some names have both a builtin and an external program (such as `printf`, `pwd`, `test`). The two implementations may differ in options or behavior. When you need the path to an executable file, use a dedicated lookup tool rather than assuming all commands sharing a name are identical.

In **PowerShell**, built-in commands in the form of cmdlets typically follow `Verb-Noun` naming:

```powershell
Get-Command Set-Location | Select-Object Name, CommandType, Source
Get-Command Get-ChildItem | Select-Object Name, CommandType, Source
```

Their `CommandType` is usually `Cmdlet`. Comparing `cd` or `ls` using `Get-Command -All` shows that aliases and cmdlets are **two distinct naming layers**, even though they may ultimately run the same functionality.

## 7. External Programs: Look Up the Path, Then Launch

**External programs** reside as files on the filesystem. In Bash, when no higher-priority definition is found, the shell can search the directories in `PATH` for an executable file. For example:

```bash
# Use only when git is installed on the machine
type -a git
command -v git
git --version
```

If Bash invokes the `git` program file from `PATH`, the operating system normally launches a **child process** to run it. Bash waits for or manages the process depending on how it was invoked (foreground/background), then receives its completion status; the exit code of the most recent command is typically inspected via `$?`.

```bash
git --version
printf 'Last exit code: %s\n' "$?"
```

In the example above, understand that `printf` is also a command: if you run another command before reading `$?`, the status may have already changed. `git --version` is merely a low-impact check example; the exit code depends on actual execution results.

**PowerShell** can also find external programs in `PATH`, using its own command-invocation mechanism:

```powershell
Get-Command git -All -ErrorAction SilentlyContinue |
    Select-Object Name, CommandType, Source

# If git is present, run the program and read its status
git --version
$commandSucceeded = $?          # Immediately capture git's success flag
$nativeExitCode = $LASTEXITCODE  # Capture git's exit code
"Succeeded: $commandSucceeded; exit code: $nativeExitCode"
```

`$LASTEXITCODE` is the numeric exit code of the most recent native program; `$?` is a Boolean success flag for PowerShell operations, **not the same data type as `$?` in Bash**. You must save `$?` immediately after the command being checked because executing another expression/command can overwrite it. When writing scripts combining PowerShell commands and native commands, choose the variable that matches what you intend to check.

If you must invoke **one specific file**, specify the path explicitly:

```bash
# Bash: example using an existing local file with execute permission
./tool --help
```

```powershell
# PowerShell: invoke a program in the current directory (if the file exists)
./tool.exe --help

# For paths containing spaces, use the call operator &
& 'C:\Program Files\Example\tool.exe' --help
```

These paths are **illustrative only** and do not exist by default on every machine. In many shells, typing just `tool` does not guarantee `./tool` will run: `PATH`, aliases, and colliding command names determine the outcome. In PowerShell, you must explicitly specify `./` or `.\` to run a file in the current directory when that directory is not in `PATH`.

## 8. In What Order Does the Shell Actually Choose a Command?

When receiving a command line, the shell must parse syntax first; only then does it resolve the command name. A simplified model helps visualize this:

```text
User input
        │
        ▼
Shell parses syntax, recognizes keywords
        │
        ▼
Applies shell-appropriate alias mechanism
        │
        ▼
Resolves command name by shell precedence rules
        │
        ├── Shell function / cmdlet / builtin
        │
        └── Program file or script
                    │
                    ▼
              Execute and receive result
```

### 8.1. Bash

In a normal Bash session, a practical way to understand this is: **keywords and syntactic structures** are handled during parsing; **aliases** (if enabled) are expanded when reading the command name; after that, command lookup normally prioritizes **function → builtin → external file via `PATH`**. There are exceptions involving *POSIX mode*, *special builtins*, and explicit invocations such as `command`, `builtin`, or paths containing `/`; do not treat the simplified diagram as an invariant rule for every Bash mode.

Useful commands:

```bash
# View all ways Bash knows a name
type -a printf
type -a ls

# View the priority type for a name (alias/keyword/function/builtin/file)
type -t printf
type -t if

# Portable lookup in POSIX shells; output can be an alias/function/builtin name
command -v printf

# Search only for executables via PATH (Bash-specific)
type -P printf
```

`command -v` **does not guarantee the result is an absolute path**: a shell can return a builtin, alias, or function name. `type -P` in Bash actively searches for an executable file in `PATH`; even if a builtin shares the name, it can still locate the external program version.

To observe name collisions **without modifying system commands**, try this in interactive Bash:

```bash
demo_order() { printf 'Calling function\n'; }
alias demo_order='printf "Calling alias\n"'

type -a demo_order
demo_order   # Alias is expanded before function lookup
\demo_order  # Backslash prevents alias expansion; function is called

unalias demo_order
unset -f demo_order
```

If you run that same example inside a **non-interactive script**, aliases may not expand; that is precisely why you should check the execution context before relying on aliases in automated workflows.

Two specialized invocation forms in Bash:

```bash
# Bypass shell functions during command lookup (can still select a builtin)
command printf '%s\n' 'command example'

# Request a Bash builtin, skipping any function of the same name
builtin printf '%s\n' 'builtin example'
```

`command` is a builtin used for command lookup/execution; it **is not a mechanism that disables every alias in every syntactic position**. Aliases already expanded during parsing can take effect before `command` runs. When you need exact verification, inspect `type -a` and use an explicit path to the external file if that is your target.

### 8.2. PowerShell

For command names without an explicit path, PowerShell normally resolves in this order of precedence: **alias → function → cmdlet → external command** (script or application according to their respective search rules). PowerShell does not perform Bash-style text-expansion aliases.

```powershell
# List all definitions sharing the same name that PowerShell finds
Get-Command -Name ls -All |
    Select-Object Name, CommandType, Definition, Source

# Distinguish an alias from its target cmdlet
Get-Alias -Name cd -ErrorAction SilentlyContinue
Get-Command -Name Set-Location

# Search only for an external program, if present
Get-Command -Name git -CommandType Application -ErrorAction SilentlyContinue
```

`Get-Command -All` reveals **colliding candidates**, while standard `Get-Command` shows the command prioritized under current rules. For a specific file like `./tool.exe`, specifying the path helps avoid name conflicts with aliases and modules.

**Classic example:** In Windows PowerShell 5.1, `curl` is commonly an alias for `Invoke-WebRequest`, so its parameter syntax differs from `curl.exe`. In modern PowerShell, this alias is generally no longer present by default. Verify with `Get-Command curl -All`; on Windows, invoke `curl.exe` explicitly when you need the native program and it is installed. **Do not guess based on the name `curl`.**

## 9. Same Word, Different Meaning Across Bash, PowerShell, and CMD

| Name or Syntax | Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| `cd` | Usually a builtin that changes directory | Usually an alias to `Set-Location` | Internal command to change directory |
| `ls` | Usually an external program; may have an alias | Usually an alias to `Get-ChildItem` | Not a standard internal command; may invoke an external program if installed |
| `type` | Builtin to identify command type | Usually an alias to `Get-Content` | Internal command to print file contents |
| `if` | Control-flow syntax keyword | Control-flow syntax keyword | Conditional construct interpreted by CMD |
| `echo` | Usually a builtin; an external file may exist | Usually an alias to `Write-Output` | Internal command |
| `where` | Not a standard Bash command-lookup tool | Usually an alias to `Where-Object` | `where.exe` is a Windows program for finding executables |

**CMD** has internal commands such as `dir`, `cd`, `echo`, and `set`, and control constructs such as `if` and `for`. CMD does not have a shell function system like Bash or PowerShell; in batch files you can use a subroutine `call :label_name`, though the mechanism differs from functions. Shorthands created with `doskey` are **interactive command-line macros**, and do not behave like Bash or PowerShell aliases across all batch contexts.

In CMD, `where.exe git` locates the `git` program reachable via the current directory/`PATH`; **it does not list internal commands** like `cd`. `help cd` is how you consult syntax for a CMD builtin. On Windows, `where.exe` can be called explicitly from PowerShell to avoid confusion with the `where` alias.

## 10. When Does a Command Create a New Process and Affect the Current Session?

What matters is not just the command name, but also **execution scope**:

| Scenario | What Typically Happens | Takeaway to Remember |
| --- | --- | --- |
| Bash executes the `cd` builtin | The shell changes its current directory | Subsequent commands see the new directory |
| Bash calls a function containing only builtins | Usually runs in the current shell context | The function can alter shell state; certain pipelines/subshells are exceptions |
| Bash invokes `git` from an executable file | The OS launches an external program | The child process does not directly alter the parent shell's environment |
| PowerShell calls `Set-Location` | The cmdlet updates the PowerShell session's location | Subsequent commands use the new location |
| PowerShell invokes a native application | The application runs as an external process | Track exit codes with `$LASTEXITCODE` |
| Bash launches a nested `bash` | Creates a child shell session | `cd` inside the child shell does not change the parent shell's directory after `exit` |

Some commands can affect the parent process's state **through a dedicated mechanism** (for example, the shell actively sourcing a file with `source`/`.` in Bash); this differs from an external program merely setting its own environment variables.

Hands-on Bash example:

```bash
# Run in interactive Bash; no files need to be created
show_dir() { pwd; }

show_dir
cd ..
show_dir

# Clean up the custom function
unset -f show_dir
```

Because `cd` is a builtin and `show_dir` is a function, the second `pwd` output reflects that the current shell's directory has changed. When working inside an active project directory, you can use `pwd` to note the old path and return afterward.

## 11. Diagnostic Method When a Command Behaves Unexpectedly

### In Bash

```bash
# Step 1: Which definitions exist for the command name?
type -a command_name

# Step 2: Which type does Bash prioritize?
type -t command_name

# Step 3: Is there an external program of the same name in PATH?
type -P command_name
```

`command_name` here is a **placeholder**: replace it with an actual name like `git`, `ls`, or `printf`. Do not type it verbatim into the shell and treat a `not found` result as a system error.

If you want to inspect Bash's `PATH`, use `printf '%s\n' "$PATH"`. When a tool is installed yet the shell cannot find it, check the executable's location, the order of directories in `PATH`, and whether the shell has reloaded its configuration. Bash can cache external command lookups in a hash table; `hash -r` can clear this table when paths have just changed, though you should only use it after understanding the cause.

### In PowerShell

```powershell
# Inspect name collisions and resolution order
Get-Command -Name 'git' -All -ErrorAction SilentlyContinue |
    Format-Table CommandType, Name, Source

# Check alias specifically if you suspect redirection
Get-Alias -Name 'git' -ErrorAction SilentlyContinue

# View PATH directories declared in the current session
$env:PATH -split [IO.Path]::PathSeparator
```

In PowerShell, use `Get-Command` to look up commands; do not use `type` out of Bash habit, because `type` is commonly an alias for reading file contents (`Get-Content`). If a command points to an external program yet fails to run, verify `Source`/file path and execute permissions. For `.ps1` scripts on Windows, **execution policy** can also affect running scripts; that is a separate issue from name resolution order.

### Easily Confused Mistakes

| Symptom | Possible Cause | Right Direction to Fix |
| --- | --- | --- |
| `ll` works in a Bash terminal but not in a script | Aliases are enabled only for interactive sessions | Use a function or the full command inside scripts |
| `curl` accepts different parameters than expected in PowerShell | Alias/cmdlet collision with the native program | Run `Get-Command curl -All`; call `curl.exe` explicitly when present |
| `which` points to a file but the command actually runs a function | `which` may only search files in `PATH` | Use `type -a` in Bash or `Get-Command -All` in PowerShell |
| `git` reports not found even though the file exists on disk | `PATH` lacks the right directory or wrong name | Check the actual path, execute permission, and active session's `PATH` |
| `cd` in a child program fails to change the terminal directory | A child process cannot directly modify parent shell state | Run the builtin/cmdlet in the current shell or explicitly source the appropriate script |
| Defining a function with a common command name gives strange output | A function or alias is taking precedence | List all definitions and invoke explicitly if needed |

## 12. Exercises and Suggested Solutions

**Exercise 1 — Classify command names in Bash.** Predict the types of `if`, `cd`, `printf`, and `git`; then run:

```bash
type -t if
type -a cd
type -a printf
type -a git
```

**Hint:** `if` is a keyword; `cd` is usually a builtin; `printf` may be a builtin and also have an external version; `git` is usually an external file if installed. The output from your own session is the final authority. If `git` is absent, not finding it only means it is not in the current search path, not that it is absent everywhere on the machine.

**Exercise 2 — Spot PowerShell aliases.** In PowerShell, run:

```powershell
Get-Command cd -All
Get-Command Set-Location
Get-Command type -All
```

**Question:** Are `cd` and `Set-Location` two separate executable files? Does `type` mean the same thing as in Bash?

**Hint:** `cd` is usually an alias to the `Set-Location` cmdlet; `type` in PowerShell is usually an alias for `Get-Content`, unlike Bash's `type` builtin used to identify command types.

**Exercise 3 — Distinguish aliases and functions.** A Bash script contains:

```bash
alias sayhi='printf "Hello\n"'
sayhi
```

**Question:** Why can a non-interactive script report `sayhi: command not found` even though typing those two lines directly in interactive Bash works?

**Hint:** Bash does not expand aliases by default in non-interactive scripts. Use a function instead:

```bash
sayhi() { printf 'Hello\n'; }
sayhi
```

**Exercise 4 — Choose the right command for tracing.** A colleague types `where git` in PowerShell and gets a result unlike `where.exe git` in CMD. Explain why.

**Hint:** `where` in PowerShell is usually an alias for `Where-Object` to filter pipeline objects. `where.exe` is the Windows path-lookup program. Check with `Get-Command where -All` and include the extension when you want the external program.

## 13. Key Takeaways

- **Keywords** are grammar elements parsed by the shell, **aliases** alter how a command is invoked, **functions** encapsulate logic, **builtins/cmdlets** are provided by the shell environment, and **external programs** are invoked from executable files or scripts.
- Bash and PowerShell have **different alias mechanisms**: Bash expands text during parsing, while PowerShell maps a name to a command.
- Command name precedence order and `PATH` contents decide which program actually runs. When you need certainty, check inside the **active session** with `type -a`/`type -t` or `Get-Command -All`.
- Writing safe, testable scripts requires choosing the right command type, paying attention to quoting, variable scope, and processes, and checking exit codes with shell-appropriate syntax.
