# Command Completion and Help Lookup

When working in a terminal, users often know **their goal** without remembering the exact command name, flags, or path. Rather than guessing through trial and error or pasting an unverified command from the Internet, rely on two built-in capabilities of command-line environments:

1. **Command-line completion:** the shell or line editor suggests the rest of what you are typing.
2. **Command discovery and help lookup:** locating the exact command that gets resolved, reading its syntax, parameters, examples, and preconditions before executing.

In **Bash**, familiar workflows involve pressing `Tab` and running `type`, `help`, `man`, `info`, `apropos`, and `--help`. In **PowerShell**, corresponding tools include `Get-Command`, `Get-Help`, `Get-Member`, and host/PSReadLine completion. In **Windows CMD**, there is configurable filename completion along with `help`, `/?`, and `where`.

This lesson belongs to the **Terminal Interaction** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The focus is not memorizing every shortcut, but building the habit of **finding the right command – checking syntax – verifying how the shell resolves it – completing arguments safely – and only then running it**, especially when working with paths, quoting, environment variables, pipelines, and scripts.

## 1. Two complementary steps that are not the same

**Completion** answers: "Given the characters I have typed so far, what valid continuations exist?"

**Help** answers: "What does this command do, what arguments does it take, how does it signal errors, and what examples apply?"

| Situation | Use completion to | Use help to |
| --- | --- | --- |
| Cannot recall exact executable name | Suggest names starting with your prefix. | Check where the real executable lives and what it does. |
| Long paths with spaces | Fill in context-appropriate path text. | Verify pathname/option rules of the target command. |
| Forgot an option flag | Some completers suggest option names. | Read what the option means, valid values, and side effects. |
| Aliases or functions exist | Can complete known names. | Check whether an alias/function shadows the real command. |
| Native command and shell builtin share a name | May display identical names. | Distinguish which version will actually execute. |
| Running scripts in CI | Little or no interactive completion used. | Consult help and docs to write explicit, unambiguous arguments. |

**Completion is not a validator.** A suggested completion does not confirm that a command will succeed, is safe, matches your installed version, has permissions, or avoids data loss.

```mermaid
flowchart TD
    A["Have an operational goal"] --> B["Identify the active shell"]
    B --> C["Locate command name and resolution target"]
    C --> D["Read help / syntax / examples"]
    D --> E["Use completion to reduce typos"]
    E --> F["Check quoting, paths, and side effects"]
    F --> G["Run with test or controlled inputs"]
    G --> H["Inspect stdout, stderr, and exit status"]
```

## 2. Who provides completion?

When you press a key in a terminal, several software layers participate:

- **Terminal emulator:** captures keystrokes and sends characters or control sequences to the running program.
- **Interactive shell:** Bash, PowerShell, CMD, or another shell processing the command line.
- **Line editor:** Bash typically uses **Readline**; PowerShell can use **PSReadLine**; CMD has its own line-input handler.
- **Completion engine / completion scripts:** computes suggestions from commands, variables, paths, parameters, or dynamic data.

In a non-interactive script run like `bash script.sh`, nobody is pressing `Tab`; **completion is an interactive authoring aid**, not an automation requirement.

### 2.1. Conditions required for shortcuts to work

How `Tab`, `Ctrl+Space`, `Ctrl+R`, or arrow keys behave depends on:

1. Shell and version.
2. Interactive mode and shell configuration.
3. Readline, PSReadLine, or line-editor availability.
4. Whether the terminal/IDE/SSH client intercepts the key.
5. Whether completion scripts and the target tool are installed.

For example, in Bash you can check for the `i` flag in `$-`:

```bash
case $- in
  *i*) printf 'Bash is in interactive mode\n' ;;
  *)   printf 'Bash is not in interactive mode\n' ;;
esac
```

This is a **Bash-oriented** check; `$-` holds active shell flags, not a job list. It explains why the same environment supports Tab completion at a terminal prompt yet lacks it inside a CI script.

## 3. Bash: completing command names with `Tab`

In an **interactive Bash** session, try typing a partial command name such as:

```text
pri
```

Then press **`Tab`**. Depending on what is available in your environment, the shell may fill in the remainder, or wait if multiple candidates match. In many Readline/Bash setups, pressing `Tab` a second time lists candidates; other configs use different keys or show the list right away.

**Never press Enter before reviewing the completed line.** Completion only edits the line buffer; Enter tells the shell to parse and execute it.

### 3.1. Categories commonly completed

Bash can suggest:

- **Command names:** executables found via `PATH`, shell builtins, aliases/functions depending on context.
- **Paths:** files and directories matching the path prefix.
- **Variable names:** in contexts such as after `$`.
- **Usernames:** with matching completion mechanisms after `~user`.
- **Options and subcommands:** when **programmable completion** is loaded for the target tool.
- **Hostnames or other objects:** depending on configuration and registered completers.

Not every machine supports every category. **Default path completion** and **application-specific programmable completion** are two separate layers.

### 3.2. Why might a partial command name not resolve as expected?

Suppose you want `git` and type `gi<Tab>`. If multiple executables on `PATH` start with `gi`, the system cannot tell which one you want. Similarly, an alias or function shadowing an external command changes how names resolve.

Inspect with Bash commands:

```bash
type -a git
command -v git
```

