# Loading Libraries with `source` or the Dot Command in the Appropriate Shell

A script that starts out simple usually keeps every command in a single file. Once multiple scripts need the same logging, path-validation, argument-handling, or config-normalization functions, copying identical blocks across files breeds bugs and maintenance pain. The natural solution is extracting shared functions into a **library** and loading it into the appropriate execution environment.

In the shell, however, "loading a library" **does not mean passively reading data**. Commands like `source` or `.` in Bash/POSIX shell, and **dot-sourcing** in PowerShell, can **execute every statement in the file right at load time**. That code can define functions, assign variables, change the current directory, install traps, or even terminate the running session. Consequently, how you load a library ties directly into **scope, `PATH`, quoting, I/O streams, and exit codes**.

This lesson belongs to the **Functions and Libraries** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module: mastering the command-line environment, paths, quoting, environment variables, pipelines, scripts, and process control while distinguishing Bash, POSIX `sh`, and PowerShell for safe, testable automation.

**Learning Objectives**

- Distinguish **loading code into the current session** from **running a script in a separate process or scope**.
- Master `source file` and `. file` syntax in Bash, and `. file` in POSIX `sh`.
- Use **dot-sourcing** in PowerShell: `. ./helpers.ps1` or `. "$path"`.
- Understand the differences among PowerShell's dot operator `.`, call operator `&`, and `Import-Module`.
- Resolve library paths safely even when the caller's working directory differs from the script's location.
- Control variables, functions, positional arguments, errors, status codes, and side effects after loading.
- Design reusable libraries that "only declare, never auto-execute business logic."
- Detect and fix import failures, name collisions, missing files, trust-boundary issues, and version differences.
- Practice testing Bash and PowerShell libraries using read-only, non-destructive examples.

## 1. What Is a Shell Library?

In this lesson's context, a **shell library** is a file containing functions, constants, or definitions meant to be reused by multiple scripts.

Example project layout:

~~~text
project/
├── bin/
│   ├── inspect-logs.sh
│   └── inspect-logs.ps1
├── lib/
│   ├── common.sh
│   └── common.ps1
└── sample-data/
    └── app.log
~~~

Scripts under `bin/` might call a `log_info` function defined in `lib/common.sh`, or `Write-AppInfo` defined in `lib/common.ps1`.

Without **loading** the library, the function name does not yet exist in the script's session. Only after loading it properly can the function be called.

Still, a shell library differs from a compiled package or pure JSON data file:

- When loaded, the shell **parses and executes** statements in the file sequentially.
- Function definitions register functions in the appropriate scope.
- Variable assignments, `cd`, option changes, or stdout writes can also occur.
- On error, status and control flow depend on the shell type, mode, and call site.

**Good library contract:** at load time, only declare needed functions/configuration; never automatically delete/move files, send network requests, or emit business data.

## 2. Syntax Comparison Table Across Shells

| Environment | Load Code into Calling Scope | Run Script Separately | Notes |
| --- | --- | --- | --- |
| Bash | `source ./lib/common.sh` or `. ./lib/common.sh` | `bash ./lib/common.sh` or `./lib/common.sh` (if executable) | `source` is a Bash builtin; `.` is equivalent in Bash in typical usage |
| POSIX `sh` | `. ./lib/common.sh` | `sh ./lib/common.sh` | `source` **is not guaranteed by POSIX** |
| PowerShell | `. ./lib/common.ps1` | `& ./lib/common.ps1` or `./lib/common.ps1` | Dot-sourcing loads into calling scope; `&` runs in child scope |
| PowerShell module | `Import-Module ./lib/AppTools.psm1` | Not equivalent to running a `.ps1` script | Modules have their own scope and export/import mechanism |

The key point is that while `.` in Bash/POSIX `sh` and PowerShell both represent **executing a file's contents in the calling environment**, their exact syntax, scoping, arguments, paths, and error semantics **are not identical**.

Never copy one shell's command into another just because both start with a dot:

~~~bash
# Bash / POSIX sh:
. ./lib/common.sh
~~~

~~~powershell
# PowerShell:
. ./lib/common.ps1
~~~

These are **two snippets in two different languages**, not two ways of calling a shared library across Bash and PowerShell.

## 3. Bash: `source` and the Dot Command

In Bash, these two forms are generally equivalent:

~~~bash
source ./lib/common.sh

. ./lib/common.sh
~~~

They execute `common.sh` **inside the shell running the command**. If the file contains:

~~~bash
# common.sh
greet_user() {
    printf 'Hello, %s\n' "$1"
}

APP_MODE='development'
~~~

After loading in the same Bash session:

~~~bash
source ./common.sh

greet_user 'Lan'
printf 'Mode: %s\n' "$APP_MODE"
~~~

Both the `greet_user` function and the `APP_MODE` variable are accessible in the current shell according to Bash rules.

### 3.1. Loading Does Not Automatically Invoke Functions

Defining a function:

~~~bash
validate_name() {
    [[ -n "$1" ]]
}
~~~

only registers `validate_name`. Its **body does not run** until called:

~~~bash
if validate_name 'report'; then
    printf 'Valid name\n'
fi
~~~

Library design should leverage this boundary: *define functions at load time, execute business logic when the caller asks*.

### 3.2. Sourcing a Library vs. Running a Script with `bash`

Compare these calls:

~~~bash
# Run the file in a separate Bash process.
bash ./lib/common.sh

# Load its contents into the current Bash shell.
source ./lib/common.sh
~~~

The first starts another Bash process. Normal shell functions and variables created in the child process **do not return to the parent process**. The second modifies the current shell itself.

A dangerous case:

~~~bash
# Do not use in a shared library:
cd /some/other/directory
~~~

If a file with that line is sourced, **the caller's working directory changes**. That is not a minor implementation detail: relative paths in all subsequent commands can resolve completely differently.

## 4. POSIX `sh`: Use the Dot, Do Not Rely on `source`

In POSIX `sh`, the standard syntax to load a shell file is:

~~~sh
. ./lib/common.sh
~~~

Do not write:

~~~sh
# Not guaranteed to work on every POSIX sh:
# source ./lib/common.sh
~~~

Reason: `source` is common in Bash, Zsh, and some other shells, but it is **not a required POSIX `sh` builtin**. For instance, a minimal `dash` shell may reject `source`.

A library targeting POSIX `sh` must also avoid Bash-only syntax:

| Feature | Bash | Minimal POSIX `sh` |
| --- | --- | --- |
| Load library | `source file` or `. file` | `. file` |
| Conditional test | `[[ ... ]]` or `[ ... ]` | `[ ... ]` |
| Indexed arrays | `array=(a b)` | Not guaranteed |
| NUL read with `read -d` | Yes | Not guaranteed |
| `local` in functions | Supported in Bash | Not guaranteed by POSIX |
| `$BASH_SOURCE` | Yes | Not available |
| Process substitution `<(...)` | Yes | Not guaranteed |

A sample POSIX library:

~~~sh
# lib/posix-common.sh
log_info() {
    printf 'INFO: %s\n' "$*" >&2
}

is_nonempty() {
    [ -n "$1" ]
}
~~~

Load with:

~~~sh
. ./lib/posix-common.sh

log_info 'Started'
if is_nonempty 'example'; then
    printf 'Accepted\n'
fi
~~~

**Note:** `"$*"` in `log_info` intentionally joins arguments into **a single log message string**. It is unsuitable for forwarding pathnames or `argv` lists. When a wrapper must pass arguments intact to another command, use `"$@"`.

### 4.1. Library Names and `PATH`

With the dot command, a pathname containing `/` such as `./lib/common.sh` locates the file relative to the working directory. A bare name **without `/`** such as `. common.sh` can be searched via `PATH` per shell rules.

