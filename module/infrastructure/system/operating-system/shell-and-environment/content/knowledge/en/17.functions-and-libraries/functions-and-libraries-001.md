# Separating Responsibilities with Functions

When a shell script is only a few lines long, it is easy to write every operation as a single sequence of commands: reading arguments, checking files, processing data, logging, and reporting errors. As the script grows, this approach makes editing one step likely to affect many others. Bugs become hard to trace because it is unclear **which part is responsible for validation**, **which part produces data**, and **which part is allowed to modify the system**.

**Functions** are the tool for splitting a script into units with a clear purpose, inputs, outputs, and error-reporting contract. Rather than creating many functions merely to shrink the line count of `main`, we should separate **independent responsibilities**: argument parsing, input validation, data processing, result formatting, workflow orchestration, and resource cleanup.

This lesson belongs to the **Functions and Libraries** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Its focus is organizing Bash functions to automate shell operations, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, and exit codes **safely and testably**, while distinguishing them from functions in POSIX `sh`, PowerShell, and CMD batch.

## 1. Why Separate Responsibilities?

Suppose a job needs to inspect a log file and report whether the string `ERROR:` appears. A monolithic script might look like this:

```bash
#!/usr/bin/env bash

if (( $# != 1 )); then
  printf 'Usage: %s <log-file>\n' "$0" >&2
  exit 2
fi

file=$1
if [[ ! -f $file || ! -r $file ]]; then
  printf 'Cannot read: %s\n' "$file" >&2
  exit 2
fi

if grep -Fq -- 'ERROR:' "$file"; then
  printf 'Errors found\n'
else
  rc=$?
  if (( rc == 1 )); then
    printf 'No errors found\n'
  else
    printf 'grep failed: %s\n' "$rc" >&2
    exit "$rc"
  fi
fi
```

The example is not wrong simply because it is written inline, but as you add more options, more data sources, and more reporting modes, a block like this becomes difficult to read and hard to test in isolation.

It can be divided into **bounded responsibilities**:

| Responsibility | Suggested Function | Input | Output / Result |
| --- | --- | --- | --- |
| Usage guide | `print_usage` | Script name | Message to stderr. |
| File validation | `validate_log_file` | A pathname | Status `0` or error `2`, diagnostics to stderr. |
| Content classification | `classify_log` | Validated pathname | A label via stdout; read errors reported via status. |
| Orchestration | `main` | `"$@"` | Calls functions in order, decides report output, and returns final code. |

```mermaid
flowchart TD
    A["main: receive argv"] --> B["validate_log_file: validate input"]
    B -->|Invalid| E["stderr + error code"]
    B -->|Valid| C["classify_log: process data"]
    C -->|Error| E
    C -->|Success| D["main: present report"]
    D --> F["Exit code 0"]
```

The benefit is not just reuse. When a failure occurs in the validation step, you know **content processing has not run yet**. When classification changes, you do not need to touch the argument-count check. When the display format changes, the data-processing logic can remain intact.

### 1.1. A Function Should Handle One Concisely Expressible Task

A function with a clear responsibility can usually answer these questions:

1. **What does this function do?** For example, "verify that a filename points to a readable regular file."
2. **Where does the function receive data from?** Positional arguments, specified environment variables, or stdin?
3. **Where does the function produce its result?** Stdout, stderr, exit code, caller variable value, or file?
4. **Does the function have side effects?** Such as `cd`, `export`, writing files, spawning processes, or updating `PATH`.
5. **How are errors reported?** Nonzero code, a value label, or a shell-specific exception?
6. **Can it be tested independently?** Can you pass a small input and observe the result without running the entire workflow?

**Do not force every function to be a single command.** A path-checking function may use several commands to accomplish one goal. What to avoid is bundling tasks that **do not share the same reason to change**.

## 2. Defining and Calling Functions in Bash

The familiar syntax compatible with POSIX shell function definitions is:

```bash
greet() {
  printf 'Hello, %s\n' "$1"
}

greet 'Lan'
greet 'Nguyen Van A'
```

The function is named `greet`. When calling `greet 'Lan'`, the shell executes its body and provides `'Lan'` as `$1` for **that function invocation**. Calling a function **does not use parentheses** like function calls in many programming languages.

Bash also supports the form:

```bash
function greet {
  printf 'Hello, %s\n' "$1"
}
```

However, the `function` keyword is **not portable POSIX `sh` syntax**. If you target both Bash and POSIX `sh`, prefer `name() { ...; }` and avoid Bash-only features in the body.

### 2.1. Defining a Function Does Not Call It

```bash
show_help() {
  printf 'Usage: program <input>\n'
}
```

Merely defining `show_help` **prints nothing yet**. The function runs only when code calls:

```bash
show_help
```

This makes it possible to separate a **library** file (mainly defining functions) from an **entry point** file (actively orchestrating work).

### 2.2. A Function Is a Command Name in the Shell

In Bash, functions participate in command name resolution. A function named after an executable such as `date`, `test`, or `grep` can cause a bare call to resolve to the function instead of the external program, following the shell's command lookup rules.

```bash
type -a greet
declare -f greet
```

- `type -a` lets you see the definition or all resolution paths for a command name.
- Bash's `declare -f` can display a function's definition.
- `unset -f greet` removes the function definition from the current shell when no longer needed.

When writing libraries, avoid overly short function names or names that collide with common commands. If you must invoke a trusted executable, specify the target path/program explicitly and do not rely on an uncontrolled `PATH`.

## 3. Function Contract: Inputs, Outputs, and Side Effects

A shell function does not have enforced parameter types like a function in a statically typed programming language. Therefore, its **contract** needs to be stated even more clearly.

For example:

```bash
# normalize_mode MODE
# stdout: valid MODE
# stderr: message when MODE is invalid
# return: 0 on success, 2 on invalid input
normalize_mode() {
  if (( $# != 1 )); then
    printf 'Expected exactly one MODE\n' >&2
    return 2
  fi

  case $1 in
    dev|test|prod)
      printf '%s\n' "$1"
      ;;
    *)
      printf 'Invalid MODE: %s\n' "$1" >&2
      return 2
      ;;
  esac
}
```

