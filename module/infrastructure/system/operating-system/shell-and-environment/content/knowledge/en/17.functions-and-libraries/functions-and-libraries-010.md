# Choosing Functions Over Aliases When Handling Parameters

In Bash, an alias is handy for shortening a frequently typed command:

```bash
alias ll='ls -l'
```

Once declared and expanded in an appropriate environment, typing `ll /tmp` normally becomes `ls -l /tmp`. Yet as soon as you want a command with **required parameters, default values, input validation, error messages, branching, and explicit exit codes**, aliases quickly become unmanageable. At that point, a **shell function** is the right choice:

```bash
greet() {
  if [ "$#" -ne 1 ]; then
    printf 'Usage: greet NAME\n' >&2
    return 2
  fi
  printf 'Hello, %s!\n' "$1"
}

greet 'Minh An'
```

This example accepts strictly one argument, preserves spaces in the name, and rejects calls with missing or extra parameters. Aliases lack any per-call parameter mechanism equivalent to a function's `$1`, `$2`, and `"$@"`.

Within the **Functions and Libraries** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson explains when to keep aliases for simple interactive shortcuts, when to switch to functions, how to handle parameters and statuses properly in Bash/POSIX `sh`, and how these compare with PowerShell and CMD. This knowledge supports mastering the shell, `PATH`, quoting, environment variables, I/O streams, pipelines, and exit codes for safe, testable automation.

## 1. Learning Objectives

After this lesson, you will be able to:

- Describe Bash **alias expansion** and distinguish it from a function invocation.
- Explain why **aliases have no private parameter list** and why `$1` inside an alias string does not mean "the alias's first argument."
- Choose aliases for **shortening a fixed command** and functions for **parameter handling, validation, branching, status codes, and reuse**.
- Write functions accepting `$#`, `$1`, `$2`, `"$@"`, using `shift` or `case` as needed.
- Preserve argument boundaries and values containing spaces, special characters, or empty strings through proper quoting.
- Use `local` in Bash intentionally without accidentally losing exit statuses.
- Know the limits of aliases in interactive/script Bash as well as function scope across sourcing and script execution.
- Distinguish PowerShell aliases/functions from `doskey` macros in CMD.
- Write and test a function with a clear input/output contract without touching real data.

## 2. Two Different Mechanisms: Word Substitution vs. Function Invocation

In **Bash**, an alias is basically a mapping from a **command name** to a text string inspected by the shell during command reading/parsing. A function is a **command definition** whose body executes when invoked; on each call, the shell binds a fresh set of positional parameters to that function.

```text
ALIAS (in Bash)

  User types:       ll -a /tmp
                         │
             Bash expands name ll
                         ▼
               ls -l -a /tmp
                 (command call)


FUNCTION

  User types:       show /tmp
                         │
                  Calls show
                         ▼
               Inside function: $# = 1
                                $1 = /tmp
               Validate → process → return
```

| Criterion | Bash Alias | Bash Function |
| --- | --- | --- |
| Primary purpose | Short name for a fixed command/phrase | Reusable command with logic |
| Own parameters | **No** separate `$1`, `$2` for the alias | Dedicated `$#`, `$1`, `$2`, `"$@"` per call |
| Defaults and validation | Awkward, parse-trick dependent | Written directly with `if`, `case`, `shift` |
| Multiple commands/branches | Hard to read and maintain | Clearly structured with `{ ...; }` |
| Exit status | Comes from expanded command/list | Explicit `return` code; otherwise last executed command |
| Use in scripts | Non-interactive Bash **does not expand aliases by default** | Functions defined in scripts run normally |
| Scope | Current shell's alias table | Current shell's function table |
| Debugging and maintenance | Text expansion can surprise | Can inspect definition and test by input/output |

**Important distinction:** an alias **can still precede user-supplied arguments**. In `ll /tmp`, `/tmp` becomes an argument to `ls` after the alias expands. What an alias lacks is **a mechanism to capture, name, validate, and reorder arguments per invocation**.

## 3. What Are Aliases Good For?

Reasonable Bash alias uses:

```bash
alias ll='ls -l'
alias la='ls -A'
alias gs='git status'
```

In an interactive shell with alias expansion enabled, `ll .` runs `ls -l .`; `gs --short` runs `git status --short`. Any extra arguments after the alias name **pass straight to the underlying program**. That is concise and easy to understand.

Aliases fit best for:

- Short names for commands you **type repeatedly** in a terminal.
- **Fixed** sets of flags needing no per-argument inspection.
- Personal interactive shortcuts in `.bashrc` or equivalent interactive configs.

Aliases are unsuitable when logic requires "if missing argument, use a default directory," "if it's a path, check existence," "reorder parameters," "print Usage on error," or "return custom business error codes."

### 3.1. Aliases Do Not Have Their Own `$1`

**Example to avoid:**

```bash
alias greeting='printf "Hello %s\n" "$1"'
```

Running `greeting 'Minh An'` **does not create a parameter frame for the alias**. If `$1` expands at execution time, it reads the `$1` of the **enclosing shell or function**, not `'Minh An'`. In a normal interactive shell, `$1` may be empty or hold something completely unrelated, while `'Minh An'` still gets appended to the expanded command unexpectedly.

Write a function instead:

```bash
greeting() {
  if [ "$#" -ne 1 ]; then
    printf 'Usage: greeting NAME\n' >&2
    return 2
  fi

  printf 'Hello %s\n' "$1"
}

greeting 'Minh An'
```

Inside the function, `$#` reflects the **function call's** argument count, and `"$1"` holds the first argument with spaces intact.

### 3.2. Aliases Quickly Become Unreadable Mini-Scripts

Do not cram a mini-script into an alias:

```bash
# Hard to maintain, sensitive to alias expansion context:
alias complex='some_command | other_command; printf "done\n"'
```

When requirements involve multiple steps, per-step checks, and explicit errors, a descriptively named function is the right fit:

