# Differences between Bash, Zsh, and Fish

You copy a Bash line into a Fish terminal and get a syntax error; a script works in Bash but selects a different array element in Zsh; or your local terminal uses Zsh so you assume a script with `#!/bin/sh` is also running under Zsh. These issues are not simply "missing commands": **Bash, Zsh, and Fish are three shell languages with distinct characteristics**, even though all of them can launch programs, navigate paths, and work with environment variables.

In the **Portability** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson helps you pick the right shell, understand quoting/expansion rules, `PATH`, I/O streams, pipelines, and exit codes, and write scripts verifiable across multiple environments. Examples are separated by interpreter so you do not have to guess where a given syntax can run.

**Safety rule:** Commands that create/edit files, modify `PATH`, set persistent variables, or delete data are annotated examples only. Test inside an isolated session or permitted directory; never alter the login shell of the machine in use, and never source/eval untrusted scripts. Do not use the following commands to modify profiles or production configurations without authorization and a rollback plan.

## 1. Learning objectives

After this lesson, you can:

- Distinguish **Bash**, **Zsh**, **Fish**, and **POSIX `sh`**, without confusing the terminal UI with the script execution language.
- Read shebangs, interpreter invocations, and shell startup properly; recognize that `#!/bin/sh` **does not mean Bash**.
- Compare syntax for variable declaration/export, `PATH`, command substitution, quoting, splitting, globbing, and expansion.
- Understand a crucial difference in **arrays**: Bash normally indexes from `0`, Zsh defaults to `1`, and Fish starts at `1`.
- Write conditionals, loops, `switch`/`case`, functions, and argument forwarding in each shell's syntax.
- Read exit codes `$?`/`$status`, pipeline statuses, `&&`/`||`, `and`/`or`, redirections, and child process invocation accurately.
- Recognize where Fish supports familiar commands yet **does not understand POSIX syntax** such as `VAR=value command`, `${VAR:-default}`, or `$(...)` in common Fish versions.
- Choose between **POSIX `sh`**, dedicated Bash, dedicated Zsh, or dedicated Fish scripts depending on requirements and available runtimes.
- Understand interactive configuration boundaries: `.bashrc`, `.zshrc`, `config.fish`, shell functions, completions, and `PATH`.
- Build a small portability test suite instead of inferring portability solely from "works on my machine."

## 2. Four concepts to separate

To understand portability failures, distinguish:

| Concept | Short definition | Examples |
| --- | --- | --- |
| **Terminal emulator** | Program displaying text/receiving input | GNOME Terminal, iTerm2, Windows Terminal |
| **Interactive shell** | Interpreter waiting for commands at a prompt | Bash, Zsh, Fish, PowerShell |
| **Script interpreter** | Program actually parsing a script file's contents | `/bin/sh`, `/usr/bin/env bash`, `zsh`, `fish` |
| **External program** | Executable launched by the shell | `git`, `ssh`, `python`, `find` |

A terminal may run Fish, and from Fish invoke `bash ./build.sh`; lines inside `build.sh` are parsed by **Bash**, not Fish. Likewise, a Bash terminal running `fish -c '...'` launches a new Fish process. **The current shell determines the invocation line syntax; the target shell determines the script/subcommand syntax.**

### 2.1. Three-shell diagram

```text
Terminal emulator
        |
        +--> Fish interactive shell
                |
                +--> bash ./deploy.sh   ---> Bash process parses deploy.sh
                |
                +--> zsh -c '...'      ---> Zsh process parses command string
                |
                +--> git --version      ---> Native program, needs no Bash grammar
```

A script file can invoke identically named system tools across multiple OSes, yet `PATH`, versions, command flags, and locale can still differ. Portability covers **shell grammar**, **invoked tools**, **environment**, and **filesystem**.

### 2.2. Installed shells are not the running shell

A machine may have Bash, Zsh, and Fish all installed. `command -v zsh` tells you a `zsh` program was found via lookup; **it does not prove the current shell is Zsh**. Conversely, `$SHELL` on Unix is normally the **configured login shell**, not necessarily the current session's interpreter.

### 2.3. Command flow from shell to external program

```text
Command text
   |
   +--> parser of the running shell
   |      quoting / variables / globs / pipelines / redirects
   |
   +--> executable + argv + environment + stdin/stdout/stderr
          |
          +--> external program, which never sees the original quote syntax
```

The external program receives already-split arguments and the supplied environment. For example, `python` does not know whether the user wrote Bash single quotes or Fish double quotes, unless quote characters were literally passed as part of a value.

## 3. Bash, Zsh, Fish: design goals and compatibility levels

| Characteristic | Bash | Zsh | Fish |
| --- | --- | --- | --- |
| Name | Bourne Again SHell | Z Shell | Friendly Interactive SHell |
| Primary focus | Interactive shell and scripting, ubiquitous on Linux | Flexible interaction, strong glob/completion | Friendly interactive UX, custom-designed syntax |
| Bourne/POSIX-style syntax | Extensive; plus own extensions | Many similarities, but default behaviors differ | **Incompatible with POSIX shell syntax** |
| Running `sh` scripts | Bash has a POSIX compatibility mode in suitable contexts | Zsh has emulation modes, should not be assumed as `sh` by default | Fish cannot be treated as an interpreter for `sh` scripts |
| Arrays | Yes, 0-based indexing | Yes, 1-based indexing by default | Lists/arrays via `set`, 1-based indexing |
| Unquoted `$var` | Subject to word splitting and globbing depending on context | Does not split on `SH_WORD_SPLIT` by default like Bash | Does not word-split on whitespace like Bash; lists have their own semantics |
| Command substitution | `$(command)` | `$(command)` | `(command)` |
| Per-command env assignment | `NAME=value command` | `NAME=value command` | `env NAME=value command` or `set -lx` in a block |
| Common interactive startup file | `~/.bashrc` | `~/.zshrc` | `~/.config/fish/config.fish` |
| Checking exit status | `$?` | `$?` | `$status` |

This compares **common default behavior**, not a replacement for checking versions, options, and shell modes. Zsh has many options that alter semantics (`SH_WORD_SPLIT`, `KSH_ARRAYS`, `NOMATCH`, etc.), and Fish also evolves across releases; **never document newer features as unconditionally present in all older versions**.

### 3.1. Bash is not synonymous with POSIX `sh`

Bash includes many features **outside POSIX `sh`**, such as Bash arrays, `[[ ... ]]`, arithmetic extensions, process substitution, `local`, `source`, `shopt`, and `pipefail`. A script running under Bash will not necessarily run on Ubuntu's `/bin/sh` (often linked to dash) or another POSIX shell.

### 3.2. Zsh is not Bash with a different prompt

Zsh supports familiar syntax like `if ...; then ...; fi` and `$(...)`, yet differences in **array indexing, word splitting, unmatched globs, and expansion flags** can cause a Bash script to misbehave **without a syntax error**. Never change `#!/usr/bin/env bash` to `#!/usr/bin/env zsh` and assume behavior stays identical.

### 3.3. Fish is not `sh` with a nicer UI

Fish uses the `set` command, closes blocks with `end`, supports `begin`, `function`, `switch`, and uses parentheses for command substitution. Feeding a Bash script with `${VAR:-x}` or `if ...; then ...; fi` directly to `fish` typically causes syntax errors. Fish fits interactive workflows and scripts **written specifically for Fish**, not general POSIX shell targets.

## 4. Identifying the exact interpreter and version

To avoid shell confusion, **run commands tailored to the shell actually executing**:

```bash
# Bash: this is a Bash-specific variable.
printf 'Bash version: %s\n' "$BASH_VERSION"

# Only inspects executable if present in PATH:
command -v bash
bash --version
```

```zsh
# Zsh: Zsh-specific variable.
print -r -- "Zsh version: $ZSH_VERSION"
whence -p zsh
zsh --version
```

```fish
# Fish: Fish syntax.
echo "Fish version: $FISH_VERSION"
type -q fish; and fish --version
```

You can inspect **an installed program** from another shell by calling `bash --version` or `fish --version`, but that only reports the version of the executed binary—**it does not confirm the current shell is that executable**.

### 4.1. PID and process do not tell the whole mode story

In Bash/Zsh, `$$` normally gives the shell PID per shell rules; Fish has `$fish_pid` for the Fish process. However, scripts, subshells, pipelines, terminal multiplexers, or remote sessions can make the process tree more complex. To verify, combine version/shell flags, process info, and **how the launcher invoked the script**.

### 4.2. Do not infer from `$SHELL`