- `type -a` shows all resolutions Bash sees, including aliases, functions, builtins, and executables in `PATH`.
- `command -v` prints resolution info per shell rules; it is not always an **absolute path to an executable**.
- If `git` is not installed, those commands report not found. That is normal behavior to handle, not a `Tab` bug.

**`PATH` determines part of the candidate list.** If a directory in `PATH` is writable by others, you might see or accidentally invoke a spoofed command with a familiar name. Completion does not make a command trustworthy.

## 4. Bash: completing paths, spaces, and special characters

This is the most frequent use of completion. Paths can be long and contain spaces, quotes, or shell metacharacters. `Tab` cuts down on typos, yet **you still must understand quoting and word splitting**.

Suppose a directory exists named:

```text
project data/
```

When you type:

```text
cd pro
```

and press `Tab`, Bash/Readline can suggest or insert the matching path. Depending on context and configuration, the completed string may be escaped or quoted. Valid forms in Bash include:

```bash
cd 'project data'
cd "project data"
cd project\ data
```

These are **three ways to represent the exact same single path argument** in normal text. The space must stay inside **one argument**, rather than splitting into two words.

### 4.1. Completion does not replace quoting

The command:

```bash
cd project data
```

is split by the shell into two arguments `project` and `data` before `cd` runs, and can fail. Completion can help produce valid syntax, yet whenever you **manually edit** a completed line, you must preserve quoting.

Characters to watch carefully in scripts or copied commands:

| Character / construct | Risk in Bash if left unquoted |
| --- | --- |
| Spaces, tabs, newlines | Word splitting in shell context. |
| `*`, `?`, `[...]` | Pathname expansion (*globbing*). |
| `$`, `$(...)` | Variable expansion or command substitution. |
| `;`, `&`, `|` | Command-list / pipeline control operators. |
| `>`, `<` | Redirection. |
| Single/double quotes | Changes how the shell parses subsequent characters. |

Never concatenate untrusted paths or arguments into a string and pass it to `eval`. **Completion assists typing**; it does not defend against command injection.

### 4.2. Completing a pathname does not guarantee the file still exists

Between the moment completion lists a path and when you press Enter:

- The file could be deleted, renamed, or replaced.
- Read/write permissions could change.
- A symlink could be repointed elsewhere.
- The working directory could change.
- Paths returned by a completion script might not reflect application security policy.

For write or delete operations, **verify paths and permissions at execution time**, never treating `Tab` finding a name as proof of validity.

### 4.3. Filenames with newlines or special bytes

Bash and Unix-like tools can encounter pathnames containing tabs or newlines. Line-oriented completion candidate lists can blur boundaries. In scripts handling arbitrary pathnames, never split `compgen -f` or `ls` output on newlines as a data protocol.

When processing arbitrary filenames, use safe pathname mechanisms like `find -exec`, `find -print0` paired with NUL-aware tools, or proper file APIs. Completion is only an **interactive aid to pick one path**, not a data serializer.

## 5. Bash: programmable completion and `bash-completion`

Some programs have complex subcommands and options. When you type:

```text
tool --mo
```

and press `Tab`, you might see `--mode`. That suggestion **does not mean Bash inherently understands every program's CLI**. It may come from a **completion function/script** shipped by the app, the Linux distro, or a package like `bash-completion`.

Bash calls this feature **programmable completion**. It lets you register how candidates are generated for a specific command name.

### 5.1. Checking whether completion is registered for a command

In a Bash session with programmable completion enabled:

```bash
help complete
help compgen

complete -p
```

`complete -p` lists registered completion specifications in the current Bash session. Output may be long or empty depending on config. To query a single command:

```bash
complete -p git
```

If no specification exists for `git`, the command may error; that **does not prove `git` is not installed**. Two separate questions:

- `type -a git`: can Bash resolve the command name?
- `complete -p git`: does this Bash session have a custom completer registered for that name?

### 5.2. Default capabilities vs. plugin capabilities

| Candidate source | Examples | Dependencies |
| --- | --- | --- |
| File/directory names | `./reports/` | Filesystem and shell/Readline. |
| Command names | `git`, `grep`, functions | `PATH`, builtins, functions, aliases, config. |
| Option/subcommand names | `git --...`, `tool subcommand` | Tool's completion script or registered Bash rules. |
| Application data | Branch names, containers, clusters | Completer logic; may spawn subprocesses, read configs, or touch the network. |

**Do not blindly source unfamiliar completion scripts.** A Bash completion function can be **executable code running in your interactive shell environment**. Pressing `Tab` can cause the completion engine to invoke functions or external commands to build candidates. Treat completion script sources like any other shell code and review them first.

### 5.3. Diagnosing why Tab does not suggest options

Check step by step:

1. Are you in an interactive Bash session?
2. Is the target command installed and resolvable?
3. Is an alias or function shadowing the command name?
4. Is programmable completion registered?
5. Is the completion package installed and loaded in the current session?
6. Do the shell and application versions match what the completion script supports?
7. Is the terminal/IDE intercepting the `Tab` key for another action?

Never conclude a tool is broken just because Tab does not fill an option. `--help`, man pages, or official docs remain the authoritative syntax references.

## 6. Exploring Bash completion mechanics with `compgen`

`compgen` is a Bash builtin that **generates/lists candidates** per requested criteria, useful for seeing where Bash suggestions come from.

Example without altering configuration:

```bash
compgen -c 'pri'
```