```bash
run_report() {
  if ! command -v some_command >/dev/null 2>&1; then
    printf 'error: some_command unavailable\n' >&2
    return 127
  fi

  some_command "$@"
}
```

`some_command` is an illustrative name, not a tool you are required to run. This function also shows **checking presence as one step**, while `"$@"` forwards arguments intact. In real deployments, also define how execution failures and output errors from the invoked program are handled.

## 4. Alias Expansion Happens When Bash Parses Syntax

A classic Bash trap: aliases expand **when Bash reads a command**, not like a function call at runtime.

```bash
alias demo='printf "alias demo\n"'
demo
```

In **interactive Bash**, this normally works. Yet **non-interactive** Bash disables alias expansion by default unless `shopt -s expand_aliases` is enabled. Even then, the alias must be **defined before the shell parses the command using it**.

```bash
shopt -s expand_aliases  # Bash only
alias demo='printf "alias demo\n"'
demo
```

This illustrates the setting; in real scripts, **never rely on aliases** for primary APIs or logic, because how Bash parses compound blocks can cause calls to resolve aliases differently than expected.

### 4.1. Defining and Using an Alias Inside the Same Compound Command

Example:

```bash
if true; then
  alias hello='printf "hello\n"'
  hello
fi
```

Because Bash parses the entire compound command before executing it, `hello` **is not recognized for alias expansion**, since the alias does not exist until the body starts running. That is why aliases are unreliable for script or function logic.

With a function defined before runtime execution:

```bash
hello() { printf 'hello\n'; }

if true; then
  hello
fi
```

Functions are looked up and invoked as commands at execution time, avoiding the "alias missing at parse time" problem.

### 4.2. Aliases Do Not Expand Arbitrary Words

Bash checks for aliases primarily in **command-name position** under applicable syntax—not by scanning and replacing matching words inside text strings or quotes. While special rules exist (e.g., an alias value ending with a space triggers alias expansion on the next word), those are specialized behaviors **never meant as a parameter API**.

Do not expect:

```bash
printf '%s\n' ll
```

to turn the argument `ll` into `ls -l`. That is data passed to `printf`, not a `ll` command name being resolved.

## 5. Functions: Positional Parameters Belong to the Call

Function syntax compatible with both POSIX `sh` and Bash:

```sh
function_name() {
  # commands to execute
  :
}
```

Braces `{ ...; }` enclose the body; `:` is a no-op command returning success. The `function name { ...; }` keyword form also exists in Bash, though it is **not mandatory POSIX `sh` syntax**.

Special parameters inside functions:

| Syntax | Meaning Inside Function |
| --- | --- |
| `$#` | Number of arguments passed to the function call |
| `$1`, `$2`, ... | First, second, ... argument |
| `"$@"` | Expands each argument as **a separate element** |
| `"$*"` | Joins all arguments into **one string**, normally using first character of `IFS` |
| `$?` | Exit status of the most recently completed command or pipeline |
| `shift` | Drops the first argument and shifts remaining arguments left |

### 5.1. Check Argument Count Before Reading `$1`

```bash
repeat_twice() {
  if [ "$#" -ne 1 ]; then
    printf 'Usage: repeat_twice TEXT\n' >&2
    return 2
  fi

  printf '%s\n' "$1" "$1"
}

repeat_twice 'two words'
```

Output:

```text
two words
two words
```

With `set -u` (*nounset*) enabled, reading `$1` when no argument was passed causes Bash to abort with an unbound-variable error. Therefore **check `$#` first**, or use `${1-}` when providing an explicit default.

### 5.2. Default Values When an Argument Is Omitted

```bash
greet_default() {
  if [ "$#" -gt 1 ]; then
    printf 'Usage: greet_default [NAME]\n' >&2
    return 2
  fi

  name=${1-'friend'}
  printf 'Hello, %s\n' "$name"
}

greet_default
greet_default 'Hanoi'
```

In `${1-'friend'}`, the default applies when `$1` is **unset**. If the caller passes an empty string (`''`), the empty string is kept. If empty strings should also fall back to the default, use `${1:-friend}`—which is a **different contract** and must be documented.

### 5.3. Functions Can Return Data and Status Separately

```bash
double_number() {
  if [ "$#" -ne 1 ]; then
    printf 'Usage: double_number INTEGER\n' >&2
    return 2
  fi

  case "$1" in
    ''|*[!0-9]*)
      printf 'error: non-negative integers only\n' >&2
      return 2
      ;;
  esac

  # Bash: 10# forces base-10 interpretation even for strings like 08.
  printf '%s\n' "$(( 2 * 10#$1 ))"
}
```

The function prints its result on **stdout** and uses `return` to report **success/failure**. `10#` is **Bash-specific** syntax preventing numbers like `08` from being parsed as octal. This remains illustrative; very large integers can overflow Bash arithmetic, so bound input ranges or use an arbitrary-precision tool for production.

**Never use `return 1234` to "return computed value 1234"**: exit codes carry different semantics and range limits (typically 0–255). Numbers can be large and strings can contain Unicode; print data to stdout or use appropriate structures/scopes.

## 6. Quoting: Why Functions Beat Alias Strings

When accepting arbitrary parameters, **per-argument boundaries** must be preserved. Suppose you receive:

```text
Argument 1:  "file with spaces.txt"
Argument 2:  ""
Argument 3:  "-n"
```

In Bash:

```bash
show_args() {
  local index=0
  local arg

  for arg in "$@"; do
    index=$((index + 1))
    printf 'arg[%d]=<%s>\n' "$index" "$arg"
  done
}

show_args 'file with spaces.txt' '' '-n'
```

Output:

```text
arg[1]=<file with spaces.txt>
arg[2]=<>
arg[3]=<-n>
```

`"$@"` expands into **one word per argument**, preserving even empty arguments. By contrast:

```bash
# UNSAFE for forwarding an argument list intact:
some_program $@
some_program "$*"
```

Unquoted `$@` undergoes **word splitting** and **pathname expansion**. `"$*"` collapses all arguments into a single word. Neither substitutes for `"$@"` when argument boundaries matter.