```bash
# In Bash, this usually only reads the configured login shell.
printf 'Configured login shell: %s\n' "${SHELL-UNSET}"
```

For instance, `SHELL=/usr/bin/fish` can still appear **inside a Bash process** if inherited from the login session. It is the **executing interpreter** and its options that govern parsing.

### 4.3. `--version` is only the first step

Version output alone does not answer everything:

- Was the shell invoked as `sh` or using POSIX/emulation mode?
- Are Zsh options altering splitting/globbing enabled?
- Is the script running interactively or non-interactively?
- Which GNU/BSD/BusyBox version are the external commands?
- Do startup files modify `PATH`, aliases, functions, or the environment?

Good operations documentation records **interpreter, version range, modes/flags, and external tools**.

## 5. Shebang and script invocation determine the language

A shebang at the top of a file is the common convention on Unix-like OSes for the kernel/launcher to select an interpreter when executed directly:

```bash
#!/usr/bin/env bash
printf 'Bash selected\n'
```

```zsh
#!/usr/bin/env zsh
print -r -- 'Zsh selected'
```

```fish
#!/usr/bin/env fish
echo 'Fish selected'
```

These are **three independent example files**; never put all three shebangs in one real script. `/usr/bin/env` searches the process's `PATH` for the interpreter; if the machine lacks `zsh`/`fish`, or `PATH` is misconfigured, invocation fails.

### 5.1. `./script` vs. `bash script`

| Invocation | Actual interpreter |
| --- | --- |
| `./script.sh` on Unix | Usually follows shebang, if execute permission is set and OS supports it |
| `bash ./script.sh` | **Bash**, regardless of the file's shebang |
| `zsh ./script.sh` | **Zsh**, regardless of shebang |
| `fish ./script.sh` | **Fish**, regardless of shebang |
| `sh ./script.sh` | Interpreter invoked as `sh`; does not become Bash automatically |
| `. ./script.sh` in Bash/Zsh | Reads script into the **current shell**, using the caller shell's syntax |
| `source ./script.fish` in Fish | Runs content under **Fish**, inside the Fish environment |

Note: `./script` without a shebang may be **re-invoked by some shells** when the OS returns `ENOEXEC`; never rely on this fallback as a portable contract. On Windows, `.sh` files do not get Unix-style kernel shebang handling in all environments; Git Bash, WSL, or a suitable runtime is needed.

### 5.2. `#!/bin/sh` does not guarantee `/bin/sh` is Bash

```sh
#!/bin/sh
printf '%s\n' 'Hello from a POSIX-style shell'
```

If POSIX portability is required, use only **POSIX sh syntax and required utilities**, then test across multiple implementations. On one system `/bin/sh` may point to dash; on another it may be Bash in compatibility mode, BusyBox ash, or another implementation.

### 5.3. Choose Bash when Bash extensions are needed

```bash
#!/usr/bin/env bash
set -eu

items=(alpha beta)
printf '%s\n' "${items[@]}"
```

This is a Bash script, **not POSIX sh**, because it uses Bash array syntax. If Bash arrays and `[[ ]]` are needed, explicitly declare the Bash dependency instead of keeping `#!/bin/sh` and testing only on machines mapping `sh` to Bash.

### 5.4. Choose Fish when the script is genuinely for Fish

```fish
#!/usr/bin/env fish
set -l items alpha beta
for item in $items
    echo $item
end
```

A Fish script must be invoked via `fish` or a Fish shebang, never parsed with `sh`/`bash`. Conversely, `fish` can invoke **a Bash script as a separate executable**; there is no need to rewrite an entire workflow in Fish syntax.

## 6. Shell variables: assignment and `export` syntax

A simple goal—storing `development` in `APP_MODE`—already looks different across shells:

```bash
# Bash
APP_MODE='development'
export APP_MODE
printf '%s\n' "$APP_MODE"
```

```zsh
# Zsh
APP_MODE='development'
export APP_MODE
print -r -- "$APP_MODE"
```

```fish
# Fish: set -g = global scope in Fish, -x = exported.
set -gx APP_MODE development
echo $APP_MODE
```

In Bash/Zsh, `NAME=value` is a shell variable assignment; `export` marks the variable so child processes receive it via the process environment. Fish uses `set` with **scope** and **export** flags, and manages variables naturally as lists.

### 6.1. Local variables per shell

```bash
# Bash: local is only valid inside a function (and supported scopes).
demo() {
    local name='alpha'
    printf '%s\n' "$name"
}
demo
```

```zsh
# Zsh: local inside a function per Zsh scoping model.
demo() {
    local name='alpha'
    print -r -- "$name"
}
demo
```

```fish
# Fish: -l sets a local variable in the block.
function demo
    set -l name alpha
    echo $name
end
demo
```

Fish also has **global** (`-g`) and **universal** (`-U`) scopes alongside local (`-l`) and function scopes per `set` flags. *Universal variables* are stored and shared across Fish sessions under Fish rules, rather than being passed backward through the OS process environment. Never use `set -U` to store tokens or "fix" variables for a CI script.

### 6.2. Providing a variable for a single command

Bash and Zsh normally support Bourne syntax:

```bash
# Bash/Zsh: variable is passed only to that command's environment.
APP_MODE=development command env
```

In Fish, use the explicit, widely supported approach:

```fish
# Fish: env is an external program supporting NAME=value.
env APP_MODE=development printenv APP_MODE
```

Or isolate inside a block with an exported local variable:

```fish
begin
    set -lx APP_MODE development
    printenv APP_MODE
end
```

Do not copy `APP_MODE=value command` verbatim from a POSIX shell into Fish **without checking the Fish version/feature**: the most consistent traditional Fish patterns are `env` or `set -lx`.

### 6.3. Erasing variables: the `-e` flag is a dangerous false friend

```bash
# Bash/Zsh: unset a variable.
unset APP_MODE
```

```fish
# Fish: set -e ERASES the variable APP_MODE.
set -e APP_MODE
```

**Do not confuse them:** In Bash, `set -e` enables **errexit** with complex rules; in Fish, `set -e VARIABLE` is the **erase** flag of `set`. Nearly identical characters do completely different things.

### 6.4. Quoting when assigning strings with spaces

```bash
# Bash/Zsh
APP_LABEL='development build'
printf '<%s>\n' "$APP_LABEL"
```

```fish
# Fish
set -l APP_LABEL 'development build'
printf '<%s>\n' $APP_LABEL
```

Fish does not split a single list item on whitespace the way unquoted `$var` expansion does in Bash, yet Fish's **list expansion rules** must still be understood when a variable holds multiple items. When **a single string** is intended, choose quoting and data structures deliberately.

## 7. `PATH` and program lookup: similar function, different state

`PATH` controls how a shell locates executables across ordered directories. Each shell, however, has distinct startup configs and list-management mechanics.

### 7.1. Temporarily prepending to PATH in Bash/Zsh

```bash
# Bash or Zsh; applies only to the current shell and subsequent children.
export PATH="/opt/demo-tool/bin:$PATH"
```

This is a **`:`-delimited string** on Unix-like systems. The path in the example is a placeholder; never add unverified directories to PATH on production machines or elevated sessions.

### 7.2. Fish stores `PATH` as a path list

```fish
# Fish: each PATH element is a directory.
set -gx PATH /opt/demo-tool/bin $PATH
```

Fish recognizes **path variables** like `PATH` and handles them as lists during expansion. When exporting to external programs, Fish joins them as appropriate for the OS. Inspecting `$PATH` in Fish shows **multiple list items** rather than a single colon-separated string you must split manually.

Many Fish versions provide a helper command:

```fish
# If your Fish version includes fish_add_path:
fish_add_path /opt/demo-tool/bin
```

`fish_add_path` modifies PATH following Fish rules, though **scope and persistence** depend on options and current state; read its help and only use it when intending to alter PATH at that scope. Do not treat it as a portable command for Bash/Zsh.

### 7.3. Fish `fish_user_paths` is not Bash PATH

In Fish, `fish_user_paths` can hold entries inserted into PATH by Fish startup mechanisms. A universal setting can affect subsequent Fish sessions, yet **does not automatically update PATH in an already-running Bash/Zsh process**, nor does it apply to services/cron.

Do not copy `set -U fish_user_paths ...` into `.bashrc`; likewise, do not paste Bash's `export PATH=...` into `config.fish` as if `export` were native Fish syntax.

### 7.4. Checking executables and distinguishing aliases/functions

```bash
# Bash
type -a git
command -v git
```