Never rely on the current directory being implicitly searched via `PATH`: `PATH` configurations vary across developer machines, CI runners, and services. Always supply an **explicit path** to the library file.

## 5. Current Shell, Subshell, and Child Process

Bash has distinct execution scopes to keep straight:

~~~bash
# A. Load directly into the current shell.
source ./lib/common.sh

# B. Load inside a subshell created with parentheses.
(
    source ./lib/common.sh
    greet_user 'Lan'
)

# C. Run the file in a separate Bash process.
bash ./lib/common.sh
~~~

Option B is useful when you want to use a library for a task **without leaving variable or shell-option changes behind in the parent shell**. However, the subshell still retains file read/write and external command permissions; it is not a security sandbox.

A self-contained demo needing no external file:

~~~bash
VALUE='before'

(
    VALUE='inside-subshell'
    printf 'Child value: %s\n' "$VALUE"
)

printf 'Parent value: %s\n' "$VALUE"
~~~

The outer value remains `before`, while code inside the subshell sees `inside-subshell`.

### 5.1. Environment Variables Do Not Flow Upward from Child to Parent

~~~bash
# Inheritance-direction example; no files needed.
APP_LABEL='parent'
export APP_LABEL

bash -c 'APP_LABEL=child; printf "%s\n" "$APP_LABEL"'

printf '%s\n' "$APP_LABEL"
~~~

Modifying a variable in a child process does not alter the parent shell. `source`, by contrast, runs in the current environment, so an assignment inside a library persists after loading.

### 5.2. The Dot Command Is Not a Directory Dot

- `.` as the **dot builtin command name**: `. ./lib/common.sh`.
- `.` inside the pathname `./lib/common.sh` refers to the **current working directory**.
- `..` inside a pathname refers to the parent directory.
- `.` in PowerShell also serves distinct syntactic roles in the language.

The space between tokens is critical; `. ./lib/common.sh` is the *dot command* taking a *file path*, not a single concatenated pathname.

## 6. Which Path Should Locate the Library?

A common mistake:

~~~bash
# May work only when CWD is the project root.
source ./lib/common.sh
~~~

If the script is invoked from another directory:

~~~bash
cd /tmp
bash /path/to/project/bin/inspect-logs.sh
~~~

then `./lib/common.sh` resolves **from `/tmp`**, not from `/path/to/project/bin`. This triggers "No such file or directory" even though the library sits right inside the project.

### 6.1. Bash: Locating a Library Relative to the Script File Itself

In a Bash script **executed as a file**, you can determine the script's directory:

~~~bash
#!/usr/bin/env bash

script_dir=$(
    cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
    pwd -P
) || {
    printf 'Cannot resolve script directory\n' >&2
    exit 1
}

library_path="$script_dir/../lib/common.sh"

if [[ ! -f "$library_path" ]]; then
    printf 'Missing library: %s\n' "$library_path" >&2
    exit 1
fi

source "$library_path"
~~~

Explanation:

1. `${BASH_SOURCE[0]}` normally refers to the path of the Bash file being executed/sourced, unlike `$0` in all contexts.
2. `dirname` extracts the directory containing the file.
3. `cd ... && pwd -P` runs inside **command substitution / a subshell**, so it does not change the caller's CWD; `pwd -P` resolves physical directories across any symlinks involved.
4. `"$library_path"` keeps a path with spaces as **one argument**.
5. `[[ -f ]]` is a preliminary check; it does not eliminate permission errors, races, or subsequent file replacement.

This pattern belongs in an **entry-point script**. Do not copy `exit 1` verbatim into a sourced library: when loaded in the current shell, it can terminate the caller's entire session.

**Limitation:** `BASH_SOURCE` and `pwd -P` do not automatically solve every case where the script file itself is a **symlink** to another location, or where projects have unusual mounts. When a project permits symlinked entry points, adopt an explicit policy defining whether "script directory" means the symlink's location or the target file's location.

### 6.2. PowerShell: `$PSScriptRoot` Covered in Its Own Section

PowerShell provides `$PSScriptRoot` in script contexts rather than `${BASH_SOURCE[0]}`. Apply each shell's own syntax and scoping mechanisms rather than translating Bash character-by-character into PowerShell.

## 7. Paths with Spaces, Wildcards, and Unusual Names

A library might live at a path such as:

~~~text
/home/dev/My Projects/demo/lib/common.sh
C:\Users\Dev\My Projects\demo\lib\common.ps1
~~~

In Bash:

~~~bash
library='/home/dev/My Projects/demo/lib/common.sh'

# Pass a quoted pathname.
source "$library"
~~~

Do not write:

~~~bash
# Unquoted: may split into multiple words and glob.
# source $library
~~~

In PowerShell, the corresponding syntax is:

~~~powershell
$library = 'C:\Users\Dev\My Projects\demo\lib\common.ps1'

# Dot-sourcing a path containing spaces.
. "$library"
~~~

PowerShell's `.` operator also takes a **path argument**; leave whitespace between the dot and the path expression. Quoting a path with spaces **does not make untrusted file contents safe**: quoting preserves the pathname, not code authenticity.

When a library path is not found, never silently fall back to executing another identically named file from `PATH` or the current directory just to "keep going." Treat a missing or misconfigured library as a **configuration error**.

## 8. Libraries Should Not Auto-Run `main` on Load

An anti-pattern:

~~~bash
# lib/common.sh
log_info() {
    printf 'INFO: %s\n' "$*" >&2
}

# DO NOT DO THIS: sourcing immediately executes business logic.
# main "$@"
~~~

If a caller sources this file, `main "$@"` runs immediately on load, potentially consuming the **caller's positional arguments**. A good library should only **declare** functions and constants, leaving the caller to invoke them explicitly:

~~~bash
source "./lib/common.sh"
log_info 'Begin work'
~~~

For a file intended to be **both directly executable and sourceable**, Bash supports a guard:

~~~bash
#!/usr/bin/env bash

main() {
    printf 'Run as a standalone script\n'
}

# The line below is a Bash-specific check.
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi
~~~

When executed directly with Bash, the condition normally holds; when sourced from another Bash script, `$0` typically refers to the caller, so `main` is not invoked. This is neither portable across all shells nor a security boundary; for important shared scripts, keeping **library files** separate from **entry points** is usually cleaner.

## 9. Verifying a Library Loaded Before Calling Functions

In Bash:

~~~bash
source "./lib/common.sh"

if declare -F log_info >/dev/null; then
    log_info 'Library loaded'
else
    printf 'Missing log_info function\n' >&2
    exit 1
fi
~~~

`declare -F` is a Bash builtin. In POSIX `sh`, you can probe a command/function name with `command -v`, though it also matches **external commands or builtins** of the same name; it is not a strict function-only classifier like `declare -F`.

~~~sh
. ./lib/posix-common.sh

if command -v log_info >/dev/null 2>&1; then
    log_info 'Library loaded'
else
    printf 'log_info is unavailable\n' >&2
    exit 1
fi
~~~

In larger applications, prefix function names to avoid colliding with aliases, builtins, or executables on `PATH`: `app_log_info`, `app_require_file` instead of `log`, `check`.

## 10. Parameters and Positional Arguments with `source` in Bash

Bash lets you pass arguments **after the filename** to the `source` builtin:

~~~bash
# lib/show-arguments.sh
show_library_args() {
    printf 'argc=%s\n' "$#"
    printf 'arg=<%s>\n' "$@"
}

show_library_args "$@"
~~~

Illustrative call:

~~~bash
source ./lib/show-arguments.sh 'one two' '' 'three'
~~~

In Bash, when arguments are passed this way, `$1`, `$2`, and `"$@"` while executing the sourced file reflect the **arguments passed to `source`**; once `source` finishes, Bash restores the caller's positional parameters accordingly. The empty string `''` still counts as **one argument**.