The function above **does not modify environment variables, does not change CWD, and does not write files**. It only takes a string, checks an allowlist, and prints the result. That makes it easy to reuse and easy to test.

```bash
if mode=$(normalize_mode 'test'); then
  printf 'Mode: %s\n' "$mode"
else
  rc=$?
  printf 'Normalize failed: %s\n' "$rc" >&2
fi
```

`mode=$(...)` captures **stdout** as data. `if` checks the actual status of the assignment. The `if` condition prevents the shell from automatically aborting on nonzero, so the `else` branch must decide what action to take.

### 3.1. Designing for "Clear Inputs, Clear Outputs"

| Function Channel | Good When | Error-Prone When |
| --- | --- | --- |
| `"$@"`, `$1`, `$2` | Data is passed directly at the call site; easy-to-read contract. | Function silently depends on an unpassed `$3`, or fails to check `$#`. |
| Stdin | Processing long streams without holding all data in RAM. | Function does not document that it reads until EOF, unexpectedly draining caller's stdin. |
| Stdout | Emitting **data** for a pipeline/command substitution to consume. | Mixing debug lines or progress messages into data. |
| Stderr | Diagnostics and error messages. | Using stderr as the sole indicator of failure without returning a status. |
| `return` | Signaling success/failure via exit status. | Trying to return a string or a large integer with `return`. |
| Files / environment variables | Intentional effects with controlled paths/permissions. | Silently writing files or calling `export` as soon as the library is sourced. |

A function may combine multiple channels, but it must **distinguish data from diagnostics**. For instance, `get_value` should print only the value to stdout, while a "processing..." message should go to stderr or a dedicated logger.

## 4. Receiving and Forwarding Arguments Properly

Inside a Bash function:

| Syntax | Meaning |
| --- | --- |
| `$1`, `$2`, `${10}` | First, second, tenth argument. |
| `$#` | Number of arguments in **the current function invocation**. |
| `"$@"` | Forwards each argument with **intact boundaries**. |
| `"$*"` | Joins all arguments into **a single string** using `IFS`. |
| `shift` | Shifts the function's positional parameters to the left. |
| `local name=value` | Creates a local variable in Bash, though care is needed when `value` comes from a command that can fail. |

Example accepting exactly two arguments:

```bash
describe_pair() {
  if (( $# != 2 )); then
    printf 'Expected exactly 2 arguments\n' >&2
    return 2
  fi

  printf 'First=[%s]\nSecond=[%s]\n' "$1" "$2"
}

describe_pair 'hello world' ''
```

The second argument is an **empty string**, yet it is still counted in `$#`. Checking argument count and checking for empty content are two different things.

### 4.1. Use `"$@"` Instead of `$*` When Calling Another Program

```bash
forward_args() {
  printf 'Count=%s\n' "$#" >&2
  some_program "$@"
}
```

`some_program` is a placeholder for a known program. If the caller invokes:

```bash
forward_args 'file name.txt' '' '-x'
```

`"$@"` forwards **three arguments** intact: a name containing a space, an empty string, and the string `-x`. However, **`-x` can still be interpreted as an option by the target program**; quoting preserves boundaries, and does not replace `--` / option-parsing rules of external programs.

Do not use:

```bash
# WRONG: may perform word splitting and pathname expansion again
some_program $*
```

Do not concatenate arbitrary arguments into a command string and pass it to `eval` or `bash -c`: data containing quotes, `;`, `$(...)`, or redirection symbols can be **re-interpreted by the shell parser**.

### 4.2. `shift` Fits Simple Parsers

```bash
show_items() {
  if (( $# < 1 )); then
    printf 'Expected label and optional items\n' >&2
    return 2
  fi

  local label=$1
  shift

  local item
  for item in "$@"; do
    printf '%s: [%s]\n' "$label" "$item"
  done
}

show_items 'Item' 'first file' 'second file'
```

`shift` **inside a function** operates on the function's positional parameters without altering the caller script's original argument list. Still, verify enough arguments remain before calling `shift`, and avoid complex hand-rolled parsers when `getopts` or the environment's parameter API is a better fit.

## 5. `local` Variables, Scope, and State Management Responsibility

In Bash, variables assigned inside a function are **not automatically local**. Without `local`, a name matching a caller's variable can unintentionally overwrite the caller's state.

```bash
count=100

reset_count() {
  count=0
}

reset_count
printf 'Count=%s\n' "$count"
```

The result is `0`, because `reset_count` modifies the variable named `count` in its visible scope.

Use `local` for state needed only inside the function:

```bash
count=100

calculate() {
  local count=0
  count=$((count + 1))
  printf 'Inside=%s\n' "$count"
}

calculate
printf 'Outside=%s\n' "$count"
```

The outer value remains `100`. That is why the convention of marking working variables `local` reduces function side effects.

### 5.1. Declare `local` Before Running a Command That Can Fail

A convenient style that **can mask exit status**:

```bash
read_value() {
  local result=$(some_program)
  printf '%s\n' "$result"
}
```

`local` is a builtin with **its own exit code**. If `some_program` fails while the `local` declaration succeeds, the important status can be hidden; a succeeding `printf` afterward masks the failure even further.

Clearer pattern:

```bash
read_value() {
  local result
  local rc

  if result=$(some_program); then
    printf '%s\n' "$result"
  else
    rc=$?
    printf 'some_program failed: %s\n' "$rc" >&2
    return "$rc"
  fi
}
```

`some_program` is only an illustrative name. **Variable declaration** and **executing a step that can fail** should be separated so the status can be checked.

### 5.2. Bash Uses Dynamic Scoping for Local Variables

A surprising detail: in Bash, an inner function call can see a `local` variable of the outer caller unless shadowed by a variable of the same name.

```bash
inner() {
  printf 'Inner sees [%s]\n' "$message"
}

outer() {
  local message='from outer'
  inner
}

outer
```

The `inner` function can print `from outer`. This is Bash's **dynamic scoping**, not fully isolated functions like modules in some other languages.

Therefore, even when using `local`, **do not design `inner` to implicitly rely on a caller's local variable**. A better contract is passing arguments explicitly:

```bash
inner() {
  local message=$1
  printf 'Inner sees [%s]\n' "$message"
}

outer() {
  local message='from outer'
  inner "$message"
}
```

When `inner` depends only on `$1`, it can be tested directly and renaming variables in the caller is less likely to break behavior.

### 5.3. Do Not Treat `local` as Portable Across All `sh`

`local` is a Bash builtin present in many other shells, but it is **not standardized by POSIX `sh`**. A script targeting only Bash may use `local` and Bash arrays. When POSIX `sh` compatibility is required, consider alternatives such as **passing arguments**, **minimizing global variables**, or using a subshell `( ... )` to isolate assignments.

## 6. What Does a Function Return? Distinguishing `return`, Stdout, and `exit`

A Bash function has **at least two distinct kinds of results**:

1. **Exit status**: a numeric code used by the shell to determine success or failure.
2. **Stdout data**: strings/bytes for the caller to process.

```bash
add_two() {
  if (( $# != 2 )); then
    printf 'Need two integers\n' >&2
    return 2
  fi

  if [[ ! $1 =~ ^[0-9]+$ || ! $2 =~ ^[0-9]+$ ]]; then
    printf 'Inputs must be decimal digits\n' >&2
    return 2
  fi

  printf '%s\n' "$((10#$1 + 10#$2))"
  return 0
}
```

This function illustrates separating status and stdout. With extremely long integer inputs, Bash arithmetic can overflow integer limits or produce unexpected behavior; therefore **a production validator must also enforce length/range bounds**. This is not yet a general-purpose addition function safe for arbitrary input.

### 6.1. `return` Is Not "Returning a String"

In Bash:

```bash
get_mode() {
  printf '%s\n' 'dev'
  return 0
}
```

is right when you want stdout to be `dev` and status to be `0`. Whereas:

```bash
return 'dev'
```

is a misconception: the shell's `return` takes an **integer status code**, not a result string. Status codes are typically observed as numbers in the **0–255** range on Unix; do not use `return` to pass large numbers or arbitrary data.

Without an explicit `return`, a function's status is normally the status of the **last command executed**. Thus a succeeding `printf` at the end of a function can accidentally make the function **report success** even though an earlier critical command failed.

### 6.2. Use `return` Inside Functions, Avoid Arbitrary `exit`

```bash
validate_mode() {
  case $1 in
    dev|test|prod) return 0 ;;
    *) return 2 ;;
  esac
}
```

`return` exits the **function** and passes the status to the caller; `exit` terminates the **shell/process executing that code**. If a sourced library calls `exit` in an interactive terminal, it can close the user's entire shell session.

Only the **entry point / orchestrator** should decide when to terminate the entire script with `exit "$rc"`; underlying worker functions should report errors with `return` so the caller can retry, clean up resources, or choose an appropriate branch.

### 6.3. Do Not Log to Stdout When Stdout Is Data

Wrong:

```bash
get_mode() {
  printf 'Loading mode...\n'
  printf 'test\n'
}

mode=$(get_mode)
```

Here `mode` captures **both lines**, not just `test`. Right:

```bash
get_mode() {
  printf 'Loading mode...\n' >&2
  printf '%s\n' 'test'
}
```

In pipelines handling structured formats such as JSON, CSV, or NUL-delimited records, mixing logs into stdout can **corrupt the protocol**. The convention stdout = data, stderr = diagnostics, and return status = control result is essential for composable functions.

### 6.4. Limits of Command Substitution

```bash
value=$(get_mode)
```

In Bash, `$(...)` runs in a suitable subshell environment; changes to `local` variables, `cd`, or `export` inside a function called via substitution **do not propagate back to the caller**. Additionally, command substitution **strips trailing newlines from stdout**, and Bash string variables cannot preserve NUL bytes.

Therefore, do not use `$(...)` to pass an arbitrary binary stream, a list of pathnames containing NULs, or a value where trailing newlines are significant data. When handling large payloads or arbitrary records, consider pipelines, file descriptors, or an appropriate format/IPC mechanism.

## 7. Separating Responsibilities from Side Effects

A **conceptually pure** function takes inputs and produces output without mutating external state. Shell scripts rarely achieve complete "purity" because even stdout and external commands interact with the environment, yet you can **minimize unnecessary side effects**.

For example:

```bash
is_allowed_mode() {
  case $1 in
    dev|test|prod) return 0 ;;
    *) return 1 ;;
  esac
}
```

This function does not need to write files or change `PATH`. Place the check **before** a side-effecting function:

```bash
if is_allowed_mode "$mode"; then
  run_job "$mode"
else
  printf 'Mode not allowed\n' >&2
  exit 2
fi
```

`run_job` is an illustrative function name, not defined in the example. It is where the **actual work** happens, separated from the **validation** function.

### 7.1. Distinguishing Shell Effects from System Effects

| Operation in a Bash Function | Effect |
| --- | --- |
| `local count=...` | Normally affects only function scope and nested functions per Bash rules. |
| `cd /path` | Changes the **CWD of the shell running the function** if not inside a subshell. |
| `export MODE=test` | Changes the environment variable in the current shell and subsequent child processes. |
| `set -e`, `shopt ...`, `trap ...` | Can alter the caller's shell state, especially when the function comes from a sourced file. |
| `printf ... > path` | Creates/truncates the target file—a filesystem side effect. |
| `rm`, `mv`, `curl`, `git push` | Can modify the system or external state. |
| `( cd /path; command )` | Changes the subshell's CWD without returning to the parent shell; **does not isolate file or network write permissions**. |

A function sourced and called in an interactive Bash session must not be assumed "safe" merely because it is short and named `get_*`. You must analyze **all side effects** and the privileges of the executing account.

### 7.2. If You Only Need a Temporary Directory Change, Use a Subshell

```bash
inspect_project() (
  local project_dir=$1

  cd -- "$project_dir" || {
    printf 'Cannot enter directory: %s\n' "$project_dir" >&2
    return 2
  }

  printf 'Project directory: %s\n' "$PWD"
)
```

In Bash, a function body written with `( ... )` executes in a subshell: `cd` does not alter the caller's CWD. In this example `local` is still Bash-specific; `local` is not strictly needed for scoping `project_dir` inside a subshell, though it documents intent.