```zsh
# Zsh
whence -a git
command -v git
```

```fish
# Fish
type -a git
type -q git; and echo 'git is available'
```

`command -v` and `type`/`whence` can reveal whether a command is a builtin, function, alias, or real path depending on the shell. Never equate "same `git` name" with "same binary/version" across shells/OSes.

### 7.5. Command lookup caching and PATH changes

Shells may maintain an executable hash/cache table or have different rehash logic. If you update PATH and a command still resolves to the old location, inspect `type`/`whence`, aliases/functions, and caching behavior for the **shell in use**. Never run cache-clearing commands or alter system-wide PATH based purely on a Bash assumption.

## 8. Quoting and word splitting differ dramatically

In Bash, an **unquoted scalar parameter expansion** normally undergoes *word splitting* on `IFS`, followed by pathname expansion. In default Zsh, parameter expansion **does not split on whitespace** like Bash unless `SH_WORD_SPLIT` is enabled. Fish also avoids traditional shell word splitting for `$var`, though **list values** expand into multiple arguments.

### 8.1. Example with a string containing spaces

```bash
# Bash: the same variable can become TWO arguments if unquoted.
value='alpha beta'
printf '<%s>\n' $value
printf '<%s>\n' "$value"
```

Default Bash output:

```text
<alpha>
<beta>
<alpha beta>
```

```zsh
# Default Zsh: $value usually remains ONE argument.
value='alpha beta'
printf '<%s>\n' $value
```

Zsh normally prints:

```text
<alpha beta>
```

```fish
# Fish: a variable holding one list item with spaces remains one argument.
set -l value 'alpha beta'
printf '<%s>\n' $value
```

Fish normally prints:

```text
<alpha beta>
```

**Key takeaway:** the exact same line `printf '<%s>\n' $value` can pass **different numbers of arguments**. Even though Zsh/Fish split less often in this case, you still must understand quoting/list expansion and **never copy Bash logic that relies on unquoted splitting**.

### 8.2. Quoting is an argument contract, not just bug avoidance

In Bash and Zsh, when **a single path/string** is intended, quote it:

```bash
file='report final.txt'
printf 'File: %s\n' "$file"
```

In Fish:

```fish
set -l file 'report final.txt'
printf 'File: %s\n' "$file"
```

For a Fish scalar, `$file` also usually produces one argument, but quoting still documents intent and requires care with empty/multi-element lists, command substitution, and concatenation.

### 8.3. Empty strings, unset variables, and multiple items

Bash has explicit syntax:

```bash
unset value
printf 'Literal empty argument: <%s>\n' ""
printf 'Default for unset: <%s>\n' "${value-DEFAULT}"
```

Zsh supports many similar expansions with flag/option differences; Fish **does not share `${value-DEFAULT}` grammar**. In Fish:

```fish
set -e value
if not set -q value
    set value DEFAULT
end
printf 'Value: <%s>\n' $value
```

`set -q` tests whether a variable exists in Fish; `set -e` erases a variable in the selected scope per Fish rules. **Never assume an unset variable, an empty list, and a single empty string produce the same argument count** across shells.

### 8.4. Risks of unquoted expansion in Bash

```bash
# ANTI-PATTERN: file_path contains spaces or wildcards.
file_path='report final.txt'
# cat $file_path
```

Omitting quotes lets Bash split into two arguments or glob `*` if wildcards are present. This easily leads to reading the wrong file, writing the wrong path, or argument injection hazards. Do not assume "Zsh doesn't auto-split" solves **all injection risks**: remote shells, `eval`, command strings, or external utilities can still misinterpret untrusted data.

## 9. Command substitution, process substitution, and return values

### 9.1. Bash/Zsh use `$(...)`

```bash
# Bash, Zsh: capture stdout of a command as a value.
result=$(printf 'hello')
printf '%s\n' "$result"
```

Normally, command substitution strips trailing newlines from output according to each shell's rules. In Bash/Zsh, `${...}` is parameter expansion with its own grammar, **distinct from** command substitution `$(...)`.

### 9.2. Fish uses `(command)`

```fish
# Fish: parentheses perform command substitution.
set -l result (printf 'hello')
printf '%s\n' $result
```

Do not copy `result=$(printf hello)` into Fish. In Fish, command substitution typically splits output on **newlines** into list items per Fish semantics; multi-line output turns into a multi-element Fish variable.

### 9.3. Multi-line strings can produce multiple arguments

```fish
# Fish: two lines of output can become two list items.
set -l values (printf 'alpha\nbeta\n')
printf '<%s>\n' $values
```

Fish can print:

```text
<alpha>
<beta>
```

In Bash:

```bash
# Bash: quote command substitution to keep a single argument.
value=$(printf 'alpha\nbeta\n')
printf '<%s>\n' "$value"
```

Output is normally **one argument containing an embedded newline** after stripping the trailing newline. This is a data difference, not merely bracket punctuation.

### 9.4. Paths containing newlines and NUL separators

To list files whose names may contain spaces/newlines, do not casually parse `find` line-by-line in Bash/Zsh/Fish. For example:

```text
find . -type f -print0
```

emits filenames separated by **NUL bytes**, yet how consumers read NUL varies by shell and tool. Fish offers `string split0` in supporting versions; Bash offers `read -r -d ''` with Bash-specific semantics. For strict data handling, prefer a programming language's filesystem API rather than newline-delimited shell output.

### 9.5. Process substitution is not POSIX sh

Bash/Zsh support constructs such as:

```bash
# Bash/Zsh: process substitution (outside POSIX sh).
diff <(printf 'a\n') <(printf 'b\n')
```

Fish has different corresponding syntax/capabilities and cannot **be expected** to parse `<(...)` identically to Bash. On systems lacking `/dev/fd` or with special restrictions, Bash/Zsh process substitution also has deployment constraints. Never choose it for `#!/bin/sh` scripts requiring maximum portability.

## 10. Globbing: unmatched wildcards can produce three outcomes

Shells expand wildcards like `*`, `?`, and `[...]` as **pathname expansion** before invoking a program. They differ not only in pattern syntax, but also **when nothing matches**.

### 10.1. Pattern `*.log` when no file matches

Suppose the current directory **has no** `.log` files:

```bash
# Default Bash (without failglob/nullglob):
printf '<%s>\n' *.log
```

Bash normally preserves the literal pattern:

```text
<*.log>
```

Default Zsh normally reports:

```text
zsh: no matches found: *.log
```

Fish also normally reports an **unmatched wildcard** and aborts the command in ways that differ from other shells, with exceptions for builtins/contexts such as `set`, `count`, or `for` depending on version. Therefore, never use `echo *.log` as a portable "file list or empty" protocol.

### 10.2. Zsh `NOMATCH`, Bash `nullglob`/`failglob`

Bash has options:

```bash
# Only toggle in a test Bash shell; affects expansion in that shell.
shopt -s nullglob
```

`nullglob` causes an unmatched pattern to **vanish from arguments**. `failglob` turns an unmatched pattern into an error. Zsh has `NOMATCH` and other glob-behavior settings. **Never enable these options in a machine-wide profile just to fix one command**; if a script depends on them, enable them deliberately inside the interpreter and test edge cases.

### 10.3. Hidden files and recursive `**`

Standard patterns have specific rules for hidden files starting with `.`, and recursive globbing is inconsistent:

- **Bash:** recursive glob `**` normally requires `globstar`; `dotglob` affects dotfiles.
- **Zsh:** provides rich glob qualifiers/patterns and recursive expansion with its own semantics.
- **Fish:** has Fish wildcard grammar; do not expect Zsh glob qualifiers or Bash `shopt` to work.

Never write a `#!/bin/sh` script expecting `**/*.log` to traverse trees across every shell.

### 10.4. If you want a literal `*`, quote it

```bash
# Bash or Zsh: pass a literal asterisk.
printf '%s\n' '*.log'
```

```fish
# Fish: quote to pass a literal string.
printf '%s\n' '*.log'
```

The principle of quoting data is universal, though expansion rules differ. Avoid passing untrusted file paths through `eval` or interpolating them into wildcard patterns without validation.

### 10.5. Never parse file lists from `ls`

A pattern can match names containing spaces, tabs, or newlines. `ls` output is formatted for display, not as a safe script serialization format. For real filenames, use **shell arrays/lists**, NUL-delimited tools, or filesystem APIs.

## 11. Arrays and indexing: silent bugs are easy to hit

One of the most critical differences is the **first element index**:

| Shell | Common type | Default starting index |
| --- | --- | --- |
| Bash | Indexed array `items=(...)` | `0` |
| Zsh | Array `items=(...)` | `1` |
| Fish | List variables `set items ...` | `1` |

Zsh has options like `KSH_ARRAYS` that alter indexing/expansion; this lesson covers **default Zsh**, not every emulation mode.

### 11.1. Bash array

```bash
items=('alpha' 'beta' 'gamma')
printf 'First: %s\n' "${items[0]}"
printf 'Second: %s\n' "${items[1]}"
printf 'All items:\n'
printf '<%s>\n' "${items[@]}"
```

`"${items[@]}"` in Bash normally preserves **each element as a separate argument**, even when an element contains spaces. `"${items[*]}"` has different joining rules; never swap `@` for `*` casually when argument boundaries must be preserved.

### 11.2. Zsh array

```zsh
items=(alpha beta gamma)
print -r -- "First: $items[1]"
print -r -- "Second: $items[2]"
print -l -- $items
```

In default Zsh, `items[1]` is **`alpha`**, whereas in Bash `items[1]` is **`beta`**. Copying a script with `${items[1]}` from Bash to Zsh may still parse cleanly while picking the **wrong element**—a logic bug worse than a syntax error.

### 11.3. Fish list

```fish
set -l items alpha beta gamma
echo "First: $items[1]"
echo "Second: $items[2]"
printf '<%s>\n' $items
```

Fish uses lists and its own indexing/slicing grammar rather than Bash array declarations. Fish has no **native associative array** matching Bash's `declare -A` or Zsh's `typeset -A`; for large key/value datasets, consider JSON and a dedicated programming language.

### 11.4. Arrays containing spaces

```bash
# Bash
items=('alpha beta' 'gamma')
printf '<%s>\n' "${items[@]}"
```

```zsh
# Zsh
items=('alpha beta' 'gamma')
print -l -- $items
```

```fish
# Fish
set -l items 'alpha beta' gamma
printf '<%s>\n' $items
```

In all three examples, the intent is **two elements**, not three words `alpha`, `beta`, `gamma`. Though output looks alike, expansion rules still differ. Never replace a list with a space-delimited string if filenames/paths can contain spaces.

### 11.5. Script arguments: `"$@"` and `$argv`

Bash:

```bash
#!/usr/bin/env bash
for argument in "$@"; do
    printf 'Arg: <%s>\n' "$argument"
done
```

Zsh:

```zsh
#!/usr/bin/env zsh
for argument in "$@"; do
    print -r -- "Arg: <$argument>"
done
```

Fish:

```fish
#!/usr/bin/env fish
for argument in $argv
    printf 'Arg: <%s>\n' $argument
end
```

In Bash/Zsh, `$1`, `$2`, `"$@"`, and `$#` represent positional parameters. In Fish, function/script arguments are normally supplied via **`$argv`** (a list), e.g., `$argv[1]` for the first item and `count $argv` for the count.

### 11.6. Do not rely on Bash associative arrays in POSIX `sh`

```bash
# Bash-specific:
declare -A config
config[mode]=development
printf '%s\n' "${config[mode]}"
```

```zsh
# Zsh-specific:
typeset -A config
config[mode]=development
print -r -- "$config[mode]"
```

The two syntaxes express a similar idea, yet do not form a portable contract. Neither is **POSIX sh**, and Fish does not accept either declaration under the same grammar.

## 12. Conditionals: `if`, `test`, `[[ ]]`, and `switch`

Bash/Zsh use Bourne-style syntax, whereas Fish uses `end` and omits `then`/`fi`.

### 12.1. Bash/Zsh

```bash
# Bash or Zsh, with required tools:
file='report.txt'
if [ -f "$file" ]; then
    printf 'Regular file exists\n'
else
    printf 'Missing or not a regular file\n'
fi
```

### 12.2. Fish

```fish
set -l file report.txt
if test -f "$file"
    echo 'Regular file exists'
else
    echo 'Missing or not a regular file'
end
```

Fish omits `then` and `fi`. `test` and `[` work per Fish-supported semantics, but the **block grammar is Fish**.

### 12.3. `[[ ... ]]` is not universal syntax

```bash
# Bash and Zsh both have [[ ]], with differences in details:
if [[ -n $value ]]; then
    printf 'Nonempty\n'
fi
```

In Fish, use `test`/`string` and `if ...; end` per Fish. POSIX `sh` does not require `[[ ... ]]`; choose `[ ... ]`, `test`, or `case` for portability.

### 12.4. Pattern matching depends on the shell

In Bash, `[[ $value == pattern* ]]` with an unquoted right-hand side matches patterns under `[[ ]]` rules; `[ "$value" = "$expected" ]` performs string equality. Zsh has its own patterns/options; Fish provides `string match` and other commands. You cannot simply swap `fi` for `end` and assume the **entire condition** preserves semantics.

### 12.5. `case`/`switch`

Bash/Zsh:

```bash
case "$mode" in
    development) printf 'dev\n' ;;
    production)  printf 'prod\n' ;;
    *)           printf 'unknown\n' ;;
esac
```

Fish:

```fish
switch $mode
    case development
        echo dev
    case production
        echo prod
    case '*'
        echo unknown
end
```

Fish `case` uses glob-style matching under Fish grammar, with no `esac` or `;;`. `case '*'` is the wildcard branch. Never copy Bash `case ... in` into Fish expecting it to parse.

### 12.6. Status differs from stdout

In every shell, do not infer success merely because a program printed `OK`. Check **exit status** according to the shell and tool contract. If stdout is machine-readable, validate both status **and output schema**.

## 13. Loops, functions, and accepting arguments

Syntax differences show up even in small tasks like iterating filenames and calling functions.

### 13.1. `for` and `while`

Bash/Zsh:

```bash
for item in alpha beta gamma; do
    printf 'Item: %s\n' "$item"
done

count=0
while [ "$count" -lt 2 ]; do
    printf 'Count: %s\n' "$count"
    count=$((count + 1))
done
```

Fish:

```fish
for item in alpha beta gamma
    printf 'Item: %s\n' $item
end

set -l count 0
while test $count -lt 2
    printf 'Count: %s\n' $count
    set count (math $count + 1)
end
```

Fish uses `end` for `for`, `while`, `if`, `switch`, `function`, and `begin` per its semantics, without `do`/`done`, `then`/`fi`, or `esac` as in Bourne-style shells. Fish `math` edge cases can depend on version, especially for complex expressions.

### 13.2. Functions with arguments

Bash:

```bash
greet() {
    local name=$1
    printf 'Hello, %s\n' "$name"
}
greet 'alpha beta'
```

Zsh:

```zsh
greet() {
    local name=$1
    print -r -- "Hello, $name"
}
greet 'alpha beta'
```

Fish:

```fish
function greet --argument-names name
    printf 'Hello, %s\n' $name
end
greet 'alpha beta'
```

In Bash/Zsh, function arguments are normally `$1`, `$2`, `"$@"`. Fish uses `$argv` or `--argument-names` to bind names per Fish semantics. A function named `greet` can exist independently across shells; **function definitions do not automatically sync across process environments**.

### 13.3. Local variables and side effects

Bash/Zsh functions can mutate caller-shell variables unless explicitly scoped. Fish follows lexical/local/global scoping rules via `set`. Never rely on an **implicit global variable** when porting functions across shells: pass inputs via arguments and return outputs/exit statuses per an explicit contract.

A subcommand run via `bash -c`, `zsh -c`, or `fish -c` has its own environment. It cannot directly modify variables in the parent shell. If a function must report a new path or mode, **print the validated value** and let the calling shell **explicitly** update itself.

### 13.4. Argument-accepting scripts must not parse space-delimited strings

Bash/Zsh:

```bash
# Preserve each argument even with spaces.
for arg in "$@"; do
    printf 'ARG=<%s>\n' "$arg"
done
```

Fish:

```fish
for arg in $argv
    printf 'ARG=<%s>\n' $arg
end
```

Do not join arguments into one string via `"$*"` or `"${argv}"` and re-split on the other side when preserving file paths. For SSH/remote commands, there is also a **remote shell parsing layer** that must be handled separately.

### 13.5. Interactive shell functions do not transfer to scripts

Defining `greet` in `~/.zshrc` does not make it available to `bash ./script.sh`. Bash has an exported-function mechanism, yet it is **non-portable and carries security risks** if misused; Fish has its own functions and autoloading. For automation, prefer standalone executables/scripts invoked via explicit paths.