Nevertheless, avoid designing libraries where **loading itself performs work driven by `"$@"`**. That makes libraries hard to test and gives loading side effects. Clearer is:

~~~bash
source ./lib/show-arguments.sh

# Functions are loaded first, then called with explicit arguments.
show_library_args 'one two' '' 'three'
~~~

In POSIX `sh`, passing extra arguments after `. file` **is not a portable POSIX-guaranteed interface like Bash's**. To support multiple shells, pass parameters to loaded functions rather than relying on dot-command arguments.

### 10.1. Do Not Mutate Caller Positional Parameters on Load

A library file containing:

~~~bash
# Do not place at top level of a shared library:
# set -- one two three
~~~

can alter the calling shell's positional parameters in unexpected contexts, especially when dot-sourced **without replacement arguments**. Place such logic inside functions or use local variables/arrays instead of mutating global `$@`.

### 10.2. Difference Between `"$@"` and `"$*"`

~~~bash
forward_arguments() {
    another_command "$@"
}

join_for_display() {
    printf 'Arguments: %s\n' "$*"
}
~~~

`"$@"` preserves **each individual argument**, including empty and whitespace-containing arguments. `"$*"` joins everything into **one string**, suitable only when intentionally formatting a display message. When a wrapper receives pathnames, use `"$@"`.

## 11. Exit Status of `source`, `return`, and `exit`

Loaded code is still executed code. A file can invoke `return` to end sourcing early while returning a status to the caller:

~~~bash
# lib/validate-mode.sh, intended for source only.
if [[ -z ${APP_MODE-} ]]; then
    printf 'APP_MODE is required\n' >&2
    return 2
fi

validated_mode=$APP_MODE
return 0
~~~

Caller:

~~~bash
APP_MODE='preview'

if source ./lib/validate-mode.sh; then
    printf 'Library validation succeeded\n'
else
    status=$?
    printf 'Library validation failed (code %s)\n' "$status" >&2
fi
~~~

**Note:** top-level `return` is **valid only when a file is sourced** or inside a function. If the file is executed directly, top-level `return` is an error. Document clearly that the file is a "source-only library," not an executable script.

`source` in Bash normally returns the status of the **last command executed in the file** or the status specified by `return N`. If the file is missing, has a parse error, or an internal command fails unhandled, outcomes vary by context.

### 11.1. `exit` in a Library Can Terminate the Caller Shell

~~~bash
# SERIOUS RISK: never place in a shared library.
# exit 1
~~~

If a library is sourced in an interactive shell or a main script, `exit` can **close the calling shell itself**. This is a prime reason never to write a function library in entry-point style.

When signaling errors to the caller:

- Use `return N` from a function, or from the top level of a source-only file.
- Emit error messages to stderr as appropriate.
- Let the **entry point** decide whether to `exit N`.
- For "optional" config sources, let the caller inspect `source`'s status rather than having the file terminate the shell.

### 11.2. Do Not Lose the Original Status

~~~bash
if source "$library_path"; then
    printf 'Loaded library\n'
else
    status=$?
    printf 'Cannot load library: code=%s\n' "$status" >&2
    exit "$status"
fi
~~~

In the `else` branch, `$?` still holds the status of the `source` attempt before any other command overwrites it.

Do not write:

~~~bash
# Wrong when the original status is needed:
# if ! source "$library_path"; then
#     status=$?   # Status of negation ! is normally 0.
# fi
~~~

`!` inverts the exit status, so to retain the **original code**, use `if source ...; then ... else status=$?`.

## 12. Side Effects: Variables, Shell Options, `trap`, `IFS`, and Working Directory

Loading a library into the current shell can unintentionally alter execution state. The following operations, if placed **at top level** of a sourced file, affect the caller:

| Operation in Library File | Risk to Caller |
| --- | --- |
| `cd some-directory` | Subsequent relative paths resolve from a different CWD |
| `PATH=...` or `export NAME=...` | Command lookup and child process environment change |
| `set -e`, `set -u`, `set -o pipefail` | Caller's error and unset-variable handling changes |
| `shopt -s nullglob` | Bash pathname globbing changes |
| `IFS=...` | Word splitting and `read` behavior change |
| `trap ... EXIT` | Caller's exit/cleanup handlers get overwritten or collide |
| `umask ...` | Default permissions on newly created files change |
| `alias ...` | Shell command parsing can change contextually |
| `exit N` | Can terminate the sourcing script or shell session |
| Unneeded `printf` | Can corrupt stdout of scripts generating JSON/CSV |

**Design rule:** a library's top level should contain only minimal declarations. Shell options, CWD, traps, and exit policy belong in the entry-point script where the caller maintains control.

### 12.1. `local` Also Has Surprises

In Bash, `local` scopes variables inside functions, yet **Bash uses dynamic scoping** for local variables: a called function can see the caller's local variables if names match and are not shadowed.

Never write library functions that implicitly depend on a `tmp` or `result` variable living in an outer function. Prefer receiving values via arguments and giving local variables descriptive names.

Example:

~~~bash
lib_uppercase() {
    local value=$1
    printf '%s\n' "${value^^}"
}
~~~

`${value^^}` is **Bash-specific** uppercase expansion, unsuitable for POSIX `sh`. If the library must run under `sh`, choose portable syntax/tools.

### 12.2. Do Not Silently Modify `PATH` on Load

Some libraries try to "fix `PATH`" at top level:

~~~bash
# Avoid doing this silently in a shared library:
# PATH="/my/tools:$PATH"
~~~

This alters command lookup order and can cause commands to resolve to unintended executables. If `PATH` needs configuration, let the entry point or environment manager configure it, and verify `command -v` and tool versions before calling.

## 13. Avoiding Repeated Loads, Dependency Cycles, and Name Collisions

When multiple library files source each other, a library can end up loaded multiple times:

~~~text
main.sh
  ├─ source lib/logging.sh
  └─ source lib/report.sh
           └─ source lib/logging.sh
~~~

If `logging.sh` only declares functions, reloading merely redefines them. If it installs traps, increments counters, modifies `PATH`, or creates temp files, reloading causes side effects.

### 13.1. Include Guards in Bash Libraries

~~~bash
# lib/logging.sh (Bash-only, must be sourced).

if [[ ${APP_LOGGING_LOADED-} == 1 ]]; then
    return 0
fi

app_log_info() {
    printf 'INFO: %s\n' "$*" >&2
}

app_log_error() {
    printf 'ERROR: %s\n' "$*" >&2
}

APP_LOGGING_LOADED=1
~~~

Explanation:

- `APP_LOGGING_LOADED` is a marker in the **current scope**.
- If already loaded, `return 0` prevents definitions/initialization from running again.
- The variable is set **after** function definitions finish to reduce the risk of marking a failed load as complete.
- The `app_` prefix reduces function-name collisions.
- This guard is a library convention; it does not automatically solve versioning, multiple shell scopes, or reloading code under development.

If an application needs to reload modified code, an include guard can block it; define an explicit reload policy if needed. Never remove guards casually in production if the library has side effects.

### 13.2. Circular Dependencies

Suppose `a.sh` sources `b.sh`, and `b.sh` sources `a.sh`. Without guards or a clean dependency structure, the cycle can recurse until errors or resource exhaustion occur.

Better structure:

~~~text
common.sh        <- declares only shared helpers
   ^      ^
   |      |
a.sh          b.sh
   \          /
      main.sh
~~~

Place shared dependencies at a lower layer and have the entry point load files in a known order, rather than having libraries recursively hunt and execute an unclear dependency tree.

### 13.3. Guards Do Not Replace Version Management

