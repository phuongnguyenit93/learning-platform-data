# Organizing Shared Functions and Checking Dependencies

When writing Bash scripts, operations such as validating configuration, logging, and finding `git` or `jq` in `PATH` are reused over and over. Copying the same block across multiple scripts leads each copy to diverge on argument handling, paths, and exit codes. The solution is **extracting shared functions into libraries**, defining explicit contracts for each function, and checking dependencies in the right place.

Crucially, **a shell library is not a sandboxed package**. With `source`, the entire file executes in the **current shell environment**: not only are functions defined, but top-level `cd`, `set -u`, `export`, or `exit` commands affect the loading script as well. Good library organization is therefore not just "moving code to another file"—it means controlling **interfaces, variable scope, paths, side effects, and errors**.

This lesson **"Organizing Shared Functions and Checking Dependencies"** belongs to the **Functions and Libraries** chapter of the `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT` module. It connects skills across shell usage, quoting, environment variables, `PATH`, pipelines, exit codes, script structure, and Bash–PowerShell differences to build safe, testable automation.

> **Scope:** Main examples use Bash on Unix-like systems, WSL, or Git Bash with corresponding tools. `BASH_SOURCE`, `local`, arrays, and `type -P` are Bash features, not all part of POSIX `sh`. Paths and programs shown here are illustrative only; never source untrusted code or alter system `PATH` merely to run practice snippets.

## 1. Learning Objectives

After this lesson, you will be able to:

- Distinguish Bash functions, standalone scripts, sourced libraries, and external programs.
- Organize code into entry points, libraries, dependency checks, and tests.
- Declare functions with explicit parameter contracts, stdout data, stderr diagnostics, and return codes.
- Use `local` to scope temporary variables while understanding Bash dynamic scoping.
- Source libraries by reliable path even when the working directory differs from the script's directory.
- Limit import-time side effects: avoid silently altering the caller's `cd`, `IFS`, `PATH`, shell options, or `trap`.
- Check functions with `declare -F` and commands with `command -v`; locate actual executables via `type -P`.
- Distinguish tool presence from having the required version, feature support, and execute permissions.
- Validate mandatory vs. optional dependencies along the active execution path without breaking `--help`.
- Pass arguments safely using `"$@"`, arrays, and quoting, without `eval` command-string concatenation.
- Understand limitations of `set -e`, pipelines/subshells during function calls, and command substitution.
- Compare with POSIX `sh`, PowerShell dot-sourcing, modules, and `Get-Command`.
- Write a library-backed CLI complete with tests and explicit error handling.

## 2. When Should You Create a Library?

A short script can keep everything in one file:

~~~bash
#!/usr/bin/env bash

if ! command -v git > /dev/null 2>&1; then
  printf 'git not found\n' >&2
  exit 127
fi

printf 'Checking environment\n' >&2
git --version
~~~

Once multiple entry points need Git checks, logging, or config parsing, copying code creates **duplication and behavioral drift**.

A clean project structure:

~~~text
project/
  bin/
    inspect.sh
    report.sh
  lib/
    logging.sh
    dependencies.sh
    paths.sh
  tests/
    smoke.sh
~~~

| Component | Primary Responsibility |
| --- | --- |
| `bin/` | Parses arguments, selects workflow, sets final exit code |
| `lib/` | Defines reusable functions with minimal side effects |
| `tests/` | Verifies parameters, output, error codes, and edge cases |
| Config files | Hold **data**, never executed directly as shell code |

Do not split a 30-line script into many files prematurely. Extract libraries when **functions own distinct responsibilities**, serve multiple callers, or need independent testing.

## 3. Defining and Calling Bash Functions

Standard syntax:

~~~bash
greet() {
  printf 'Hello %s\n' "$1"
}

greet 'Lan Nguyen'
~~~

When Bash reads the definition, it registers a function named `greet`. Its body runs only when `greet ...` is invoked.

Functions do not automatically spawn child processes:

~~~bash
status='before'

change_status() {
  status='after'
}

change_status
printf '%s\n' "$status"
~~~

Result:

~~~text
after
~~~

A function invoked directly can mutate variables in the calling shell. When invoked inside a **subshell** or **pipeline** stage, variable mutations follow that context's rules.

### Alternative Syntax

~~~bash
function greet {
  printf 'Hello %s\n' "$1"
}
~~~

Bash supports this form. Where any portability to POSIX `sh` is desired, prefer `name() { ...; }` and avoid Bash-only extensions.

## 4. Passing Parameters via `$1`, `$#`, and `"$@"`

Arguments passed to a function become positional parameters inside that invocation:

~~~bash
print_args() {
  printf 'argc=%s\n' "$#"

  local arg
  for arg in "$@"; do
    printf 'arg=<%s>\n' "$arg"
  done
}

print_args 'one argument' '' '*.json'
~~~

Result:

~~~text
argc=3
arg=<one argument>
arg=<>
arg=<*.json>
~~~

- `$#` is the argument count.
- `$1`, `$2` are positional arguments.
- `"$@"` preserves **each argument separately**.
- Double-quoted `"$*"` joins all arguments into one string per `IFS` rules.
- Unquoted `$@` or `$*` triggers word splitting and pathname expansion.

### Check Count Before Reading