Depending on your environment, this prints command names starting with `pri`. Duplicates can appear if a name exists in multiple sources, or output can be empty if nothing matches.

Other examples:

```bash
# Shell variable names starting with HOM
compgen -v 'HOM'

# Filenames typically considered by Bash for a prefix
compgen -f './rep'

# Candidates from a fixed word list
compgen -W 'dev test prod' 't'
```

`compgen -W` here modifies no variables and registers no completion; it lists words matching the prefix. `compgen -f` results depend on CWD and live files, and must not be used as a reliable serialization format for arbitrary pathnames.

### 6.1. `compgen` vs. `complete`

| Bash builtin | Function |
| --- | --- |
| `compgen` | **Generates/lists** candidates according to requested rules. |
| `complete` | **Registers/inspects/removes** completion rules for a command name. |
| `compopt` | Adjusts completion options dynamically within context. |
| `bind` | Views/modifies Readline key bindings in supported environments. |

You can view their syntax with:

```bash
help compgen
help complete
help compopt
help bind
```

These are Bash builtins; POSIX `sh` is not required to support them. Running `bash -c 'compgen ...'` does not guarantee the same completion scripts loaded in a user's interactive terminal.

## 7. Example: registering completion for a hypothetical command

Suppose a project has a `democtl` tool accepting one of three values: `dev`, `test`, `prod`. We simply want Bash to **suggest valid values**. This example is for **interactive Bash** and neither creates an executable nor edits shell config files.

```bash
_democtl_complete() {
  local current=${COMP_WORDS[COMP_CWORD]}

  # Example uses fixed words without spaces.
  COMPREPLY=( $(compgen -W 'dev test prod' -- "$current") )
}

complete -F _democtl_complete democtl
```

Then, if `democtl` were installed, typing:

```text
democtl te<Tab>
```

would let Bash suggest `test`. `complete -F` **only registers completion rules in the current Bash session**; it does not install or create `democtl`.

Explanation:

- `COMP_WORDS`: array of words on the command line being completed in Bash context.
- `COMP_CWORD`: index of the current word in `COMP_WORDS`.
- `COMPREPLY`: array where the completion function stores candidate matches.
- `compgen -W 'dev test prod'`: builds candidates from a fixed word list.
- `complete -F ... democtl`: binds the completion function to command name `democtl`.

**Important limitation:** `COMPREPLY=( $(compgen ...) )` performs word splitting after command substitution, so it is **only suitable for simple words with no spaces or special characters**. Never apply it verbatim to arbitrary pathnames, records, or untrusted data. Production completers must handle escaping, quoting, prior arguments, Bash versions, and safe candidate-source policies.

### 7.1. Inspecting and removing experimental completion

In the same Bash session where it was registered:

```bash
complete -p democtl
complete -r democtl
unset -f _democtl_complete
```

- `complete -p` displays the specification.
- `complete -r` removes the specification for that command name.
- `unset -f` removes the function definition.

Use these commands **only to remove experimental rules you created**; never delete completions belonging to other software without knowing what manages them. Session-local changes do not persist into new terminals unless you explicitly edit shell startup files—which this lesson **does not require**.

### 7.2. Why completers must not trigger side-effectful actions

A completion script **can be invoked merely because the user pressed `Tab`**. Therefore, never write a completer that on each suggestion:

- Overwrites files or triggers deployments.
- Calls APIs that create or delete resources.
- Reads secrets and prints them to the terminal.
- Runs expensive network queries without timeouts or leaks credentials.
- Executes code downloaded from unverified sources.

Completion candidates should come from **read-only, bounded** data, with caching/timeouts where needed, and no side effects beyond what the user reasonably expects.

## 8. Bash Readline: check bindings rather than assuming config

Interactive Bash normally uses the **Readline** library for line editing. Beyond `Tab`, common actions in default Emacs-like setups include:

| Action | Common effect | Notes |
| --- | --- | --- |
| `Tab` | Request completion. | Menu display style depends on config. |
| `Ctrl+A` | Move to start of current line. | Can be intercepted by terminal/app. |
| `Ctrl+E` | Move to end of current line. | Does not execute the line. |
| `Ctrl+R` | Reverse history search. | History can contain sensitive data. |
| Up/Down arrows | Cycle through previous commands. | Not guaranteed identical across all terminals. |
| `Ctrl+C` | Normally cancels current input line or interrupts foreground task. | Not a completion key; can send `SIGINT`. |

Inspect active Bash bindings with:

```bash
bind -P
```

Results depend on Readline, editing mode, and current configuration. Bash's `bind` is not a PowerShell or CMD API. Do not rewrite key bindings en masse in a terminal holding an active workflow just to test one shortcut.

### 8.1. History search is not help

`Ctrl+R` locates **commands you ran previously**, yet a past command could be wrong or unsafe in the current directory or host. Never automatically re-run recalled commands containing `rm`, `mv`, `sudo`, `>` redirections, or network calls without reading the entire line.

History can also contain tokens or sensitive paths. Never paste or share raw full history when asking others for command-syntax help.

## 9. Before asking "how do I use this command?", find the real command

Names like `test`, `printf`, `echo`, `pwd`, or `time` can refer to a **shell builtin**, **keyword**, **alias**, **function**, or **external executable**. Documentation for one form may not match the form that actually runs.

Bash:

```bash
type -a printf
type -a pwd
type -a test
type -a ls
```