Suppose one script expects `app_log_info`, while an earlier-loaded library supplied a different implementation. `APP_LOGGING_LOADED=1` can prevent the script from loading the version it expects.

In larger tools, manage versions/APIs explicitly, bound scope, verify functions adhere to their contract, or move to a proper language module/package system as complexity grows.

## 14. Bash Library: Complete Example with Caller

The goal is **reading a file's metadata** without modifying data. The library file only defines functions; the main script handles arguments, preconditions, and exit codes.

**First file — `lib/file-info.sh`**

~~~bash
# Requires Bash; intended for source only.

if [[ ${APP_FILE_INFO_LOADED-} == 1 ]]; then
    return 0
fi

app_log_error() {
    printf 'ERROR: %s\n' "$*" >&2
}

app_require_regular_file() {
    local path=$1

    if [[ ! -f "$path" ]]; then
        app_log_error "Not a regular file: $path"
        return 3
    fi
}

app_print_file_info() {
    local path=$1

    if ! app_require_regular_file "$path"; then
        return 3
    fi

    # Display name only (does not read/compress/delete file).
    printf 'file=%q\n' "$path"
}

APP_FILE_INFO_LOADED=1
~~~

**Second file — `bin/inspect-file.sh`**

~~~bash
#!/usr/bin/env bash

main() {
    if (( $# != 1 )); then
        printf 'Usage: %s FILE\n' "$0" >&2
        return 2
    fi

    local script_dir=''
    local lib=''

    script_dir=$(
        cd -- "$(dirname -- "${BASH_SOURCE[0]}")" &&
        pwd -P
    ) || return 4

    lib="$script_dir/../lib/file-info.sh"

    if [[ ! -f "$lib" ]]; then
        printf 'Missing library: %s\n' "$lib" >&2
        return 4
    fi

    if source "$lib"; then
        :
    else
        local status=$?
        printf 'Library failed (code=%s)\n' "$status" >&2
        return 4
    fi

    app_print_file_info "$1"
}

main "$@"
exit $?
~~~

**Execution flow:**

1. Entry point validates argument count.
2. Resolves library path relative to the script file.
3. Performs a preliminary check for library presence and loads it with `source`.
4. Calls the loaded function, forwarding the pathname via `"$1"`.
5. The function validates and prints only results on stdout, errors on stderr.
6. `main` returns status to the entry point, which calls `exit`.

Examples **do not execute merely from reading this lesson**. When practicing, create files in a dedicated folder and inspect paths and contents before running; they require no source-data modifications.

### 14.1. Limitations of the Example

- `-f` follows symlinks to regular files; the example has no symlink-blocking policy. For sensitive workflows, add symlink/TOCTOU policies and verify at actual use time.
- `printf '%q'` produces a Bash-escaped representation for debugging, not JSON or a binary format for external parsers.
- `app_require_regular_file` implicitly returns `0` from the `if` statement when valid in typical Bash; an explicit `return 0` is easier to maintain.
- Because the script only prints name metadata, no file handles need closing. If future code opens/writes files, enforce error handling and cleanup.

### 14.2. Minimal POSIX `sh` Version

When only sharing functions on `sh`, the library should use `.` and POSIX syntax:

~~~sh
# lib/posix-helpers.sh
app_log_error() {
    printf 'ERROR: %s\n' "$*" >&2
}

app_is_regular_file() {
    [ -f "$1" ]
}
~~~

Caller:

~~~sh
#!/bin/sh

. ./lib/posix-helpers.sh || exit 4

if app_is_regular_file './sample.txt'; then
    printf 'File exists\n'
else
    app_log_error 'File does not exist'
    exit 3
fi
~~~

This form depends on the working directory for `./lib/posix-helpers.sh`; in production, resolve the library per your deployment contract. Error-handling differences of `.` in non-interactive POSIX shells should be tested on the target shell if loading can fail.

## 15. PowerShell: Dot-Sourcing Executes Code in the Current Scope

PowerShell uses the **dot-sourcing operator** with **a space after the dot**:

~~~powershell
. ./lib/common.ps1
~~~

Or load a path from a variable:

~~~powershell
$libraryPath = './lib/common.ps1'
. "$libraryPath"
~~~

When dot-sourcing, `common.ps1` is **executed in the calling scope**. Functions and variables created under PowerShell scope rules remain available in that scope after dot-sourcing completes.

Sample library:

~~~powershell
# lib/common.ps1
function Get-AppGreeting {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Name
    )

    "Hello, $Name"
}

$AppMode = 'development'
~~~

After dot-sourcing:

~~~powershell
. ./lib/common.ps1

Get-AppGreeting -Name 'Lan'
$AppMode
~~~

Inside the calling scope, `Get-AppGreeting` and `$AppMode` can now be used as newly loaded definitions.

### 15.1. PowerShell Dot-Sourcing Is Not Bash Dot Syntax

~~~powershell
# PowerShell:
. ./lib/common.ps1
~~~

~~~bash
# Bash/POSIX sh:
. ./lib/common.sh
~~~

Despite sharing the dot character, the two files use different languages, variables, functions, scoping rules, and error logic.

- PowerShell uses `$Name`, `function Get-AppGreeting { ... }`, `param(...)`.
- Bash uses `"$name"`, `greet_user() { ...; }`.
- PowerShell has an **object pipeline**, cmdlets, and Error/Verbose/Information streams; Bash typically passes bytes/text through stdout/stderr.
- PowerShell uses `&` as the call operator; Bash uses `&` at the end of a command to background a job. They are **not equivalent syntax**.

Never try to dot-source `common.sh` in PowerShell or `common.ps1` in Bash simply because both are text files.

### 15.2. PowerShell Dot-Sourcing vs. Property Access

In PowerShell:

~~~powershell
# Dot-sourcing has a space after ".":
. ./lib/common.ps1

# Accessing an object property, unrelated to dot-sourcing:
$process.Name
~~~

Two dots look similar yet have different grammatical roles. Do not read `$obj.Name` as a file-loading command.

## 16. PowerShell: Dot-Sourcing vs. the Call Operator `&`

Consider `lib/show-mode.ps1`:

~~~powershell
# lib/show-mode.ps1
$AppMode = 'loaded'

function Get-AppMode {
    $AppMode
}
~~~

When **dot-sourcing**:

~~~powershell
. ./lib/show-mode.ps1

# In the calling scope, both declared names are accessible.
$AppMode
Get-AppMode
~~~

When using the call operator:

~~~powershell
& ./lib/show-mode.ps1

# Normal declarations in the script execute
# in a script/child scope, not loaded into the caller scope.
~~~

`&` runs the script in a **PowerShell child scope** (inside the same PowerShell process for an ordinary `.ps1`), rather than importing normal definitions into the caller scope. Never say `& ./file.ps1` always spawns a new OS process: only invocations like `pwsh -File ./file.ps1` request a new PowerShell process that way.

Comparison table:

| Statement | Execution Scope of `.ps1` | Primary Effect |
| --- | --- | --- |
| `. ./lib/common.ps1` | Current scope | Normal functions/variables can persist in caller |
| `& ./lib/common.ps1` | Child/script scope | Normal functions/variables are not exported to caller |
| `./lib/common.ps1` | Script invocation | Similar to running a script, not dot-sourcing |
| `pwsh -File ./lib/common.ps1` | New PowerShell process | Child process state does not return to parent session |
| `Import-Module ...` | Module scope and import/export mechanism | Used to publish module APIs intentionally |

**Limits of child scope:** never treat `&` as a security sandbox. Code can still write files, access the network, modify the process environment, touch `global:`, or run impactful commands. Scope primarily manages **name/variable/function visibility**, not independent security privileges.

### 16.1. Choosing How to Run by Intent

- Want to **use functions declared** in a helper file inside the caller: consider `. ./helpers.ps1`.
- Want to **run an independent task** and collect only its output: use `& ./job.ps1` (or direct invocation) in PowerShell.
- Want a **reusable API with namespace/export/dependency management**: use a `.psm1` module and `Import-Module`.
- Want **process isolation and an independent exit code**: use `pwsh -File` or an appropriate process-spawning mechanism; do not confuse it with `&`.

## 17. PowerShell: Where You Dot-Source Determines Where Names Exist

An easy detail to miss: dot-sourcing loads into the **current scope at the point of execution**. If you dot-source **inside a function**, declared functions and variables may exist only within that function's scope:

~~~powershell
function Invoke-UsingLibrary {
    # Dot-source inside this function's own scope.
    . ./lib/common.ps1

    # Usable immediately inside the scope that dot-sourced it.
    Get-AppGreeting -Name 'Lan'
}

Invoke-UsingLibrary
~~~

After `Invoke-UsingLibrary` finishes, do not assume `Get-AppGreeting` is registered in the session's global scope. More reliable is loading at the **appropriate script scope** if all functions in the script need it, or moving to a module with explicit exports.

### 17.1. Do Not Use `$global:` to Fix Every Scope Error

You can force definitions into global scope, yet:

~~~powershell
# Not recommended as a general fix:
# $global:AppMode = 'production'
~~~

this causes collisions across scripts/modules and makes session state hard to control. As a library grows, use a module with explicit command exports instead of scattering global variables.

### 17.2. A File with a `param` Block Can Also Be Dot-Sourced

PowerShell accepts parameters when running scripts containing `param(...)`. For example:

~~~powershell
# lib/describe.ps1
param(
    [string] $Label = 'default'
)

function Get-AppLabel {
    $Label
}
~~~

Load with parameters in PowerShell syntax:

~~~powershell
. ./lib/describe.ps1 -Label 'release'

Get-AppLabel
~~~

Even so, dot-sourcing still executes in the current scope. When a file is designed to be **imported strictly as a library**, a more maintainable design puts inputs into **individual function parameters** rather than using a top-level `param` block that creates a dependency on `$Label` in the caller's scope.

## 18. Locating PowerShell Libraries with `$PSScriptRoot`

If an entry point `bin/inspect-logs.ps1` wants to load `lib/common.ps1`, the relative path `./lib/common.ps1` depends on the current working directory, not necessarily the project directory.

Inside a `.ps1` PowerShell script, `$PSScriptRoot` normally refers to **the directory containing the currently executing script file**. Use it to construct explicit paths:

~~~powershell
# bin/inspect-logs.ps1
$libraryPath = Join-Path -Path $PSScriptRoot -ChildPath '../lib/common.ps1'

if (-not (Test-Path -LiteralPath $libraryPath -PathType Leaf)) {
    throw "Missing library: $libraryPath"
}

. "$libraryPath"

Get-AppGreeting -Name 'Lan'
~~~

Explanation:

- `Join-Path` joins paths using provider/path syntax instead of manual string concatenation.
- `$PSScriptRoot` is not the terminal's CWD.
- `Test-Path -LiteralPath` verifies the exact path, even if it contains `[ ]` or literal wildcards.
- `. "$libraryPath"` dot-sources the resolved file.
- `Get-AppGreeting` is available in the appropriate scope for subsequent calls.

This is only a **point-in-time existence check**. It does not verify that the file is trusted, the right version, or unchanged between check and load.

### 18.1. Using `$PSScriptRoot` Inside a PowerShell Module

Inside a `.psm1` file, `$PSScriptRoot` is also useful for locating helper files alongside the module. Still, deciding whether to **dot-source helpers inside module scope** or `Import-Module` a submodule is a dependency/export design choice, not just path concatenation.

### 18.2. `$MyInvocation` Is Not Always a Direct Replacement

PowerShell also has `$MyInvocation` carrying call and script metadata. However, properties like `$MyInvocation.PSScriptRoot` or `$MyInvocation.MyCommand.Path` have context-dependent semantics and can differ from `$PSScriptRoot`. When you need the running script file's directory, prefer `$PSScriptRoot` directly where supported instead of copying arbitrary properties of the caller.

## 19. PowerShell: Library Functions, Parameters, and Output Streams

A helper file must not emit logs onto the **Success stream** on dot-source, because callers may be building JSON or data streams for downstream pipelines.

**File `lib/report-helpers.ps1`:**

~~~powershell
function Get-AppFileSummary {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory)]
        [string] $Path
    )

    $item = Get-Item -LiteralPath $Path -ErrorAction Stop

    if ($item.PSIsContainer) {
        throw "Expected file, got directory: $Path"
    }

    Write-Verbose "Reading metadata of $Path"

    [pscustomobject]@{
        FullName = $item.FullName
        Bytes    = $item.Length
    }
}
~~~