~~~bash
require_pair() {
  if (( $# != 2 )); then
    printf 'Two arguments required\n' >&2
    return 2
  fi

  local key=$1
  local value=$2

  if [[ -z "$key" ]]; then
    printf 'Key must not be empty\n' >&2
    return 2
  fi

  printf '%s=%s\n' "$key" "$value"
}
~~~

If the caller enables `set -u`, reading an unpassed `$2` causes Bash to fail on an unbound variable. **Check `$#`** or use parameter expansion with a fallback.

## 5. `local` and Variable Scope

~~~bash
mode='global'

example() {
  local mode='inside'
  printf 'Inside function: %s\n' "$mode"
}

example
printf 'After function: %s\n' "$mode"
~~~

Result:

~~~text
Inside function: inside
After function: global
~~~

`local` restricts a variable to the Bash function scope. Removing `local` allows `mode='inside'` to overwrite the outer variable.

### Bash Dynamic Scoping

Bash applies **dynamic scoping** to local variables: an inner function can see a calling function's local variable unless shadowed by a nearer declaration.

~~~bash
inner() {
  printf 'message=%s\n' "$message"
}

outer() {
  local message='from outer'
  inner
}

outer
~~~

Normally prints `message=from outer`. This differs from lexical scoping in many other languages. For clean library contracts, **pass required data as parameters** rather than relying on local variables that happen to exist in callers.

### `local` Is Not Mandatory in POSIX `sh`

`local` is supported by Bash and many other shells, yet POSIX `sh` does not require it. If a library must run under `dash` or generic `/bin/sh`, design temporary variables and scoping without relying on `local`.

## 6. Returning Status with `return`, Returning Data via Stdout

~~~bash
is_nonempty() {
  if (( $# != 1 )); then
    return 2
  fi

  [[ -n "$1" ]]
}
~~~

`return N` sets the **function's exit status**, rather than returning an arbitrary numeric value like JavaScript. Exit codes normally occupy the 0–255 range; never use `return 1000` to pass numeric data.

When returning a string:

~~~bash
make_label() {
  (( $# == 1 )) || return 2
  printf 'label-%s\n' "$1"
}

if label=$(make_label 'alpha'); then
  printf 'Received: %s\n' "$label"
else
  rc=$?
  printf 'Failed to create label: %s\n' "$rc" >&2
fi
~~~

Helpful convention:

| Channel | Used For |
| --- | --- |
| Stdout | Data consumed by the caller or downstream tools |
| Stderr | Error messages, logs, diagnostics |
| `return N` | Function success/failure |
| `exit N` | Terminating the script/shell process |

**Never use `exit` inside a library function** solely to report an error to the caller: because the function runs in the current shell, `exit` can terminate the whole script or terminal session.

## 7. The `local x=$(command)` Error-Masking Trap

~~~bash
demo() {
  local output=$(false)
  printf 'status=%s\n' "$?"
}

demo
~~~

In Bash, the `local` builtin can return success and **mask the command substitution's failure code**. To preserve the exit code:

~~~bash
demo() {
  local output

  if output=$(some_command); then
    printf 'output=%s\n' "$output"
  else
    rc=$?
    printf 'Data command failed: %s\n' "$rc" >&2
    return "$rc"
  fi
}
~~~

`some_command` is a placeholder. In real libraries, pass programs and arguments per contract and inspect exit status directly.

**Remember:** `$(...)` strips trailing newlines from stdout; never use it to pass binary payloads or NUL bytes intact.

## 8. `source` and the Dot `.` Load Code into the Current Shell

Suppose `lib/logging.sh` contains only:

~~~bash
app_log_info() {
  printf '[INFO] %s\n' "$*" >&2
}
~~~

Loading the library:

~~~bash
source './lib/logging.sh'
app_log_info 'Starting'
~~~

Or in Bash:

~~~bash
. './lib/logging.sh'
~~~

Bash reads and executes the **entire file contents in the current shell environment**. After sourcing, `app_log_info` is available.

Compare:

~~~bash
bash './lib/logging.sh'
~~~

This spawns a **child Bash process**. Functions defined in the child Bash do not appear in the parent Bash.

### Sourcing Is Code Execution, Not Reading a Data File

If the sourced file contains:

~~~bash
cd /tmp
set -u
export APP_MODE='test'
~~~

those changes affect the caller. **Never source untrusted files** or user-supplied configs when you really only want to parse data.

## 9. Structuring Libraries with Minimal Side Effects

A good shared library primarily contains **function definitions**:

~~~bash
# lib/common.sh

app_log_info() {
  printf '[INFO] %s\n' "$*" >&2
}

app_log_error() {
  printf '[ERROR] %s\n' "$*" >&2
}

app_is_nonempty() {
  (( $# == 1 )) || return 2
  [[ -n "$1" ]]
}
~~~

It **does not automatically run** `git`, print reports, or `exit` on import.

Entry point:

~~~bash
#!/usr/bin/env bash

source './lib/common.sh'

main() {
  app_log_info 'Running'
  app_is_nonempty 'demo' || return 2
  printf 'ready\n'
}

main "$@"
~~~

In production scripts, `./lib/common.sh` must be replaced with a **stable path anchored to the script's location**, because the caller's working directory may vary.

## 10. Working Directory Differs from Script Directory

Suppose:

~~~text
project/
  bin/
    report.sh
  lib/
    common.sh
~~~

If a user stands in `/tmp` and runs:

~~~bash
bash '/home/lan/project/bin/report.sh'
~~~

`source ./lib/common.sh` looks under `/tmp/lib` instead of the project.

### Using `BASH_SOURCE`

In `bin/report.sh`:

~~~bash
#!/usr/bin/env bash

script_dir=$(
  cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
    pwd -P
) || exit 1

source "$script_dir/../lib/common.sh"

app_log_info 'Library loaded'
~~~

- `${BASH_SOURCE[0]}` points to the currently executing/sourced Bash file by context.
- `dirname` extracts the containing directory path.
- `cd ... && pwd -P` resolves the physical directory without mutating the caller's `PWD`, because `cd` runs inside command substitution.
- `source "$script_dir/../lib/common.sh"` loads the library from the expected location.

**Limitation:** never assume this handles every edge case involving symlinks of the **script file itself**, invoking the script via `PATH`, or paths altered between check and use. Complex applications need explicit deployment conventions and testing for those cases.

### Why Avoid `$0` in Libraries?

When a file is sourced, `$0` typically still refers to the **calling** shell or entry point. `BASH_SOURCE[0]` is far better when a Bash library must locate **the file currently being loaded**.

## 11. Running `main` Only When Executed Directly

Sometimes a single file must both provide functions and act as an entry point. Common Bash pattern:

~~~bash
main() {
  printf 'CLI executed\n'
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
  main "$@"
fi
~~~

When run via `bash script.sh`, the condition holds and `main` runs. When sourced from another file, it is false and only function definitions load.

**More maintainable practice:** in larger projects, separate **`lib/*.sh`** from **`bin/*.sh`** cleanly so you do not need guards in every file.

### Do Not Mistake the Guard for Security

The guard only controls `main` execution under normal invocations. It does not prevent other top-level code from running on `source`, does not protect against tampered libraries, and is not a sandbox.

## 12. When Do You Need an Import Guard?

A library can be sourced multiple times from different files. If it only defines functions, reloading is usually harmless. If importing runs setup steps, repeated loading can:

- Redefine functions.
- Reset global state.
- Register duplicate traps or handlers.
- Repeat dependency loading.

Simple Bash guard in a **source-only file**:

~~~bash
if [[ -n "${__APP_COMMON_LOADED-}" ]]; then
  return 0
fi
__APP_COMMON_LOADED=1

app_log_info() {
  printf '[INFO] %s\n' "$*" >&2
}
~~~

**Limitations:**

- The guard variable is **global** and can collide or be preset externally.
- Top-level `return` works only when sourced in a compatible context.
- Guards can block intentional config reloads.
- Mid-import failures can leave partial load state if the guard is set too early.

Prefer **side-effect-free imports** first, adding guards only when explicit idempotent initialization is required.

## 13. Naming Conventions to Prevent Function Collisions

If two libraries both define:

~~~bash
log() { printf 'A\n'; }
~~~

and:

~~~bash
log() { printf 'B\n'; }
~~~

the later-loaded file silently overwrites the function in the current shell.

Better convention:

~~~bash
app_log_info() { printf '[INFO] %s\n' "$*" >&2; }
deps_require_command() { command -v "$1" > /dev/null 2>&1; }
report_render_header() { printf 'Report: %s\n' "$1"; }
~~~

| Convention | Benefit |
| --- | --- |
| App/library prefix | Avoids generic `log`, `run`, `check` |
| `local` for temporary variables | Prevents overwriting caller variables |
| Prefixed global variables | Signals intentional shared state |
| Minimal implicit parameters | Easy to test and predict outcomes |

Bash permits names like `name::method`, yet those are not portable POSIX `sh` function names. Underscore prefixes are simpler and more compatible.

## 14. Checking Function Existence: `declare -F`

Bash provides:

~~~bash
declare -F app_log_info
~~~

In a conditional:

~~~bash
if declare -F app_log_info > /dev/null; then
  printf 'Function app_log_info is available\n'
else
  printf 'Function not loaded\n' >&2
fi
~~~

`declare -F` checks for **Bash function definitions**. Never use it to test external executables.

To check whether any callable command of that name exists regardless of kind:

~~~bash
command -v app_log_info > /dev/null 2>&1
~~~

`command -v` has broader scope: it resolves aliases, functions, builtins, and executables per command lookup rules. Choose the right check to avoid false conclusions.

## 15. Checking External Dependencies with `command -v`

Suppose a CLI requires `git` and `jq`:

~~~bash
if ! command -v git > /dev/null 2>&1; then
  printf 'Missing git in PATH\n' >&2
  exit 127
fi

if ! command -v jq > /dev/null 2>&1; then
  printf 'Missing jq in PATH\n' >&2
  exit 127
fi
~~~

A reusable helper:

~~~bash
deps_require_command() {
  if (( $# != 1 )); then
    printf 'deps_require_command requires one name\n' >&2
    return 2
  fi

  local name=$1

  if command -v "$name" > /dev/null 2>&1; then
    return 0
  fi

  printf 'Missing command: %s\n' "$name" >&2
  return 127
}
~~~

Calling with error handling:

~~~bash
if deps_require_command jq; then
  printf 'Found jq\n'
else
  rc=$?
  printf 'Stopping due to dependency: rc=%s\n' "$rc" >&2
  exit "$rc"
fi
~~~

**Do not over-infer:** finding `jq` does not prove it is the right version, executable by you, supports your filter, or emits schema-compliant JSON.

## 16. Distinguishing Functions/Aliases from Real Executables

`command -v` can succeed because a function shadows the tool name:

~~~bash
git() {
  printf 'Mock git function\n'
}
~~~

If a workflow requires an **executable file** from `PATH`, Bash offers:

~~~bash
if git_path=$(type -P git); then
  printf 'Git executable: %s\n' "$git_path"
else
  printf 'Git executable not found\n' >&2
fi
~~~

`type -P` forces a `PATH` search for an executable rather than matching a same-named function; it is a Bash feature.

Useful inspection commands:

~~~bash
type -a git
type -t git
type -P git
~~~

- `type -a` lists all resolution candidates.
- `type -t` prints the command type: `function`, `builtin`, `file`, `alias`.
- `type -P` finds the executable pathname.

To run the exact file just verified, invoke:

~~~bash
"$git_path" --version
~~~

rather than calling bare `git` when a function or alias might shadow it. Even then, a file on `PATH` can still be **replaced or untrusted**; checking a name or path does not verify signatures or provenance.

## 17. Finding Dependencies via `PATH` and Preventing Path Hijacking

On Unix-like systems, `PATH` holds a `:`-separated list of directories:

~~~bash
printf '%s\n' "$PATH"
~~~

When invoking `git`, the shell searches for executables per command lookup rules. If an uncontrolled directory sits ahead of the trusted Git directory, you risk running an **unwanted executable of the same name**.

Good practices:

- Never prepend `.` or public download folders to `PATH` just for "convenience."
- For critical jobs, use runtimes and executables pinned by the deployment environment.
- Inspect `type -a`, `type -P`, or `command -v` to diagnose lookup paths.
- Never let libraries modify system-wide `PATH` or auto-install packages.
- Never turn config files or user values into shell commands.

### Bash Hash Table

Bash caches resolved command paths in a hash table:

~~~bash
hash
hash -r
~~~

`hash -r` clears cached locations in the current shell, useful after moving an executable or changing `PATH`. Never treat it as a blanket fix; inspect the real environment and paths first.

## 18. Checking Multiple Dependencies at Once

~~~bash
deps_require_all() {
  local tool
  local missing=0

  for tool in "$@"; do
    if ! command -v "$tool" > /dev/null 2>&1; then
      printf 'Missing: %s\n' "$tool" >&2
      missing=1
    fi
  done

  return "$missing"
}
~~~

Call:

~~~bash
if deps_require_all git jq curl; then
  printf 'All command names found\n'
else
  printf 'Environment missing dependencies\n' >&2
  exit 127
fi
~~~

This checks **all** tools instead of halting on the first missing one, giving clearer diagnostics.

Still, there is no reason to require an optional tool when the active workflow does not use it. That leads to two styles of preflight checks.

## 19. Mandatory vs. Optional Dependencies

Suppose a CLI supports these modes:

| Mode | Dependencies |
| --- | --- |
| `--help` | Only the running shell |
| `--format text` | Bash builtins |
| `--format json` | `jq` |
| `--publish` | `curl` or an appropriate HTTP client |
| `--git-info` | `git` |

If you check `jq` and `curl` **immediately at CLI startup**, someone simply running `--help` fails because of unrelated tools.

Clearer approach:

~~~bash
main() {
  local format="${1-text}"

  case "$format" in
    text)
      printf 'service=demo\n'
      ;;
    json)
      deps_require_command jq || return $?
      jq -n --arg service 'demo' '{service: $service}'
      ;;
    *)
      printf 'Unsupported format: %s\n' "$format" >&2
      return 2
      ;;
  esac
}
~~~

This is a **lazy dependency check**: check `jq` only when JSON output is requested.

Upfront startup checks still make sense when **every** workflow needs those tools or CI demands a unified preflight. What matters is **an intentional contract**, rather than forcing everyone to install every tool spotted in the source code.

## 20. Having the Tool Name Does Not Guarantee the Right Version or Feature

`command -v jq` only proves a command exists. A workflow might need a filter introduced in a newer version.

Example probing `jq`'s ability to execute a specific filter against dummy input:

~~~bash
deps_jq_supports_basic_filter() {
  if ! command -v jq > /dev/null 2>&1; then
    printf 'Missing jq\n' >&2
    return 127
  fi

  if printf '%s\n' '{"items":[1,2]}' |
       jq -e '.items | length == 2' > /dev/null 2>&1
  then
    return 0
  fi

  printf 'jq does not support required filter\n' >&2
  return 1
}
~~~

This proves `jq` parses small JSON and runs that specific filter; it **does not prove** every other feature exists or that the binary is trustworthy.

### If You Must Compare Versions

~~~bash
git --version
jq --version
bash --version
~~~

Every tool formats version strings differently; never compare raw strings like `"2.10"` vs. `"2.9"` assuming lexicographic order matches version order.

Good workflow: identify real version constraints, parse verified output with a proper version comparator or probe the required feature directly, and test on all target hosts.

## 21. Checking Bash Version for Library Features

Bash exposes the `BASH_VERSINFO` array:

~~~bash
printf 'Bash %s.%s\n' \
  "${BASH_VERSINFO[0]}" "${BASH_VERSINFO[1]}"
~~~

If Bash 4+ is required:

~~~bash
if (( BASH_VERSINFO[0] < 4 )); then
  printf 'Bash 4+ required\n' >&2
  exit 2
fi
~~~

This is a **Bash-internal** check. It cannot serve as a portable `sh` guard if the active interpreter is not Bash.

When a library needs one specific feature, **feature detection** can beat version checks—especially when features depend on shell options or build flags.

For example, `lastpipe` depends not only on Bash version but also on job control; checking Bash version alone never proves `lastpipe` is active in your current context.

## 22. Libraries Must Not Force Strict Mode onto Callers

A sourced library containing at top level:

~~~bash
set -euo pipefail
IFS=:
cd /tmp
~~~

can inflict dangerous changes on the calling script:

- `set -e` / `errexit` has intricate exceptions.
- `set -u` / `nounset` turns unset variable references into failures.
- `pipefail` changes pipeline status aggregation.
- `IFS` alters word splitting and `read`.
- `cd` changes the caller's working directory.

**Entry points** should choose strict options for the workflow; **libraries** should expose well-contracted functions with explicit error checking.

### Never Treat `set -e` as Function Error Handling

In Bash, `errexit` can be suppressed inside `if` or `&&`/`||` conditions, including inside functions invoked in those contexts.

~~~bash
bash -c '
  set -e

  demo() {
    false
    printf "continued\n"
  }

  if demo; then
    printf "reported success\n"
  fi
'
~~~

Because `demo` runs as an `if` condition, `false` does not abort the function. `printf` runs and returns `0`.

Critical functions should explicitly check each required step:

~~~bash
run_required() {
  if first_step; then
    :
  else
    rc=$?
    return "$rc"
  fi

  if second_step; then
    return 0
  else
    rc=$?
    return "$rc"
  fi
}
~~~

`first_step`/`second_step` are placeholders for real tasks.

## 23. Managing `trap` and Temporary Resources

Libraries must never silently install a global `trap EXIT` on `source`, as it can overwrite the caller's trap or clean up the wrong resource.

A function managing its own temporary resource can isolate state via a subshell:

~~~bash
make_temporary_report() (
  local tmp

  tmp=$(mktemp) || return 1
  trap 'rm -f -- "$tmp"' EXIT

  printf 'example\n' > "$tmp" || return 1
  cat -- "$tmp"
)
~~~

The `( ... )` body runs in a **subshell environment**:

- Variable and trap changes inside do not propagate to the parent.
- The temp file still exists outside the shell until deleted; a subshell is not a sandbox.
- The `EXIT` trap cleans up on normal exits, though it cannot run on `SIGKILL` or power loss.
- Delete only **files created by the program itself**; never pass untrusted paths to deletion commands.

If a resource must outlive multiple calls, let the **entry point or a lifecycle manager** own and clean it up instead of having libraries fight over global traps.

## 24. Checking Errors When Sourcing Libraries

~~~bash
if source "$script_dir/../lib/dependencies.sh"; then
  :
else
  rc=$?
  printf 'Failed to load dependencies.sh: %s\n' "$rc" >&2
  exit "$rc"
fi
~~~

`source` returns status based on executing the file's command list. However:

~~~bash
false
true
~~~

at the top level of a sourced file makes the import exit `0` because the final `true` succeeded even though `false` failed. Therefore, avoid **complex initialization at import time**.

### Explicit `init` Function

~~~bash
# lib/config.sh
app_config_init() {
  (( $# == 1 )) || return 2

  local config=$1

  if [[ ! -r "$config" ]]; then
    printf 'Cannot read config: %s\n' "$config" >&2
    return 2
  fi

  return 0
}
~~~

Caller invokes explicitly when ready:

~~~bash
source "$script_dir/../lib/config.sh" || exit 1

if app_config_init "$config_path"; then
  printf 'Config ready\n'
else
  rc=$?
  exit "$rc"
fi
~~~

Separating **loading definitions** from **initializing resources** makes error checks clean and explicit.

## 25. Inter-Library Dependencies and Import Cycles

Suppose `report_helpers.sh` requires logging and dependency helpers:

~~~text
bin/inspect.sh
lib/logging.sh
lib/dependencies.sh
lib/report_helpers.sh
~~~

Two strategies exist:

1. **The entry point loads libraries in an explicit order.**
2. **Each library loads its own dependencies** via library-relative paths with guards as needed.

Entry-point pattern:

~~~bash
source "$script_dir/../lib/logging.sh" || exit 1
source "$script_dir/../lib/dependencies.sh" || exit 1
source "$script_dir/../lib/report_helpers.sh" || exit 1
~~~

Advantage: the entire dependency graph is visible in one place. Drawback: multiple entry points repeat the import list.

If two libraries source each other, a **cyclic dependency** can cause recursive imports or half-initialized state. Import guards may stop infinite recursion, yet you should **design a directed acyclic dependency graph** from the start.

~~~mermaid
flowchart TD
  E["bin/inspect.sh"] --> L["lib/logging.sh"]
  E --> D["lib/dependencies.sh"]
  E --> R["lib/report_helpers.sh"]
  R --> L
  R --> D
~~~

Document clearly in the contract whether a library **self-loads** its dependencies or **expects the caller to load them beforehand**.

## 26. Never Pollute Stdout on Library Import

Suppose a library contains:

~~~bash
printf 'Loading common library...\n'
~~~

A script emitting JSON:

~~~bash
source './lib/common.sh'
printf '%s\n' '{"ok":true}'
~~~

prints:

~~~text
Loading common library...
{"ok":true}
~~~

This is **not a valid single JSON document** for a parser expecting one value.

Rules:

- Sourcing only defines functions; emit no progress onto stdout.
- Log when **calling functions**, preferring stderr.
- Return nonzero if initialization fails; never swallow errors.
- Never print secrets or tokens in logs or `xtrace`.
- When stdout carries JSON/CSV/IDs/paths, honor the exact format contract.

Functions should use fixed format strings:

~~~bash
app_log_error() {
  printf '[ERROR] %s\n' "$*" >&2
}
~~~

Avoid `printf "$untrusted_text"` because untrusted data may contain format specifiers like `%s`.

## 27. Checking `PATH` vs. Checking Sourced Files

`PATH` is normally for **command discovery**, not a general "Bash library search path."

~~~bash
printf '%s\n' "$PATH"
~~~

In Bash, `source file_without_slash` searches `PATH` under specific rules and shell options that can become unpredictable. For shared libraries, prefer:

~~~bash
source "$script_dir/../lib/common.sh"
~~~

rather than:

~~~bash
source common.sh
~~~

Similarly, if a library path comes from a user, never source it merely because `-r` confirmed readability. **`source` executes arbitrary code** with current privileges.

Never use `eval "source $path"`. If choosing among known libraries, use a `case` statement over a verified allowlist of paths with trusted provenance.

## 28. Passing `argv` Safely to External Programs

A broken wrapper:

~~~bash
run_tool() {
  "$tool" $*
}
~~~

With inputs containing spaces or wildcards, unquoted `$*` splits into multiple arguments and expands filenames.

Better function:

~~~bash
run_tool() {
  (( $# >= 1 )) || return 2

  local tool=$1
  shift

  "$tool" "$@"
}
~~~

Invocation:

~~~bash
run_tool printf '%s\n' 'two words' '*.json'
~~~

`"$@"` preserves both data arguments intact without expanding `'*.json'` into matching filenames.

### Arrays for Dynamic Options

~~~bash
args=(--short)

if [[ "${SHOW_BRANCH-}" == yes ]]; then
  args+=(--branch)
fi

git status "${args[@]}"
~~~

Bash arrays keep each `argv` element separate. Never build a string `command="git status ..."` and run `eval "$command"`.

## 29. Wrapper for Git: The Dependency Exists, Yet Operations Can Still Fail

~~~bash
app_git_status() {
  if (( $# != 1 )); then
    printf 'One repo path required\n' >&2
    return 2
  fi

  local repo=$1

  if ! command -v git > /dev/null 2>&1; then
    printf 'Missing git\n' >&2
    return 127
  fi

  if git -C "$repo" status --short; then
    return 0
  else
    local rc=$?
    printf 'git status failed: %s\n' "$rc" >&2
    return "$rc"
  fi
}
~~~

The function checks two layers:

1. Whether the `git` command is found.
2. Whether `git` **actually succeeds** on the specified repository.

Having `git` in `PATH` does not prove the repository is valid, the path exists, permissions suffice, or Git state is healthy.

### Avoid Reading Exit Codes After `!`

~~~bash
if ! git status; then
  rc=$?
  # This is the status inverted by !.
fi
~~~

When you need the original exit code, use:

~~~bash
if git status; then
  :
else
  rc=$?
  printf 'rc=%s\n' "$rc" >&2
fi
~~~

Hence shared functions should check required commands using `if cmd; then ... else rc=$? ... fi`.

## 30. Functions in Pipelines Can Still Run in Subshells

Even when a function has been sourced into the current shell, the **call site** still determines variable scope:

~~~bash
counter=0

app_inc() {
  counter=$((counter + 1))
  printf '%s\n' "$counter"
}

printf '%s\n' one two |
  while IFS= read -r line; do
    app_inc
  done

printf 'counter=%s\n' "$counter"
~~~

In standard Bash, a `while` loop in a pipeline runs in a **subshell environment**. `app_inc` prints `1` and `2`, yet the parent's `counter` remains `0`.

Where the function came from (which file was sourced) **does not disable** pipeline subshells.

When you need to update a variable in the parent shell:

~~~bash
counter=0

while IFS= read -r line; do
  app_inc > /dev/null
done < './data.txt'

printf 'counter=%s\n' "$counter"
~~~

Here the loop reads stdin from a file, not a pipeline stage. If data comes from `< <(producer)`, the loop retains scope yet **does not automatically capture `producer`'s failure status**; critical jobs need explicit error handling.

## 31. Checking Syntax Without Running the Workflow

Bash offers a syntax-check mode:

~~~bash
bash -n './lib/common.sh'
bash -n './bin/inspect.sh'
~~~

It catches missing `fi`, `done`, unclosed quotes, and parse errors—yet **does not validate logic, dependencies, input files, or business conditions**.

If ShellCheck is installed and approved in your workflow:

~~~bash
shellcheck './lib/common.sh' './bin/inspect.sh'
~~~

it is a static analysis tool that helps catch quoting issues and common shell pitfalls. It does not replace functional tests and is not a Bash builtin.

In this lesson, commands are illustrative only; no extra tools need to be installed or run against your own system.

## 32. Smoke Tests for Libraries

Suppose `lib/common.sh` defines:

~~~bash
app_is_nonempty() {
  (( $# == 1 )) || return 2
  [[ -n "$1" ]]
}
~~~

A test file inside an exercise directory:

~~~bash
#!/usr/bin/env bash

source './lib/common.sh' || exit 1

if app_is_nonempty 'yes'; then
  printf 'PASS: nonempty\n'
else
  printf 'FAIL: nonempty\n' >&2
  exit 1
fi

if app_is_nonempty ''; then
  printf 'FAIL: empty\n' >&2
  exit 1
else
  printf 'PASS: empty\n'
fi

if app_is_nonempty; then
  printf 'FAIL: missing argument\n' >&2
  exit 1
else
  rc=$?
  if (( rc == 2 )); then
    printf 'PASS: missing argument\n'
  else
    printf 'FAIL: missing argument rc=%s\n' "$rc" >&2
    exit 1
  fi
fi
~~~

**Important:** nonzero status is an **expected outcome** in negative tests, not a test-framework error. Wrap calls in `if` and compare the exact code rather than turning on `set -e` and letting tests abort prematurely.

Tests should cover:

- Valid and invalid argument counts.
- Empty strings, spaces, and wildcards.
- Stdout/stderr output.
- Missing external commands.
- Real nonzero exit codes from external tools.
- Re-sourcing the library.
- Environments with `set -u` enabled or called inside `if`.
- Working directory different from the script directory.

## 33. POSIX `sh`: Portable Libraries Must Avoid Bash-Only Syntax

In POSIX `sh`, use:

~~~sh
. ./lib/common.sh
~~~

`source` is not part of the required POSIX builtin set.

| Feature | Bash | POSIX `sh` |
| --- | --- | --- |
| `name() { ...; }` | Yes | Yes |
| `. file` | Yes | Yes |
| `source file` | Yes | Not guaranteed |
| `local` | Yes | Not required |
| `BASH_SOURCE` | Yes | No |
| `[[ ... ]]` | Yes | No |
| Bash indexed arrays | Yes | No |
| `declare -F` | Yes | No |
| `type -P` | Yes | No |
| `command -v` | Yes | Yes |
| `return N` in functions | Yes | Yes |

A portable dependency check:

~~~sh
require_command() {
  if [ "$#" -ne 1 ]; then
    printf 'One command name required\n' >&2
    return 2
  fi

  if command -v "$1" > /dev/null 2>&1; then
    return 0
  fi

  printf 'Missing command: %s\n' "$1" >&2
  return 127
}
~~~

If a script uses arrays, `BASH_SOURCE`, or `[[ ]]`, declare a Bash interpreter and **never run it with `sh script.sh`**.

## 34. PowerShell: Functions in `.ps1` Files and Dot-Sourcing

A `helpers.ps1` file:

~~~powershell
function Write-AppLog {
    param([Parameter(Mandatory)][string]$Message)
    [Console]::Error.WriteLine("[INFO] $Message")
}

function Test-AppCommand {
    param([Parameter(Mandatory)][string]$Name)
    $null -ne (Get-Command -Name $Name -ErrorAction SilentlyContinue)
}
~~~

Load into the current scope:

~~~powershell
. .\helpers.ps1

Write-AppLog -Message 'Starting'
~~~

A leading dot followed by whitespace before the path is PowerShell **dot-sourcing**.

Compare:

~~~powershell
& .\helpers.ps1
~~~

`&` is the call operator and does not share dot-sourcing's "load definitions into current scope" contract.

Stable path in PowerShell:

~~~powershell
$helperPath = Join-Path -Path $PSScriptRoot -ChildPath 'helpers.ps1'
. $helperPath
~~~

`$PSScriptRoot` normally refers to the directory containing the running PowerShell script/module. Do not copy `BASH_SOURCE` or `source` literally from Bash into PowerShell.

## 35. Shared PowerShell Modules

PowerShell has a module system suited for sharing functions across multiple projects:

~~~text
MyTools/
  MyTools.psm1
  MyTools.psd1
~~~

Example `MyTools.psm1`:

~~~powershell
function Get-AppGreeting {
    param([string]$Name = 'team')
    "Hello $Name"
}

function Test-AppCommand {
    param([string]$Name)
    $null -ne (Get-Command -Name $Name -ErrorAction SilentlyContinue)
}

Export-ModuleMember -Function Get-AppGreeting, Test-AppCommand
~~~

Loading:

~~~powershell
Import-Module '.\MyTools\MyTools.psm1' -ErrorAction Stop
Get-AppGreeting -Name 'Lan'
~~~

`.psm1` is a script module; `.psd1` is typically a module manifest for metadata, dependencies, and exports per PowerShell rules. This is **not** a literal copy of Bash file sourcing.

### Checking Whether a Module Is Available

~~~powershell
Get-Module -ListAvailable -Name 'MyTools'
~~~

Unlike:

~~~powershell
Get-Module -Name 'MyTools'
~~~

which queries already-loaded modules per cmdlet rules.

## 36. Checking Dependencies in PowerShell

PowerShell has its own command discovery:

~~~powershell
Get-Command git -All
~~~

It locates aliases, functions, cmdlets, scripts, and native applications. When an external executable is specifically required:

~~~powershell
$gitExe = Get-Command -Name 'git' -CommandType Application -ErrorAction SilentlyContinue

if ($null -eq $gitExe) {
    throw 'Git executable not found'
}
~~~

When a module is required:

~~~powershell
try {
    Import-Module -Name 'MyTools' -ErrorAction Stop
}
catch {
    throw "Failed to load MyTools: $($_.Exception.Message)"
}
~~~

PowerShell also supports directives:

~~~powershell
#Requires -Version 7.0
#Requires -Modules MyTools
~~~

However, `#Requires` does not install modules, does not check all native executables, and does not guarantee correct runtime behavior.

### Do Not Confuse Native Exit Codes

In PowerShell, `$LASTEXITCODE` reflects a native executable's numeric exit code where updated; `$?` is PowerShell's Boolean status. In Bash, `$?` is the numeric exit status of the last completed command or pipeline. Each shell needs its own status-checking idioms.

## 37. Synthesis Example: A Bash CLI with Two Libraries

Intended structure:

~~~text
demo-cli/
  bin/
    inspect.sh
  lib/
    logging.sh
    dependencies.sh
~~~

Contract:

- `--help` does not require `jq`.
- `--mode text` requires only Bash.
- `--mode json` requires the `jq` executable and checks its actual exit status.
- Stdout holds only data; logs go to stderr.
- No `eval`; `argv` preserved.
- Library files only declare functions without auto-running workflows.

### `lib/logging.sh`

~~~bash
app_log_info() {
  printf '[INFO] %s\n' "$*" >&2
}

app_log_error() {
  printf '[ERROR] %s\n' "$*" >&2
}
~~~

### `lib/dependencies.sh`

~~~bash
app_require_external() {
  if (( $# != 1 )); then
    printf 'One executable name required\n' >&2
    return 2
  fi

  local name=$1
  local path

  if path=$(type -P "$name") && [[ -n "$path" ]]; then
    return 0
  fi

  printf 'Missing executable: %s\n' "$name" >&2
  return 127
}
~~~

### `bin/inspect.sh`

~~~bash
#!/usr/bin/env bash
set -u

script_dir=$(
  cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
    pwd -P
) || exit 1

source "$script_dir/../lib/logging.sh" || exit 1
source "$script_dir/../lib/dependencies.sh" || exit 1

usage() {
  printf 'Usage: %s [--mode text|json] [--help]\n' "$0"
}

main() {
  local mode='text'

  while (( $# > 0 )); do
    case "$1" in
      --mode)
        if (( $# < 2 )); then
          app_log_error 'Missing value after --mode'
          return 2
        fi
        mode=$2
        shift 2
        ;;
      --mode=*)
        mode=${1#--mode=}
        shift
        ;;
      -h|--help)
        usage
        return 0
        ;;
      *)
        app_log_error "Unsupported argument: $1"
        return 2
        ;;
    esac
  done

  case "$mode" in
    text)
      app_log_info 'Emitting text'
      printf 'service=demo\n'
      ;;
    json)
      if app_require_external jq; then
        :
      else
        return $?
      fi

      app_log_info 'Emitting JSON'
      if jq -n --arg service 'demo' '{service: $service}'; then
        return 0
      else
        local rc=$?
        app_log_error "jq failed: rc=$rc"
        return "$rc"
      fi
      ;;
    *)
      app_log_error "Invalid mode: $mode"
      return 2
      ;;
  esac
}

if main "$@"; then
  exit 0
else
  rc=$?
  exit "$rc"
fi
~~~

### Running the Script

~~~bash
bash ./bin/inspect.sh --help
bash ./bin/inspect.sh --mode text
bash ./bin/inspect.sh --mode=json
~~~

If `jq` is not installed, JSON mode reports an error while `--help` and text mode still work.

### Reviewing the Design

1. The entry point locates libraries relative to the script's directory.
2. Libraries do not execute workflows on `source`.
3. `main` validates arguments, directs logic, and returns status.
4. Dependencies are checked only when the active mode needs them.
5. Executable presence checks do not replace checking `jq`'s actual exit code.
6. JSON mode's stdout contains strictly JSON; logs go to stderr.
7. Never concatenates inputs into a command string for `eval`.
8. `main`'s exit status propagates to the script process.

**Limitation:** `type -P jq` neither verifies `jq`'s version/configuration nor checks binary provenance; production workflows should add extra checks if required.

## 38. Testing the Sample CLI and Exit Codes

| Invocation | Expected Result |
| --- | --- |
| `bash ./bin/inspect.sh --help` | Prints usage, status `0` |
| `bash ./bin/inspect.sh --mode text` | Prints `service=demo`, status `0` |
| `bash ./bin/inspect.sh --mode=json` | Prints JSON if `jq` works |
| `bash ./bin/inspect.sh --mode xml` | Reports invalid mode, status `2` |
| `bash ./bin/inspect.sh --mode` | Reports missing value, status `2` |
| `bash ./bin/inspect.sh --unknown` | Reports unsupported option |
| Source `lib/logging.sh` | Functions load; entire CLI does not run |
| Run from another working directory | Still loads the right files when structured properly |

Capturing status:

~~~bash
bash ./bin/inspect.sh --mode xml
rc=$?

printf 'Exit=%s\n' "$rc"
~~~

Read `$?` **immediately after the command under test**. Any `printf` or subsequent assignment/command can overwrite it.

Separating streams:

~~~bash
bash ./bin/inspect.sh --mode text > './out.txt' 2> './err.txt'
rc=$?
~~~

Use files only inside a dedicated practice directory: `>` creates or overwrites files of the same name.

## 39. Troubleshooting Checklist When Loading Libraries

When a script reports a missing function or dependency:

1. **Which shell is executing?** Bash, POSIX `sh`, Git Bash, or PowerShell?
2. Does the library file exist at the **resolved path** passed to `source`?
3. What working directory is the entry point in? Is `PWD` confused with script directory?
4. Does the library have a syntax error, failing top-level command, or early `return`?
5. Was the function defined and then overwritten by another file?
6. Is the function truly a Bash function? Check `declare -F`.
7. Is the command name truly an executable? Check `type -a`, `type -P`.
8. Does CI's `PATH` differ from your local terminal?
9. Is a function or alias shadowing an executable of the same name?
10. Does the binary execute and support the required feature/version?
11. Did the external tool fail due to files, permissions, config, network, or data rather than `PATH`?
12. Is the function running in a pipeline/subshell so variable updates never reach the caller?
13. Did import-time logs pollute stdout and break machine-readable data?
14. Was an error code masked by `local x=$(cmd)` or a succeeding trailing command?
15. Was `set -e` enabled assuming every inner failure aborts automatically?
16. Was `eval` used, or was untrusted data sourced?
17. Did the library silently change `IFS`, `PWD`, `PATH`, traps, or shell options?
18. Were tokens or secrets exposed in traces or logs?

## 40. Common Misconceptions

| Claim / Symptom | Reality |
| --- | --- |
| "`source` only imports functions." | `source` **executes the whole file** in the current environment |
| "Running `bash lib.sh` loads functions." | That spawns a child Bash; functions do not return to the caller |
| "`local` always isolates every variable." | Only declared variables per function semantics; Bash uses dynamic scoping |
| "`return 1234` returns an arbitrary integer." | `return` is a bounded exit status, not a data channel |
| "`command -v git` guarantees a Git executable." | The name may resolve to a function, alias, or builtin |
| "Finding `git` in `PATH` means Git will work." | Version, permissions, repo, runtime deps, and data still matter |
| "A library can enable `set -euo pipefail` for callers." | Sourcing alters policy for the whole calling script |
| "An import guard always makes a library safe." | Guards don't prevent prior side effects, collisions, or half-init state |
| "Logging to stdout is harmless." | It corrupts JSON/CSV/IDs expected by callers |
| "`local out=$(cmd)` preserves `cmd`'s error code." | The `local` builtin can mask the substitution's status |
| "`source` lets functions update variables outside pipelines." | Call-site pipeline subshells still apply |
| "`type -P` proves a binary is trustworthy." | It only locates a path; it checks neither origin nor contents |
| "POSIX `sh` supports `BASH_SOURCE` and arrays." | No |
| "PowerShell modules work like Bash `source`." | PowerShell has distinct module scope, exports, and metadata |
| "`Get-Module -ListAvailable` checks all dependencies." | It discovers modules only, not native tools |

## 41. Practice Exercises with Answers

### Exercise 1 — Load or Run?

File `lib/common.sh` contains only:

~~~bash
hello() { printf 'hello\n'; }
~~~

Compare:

~~~bash
bash ./lib/common.sh
source ./lib/common.sh
~~~

**Answer:** the first spawns a child Bash; the function does not persist in the parent shell. The second loads the function into the current shell so `hello` can be called.

### Exercise 2 — Global vs. Local Variables

~~~bash
mode=outer

demo() {
  local mode=inner
  printf '%s\n' "$mode"
}

demo
printf '%s\n' "$mode"
~~~

**Answer:** prints `inner` and then `outer` because `local` shadows the caller's variable during the function call.

### Exercise 3 — Returning Validation Status

Write a function taking exactly one non-empty parameter; return `2` on wrong count and `1` if empty.

**Answer:**

~~~bash
require_nonempty() {
  (( $# == 1 )) || return 2
  [[ -n "$1" ]]
}
~~~

### Exercise 4 — Checking a Command Name

**Requirement:** check whether `git` resolves via command lookup.

**Answer:**

~~~bash
if command -v git > /dev/null 2>&1; then
  printf 'found\n'
else
  printf 'missing\n' >&2
fi
~~~

### Exercise 5 — Executable Instead of Function

**Requirement:** find the `git` executable path in Bash.

**Answer:**

~~~bash
if path=$(type -P git); then
  printf '%s\n' "$path"
else
  printf 'missing executable\n' >&2
fi
~~~

This result does not verify file provenance.

### Exercise 6 — Preserving `argv`

Why is `"$@"` better than `$*` for wrappers?

**Answer:** `"$@"` preserves each argument's boundaries, including spaces, wildcards, and empty strings; unquoted `$*` splits and globs wrongly.

### Exercise 7 — `local` Masking Errors

~~~bash
f() {
  local output=$(false)
  printf '%s\n' "$?"
}
f
~~~

**Answer:** usually prints `0` because `local` succeeded. Separate declaration and assignment, then check the substitution's status.

### Exercise 8 — Loading from Another Directory

**Requirement:** `bin/run.sh` needs to load `lib/common.sh` alongside `bin`.

**Answer:**

~~~bash
script_dir=$(
  cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
    pwd -P
) || exit 1

source "$script_dir/../lib/common.sh"
~~~

Define an explicit symlink policy if deployment uses symlinks.

### Exercise 9 — Optional Dependencies

**Question:** a CLI has text and JSON modes. Should `jq` be mandatory before printing `--help`?

**Answer:** no, if help and text modes do not use `jq`. Check `jq` **when running JSON mode**, unless preflight rules explicitly mandate all tools upfront.

### Exercise 10 — `set -e`

**Question:** should you rely on `set -e` to abort commands inside a function when the function is called inside an `if`?

**Answer:** no. `errexit` has contextual exceptions; functions should check the status of required steps explicitly.

### Exercise 11 — Functions in Pipelines

~~~bash
counter=0
inc() { counter=$((counter + 1)); }

printf '%s\n' a b | while read -r line; do inc; done
printf '%s\n' "$counter"
~~~

**Answer:** in default Bash, prints `0`; the loop runs in a pipeline subshell. Sourcing the function does not change pipeline scoping.

### Exercise 12 — POSIX `sh`

**Requirement:** use portable syntax to load a library file.

**Answer:**

~~~sh
. ./lib/common.sh
~~~

Do not assume POSIX `sh` has `source`, `local`, `BASH_SOURCE`, or `declare -F`.

### Exercise 13 — PowerShell Dot-Sourcing

Two commands:

~~~powershell
& .\helpers.ps1
. .\helpers.ps1
~~~

**Answer:** `&` invokes the script; `.` with space **dot-sources** into the current scope so function/variable definitions persist per PowerShell rules. Dot-source only trusted code.

### Exercise 14 — PowerShell Module Discovery

**Requirement:** check whether module `MyTools` is available and import it with error handling.

**Answer:**

~~~powershell
$found = Get-Module -ListAvailable -Name 'MyTools'

if ($null -eq $found) {
    throw 'Module not found'
}

Import-Module 'MyTools' -ErrorAction Stop
~~~

### Exercise 15 — Is Less Code Duplication Always Better?

**Question:** a 30-line script has two tiny functions, runs once, and is never reused by other projects. Must you split out three libraries?

**Answer:** no. Splitting should serve **clear responsibilities, testability, and reuse**, not a rule that "more files equals more professional."

## 42. Pre-CI Checklist

- [ ] Does every function have **one responsibility** and an explicit parameter contract?
- [ ] Do I distinguish **`source`** from **running a child Bash**?
- [ ] Are libraries loaded via stable paths independent of the current working directory?
- [ ] Did I avoid `$0` when locating a sourced Bash library file?
- [ ] Are all dynamic arguments quoted using `"$@"` or arrays?
- [ ] Do temporary variables use `local` where appropriate without implicitly relying on dynamic scoping?
- [ ] Did I avoid using `return` to transport arbitrary data?
- [ ] Do logs and errors go to stderr while stdout adheres strictly to the data format?
- [ ] Are exit codes of command substitutions and external programs checked immediately?
- [ ] Did I avoid `local x=$(cmd)` whenever `cmd`'s status is needed?
- [ ] Do libraries avoid `exit`, `cd`, changing `IFS`, `PATH`, strict mode, or global `trap` at import time?
- [ ] Do I understand import guards and function-name collisions?
- [ ] Are libraries free of uncontrolled circular `source` dependencies?
- [ ] Do I distinguish `command -v`, `declare -F`, and `type -P`?
- [ ] Do I check **optional** tools only when the active feature requires them, if contracted?
- [ ] Do I verify version/feature support when command presence alone is insufficient?
- [ ] Do I avoid running executables or sourcing libraries from untrusted locations?
- [ ] Do I recognize that functions inside pipelines can lose variable updates to the parent shell?
- [ ] Have I tested missing dependencies, empty inputs, paths with spaces, and failing external programs?
- [ ] Do I know the exact target interpreter: Bash, POSIX `sh`, or PowerShell?
- [ ] Have I ensured secrets are never printed in logs or traces?

## 43. Key Takeaways

**Bash functions are reusable units of logic; Bash libraries are files of function definitions loaded via `source` or `.` into the current shell environment.** `source` differs from `bash file.sh`: it can directly mutate caller state. Consequently, libraries should have **minimal side effects on import**, clear prefixed function names, `local` temporary variables, `"$@"` parameter forwarding, and strict separation between stdout data and stderr diagnostics.

**Dependency checks must answer the exact question needed.** `command -v` checks whether a command name resolves via lookup, which might match an alias, function, or builtin. `declare -F` checks for a Bash function; `type -P` finds an executable on `PATH`. A tool's presence never guarantees **version, runnability, permissions, provenance, or business success**. Check according to the active feature and inspect the exit status of real operations.

Separating **entry points**, **libraries**, and **tests** makes automation far more reliable because each layer owns clear responsibilities. Bash `source`, POSIX `.`, PowerShell dot-sourcing, and PowerShell modules each follow different scoping rules; never copy patterns mechanically across shells. A well-organized library tells callers **which dependencies are required, which arguments it accepts, where results go, which state changes, and how failures are signaled**.