Depending on the system, output may show both a builtin and a standalone executable, or a defined alias/function.

Other examples:

```bash
command -v printf
type printf
```

`command -v` and `type` are great for **inspecting how the shell resolves a name**. They do not prove an executable in `PATH` is trustworthy or that the installed build supports an option you saw online.

### 9.1. Why isn't `which` always the complete answer?

Many systems include a `which` utility that users habitually run:

```bash
which grep
```

It can help locate executables in `PATH`, yet behavior varies across systems and it often **misses aliases, functions, and shell builtins** invoked by Bash. Some shells define `which` as a custom function or builtin.

To see **what current Bash will actually execute**, prefer `type -a` or `command -v`; when listing executables across `PATH`, use the proper tool and inspect the output.

## 10. `help`: documentation for Bash builtins and syntax

`help` is a Bash builtin for viewing help on supported builtins, keywords, and syntax constructs.

```bash
help
help cd
help read
help test
help printf
help for
help [[
```

Entries typically show usage and syntax explanations. For example, `help read` describes flags like `-r`, `-a`, `-p` according to your Bash version; read the help for the **exact Bash version running**.

### 10.1. `help` and `--help` do not replace each other

| Example | Who provides the documentation? |
| --- | --- |
| `help cd` | Bash builtin help for `cd`. |
| `help read` | Bash builtin help for `read`. |
| `bash --help` | The Bash executable printing its own CLI flags. |
| `grep --help` | The `grep` program, if that build supports `--help`. |
| `git --help` | `git`'s help mechanism, if installed. |

Do not run:

```bash
cd --help
```

expecting it to act like GNU `grep --help`: `cd` is a builtin with its own interface, and `--help` is **not a universal mandatory flag for all commands**. Likewise, do not run `help grep` and conclude `grep` is missing if Bash says no help topic exists: `grep` is normally an external program.

### 10.2. Limits of examples printed by help

Documentation may include:

- Option names and syntax forms.
- Supported shell conditions.
- Argument types and counts.
- Exit statuses.
- Examples assuming certain filesystem/permission setups.

**Reading help does not grant permissions.** Examples showing `command --force` or overwriting redirections can still destroy data if applied carelessly. Never confuse "valid syntax" with "safe for the data currently on disk".

## 11. `man`: manual pages and targeted reading

On many Unix-like systems, `man` opens installed **manual pages** for a program or topic:

```bash
man ls
man grep
man bash
```

If `man` is not installed or the man page is missing, the command can fail. Minimal machines and containers often omit full manual databases.

### 11.1. Key sections to check in a manual page

| Common section | What to look for |
| --- | --- |
| `NAME` | Brief summary of what the command does. |
| `SYNOPSIS` | Syntax, options, and argument positions. |
| `DESCRIPTION` | Detailed behavior and conditions. |
| `OPTIONS` | Flag meanings, values, and conflicts. |
| `EXAMPLES` | Usage in specific contexts if included. |
| `EXIT STATUS` | Success, error, and special return codes. |
| `ENVIRONMENT` | Environment variables affecting behavior. |
| `FILES` | Related config files and locations. |
| `SEE ALSO` | Complementary commands and docs. |

Not every manual page includes all sections. For automated scripts, **EXIT STATUS** and **ENVIRONMENT** are often just as critical as option examples.

### 11.2. Navigating inside the manual viewer

On many systems `man` uses a pager like `less`. Common keys:

- `Space` or Page Down: page forward.
- `b` or Page Up: page backward, depending on pager.
- `/pattern`: search within the page.
- `n`: jump to next search match.
- `q`: quit the pager.

These keys **depend on the actual pager**. Avoid pressing keys with other actions if your terminal uses a custom viewer. If the terminal feels stuck inside a manual page, try `q` first instead of closing the whole session.

### 11.3. Manuals are split into numbered sections

In Unix systems with sectioned manual pages, common numbers are:

| Common section | Contents |
| --- | --- |
| `1` | User commands / executables. |
| `2` | System calls. |
| `3` | Library functions. |
| `4` | Device files / special interfaces. |
| `5` | File formats and configuration. |
| `7` | Conventions, overviews, and miscellaneous topics. |
| `8` | System administration tools. |

Examples:

```bash
man 1 printf
man 5 passwd
```

A section `1` manual for an executable is not automatically documentation for **Bash's `printf` builtin**; for the builtin, run `help printf`. Exact pages and sections depend on installed doc packages.

### 11.4. Searching manuals when you don't know the command name

Two common tools:

```bash
man -k archive
apropos archive
whatis grep
```

- `man -k` or `apropos` searches **short manual page descriptions** by keyword/pattern.
- `whatis` looks up one-line descriptions by exact name.
- Results depend on an up-to-date **manual database** and installed language packs.

Empty results can mean missing man pages or an unbuilt database—**not that the system lacks an appropriate tool**.

## 12. `info` and hyperlinked topic manuals

Some GNU projects ship **Info** manuals, often more detailed and structured as linked nodes:

```bash
info
info bash
info coreutils
```

Available topics and node navigation vary by `info` build and installed doc packages. In the terminal Info viewer, `?` usually opens viewer help and `q` quits; other navigation keys depend on the viewer.

**Never assume `info` is installed** or that every program has an Info manual. When absent, fall back to `man`, `--help`, bundled docs, or official tool documentation.