**Caller `bin/report.ps1`:**

~~~powershell
[CmdletBinding()]
param(
    [Parameter(Mandatory)]
    [string] $Path
)

$helper = Join-Path $PSScriptRoot '../lib/report-helpers.ps1'

if (-not (Test-Path -LiteralPath $helper -PathType Leaf)) {
    throw "Missing helper library: $helper"
}

. "$helper"

# Emit data only when the caller explicitly invokes the function.
Get-AppFileSummary -Path $Path -Verbose
~~~

In this invocation:

1. `report-helpers.ps1` is dot-sourced, only **defining functions**.
2. `Get-AppFileSummary` is called with explicit arguments.
3. `Get-Item -LiteralPath` reads metadata of the specified file.
4. `-ErrorAction Stop` turns unreadable-file errors into a catchable terminating error.
5. `Write-Verbose` writes diagnostics on stream `4` rather than polluting Success.
6. `[pscustomobject]` travels down the pipeline for further processing.

This example **only reads metadata** and does not modify the input file.

### 19.1. Do Not Call `Write-Host` to Return Data to a Pipeline

~~~powershell
# Avoid inside functions acting as data providers:
# Write-Host "Result: $result"
~~~

In modern PowerShell, `Write-Host` integrates with the Information stream; it is not an API for returning data objects to `Where-Object` or `ConvertTo-Json`. Use output expressions or `Write-Output` for primary data, and `Write-Verbose`/`Write-Information` for diagnostics.

### 19.2. Do Not Accidentally Emit Top-Level Values on Load

~~~powershell
# Anti-pattern in a library:
# "Loading library..."
# Get-Date
~~~

Expressions emitted by a dot-sourced file become **Success output of the dot-source call itself**, injecting unwanted records into the caller's output. If load notices are needed, use `Write-Verbose` under policy or controlled logging; an ideal library emits no business data when loaded.

## 20. Dot-Sourcing Is Not Equivalent to `Import-Module`

PowerShell has a **module** system using `.psm1` files or `.psd1` manifests. This mechanism is designed for reusable functionality with module scope, command exports, dependencies, and metadata.

Example module `lib/AppTools.psm1`:

~~~powershell
# AppTools.psm1

function Get-AppGreeting {
    [CmdletBinding()]
    param([string] $Name = 'world')

    "Hello, $Name"
}

function Invoke-PrivateHelper {
    'internal-only'
}

Export-ModuleMember -Function Get-AppGreeting
~~~

Caller:

~~~powershell
$modulePath = Join-Path -Path $PSScriptRoot -ChildPath '../lib/AppTools.psm1'

Import-Module -Name $modulePath -ErrorAction Stop

Get-AppGreeting -Name 'Lan'
~~~

Key differences:

- `Import-Module` imports a module's API; it is not equivalent to "copying every variable/function into global scope."
- `Export-ModuleMember` lets the module control which commands are exported; unexported helpers are normally unavailable as public API.
- Modules have **their own scope**, reducing name collisions and side effects from internal variables.
- Modules support metadata/versioning/dependencies better than loose helper files.
- **Importing is not a sandbox:** code in a module still runs with the user/process privileges, so you must still trust the source.