**Note:** a subshell is not a sandbox. A `command` inside the subshell can still create/delete files and make network calls with the current account's privileges; only shell-state changes fail to propagate back to the parent.

## 8. Complete Bash Example: Splitting One Task into Four Functions

Goal: accept **exactly one log-file argument**, validate the file, and classify whether it contains the literal string `ERROR:`. The script **must not modify log contents**, only print the result to stdout. Depending on the situation, emit diagnostics to stderr and return a nonzero code.

Save as `inspect-log.sh` in a test directory, or read it as an architectural template before using:

```bash
#!/usr/bin/env bash

# 1) Only displays usage syntax, does not inspect files.
print_usage() {
  printf 'Usage: %s <log-file>\n' "$0" >&2
}

# 2) Only validates the file, does not scan content.
validate_log_file() {
  if (( $# != 1 )); then
    printf 'validate_log_file expects 1 argument\n' >&2
    return 2
  fi

  local path=$1

  if [[ ! -f $path || ! -r $path ]]; then
    printf 'Not a readable regular file: %s\n' "$path" >&2
    return 2
  fi

  return 0
}

# 3) Only classifies content. stdout is a single data label.
classify_log() {
  if (( $# != 1 )); then
    printf 'classify_log expects 1 argument\n' >&2
    return 2
  fi

  local path=$1
  local rc

  if grep -Fq -- 'ERROR:' "$path"; then
    printf '%s\n' 'has-errors'
    return 0
  else
    rc=$?
    case $rc in
      1)
        printf '%s\n' 'clean'
        return 0
        ;;
      *)
        printf 'grep failed with status %s\n' "$rc" >&2
        return "$rc"
        ;;
    esac
  fi
}

# 4) Orchestrates, reports results, and decides final exit code.
main() {
  if (( $# != 1 )); then
    print_usage
    return 2
  fi

  local path=$1
  local classification
  local rc

  if validate_log_file "$path"; then
    :
  else
    rc=$?
    return "$rc"
  fi

  if classification=$(classify_log "$path"); then
    case $classification in
      has-errors) printf 'Log contains ERROR:\n' ;;
      clean)      printf 'Log has no ERROR:\n' ;;
      *)
        printf 'Unexpected classification: %s\n' "$classification" >&2
        return 3
        ;;
    esac
  else
    rc=$?
    return "$rc"
  fi

  return 0
}

main "$@"
```

### 8.1. Analyzing Responsibility Boundaries

- **`print_usage`** handles only user-interface messaging; it does not open files.
- **`validate_log_file`** validates only preconditions (`-f`, `-r`); it does not read file contents or return a classification label.
- **`classify_log`** uses `grep -Fq` to search for a **literal** pattern rather than an arbitrary regex. `grep` returns `0` on a match, typically `1` on no match, and another status on error. The function translates the first two states into `has-errors`/`clean` labels with status `0`.
- **`main`** checks the `argv` count, calls functions in sequence, selects the presentation format, and returns the exit code to the calling shell.
- **Do not rely solely on `set -e`**. Every critical step uses `if ...; then ... else rc=$?; ... fi`, because a function invoked inside an `if` condition can have `errexit` disabled inside its body.

Statements double-quote pathnames such as `"$path"` so filenames containing spaces remain **a single argument**. `--` in `grep` marks the end of options where supported by the implementation. **Quoting does not by itself control permissions, symlinks, or file trustworthiness**.

### 8.2. Testing and Interpreting Results

If you create two sample log files:

```bash
printf 'INFO starting\nERROR: disk\n' > ./demo-error.log
printf 'INFO starting\nINFO ready\n' > ./demo-clean.log
```

These two commands **create or overwrite files** in the current directory, so run them only in a scratch directory with no important data.

Then you can test:

```bash
bash ./inspect-log.sh ./demo-error.log
bash ./inspect-log.sh ./demo-clean.log
bash ./inspect-log.sh ./missing.log
bash ./inspect-log.sh
```

Expected behavior:

| Case | stdout | stderr | Script Status |
| --- | --- | --- | --- |
| Contains `ERROR:` | `Log contains ERROR:` | Not necessarily anything. | `0` |
| No `ERROR:` | `Log has no ERROR:` | Not necessarily anything. | `0` |
| Missing file | No result label. | Unreadable-input description. | `2` |
| No arguments passed | No result label. | Usage syntax. | `2` |

Note that this sample is a **classifier**, so both `ERROR:`-present and `ERROR:`-absent cases can return `0` because the inspection itself succeeded. If a real application needs CI to fail when `ERROR:` is found, **`main`** is where to change the policy to a nonzero status without modifying `classify_log`.

### 8.3. Limitations to Recognize

The example prioritizes teaching separation of responsibilities, **not a foolproof log verification suite**:

- The file may change between `validate_log_file` and when `grep` opens it (**TOCTOU**).
- `grep -q` in some implementations can return `0` immediately upon finding a match, even if a read error occurs later. If verifying that the entire file was read error-free is required, use another protocol/reader.
- `grep` follows its implementation's file and binary handling rules and may not suit every log format.
- `classify_log` is captured via `$(...)`: Bash strips trailing newlines from stdout. This is acceptable because the two labels are fixed strings **containing no internal newlines**, but it is unsuitable for binary data or arbitrary pathnames.
- If byte preservation or processing millions of records is mandatory, stream processing may be required instead of capturing output in a variable.

## 9. Small Functions for Testability, Not Just Code Cosmetics

Functions with clear contracts enable **small, repeatable test cases**. For example, testing `normalize_mode`:

```bash
if result=$(normalize_mode 'dev'); then
  printf 'PASS: valid mode = %s\n' "$result"
else
  printf 'FAIL: dev was rejected\n' >&2
fi

if normalize_mode 'unknown' > /dev/null 2>&1; then
  printf 'FAIL: invalid mode accepted\n' >&2
else
  printf 'PASS: invalid mode rejected\n'
fi
```

These tests run **after the function is defined** in the same shell; they verify:

- Valid cases return the expected data and status `0`.
- Invalid cases return nonzero.
- Stdout content is not polluted with error messages.
- You do not necessarily need to run the entire script's `main`.

