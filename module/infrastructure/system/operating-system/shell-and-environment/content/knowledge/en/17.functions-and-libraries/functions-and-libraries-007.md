# Side Effects When Libraries Modify Variables, Options, or Directories

When reusing a file of shell functions via `source ./lib.sh`, the usual goal is **borrowing shared functions** without duplicating code. Yet `source` does more than "import function declarations": it **reads and executes every statement** inside the current shell itself. If the library resets `PATH`, enables `set -e`, changes directories with `cd`, or installs a `trap`, those changes keep affecting **the entire remainder of the script**. By the time one of your commands misbehaves, the root cause may lie in a library sourced far earlier.

This lesson belongs to the **Functions and Libraries** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, focusing on script structure, environment variables, shell options, paths, I/O streams, and exit codes. You will learn about side effects in Bash/POSIX shell libraries, how they differ from PowerShell and CMD, how to design APIs with clear boundaries, how to isolate state using subshells, and which checks fit CI/CD without mutating the caller's environment unnecessarily.

> **Key takeaway:** A library loaded into a shell is **live code running with that shell's privileges and state**, not a harmless list of function names. Mutate caller state only when the API contract permits; otherwise keep state local or run in an isolated environment.

## 1. What Is a "Side Effect" in a Shell Library?

A pure computational function takes arguments and emits results without mutating external state. By contrast, a shell library can **create or modify state that persists after the call**, or affect resources outside the process:

| Side-Effect Category | Example | Typical Impact |
| --- | --- | --- |
| Shell variables | `MODE=prod`, `unset MODE` | Later commands/functions read new values or lose variables |
| Environment variables | `export PATH=...` | Child processes spawned later inherit updated values |
| Shell options | `set -e`, `set -u`, `set -f` | Error handling, unset-variable checks, and globbing change |
| Bash `shopt` options | `shopt -s nullglob` | Unmatched patterns vanish from argument lists |
| Working directory | `cd /some/dir` | Relative paths in caller change meaning |
| `umask` and process limits | `umask 077`, `ulimit` | Default file permissions or resource limits change |
| `trap` | `trap '...' EXIT` | Caller's signal/exit handlers are replaced |
| Functions/aliases | `function deploy(){...;}` | Command meanings in caller change |
| Positional parameters | `set -- ...` | Current shell's `$1`, `$2`, `$@` can change |
| I/O and process lifecycle | `exec > logfile`, `exit 1` | Stdout target or shell lifetime changes |
| Files / external systems | `rm`, `mkdir`, file writes | Effects persist even when run in a subshell |

The last row is critical: **internal shell state** differs from **effects outside the shell**. A subshell can isolate variables or `cd`, yet it cannot undo deleting a file, sending an HTTP request, or creating an external account.

## 2. `source` and `.` Differ from Running a Library as a Program

These two invocations are **not equivalent**:

```bash
# Load into the currently running Bash shell:
source ./lib.sh
. ./lib.sh

# Spawn a child Bash process to execute the file:
bash ./lib.sh
```

In Bash, `source` and the dot command `.` execute the file inside the **current shell environment**. Running `bash ./lib.sh` launches a new Bash process; changes to variables, options, and directories in that child Bash normally **do not propagate back** to the parent Bash.

Consider an illustrative `lib.sh`:

```bash
# Illustrative contents of lib.sh:
LIB_MODE='debug'
cd /tmp || return 1
```

When **sourced**, both `LIB_MODE` and the caller's current working directory change. When run via `bash lib.sh`, those two changes stay inside the child Bash and vanish when it exits.

### 2.1. Scope Diagram

```text
Main script (Bash A)
  |
  +-- source lib.sh --------------> runs inside Bash A
  |                                 variables / cd / set / trap persist
  |
  +-- bash lib.sh ----------------> Bash B (separate process)
  |                                 B's internal state does not return to A
  |
  +-- ( source lib.sh ) ----------> subshell of A
                                    variables / cd / set are generally isolated
```

A sourced library has **no sandbox**. It runs with the exact filesystem permissions, environment variables, and command-invocation capabilities of the caller.

### 2.2. Even a Declared Function Can Cause Side Effects When Called

```bash
# Inside a library:
choose_workspace() {
  cd -- "$1" || return
}
```

Merely sourcing this file **does not change the directory yet**. Once the caller invokes `choose_workspace ./project`, however, the `cd` inside alters the caller's working directory. You must therefore evaluate **both import-time effects and call-time effects of every API**.

## 3. Shell Variables: A Shared Namespace Easy to Overwrite

At the top level of a sourced file, assignments like:

```bash
APP_MODE='debug'
count=0
unset OLD_VALUE
```

modify variables in the **calling shell**. A library can accidentally overwrite a variable the main script relies on.

Analysis-only example:

```bash
# main.sh
APP_MODE='production'
source ./common.sh
printf 'Mode: %s\n' "$APP_MODE"
```

If `common.sh` sets `APP_MODE='test'`, the caller prints `test`. This becomes a subtle bug when files are sourced across multiple layers.

### 3.1. Common Variable Names to Avoid in Libraries

Names like `status`, `result`, `input`, `count`, `mode`, or `temp` collide easily. In Bash libraries, use **meaningful prefixes** for module-level internal variables:

```bash
# Better to use namespaced names:
__acme_lib_initialized=1
ACME_LOG_LEVEL='info'
```

Prefixes do not make variables truly private. Bash **lacks isolated module namespaces** like many other languages; prefixing is solely a collision-reduction convention.

### 3.2. Variable Assignments in Functions and `local`

```bash
set_level() {
  level='debug'  # Without proper local declaration, may mutate an outer variable.
}
```

In Bash, without a local declaration, assigning inside a function can create or overwrite an outer variable. Use `local` inside **functions** for temporary state:

```bash
format_level() {
  local level=$1
  printf 'level=%s\n' "$level"
}
```

Bash's `local` is not a mandatory POSIX `sh` keyword, and top-level `local` is normally **invalid**. Never put `local temp=...` directly at the top of a library file that will be sourced at top level.

### 3.3. `readonly` Is Even Harder to Undo Than Regular Assignment

```bash
# Never place at library top level without an explicit contract:
readonly APP_MODE='production'
```

A `readonly` variable cannot normally be reassigned or unset in the same shell. If a sourced library marks a shared name `readonly`, the main script may be **unable to recover or adjust state**.

**Recommendation:** use `readonly` only for clearly owned, agreed-upon names; avoid treating it as a "private variable" mechanism since it locks the caller's namespace.

## 4. `export`, `PATH`, and Configuration Leaks to Child Processes

A shell variable and an **exported** variable are not the same:

```bash
LOCAL_MODE='debug'           # Normally stays inside the current shell
export EXPORTED_MODE='test'  # Child processes inherit via environment
```

When a library runs `export`, every child process spawned afterward **receives the updated value**. That can alter how external tools behave even if the main script never reads the variable directly.

### 4.1. Libraries Modifying `PATH` Are Sensitive Side Effects

```bash
# Possible library pattern, but requires an explicit contract:
PATH="/opt/acme/bin:$PATH"
export PATH
```

From that point onward, bare command invocations like `git`, `python`, `tar`, or `mytool` may resolve to different executables because lookup order changed. If an untrusted writable directory gets prepended **to the front of `PATH`**, you risk running an unintended binary.

| Way of Modifying `PATH` | Risk or Cost |
| --- | --- |
| Prepending to `PATH` | Can shadow system programs with new executables |
| Appending to `PATH` | Can alter lookup when a command was not previously found |
| Replacing `PATH` completely | Can make standard system commands unfindable |
| Adding relative directories or `.` | Depends on current directory; risks running untrusted binaries |
| Appending repeatedly on re-source | Duplicates `PATH` entries; harder to inspect and debug |

A safer API can **return the executable path** or let the caller manage `PATH`:

```bash
acme_tool_path() {
  printf '%s\n' '/opt/acme/bin/mytool'
}

# Caller decides whether to execute:
# tool=$(acme_tool_path) || exit
# "$tool" --version
```

For paths or values that could contain trailing newlines, command substitution also strips trailing LFs. For general data transport, use argument APIs or explicit data structures rather than arbitrary string printing.

## 5. `IFS` and Broadly Influential Environment Variables

`IFS` controls shell word splitting in specific contexts; `CDPATH` alters how `cd` searches directories; `GLOBIGNORE`, `BASH_ENV`, and `ENV` carry special roles depending on shell and execution mode.

A library might write:

```bash
# Avoid mutating IFS at module scope unnecessarily:
IFS=:
```

and cause subsequent `read`, `for`, or unquoted expansions in the main script to behave unexpectedly.

### 5.1. Scoping `IFS` to a Single Operation

Reading input line-by-line in Bash/POSIX shell:

```sh
while IFS= read -r line || [ -n "$line" ]; do
  printf '%s\n' "$line"
done < ./input.txt
```

Here `IFS=` applies only to **the `read` invocation**, without altering `IFS` for the rest of the library or caller. It also preserves leading and trailing whitespace on each line.

### 5.2. Never Source Untrusted Configuration Files

```bash
# INTENTIONALLY DISCOURAGED:
# source "$user_config"
```

A sourced configuration file is **shell code** capable of altering `PATH`, `IFS`, traps, or running arbitrary commands. For user-uploaded or partner-supplied configurations, use a data parser (INI, TOML, JSON, YAML per contract) rather than turning data into code via `source` or `eval`.

## 6. `set`: One Line in a Library Can Change the Caller's Error Rules

Many Bash scripts start with:

```bash
set -euo pipefail
```

That is a valid design choice **for a standalone executable script**, but placing it unconditionally at the top of a **sourced library** alters how the **calling script** handles errors from import time onward.

| Option | Effect Persisting in Caller |
| --- | --- |
| `set -e` or `set -o errexit` | Shell may exit in contexts where a command returns nonzero |
| `set -u` or `set -o nounset` | Referencing unset variables can trigger errors |
| `set -f` or `set -o noglob` | Disables pathname expansion |
| `set -o pipefail` | Pipeline returns nonzero status of rightmost failing stage |
| `set -x` or `set -o xtrace` | Prints expanded commands to stderr; risks leaking secrets |
| `set +e` | Disables `errexit` that the caller deliberately enabled |
| `set +u` | Disables unset-variable detection enabled by the caller |

**No "strict mode" is harmless to every caller.** Changing shell options can alter the meaning of statements far away from where the library was imported.

### 6.1. Example: `pipefail` Alters `&&` Branches

Suppose the caller runs with `pipefail` off, then sources a library containing:

```bash
# Hypothetical line inside a library:
set -o pipefail
```

Now:

```bash
false | true && printf 'Success\n'
```

no longer behaves as when `pipefail` was off: `false` returned nonzero, so the pipeline fails and the `&&` branch never runs.

Test in a child Bash process so you do not alter your interactive terminal:

```bash
bash -c '
  set +o pipefail
  false | true
  printf "before=%s\n" "$?"

  set -o pipefail
  false | true
  printf "after=%s\n" "$?"
'
```

Expected output: `before=0` and `after=1`.

### 6.2. `errexit` Does Not "Catch Every Error"

`set -e` has exceptions when commands appear in `if`/`while` conditions, `&&`/`||` lists, pipelines, and other contexts. Thus a library enabling `-e` does not merely make callers "safer"—it can make them **abort abruptly at some points and silently continue at others**.

Avoid placing `set -e` or `set +e` at the top level of shared libraries without an explicit contract. Run any experiments modifying `-e` inside a **subshell or child Bash process** so you do not close your interactive session.

### 6.3. `xtrace` Also Carries Security Risk

When `set -x` is active, the shell logs expanded commands to stderr. Any tool invocation passing a secret parameter can expose that secret in CI logs. Libraries must never enable `xtrace` across the entire calling shell; for debugging, use scoped logging that redacts secrets and restores state reliably.

## 7. `shopt`: Bash Modes Altering Expansion and Script Parsing

`shopt` is a Bash builtin controlling options **outside the standard `set -o` group**.

Example:

```bash
shopt -s nullglob
```

When `nullglob` is enabled, unmatched pathname patterns **vanish** from expansion results instead of remaining as literal pattern strings per default Bash behavior.

### 7.1. A Small Option Change Alters Element Counts

Run inside a subshell:

```bash
(
  shopt -u nullglob
  shopt -u failglob

  files=( *.unlikely-extension-demo )
  printf 'before=%d\n' "${#files[@]}"

  shopt -s nullglob
  files=( *.unlikely-extension-demo )
  printf 'after=%d\n' "${#files[@]}"
)
```

If no matching file exists, `before=1` (the literal pattern string) and `after=0` (an empty array). That is a major behavioral shift for callers relying on globs to locate files.

Notable options:

| Bash Option | Impact |
| --- | --- |
| `nullglob` | Drops unmatched pathname patterns |
| `failglob` | Raises expansion error when pattern matches nothing |
| `dotglob` | Allows ordinary patterns to match filenames starting with `.` |
| `globstar` | Changes the meaning of `**` in pathname expansion |
| `nocaseglob` | Enables case-insensitive glob matching |
| `extglob` | Enables extended pattern syntax in supporting Bash contexts |

When both `failglob` and `nullglob` are enabled, **`failglob` takes precedence** on unmatched globs in Bash. A library silently enabling these options can cause callers to skip files or fail on lines that previously worked.

### 7.2. Inspecting State Before Deciding to Change It

```bash
shopt nullglob failglob dotglob globstar
```

This prints option states, though note `shopt -p option` can return **nonzero when an option is off**, so scripts running `set -e` must not assume every query returns `0`.

**Best practice:** when an API requires `nullglob`, put that logic inside a **subshell-bodied function** or isolated scope rather than turning `shopt -s nullglob` on for every caller.

## 8. `cd`: Libraries Can Silently Alter Every Relative Path

A single line:

```bash
cd -- /tmp
```

running inside a sourced file or ordinary Bash function changes the caller's **current working directory**. This can cause:

- `./config.json` to point to a different file or cease to exist.
- Output commands to write into an unintended directory.
- Scripts invoking `./relative-tool` to fail to find the executable.
- CI pipelines to upload artifacts from the wrong directory.
- Subsequent commands using relative paths to fail or corrupt the wrong data.

### 8.1. Do Not Use `cd` Merely to Locate the Library's Directory

A library may need to reference data files alongside itself. **Do not** handle it like this:

```bash
# Never put at library top level:
# cd "$(dirname -- "${BASH_SOURCE[0]}")"
```

This changes the directory for the entire caller. Moreover, `BASH_SOURCE` is a Bash feature, not POSIX `sh`; resolving symlinks and relative paths requires an explicit policy.

If you only need to run one task from a specific directory:

```bash
acme_run_from_dir() (
  local target_dir=$1
  cd -- "$target_dir" || return 1
  printf 'Working in: %s\n' "$PWD"
  # Run only the commands needed here.
)
```

Parentheses `( ... )` after the function name define a **subshell function body** when invoked. `cd` inside does not alter the caller's current directory, though **filesystem effects** from inner commands still persist.

### 8.2. `CDPATH` Can Cause Surprises

When `CDPATH` is set, `cd` with a relative path can search directories unexpectedly and sometimes **print the resolved path to stdout**. If the function's stdout carries machine-readable data, an unexpected printed line corrupts the format.

Avoid relying on an unknown `CDPATH`. Use explicit paths, pass explicit arguments, or clear `CDPATH` locally when changing directories if needed. Never mutate the caller's `CDPATH` at library top level without a contract.

## 9. `umask`, `ulimit`, and Other Process States

`umask` controls **permission bits masked off when a process creates new files or directories**. If a sourced library runs:

```bash
umask 077
```

files created later by the caller get more restrictive default permissions. While sometimes good for privacy, it can prevent teammates or service groups from **reading artifacts** meant to be shared.

### 9.1. Inspecting and Scoping `umask` Properly

```bash
umask
```

A task creating a private file can use a subshell:

```bash
acme_create_private_output() (
  local output_file=$1
  umask 077
  printf '%s\n' 'sample private content' > "$output_file"
)
```

Changing `umask` in a subshell **does not alter the caller's `umask`**, yet the file created on the filesystem **still persists**. This example **creates or overwrites** the output file; run it only against your own test path.

### 9.2. `ulimit` and Resource Limits

A library might call `ulimit` to adjust resource limits for the shell and subsequent child processes. Not every limit can be **raised back up** by an unprivileged user (such as hard limits), and supported flags vary by OS and shell.

Therefore, **never assume every shell state can be restored with a simple assignment**. For tasks needing custom limits, run inside a well-bounded process/subshell; avoid top-level `ulimit` calls in shared libraries.

## 10. `trap`: A Library Can Overwrite the Caller's Exit Handler

In Bash/POSIX shell, `trap` registers handlers to run on signals or shell exit under supported rules. Example:

```bash
trap 'printf "cleanup from library\n" >&2' EXIT
```

If this runs inside a sourced file, it can **replace the caller's existing `EXIT` trap**. Consequences:

- The caller's cleanup handler may never run.
- Temporary files/resources remain uncleaned.
- The library's cleanup runs at an unexpected moment.
- A new trap can alter the observed exit code if handled poorly.

### 10.1. Inspecting Traps Without Modifying Them

```bash
trap -p EXIT
```

In Bash, `trap -p` displays the current handler definition. Do not copy that string into `eval` with untrusted input. "Chaining traps" generically is **non-trivial** because quoting, ordering, exit codes, reentrancy, and signal semantics must all be preserved.

### 10.2. Placing Traps Inside Isolated Tasks

```bash
acme_task() (
  trap 'printf "acme task cleanup\n" >&2' EXIT
  printf 'Task is running\n'
)
```

Here the trap belongs to the **subshell of that function call**, leaving the caller's `EXIT` trap untouched. Still, if the handler deletes files, sends external commands, or closes shared resources, those external effects **are not undone by the subshell**.

**Principle:** libraries should expose `acme_cleanup` so the caller **explicitly wires traps** as appropriate, instead of seizing trap ownership at module scope.

## 11. Functions and Aliases Are Shell State Too

A sourced file can define or overwrite functions:

```bash
deploy() {
  printf 'Deployment from library\n'
}
```

If the caller already had a function of the same name, the new definition **replaces `deploy`** from import time onward. This can be harder to spot than a variable collision because calls still look syntactically valid.

### 11.1. Namespace Function Names

```bash
acme_log_info() {
  printf 'INFO: %s\n' "$*" >&2
}

acme_validate_path() {
  [[ -e "$1" ]]
}
```

Prefixed names reduce collisions; they do not create real privacy. Once loaded, functions live in the caller's environment and can still be called or redefined by the caller.

**Note:** `"$*"` joins all arguments into a single string using the appropriate separator; whenever **individual argument boundaries** must be preserved, use `"$@"` instead of `"$*"`.

### 11.2. Aliases and Command Lookup

```bash
alias ll='ls -l'
```

Aliases substitute command names per shell rules; interactive and non-interactive Bash can **differ in alias expansion**. Importing aliases causes side effects and should never be relied upon as a stable script automation API.

For reusable functionality, prefer **clearly named functions**. To debug how a command name resolves:

```bash
type -a mytool
command -v mytool
```

`type` is a Bash builtin reporting functions, aliases, and `PATH` executables. `command -v` has its own per-shell semantics. Do not assume the two produce identical output formatting.

## 12. Positional Parameters, `return`, `exit`, and `exec`

Besides regular variables, the shell maintains special parameters:

- `$0`: program/shell name by context.
- `$1`, `$2`, …: positional parameters.
- `"$@"`: argument list preserving boundaries.
- `$#`: count of positional parameters.
- `$?`: completion status of the most recently executed command or pipeline.

A library can alter these values when sourced, especially if it uses `set --` or executes commands that update `$?`.

### 12.1. `set --` Is Not an Ordinary Local Variable Assignment

```bash
# INTENTIONALLY illustrative only; never scatter at library top level:
set -- apple banana
```

Inside a shell, `set --` replaces the positional parameter list of the active context. If sourced **without arguments**, a library calling `set --` can overwrite the caller's `$@`. In Bash, when `source file arg1 arg2` passes explicit arguments, the sourced file's positional parameters are set temporarily and restored per Bash rules; never rely on that detail to assume every `set --` is harmless across shells.

**Good design:** library functions accept arguments via their **invocation's `"$@"`** rather than mutating positional parameters at module scope.

```bash
acme_print_args() {
  local item
  for item in "$@"; do
    printf 'arg=<%s>\n' "$item"
  done
}
```

Use `"$@"` instead of `$*` or unquoted `$@` whenever arguments with spaces or glob characters must remain intact.

### 12.2. `return` and `exit` Have Different Effects

Inside a sourced file, `return N` normally stops **executing the sourced file** and returns status `N` to the caller. `exit N` can terminate the **calling shell itself**, since the sourced file runs inside that shell.

```bash
# Inside a sourced file, when signaling an import error:
if ! command -v some_dependency >/dev/null 2>&1; then
  printf 'ERROR: dependency unavailable\n' >&2
  return 2
fi
```

`some_dependency` is an illustrative name. This fits files **contracted as source-only**; if run directly as a standalone script, top-level `return` can fail. Make clear whether a file is a **sourceable library** or an **entry-point program**.

Never place `exit` at top level in a shared library to report import errors if the caller should still be able to handle the failure.

### 12.3. `exec` Can Even Replace the Shell's Lifetime

```bash
# Never place unconditionally at library top level:
# exec some_program
```

`exec some_program` **replaces the current shell process** with another program, so the calling script never executes lines after it. Forms like `exec >file` or `exec 2>file` do not replace the process, yet they **permanently redirect the caller's I/O descriptors**.

In libraries, avoid `exec` at module scope unless it is part of an **intentional, public API contract** (such as a function explicitly handing execution over to a target program).

## 13. Bash `local` Uses Dynamic Scoping, Not an Isolated Namespace

Many assume a variable declared `local` in Bash is visible to **only that single function**. Yet Bash uses **dynamic scoping** for local variables: nested function calls can see and even modify a **calling function's** local variable unless they create their own binding.

Run completely inside a child Bash process:

```bash
bash -c '
  state=global

  library_helper() {
    state=changed-by-helper
  }

  caller() {
    local state=caller-local
    library_helper
    printf "inside caller: %s\n" "$state"
  }

  caller
  printf "outside caller: %s\n" "$state"
'
```

Result:

```text
inside caller: changed-by-helper
outside caller: global
```

`library_helper` did not declare `local state`; it mutated the **nearest active binding** along the call stack—here `caller`'s local `state`. Once `caller` returned, the global variable remained unchanged.

### 13.1. Use `local` Inside Each Function for Its Own State

```bash
library_helper() {
  local state='helper-only'
  printf 'helper: %s\n' "$state"
}
```

Giving the helper its own `local` variable prevents overwriting `caller`'s `state` above. Still:

- `local` is scoped to **functions**, not a file-level library namespace.
- A function can intentionally update outer variables or use Bash's `declare -g` to set globals.
- Special variables like `IFS`, `PATH`, or `OPTIND` can interact with functions, loops, and external commands.
- Libraries whose functions call one another still need naming conventions and anti-collision contracts.

### 13.2. Techniques That "Look Local" Yet Are Not Always Safe

In Bash, writing:

```bash
local value=$(some_program)
```