### 20.1. When to Use Dot-Sourcing vs. a Module?

| Scenario | Typical Reasonable Choice | Why |
| --- | --- | --- |
| Two small scripts in one repo share a few functions | Dot-source `helpers.ps1` | Simple, explicit dependencies |
| Need internal helpers inside a `.psm1` | Dot-source helpers **inside the module** | Helpers share module scope |
| Library shared across multiple projects/users | `Import-Module` | Provides module API, exports, versioning |
| Script only needs to run a task and return output | `& ./job.ps1` | Avoids importing definitions into caller |
| Need a separate OS process and exit code | `pwsh -File ...` | Clear process boundary |
| File comes from an untrusted source | Never dot-source/import directly | Loading code executes code |

### 20.2. `Export-ModuleMember` Is Not for Arbitrary `.ps1` Files

`Export-ModuleMember` has meaning in a **module context**, not as a one-line trick to turn any dot-sourced `.ps1` file into a module. For long-lived APIs, choose a true `.psm1`/manifest module; when only a few internal helpers are needed, dot-sourcing works well if scope is managed with discipline.

## 21. Checking for Errors When Loading PowerShell Files

Loading a library can also fail: missing file, insufficient permissions, syntax error, missing dependency, or top-level code throwing a terminating exception.

PowerShell entry-point example:

~~~powershell
$library = Join-Path -Path $PSScriptRoot -ChildPath '../lib/common.ps1'

if (-not (Test-Path -LiteralPath $library -PathType Leaf)) {
    throw "Required library not found: $library"
}

try {
    . "$library"
}
catch {
    throw "Cannot load library '$library': $($_.Exception.Message)"
}
~~~

`try/catch` handles **terminating errors** during loading. If code inside the dot-sourced file emits **non-terminating errors** via `Write-Error` and keeps running, `catch` **will not run automatically**. In shared libraries, define an explicit failure contract:

- When unable to provide a valid API, the library should `throw`.
- For non-mandatory data operations, consider returning results/statuses from functions and letting the caller handle them.
- Do not assume appending `-ErrorAction Stop` after a dot-source operator works like a cmdlet common parameter across all files/syntaxes.
- For cmdlets inside the library, pass `-ErrorAction Stop` on mandatory steps to turn non-terminating errors into catchable failures.

### 21.1. Scripts Blocked by Execution Policy

On some Windows machines, PowerShell execution policy can block running or dot-sourcing `.ps1` files. This is a common cause of load errors.

**Never automatically disable execution policy** or tell learners to apply permissive settings just to bypass an error. Execution policy restricts script loading behavior and **is not a hard security boundary**; check effective policy and organizational requirements before choosing signed scripts, trusted sources, or approved module distribution.

### 21.2. Loading Libraries from a Verified Path

`Test-Path` checks existence only at a single point in time. It does not verify the code is **trusted** or ensure the file will not be swapped right afterward. For libraries used in CI/production, consider:

- Pinning commit/package versions or trusted checksums.
- Auditing ownership and write permissions on the library directory.
- Never allowing arbitrary user input to pick which `.ps1` file gets dot-sourced.
- Avoiding accidental `PATH`/library searches based on the current directory.
- Separating service-account privileges under least privilege.

## 22. Bash: Handling Errors on `source` and Differences with `set -e`

A Bash library file can fail because:

- The specified file does not exist.
- The file has a syntax error (such as an unclosed quote).
- A top-level command returns nonzero.
- The library calls `return N` or `exit N`.
- The caller's shell options alter error handling.

Load-checking pattern:

~~~bash
if [[ ! -f "$library" ]]; then
    printf 'Missing library: %s\n' "$library" >&2
    exit 4
fi

if source "$library"; then
    :
else
    status=$?
    printf 'Library load failed: code=%s\n' "$status" >&2
    exit 4
fi
~~~

A tricky edge case: if a sourced file hits an error midway and its final line succeeds, `source` can return `0` from the last status, fooling the caller into thinking loading succeeded.

**Anti-pattern** inside a sourced file:

~~~bash
# DO NOT DO THIS: library swallows initialization errors.
# false
# printf 'Loaded\n'
~~~

Therefore, the library must **report errors clearly and stop via `return N`** when a required setup step fails. Do not rely on an error message appearing on stderr.

### 22.1. Why `set -e` Does Not Replace Explicit Error Design

`set -e` is affected by many contextual rules such as `if`, `while`, `&&`, `||`, functions, and pipelines. In particular, when `source` runs **inside an `if source ...` condition**, `errexit` behavior for the executed code may surprise you. Thus:

~~~bash
# Do not write libraries assuming "false" halts automatically in every caller.
app_initialize() {
    if required_command; then
        :
    else
        return 4
    fi
}
~~~

This is the **explicit result-checking** pattern. Entry points decide `exit`; libraries return statuses from functions.

### 22.2. Missing File Errors with the Dot Command in POSIX `sh`

In POSIX `sh`, the dot command is a special builtin. When the specified file is missing, **non-interactive** shell behavior can be stricter than for ordinary external commands—including terminating the shell in specified situations. Never assume `. nonexistent` can always continue via `|| fallback` across all shells.

When supporting multiple `sh` implementations, verify the file exists before dot-sourcing, use explicit/absolute paths, and test on the target environment. For required libraries, failing fast when the file is absent is better than continuing with an incomplete API.

## 23. Collisions Between Functions, Aliases, and Modules

When sourcing/dot-sourcing code into the current scope, new definitions can **overwrite existing names**.

Bash example:

~~~bash
# Suppose the caller already has a "log" function.
log() {
    printf 'Original log\n'
}

# Another library also defining log() can overwrite the definition.
~~~

PowerShell has multiple command types:

~~~powershell
Get-Command Get-AppGreeting -All -ErrorAction SilentlyContinue
~~~

That command shows all `Get-AppGreeting` definitions available in the session. PowerShell applies command precedence across aliases, functions, cmdlets, executables, and modules; avoid generic helper names like `get`, `ls`, or `write`.

**Collision-reduction strategies:**

- Prefix Bash functions: `app_log_info`, `app_parse_path`.
- Name PowerShell functions in Verb-Noun form with a clear prefix/noun: `Get-AppFileSummary`, `Test-AppConfig`.
- Use `Import-Module` with restricted API exports when code has multiple consumers.
- Avoid deleting caller-owned functions when unloading a library unless ownership is explicitly contracted.
- Consider version/API compatibility when multiple projects share a helper file.
- Never alter session-wide aliases just to make a helper callable.

### 23.1. PowerShell Module Scope Organizes Code Without Replacing Execution Privileges

Modules manage APIs and exports, yet they can still run top-level code and execute with the process's privileges. Never treat a module's "hidden" helpers as access control over sensitive data. Scope and security are two separate concerns.

## 24. Security When Loading Libraries

Loading a library is **code execution**, so treat library files as part of your trust boundary:

| Risk | Example | Mitigation |
| --- | --- | --- |
| Library path hijacked | Sourcing a same-named file from CWD/`PATH` | Use explicit paths; verify ownership and version |
| File replaced | Someone else has write access to `lib/` | Restrict write permissions; pin trusted artifacts |
| Top-level side effects | Library alters `PATH`, CWD, traps, writes files | Review code; keep libraries declaration-only |
| Function name overwritten | `log()` or `Get-Data` name collision | Prefixes, module scope/exports |
| Excessive privileges | Process has rights to delete config/secrets | Run with least-privilege accounts |
| Input injected into command text | `eval "source $file"` / `Invoke-Expression` | Pass pathnames as quoted data |
| Sensitive logging | Printing tokens in Verbose/Debug | Limit and redact logged data |
| Unpinned dependencies | Downloading "latest" library at runtime | Pin versions; verify origin before use |