### 6.1. Wrapper Functions Forwarding Arguments

```bash
list_detailed() {
  command ls -l -- "$@"
}

list_detailed .
```

This Bash example targets systems whose `ls` supports `--`; `command` bypasses **functions of the same name** during lookup. However, `command ls` still searches `PATH`: it neither pins an absolute path nor guarantees a trusted binary. Across BSD/GNU systems, verify flag support too.

**Note:** if a wrapper only adds `-l` and needs no validation, `alias ll='ls -l'` may be plenty for interactive personal use. Functions become necessary when you need to **reject dangerous arguments, transform inputs, branch, or return custom error codes**.

### 6.2. The `eval` Trap

Never build a command string by concatenating arguments and passing it to `eval`:

```bash
# DO NOT DO THIS with untrusted data:
eval "grep -F $pattern $file"
```

`eval` makes the shell **re-parse variable contents as syntax**, turning data into commands, redirections, or command substitutions. Functions never need `eval` to accept parameters:

```bash
grep -F -n -e "$pattern" -- "$file"
```

With `grep` implementations supporting `--` (GNU/BSD grep), `-e` ensures a pattern starting with `-` stays a **search pattern**, and `--` ensures filenames starting with `-` are not parsed as options. Support for `--` varies across minimal POSIX/BusyBox utilities; verify when targeting stripped-down systems.

## 7. Functions Can Validate, Normalize, and Route Parameters

Choose a function whenever invocation requires decisions based on parameter **values** or **counts**.

### 7.1. Validating Required Parameters

```bash
print_prefix() {
  if [ "$#" -ne 2 ]; then
    printf 'Usage: print_prefix PREFIX VALUE\n' >&2
    return 2
  fi

  printf '%s: %s\n' "$1" "$2"
}

print_prefix 'service' 'api worker'
```

Output: `service: api worker`.

An alias can expand a name to `printf`, yet has no mechanism to ask **"did the caller pass two arguments?"** and print Usage with status `2`.

### 7.2. Accepting Variable Arguments with `shift`

```bash
prefix_each() {
  if [ "$#" -lt 2 ]; then
    printf 'Usage: prefix_each PREFIX ITEM...\n' >&2
    return 2
  fi

  local prefix=$1
  shift

  local item
  for item in "$@"; do
    printf '%s: <%s>\n' "$prefix" "$item"
  done
}

prefix_each LOG 'item one' '' '-flag'
```

Output:

```text
LOG: <item one>
LOG: <>
LOG: <-flag>
```

`shift` drops the first argument after saving it into `prefix`, leaving `"$@"` with only the `ITEM` list. The function accepts a prefix plus **any number of items** while preserving boundaries.

### 7.3. Accepting Options with `case`

```bash
say() {
  local mode=normal

  case "${1-}" in
    -u|--upper)
      mode=upper
      shift
      ;;
    -h|--help)
      printf 'Usage: say [-u|--upper] TEXT\n'
      return 0
      ;;
  esac

  if [ "$#" -ne 1 ]; then
    printf 'Usage: say [-u|--upper] TEXT\n' >&2
    return 2
  fi

  if [[ $mode == upper ]]; then
    # Converts ASCII a-z via tr; not general Unicode uppercasing.
    printf '%s\n' "$1" | LC_ALL=C tr 'abcdefghijklmnopqrstuvwxyz' 'ABCDEFGHIJKLMNOPQRSTUVWXYZ'
  else
    printf '%s\n' "$1"
  fi
}

say 'hello world'
say -u 'hello world'
```

Functions can **parse options, switch behavior, and check argument count**. Aliases have no such parser capability. Note this example only checks `-u`/`--upper` in position 1; supporting multiple flags, flexible ordering, `--`, or flag values requires a fuller parser.

### 7.4. `getopts` for Multiple Short Options

In POSIX `sh`/Bash, `getopts` parses **short options** for functions or scripts:

```bash
show_n_times() {
  local OPTIND=1
  local option count=1

  while getopts ':n:' option; do
    case "$option" in
      n) count=$OPTARG ;;
      :) printf 'error: -%s requires a value\n' "$OPTARG" >&2; return 2 ;;
      ?) printf 'error: invalid option -%s\n' "$OPTARG" >&2; return 2 ;;
    esac
  done
  shift "$((OPTIND - 1))"

  if [[ $count != 1 && $count != 2 ]] || (( $# != 1 )); then
    printf 'Usage: show_n_times [-n 1|2] TEXT\n' >&2
    return 2
  fi

  local i
  for ((i=0; i<count; i++)); do
    printf '%s\n' "$1"
  done
}

show_n_times -n 2 'hello'
```

`local OPTIND=1` is a **Bash-specific** way to ensure each function call starts parsing from index 1 without sharing `OPTIND` state with callers. `getopts` handles short options; it **does not natively parse** GNU-style long flags like `--format`. This example accepts only `1` or `2` and one `TEXT`, not arbitrary integers.

## 8. Complete Example: Function Searching a String in a File

Suppose you want a command taking **exactly two parameters**:

```text
search_text PATTERN FILE
```

Requirements:

- `PATTERN` is non-empty; search for a **literal string**, not a regex.
- `FILE` is a readable text file path; spaces and filenames starting with `-` must work.
- Print matching lines with line numbers on **stdout**; never print "Searching..." into the output stream.
- Print Usage/errors on **stderr**.
- Return `0` on match, `1` on no match, `2` on usage or invalid-input error; preserve other `grep` error codes so callers can diagnose them.

### 8.1. Bash Function

