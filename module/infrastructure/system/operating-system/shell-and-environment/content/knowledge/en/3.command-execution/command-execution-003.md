# Command Name Resolution Order by Shell

When you enter a line such as `python --version`, `ls`, or `where something`, the shell does not necessarily invoke an executable file of the same name right away. A command name may collide with an **alias**, **shell function**, **built-in command**, **cmdlet**, or **external program**. Each shell has its own rules to decide what that name means.

In the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, understanding command name resolution order is fundamental to safe command execution: finding the right program, configuring `PATH`, avoiding errors caused by quoting and aliases, writing testable Bash/PowerShell scripts, and diagnosing failures in terminals, IDEs, and CI. This lesson belongs to the **Command Execution** chapter and focuses on the question: **When multiple entities share the same name, which one will the shell execute and how do you verify that choice?**

## 1. What Is Command Resolution?

Suppose the following coexist:

- An alias named `build`, a shorthand for a longer command.
- A user-defined function `build`.
- A `build` program in a directory on `PATH`.

For the command `build`, the shell must choose which target to run. That process is called **command resolution** or **command lookup**. Do not confuse it with **file path lookup**: aliases, functions, and built-ins are not necessarily files that can be found on disk.

A command statement typically passes through two related but distinct stages:

1. **Reading and parsing:** the shell identifies language keywords, operators, quoting, pipeline structures, and may expand aliases. These actions can occur **before** the program-lookup step.
2. **Command resolution and execution:** once a command name to execute is identified, the shell looks up a function, builtin/cmdlet, or executable according to its own rules; it then handles arguments, I/O streams, and the exit code.

```mermaid
flowchart TD
    A["User enters command"] --> B["Shell parses syntax and quoting"]
    B --> C["Recognize keywords and aliases per shell rules"]
    C --> D{"What is the invoked name?"}
    D --> E["Function / builtin / cmdlet"]
    D --> F["Command with an explicit path"]
    D --> G["Program found via PATH"]
    E --> H["Execute"]
    F --> H
    G --> H
    H --> I["Output, errors, and completion status"]
```

The diagram depicts conceptual steps only. **The actual order among command types depends on the shell** and sometimes on its operating mode or configuration.

### A Command Name Alone Is Not Enough to Identify a Program

| Input Form | Important Meaning to Note |
| --- | --- |
| `git` | Bare name without a path: the shell must apply its resolution order. |
| `./git` (Bash/Unix) | Explicit relative path: executes the file in the current directory if permitted and properly formatted. |
| `/usr/bin/git` | Unix-like absolute path: skips searching for `git` in `PATH`. |
| `.\git.exe` (PowerShell/Windows) | Explicit relative path to an application in the current directory. |
| `C:\Tools\git.exe` | Windows absolute path; when spaces are present, use proper quoting/invocation syntax. |

Specifying a path avoids command name collisions, but **it does not by itself guarantee the file is safe**, executable, or passed arguments accurately.

## 2. Bash: Aliases, Functions, Builtins, and `PATH`

In **default Bash** (without POSIX mode enabled), you can understand the process in this order:

| Layer | Check or Action | Examples |
| --- | --- | --- |
| 1. Shell syntax | Bash recognizes reserved keywords in appropriate syntactic positions; aliases can be expanded **when the shell reads the command**. This is not yet executable lookup. | `if`, `for`, `case`; alias `ll`. |
| 2. Shell function | For names containing no `/`, Bash looks for a defined function with that name. | `deploy() { ...; }`. |
| 3. Shell builtin | If no matching function exists, Bash looks for a builtin. | `cd`, `printf`, `read`, `export`. |
| 4. Executable | If neither function nor builtin is found, Bash searches `PATH` and may use its path cache (*hash table*). | `git`, `python3`. |

If the invoked name **contains a `/`**, such as `./tool` or `/opt/bin/tool`, Bash uses that path to execute directly rather than running bare-name lookup on `PATH`.

> **Do not state "aliases always come first in the command list" as a purely runtime rule.** Aliases are substituted during the syntax-reading stage rather than invoked as a process or function. Reserved keywords are likewise recognized by syntactic context; for example, `if` opens a conditional construct, not an executable name to search in `PATH`.