allows the **`local` builtin's exit status** to mask an error code from the command substitution. When checking the exit code:

```bash
acme_collect_value() {
  local value

  if value=$(some_program); then
    printf '%s\n' "$value"
  else
    local code=$?
    printf 'ERROR: source failed (%d)\n' "$code" >&2
    return "$code"
  fi
}
```

`some_program` is a placeholder program; this shows the **status-checking structure**, not a ready-to-run command. Moreover, command substitution strips trailing newlines from output, so never use it as an API meant to preserve arbitrary binary or multi-line data intact.

**Lesson:** `local` helps limit **per-function effects** without automatically making file imports harmless.

## 14. Import-Time Effects and Call-Time Effects Must Be Separated

A good library file should perform **minimal work during import**—for example, defining only functions and namespaced constants—instead of switching directories or running tasks automatically.

Compare:

```bash
# Easy to cause side effects IMMEDIATELY ON IMPORT:
cd /opt/acme/project || return 1
umask 077
set -o pipefail

acme_run() {
  printf 'run\n'
}
```

with:

```bash
# Clearer approach: define only the API on import.
acme_run() (
  local project_dir=$1
  cd -- "$project_dir" || return 1

  umask 077
  set -o pipefail

  printf 'run in %s\n' "$PWD"
)
```

In the second version:

- `source` only registers the function definition in the caller.
- `cd`, `umask`, and `pipefail` change only inside the **subshell of an `acme_run` call**.
- The caller explicitly passes `project_dir`.
- Files written or external actions taken **inside the function** remain real; subshells do not roll them back.

### 14.1. When an API Is *Designed* to Change Directories

Sometimes a caller **wants** a function to change the working directory:

```bash
acme_enter_project() {
  local target=$1
  cd -- "$target" || return 1
}
```

That is not inherently bad design. What matters is **making the side effect explicit**: the function name and documentation must state clearly that it modifies the caller's `PWD`, document failure modes, and let the caller decide when to invoke it.

A name like `acme_enter_project` communicates intent far better than an ambiguous `acme_init` when the API mutates `PWD`.

## 15. Default Recommendation: Use Subshells to Isolate Internal State

When a library function only needs to perform work and emit data, a subshell-bodied function is a simple safeguard:

```bash
acme_scan_project() (
  local target=$1
  cd -- "$target" || return 1

  set -o pipefail
  shopt -s nullglob
  umask 077

  local f
  for f in ./*.txt; do
    printf '%s\n' "$f"
  done
)
```

Every `local`, `cd`, `set`, `shopt`, and `umask` here lives inside the **subshell environment**. After the call returns, none of those state changes apply to the caller.

**Understand the exact limits:**

| Action Inside Subshell | Typically Affects Caller After Subshell Exits? |
| --- | --- |
| Assigning shell variables | No |
| `cd` | No |
| `set -o pipefail`, `shopt -s nullglob` | No |
| `umask` | No |
| Installing a `trap` for the subshell | Does not overwrite caller traps |
| Writing/deleting files in shared directories | **Yes**, filesystem was modified |
| Calling network APIs or databases | **Yes**, external state changes persist |
| Spawning background processes | May continue affecting system past subshell lifetime |
| Writing data to stdout | **Captured/received by caller or pipe** |

`acme_scan_project` only prints filenames. When no files match, `nullglob` produces an empty list without forcing the caller to adopt `nullglob` globally.

### 15.1. Subshells Differ from Pipe Loops

Both `( ... )` and pipeline stages can run in separate environments, yet their **purpose** differs. Using an explicit subshell intentionally creates a state boundary; never rely on Bash happening to run a pipeline `while` loop in a subshell as a "safety sandbox," because details depend on `lastpipe` and job control.

### 15.2. Use Stdout for Data, Stderr for Diagnostics

```bash
acme_get_name() (
  local name='project-a'
  printf '%s\n' "$name"
)

if project_name=$(acme_get_name); then
  printf 'Chosen: %s\n' "$project_name"
else
  code=$?
  printf 'ERROR: library failed (%d)\n' "$code" >&2
  exit "$code"
fi
```

For APIs returning a simple name, stdout integrates smoothly. Make sure **stdout is never polluted with logs**. Send progress and error notices to stderr. When return payloads may contain newlines or NULs, command substitution is no longer a general transport; choose another API.

## 16. Wanting to Mutate the Caller: Document an Explicit State-Change Contract

Not every API can or should be "pure." Helpers like `activate_environment` or `enter_repository` exist precisely because the caller wants its environment updated.

A library contract should spell out:

| Question | What Must Be Documented |
| --- | --- |
| Does sourcing alter `PWD`? | Should be **no**, unless a special case demands it |
| Which functions alter `PWD` when called? | Exact function names and target paths |
| Does it alter `PATH` or export variables? | Variable names, values, ordering, and scope |
| Does it change `set`/`shopt`? | Exact options, before/after state, and restoration rules |
| Does it alter `umask` or `trap`? | Policy and cleanup ownership |
| What does each function write to stdout? | Pure data or progress/logs as well |
| What are the exit codes and errors? | When `0`, when nonzero, and how stderr is used |
| Can it be sourced repeatedly? | Whether idempotent or duplicates `PATH`/traps |
| Which shells are supported? | Bash version, POSIX `sh`, or PowerShell version |
| Are there external side effects? | Files created/overwritten, network, child processes |

**Pragmatic rule:** state **modified on request** differs from state **mutated by accident**. A library's job is to make side effects predictable, testable, and triggered only when the caller chooses.

## 17. When a Subshell Cannot Be Used: Save and Restore State Carefully

Some APIs must temporarily alter the **calling shell**—for instance, running commands in another directory while still updating variables in the same shell. In those cases, save the required state, run the task, and restore it afterward.

**However, restoring individual variables is not equivalent to a sandbox.** Some states have sticky attributes (`readonly`, export flags, complex traps, hard resource limits, overwritten functions/aliases), and mid-task failures can skip cleanup.

### 17.1. Pattern for Changing Directory and Restoring

```bash
acme_inspect_directory() {
  local target=$1
  local original_dir=$PWD
  local status

  if ! cd -- "$target"; then
    printf 'ERROR: cannot enter directory: %s\n' "$target" >&2
    return 2
  fi

  # A simple task in the new directory.
  if printf 'Directory: %s\n' "$PWD"; then
    status=0
  else
    status=$?
  fi

  # Restore even if the task returned nonzero.
  if ! cd -- "$original_dir"; then
    printf 'ERROR: cannot restore directory\n' >&2
    return 3
  fi

  return "$status"
}
```

This shows separating the **task's exit status** from the **restoration step's status**. Still, if the task calls `exit`, gets killed by a signal, or deletes the original directory, restoration may never run or may fail. Whenever possible, the **subshell** approach in Section 15 carries far lower risk.

### 17.2. Temporarily Setting an Environment Variable for a Single Command

Instead of:

```bash
export ACME_MODE=debug
mytool
# If you forget to unset, later commands still receive ACME_MODE=debug.
```

in Bash/POSIX shell, you can often scope a variable to **one command invocation**:

```sh
ACME_MODE=debug mytool
```

`mytool` is an illustrative program. For **external programs**, `ACME_MODE` enters that invocation's environment without mutating the caller's persistent global export state.

**Caution:** prefix assignments before **special builtins or shell functions** follow subtle POSIX/shell-specific semantics, so never guarantee they are "always temporary" across **every** command kind. When you need a rock-solid boundary around a group of commands, use a subshell:

```bash
(
  export ACME_MODE=debug
  mytool
)
```

### 17.3. Saving and Restoring `umask`

```bash
acme_write_private_demo() {
  local output_file=$1
  local old_umask
  local code

  old_umask=$(umask) || return 1
  umask 077 || return 1

  if printf '%s\n' 'private example' > "$output_file"; then
    code=0
  else
    code=$?
  fi

  umask "$old_umask" || return 3
  return "$code"
}
```