## 14. Exit codes, `&&`, `||`, `and`/`or`, and pipelines

An external program's exit code normally means **0 for success** and nonzero for failure/non-success per the program's contract. However, how shells **read and combine statuses** differs.

### 14.1. Bash and Zsh: `$?`

```bash
# Bash or Zsh.
false
code=$?
printf 'false returned %s\n' "$code"
```

`$?` reflects the most recent command's status per shell rules. Save it immediately; a subsequent `printf` or assignment can overwrite the status you meant to inspect.

### 14.2. Fish: `$status`

```fish
false
set -l code $status
printf 'false returned %s\n' $code
```

Fish uses **`$status`** to read the last status, not `$?` as in Bash/Zsh. In Fish, `status` without `$` is a **builtin command** returning shell information/state depending on its arguments, distinct from the `$status` variable.

### 14.3. Conditional command chaining

Bash/Zsh:

```bash
command -v git >/dev/null 2>&1 && printf 'git exists\n'
command -v missing-demo-tool >/dev/null 2>&1 || printf 'not found\n'
```

Fish:

```fish
type -q git; and echo 'git exists'
type -q missing-demo-tool; or echo 'not found'
```

Modern Fish versions also support `&&`/`||` syntax; however, **`and`/`or` is the longstanding Fish idiom** and `&&`/`||` support does not mean you can copy Bourne statements containing `if ...; then`, `VAR=value`, and `${...}` into Fish.

In Fish, `not` negates a pipeline/command status appropriately:

```fish
if not type -q missing-demo-tool
    echo 'Tool is not available'
end
```

### 14.4. `set -e` is not a universal failure-handling mechanism

```bash
# Bash: errexit with many contextual exceptions.
set -e
```

```fish
# Fish: -e means ERASE the specified variable.
set -e SOME_VARIABLE
```

This is a critical distinction. Bash/Zsh `errexit`/`ERR_EXIT` has special rules inside `if`, `&&`, pipelines, functions, and command substitution; it **does not replace explicit exit-status checks on critical paths**. Fish normally uses `or`, `if`, or checking `$status` per its own semantics.

### 14.5. Exit codes of pipeline stages

A pipeline can produce multiple statuses:

```text
producer --stdout--> filter --stdout--> consumer
   rc A                 rc B                 rc C
```

Bash has the `PIPESTATUS` array, 0-indexed:

```bash
false | true
codes=( "${PIPESTATUS[@]}" )
printf 'First=%s Last=%s\n' "${codes[0]}" "${codes[1]}"
```

Zsh has **`pipestatus`** (lowercase), 1-indexed by default:

```zsh
false | true
codes=("${pipestatus[@]}")
print -r -- "First=$codes[1] Last=$codes[2]"
```

Fish has **`$pipestatus`** list, also 1-indexed:

```fish
false | true
set -l codes $pipestatus
printf 'First=%s Last=%s\n' $codes[1] $codes[2]
```

Here `false` typically returns `1` and `true` returns `0`; yet overall pipeline status **by default** follows the last command unless special options are enabled. Bash has `set -o pipefail`, and Zsh has related options; **never treat Bash `PIPESTATUS` or Fish `$pipestatus` as universal POSIX sh variables**.

### 14.6. When can pipelines mask serious errors?

```bash
# Bash/Zsh illustration:
some-producer | grep ok
```

If the producer fails while the consumer still exits 0, reading only `$?` from the pipeline misses the producer failure. Depending on needs, use `pipefail` in a supporting shell, snapshot stage statuses immediately, or separate the producer into a step with an independent error check. **Do not switch shells just for a status variable without checking which `sh` the product uses.**

## 15. Redirections, data pipelines, and external tool differences

Bash, Zsh, and Fish all support redirections and pipelines, yet **never assume all variants behave identically**.

### 15.1. `>`, `>>`, `<`, and `2>&1`

Basic forms generally work with similar intent across these shells:

```bash
# Bash/Zsh: these commands create/write files if executed.
printf 'line\n' > output.txt
printf 'next\n' >> output.txt
cat < output.txt
some-command > stdout.txt 2>&1
```

Fish also supports redirecting stdout, stdin, and stderr, though advanced syntax (here-docs, here-strings, descriptor duplication, combined redirections) can differ. **Do not test on real files**, because `>` normally truncates the target before executing the command.

### 15.2. Here-documents and here-strings

Bash/Zsh offer constructs like:

```bash
# Bash/Zsh, here-document:
cat <<'END_TEXT'
literal $HOME
END_TEXT
```

```bash
# Bash/Zsh, here-string:
wc -c <<< 'abc'
```

Fish **should not be expected to interpret** either construct using Bash grammar. In Fish, use `printf`/pipes or Fish-supported input mechanisms. For `/bin/sh` scripts, `<<<` **is not a POSIX requirement**, and here-documents have their own grammar.

### 15.3. Do not rely on `echo -e`

`echo` can handle `-n`, `-e`, and backslash escapes **differently** across shells and executables. Use `printf` with explicit formats:

```bash
# Bash/Zsh and many POSIX shells:
printf '%s\n' 'hello world'
printf 'name=%s\n' "$name"
```

```fish
# Fish:
printf '%s\n' 'hello world'
printf 'name=%s\n' $name
```

The Fish examples assume scalar `$name`; if `$name` is a multi-element list, `printf` receives multiple arguments and repeats the format string. Account for this as part of your **output contract**.

### 15.4. `sed -i`, `readlink -f`, `date`, and GNU/BSD differences

Even when a script uses POSIX syntax, **external programs** can vary across Linux/macOS/BSD/BusyBox. For example:

- `sed -i` syntax differs between GNU sed and BSD sed.
- `readlink -f` is not uniformly supported across every environment.
- `stat -c` (GNU) and `stat -f` (BSD/macOS) are different interfaces.
- `date` formatting, `find` regexes, and `xargs` flags can also differ.
- Locale can alter sort order, regex character classes, and message output.

Select a clear **target tool set**; use `--version`/help per OS when needed, or avoid unportable flags. Never try to fix an **external utility** bug solely by changing the shebang.

### 15.5. Windows, Git Bash, WSL, and newlines

Bash/Zsh/Fish normally run on Unix-like OSes; when run under Git Bash/MSYS2/WSL, Windows boundaries intrude:

- `C:\...` paths vs. `/mnt/c/...` or MSYS forms.
- `PATH` separators and executable extensions.
- CRLF adding `\r` to shebangs and breaking interpreter resolution.
- File permissions/ACLs, case sensitivity, and executable bits.
- Console encoding and pipes into native Windows programs.

**The same shell name does not guarantee the same OS semantics.** Never assume a Bash script tested in WSL handles file paths and permissions identically on macOS or Linux servers.

## 16. Startup files and interactive shells: each shell is its own ecosystem

An interactive terminal shell may be configured differently from a shell running scripts, CI jobs, or remote commands. Therefore **never place all configuration in one file and expect every shell to read it**.

### 16.1. Common startup file table

| Shell | Login shell | Interactive non-login | Non-interactive scripting |
| --- | --- | --- | --- |
| Bash | Typically reads `/etc/profile` and a user login profile such as `~/.bash_profile` | Typically reads `~/.bashrc` | Typically skips `.bashrc`; subject to `BASH_ENV` and relevant exceptions |
| Zsh | May read `~/.zprofile`, `~/.zlogin`, alongside `.zshenv` | Typically reads `~/.zshrc`, alongside `.zshenv` | `~/.zshenv` is typically read barring exception options/modes |
| Fish | Has Fish startup/session configs | `~/.config/fish/config.fish` and other Fish config sources | `config.fish` can also run at non-interactive startup; guard interactive-only tasks |

This is a **summary table**, omitting system-wide files, distro-customized paths, `$ZDOTDIR`, invocation flags, SSH-specific behavior, and all version differences. Never modify real machine startup files before identifying the **exact process and session type**.

### 16.2. Bash: `~/.bashrc` is not a universal file for all jobs

```bash
# Example config for interactive Bash in ~/.bashrc:
# Illustration only, DO NOT write directly to real files.
export EDITOR=vi
```

If a CI script runs via `bash ./task.sh`, it may **not load `.bashrc`**, depending on invocation and policy. If a task requires an important variable, set it explicitly in the **runner/job/launcher** or the script itself rather than relying on a developer profile.

### 16.3. Zsh: `~/.zshenv` has very broad scope

`~/.zshenv` can be read even in **non-interactive Zsh**. Thus, printing prompts, launching browsers, prompting interactively, or running long programs inside `.zshenv` can **break scripts and automation**.