### Aliases in Bash

In interactive Bash, an alias can be created as follows:

```bash
alias lesson_list='ls -l'
type -a lesson_list
lesson_list
unalias lesson_list
```

Bash replaces `lesson_list` with `ls -l` while reading the command. Each command should be placed on a separate line in this experiment. Because Bash reads and expands aliases before execution, defining an alias and using it in **the same already-read syntactic unit** may not give the expected result.

**Important characteristic:** By default, Bash **does not expand aliases in non-interactive shells** (such as when running a script file with `bash script.sh`). You can enable `shopt -s expand_aliases` before Bash reads commands needing expansion, though in automation scripts, functions or executables with explicit paths are usually easier to test. In addition, aliases mainly apply to words in command-name position; they do not replace every matching text string.

### Functions Can Shadow Builtins

Run the following in Bash. Parentheses place the experiment in a **subshell** so no colliding function remains in your main session:

```bash
(
  printf() {
    builtin printf '%s\n' 'Ran the printf function'
  }

  type -a printf
  printf 'This line does not go to the builtin'
  command printf 'Calling builtin directly: %s\n' 'success'
)
```

Here:

- `type -a printf` lists multiple entities sharing the name that Bash knows about: the newly created function, the builtin, and possibly an external `printf` executable on `PATH`.
- `printf ...` calls **the function** because functions have higher priority than builtins in default Bash.
- `builtin printf ...` explicitly invokes the builtin; `command printf ...` **bypasses shell functions** during lookup. For `printf`, it calls the built-in command.
- After the subshell ends, the function definition inside it does not affect the parent Bash session.

If you want to invoke the `printf` **executable** instead of the builtin, use the actual path to that executable (found via `type -P printf`), if installed on the machine.

### Tools to Determine What Bash Will Run

```bash
type -a git
type git
command -v git
command -V git
type -P git
```

| Tool | Question Answered |
| --- | --- |
| `type name` | How does Bash currently interpret the name: alias, function, builtin, or file? |
| `type -a name` | What candidates exist under the same name? |
| `command -v name` | How is the command name recognized by Bash? Output may be a path or an alias/function/builtin representation. |
| `command -V name` | More descriptive explanation of the command type found. |
| `type -P name` | Executable path found via program lookup, ignoring alias/function/builtin priority. |
| `hash`, `hash -t name` | View Bash's remembered command path table, if populated. |
| `hash -r` | Clear remembered paths so Bash searches again when needed. |

If a program is not installed, some of the lookup commands above may return a non-zero status or print no path; that is a valid result, not a bug in the lookup tool.

`which git` is usually an **external program** and may only search `PATH`. Therefore, `which` is not a reliable way to determine aliases, functions, or builtins that the current Bash session will actually call. When checking precedence in Bash, prefer `type` and `command -v`.

### How Do `command`, `builtin`, and Explicit Paths Differ?

```bash
command printf '%s\n' hello
builtin printf '%s\n' hello
/usr/bin/printf '%s\n' hello
```

This snippet illustrates three strategies:

- `command name` avoids calling a colliding shell function, **but can still choose a builtin**.
- `builtin name` asks Bash to execute the builtin of that name; unsuitable if the name only exists as an external program.
- `/usr/bin/printf` is an **example path on many Unix-like systems**; it only runs if the file actually exists there. An explicit path selects the executable without invoking a function or builtin of the same name.

Using a backslash like `\printf` prevents alias expansion for that token, but **does not bypass functions and builtins**. That is an important distinction when handling shadowed command names.

### Path Caching and `PATH` Order in Bash

`PATH` is a list of directories, typically colon-separated on Unix-like systems. When looking up an executable by name, Bash checks directories in the specified order; earlier paths normally win if a matching name is found. Bash can remember found paths in a hash table to speed up subsequent calls.

```bash
printf '%s\n' "$PATH"
type -a python3
hash
```

Changing `PATH`, reinstalling a program, or moving an executable can change resolution outcomes. Check **the order of directories in `PATH`**, existing aliases/functions, and cached paths, rather than merely checking "whether the program is installed on the machine."