```bash
search_text() {
  local pattern file status

  if (( $# != 2 )); then
    printf 'Usage: search_text PATTERN FILE\n' >&2
    return 2
  fi

  pattern=$1
  file=$2

  if [[ -z $pattern ]]; then
    printf 'error: PATTERN must not be empty\n' >&2
    return 2
  fi

  if [[ ! -f $file ]]; then
    printf 'error: FILE is not an existing regular file: %s\n' "$file" >&2
    return 2
  fi

  # GNU/BSD grep: -e protects patterns starting with -, -- ends options.
  grep -F -n -e "$pattern" -- "$file"
  status=$?

  case "$status" in
    0|1) return "$status" ;;
    *)
      printf 'error: grep failed (code %s)\n' "$status" >&2
      return "$status"
      ;;
  esac
}
```

**Key design points:**

1. `local` declares variables **before running** `grep`, so it never masks the external command's exit status.
2. `"$pattern"` and `"$file"` preserve spaces, wildcards, and special characters in each argument.
3. `-F` searches literally; `-e "$pattern"` allows `PATTERN` to begin with `-`.
4. `-- "$file"` protects filenames starting with `-` when `grep` supports `--`.
5. `[[ -f $file ]]` is only a **preliminary check**. The file could change, vanish, or become unreadable before `grep` opens it; hence we preserve and handle **grep's actual error code**.
6. Never swallow `grep` exit `1`: **no match** is a meaningful state for the caller.
7. Error messages go to stderr; stdout is reserved for `grep`'s `N:line` output.

When targeting minimal POSIX `sh`/`grep`, **do not copy this snippet verbatim**: `local`, `[[...]]`, and `((...))` belong to Bash, and `--` support in external tools must be verified. Pick your runtime explicitly instead of pretending all shells and `grep` versions behave identically.

### 8.2. Practice Using Only a Temporary Directory

The snippet below assumes `search_text` is defined in the current Bash shell. It creates **test data files** inside a fresh directory:

```bash
(
  tmp="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$tmp"' EXIT

  file="$tmp/sample log.txt"
  printf '%s\n' \
    'INFO api ready' \
    'ERROR api timeout' \
    'ERROR worker disk' > "$file"

  printf '%s\n' '--- Matches ---'
  search_text 'ERROR' "$file"

  printf '%s\n' '--- No matches ---'
  if search_text 'CRITICAL' "$file"; then
    printf 'Match found\n'
  else
    status=$?
    if (( status == 1 )); then
      printf 'No matching lines\n'
    else
      printf 'Search error: %s\n' "$status" >&2
    fi
  fi
)
```

Typical output:

```text
--- Matches ---
2:ERROR api timeout
3:ERROR worker disk
--- No matches ---
No matching lines
```

`mktemp -d` and `trap` **avoid touching project files**; run only in environments supporting those commands after reviewing the code. `search_text` is a **shell function defined in the session**, so it can be called inside the `(...)` subshell spawned from that shell.

### 8.3. Preserving Exit Status After Logging

Do not write:

```bash
search_text 'ERROR' "$file"
printf 'Search finished\n' >&2
status=$?  # Status of printf, no longer search_text's status.
```

Capture the code immediately:

```bash
search_text 'ERROR' "$file"
status=$?
printf 'search_text returned code %s\n' "$status" >&2
```

In scripts with `set -e`, a command returning `1` outside an error-handling context aborts the script; use `if search_text ...; then ... else status=$?; ... fi` when `1` is an expected data branch.

## 9. Variable Scope, Side Effects, and `local` in Bash

Both aliases and functions live in the **shell environment**, yet functions can also create variables, change the current directory, edit `PATH`, or modify shell options:

```bash
change_here() {
  cd -- "$1" || return
}
```

When invoked in the **current shell**, `cd` alters the calling shell's working directory. That can be intentional (such as a directory-jumping helper), yet must be documented in the contract because external programs **cannot change a parent shell's working directory**.

### 9.1. `local` Prevents Overwriting Caller Variables

In Bash:

```bash
name='outside'

show_local() {
  local name='inside'
  printf 'Inside function: %s\n' "$name"
}

show_local
printf 'Outside function: %s\n' "$name"
```

Output:

```text
Inside function: inside
Outside function: outside
```

`local` in Bash prevents temporary function variables from clobbering same-named caller variables. Still, Bash applies **dynamic scoping** to `local` variables: inner functions can read a caller's local variable unless shadowed. Hence `local` is not identical to lexical scope in most programming languages.

**Portability note:** POSIX `sh` does not guarantee `local`; for truly portable libraries, avoid `local` or verify the target shell implementation.

### 9.2. Beware of `local output=$(command)`

A Bash pitfall:

```bash
bad() {
  local result=$(false)
  printf 'status=%s\n' "$?"
}
```

`false` fails inside command substitution, yet `local` is a builtin that succeeds, **masking the exit status** you wanted to inspect.

Fix:

```bash
good() {
  local result status

  result=$(false)
  status=$?

  printf 'status=%s\n' "$status"
  return "$status"
}
```

If the caller runs `set -e`, a standalone `result=$(false)` can exit before capturing `$?`. When failure is an expected branch, put the assignment inside `if result=$(some_command); then ... else status=$?; ... fi`.

### 9.3. Never Mix Data and Debug Messages

```bash
get_value() {
  printf 'debug: starting\n' >&2
  printf '%s\n' 'value'
}
```

When the caller runs:

```bash
value=$(get_value)
```

`value` captures only **stdout** (`value`), while debug output travels to stderr. If debug text went to stdout, it would enter the command substitution and break data comparisons.

**Principle:** treat functions as small APIs emitting data on stdout, errors/diagnostics on stderr, and exit statuses via `return`.

## 10. Functions and Parameters in Non-Interactive Scripts

In a Bash script, defining functions **before using them** provides reliable reuse without relying on alias expansion:

```bash
#!/usr/bin/env bash

print_summary() {
  if (( $# != 1 )); then
    printf 'Usage: print_summary TEXT\n' >&2
    return 2
  fi
  printf 'summary=<%s>\n' "$1"
}

print_summary 'job completed'
```

Running:

```bash
bash ./summary.sh
```

invokes the function normally because Bash parses and registers function definitions in the script. For aliases in scripts, Bash **disables alias expansion in non-interactive shells by default**; even with `shopt -s expand_aliases`, parse-before-run behavior inside blocks and functions causes surprises.