### 24.1. Quoting Is Not a Trust Check

~~~bash
# Right for pathname boundaries:
source "$library"

# Yet still executes every command inside that file.
~~~

~~~powershell
# Right for pathname syntax:
. "$library"

# Yet the file is still executed as PowerShell code.
~~~

Both examples are **unsafe** if the library file itself comes from an untrusted source. Quotes only prevent the shell from mis-splitting or mis-parsing the pathname; they do not validate the code inside.

### 24.2. Never Treat a Library Like a `.env` File

Do not do this:

~~~bash
# Dangerous if file is untrusted:
# source ./settings.env
~~~

or:

~~~powershell
# Dangerous if file is untrusted:
# . ./settings.ps1
~~~

just to read configuration data. Pick a configuration format with a safe parser and explicit schema—JSON, TOML, or restricted `key=value` rules. Even after parsing, validate paths, data types, permissions, and secret exposure.

### 24.3. Never Use `eval` or `Invoke-Expression` as a Loader

Anti-pattern examples:

~~~bash
# Wrong: turns data into new shell code.
# eval "source $library"
~~~

~~~powershell
# Wrong: interpolates pathname into a code expression.
# Invoke-Expression ". $library"
~~~

Pass the quoted pathname directly to the respective builtin/operator. When programs take parameters, use an `argv` list or PowerShell parameter binding rather than assembling a command string to re-parse.

## 25. Diagnosing Load Failures

A repeatable debugging workflow:

1. **Identify the exact shell:** `bash`, POSIX `sh`, `pwsh`, or Windows PowerShell 5.1?
2. **Clarify intent:** do you want to load functions into the caller or run an independent script?
3. **Check the pathname:** does the library file exist at the resolved path?
4. **Verify CWD vs. script directory:** are you confusing `./lib/...` with the entry point's directory?
5. **Check quoting:** does the path contain spaces, `[`, leading `-`, or wildcards?
6. **Check file type:** is a Bash library being run under `sh` or PowerShell?
7. **Inspect status and errors:** did `source` return nonzero, did `catch` catch a terminating error, and what went to stdout/stderr?
8. **Verify functions after loading:** `declare -F`, `command -v`, `Get-Command`.
9. **Check side effects:** were `PATH`, CWD, shell options, traps, env vars, or aliases altered?
10. **Check version and permissions:** is the file the expected version and allowed by policy?
11. **Check name collisions:** did another function/module already define the same API?
12. **Only afterward** run the main task or commands that modify data.

### 25.1. Diagnostic Commands in Bash

~~~bash
printf 'Shell=%s\n' "$BASH_VERSION"
printf 'CWD=%s\n' "$PWD"

# Check whether the library path is a regular file.
if [[ -f "$library" ]]; then
    printf 'Library exists: %q\n' "$library"
fi

# Inspect function definition without running business logic.
declare -F app_log_info

# Check a command name in the environment.
command -v find
~~~

`declare -F` is for Bash; POSIX `sh` does not guarantee this builtin exists. To check Bash syntax **without running the body**, use `bash -n file.sh`, though note it does not check load-time side effects, dependencies, or runtime errors.

Do not enable `set -x` broadly and accidentally print tokens, passwords, or sensitive pathnames into stderr/CI logs. When tracing, scope it tightly and review output.

### 25.2. Diagnostic Commands in PowerShell

~~~powershell
$PSVersionTable.PSVersion
Get-Location

# Check a library using a literal path.
Test-Path -LiteralPath $library -PathType Leaf

# Check whether a function already exists in the session.
Get-Command Get-AppGreeting -ErrorAction SilentlyContinue

# List imported modules, when using modules.
Get-Module
~~~

To detect syntax errors without running a script, PowerShell offers parser APIs, though valid syntax does not guarantee runtime success. When a loaded library has significant impact, test in an isolated environment with minimal privileges—never test directly in production just to "see what happens."

### 25.3. Common Errors Table

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Bash reports `source: command not found` | Running `sh`, which lacks `source` | Use `. file` for POSIX `sh` |
| Bash `No such file or directory` | CWD differs from script location | Use entry-point location / explicit path |
| Functions still missing after loading | Used `bash file` or PowerShell `& file.ps1` | Load into target scope via `source`/dot |
| Function only visible inside one PowerShell function | Dot-sourced inside function scope | Load at appropriate scope or use a module |
| Name overwritten after load | Helper collides with existing function/alias | Use prefixes or explicit module exports |
| CWD changes after load | Library has top-level `cd`/`Set-Location` | Remove side effects from library |
| Extra lines appear in pipeline after load | Loaded file emitted Success output | Move logs to diagnostics; emit no business output on load |
| Script loses variables or options | Ran in an unexpected process/child scope | Clarify scope and interface |
| Shell closes unexpectedly | Library called `exit` | Use `return` in functions/sourced files; entry point handles `exit` |
| PowerShell says script blocked by policy | Execution policy or other restriction | Check organizational policy; use approved sources/scripts |
| Load reports no error yet API missing | Initialization error swallowed; `source` returned last `0` | Check required steps; `throw`/return nonzero |
| Library imported twice | Missing guard/module mechanism | Use include guard or module; define reload policy |
| Helper depends on missing sibling helper | Wrong load order/dependency | Establish clear dependency graph; check on load |

## 26. Process for Applying This in Real Projects

When refactoring a long script into shared libraries, you do not need to split every line into separate files immediately. A controlled process:

1. **Identify the reusable API:** e.g., `app_require_file` and `app_log_info`, not the entire `main`.
2. **Choose the target shell:** Bash, POSIX `sh`, or PowerShell; never promise cross-platform support if using shell-specific features.
3. **Extract library files:** keep function definitions only; avoid calling `main` at top level.
4. **Manage dependencies:** determine which library loads which, in what order, and which versions.
5. **Choose trusted paths:** resolve from the entry-point/script/module location; never rely on an accidental CWD.
6. **Load with the right syntax:** Bash `source`/`.`, POSIX `.`, PowerShell `. file.ps1` or `Import-Module`.
7. **Verify loading:** handle file-open errors, parse errors, missing APIs, and unmet dependencies.
8. **Call functions with explicit parameters:** avoid implicit dependencies on globals or caller positional parameters.
9. **Control output:** libraries emit data only when functions are called, never business logs at load time.
10. **Measure side effects:** check CWD, `PATH`, env, traps, preferences, and session scope before/after load.
11. **Test error states:** missing files, invalid contents, missing permissions, paths with spaces, and repeated loads.
12. **Only after testing** deploy in CI/jobs touching real data.

### 26.1. Example of Clean Layer Separation

~~~text
Entry point
  - parse arguments
  - validate environment / library path
  - load trusted library
  - call required function
  - check status / catch error
  - set final exit code

Library
  - declare functions
  - validate function parameters
  - return values or errors according to contract
  - avoid changing CWD, PATH, trap, global options
  - no main invocation at import time
~~~

This layout connects **quoting**, **paths**, **streams and redirection**, **exit codes**, and **script structure**. A good library does more than cut duplicate lines; it makes **when code actually executes versus when definitions are merely loaded** easy to inspect and test.

## 27. Practice Exercises

### Exercise A — Bash `source` vs. Child Process Execution

File `settings.sh` contains:

~~~bash
APP_COLOR='blue'
~~~

Predict the value of `APP_COLOR` in the parent shell for both cases:

~~~bash
# Case 1
bash ./settings.sh
printf 'APP_COLOR=<%s>\n' "${APP_COLOR-unset}"

# Case 2
source ./settings.sh
printf 'APP_COLOR=<%s>\n' "${APP_COLOR-unset}"
~~~