### 12.1. Choosing the right help source for your question

| What you need to know | What to try first |
| --- | --- |
| Syntax of `cd`, `read`, `set` in Bash | `help cd`, `help read`, `help set`. |
| Options of the `grep` executable | `grep --help`, `man grep`. |
| Bash/Readline behavior | `man bash`, `info bash` if available. |
| Find a tool by function when name is unknown | `apropos`, `man -k`. |
| Where a command name currently resolves | `type -a`, `command -v`. |
| Long tutorials / background explanations | Full manual, Info, or version-verified installed docs. |

No single source is "always best" for every tool. Help bundled with the installed executable **must be checked against the executable actually running**, whereas online articles may document a different version.

## 13. Reading command syntax in documentation

Suppose documentation shows:

```text
tool [-v] [-o OUTPUT] INPUT...
```

By common convention (though not strictly enforced by all authors):

- `tool`: program name.
- `[-v]`: **optional** flag.
- `[-o OUTPUT]`: optional flag with a paired value.
- `INPUT...`: one or more inputs, as defined by the program.
- Uppercase names like `OUTPUT`, `INPUT`: **placeholders**, not literal text to type.
- `|` inside SYNOPSIS usually denotes **mutually exclusive choices**, not a shell pipe operator.

When docs show:

```text
[-a | -b]
```

it typically means choose one of the two options per doc conventions. **Never copy literal square brackets or `|` into the shell** when they are merely syntax notation.

### 13.1. `--` and arguments starting with `-`

Many Unix-like executables support `--` to mark the end of options:

```bash
grep -F -- 'ERROR' './-strange-file.txt'
```

`grep` treats arguments after `--` as data/operands, preventing filenames starting with `-` from being parsed as flags. **However, `--` is not supported by every program**, so check the specific command's help first.

### 13.2. Quoting and completion must work together

Example:

```bash
grep -F -- 'ERROR:' "$log_file"
```

- `-F` searches for a literal string.
- `'ERROR:'` is a fixed pattern.
- `"$log_file"` keeps the pathname as **one argument**.
- `$?` or `if grep ...; then` interprets the exit status.

Even when Tab completes a path accurately, script authors must **quote path variables on expansion**, because unquoted expansions undergo word splitting and pathname expansion.

## 14. Never turn a help command into a dangerous action

Reading help normally **requires modifying no data**. Still, some utilities do not support `--help` or parse unexpected arguments differently, so guessing options on state-changing commands carries real risk.

Guidelines:

1. **Prefer documented help invocations** (`help`, `man`, `Get-Help`, `/?`) rather than invoking real operations.
2. **Check command resolution first.** A shadowing alias or function could run different code.
3. **Read example commands completely** before pressing Enter, especially with `sudo`, `rm`, `mv`, `chmod`, `>` redirections, and deployment tools.
4. **Never run a command suggested by completion just because it appeared.** Completers do not check permissions or argument validity.
5. **Never source unaudited completion scripts** or copy code into `.bashrc` merely because an online post tells you to.
6. **Never use `eval`** on command names or completion output from untrusted sources.
7. **Watch versions.** Options change between GNU/BSD, Linux/macOS, and app versions.
8. **Distinguish viewing docs from downloading docs.** Updating help or looking things up online may require network access, permissions, and compliance with org policy.
9. **Protect sensitive data.** History, command lines, and help/completer output can contain private paths or resource names.

## 15. PowerShell: completion for commands, parameters, paths, and objects

PowerShell's command discovery and help system are more **object-oriented** than traditional Unix shells. In a supporting interactive host, pressing `Tab` can complete cmdlet names, functions, aliases, parameters, paths, and some parameter values.

**PSReadLine** (when installed and loaded) adds line editing, history, and menu completion modes. Key bindings vary by host, version, and user config.

### 15.1. Checking your current environment

In PowerShell:

```powershell
$PSVersionTable.PSVersion
Get-Module PSReadLine
Get-PSReadLineKeyHandler
```

If PSReadLine is unavailable in the session, the third command may not exist. Check which host is running and whether the module is installed/imported; **never assume `Ctrl+Space` or `Tab` displays the same menu on every machine**.

### 15.2. Discovering cmdlets and commands with `Get-Command`

```powershell
Get-Command Get-ChildItem
Get-Command Get-ChildItem -Syntax
Get-Command -Name '*Item*'
```

- `Get-Command` discovers available commands in PowerShell: cmdlets, functions, aliases, applications, or scripts depending on context.
- `-Syntax` displays parameter-set syntax per command metadata.
- `*Item*` is a wildcard pattern for matching names, not a regex.
- Results depend on installed modules and module autoloading.

When names collide or aliases exist:

```powershell
Get-Command ls -All
Get-Alias ls
```

In many PowerShell setups, `ls` is an alias for `Get-ChildItem`; yet aliases can be customized, and on other platforms an external `ls` executable may exist. **Check the actual environment** instead of assuming from another OS.

### 15.3. Looking up cmdlet help

```powershell
Get-Help Get-ChildItem
Get-Help Get-ChildItem -Examples
Get-Help Get-ChildItem -Full
Get-Help Get-ChildItem -Parameter LiteralPath
```

- `Get-Help` displays help for a command or conceptual topic.
- `-Examples` focuses on usage scenarios.
- `-Full` shows complete details when installed help files exist.
- `-Parameter` inspects a specific parameter's documentation.
- `-Online` (when the command defines a help URI) opens a browser; requires connectivity and is unsupported in some environments.