### 9.1. Minimum Test Case Table for a Function

| Test Group | Example | What to Observe |
| --- | --- | --- |
| Happy path | `normalize_mode test` | stdout = `test`, status `0`. |
| Wrong argument count | `normalize_mode` | Error status, stderr describes requirement. |
| Value outside allowlist | `normalize_mode 'root'` | Does not print a success label. |
| String with spaces | `normalize_mode 'dev mode'` | Single argument, rejected per rules. |
| Empty argument | `normalize_mode ''` | Not confused with passing no argument. |
| Repeated calls | `normalize_mode test` twice | Causes no unintended side effects. |
| Missing file / permissions | `validate_log_file path` | Reports error before classification step. |
| Filename starting with `-` | Appropriate pathname, quoting, and option parser | Data is not misinterpreted as an option. |

When testing a function with side effects, use test-owned temporary paths, least-privilege accounts, and mocks for external commands. Never test a function by deleting real data just to see whether it returns the right exit code.

### 9.2. Passing Dependencies Explicitly

A function that depends on `API_URL`, `CONFIG_PATH`, or the current directory without **accepting them as parameters** can be hard to test:

```bash
# Hard to test: depends on a global variable and implicit path
check_file() {
  [[ -r $CONFIG_PATH ]]
}
```

Better:

```bash
check_file() {
  local path=$1
  [[ -f $path && -r $path ]]
}

if check_file "$config_path"; then
  printf 'Config readable\n'
fi
```

To test, you can pass a temporary file path you created instead of mutating a global `CONFIG_PATH`. This is a simple form of **dependency injection** in shell: passing dependencies as explicit arguments.

Not every dependency must be passed via `$1`: stdin, environment variables, or config files can also serve as official interfaces, provided **the contract is explicitly documented and controllable in tests**.

## 10. Worker Functions and Orchestrator Functions Should Not Mix

An anti-pattern is a function that does everything:

```bash
process_everything() {
  cd /opt/project || exit 1
  export PATH="/opt/custom/bin:$PATH"
  command_a > result.txt
  command_b result.txt
  printf 'Done\n'
}
```

Here multiple responsibilities are tangled: selecting the working directory, modifying the environment, running two programs, choosing the output file, and logging. Moreover, `exit 1` can close the caller's shell if the function was loaded with `source` and invoked in an interactive session.

A more controllable design:

```bash
validate_project_dir() {
  local dir=$1
  [[ -d $dir && -r $dir ]]
}

build_project() (
  local dir=$1
  cd -- "$dir" || return 2

  # my_build_tool is an executable that must be verified in real usage
  my_build_tool
)

main() {
  local dir=$1

  if ! validate_project_dir "$dir"; then
    printf 'Invalid project directory\n' >&2
    return 2
  fi

  if build_project "$dir"; then
    printf 'Build succeeded\n'
  else
    local rc=$?
    printf 'Build failed: %s\n' "$rc" >&2
    return "$rc"
  fi
}
```

`my_build_tool` is a **placeholder**, not available to run directly from the example. The goal is to illustrate clear responsibilities:

- `validate_project_dir`: validates input, changes no state.
- `build_project`: enters the right directory and runs the task; the `(...)` body runs in a subshell so `cd` does not alter the caller's CWD.
- `main`: orchestrates, reports results, and decides the final code.

Do not over-split functions: if a function merely wraps a single command called once and introduces no useful contract boundary, adding a new name can make code **harder to follow**.

## 11. Writing a Bash Library: Defining Functions Without Auto-Executing Tasks

A **shell library file** can contain only function declarations:

```bash
# lib/common.sh
log_info() {
  printf 'INFO: %s\n' "$*" >&2
}

require_file() {
  if (( $# != 1 )); then
    printf 'require_file expects one path\n' >&2
    return 2
  fi

  if [[ ! -f $1 || ! -r $1 ]]; then
    printf 'Unreadable file: %s\n' "$1" >&2
    return 2
  fi
}
```

The entry-point file loads a **trusted** library:

```bash
source ./lib/common.sh

main() {
  if (( $# != 1 )); then
    printf 'Usage: %s <file>\n' "$0" >&2
    return 2
  fi

  if require_file "$1"; then
    log_info 'Input accepted'
  else
    return $?
  fi
}

main "$@"
```

`source`/`.` executes the file's contents in the **current shell**, making the function definitions available in the caller. Running `bash ./lib/common.sh` on its own **will not load functions back into the parent shell**.

**The path `./lib/common.sh` is relative to the caller's CWD**, not automatically the directory containing the entry point. In real projects, resolve paths from a trusted script directory and quote properly—for example using `${BASH_SOURCE[0]}` in Bash contexts—or adopt a consistent library installation mechanism.

### 11.1. Do Not Let a Library Run Side Effects When Sourced

Avoid having a library file automatically:

- `cd` to another directory unasked.
- `export` or alter global `PATH` outside its contract.
- Unexpectedly enable/disable `set -e`, `set -u`, `nullglob`, or `globstar`.
- Replace `trap EXIT` or close the caller's file descriptors.
- Overwrite log files, make network calls, or deploy artifacts on load.
- Call `exit`, which can terminate the shell session sourcing it.

If a library needs an initialization step, provide an **explicit `init_*` function** so the caller decides when to run it. Having a file only define functions does not make it harmless if its source is untrusted: `source` is still **code execution**, not a data parser.

### 11.2. Reducing Name Collisions Across Multiple Libraries

Sourced functions and variables share the shell's namespace, so conventions are necessary:

- Use project-prefixed names, such as `app_validate_file`, `app_log_error`.
- Use `local` inside functions for temporary variables.
- Avoid names matching shell builtins or frequently called executables.
- Document which functions are **public API** and which are internal helpers by convention.
- If multiple `source` calls are possible, keep top-level operations side-effect-free and consider an appropriate load-once mechanism.

Bash lacks strong module encapsulation like many other languages; an underscore prefix does not make anything truly "private." Naming conventions and file organization reduce risk but do not create a security boundary.

## 12. `set -e`, Pipelines, and Functions: Why Errors Must Be Checked Explicitly