### 10.1. Do Function Definitions Exist in Child Processes?

Normally, a function declared in one Bash session **does not automatically exist** in an unrelated child Bash process:

```bash
my_local_helper() {
  printf 'In current shell\n'
}
```

Running an external script via `bash script.sh` starts a separate Bash process; that script must **define** or **source** its own functions. Bash supports `export -f` for functions, yet that is a Bash-specific mechanism carrying environment risks and surprises; **never use exported functions as your default library mechanism**.

### 10.2. Reusing Function Libraries via `source`

Suppose a project has a **trusted** file defining functions (illustrative; no file creation needed here):

```bash
# lib.sh
log_error() {
  printf 'error: %s\n' "$1" >&2
}
```

Calling script:

```bash
#!/usr/bin/env bash

# Use an explicit, controlled library path.
source ./lib.sh

log_error 'Missing configuration'
```

`source` is a Bash builtin; POSIX `sh` uses `.`. When sourcing, **every top-level statement in the library executes in the current shell**, not only function definitions. Therefore:

- Source only trusted files from access-controlled locations.
- Avoid silently mutating `PATH`, changing directory, installing traps, or writing to stdout at load time unless explicitly contracted.
- Prefer libraries that **only declare functions**, with zero top-level side effects.
- Resolve library paths relative to the actual project structure rather than relying on an accidental working directory.
- Avoid generic function names that shadow other commands.

`source ./lib.sh` depends on the **current working directory**, not automatically the script's directory. In real deployments, resolve relative paths, symlinks, and CI environments per project policy.

### 10.3. Enabling Aliases in Scripts Does Not Turn Them into Functions

```bash
shopt -s expand_aliases
alias gg='grep -n'
```

Even with alias expansion enabled, `gg` still has no dedicated parser, no `"$@"`, and no local `$1` parameter for "the call to `gg`." Using aliases for reusable script APIs couples behavior to parse timing and shell options, whereas functions support arguments naturally.

## 11. Distinguishing Functions, Aliases, Builtins, and Executables When Debugging

In Bash, multiple command kinds can share a name:

```bash
type -a ll
type -a grep
command -v grep
alias
```

Some commands produce useful output only after `ll` has been defined as an alias or function. Use `type -a` to see every resolution candidate; `command -v` can also return aliases, functions, or builtins rather than necessarily an executable file path.

### 11.1. Inspecting Definitions

```bash
alias ll
declare -f search_text
```

`alias ll` displays the alias replacement text (if defined). `declare -f` is a Bash builtin showing a function's definition in the current shell. When a name is undefined, those commands return nonzero; do not mistake that for a broken environment.

### 11.2. Avoid Shadowing External Programs

You can define a function named `grep`, though it easily creates hard-to-spot bugs:

```bash
# ILLUSTRATIVE ONLY, NOT RECOMMENDED:
grep() {
  printf 'custom grep\n'
}
```

From then on, calls to `grep` in that shell invoke your function instead of the real executable. To run the executable while bypassing shell functions of the same name in Bash:

```bash
command grep -F -e 'ERROR' -- ./demo.log
```

`command` bypasses **function** lookup for that call, yet **does not** lock down the executable path, permissions, or tool integrity. For high assurance, control both `PATH` and executable provenance.

### 11.3. Cleaning Up Temporary Aliases/Functions

```bash
unalias ll
unset -f search_text
```

Both commands **delete definitions in the current shell**. Never delete someone else's or system-configured aliases/functions just to experiment. To test colliding names safely, use a **subshell** `(...)` or temporary Bash process and prefix names so your active shell stays clean.

## 12. PowerShell: Aliases Are Alternate Command Names, Not Bash Strings

In PowerShell, an **alias** follows a different model from Bash: an alternate name points to **a single command name** (cmdlet, function, or executable), never an arbitrary command-text substitution like a Bash alias.

Example:

```powershell
Get-Alias
Get-Alias -Name dir -ErrorAction SilentlyContinue
```

`Get-Alias` lists active aliases; default aliases vary by version and OS.

### 12.1. `Set-Alias` Shortens Command Names

```powershell
Set-Alias -Name listItems -Value Get-ChildItem -Scope Local
listItems -Path .
```

The `listItems` alias maps to `Get-ChildItem`. Calling `listItems -Path .` forwards parameters to the **target cmdlet**. However, `Set-Alias` **cannot bake in** arguments like `-Recurse -File` the way a Bash text alias can.

Never write:

```powershell
# NOT how to declare an alias with pre-bound options:
Set-Alias -Name onlyFiles -Value 'Get-ChildItem -File'
```

`-Value` in `Set-Alias` expects a **command name**, not a parsed command line with `-File`.

### 12.2. PowerShell Functions Accept Named Parameters

```powershell
function Find-LogLine {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Pattern,

        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    Select-String -LiteralPath $Path -SimpleMatch -Pattern $Pattern
}

Find-LogLine -Pattern 'ERROR' -Path './app.log'
```

Functions use PowerShell **parameter binding**: callers pass named parameters, and PowerShell enforces type constraints, validation attributes, help metadata, pipeline input, and error-record streams natively. By default `Select-String` returns **MatchInfo objects**, not a byte stream like `grep -n`.

To extract plain text lines, select the property explicitly:

```powershell
Find-LogLine -Pattern 'ERROR' -Path './app.log' |
    ForEach-Object { $_.Line }
```

`Select-String` is normally **case-insensitive by default**, unlike standard Unix `grep`; pass `-CaseSensitive` if needed. When `Get-Item` or `Select-String` fails, Error stream diagnostics do not map 1:1 to Bash `$?`/exit codes.

### 12.3. Adding a Short Name for a PowerShell Function

You can build a function for the real logic and then map a short alias **to that function name**:

```powershell
function Get-DemoValue {
    param([string]$Name = 'world')
    "Hello, $Name"
}

Set-Alias -Name gdv -Value Get-DemoValue -Scope Local
gdv -Name 'Minh An'
```