Placing an untrusted directory or the current directory (`.`, including an empty segment in certain POSIX path-search mechanisms) ahead of system directories can cause a bogus program with the same name to run unexpectedly. Do not arbitrarily prepend directories that accept files from uncontrolled sources to `PATH`.

### When Bash Runs in POSIX Mode

POSIX *special builtins* have different precedence rules than normal Bash order. When `set -o posix` is enabled or Bash runs in an appropriate POSIX mode, **special builtins** are looked up before shell functions. This helps explain why the same command name can behave differently between standard `bash` and `sh`/POSIX-compliant shells.

Examples of POSIX special builtins include `:`, `.`, `eval`, `exec`, `export`, `readonly`, `set`, `shift`, `trap`, and `unset`. Variable assignment persistence and error rules for special builtins can also differ from regular builtins.

## 3. PowerShell: Alias → Function → Cmdlet → External Program

PowerShell uses a **unified command system** covering aliases, functions, cmdlets, and external commands. When called by bare name without a path, the general precedence order is:

1. **Alias**: shorthand name mapped to another command.
2. **Function**: PowerShell function defined or imported from a module.
3. **Cmdlet**: .NET command provided by PowerShell or a module.
4. **External command**: external scripts and applications, such as `.ps1`, `.exe`, or appropriate OS programs.

PowerShell can auto-load modules during command discovery; therefore module imports, session configuration, and PowerShell versions can alter the available candidates.

| Invocation | Common Type | Notes |
| --- | --- | --- |
| `ls` | Alias on many Windows PowerShell setups. | Do not assume `ls` is always a Unix executable; check with `Get-Command ls -All`. |
| `Get-ChildItem` | Cmdlet. | PowerShell's standard file/directory listing command. |
| `Get-Date` | Cmdlet. | Can be shadowed by a colliding alias or function. |
| `git` | External application if installed and visible via `PATH`. | Can be shadowed by a function or alias named `git`. |
| `./tool` or `.\tool.exe` | Relative path. | Targets the exact file at that path, if it exists and is runnable. |

### Creating a Name Collision to Observe Precedence

The PowerShell snippet below uses a dedicated test name and cleans up definitions after practice:

```powershell
function Invoke-ResolutionLesson {
    'FUNCTION was called'
}
Set-Alias -Name Invoke-ResolutionLesson -Value Write-Output

Get-Command Invoke-ResolutionLesson -All |
    Select-Object Name, CommandType, Definition

Invoke-ResolutionLesson 'ALIAS was called'
Remove-Item Alias:Invoke-ResolutionLesson
Invoke-ResolutionLesson
Remove-Item Function:Invoke-ResolutionLesson
```

When both an alias and a function share a name, `Get-Command -All` displays both. The first invocation picks the **alias** to `Write-Output` and prints `ALIAS was called`. After removing the alias, the same name falls through to the **function**, printing `FUNCTION was called`. This directly demonstrates that typing the same name does not guarantee invoking the same target.

In PowerShell, **script scope** differs from process boundaries: running `./script.ps1` normally runs inside the current PowerShell process with its own script scope. Do not infer that every PowerShell script is a separate executable or child PowerShell process.

### Command Lookup Tools in PowerShell

```powershell
Get-Command git
Get-Command git -All
Get-Command Get-ChildItem -All
Get-Command git -CommandType Application -ErrorAction SilentlyContinue
Get-Alias
```

| Tool | Purpose |
| --- | --- |
| `Get-Command name` | Identify the command PowerShell resolves for the name at query time. |
| `Get-Command name -All` | List colliding commands across types or locations, revealing shadowed targets. |
| `Get-Command -CommandType Application` | Filter for external applications without mixing in aliases, functions, or cmdlets. |
| `Get-Alias` | View currently defined aliases. |
| `Get-Command name \| Format-List *` | Inspect detailed command properties when investigating deeply, such as type and source. |
| `$env:PATH` | Inspect the external-program search directories used by the PowerShell process. |

When calling a name from PowerShell, **prefer querying `Get-Command -All`**, because searching files on disk cannot reveal aliases, functions, and cmdlets sharing the same name.

### Avoiding Confusion Between Aliases and External Programs

PowerShell on Windows commonly defines an alias `where` pointing to `Where-Object`, while Windows also includes the `where.exe` executable lookup utility. These are two commands with different purposes:

```powershell
Get-Command where -All
Get-Command where.exe -All
where.exe python
```

`where.exe python` specifies the file extension to target the Windows program directly (if available). Meanwhile `where` alone may resolve to the alias. **The output of `where.exe` does not include PowerShell aliases, functions, or cmdlets**; therefore do not use its output to conclude that PowerShell will definitely run that executable when you type the bare name.

You can invoke a cmdlet qualified by module name, for example:

```powershell
Microsoft.PowerShell.Management\Get-ChildItem
```

This specifies the cmdlet's source module and helps avoid collisions with simple aliases or functions of the same name. When running an executable by a path containing spaces, use the **call operator** `&`:

```powershell
& 'C:\Tools\My App\runner.exe' --help
```

The path `C:\Tools\My App\runner.exe` is an example only; replace it with the actual path on your machine. Single quotes alone only create a **string**; `&` instructs PowerShell to execute that string as a command.

### PowerShell Does Not Implicitly Execute Files in the Current Directory

In PowerShell, when a program sits in the current directory and that directory is not on `PATH`, typing the bare name is normally **not enough** to run it. Specify `.\tool.exe` on Windows or `./tool` on Unix-like systems. This rule reduces the risk of a maliciously named file in the working directory shadowing a desired system program.

Executable discovery can depend on the platform: Windows uses `PATHEXT` and extension-recognition rules; Unix-like systems require files to match system execution permissions/mechanisms. Do not guess precedence between `.ps1`, `.cmd`, and `.exe` files from filenames alone: **use `Get-Command -All` to inspect actual candidates**.

## 4. Further Comparison: POSIX `sh`, Zsh, Fish, and Windows `cmd.exe`

No single resolution order applies to all shells. Shells differ in language design, alias features, functions, builtins, and external program discovery.

| Shell | Rules to Remember | Inspection Tools |
| --- | --- | --- |
| **Default Bash** | Aliases expand when reading commands (if enabled); then function → builtin → executable via `PATH`. | `type -a name`, `command -v name`. |
| **POSIX `sh`** | Keywords/syntax recognized first; special builtins have special precedence, followed by functions and other utilities per POSIX rules. Exact alias/hash behavior varies by implementation. | `command -v name`; `type` if provided by the shell. |
| **Zsh** | Aliases can expand when reading commands; functions, builtins, and executables resolve per Zsh's rules; also supports *global aliases* affecting positions outside the command name. | `whence -va name`, `type -a name`. |
| **Fish** | Functions, builtins, and executables resolve per Fish's rules. Aliases in Fish are typically created as functions; *abbreviations* expand mainly during interactive typing. | `type -a name`, `functions -q name`. |
| **PowerShell** | Alias → function → cmdlet → external command; modules and session state affect available commands. | `Get-Command name -All`. |
| **Windows `cmd.exe`** | Internal commands are handled by `cmd.exe`; external programs are searched via name, current directory, and `PATH`, with extensions via `PATHEXT`. DOSKEY macros, if present, expand on interactive input, not as executables. | `where name`/`where.exe name` for files; `help` for internal commands. |

### POSIX `sh` Is Not Necessarily Bash

On Unix-like systems, `/bin/sh` may point to `dash`, `ash`, Bash in compatibility mode, or another shell. When writing scripts with `#!/bin/sh`, do not assume Bash-specific syntax or utilities such as `[[ ... ]]`, `type -a`, `shopt`, or `BASH_SOURCE`.

Under POSIX's resolution model, **special builtins** (such as `export`, `readonly`, `set`) hold special precedence relative to user-declared functions; default Bash and Bash POSIX mode can differ here. Verify the actual shell and its supported syntax rather than running Bash examples verbatim under `sh`.

### Zsh and Fish Are Not Simply "Renamed Bash"

In Zsh, `whence -va ls` displays the candidates named `ls`; Zsh also has its own alias rules, including global aliases that can expand outside the initial command position. In Fish, `alias` creates a wrapper function and *abbreviations* operate during interactive input; thus the displayed aliases and their semantics differ from Bash.

```zsh
whence -va ls
```

```fish
type -a ls
functions -q ls; and echo 'Function named ls exists'
```