In some PowerShell installs, built-in help starts as summaries only. `Update-Help` can download module help content, though it **may require internet access and write permissions**; avoid bulk updates unless permitted by your environment.

### 15.4. Conceptual `about_*` topics

```powershell
Get-Help about_Quoting_Rules
Get-Help about_Parameters
Get-Help about_Pipelines
```

`about_*` topics explain PowerShell syntax and semantics—crucial when a command fails not because of the cmdlet, but due to **quoting, variable expansion, or pipeline binding**. Available topics depend on version and installed help files.

### 15.5. Inspecting objects with `Get-Member`

PowerShell normally passes **objects** through the pipeline rather than raw byte streams. When you don't know an object's properties:

```powershell
Get-Item -LiteralPath . | Get-Member
```

`Get-Member` reveals the .NET type, properties, and methods of incoming objects. This lets you write pipelines like:

```powershell
Get-ChildItem -LiteralPath . |
    Where-Object { -not $_.PSIsContainer } |
    Select-Object Name, Length
```

This lists files by property without parsing text columns like `ls -l` split on spaces. **Do not assume every object has a meaningful `Length` property**; verify types and properties with `Get-Member` when needed.

### 15.6. Checking which command actually runs

In PowerShell:

```powershell
Get-Command -Name where -All
Get-Command -Name where.exe -All
```

On Windows PowerShell, `where` is normally an alias for `Where-Object`, while `where.exe` is the Windows executable for locating files/executables. **An extensionless name can mean something very different than in Bash or CMD.**

That is why `Get-Command` and `Get-Alias` should be run **before** taking a CMD example and executing it verbatim in PowerShell.

## 16. PowerShell: completion keys and PSReadLine configuration

`Tab` generally completes command names, parameters, or paths. In PSReadLine configurations, functions like **MenuComplete** display an interactive selection menu. Yet actual trigger keys vary across terminals.

Inspect current bindings:

```powershell
Get-PSReadLineKeyHandler
```

Example configuring the **current session** if you intentionally want `Tab` to invoke menu completion:

```powershell
Set-PSReadLineKeyHandler -Key Tab -Function MenuComplete
```

This **alters the input behavior of the active PowerShell session**, rather than merely printing help. Persistent changes belong in a profile, which this lesson does not require editing. If `PSReadLine` is absent, the command will not work.

### 16.1. Native program completion does not automatically know every option

PowerShell can complete executable names and paths, yet it does not natively know **every option of every third-party CLI**. Some tools install custom `ArgumentCompleter` scripts or integrations. When Tab does not suggest subcommands for an app, consult the **app's own help**:

```powershell
git --help
```

if `git` is installed, or read the official documentation for that tool. Never treat completion availability as proof that an option matches your installed version.

### 16.2. Avoid mixing PowerShell help with native executable help

`Get-Help Get-ChildItem` documents a **PowerShell cmdlet**. `git --help` is handled by **Git** itself per Git's CLI. For native commands, `$LASTEXITCODE` reflects the executable's exit code per context; for cmdlets, PowerShell uses terminating/non-terminating errors and `ErrorAction`.

Never translate Bash's `help cd` mechanically into PowerShell: `cd` in PowerShell is usually an alias for `Set-Location`. Run `Get-Command cd`, then `Get-Help Set-Location` to inspect the real interface.

## 17. Windows CMD: filename completion and help lookup

**Command Prompt (`cmd.exe`)** supports file/directory name completion depending on settings, Windows version, and launch flags. Never assume `Tab` in CMD behaves like Bash, or that CMD has Bash-style programmable completion.

### 17.1. Enabling/diagnosing completion in CMD

CMD's completion relates to options like `/F:ON` and file/directory completion keys. Check first:

```bat
cmd /?
```

On supporting CMD builds, `cmd /F:ON` launches a CMD instance with file/directory name completion enabled; typical control keys documented in help are **Ctrl+D for directory names** and **Ctrl+F for filenames**, though settings can vary by configuration or terminal. Many machines also allow `Tab` or other keys for completion; observe **on the actual machine**.

Do not change system-wide completion settings or edit the Registry just for a test exercise. CMD does not offer programmable parameter/subcommand completion comparable to Bash and PowerShell.

### 17.2. CMD help

CMD typically provides:

```bat
help
help dir
dir /?
copy /?
for /?
```

- `help` lists or describes supported built-in commands.
- `command /?` is a widespread convention for built-ins and many Windows executables, **though third-party programs are not required to support it**.
- `for /?` is especially helpful when writing batch loops (`for /F`, `for /L`).
- Read the exact command's help before using flags like `/S`, `/Q`, or `/F` that can delete or overwrite data.

### 17.3. Locating executables with `where`

In CMD on Windows:

```bat
where cmd
where notepad
echo %PATH%
echo %PATHEXT%
```

`where` searches for filenames/executables across locations per its rules, usually involving `PATH` and extensions listed in `PATHEXT`. Output may be empty if not found, and finding a match does not prove the executable is trustworthy.

In **PowerShell**, call `where.exe` explicitly to invoke the Windows utility when needed, because `where` can alias `Where-Object`. In **Bash**, use `type -a` or `command -v` to inspect Bash resolution. Never switch among the three environments while keeping the exact same discovery command unchanged.