A Bash function can behave differently when called as a standalone command versus when used as an `if` condition. The `set -e` (*errexit*) rule has **exceptions** in status-checking contexts.

```bash
bash -c '
  set -e

  example() {
    false
    printf "The last command succeeded\n"
  }

  if example; then
    printf "Caller sees success\n"
  fi
'
```

In a typical Bash configuration, this snippet may print both success lines: because `example` is invoked inside an `if` condition, `errexit` can be suppressed **inside the function body**; `false` fails, but the following `printf` succeeds, making the function's final status `0`.

Therefore, critical functions must **check themselves**:

```bash
do_required_work() {
  if some_program "$@"; then
    return 0
  else
    local rc=$?
    printf 'some_program failed: %s\n' "$rc" >&2
    return "$rc"
  fi
}
```

`some_program` is only an example name. Do not turn on `set -e` and omit `if/else` checks on steps that require intentional error handling.

### 12.1. `return` of a Function in a Pipeline

```bash
produce_data() {
  printf 'one\ntwo\n'
}

produce_data | grep '^two$'
```

A pipeline sends the function's **stdout** to `grep`'s stdin. In Bash, pipeline components typically run in subshell environments, so variable changes made by the function (if any) may not appear in the parent shell.

The default pipeline exit code is usually the status of the **last command** (`grep`). If `produce_data` fails while `grep` succeeds, the producer failure can be masked. In Bash, use `set -o pipefail` when you need a combined status, or capture the `PIPESTATUS` array **immediately after the pipeline** when you need per-stage results.

### 12.2. File-Processing Functions Should Classify Codes Meaningfully

Tools like `grep` can return:

- `0`: match found.
- `1`: no match found.
- Other codes: error or other status depending on the implementation.

A function that merely writes `if ! grep ...; then return 1; fi` can **conflate not-found with read errors**. Define the contract before designing a function's `return` codes.

When a helper is used in an `if` condition, returning `1` may be interpreted by the caller as a "normal false branch." If a serious failure occurs, emit a distinct code or clear message so the caller **does not proceed with side-effecting operations**.

## 13. Parameters, Functions, and Quoting When Calling External Programs

Breaking code into functions does not by itself prevent command injection. A function handling user data must preserve **argv boundaries** and validate input before passing it to another program.

Example of a function passing a path to `grep`:

```bash
search_literal() {
  if (( $# != 2 )); then
    printf 'Usage: search_literal PATTERN FILE\n' >&2
    return 2
  fi

  local pattern=$1
  local path=$2

  if [[ ! -f $path || ! -r $path ]]; then
    printf 'Cannot read input file\n' >&2
    return 2
  fi

  grep -Fn -- "$pattern" "$path"
}
```

- `"$pattern"` and `"$path"` remain **separate individual arguments** even if they contain spaces.
- `-F` performs literal matching so the pattern is not treated as a regex unnecessarily.
- `--` is used only when the target program supports it, preventing data starting with `-` from being parsed as an option.
- `grep` returns status `1` when there is no match in normal operation; the caller must know whether that counts as an error.
- A syntactically valid path is not automatically safe under business policy. Symlinks, permissions, and changes between check and use still need handling when critical.

Do not write functions like this:

```bash
unsafe_exec() {
  command_string="some_program $*"
  eval "$command_string"
}
```

This is a **buggy example that should never be run with untrusted input**. `eval` re-parses the string and can turn data into shell syntax; splitting into multiple functions does not make it safer.

## 14. Resource Impact: Who Opens and Who Closes?

A function that reads files, opens FDs, creates temp files, or launches background processes needs **resource ownership** rules.

Bash-only example reading a file with a dynamically allocated FD:

```bash
read_one_line() {
  if (( $# != 1 )); then
    return 2
  fi

  local path=$1
  local fd
  local line
  local rc

  if exec {fd}< "$path"; then
    :
  else
    printf 'Cannot open: %s\n' "$path" >&2
    return 2
  fi

  if IFS= read -r -u "$fd" line || [[ -n $line ]]; then
    if printf '%s\n' "$line"; then
      rc=0
    else
      rc=$?
    fi
  else
    # EOF and read errors may need additional distinction.
    rc=1
  fi

  if ! exec {fd}<&-; then
    printf 'Cannot close input descriptor\n' >&2
    return 2
  fi

  return "$rc"
}
```

This example illustrates a function responsible for **opening, reading, and closing** the FD. `local rc` ensures the status variable does not touch a caller variable of the same name. The function checks both the `printf` result and the FD close operation before returning its final code; when `read` hits EOF with no line read, it returns `1`.

The `|| [[ -n $line ]]` condition handles a final line lacking a trailing newline in ordinary text files. However, **I/O read errors and EOF** may not be fully distinguished by this `read` pattern; a production function must define additional policies for data integrity and source errors.

### 14.1. Cleaning Up Temp Files and Error Paths

If a function creates temporary files, make sure to:

1. Create temporary paths with a reliable mechanism (such as `mktemp`) and check the result.
2. Define who owns responsibility for deleting the file.
3. Handle both success **and** error paths without skipping cleanup on early `return`.
4. Never pass user-supplied or unvalidated variable paths to `rm -rf`.
5. If using `trap`, avoid overwriting the caller's traps when a library is sourced.
6. Never assume cleanup is guaranteed to run on `SIGKILL`, power loss, or system crash.

A simple option is performing temporary work inside a **subshell with its own trap** to limit shell-state changes; however, files and network effects created by the subshell are real and are not automatically rolled back.

## 15. PowerShell: Separating Responsibilities with `function` and the Object Pipeline

PowerShell also has `function`, but its data-return and scoping mechanisms differ from Bash. A PowerShell function can **emit objects** onto the success pipeline; `return` is not "return a numeric exit code" as in Bash.

Example validating and normalizing a mode:

```powershell
function ConvertTo-Mode {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [ValidateSet('dev', 'test', 'prod')]
        [string]$Mode
    )

    return $Mode.ToLowerInvariant()
}

$mode = ConvertTo-Mode -Mode 'TEST'
"Normalized mode: $mode"
```