Typically, interactive customizations like aliases, completions, and themes belong in `.zshrc` or equivalent mechanisms. Never copy `.bashrc` into `.zshenv`, as the two files differ in scope and syntax.

### 16.4. Fish: guard interactive-only configuration

```fish
# Example inside config.fish, not a command to run as-is:
if status is-interactive
    # Interactive prompts/themes/aliases here.
    # Avoid emitting stdout in scripts unless needed.
end
```

`status is-interactive` is a Fish command checking for an interactive environment. Universal variable changes like `set -U` persist across Fish sessions, so avoid using them in CI steps or short scripts when scoped env is intended.

### 16.5. Prompts and completions are shell-specific

| Shell | Example prompt customization |
| --- | --- |
| Bash | `PS1`, `PROMPT_COMMAND`, and suitable startup hooks |
| Zsh | `PROMPT`, `precmd`, Zsh themes/plugins |
| Fish | `fish_prompt` function, Fish events, and completions |

Copying a Bash theme straight into Fish or a Zsh plugin into `.bashrc` is not portable. **Separate business logic** from prompts, aliases, completions, and interactive conveniences.

### 16.6. The terminal shell differs from the script's shell

```text
Terminal opens Zsh
    |
    +--> zsh interactive startup
    |
    +--> bash ./job.bash
            |
            +--> Bash non-interactive startup
            +--> Bash parses job.bash
```

The job does not automatically inherit aliases/functions from the Zsh caller, though it inherits **exported environment variables**. The current shell can invoke an independent script in another shell, but it does not translate that script's grammar.

## 17. Designing portable scripts: choose the target before the syntax

There are two different goals:

1. **Language portability:** one script runs across multiple POSIX shell implementations.
2. **Workflow portability:** the same task runs on machines using Bash/Zsh/Fish, possibly via **an executable/script with an explicit interpreter**.

The second goal is often easier to achieve by **avoiding dependence on the user's interactive shell**.

### 17.1. When to choose POSIX `sh`?

Choose POSIX `sh` when:

- The script is simple, mostly orchestrating POSIX utilities.
- You control the set of available tools.
- You do not need Bash indexed arrays, Zsh glob qualifiers, or Fish list syntax.
- It must run on Linux, various BSD/Unix systems, or minimal images with `/bin/sh`.

Example POSIX-style script:

```sh
#!/bin/sh

# Only prints data, writes no files.
name=${1:-world}
printf 'Hello, %s\n' "$name"

for item do
    printf 'Argument: <%s>\n' "$item"
done
```

`for item do ... done` is a valid POSIX shell loop over positional parameters. For readability, `for item in "$@"; do ...; done` also works. Using `printf` avoids `echo -e` discrepancies.

Never use `.bashrc`, `[[ ... ]]`, arrays, `${BASH_SOURCE[0]}`, `shopt`, process substitution, or `source` when the **actual shebang is `#!/bin/sh`**.

### 17.2. When to choose Bash?

If the workload needs reliable arrays, `[[ ]]`, `mapfile`, process substitution, or other useful Bash features, **explicitly choose Bash**:

```bash
#!/usr/bin/env bash
set -u

targets=('development' 'production')
for target in "${targets[@]}"; do
    printf 'Target: %s\n' "$target"
done
```

Verify the **minimum Bash version**. Older Bash builds may lack associative arrays or `mapfile` as expected; macOS and Linux often ship different Bash versions. Never treat "Bash is present" as "every needed extension is present."

### 17.3. When to choose Zsh?

If a script is designed for the Zsh ecosystem—advanced interactivity, glob qualifiers, shell integration, or specific expansion features—declare `zsh` and **test under Zsh**, instead of sharing a Bash shebang.

```zsh
#!/usr/bin/env zsh
items=(alpha beta)
print -r -- "First item: $items[1]"
```

Do not put `emulate sh` at the top of every Zsh script and treat it as strict POSIX shell: compatibility and options must be verified against the Zsh version and real tests.

### 17.4. When to choose Fish?

Fish suits interactive ergonomics and scripts/hooks written **specifically for Fish**:

```fish
#!/usr/bin/env fish
set -l tools git ssh
for tool in $tools
    if type -q $tool
        echo "$tool is available"
    else
        echo "$tool is missing"
    end
end
```

If a script simply serves common dev environment tasks, consider placing business logic in an external program or explicitly interpreted POSIX/Bash script, then creating a **thin Fish wrapper** to invoke it. There is no need to port all code just because one developer's login shell is Fish.

### 17.5. When to use a programming language instead of shell?

If data has many fields, complex JSON, filenames with newlines, HTTP/API calls, race/concurrency logic, binary streams, or strict error recovery, a Python/Node.js/Go/Rust program with proper APIs can be **much easier to test**. Shell still works well as a launcher:

```sh
#!/bin/sh
# Launcher template; tool does not exist automatically unless installed.
exec /usr/bin/env python3 -m example_tool
```

This illustrates structure rather than running a fake module. On success, `exec` replaces the shell process with the target program **without altering the parent launcher's environment**.

### 17.6. Separate core logic from shell integration

A resilient architecture:

```text
           Core executable / POSIX script
                        |
            +-----------+-----------+
            |           |           |
      Bash wrapper  Zsh wrapper  Fish wrapper
          |             |           |
       PROMPT/PATH    PROMPT/PATH  PATH/list
```

Wrappers only modify **state belonging to that shell** or invoke the core tool; core logic maintains a contract over arguments, stdin/stdout, and exit codes. This is generally cleaner than writing one "magic script" and sourcing it into arbitrary shells.

### 17.7. Do not confuse portability with privilege

A script can parse cleanly under Bash/Zsh/Fish yet fail with `Permission denied` due to filesystem ACLs, Unix modes, `umask`, `sudo`/user context, or mount options. Portability testing must include required permissions; **switching shells does not grant permissions** to a process.

## 18. Testing and diagnosing portability workflow

### 18.1. Identify the language clearly before fixing bugs

When a script fails, check in order:

1. **Shebang/actual invocation:** `sh file`, `bash file`, `zsh file`, `fish file`, `./file`?
2. **Interpreter and version:** exact binary, flags/options, POSIX/emulation mode?
3. **Interactive vs. non-interactive:** are startup files read, do aliases exist?
4. **Parsing:** `set`/`export` syntax, `then`/`fi`/`end`, `$(...)`/`(command)`?
5. **Expansions:** quoting, word splitting, unmatched globs, and command substitution?
6. **Lists/arrays:** 0-based or 1-based indexing, are argument boundaries preserved?
7. **Status/redirection:** `$?` vs. `$status`, pipeline statuses, correct stdout/stderr?
8. **External tools:** GNU/BSD/BusyBox flags, locale, encoding, path semantics?
9. **Security:** does untrusted data reach `eval`, PATH, sourced scripts, or shell strings?
10. **Regression tests:** test with the actual interpreter in supported environments; scope fixes tightly and re-verify.

### 18.2. Common error table

| Symptom | Possible cause | Approach |
| --- | --- | --- |
| Fish reports `Unexpected end of string`/syntax running a Bash script | Using Fish to parse Bash grammar | Keep Bash shebang or write dedicated Fish code |
| Fish errors on `${VAR:-default}` | Fish does not use Bash parameter expansion grammar | Use `set -q`/`if ...; end` or `string` as needed |
| Fish errors on `$(...)` | Fish command substitution normally uses `(command)` | Use Fish syntax or call a separate Bash script |
| Zsh sees a different `items[1]` than Bash | 1-based vs. 0-based array indexing | Test element boundaries; avoid blindly copying indices |
| Bash splits `"alpha beta"` into two arguments | Unquoted `$value` used | Quote scalars and use arrays |
| Zsh says `no matches found` while Bash prints literal `*.log` | Default Zsh `NOMATCH` vs. Bash | Choose an explicit glob policy; never parse `ls` output |
| Fish `set -e` does not exit the script | Fish `-e` is erase | Use proper Fish status handling |
| `command -v` differs between terminal and CI | Different PATH/aliases/startup | Specify executable/path/interpreter and job env |
| `#!/bin/sh` script errors on `[[` or arrays | Bash/Zsh extension outside POSIX | Use POSIX syntax or declare Bash explicitly |
| `echo -e` prints differently | Differing `echo` implementations | Use `printf` |
| `sed -i` works on Linux but fails on macOS | GNU/BSD syntax differs | Choose a portable approach or tool-specific flags |
| Empty Fish list drops an argument | Fish list expansion semantics | Check `count`, use quoting/sentinels appropriately |
| Bash `PIPESTATUS` missing in Fish/Zsh | Shell variables differ | Use `$pipestatus`/`pipestatus` per shell |
| `PATH` changed in Fish doesn't change an existing Bash shell | Process-scoped environment, no reverse sync | Update the right launcher/session |
| `.zshenv` prints a banner and breaks automation | Startup file runs non-interactively too | Move interactive-only code to `.zshrc` |
| `config.fish` prints output in a Fish script | Interactive guard missing | Use `status is-interactive` |
| File works on Linux, shebang fails on Windows | CRLF, PATH, WSL/MSYS boundary | Pick the right interpreter and line endings |
| `git` behaves differently | Alias/function, executable version, or PATH | Inspect with `type`/`whence`/version |
| Script fails on file paths with spaces | Quoting/list splitting/IFS | Preserve arguments and use appropriate APIs |
| Bash `set -e` does not abort in one context | Errexit exceptions | Check exit codes explicitly at critical steps |