**Guidance:** running `bash ./settings.sh` does not push ordinary assignments in a child process back to the parent; `source` assigns in the current shell, so `blue` becomes visible. If the parent already set the variable earlier, account for that; test from a clean session.

### Exercise B — Why Doesn't `source` Work Under `sh`?

A script with shebang `#!/bin/sh` uses:

~~~sh
source ./lib/helpers.sh
~~~

Identify the design flaw and the fix.

**Answer:** `source` is not a required POSIX `sh` builtin. Use `. ./lib/helpers.sh` and ensure the library contains no Bash-specific syntax.

### Exercise C — Paths Containing Spaces

Suppose a library resides at `./My Project/lib/common.sh`. Write the appropriate Bash and PowerShell commands to load a path with spaces.

**Answer:**

~~~bash
source './My Project/lib/common.sh'
~~~

~~~powershell
. './My Project/lib/common.ps1'
~~~

`.sh` and `.ps1` are two different implementations; do not swap extensions pretending to "translate" code.

### Exercise D — Loading from Another Directory

Script `bin/main.sh` runs from an arbitrary CWD. Outline how to resolve `lib/common.sh` in the same project.

**Guidance:** in Bash, use `${BASH_SOURCE[0]}` to get the entry point's location, resolve the directory via a `cd` + `pwd` subshell, and build `../lib/common.sh`. In PowerShell, use `$PSScriptRoot` and `Join-Path`. Verify symlinks and trust per deployment contract.

### Exercise E — `return` or `exit`?

Why should a source-only Bash library **not call `exit 1`** when a required config file is missing?

**Guidance:** it can close the entire shell session sourcing it. Return nonzero from functions or `return 1` from a source-only file so the entry point decides whether to terminate the process.

### Exercise F — Reloading a Library

Suppose `main.sh` and `report.sh` both source `logging.sh`, while `report.sh` is sourced by `main.sh`. What is the risk if `logging.sh` installs a trap or creates a temp file at top level?

**Guidance:** initialization can run twice, duplicating resources/traps; add an include guard for source-only code, move side effects to the entry point, and structure an acyclic dependency graph.

### Exercise G — PowerShell Dot-Sourcing vs. `&`

A file `helpers.ps1` only declares `function Get-Answer { 42 }`. Predict:

~~~powershell
& ./helpers.ps1
Get-Command Get-Answer -ErrorAction SilentlyContinue

. ./helpers.ps1
Get-Command Get-Answer -ErrorAction SilentlyContinue
~~~

**Guidance:** `&` runs the script in a child scope; normal functions are not imported into the caller. Dot-sourcing runs in the current scope, making the function available there. If the function already existed from another source earlier, distinguish results using a clean test session.

### Exercise H — Dot-Sourcing Inside a Function

Why can an `Initialize-Helpers` function using `. ./helpers.ps1` leave other functions in the same session **unable** to see `Get-Helper` after `Initialize-Helpers` returns?

**Guidance:** code is dot-sourced into the **current scope of the calling function**, not necessarily the intended global/script scope. Pick the appropriate scope or a module API.

### Exercise I — Checking Load Errors

A Bash caller needs the exact status of `source "$library"`. What is wrong with this code?

~~~bash
if ! source "$library"; then
    status=$?
fi
~~~

**Answer:** `!` negates the exit status. Inside the `if` branch entered because `source` failed, `$?` is normally `0`; use `if source ...; then ... else status=$? ... fi` to preserve the original code.

### Exercise J — Library Polluting the Pipeline

A PowerShell helper file has a top-level line:

~~~powershell
Write-Output 'Library loaded'
~~~

A script dot-sources the file and then emits JSON. What goes wrong?

**Guidance:** the dot-source call emits extra Success data, mixing the notice into machine-readable output. Only declare functions at top level; use controlled Verbose/Information streams if load logging is genuinely required.

### Exercise K — Is `.env` a Library?

A user-uploaded `settings.env` file contains lines looking like `KEY=value`. Why should you never casually `source` it or dot-source a `.ps1` generated from it?

**Guidance:** `source`/dot-sourcing is **code execution**; you need a safe data parser, schema validation, permission checks, and clear trust boundaries.

### Exercise L — When to Choose `Import-Module`?

A PowerShell library has 20 functions, must be shared across multiple projects, and needs public/private APIs. Should you dot-source every file or build a module?

**Guidance:** a `.psm1`/`.psd1` module with `Import-Module`, API exports, and versioning is usually better. Dot-sourcing a few helper files **internally inside the module** remains helpful when the module is well structured.

### Exercise M — Verifying Library Origin

On a CI machine, `PATH` has a user-writable directory ahead of trusted directories. A script runs `source common.sh` without a path. State the risk.

**Guidance:** risk of loading a wrong or tampered file of the same name from an untrusted path or wrong version. Use an explicit/absolute path to a verified artifact and restrict write permissions on the `lib` directory.

### Exercise N — Scope and Side-Effect Contract

A Bash library wants to "make sure commands work," so it places at top level:

~~~bash
# Anti-pattern:
# cd /work
# PATH="/work/tools:$PATH"
# trap 'echo cleanup' EXIT
~~~

State at least three consequences.

**Guidance:** alters caller's CWD, `PATH` lookup, and `trap`; makes outcomes depend on import order; can log or run cleanup in the wrong context. Move environment setup into deliberate entry-point configuration or explicit API functions.

## 28. Pre-Load Checklist for Shell Libraries

- [ ] Do I know the exact shell running: Bash, POSIX `sh`, or PowerShell?
- [ ] Do I truly want to **load functions** or just **run a standalone task**?
- [ ] In Bash, am I using `source` or `. file` with proper syntax?
- [ ] In POSIX `sh`, am I using `. file` and avoiding `source` and Bash arrays?
- [ ] In PowerShell, do I distinguish `. file.ps1` from `& file.ps1` and `Import-Module`?
- [ ] Have I identified **which scope** dot-sourcing executes in?
- [ ] Does the library path have a clear origin, independent of arbitrary CWD?
- [ ] Are filenames with spaces, wildcards, or quotes properly quoted?
- [ ] Are the library path and source **trusted**, properly versioned, and protected from unauthorized writes?
- [ ] Have I checked file existence while recognizing that checking does not eliminate TOCTOU?
- [ ] Does the library's top level only declare definitions without auto-running `main`, deleting files, or sending requests?
- [ ] Does the library avoid unintended `exit`, `cd`, `PATH` changes, `set -e`, `trap`, and Success output?
- [ ] Do functions take explicit parameters and return statuses/outputs per contract?
- [ ] If the library has dependencies, are load order and cyclic dependencies handled?
- [ ] Is repeated loading safe, or is an include guard / module management in place?
- [ ] Could function/module names collide with existing names in the caller?
- [ ] Are load/init failures reported clearly rather than masked by a succeeding trailing command?
- [ ] When stopping is required, does the entry point decide the exit code instead of the library terminating the caller?
- [ ] Are logs free of secrets, tokens, or unnecessary sensitive pathnames?
- [ ] Are there tests for missing library, invalid content, missing permissions, paths with spaces, and repeated loads?
- [ ] Have I tested on the real target runtime/OS and verified functions exist after loading?

**Conclusion:** loading a shell library is never "just reading a file." In **Bash**, `source file` and `. file` execute code in the current shell; in **POSIX `sh`**, use `. file`; in **PowerShell**, `. file.ps1` dot-sources into the current scope, unlike `& file.ps1` or `Import-Module`. Choosing the right syntax, locating libraries via trusted paths, preserving quoting/`argv`, keeping loaded code declarative, checking errors, and avoiding top-level side effects allow multiple scripts to share functions **safely, transparently, and testably**.