This deliberately scopes one small state change. It still **creates/overwrites a file** and does not guarantee restoration across all signals, `exit`, or unrecoverable states. Do not deploy this snippet as a high-assurance production library without specific requirements, testing, and interruption handling.

## 18. Why "Snapshotting the Entire Shell and Restoring It" Is Harder Than It Looks

Bash has no standard "save everything, source library, restore everything" command that cleanly reverts every piece of state.

| State | How Could It Be Saved/Restored? | Issues to Account For |
| --- | --- | --- |
| `PWD` | Save `$PWD`, `cd` back | Directory may be deleted; symlink vs. logical path |
| Regular variables | Save value and set/unset state | Must distinguish unset from empty; arrays/attributes |
| `export` flag | Track variable attributes | Restoring value does not restore all attributes |
| `readonly` | Usually **cannot be unset** in same shell | Hard or impossible to restore |
| `set` options | Print option flags | Parsing/evaluating and `errexit` have tricky semantics |
| `shopt` options | Query `shopt` | Some queries return nonzero when disabled |
| `trap` | `trap -p` / shell rules | Quoting, signals, cleanup, and invocation order |
| Functions and aliases | `declare -f`, `alias` in Bash | Name collisions, command types, portability |
| File descriptors and redirections | Save/dup descriptors | Leaks or accidentally closing active streams |
| Created/deleted files, network calls | Cannot be auto-restored | Requires separate transactions or compensation |

### 18.1. Empty Value vs. Unset Variable Are Two Distinct States

In Bash:

```bash
unset ACME_TOKEN
printf 'set? %s\n' "${ACME_TOKEN+x}"  # Empty string because unset.

ACME_TOKEN=''
printf 'set? %s\n' "${ACME_TOKEN+x}"  # Prints x because variable is set.
```

When restoring, if a variable was previously **unset**, assigning `ACME_TOKEN=''` fails to restore its old state; you must run `unset ACME_TOKEN` per contract. With `readonly`, arrays, or typed attributes, restoration gets even more complex.

### 18.2. Do Not Rely on `eval "$(set ...)"` as a Universal Recipe

You may encounter patterns using `set +o` or `shopt -p` to print restoration commands; some variants are **useful when applied carefully in Bash**, yet they vary across versions, command-substitution contexts, `errexit`, and output formatting. When a library might touch multiple states, better solutions are:

1. Design imports that **change no state** from the start.
2. Put operations needing custom options inside **subshells**.
3. If the caller must have state altered, require **explicit opt-in** in the API and document what needs restoring.
4. Test mid-execution failure paths, not just the happy path.

**Never source and then `eval` restoration from an untrusted file** hoping "restore" erases damage. Malicious code has already executed filesystem and network actions before restoration runs.

## 19. POSIX `sh`: `.`, Global Variables, and Portability Limits

In POSIX shell, the dot command:

```sh
. ./library.sh
```

reads and executes commands from a file inside the **current shell environment**. This is the counterpart of Bash's `source`, whereas **`source` is not a mandatory POSIX syntax**.

A portable library should not assume support for:

- `[[ ... ]]` or Bash arrays.
- `shopt`, `PIPESTATUS`, or `BASH_SOURCE`.
- Bash dynamic FD allocation `{fd}`.
- `local` as a required feature across all `/bin/sh`.
- `set -o pipefail` as guaranteed on every `sh`.

In many POSIX shells, variables assigned inside functions **affect the calling shell** unless that shell provides a proprietary local mechanism. Thus descriptive prefixes, subshell-bodied functions, and argument/stdout APIs remain essential techniques.

### 19.1. POSIX Functions with a Subshell Body

```sh
acme_print_dir() (
  target_dir=$1
  cd "$target_dir" || return 1
  printf 'Current: %s\n' "$PWD"
)
```

The `name() ( ... )` syntax defines a function whose body is a **subshell compound command** in shells supporting this POSIX construct. `target_dir` and `cd` are isolated to the call without changing the caller's directory.

**Caution:** file writes, network requests, or external system mutations still take real effect. Subshells isolate only shell state, not data or system resources.

### 19.2. Sourced Files Must Declare Their Target Shell

If a library uses Bash-only code, require **Bash** and source it only in Bash; never try to run it under `sh` by tweaking a few lines without testing every behavior. Any helper claiming POSIX `sh` support must be tested in CI under real target interpreters, especially regarding local variables, traps, and non-standard options.

## 20. PowerShell: Dot-Sourcing Can Also Alter Caller State

In PowerShell, the syntax:

```powershell
. .\common.ps1
```

uses the dot **dot-sourcing operator** followed by a script path. It runs the script inside the **current scope**, letting declared/assigned functions and variables persist in the caller.

Do not confuse it with:

```powershell
& .\common.ps1
```

`&` (the call operator) runs the script under its own script scope rules, without importing ordinary declarations into the caller's scope like dot-sourcing does.

### 20.1. Syntax Must Distinguish Whitespace

```powershell
. .\common.ps1  # Dot-source: dot, space, path
.\common.ps1    # Invoke script; does not use dot-sourcing operator
```

If `common.ps1` defines:

```powershell
$Mode = 'test'

function Get-AcmeStatus {
    'ready'
}
```

then dot-sourcing introduces `$Mode` and `Get-AcmeStatus` into the current scope. Ordinary script invocation follows different scoping rules, so the two operations are not interchangeable.

### 20.2. PowerShell Preferences, Environment, and Working Directory

A dot-sourced file can modify:

```powershell
$ErrorActionPreference = 'Stop'
$VerbosePreference = 'Continue'
$env:PATH = 'C:\Tools;' + $env:PATH
Set-Location -LiteralPath 'C:\Work'
```

These are **side-effecting** examples; running them as-is is discouraged because paths may not exist and `PATH` would change.

- `$ErrorActionPreference` alters cmdlet error behavior in the applicable scope.
- `$VerbosePreference` alters verbose message visibility.
- `$env:PATH` updates the PowerShell process environment, affecting command lookup for child programs.
- `Set-Location` changes the session/runspace current location, affecting relative paths.

Thus the principle **"library imports only declare APIs"** applies equally in PowerShell. Never dot-source an untrusted configuration file.

## 21. Where Is `Import-Module` Better Than Dot-Sourcing, and What Are Its Limits?

A PowerShell module (`.psm1`) normally maintains its own **module session state** for internal members while **exporting** selected functions/cmdlets/variables on a public interface.

```powershell
Import-Module -Name '.\AcmeTools.psm1'
Get-Command -Module AcmeTools
```

The example requires an existing module file. Importing a module **organizes namespaces and controls public exports** better than dot-sourcing everything into the current scope.

Still, **a module is not a sandbox**:

- Module-scope code still executes at import time.
- A module can access `$global:`, `$env:`, and external process resources.
- A module can call `Set-Location`, write files, edit the registry, launch programs, or send requests.
- External mutations are not reverted by `Remove-Module`.
- Exported members can still cause side effects when called.

### 21.1. Separating Import from Execution Inside a Module

Instead of doing real work at module top level, export named functions with explicit contracts:

```powershell
function Invoke-AcmeReport {
    param([Parameter(Mandatory)] [string] $Path)

    Get-Content -LiteralPath $Path -ErrorAction Stop |
        Measure-Object -Line
}

Export-ModuleMember -Function Invoke-AcmeReport
```

This `.psm1` template declares and exports one API; it **does not read any file** at import time. File reading occurs only when the caller invokes `Invoke-AcmeReport -Path ...`.

PowerShell versions and module manifests offer additional export/visibility controls; the snippet above covers the core model and does not replace full contract documentation for large modules.

## 22. PowerShell: Restoring Location and Preferences with `try/finally`

When a function must change directory temporarily, PowerShell offers `Push-Location`/`Pop-Location`:

```powershell
function Invoke-AcmeInspection {
    param([Parameter(Mandatory)] [string] $Path)

    Push-Location -LiteralPath $Path -ErrorAction Stop
    try {
        Get-ChildItem -LiteralPath '.' -File -ErrorAction Stop
    }
    finally {
        Pop-Location
    }
}
```

`try/finally` ensures `Pop-Location` runs even if commands in the body throw catchable exceptions. If `Push-Location` itself fails, the `try` block is never entered; the caller receives the error and handles it accordingly.

### 22.1. Temporarily Modifying an Environment Variable for One Task

```powershell
function Invoke-AcmeWithPath {
    param([Parameter(Mandatory)] [string] $ToolDir)

    $oldPath = $env:PATH
    try {
        $env:PATH = "$ToolDir$([System.IO.Path]::PathSeparator)$oldPath"
        # Run only commands approved by the caller.
        Get-Command -Name 'git' -ErrorAction SilentlyContinue
    }
    finally {
        $env:PATH = $oldPath
    }
}
```

This illustrates restoring `PATH` when the body finishes or throws. It is still not a hard sandbox: child processes spawned inside `try` **already inherited the temporary `PATH`**, and their external effects cannot be undone by restoring `$env:PATH`. If distinguishing an originally unset `PATH` from an empty one matters, handle variable existence explicitly per environment requirements.

### 22.2. `$global:`, `$script:`, and Preference Variables

In PowerShell, scope qualifiers can direct assignments away from local scope:

```powershell
# INTENTIONALLY illustrative only; never use as a hidden side effect:
$global:AcmeMode = 'debug'
```

A module can use `$script:` for module/script-scoped state; `$global:` affects session-wide global scope. Evaluating side effects therefore requires checking the **specific scope qualifier** of assignments, not just variable names.

When adjusting `$ErrorActionPreference` or similar preferences, prefer **per-cmdlet parameters** such as `-ErrorAction Stop` at call sites instead of overwriting caller preferences at module top level. When changing a preference is truly necessary, document its scope and restore it in `finally` if it could leak outside the task.

## 23. CMD: `CALL`, `SETLOCAL`, and Working Directory

In Command Prompt, a `.cmd`/`.bat` batch file can invoke another batch file via `CALL`:

```bat
@echo off
call "%~dp0common.cmd"
echo Mode after call: %ACME_MODE%
```

`%~dp0` normally expands to the directory containing **the current batch file**. If `common.cmd` executes `set "ACME_MODE=debug"`, that environment change persists in the same CMD session after `CALL` returns.

### 23.1. `SETLOCAL` and `ENDLOCAL`

```bat
@echo off
set "ACME_MODE=caller"

setlocal
set "ACME_MODE=inside"
echo Inside: %ACME_MODE%
endlocal

echo Outside: %ACME_MODE%
```

`SETLOCAL` creates a local scope for environment changes inside a batch file; `ENDLOCAL` restores the previous scope's environment per CMD rules. This is **not a sandbox** and does not revert modified files or sent requests.

**Easy pitfall:** inside parenthesized blocks in CMD, `%VAR%` references follow **early expansion** rules. Delayed expansion with `!` can alter data containing `!`. Never apply Bash quoting intuition to CMD.

### 23.2. `PUSHD` and `POPD`

```bat
@echo off
pushd "C:\Work"
if errorlevel 1 (
  echo Cannot enter directory 1>&2
  exit /b 2
)

rem Commands that need C:\Work go here.

popd
```

`PUSHD` saves the previous directory for `POPD` to restore. If the batch exits before hitting `POPD`, the directory may not be restored. UNC paths, drive letters, and path permissions also depend on Windows rules.

`exit /b` normally exits the batch context, whereas `exit` can close the CMD session itself. Never blindly call `exit` inside batch libraries invoked by callers.

## 24. Diagnostic Workflow for Post-Import Side Effects

When script behavior changes after loading a library:

1. **Identify the load mechanism:** Bash `source`/`.`, PowerShell dot-source or `Import-Module`, CMD `CALL`.
2. **Identify the timing:** did the change happen immediately on import or when calling an API?
3. **Compare before and after state:** `PWD`, `PATH`, `IFS`, `umask`, `set`, `shopt`, traps, functions/aliases, and preferences.
4. **Determine scope:** caller, subshell, child process, or module session state?
5. **Check exit codes and stdout/stderr:** was an error masked by `||`, a pipe, or a log command? Did importing emit unexpected output?
6. **Check external effects:** files, processes, permissions, network, shared resources.
7. **Test repeated imports:** do `PATH` or traps duplicate, or do variables get overwritten?
8. **Reproduce safely:** use a least-privilege test environment and non-sensitive data.

### 24.1. Observing Bash State in a Child Process

Run only against **trusted libraries** you are authorized to test:

```bash
bash -c '
  printf "Before PWD=%s\n" "$PWD"
  printf "Before PATH=%s\n" "$PATH"
  printf "Before IFS=%q\n" "$IFS"
  printf "Before umask=%s\n" "$(umask)"
  set -o | grep -E "^(errexit|nounset|noglob|pipefail)[[:space:]]"
  shopt nullglob failglob
  trap -p EXIT

  source "$1"

  printf "After PWD=%s\n" "$PWD"
  printf "After PATH=%s\n" "$PATH"
  printf "After IFS=%q\n" "$IFS"
  printf "After umask=%s\n" "$(umask)"
  set -o | grep -E "^(errexit|nounset|noglob|pipefail)[[:space:]]"
  shopt nullglob failglob
  trap -p EXIT
' bash ./trusted-lib.sh
```

`trusted-lib.sh` is an example filename. `printf '%q'` is Bash-specific, not required POSIX `sh`; `shopt` can return nonzero when an option is off. If the library calls `exit` or enables `set -e` and later hits an error, the child Bash may abort **before printing the `After` section**.

**Note:** a child Bash isolates variables, `cd`, and shell options from your terminal, yet it **does not isolate the filesystem or network**. Test untrusted libraries inside a true least-privilege sandbox/container, never merely a subshell.

### 24.2. Checking Variable Presence, Not Just Empty Strings

```bash
unset ACME_MODE
printf 'Before: %s\n' "${ACME_MODE+x}"

ACME_MODE=''
printf 'After: %s\n' "${ACME_MODE+x}"
```

`Before` prints empty; `After` prints `x`. When restoring a variable, distinguish **unset** from **set to empty string**. Restoring `export`, `readonly`, and array attributes is harder still.

In PowerShell, inspect partial state with:

```powershell
Get-Location
Get-Item Env:PATH
Get-Variable ErrorActionPreference,VerbosePreference
Get-Module
```

These commands reveal only **part of the state**. `Get-Module` does not prove a module caused no filesystem or network side effects.

## 25. Low-Side-Effect Bash Library Pattern

A template where **import only declares APIs** and **calls perform actual work**:

```bash
# acme-lib.sh — Bash-only.
# No cd, set -e, shopt, umask, or PATH mutations at top level.

acme_log_error() {
  printf 'ERROR: %s\n' "$*" >&2
}

acme_count_records() (
  local input_file=$1

  if [[ ! -f "$input_file" || ! -r "$input_file" ]]; then
    acme_log_error "Cannot read input: $input_file"
    return 2
  fi

  awk 'END { print NR }' "$input_file"
)

acme_run_in_directory() (
  local target_dir=$1
  shift

  cd -- "$target_dir" || return 2
  "$@"
)
```

Caller example, run only when the library and input actually exist:

```bash
#!/usr/bin/env bash

source ./acme-lib.sh || exit 2

if count=$(acme_count_records ./events.log); then
  printf 'Records: %s\n' "$count"
else
  code=$?
  acme_log_error "Counting failed with code $code"
  exit "$code"
fi
```

**Expected contract:**