## 18. Quick comparison: Bash, PowerShell, and CMD

| Need | Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Complete command/path names | `Tab` in interactive shell, Readline. | `Tab`/PSReadLine per host. | File/directory completion via `cmd /F`, key config. |
| Complete options/subcommands | Programmable completion (`complete`, `compgen`), completion packages. | Argument completion/PSReadLine, cmdlet metadata, extensions. | Limited; no equivalent general mechanism. |
| Inspect command resolution | `type -a`, `command -v`. | `Get-Command -All`, `Get-Alias`. | `where` for executables/paths; help for internals. |
| Help for shell builtins | `help cd`, `help read`. | `Get-Help Set-Location`. | `help dir`, `dir /?`. |
| Help for native executables | `--help`, `man`, `info` when supported. | Executable's own CLI help (`--help`, `/?` per executable). | `/?` or executable-specific flags. |
| Search docs by keyword | `apropos`, `man -k`. | `Get-Help` with wildcards/topics. | `help` and app docs; no full direct equivalent. |
| Explore output structure | Read stdout format/exit status docs; text tools. | `Get-Member`, `Get-Help`, object pipeline. | Usually text; consult help/output format. |
| Verify errors | `$?`, `PIPESTATUS`/`pipefail` in Bash as needed. | Cmdlet errors and `$LASTEXITCODE` for natives. | `ERRORLEVEL`. |

**Do not treat this table as a 1-to-1 translation sheet.** For instance, `help read` in Bash means something different from PowerShell `Get-Help` or CMD `help`. Each environment has its own parser, variable scoping, command lookup, and error model.

## 19. Practical workflow: look up the right command before writing a pipeline

Suppose the task is: **count lines containing the literal string `ERROR` in a log file without modifying the file**. Before writing a script, identify the shell and check help.

### 19.1. In Bash

Discovery step:

```bash
type -a grep
type -a wc
grep --help
wc --help
```

Executable help output can span many lines; for full details, consult `man grep` and `man wc` when available.

Once options are understood, inspect an existing file:

```bash
log_file='./app.log'

if [[ ! -r $log_file ]]; then
  printf 'Cannot read log: %s\n' "$log_file" >&2
  exit 2
fi

if count=$(grep -Fc -- 'ERROR' "$log_file"); then
  printf 'Matching lines: %s\n' "$count"
else
  status=$?
  case $status in
    1)
      # grep -c prints 0 when there are no matches.
      printf 'Matching lines: %s\n' "${count:-0}"
      ;;
    *)
      printf 'grep failed with status %s\n' "$status" >&2
      exit "$status"
      ;;
  esac
fi
```

**Important note:** many `grep` implementations with `-c` still exit with code `1` when zero lines match while printing `0`, so the `if` block must distinguish "no match" from real errors. Yet `grep` can return other nonzero codes on I/O or syntax errors; never treat every nonzero code as "0 lines". When proving the whole file was read error-free is critical, enforce stricter checks—especially if using early-exit flags.

This example uses `grep -F` for a **literal string** and `-c` to count **matching lines**; a line containing multiple `ERROR` occurrences counts as **one line**. Paths are quoted. It never writes to the log file. Across different Bash/grep versions, verify option support.

### 19.2. In PowerShell

Discover first:

```powershell
Get-Command Select-String -Syntax
Get-Help Select-String -Examples
Get-Help Select-String -Parameter SimpleMatch
```

Then `Select-String` can be used for matching text scenarios. However, read its help to count **matching lines** rather than blindly assuming object count equals substring occurrences in every mode. `Select-String` emits match objects carrying filename and line numbers; inspect properties with `Get-Member` when needed.

### 19.3. In CMD

Consult help for real Windows tools:

```bat
findstr /?
find /?
```

These two commands differ in capabilities and matching rules; never assume Unix `grep` options like `-F` or `-c` work in CMD. For complex output parsing, consider PowerShell's object pipeline rather than forcing Unix flags onto batch scripts.

## 20. When should you consult official online documentation?

Not every tool ships local manuals. Developer docs online may be necessary, provided you verify:

1. **Right product and publisher:** avoid unverified third-party blogs.
2. **Right version:** newer releases may document flags missing from your installed version.
3. **Right OS/shell:** GNU/Linux, macOS/BSD, Windows PowerShell, and PowerShell 7+ differ.
4. **Right command category:** alias, builtin, function, or native executable?
5. **Right goal and risks:** flags like `--delete`, `--force`, `--recursive` must be understood before running.
6. **Private data:** never paste internal logs, internal paths, tokens, or full command history into external sites just to ask for help.

When online docs and local help conflict, **trust verification against the actual running executable**, check changelogs/versions, and test in a safe environment. Never blindly update packages, pipe install scripts, or edit shell profiles just because a website suggests it.

## 21. Diagnostic checklist when completion or help fails