### 18.3. Syntax check commands (without running business logic)

When trusted interpreters and readable script files are present:

```text
sh -n script.sh
bash -n script.bash
zsh -n script.zsh
fish -n script.fish
```

`-n` is commonly used to **check syntax** in these shells per version support; however, it does not verify runtime behavior, tool availability, argument expansion, file permissions, or business logic. Do not run all four commands on **a single Bash script** expecting Fish to parse Bash syntax.

### 18.4. Recommended test matrix

| Check | POSIX sh | Bash | Zsh | Fish |
| --- | --- | --- | --- | --- |
| Interpreter-dedicated script | Per `sh` shebang | Per Bash shebang | Per Zsh shebang | Per Fish shebang |
| Syntax check | `sh -n` | `bash -n` | `zsh -n` | `fish -n` |
| Clean env without stray vars | Test allowlisted env | Test minimal Bash startup | Test Zsh options/defaults | Test Fish config and scopes |
| Arguments with spaces | Yes | Yes | Yes | Yes |
| Unmatched glob paths | Yes | Yes | Yes | Yes |
| Arrays/lists: empty, 1, many items | No Bash arrays | 0-based | 1-based default | 1-based |
| Consumer/pipeline error codes | Yes | `PIPESTATUS` | `pipestatus` | `$pipestatus` |
| GNU/BSD utilities | Per OS | Per OS | Per OS | Per OS |
| Non-interactive CI | Must test | Must test | Must test | Must test |

Mark a script "portable" only after running tests across **the target interpreters/OSes**, not after a single test on one Bash binary.

## 19. Practice exercises with answers

Exercises use dummy variables/filenames. Except for snippets that merely print strings, do not run code that modifies profiles, permanently alters `PATH`, writes files, or touches real data. Where Fish/Zsh is not installed, reason **from semantics** instead of running the script under a different shell.

### Exercise 1 — Does the terminal's shell dictate the script's shell?

**Prompt:** A user is in a Fish interactive shell and runs `bash ./build.sh`. `build.sh` contains Bash array syntax. Which shell parses `build.sh`?

**Answer:** The **child Bash process** launched by Fish. Fish only parses the invocation line `bash ./build.sh`. Thus Bash arrays can run if the Bash interpreter exists on the machine; the user's Fish login shell does not cause Fish to parse the script file.

### Exercise 2 — Is POSIX `sh` Bash?

**Prompt:** A file has `#!/bin/sh` and uses `items=(alpha beta)`. Is it portable?

**Answer:** **No.** `items=(...)` is Bash/Zsh-style array declaration, not POSIX `sh`. A system may use dash/ash for `/bin/sh`. Choose `#!/usr/bin/env bash` if Bash is a true dependency, or rewrite in POSIX `sh` without indexed arrays and test across multiple `sh` implementations.

### Exercise 3 — Does index `[1]` mean the same thing?

**Prompt:** An array `items` holds `alpha`, `beta`; in Bash, default Zsh, and Fish, what does accessing `[1]` yield?

**Answer:**

| Shell | Element at index `1` |
| --- | --- |
| Bash | `beta` |
| Default Zsh | `alpha` |
| Fish | `alpha` |

In Bash the first element is index `0`; Zsh/Fish normally start at `1`. Zsh options such as `KSH_ARRAYS` alter this behavior, so modes must be documented.

### Exercise 4 — Expanding a variable containing spaces

**Prompt:** In Bash:

```bash
value='alpha beta'
printf '<%s>\n' $value
```

how many arguments does this pass under default settings?

**Answer:** **Two**, `alpha` and `beta`, because unquoted Bash parameter expansion performs word splitting. Use `"$value"` to keep one argument. In default Zsh/Fish a scalar with spaces is not split under Bash rules, yet list semantics and quoting must still be understood.

### Exercise 5 — What if no `*.log` exists?

**Prompt:** Run `printf '%s\n' *.log` when the current directory contains no matching files. Do all three shells produce identical results?

**Answer:** No. Default Bash usually passes the literal `*.log`; default Zsh with `NOMATCH` raises an error; Fish typically raises an unmatched wildcard error with context/builtin exceptions. Do not treat any single behavior as universal; enumerate files safely and test the empty case.

### Exercise 6 — Why does Fish's `set -e` differ from Bash's?

**Answer:** In **Bash**, `set -e` enables errexit with conditional exceptions. In **Fish**, `set`'s `-e` option means **erase** the specified variable. Never port a script from Bash to Fish simply by changing the shebang while keeping `set -e`.

### Exercise 7 — Translating per-command env assignment to Fish

**Prompt:** Given Bash:

```bash
APP_MODE=development some-command
```

Express the idea of a single-command environment in Fish.

**Suggested answer:**

```fish
env APP_MODE=development some-command
```

Or:

```fish
begin
    set -lx APP_MODE development
    some-command
end
```

`some-command` is a placeholder. Do not treat `env` as a Fish shell builtin: it is an external Unix-like utility whose availability must be verified.

### Exercise 8 — Variable assignment and export

**Prompt:** Write how to set `APP_MODE=development` so new child processes see it.

**Answer:**

```bash
# Bash/Zsh
export APP_MODE=development
```

```fish
# Fish
set -gx APP_MODE development
```

These commands only change the environment of the current shell and future children. They do not modify parent processes, other terminals, running CI runners, or persistent system settings.

### Exercise 9 — Differing command substitution

**Prompt:** What is the syntax to capture output of `printf hello` in Bash and Fish?

**Answer:**

```bash
# Bash/Zsh
result=$(printf hello)
```

```fish
# Fish
set -l result (printf hello)
```

Fish has its own list/newline splitting rules. Bash's `$(...)` cannot be used as shared syntax for Fish.

### Exercise 10 — Functions in Fish

**Prompt:** Translate a Bash function `greet() { printf 'Hello\n'; }` to Fish.

**Answer:**

```fish
function greet
    printf 'Hello\n'
end
greet
```

Fish uses `function ...; end`; Bash/Zsh use `name() { ...; }`. If a function takes arguments, Fish normally uses `$argv` or `--argument-names`, not Bash's `$1` by default.

### Exercise 11 — `if`/`fi` in Fish

**Prompt:** Why won't this Bash snippet run unmodified in Fish?

```bash
if [ -f "$file" ]; then
    printf 'exists\n'
fi
```

**Answer:** Fish does not use `then`/`fi` as block delimiters. In Fish:

```fish
if test -f "$file"
    printf 'exists\n'
end
```

Each shell has its own parser/grammar; changing one keyword does not guarantee the whole condition retains identical semantics.

### Exercise 12 — Fish `$status` vs. Bash `$?`

**Prompt:** After a failing external command, how do you capture the last exit code?

**Answer:**

```bash
# Bash or Zsh
some-command
code=$?
```

```fish
# Fish
some-command
set -l code $status
```

`some-command` is just a placeholder. Capture the status **immediately after the command being checked** so another command does not overwrite it.

### Exercise 13 — Exit codes of individual pipeline stages

**Prompt:** In Bash `false | true`, why might checking `$?` alone be insufficient? What do Zsh and Fish provide?

**Answer:** Without an appropriate `pipefail` policy, pipeline `$?` normally reflects the **final stage** (`true`, status `0`), masking that `false` returned `1`. In Bash, snapshot `${PIPESTATUS[@]}`; Zsh has `pipestatus`; Fish has `$pipestatus`. Remember **0-based vs. 1-based indexing** when accessing those arrays/lists.