- `[CmdletBinding()]` creates an advanced function with PowerShell parameter behaviors.
- `[ValidateSet()]` restricts the allowed values; PowerShell's parameter binder checks this before entering the body in matching invocations.
- `return $Mode.ToLowerInvariant()` **sends a value to the success output stream** and exits the function.
- A function can emit other objects before `return`; they also become part of the output unless handled separately.

When critical PowerShell code needs to **report a failure**, use `throw` to raise a terminating error handled by `try/catch` in the caller, or `$PSCmdlet.ThrowTerminatingError()` in advanced functions.

### 15.1. PowerShell: Script Scope and Dot-Sourcing

In PowerShell:

```powershell
& .\helpers.ps1
. .\helpers.ps1
```

- `& .\helpers.ps1` runs the script in PowerShell's **own script scope**, typically leaving no script-local variables or functions behind in the caller.
- `. .\helpers.ps1` (*dot-sourcing*, a dot followed by a space) executes the file in the **current scope**, making functions defined inside available to the caller.
- Unlike Bash's `bash script.sh`, the call operator `&` on a `.ps1` file does not by default spawn a **new PowerShell process**.
- To run in a separate process, use `pwsh -File ...` or the verified platform equivalent, and then check `$LASTEXITCODE` for native processes.

A PowerShell library should mainly declare functions and avoid modifying `$env:PATH`, preferences, or global variables on dot-source unless explicitly contracted.

### 15.2. Distinguishing Cmdlet Errors from Native Program Errors

When PowerShell calls cmdlets, you can use `-ErrorAction Stop` with `try/catch`:

```powershell
function Get-RequiredFile {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$Path
    )

    try {
        Get-Item -LiteralPath $Path -ErrorAction Stop
    }
    catch {
        throw "Cannot access file: $Path"
    }
}
```

When calling a **native executable**, check `$LASTEXITCODE` immediately after the external command to capture its exit code; do not assume every nonzero exit code throws an exception like a cmdlet. `$?` is the success status of the last PowerShell command/pipeline—a boolean, **not a numeric native exit code**.

### 15.3. PowerShell Scoping Differs from Bash

PowerShell uses scopes such as `local`, `script`, `global`, and module-related scopes; writing a variable inside a function normally targets the appropriate scope, while reading can look up parent scopes. Do not mechanically translate Bash `local` into `$global:variable` or Bash `return 2` into PowerShell `return 2` expecting the caller's exit code to become `2`.

A good function still follows the general principles—parameter contracts, data output, distinct errors, intentional side effects, and unit testability—**but using the language's own mechanisms**.

## 16. CMD Batch: `call :label` as a Simple "Function"

Windows CMD has no `function name() { ...; }` declaration like Bash. In batch files, you can split logic into **labels** and use `call :label` as a simple **subroutine**.

Example inside a `.cmd` file:

```bat
@echo off
setlocal

call :validate_mode test
set "RC=%ERRORLEVEL%"

if not "%RC%"=="0" (
    echo Invalid mode 1>&2
    exit /b %RC%
)

echo Mode accepted
exit /b 0

:validate_mode
if /I "%~1"=="dev" exit /b 0
if /I "%~1"=="test" exit /b 0
if /I "%~1"=="prod" exit /b 0
exit /b 2
```

Explanation:

- `call :validate_mode test` invokes the block starting at label `:validate_mode`, passing `test` as the subroutine's `%1`.
- `exit /b N` inside a subroutine returns control to the calling batch with code `N`.
- `setlocal` helps scope environment changes inside the batch per CMD rules.
- `%~1` handles parameters according to batch semantics; it is not a replacement for an argument parser safe for arbitrary untrusted characters.
- `if /I` performs a case-insensitive comparison.
- When calling another batch file from a parent batch and expecting control to return, `call other.cmd` is usually required.

Unlike Bash, `%VARIABLE%` in CMD can be **expanded early** when the parser processes a parenthesized block. Delayed expansion `!VARIABLE!` has its own rules and can alter data containing `!`. CMD is not a convenient environment for building complex "functions" over untrusted input; PowerShell or a programming language with explicit APIs is usually easier to verify.

## 17. Conventions for Maintainable Function Design

There is no mandatory function size, but several conventions help teams over the long run:

1. **Behavior-describing names:** `validate_input`, `read_manifest`, `emit_report`, `run_backup` are clearer than `handle` or `do_stuff`.
2. **One orchestration layer, many well-scoped helpers:** `main` decides only ordering and overall policy; helpers do concrete tasks.
3. **Explicitly passed arguments:** prefer `"$@"` and `local` over reading undeclared global variables outside the contract.
4. **Preserved data boundaries:** quote paths, use arrays for multiple `argv` in Bash, and do not split pathnames on newlines.
5. **Stdout for data, stderr for diagnostics:** makes functions usable in pipelines and command substitutions.
6. **Meaningful statuses:** document `0`, "no match/empty result," and fatal errors; check them immediately after the call.
7. **Owned side effects:** file-writing functions must state target file, permissions, and overwrite policy; FD-opening functions must have a matching close point.
8. **Small, not fragmented:** do not wrap a single statement in multiple helper layers if doing so adds neither contract nor testability.
9. **Do not rely on `set -e` to catch every failure:** use `if`/`case` branches for mandatory steps or errors that require classification.
10. **Libraries safe to load:** minimal top-level code, no unexpected `exit`, and no surprising changes to traps or global `PATH`.
11. **Easy to test:** helpers can be invoked with temporary inputs and observed for status/stdout/stderr without touching real systems.
12. **Explicit shell target:** Bash, POSIX `sh`, PowerShell, and CMD differ on local variables, output, and return semantics.

### 17.1. Signs You Should Extract a Function

Consider creating a new function when:

- A block can be **reused** across more than one workflow.
- A block has a **distinct input/output contract** and should be tested independently.
- Multiple error branches belong to one task and belong together at that task's site.
- A block has **significant side effects** that need a permission and cleanup boundary.
- You want to change how data is processed **without touching** `argv` parsing or report formatting.
- A function name can replace a long explanatory comment with **clear intent**.

Conversely, keep logic inline when extracting it creates a chain of trivial wrappers spanning multiple files just to understand one simple operation.