Here the **function** handles parameter processing while the **alias** gives users a short command name—clean as long as it shadows no existing command and scope is managed properly.

### 12.4. PowerShell `$args` Is Not Bash `"$@"`

In PowerShell, functions declare parameters via `param(...)`, with `$args` holding unbound arguments depending on function declaration mode. This **differs in syntax and parsing rules** from Bash's `$1`, `$#`, and `"$@"`.

Prefer `param(...)` with explicit names and types for clear function APIs. Never translate `for arg in "$@"` literally into PowerShell.

## 13. CMD: DOSKEY Macros Are Neither Bash Aliases Nor Functions

In Windows Command Prompt, `doskey` defines **interactive command-line macros**:

```bat
doskey ll=dir /b $*
```

Depending on the CMD environment and console host, typing `ll` followed by arguments expands to `dir /b` plus the trailing arguments via **DOSKEY's special `$*` token**.

**Crucial distinction:** DOSKEY macros have placeholders `$1`–`$9` and `$*` for argument substitution. Therefore **never claim DOSKEY macros cannot reference arguments at all** like Bash aliases. Even so, DOSKEY macros are **not functions with local variables, parameter binding, `return` logic, or reusable script libraries**.

### 13.1. DOSKEY Macros Are Primarily for Interactive CMD

Example:

```bat
doskey greet=echo Hello $1
```

In interactive CMD supporting DOSKEY, the macro substitutes `$1`. However, DOSKEY macros expand inside the **interactive console input layer**, not as a uniform function mechanism inside `.bat`/`.cmd` files.

Never put console-only macros into **contracts for batch jobs, services, or CI runners**. Macro management, encoding, and console hosts vary across machines.

### 13.2. Batch Scripts Use `%1`, `%2`, `%*` Parameters

A `.cmd` file accepts parameters via batch argument tokens:

```bat
@echo off

if "%~1"=="" goto missing
echo Hello, %~1
exit /b 0

:missing
echo Usage: greet.cmd NAME 1>&2
exit /b 2
```

In batch, `%1` is the first argument, `%~1` strips surrounding quotes per CMD rules, and `%*` represents all batch arguments in CMD style. **Never equate `%*` with Bash `"$@"`**: boundary preservation, escaping, and special-character handling differ dramatically.

The batch snippet above assumes **simple, trusted names**. Interpolating arbitrary untrusted input into `echo %~1` can be unsafe if it contains `&`, `|`, `>`, `<`, `%`, `!`, or quotes; handling untrusted input requires extreme care in CMD or switching to PowerShell or a proper programming language.

### 13.3. `call :label` Acts as a Batch Subroutine

Inside a `.cmd` file:

```bat
@echo off
call :greet "Minh An"
exit /b %ERRORLEVEL%

:greet
if "%~1"=="" exit /b 2
echo Hello, %~1
exit /b 0
```

`call :greet` invokes the block at `:greet` with arguments, and `exit /b` returns to the caller with an exit code. This is a **batch subroutine**, not fully equivalent to shell or PowerShell functions regarding local variables, quoting, and error handling.

For scripts with complex parameters or Unicode/CSV/JSON data, never force logic into DOSKEY or macro strings.

## 14. Choosing Alias, Function, or Standalone Script?

Selection guide by goal:

| Need | Preferred Choice | Why |
| --- | --- | --- |
| Shorten `git status` in personal terminal | **Bash alias** | No parameter validation or reordering needed |
| Jump to a fixed project folder with a short command | Alias or function | Function if path checking or error logging is needed |
| Accept `PATTERN` and `FILE` while preserving spaces | **Bash function** | Has `$1`, `$2`, quoting, and validation |
| Accept `--format`, `--output`, `--dry-run` | Function or CLI script | Needs a parser and explicit error contract |
| Share logic across multiple scripts | **Function library** | Explicit function definitions; source trusted files |
| Run standalone from CI/cron/services with pinned version | **Standalone executable script** | Explicit shebang, dependencies, exit status, and runtime env |
| Rename a PowerShell cmdlet | **Set-Alias** | PowerShell aliases map command names |
| Need named parameters and type validation in PowerShell | **Function with `param`** | Parameter binding, help, and error streams |
| Type shortcuts in interactive CMD | **DOSKEY macro** | Fits console habits, not batch APIs |
| Reuse routines inside a `.cmd` file | **Batch subroutine / script** | Uses `call :label`, `%1`, and `exit /b` |

**Design note:** functions are not always better than aliases. When you only want an alias for an unchanging command, a function adds boilerplate and risks shadowing executables. Pick functions whenever **parameter logic or a stable invocation contract** is needed.

### 14.1. Quick Decision Tree

```text
Need a short name for a fixed command?
    |
    +-- Yes, interactive only, no parameter logic
    |       |
    |       +--> Bash alias / PowerShell alias / DOSKEY for that shell
    |
    +-- No, need validation, defaults, branching, multiple parameters
            |
            +--> Function in the corresponding shell
                    |
                    +-- Must be invoked standalone from CI / services?
                           |
                           +--> Standalone CLI script/program,
                                using internal functions as building blocks
```

A function inside a script is an **internal API**, whereas a standalone script or program is a **process API** with a shebang, permissions, stdout/stderr, and exit status. Distinguish both contract levels.

## 15. Parameter and Maintenance Pitfalls

### 15.1. Arguments Containing Spaces

```bash
inspect_path() {
  printf 'path=<%s>\n' "$1"
}

inspect_path 'directory with spaces'
```

`"$1"` preserves the value intact. Unquoted `$1` triggers word splitting and pathname expansion when forwarded to commands. For argument lists in Bash, always prefer `"$@"`.

### 15.2. Names Starting with `-`

When passing a path into an external command, `"$path"` **does not stop the target program from treating a leading `-` as an option**.

```bash
grep -F -e "$pattern" -- "$path"
```