- Importing adds only three `acme_`-prefixed functions without altering `PWD`, `PATH`, `IFS`, or shell options.
- `acme_count_records` writes the count to stdout on success; errors go to stderr with nonzero status.
- `acme_run_in_directory` preserves argument boundaries via `"$@"` without changing the caller's `PWD`.
- Real tasks can still write files or access the network if the API adds such actions; subshells do not undo them.
- `source ./acme-lib.sh` resolves relative to **the caller's current directory**, not automatically relative to the main script's directory. Production systems must resolve import paths explicitly and verify trusted files.

### 25.1. Repeated Imports and Idempotency

A library should specify whether sourcing it twice is safe. If top level contains:

```bash
# Pattern prone to duplication:
PATH="/opt/acme/bin:$PATH"
export PATH
```

then after two imports, `/opt/acme/bin` appears twice. Checking `PATH` must match **whole path components**, not substrings (because `/opt/tool` matches inside `/opt/tool-old`).

If a "load-once" mechanism is needed, use a clearly named **guard** and account for fresh sessions, reloads, and callers modifying the guard variable. Declaration-only imports are far easier to keep idempotent than initialization-heavy imports.

## 26. Testing Side Effects in CI/CD

A smoke test can import the library **in a child Bash process** and compare states promised unchanged by the contract:

```bash
#!/usr/bin/env bash

library_path=${1:-./acme-lib.sh}

bash -c '
  # Test in a separate process to keep the test runner shell unchanged.
  set +o errexit
  set +o nounset
  set +o pipefail

  before_pwd=$PWD
  before_path=$PATH
  before_ifs=$IFS
  before_umask=$(umask)

  if source "$1"; then
    :
  else
    code=$?
    printf "FAIL: library import returned %d\n" "$code" >&2
    exit "$code"
  fi

  [[ "$PWD" == "$before_pwd" ]] || exit 10
  [[ "$PATH" == "$before_path" ]] || exit 11
  [[ "$IFS" == "$before_ifs" ]] || exit 12
  [[ "$(umask)" == "$before_umask" ]] || exit 13

  printf "PASS: selected caller state unchanged\n"
' bash "$library_path"
```

This is a **bounded check**, not a comprehensive safety proof:

- It checks only four states, not every `set`, `shopt`, trap, function, alias, descriptor, export attribute, or external system resource.
- If importing calls `exit`, the child Bash exits early; the runner must treat nonzero status or a missing `PASS` line per test rules.
- If importing accidentally runs `set +e` or mutates other options, this script may miss it; add assertions for every property the library promises not to touch.
- If the library **intentionally** exposes a variable or function, that difference is expected; compare against **the contract**, rather than treating every change as a bug.
- A child Bash does not restrict file/network privileges. Testing untrusted libraries requires a **least-privilege sandbox/container** without production credentials.

### 26.1. Cases to Include in Your Test Suite

- Caller has `set -e`/`set -u` enabled before import.
- `nullglob`/`failglob` tested both enabled and disabled.
- `PWD` contains spaces; library does not change directory unexpectedly.
- `PATH` differs between laptop and CI runner; no unexpected binary takes precedence.
- Sourcing twice does not duplicate `PATH` or overwrite traps repeatedly.
- Caller already defines a function/alias named close to the API.
- API invoked with paths containing spaces, glob characters, and leading `-`.
- API returns nonzero mid-execution; caller receives exact code and stderr.
- Output file is unwritable; no partial output is published.
- Runtime permissions, shell, and version differ from the dev laptop.
- Library never enables `set -x` causing secrets to leak in logs.

**Operational conclusion:** each test must answer a concrete question about **permitted vs. forbidden effects**. Never test only that a library "sources without error," because the hardest bugs strike in **commands running after import**.

## 27. Practice Exercises and Answers

Run these exercises inside a **child Bash/subshell** or analyze them on paper to avoid mutating your terminal session. Use only trusted library files and test data.

### Exercise A — Variable Assigned in the Same Shell

```bash
bash -c '
  MODE=caller
  MODE=library
  printf "MODE=%s\n" "$MODE"
'
```

**Answer:** `MODE=library`. When a library is sourced into the same shell, top-level assignments overwrite the caller's values.

### Exercise B — Does a Child Process Mutate the Parent's Variable?

```bash
bash -c '
  MODE=caller
  bash -c "MODE=library"
  printf "MODE=%s\n" "$MODE"
'
```

**Answer:** the parent shell retains `caller`; child Bash variable assignments do not propagate upward to the parent shell.

### Exercise C — Function with `cd` Affecting the Caller

```bash
bash -c '
  f() { cd / || return 1; }
  f
  printf "PWD=%s\n" "$PWD"
'
```

**Answer:** the current child Bash changes `PWD` to `/` when `cd` succeeds. If a similar function is sourced and called in a main script, the main script's directory changes too.

### Exercise D — Function Using a Subshell

```bash
bash -c '
  before=$PWD
  f() ( cd / || return 1; )
  f
  if [[ "$PWD" == "$before" ]]; then
    printf "PWD preserved\n"
  fi
'
```

**Answer:** `PWD preserved`. Variable and directory changes inside `( ... )` do not alter the calling Bash's `PWD`.

### Exercise E — `pipefail` Changing Exit Codes

```bash
bash -c '
  set +o pipefail
  false | true
  printf "before=%s\n" "$?"

  set -o pipefail
  false | true
  printf "after=%s\n" "$?"
'
```

**Answer:** typically `before=0` and `after=1`. If a library enables `pipefail` on import, `&&`/`||` branches in the caller can change behavior.

### Exercise F — `nullglob` Dropping Unmatched Patterns

```bash
bash -c '
  shopt -u nullglob failglob
  a=( *.unlikely-ext-demo )
  printf "before=%d\n" "${#a[@]}"

  shopt -s nullglob
  a=( *.unlikely-ext-demo )
  printf "after=%d\n" "${#a[@]}"
'
```

**Answer:** with no matching files, `a` initially holds one literal pattern string and then becomes an empty array. Hence `before=1` and `after=0`. Changes in the child Bash do not affect the parent Bash.

### Exercise G — Dynamic Scoping of `local`

```bash
bash -c '
  change() { shared=changed; }
  outer() {
    local shared=original
    change
    printf "%s\n" "$shared"
  }
  outer
'
```

**Answer:** prints `changed`. `change` lacks its own binding, so it mutates `outer`'s local `shared` under Bash dynamic scoping.

### Exercise H — `readonly` Is Not "Private"

A library has a top-level line:

```bash
# Hypothetical content; do not source in a real shell:
# readonly MODE=production
```

**Answer:** the caller becomes unable to reassign or unset `MODE` in that shell. `readonly` creates no private library namespace and is hard to revert.

### Exercise I — `return` and `exit` Behave Differently When Sourced

A library calls `exit 7` to report a missing dependency. What happens if the main script sourced that file?

**Answer:** `exit` can terminate **the sourcing script itself**, preventing any subsequent lines in the caller from running. In a source-only library, `return 7` stops sourcing the library and passes the status back to the caller to handle; note that a directly executed file has different `return` semantics.

### Exercise J — Why Is `set -x` in a Library Risky?

A library enables `set -x` at top level, and the caller later invokes a program with a token in its arguments.

**Answer:** `xtrace` prints expanded commands/arguments to stderr, leaking the token into CI logs. Libraries must never turn on session-wide tracing without a strict security contract and scoped bounds.

### Exercise K — Sourcing Twice Can Duplicate `PATH`

Suppose a library contains:

```bash
# Example of module-scope effect:
# PATH="/opt/acme/bin:$PATH"
```

**Answer:** after two `source` calls, `/opt/acme/bin` appears twice. Libraries need idempotency rules, should avoid mutating `PATH` silently, or should provide an explicit initialization function.

### Exercise L — Moving `cd` into a Subshell

A library has:

```bash
scan() {
  cd "$1" || return 1
  printf 'Scanning: %s\n' "$PWD"
}
```

Rewritten:

```bash
scan() (
  cd "$1" || return 1
  printf 'Scanning: %s\n' "$PWD"
)
```