1. **Right shell?** `bash`, `sh`, PowerShell, CMD, or an IDE terminal?
2. **Interactive?** Tab completion generally does not run in batch/non-interactive shells.
3. **Is the key intercepted by the terminal?** Check host/key bindings.
4. **Does the command exist and resolve properly?** Bash `type -a`, PowerShell `Get-Command`, CMD `where`.
5. **Are you asking about a builtin or an executable?** Use `help` vs. manual accordingly.
6. **Are `PATH`/`PATHEXT` right?** Never add untrusted directories.
7. **Is completion installed/loaded?** Check `complete -p` or your shell's equivalent.
8. **Is the option actually supported?** Check `--help`, `/?`, `Get-Help`, and version.
9. **Do filenames/paths contain spaces?** Use proper quoting or escaping.
10. **Are data sources containing newlines/NULs?** Completion is not a pathname parser for scripts.
11. **Are manual/help pages installed?** `man`/`info` may be stripped from minimal containers; PowerShell help may need updating.
12. **Do updating docs require permissions or network?** Never bypass policy.
13. **Is another command shadowing the real one?** An alias, function, or spoofed executable earlier in `PATH`.
14. **Is a dynamic completer running?** Pressing Tab can execute helper code, run queries, or read resources.
15. **Does the task write or delete data?** Read the entire completed line before pressing Enter.

## 22. Practice exercises

### Exercise A — Completing command names in Bash

In interactive Bash, type a partial known command (e.g., `pri`), press `Tab`, and observe the candidates. **Do not press Enter right away.** Use `type -a` to check whether the chosen name is a builtin, alias, function, or executable.

Question: why can the same prefix produce different candidates on two machines? How do `PATH` and completion scripts affect it?

### Exercise B — Completing paths with spaces

Suppose a directory is named `project data`. Write three valid Bash forms to `cd` into that directory. Explain why `cd project data` fails and why Tab suggesting a path does not guarantee the file still exists when the command runs.

Do not create or modify real files outside a dedicated test directory.

### Exercise C — Finding the real command

In Bash:

```bash
type -a printf
command -v printf
help printf
```

Compare with `man 1 printf` if installed. Why isn't the manual page of an identically named executable automatically documentation for the Bash builtin?

### Exercise D — When `Tab` does not suggest options

Suppose you type `git --<Tab>` and get no option list. List at least five possible causes: command not installed, Bash not interactive, completion script not loaded, version mismatch, terminal intercepting the key, or completion rules not supporting that position.

How would you look up help when Tab doesn't work?

### Exercise E — `compgen` and `complete`

In Bash:

```bash
compgen -W 'dev test prod' 't'
help compgen
complete -p
```

Predict the output of `compgen -W`. Distinguish **generating a candidate list** from **registering completion rules** for a command name.

Then, in a dedicated test session, register the `democtl` completion from Section 7 and remove it with `complete -r democtl`. Why is that snippet unsuitable for generating arbitrary pathnames containing spaces?

### Exercise F — Reading the right manual section

Compare `man 1 printf` and `help printf` on a system with matching manuals. Note differences between the executable and builtin. If man pages are absent, search using `whatis`, `apropos`, or other available local sources.

Why can commands sharing the same name still accept different options?

### Exercise G — Reading `SYNOPSIS`

A help page shows:

```text
reporter [-v] [-o OUTPUT] INPUT...
```

Explain square brackets, uppercase tokens, and ellipses. Write a hypothetical invocation passing a file named `input data.txt` as a single argument. Why must you not type the square brackets literally when they are only documentation notation?

### Exercise H — PowerShell: discovery, syntax, help

In PowerShell:

```powershell
Get-Command Get-ChildItem -Syntax
Get-Help Get-ChildItem -Examples
Get-Help Get-ChildItem -Parameter LiteralPath
Get-Item -LiteralPath . | Get-Member
```

Distinguish looking up **parameters**, **examples**, and **object properties/methods**. If `Get-Help` only displays a summary, what conditions should you check before choosing `Update-Help`?

### Exercise I — Distinguishing `where` in PowerShell vs. CMD

In PowerShell, test:

```powershell
Get-Command where -All
Get-Command where.exe -All
```

In CMD, check `where /?`. Explain why typing `where something` means different things across the two shells and why you must not copy a CMD line verbatim into PowerShell.

### Exercise J — CMD help and completion

In CMD:

```bat
cmd /?
help dir
dir /?
where cmd
```

Look in `cmd /?` for `/F:ON` and the filename/directory completion keys in your version. Why can't you assume CMD has Bash-style programmable subcommand completion?

### Exercise K — Reading help before building a pipeline

Requirement: count **lines containing the literal string `ERROR`** in a text log. Pick Bash or PowerShell, then:

1. Identify the real command and version.
2. Check help for literal matching and line counting.
3. Determine how zero matches differ from I/O errors.
4. Write the command with proper quoting for a path containing spaces.
5. Ensure the log is opened **read-only**, never truncated or overwritten.
6. Explain how to inspect exit status and stderr.

Why isn't completing the name `grep` or `Select-String` enough to know **total matching lines** and error semantics?

### Exercise L — Completion security

A repository tells you to run:

```bash
source ./scripts/custom-completion.sh
```

before you have inspected the file. Explain the risks of sourcing this script into an interactive terminal, what can happen merely by pressing `Tab`, and what review/least-privilege checks you should perform before adding completion to your profile.

**Expected outcome:** learners can use **completion** to compose commands faster without mistaking it for correctness validation; **look up the right documentation for the actual running command**, read `SYNOPSIS`, options, exit statuses, and path scopes; navigate lookup paths in Bash (`type`, `help`, `man`, `info`, `apropos`), PowerShell (`Get-Command`, `Get-Help`, `Get-Member`), and CMD (`help`, `/?`, `where`), while understanding the risks of loading programmable completion or running unverified commands.