Here `-e` protects the pattern and `--` marks end-of-options where `grep` supports it. Quoting and end-of-options address **two different layers**: shell splitting vs. the target utility's option parser.

### 15.3. Functions Mutating Caller Variables

```bash
counter=5

bad_update() {
  counter=99
}

bad_update
printf '%s\n' "$counter"   # 99 in the same shell
```

For internal variables, Bash functions should declare `local counter` and avoid mutating globals. Helpers like `cd_project` intentionally change cwd or `PATH` in the current shell; **in those cases, document the side effect explicitly**.

### 15.4. Functions Returning the Wrong Status Because of Trailing Logs

```bash
bad_status() {
  false
  printf 'tried\n'
}
```

Without `return`, the function's status comes from the trailing `printf`, returning `0` even though `false` failed. Save the code immediately:

```bash
good_status() {
  local local_status
  false
  local_status=$?
  printf 'task returned %s\n' "$local_status" >&2
  return "$local_status"
}
```

The second snippet declares the local variable **before** the main command and captures `$?` right after `false` fails. Logging afterward no longer erases the saved code.

### 15.5. Mistakenly Sourcing an Untrusted Library

Sourcing a file executes **all top-level code in that file inside the current shell**. Never use `source` as a lazy "text config reader" for untrusted files. Formats like CSV, JSON, `.env`, and text files need dedicated parsers; having `KEY=value` syntax never makes untrusted data safe shell code.

### 15.6. Aliases Shadowing Functions or Vice Versa

In interactive Bash, alias expansion happens at parse time and can rewrite a typed name into another command **before function lookup ever runs**. For instance, an alias sharing a function's name can trick you into executing the alias string when you thought you called the function.

Use `type -a name`, `alias name`, and `declare -f name` to inspect resolution in interactive sessions. Never rely on a generic precedence table without considering **when alias expansion runs**.

## 16. Testing Functions Like Small APIs

Test any function with parameter logic across these input categories:

| Test Case | Example | Expected Outcome |
| --- | --- | --- |
| Exact argument count | `greeting 'Minh An'` | Greeting on stdout, code `0` |
| Missing argument | `greeting` | Usage on stderr, code `2` |
| Extra arguments | `greeting a b` | Usage on stderr, code `2` |
| String with spaces | `'one two'` | Preserved as single argument |
| Empty string | `''` | Handled per contract, not dropped |
| String starting with `-` | `'-internal'` | Not converted into an unintended flag |
| Wildcards | `'*'` | Not expanded into filenames |
| Zero search matches | `search_text 'NO_MATCH' FILE` | Code `1`, empty stdout |
| Bad path | `search_text x missing.txt` | Code `2` or defined error code, stderr |
| Literal pattern with `.` | `search_text 'api.v1' FILE` | Matches literal dot only |
| Pattern starting with `-` | `search_text '-ERROR' FILE` | Treated as pattern, not option |
| Non-interactive script use | Define function and call | Works without enabling alias expansion |

### 16.1. Capturing Stdout, Stderr, and Exit Code

For accurate tests, never rely solely on combined terminal output:

```bash
(
  temp="$(mktemp -d)" || exit 1
  trap 'rm -r -- "$temp"' EXIT

  if greeting 'Minh An' > "$temp/out" 2> "$temp/err"; then
    status=0
  else
    status=$?
  fi

  printf 'status=%s\n' "$status"
  printf 'stdout:\n'
  cat < "$temp/out"
  printf 'stderr bytes: '
  wc -c < "$temp/err"
)
```

This touches files **only inside the freshly created temp folder**. If a function has real side effects (DB writes, filesystem changes, network calls), test against an isolated environment and mock data rather than live production resources.

### 16.2. Testing `"$@"` with Special-Character Inputs

```bash
show_args() {
  local index=0
  local arg

  for arg in "$@"; do
    index=$((index + 1))
    printf '%s=<%s>\n' "$index" "$arg"
  done
}

show_args 'one two' '' '*' '-n'
```

Output must contain **four lines**, preserving spaces, empty string, asterisk, and `-n` verbatim. If line counts shift or `*` turns into filenames, forwarding code is missing quotes.

## 17. Practice Exercises with Solutions

### Exercise 1 — When Is an Alias Enough?

You only want to type `gs` instead of `git status` in your personal terminal, passing any trailing arguments directly to `git status`.

**Answer:** a simple Bash alias:

```bash
alias gs='git status'
```

`gs --short` expands to `git status --short` when alias expansion is active. No function is needed when **no extra logic exists**, though never depend on this alias in non-interactive scripts.

### Exercise 2 — Why Doesn't `$1` Inside an Alias Work as Expected?

```bash
alias say_hi='printf "Hi %s\n" "$1"'
say_hi 'Lan Anh'
```

**Answer:** Bash aliases do not create a parameter frame. `$1` belongs to the enclosing shell or function, not `'Lan Anh'`. Write a function instead:

```bash
say_hi() {
  if (( $# != 1 )); then
    printf 'Usage: say_hi NAME\n' >&2
    return 2
  fi
  printf 'Hi %s\n' "$1"
}
say_hi 'Lan Anh'
```

### Exercise 3 — Will Aliases Expand in a Bash Script?

```bash
#!/usr/bin/env bash
alias aa='printf "hello\n"'
aa
```

**Answer:** not by default; **non-interactive Bash disables alias expansion**. While `shopt -s expand_aliases` enables it, parse-time ordering inside compound blocks still causes subtleties. For script logic, use `aa() { printf 'hello\n'; }`.

### Exercise 4 — Which Parameters Does Each Function Call Receive?

```bash
show() {
  printf 'count=%s; first=<%s>\n' "$#" "${1-}"
}
show 'one two' ''
```

**Answer:** `count=2; first=<one two>`. Both strings arrive as separate arguments even though the first has spaces and the second is empty.

### Exercise 5 — Forwarding Arguments Losslessly

**Requirement:** write a function printing each argument on its own line while preserving empty strings and literal `*`.