Each example is tagged for its specific shell: do not copy Fish's `functions -q` syntax into Bash, or Zsh's `whence` syntax into PowerShell assuming they are equivalent.

### `cmd.exe`: Internal Commands, Current Directory, and `PATHEXT`

In Windows Command Prompt, commands like `dir`, `cd`, or `set` are internal `cmd.exe` commands; you cannot conclude they do not exist just because `where dir` finds no `dir.exe` file.

When entering an external program name without a path, `cmd.exe` may search the current directory before `PATH` directories. `PATHEXT` specifies which extensions count as commands callable without typing the extension, such as `.COM`, `.EXE`, `.BAT`, `.CMD` per Windows configuration. System policies and environment settings can adjust search behavior; inspect the actual configuration rather than assuming all machines behave identically.

In a `cmd.exe` window you can check:

```bat
echo %PATH%
echo %PATHEXT%
where git
help dir
```

`where` searches for **files** and does not detect internal commands like `dir` or input macros. In PowerShell, if you want to run Windows's `where` tool, specify `where.exe` explicitly to avoid the `where` alias.

## 5. Comparison Table of Easily Confused Scenarios

| Situation | Bash | PowerShell | `cmd.exe` |
| --- | --- | --- | --- |
| Alias and function share the same name | Alias can expand when reading the command in enabled contexts, before Bash considers functions. | Alias has higher precedence than function. | No Bash-style shell functions; DOSKEY macros, if defined, have separate mechanics. |
| Function collides with builtin/cmdlet | Function beats builtin in default Bash; watch POSIX mode. | Function beats cmdlet. | Internal commands are handled by `cmd.exe`. |
| Calling an executable in the current directory | Write `./tool` when not wanting to rely on `PATH`. | Write `.\tool.exe` (Windows) or `./tool` (Unix-like). | Current directory is often searched for bare names, depending on policy. |
| External program collides with an alias | Alias can alter the command name upon expansion. | Alias beats external application. | Checks internal commands and macros; then file search mechanism. |
| Command to view colliding candidates | `type -a name`. | `Get-Command name -All`. | `where name` shows file candidates only. |
| Invoking a builtin shadowed by a function | `builtin name`. | Depends on cmdlet and module; can use qualified name `ModuleName\CommandName`. | Use `cmd.exe` internal command syntax. |
| What is `PATH` used for? | Locates executables when unresolved at earlier tiers. | Locates external commands when unresolved at earlier tiers. | Locates external executables per Windows rules. |

**Important:** "Having the same name on `PATH`" does not mean "having higher priority than an alias/function." Conversely, specifying an executable path bypasses bare-name lookup, yet still remains subject to OS permissions and shell argument-passing rules.

## 6. Real-World Scenarios: Why Does the Wrong Program Run?

### Case 1: Typing `python` Runs the Wrong Version

Suppose the system has multiple Python installations, one from a version manager and one from the system. The outcome depends on aliases/functions, `PATH` order, and executable discovery:

**Bash:**

```bash
type -a python
command -v python
printf '%s\n' "$PATH"
python --version
```

**PowerShell:**

```powershell
Get-Command python -All |
    Select-Object Name, CommandType, Source, Definition
$env:PATH
python --version
```

If `python` does not exist, these checks may return "not found"; that is useful evidence to record. If `Get-Command -All` lists aliases/functions and multiple executables, inspect whichever command has priority. On Windows you may encounter *App Execution Aliases* or stubs under `WindowsApps`, so an application entry shown may not be the interpreter you intended.

### Case 2: A Script Behaves Differently from an Interactive Terminal

In a Bash terminal, a user defines an alias to shorten a command; however, running a script file via `bash script.sh` does not recognize that alias. The reason is that aliases are normally expanded only in interactive sessions by default; furthermore, each shell process only sees the definitions and configurations it has loaded.

The fix is to identify the exact program needed, explicitly declare a function inside the script, or use an executable with an explicit path/name. In PowerShell, commands after importing a module can also differ from a session without that module because new functions/cmdlets appear and change precedence.

### Case 3: A Common Command Name Is Shadowed