**Answer:** the second version preserves the caller's `PWD`. If you add file creation/deletion inside, those changes **still persist** on the filesystem.

### Exercise M — PowerShell Dot-Sourcing and Call Operator

```powershell
. .\common.ps1
& .\common.ps1
```

**Answer:** the dot with whitespace **dot-sources** the file into the current scope, whereas `&` runs the script in its own scope per PowerShell rules. Both can execute code that writes files or makes requests; they differ in how ordinary variable/function scope is handled.

### Exercise N — Do PowerShell Modules Automatically Isolate the Filesystem?

A `.psm1` exports only one function, yet top-level code calls `Set-Location`, modifies `$env:PATH`, and creates a file.

**Answer:** no. Module session state organizes names and scoping; it **does not sandbox** external effects. Importing already changed location/environment and wrote the file.

### Exercise O — Does CMD `SETLOCAL` Roll Back Deleted Files?

```bat
@echo off
setlocal
set "MODE=temp"
rem Some other command modifies an external file.
endlocal
```

**Answer:** `ENDLOCAL` restores CMD environment state for that scope; it **does not undo** file modifications or deletions. Protecting data requires separate backups, transactions, or rollback plans.

### Exercise P — Can You Restore Everything Just by Reassigning `PATH`?

A library overwrote a file, declared a `readonly` variable, replaced `trap EXIT`, and altered `PATH`.

**Answer:** no. Restoring `PATH` reverts only **one** piece of state. The overwritten file needs data recovery; `readonly` usually cannot be removed; traps require special handling. Designing low-impact imports upfront is far safer than trying to repair everything post-import.

## 28. Self-Check Questions

1. **Why isn't `source lib.sh` just importing function names?** Because it executes every statement in the file inside the current shell.
2. **How does `bash lib.sh` differ from `source lib.sh`?** Child Bash runs the file in a separate process without altering the caller's variables, `PWD`, or options.
3. **Does defining a function at import time immediately change `PWD`?** Not if only declared; a `cd` inside alters `PWD` when an ordinary function is called.
4. **Why is a module-scope variable named `status` error-prone?** It can overwrite a caller variable of the same name.
5. **Does Bash `local` give a function an isolated private namespace?** No; local variables use dynamic scoping across inner function calls.
6. **What problem can top-level `readonly` in a library cause?** It prevents callers from reassigning or unsetting that variable name normally.
7. **Who is affected by `export PATH=...`?** The current shell and the environment of child processes spawned afterward.
8. **Why is prepending an untrusted directory to `PATH` dangerous?** That directory's executable can take precedence when the caller invokes bare command names.
9. **What does `IFS` affect?** Word/field splitting rules in shell contexts that consult `IFS`.
10. **Does `set -o pipefail` in a library affect pipelines after import?** Yes, if executed in the same Bash shell.
11. **Does `set -e` from a library guarantee every failure is caught?** No; `errexit` has many context-based exceptions.
12. **Why must `set -x` be tightly controlled?** It can expose sensitive arguments via stderr traces.
13. **How does `shopt -s nullglob` affect unmatched globs?** Unmatched patterns are removed from the expansion result list.
14. **Can `cd` in a normal Bash function change the caller's directory?** Yes.
15. **What can module-scope `umask 077` affect?** Default permissions on subsequently created files and directories.
16. **Can `trap ... EXIT` during `source` overwrite the caller's handler?** Yes.
17. **How do `exit` and `return` differ in a sourced file?** `exit` can terminate the calling shell; `return` exits the sourced file or function per context.
18. **Can `set --` in a library affect positional parameters?** Yes, depending on context and how the file was sourced.
19. **What does a Bash function with a `( ... )` body achieve?** Isolates internal shell-state changes like variables, `cd`, `set`, and `shopt`.
20. **Does a subshell automatically undo deleted files?** No.
21. **If a library needs to mutate caller state, what must its API do?** Explicitly publish which state changes, when, in what scope, error codes, and restoration rules.
22. **Why is snapshotting an entire shell hard?** Attributes, traps, descriptors, and resource limits are difficult or impossible to invert cleanly.
23. **Does POSIX `sh` guarantee `shopt`, `BASH_SOURCE`, or `local`?** No.
24. **Which scope does PowerShell dot-sourcing affect?** The current scope.
25. **Is PowerShell `Import-Module` a sandbox?** No; module code still affects the session and external resources.
26. **What are `Push-Location`/`Pop-Location` for?** Stack-based directory restoration when temporary location changes are required.
27. **Is `SETLOCAL` in CMD a filesystem rollback?** No; it scopes CMD environment variables.
28. **If sourcing twice duplicates `PATH`, what should you do?** Make imports idempotent or move `PATH` updates into an explicitly called API.
29. **Before sourcing an untrusted library, is a subshell sufficient?** No; subshells do not block file or network side effects.
30. **What is the primary criterion for judging a library safe for callers?** Clear contracts and tests proving state changes only within permitted boundaries.

## 29. Checklist When Designing, Loading, or Calling Shell Libraries

- [ ] Have I identified whether the library targets **Bash**, POSIX `sh`, PowerShell, or CMD, and its minimum version?
- [ ] Have I distinguished **import-time side effects** from **call-time side effects** for each API?
- [ ] At import time, does the file only declare needed functions/APIs without auto-running business tasks?
- [ ] Did I avoid overwriting generic module-scope names like `status`, `mode`, `count`, or `result`?
- [ ] Do internal Bash variables use `local` inside functions while accounting for **dynamic scoping**?
- [ ] Did I avoid `readonly` on names that might belong to the caller unless contracted?
- [ ] Have all changes to `PATH`, `IFS`, `CDPATH`, environment, and executable lookup order been identified?
- [ ] Did I avoid prepending `.` or untrusted paths to `PATH`?
- [ ] Did I check whether the library modifies `set -e`, `set -u`, `set -f`, `pipefail`, or `set -x`?
- [ ] Did I check whether `nullglob`, `failglob`, `dotglob`, or other `shopt` flags are altered?
- [ ] Did I avoid calling `cd` at library top level to change `PWD` silently?
- [ ] Did I use subshells or explicit restoration when a task needs temporary directory changes?
- [ ] Did I check whether `umask`, `ulimit`, or resource limits are modified?
- [ ] Did I avoid overwriting the caller's `trap EXIT` or signal handlers?
- [ ] Did I avoid function/alias names colliding with caller names or existing executables?
- [ ] Did I distinguish `return`, `exit`, and `exec` inside sourced files?
- [ ] Did I avoid mutating `$@`/`$1` via `set --` outside the contract?
- [ ] Do APIs accept arguments via `"$@"`, return clear exit codes, and avoid masking failures with logs?
- [ ] Is stdout of data-returning APIs kept clean of progress notices and errors?
- [ ] Are **intentional** caller mutations documented so callers opt in before invoking?
- [ ] Am I aware subshells **do not roll back** file writes/deletes, network calls, or child-process effects?
- [ ] In PowerShell, have I distinguished dot-sourcing, the call operator, module scope, `$env:`, and `$global:`?
- [ ] In PowerShell, have I used `try/finally`, `Push-Location`/`Pop-Location`, or cmdlet parameters where appropriate?
- [ ] In CMD, do I understand `CALL`, `SETLOCAL`/`ENDLOCAL`, and `PUSHD`/`POPD`?
- [ ] Are import paths resolved without accidentally depending on the current working directory?
- [ ] Have I tested **repeated sourcing** to ensure `PATH`, traps, and init steps do not duplicate?
- [ ] Have I tested with caller shell options toggled on/off and with colliding function names?
- [ ] Have I tested mid-run errors, lost permissions, paths with spaces, and unwritable outputs?
- [ ] Do I run only trusted code, isolate production credentials from tests, and audit library file permissions?
- [ ] Have I verified behavior on the exact **CI runner / container / PowerShell / Bash** environment used in production?