**Answer:**

```bash
show_each() {
  local item
  for item in "$@"; do
    printf 'item=<%s>\n' "$item"
  done
}

show_each 'two words' '' '*'
```

The loop runs **three times**. Unquoted `$@` or `"$*"` loses argument boundaries.

### Exercise 6 — Defaults: `${1-}` vs. `${1:-...}`

```bash
choose_name() {
  printf '<%s>\n' "${1-default}"
}
choose_name
choose_name ''
```

**Answer:** the first call prints `<default>`, the second prints `<>`. `-` falls back only when **unset**, preserving set empty strings. With `${1:-default}`, both unset and empty fall back to the default.

### Exercise 7 — Handling Values Starting with `-`

You want to search for the literal string `-ERROR` in a file named `-log.txt` using GNU grep.

**Suggested answer:**

```bash
grep -F -n -e '-ERROR' -- ./-log.txt
```

`-e` protects the pattern, `--` ends options, and `./-log.txt` also prevents the filename from looking like an option. Quoting protects spaces yet is **insufficient** to stop `grep` from parsing leading `-` as options.

### Exercise 8 — Which Code Does a Function Return After Logging?

```bash
task() {
  false
  printf 'ran\n'
}
task
printf 'rc=%s\n' "$?"
```

**Answer:** usually prints `rc=0` because the final `printf` succeeded. To preserve failure:

```bash
task_fixed() {
  local rc
  false
  rc=$?
  printf 'ran, code %s\n' "$rc" >&2
  return "$rc"
}
```

### Exercise 9 — Does `local output=$(false)` Reflect the Error Code?

```bash
bad() {
  local output=$(false)
  printf 'rc=%s\n' "$?"
}
```

**Answer:** in Bash, `local` can return `0` and mask the command substitution's error code. Better: `local output rc; output=$(false); rc=$?`—and under `set -e`, put the assignment inside `if` when failure is an expected case to handle.

### Exercise 10 — Why Does `search_text` Need Three Exit-Status Groups?

`search_text` in this lesson returns `0`, `1`, and other error codes depending on the outcome.

**Answer:** `0` means matches found; `1` means no lines matched while the search completed normally; `2` indicates wrapper usage/input validation failure. On other `grep` failures, the wrapper propagates `grep`'s error code. Callers can distinguish **empty results** from **execution errors** instead of lumping all nonzero codes together.

### Exercise 11 — When Should You Extract a Standalone Script File?

A function has grown `--help`, `--format`, network calls, file writes, and is invoked by CI and multiple hosts by command name.

**Answer:** extract a **standalone CLI script or program** with explicit interpreter and dependencies, a tested parser, and stable stdout/stderr/exit-status contracts. Functions can stay internal building blocks inside the script; aliases, if desired, remain purely interactive shortcuts.

### Exercise 12 — Is `source` Safe for Every File?

You receive an untrusted config file containing lines resembling `NAME=value` and consider `source`ing it for convenience.

**Answer:** no. `source` lets the shell **execute arbitrary commands** inside the file, including command substitutions and side effects—not passive data parsing. Use a dedicated format parser, restrict permissions, and verify provenance before treating any file as shell code.

### Exercise 13 — Can a PowerShell Alias Bake In `-Recurse`?

```powershell
Set-Alias -Name deep -Value 'Get-ChildItem -Recurse'
```

**Answer:** that is not a valid way to bind options onto a PowerShell alias. `Set-Alias` targets a **command name**. To hardcode `-Recurse`, write a function:

```powershell
function Get-DeepItems {
    param([string]$Path = '.')
    Get-ChildItem -LiteralPath $Path -Recurse
}
```

This accepts its own parameters and supports validation and exception handling.

### Exercise 14 — Is DOSKEY Like a Bash Alias Regarding `$1`?

```bat
doskey greet=echo Hello $1
```

**Answer:** no. DOSKEY macros **have `$1` placeholders** for interactive CMD arguments, whereas Bash aliases **have no private `$1` parameters**. Still, DOSKEY macros are not uniform functions or batch subroutines across `.cmd` files and services.

### Exercise 15 — Distinguishing Function Side Effects

```bash
move_here() {
  cd -- "$1" || return
}
```

**Question:** why can `move_here /tmp` change the current terminal's working directory while running an external `./move_here` executable normally cannot?

**Answer:** a function executes inside the **calling shell's context** (unless wrapped in a subshell), so `cd` mutates that shell directly. An external program runs in a child process and cannot directly change the parent shell's working directory. That makes `cd` a **side effect that must be documented**.

## 18. Key Takeaways

- **Bash aliases perform command-name/text substitution** at parse time, fitting interactive terminal shortcuts. They have no `"$@"`, `$#`, or `$1` for building parameter parsers.
- **Functions are the right choice for argument logic:** each call gets isolated positional parameters, supporting `if`, `case`, `shift`, and `getopts` for validation and routing.
- **Preserve data boundaries with `"$@"` and quoting.** Leading-`-` patterns/paths also require the target tool's end-of-options marker; never build command strings for `eval`.
- **Define stdout, stderr, and `return` cleanly.** Capture `$?` right after the command under test; distinguish success, empty results, and real errors.
- **`local` is a Bash convenience, not guaranteed by POSIX `sh`.** Avoid `local output=$(command)` masking status, and remember Bash functions can cause side effects in the current shell.
- **Non-interactive scripts must not depend on aliases.** Use functions and trusted sourced libraries; for standalone CI/service invocation, package as a CLI script with explicit interpreter and dependencies.
- **PowerShell aliases map command names, while functions use `param(...)` and object pipelines.** CMD DOSKEY macros have `$1`/`$*` placeholders yet are not functions; batch scripts use `call :label` subroutines.
- **Choose the simplest sufficient abstraction:** aliases for fixed interactive shortcuts, functions for parameterized logic, and standalone scripts/programs for independent process interfaces; test boundary inputs and shell states rather than eyeballing terminal output.