In Windows PowerShell, typing `where` may invoke the `Where-Object` alias, whereas in `cmd.exe`, `where` normally runs the file-search utility. The two different outcomes stem from **shell resolution rules**, not necessarily a wrong `PATH`.

To invoke the Windows utility directly from PowerShell, run `where.exe`; to see how PowerShell interprets the name, run `Get-Command where -All`. Similarly, if a function named `git` is defined in Bash, `type -a git` detects that the function is shadowing the `git` executable.

### Case 4: Paths from an Untrusted Environment

A script needs to run a system tool, but `PATH` contains a directory writable by others at the front of the list. A bogus executable with the same name can be chosen first. Prevent this by keeping `PATH` appropriately scoped, avoiding uncontrolled working or publicly writable directories in command search lists, verifying executable sources, and specifying explicit program paths when strict determinism is required.

Absolute paths also need care across multi-environment deployments: a fixed path valid on one machine may not exist inside another container or runner. What matters is **the process of identifying and verifying the program source**, not blindly hardcoding fixed paths in every script.

## 7. Diagnostic Workflow for a Problematic Command Name

When someone says "the command is installed on the machine, yet it runs the wrong thing or isn't found," check step by step:

1. **Which shell is it?** Identify Bash, Zsh, Fish, PowerShell, POSIX `sh`, or `cmd.exe`. A familiar statement can mean something else in another shell.
2. **Is the name resolving to an alias/function/builtin/cmdlet?** Use `type -a` in Bash, `Get-Command -All` in PowerShell, or the corresponding tool.
3. **Is an explicit path used?** If it is a bare name, the shell searches through precedence layers. If it is `./tool` or `.\tool.exe`, verify that exact file.
4. **Are `PATH` and related variables right?** Check directory order, `PATHEXT` on Windows where applicable, and environment differences between IDE/CI and terminal.
5. **Are arguments and quoting parsed properly?** For example, filenames containing spaces must be quoted per shell syntax. In PowerShell, a quoted path needs `&` to be invoked as a command.
6. **Observe the actual execution output:** compare the executable that actually ran, stderr, and exit code; do not treat `which`/`where` finding a file as proof that the shell prioritizes that file.

A utility may **exist on the machine** yet not reside in the current session's `PATH`; or it may exist in `PATH` yet be shadowed by a colliding alias/function. Distinguishing these two cases significantly cuts down troubleshooting time.

## 8. Hands-On Verification Exercises

### Exercise A — Bash Resolving a Function Colliding with a Builtin

Run in Bash:

```bash
(
  echo() { builtin printf 'FUNCTION echo\n'; }
  type -a echo
  echo 'test'
  command echo 'test'
  builtin echo 'test'
)
```

Explain why the last two lines differ from `echo 'test'`; identify which target is invoked in each case. Note that this snippet is wrapped in a subshell so the function does not persist afterward.

### Exercise B — PowerShell Resolving Colliding Names

Run in PowerShell:

```powershell
function Invoke-ResolutionCheck { 'FUNCTION' }
Get-Command Invoke-ResolutionCheck -All
Set-Alias Invoke-ResolutionCheck Write-Output
Get-Command Invoke-ResolutionCheck -All
Invoke-ResolutionCheck 'ALIAS'
Remove-Item Alias:Invoke-ResolutionCheck
Invoke-ResolutionCheck
Remove-Item Function:Invoke-ResolutionCheck
```

Observe the ordering of `Alias` and `Function` in `Get-Command -All`, and explain why the output changes once the alias is removed.

### Exercise C — Distinguishing Bare Names and Paths

No new executable needs to be created. Pick a program **already installed on your machine**, such as `git`, then:

- In Bash, compare `type -a git` with `type -P git` and `command -v git`.
- In PowerShell, compare `Get-Command git -All` with `Get-Command git -CommandType Application`.
- If multiple candidates appear, explain which target runs when you type `git` and how to specify the exact executable you want.

After this lesson, remember: **a command name alone does not fully determine what runs**. Before editing `PATH` or reinstalling tools, check which shell is resolving the command, whether an alias/function/builtin/cmdlet is shadowing it, and what the actual executable list is. This approach makes scripts, pipelines, and exit code handling in Bash and PowerShell predictable, safe, and testable.