### Exercise 14 — Is `[[ ... ]]` POSIX?

**Answer:** No. Bash and Zsh provide `[[ ... ]]` with their own semantics/pattern rules; POSIX `sh` does not require it. Fish uses `test` or Fish's `string`/condition commands with `if ...; end` blocks. When targeting `#!/bin/sh`, use `[ ... ]`/`test`/`case` per the standard grammar.

### Exercise 15 — Why are recursive wildcards unportable?

**Prompt:** A script relies on recursive `**` and Zsh glob qualifiers, yet is executed with Bash. What can go wrong?

**Answer:** Bash normally requires `shopt -s globstar` for recursive `**`; Zsh has its own globbing/qualifiers; Fish uses another grammar. Never assume `**` executes identical logic across interpreters. For portable tree traversal, consider `find` with a verified interface or a filesystem API.

### Exercise 16 — Startup files and CI

**Prompt:** In a Zsh terminal, `mytool` works via an alias in `~/.zshrc`. In `bash ./job.sh`, `mytool` is missing. Why?

**Answer:** `job.sh` runs in a **Bash process** and does not load aliases/functions from Zsh's interactive profile. Check the real executable path, configure `PATH` in the launcher/CI job, and invoke the executable explicitly. Never casually source `.zshrc` "just to get variables."

### Exercise 17 — Fish `config.fish` corrupts automation output

**Prompt:** A script runs `fish -c 'printf data'` but receives an extra greeting banner from `config.fish`. How should this be fixed?

**Answer:** Guard **interactive-only** actions inside:

```fish
if status is-interactive
    # Only print banners or configure interactive prompts here.
end
```

If side effects persist in other plugins/conf.d files, audit the exact Fish startup paths/version. Never edit a live profile without authorization and rollback.

### Exercise 18 — POSIX `sh` and arrays

**Prompt:** You need a script that receives arguments and prints each one, running across multiple POSIX sh implementations.

**Suggested answer:**

```sh
#!/bin/sh
for item in "$@"; do
    printf '<%s>\n' "$item"
done
```

This uses **positional parameters** instead of Bash arrays, quoted to preserve boundaries. External tools, locale, and filesystems on target platforms still require testing.

### Exercise 19 — Are `sh -n`, `bash -n`, `zsh -n`, `fish -n` enough?

**Answer:** No. Syntax checking only catches certain parse errors. It **does not verify** array indexing, unmatched glob behavior, command substitution output, tool versions, permissions, file encoding, race conditions, or runtime correctness. **Runtime tests** with edge cases in the target shells/OSes are mandatory.

### Exercise 20 — Designing a workflow supporting Bash/Zsh/Fish in CI

**Scenario:** A team lets developers use Bash/Zsh/Fish freely, while the pipeline needs reproducibility and must not execute code from arbitrary plugins/profiles.

**Suggested answer:**

1. Keep business logic in **an executable/script with an explicit interpreter** (`#!/bin/sh`, `#!/usr/bin/env bash`, or an external program) and declare the minimum runtime version.
2. Avoid relying on aliases, prompts, functions, and variables set only by interactive startup files.
3. Supply `PATH`, environment, and working directory **in the launcher/job** via an allowlist; never import a developer's entire secrets/profile.
4. Provide thin wrappers for Bash, Zsh, and Fish only when **interactive shell state must be modified**.
5. Write dedicated tests for quoting, arguments with spaces/empty strings, unmatched wildcards, and special filenames.
6. Check producer/consumer statuses, not only successful output.
7. Run syntax checks with the right interpreter, followed by **runtime tests** across versions/OSes in the support matrix.
8. Separate GNU/BSD/BusyBox command-flag differences from shell-grammar differences.
9. Never `eval`/`source` untrusted output, and never use `set -U`/profile edits to patch a CI step.
10. Document rollback and test results; changing a shebang or dependency version must be tested as a behavioral change.

## 20. Takeaways

- **Bash, Zsh, and Fish are not three names for the same language.** They differ in grammar, expansions, arrays, and startup behavior. Fish is directly incompatible with POSIX/Bourne shell syntax.
- **Shebang and interpreter invocation determine who parses the script.** `bash file`, `zsh file`, `fish file`, `sh file`, and `./file` are not equivalent. The user's interactive shell does not dictate the syntax of an independently interpreted script.
- **POSIX `sh` is a narrower portability target than Bash.** Use `#!/bin/sh` only when the code is truly POSIX and tested on key `sh` implementations.
- **Variable and environment syntax differ:** Bash/Zsh use `NAME=value` and `export`; Fish uses `set`, e.g., `set -gx`. Bash `set -e` (errexit) **differs** from Fish `set -e NAME` (erase variable).
- **Fish manages PATH/lists differently from Bash scalar strings.** Fish has `fish_add_path`/`fish_user_paths` depending on version and scope; never paste Fish syntax into `.bashrc`.
- **Quoting and unquoted expansion can change argument counts.** Bash unquoted scalars undergo splitting/globbing; default Zsh disables `SH_WORD_SPLIT`; Fish expands list elements per Fish rules.
- **Command substitution:** Bash/Zsh `$(...)`; Fish `(command)`. Handling of newlines/lists in output differs; never use newline-delimited strings for arbitrary filenames.
- **Unmatched globs:** default Bash usually keeps literals, default Zsh `NOMATCH` errors, and Fish usually errors with context exceptions. Recursive globs and dotfiles also differ.
- **Array indexing:** Bash starts at `0`, default Zsh starts at `1`, and Fish starts at `1`. Never port an indexing formula without testing real data.
- **Control flow:** Bash/Zsh `if ...; then ...; fi`, `for ...; do ...; done`, `case ... esac`; Fish `if`/`for`/`switch` terminate with `end`.
- **Exit statuses/pipelines:** Bash/Zsh `$?`, Fish `$status`; Bash `PIPESTATUS`, Zsh `pipestatus`, Fish `$pipestatus`. Save status immediately before another command overwrites it.
- **Bash/Zsh process substitution, `[[ ]]`, arrays, and `shopt` are not POSIX sh.** Fish is not a direct runner for Bash scripts just because the `fish` binary exists.
- **Startup files have distinct scopes:** `.bashrc`, `.zshenv`/`.zshrc`, `config.fish`. CI and remote non-interactive sessions should not depend on interactive profiles.
- **External tools and OSes also determine portability.** GNU/BSD `sed`, `stat`, `find`, filesystems/CRLF/ACLs, and locale can cause failures even with valid shell syntax.
- **The best design is core logic with an explicit interpreter + thin per-shell wrappers when needed.** Test parsers, behavior, security, and deployment environments rather than tweaking quotes blindly.

## References

Official sources to consult for the **exact version in use**, especially when using interactive features or extensions:

- [GNU Bash Reference Manual](https://www.gnu.org/software/bash/manual/bash.html): quoting, expansions, arrays, redirections, `[[ ]]`, shell environment, and startup.
- [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): login/interactive/non-interactive Bash.
- [Zsh Manual — Introduction](https://zsh.sourceforge.io/Doc/Release/Introduction.html): Zsh overview and language documentation.
- [Zsh Manual — Expansion](https://zsh.sourceforge.io/Doc/Release/Expansion.html): parameter/glob expansion, array indexing, and options.
- [Zsh Manual — Files](https://zsh.sourceforge.io/Doc/Release/Files.html): `.zshenv`, `.zprofile`, `.zshrc`, `.zlogin`, and startup modes.
- [Fish Documentation — Fish for Bash Users](https://fishshell.com/docs/current/fish_for_bash_users.html): grammar mappings, variables, `$status`, command substitution, and common differences.
- [Fish Documentation — The Fish Language](https://fishshell.com/docs/current/language.html): lists, variables, expansions, control flow, and redirections.
- [Fish Documentation — `set`](https://fishshell.com/docs/current/cmds/set.html): local/global/universal/export/erase variable semantics.
- [Fish Documentation — `fish_add_path`](https://fishshell.com/docs/current/cmds/fish_add_path.html): managing Fish PATH by scope/options.
- [The Open Group — POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): grammar and behaviors required by POSIX for `sh`.
- [The Open Group — POSIX `sh` Utility](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/sh.html): behavior of the POSIX shell utility.

**Conclusion:** To achieve portability, first choose **one language and an explicit environment contract**. Interactive shells may be Bash, Zsh, or Fish depending on user preference; automation scripts should deliberately declare an interpreter, preserve argument boundaries, handle exit statuses safely, and be tested across the actual support matrix rather than relying on superficial prompt similarities.