## 18. Troubleshooting Checklist for Bash Functions

When a function gives unexpected results or mutates state unintentionally:

1. **Running Bash or POSIX `sh`?** `local`, `[[ ... ]]`, arrays, and `source` are not universally portable.
2. **Did the function receive the right number of arguments?** `$#` inside a function differs from `$#` at script top level.
3. **Are `"$@"` and `"$path"` quoted?** A name with spaces must not split into multiple `argv`.
4. **Is a variable missing `local`?** The function may be overwriting the caller's variable.
5. **Is there a reliance on dynamic scoping?** Pass data as arguments rather than reading a caller's local variable.
6. **Is `local x=$(command)` masking an error?** Separate `local x` from the command-substitution assignment.
7. **Does the function return data or status?** `return` does not return strings; a final `printf` can mask an earlier failure.
8. **Are logs mixed into data stdout?** When captured via `$(...)`, logs become part of the value.
9. **Are you using `$(...)` for binary data or pathnames?** Trailing newlines are stripped and NULs cannot survive in Bash strings.
10. **Is the function called inside an `if` under `set -e`?** Failing commands inside may not abort automatically; check explicitly.
11. **Is a pipeline hiding a producer's error code?** Use `pipefail`/`PIPESTATUS` as needed.
12. **Is there an `exit` in a sourced library?** It can terminate the caller's shell session.
13. **Did it alter CWD, `PATH`, traps, or `umask`?** Identify all side effects and their scope.
14. **Who opens and closes file descriptors and temp files?** Avoid implicit cleanup or leaked resources.
15. **Does the function name collide with an external command?** `type -a` shows how the name resolves.
16. **Do tests touch real data?** Prefer temporary files, least privilege, and non-destructive commands.

## 19. Practice Exercises

### Exercise A — Splitting a Processing Block into Responsibilities

An existing Bash script checks arguments, checks file existence, searches for `ERROR:` with `grep`, and prints the result. Name at least three functions with distinct responsibilities and describe each function's contract: inputs, stdout, stderr, status, and side effects.

Compare with the `print_usage` / `validate_log_file` / `classify_log` / `main` pattern in Section 8. Explain why the **result-formatting** part should not open and scan the log file a second time.

### Exercise B — Checking `local` and Global Variables

In Bash:

```bash
mode=prod

change_mode() {
  mode=test
}

change_mode
printf 'Mode=%s\n' "$mode"
```

Predict the output. Fix the function using `local mode` and explain why the caller is no longer mutated. If a nested helper still reads the caller's local variable via dynamic scoping, what design avoids that implicit dependency?

### Exercise C — `return` or Stdout?

Write a `normalize_mode` function that accepts only `dev`, `test`, or `prod`. When valid, print the mode to stdout and return `0`; when invalid, print to stderr and return `2`. Why is `return 'dev'` unsuitable? Write a caller using `if mode=$(normalize_mode "$input"); then ... else rc=$?; ... fi`.

### Exercise D — Argument Boundaries

A function receives a file `file name.txt` and a string `-pattern`. Explain why:

```bash
some_program $*
```

can fail, and why:

```bash
some_program "$@"
```

preserves the `argv` list. Then analyze why `"$@"` still **does not** prevent the target CLI from interpreting `-pattern` as an option if it appears in an option-parsing position.

### Exercise E — `set -e` Is Exempted When a Function Is in `if`

```bash
bash -c '
  set -e
  work() {
    false
    printf "Done\n"
  }
  if work; then
    printf "Reported success\n"
  fi
'
```

Predict the output. Modify `work` so `false` is checked explicitly and returns an error immediately, even when the function is invoked in an `if` condition.

### Exercise F — Testing a Function Without Writing Files

Choose `normalize_mode` or `validate_log_file`. Write tests covering the happy path, wrong argument count, empty string, and names with spaces. For file-based tests, use a controlled temporary test file and do not overwrite real data.

State why **testing functions individually** usually pinpoints bugs faster than only re-running the entire script.

### Exercise G — Defining Resource-Management Boundaries

One function opens FD 3 to read a file, another reads from it, and a third closes the FD. Identify **who owns closing responsibility**, what happens if the reading function returns early, and why hardcoded FD numbers risk colliding with other resources. Propose a design using dynamically allocated FDs in Bash or a single wrapper function encapsulating open/read/close for a clear lifecycle.

### Exercise H — Sourcing a Library or Running a Separate Script?

You have `common.sh` defining helpers and `run.sh` performing a task with side effects. To call the helpers in the same Bash session, should you use `source ./common.sh` or `bash ./common.sh`? Why should `run.sh` have `main "$@"` and return explicit codes? List the risks if `common.sh` automatically modifies `PATH`, installs traps, or calls `exit` when sourced.

### Exercise I — PowerShell Function and CMD Subroutine

Write a PowerShell function accepting `Mode` via `[ValidateSet('dev','test','prod')]` and emitting the value on the success pipeline. Then write a CMD batch file using `call :validate_mode` and `exit /b` for the same set of choices.

Explain why PowerShell's `return 2` does not have the same exit-code semantics as Bash and why CMD's `setlocal`/`endlocal` is not equivalent to Bash's `local` in all situations.

### Exercise J — Designing a CI Workflow with Logging

A CI step needs to:

1. Validate input configuration.
2. Run the build independently.
3. Simultaneously save stdout and display it in the terminal using `tee`.
4. Stop if either the build or the logging step fails.
5. Clean up temporary files with proper ownership.

Propose `validate_config`, `run_build`, `record_output`, and `main` functions with clear inputs/outputs/statuses. In Bash with `build | tee`, why must you not take **only the exit code of `tee`** as the build result? Distinguish `set -o pipefail` from capturing the full `PIPESTATUS` array, and describe which component holds retry or cleanup policy.

**Expected outcome:** learners know how to **separate responsibilities with functions** rather than merely grouping lines of commands; define clear contracts for arguments, stdout/stderr, status, and side effects; manage `local`, `return`, `source`, and resources; check errors explicitly in pipelines/functions; and translate the design mindset to PowerShell and CMD without confusing their semantics.
