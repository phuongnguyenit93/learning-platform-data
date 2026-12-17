# Running a Script vs. Loading a Script into the Current Session

The two Bash commands below both read the same `setup.sh` file, yet **they do not have the same effect**:

```bash
bash ./setup.sh
source ./setup.sh
```

In the first line, a **separate Bash** reads and executes the script. In the second line, the **current Bash** reads and executes the commands in the file as though they were typed into that shell session. If `setup.sh` sets variables, defines functions, runs `cd` to another directory, changes shell options, or calls `exit`, the outcome of the two approaches can differ substantially. This distinction must be understood before automating your work environment.

This lesson belongs to the **Script Structure** chapter, module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. Its goal is to distinguish *executing a script* from *loading a script into the current session*, understand shebangs, execute permissions, variable/function scope, environment variables, working directory, arguments, exit codes, and process lifecycle; and then contrast with PowerShell and CMD to build safe, easily verifiable scripts.

## 1. Three Foundational Concepts: Process, Environment, Scope

A **process** is an execution entity running a program with its own state: PID, file descriptor/handle table, environment variables, and other resources. A **shell session** is a shell process (or equivalent execution environment) receiving and processing commands. **Scope** determines which variable and function names are visible or modified.

In Bash on Unix-like systems:

- A shell launching a child shell via `bash ./file.sh` normally creates a **new Bash process**.
- A file **sourced** via `source ./file.sh` or `. ./file.sh` executes **inside the calling shell**; no second Bash process is created to read the file.
- A child shell can receive **exported environment variables** from its parent, yet has no automatic path to push environment changes back to the parent.
- Running a script is **executing code**, not merely reading data. Both standalone scripts and sourced scripts can modify files, run commands, or communicate over the network under the account's privileges.

Diagram:

```mermaid
flowchart LR
    A["Current Bash<br/>PWD, variables, functions"] -->|"bash ./tool.sh"| B["Child Bash<br/>separate environment"]
    A -->|"source ./tool.sh"| A
    B -->|"exit status"| A
```

The arrow returning to the current Bash represents that **sourcing runs inside the caller's own environment**, not in a separate process. In standalone execution, the child process **returns an exit status**; it does not directly pass shell variable changes back to the parent process.

## 2. Ways to Invoke Scripts in Bash and Unix-Like Shells

Suppose `demo.sh` contains valid Bash code:

| Invocation | What Parses the Code? | Needs Executable Bit? | Impact on Calling Bash |
| --- | --- | --- | --- |
| `bash ./demo.sh` | Explicitly invoked new Bash. | **No**; file must be readable. | Variables, functions, and `cd` inside do not alter parent Bash state. |
| `./demo.sh` | OS and shell launch per shebang/execution mode. | **Yes** in typical cases. | Script runs independently; shell variable changes do not return to parent Bash. |
| `sh ./demo.sh` | Explicitly invoked `sh` interpreter. | **No**; file must be readable. | Does not directly alter parent Bash state; uses `sh` syntax, not necessarily Bash. |
| `source ./demo.sh` | **Current Bash**. | **No**; file must be readable. | Can alter variables, functions, directory, options, and traps in caller. |
| `. ./demo.sh` | **Current shell** via dot syntax. | **No**; file must be readable. | Roughly equivalent to `source` in Bash; dot exists in POSIX shell. |
| `( . ./demo.sh )` | Shell/subshell inside parentheses. | **No**. | Changes are normally isolated inside the subshell. |
| `exec ./demo.sh` | Replaces current shell with target program if `exec` succeeds. | Usually **yes**, and requires valid executable file. | Does not return to the old shell after the replacement program finishes. |

**Key point:** these invocations **are not synonymous**. In particular, `bash file.sh` and `source file.sh` may produce identical *terminal output* while differing completely in *lasting effects after execution*.

### 2.1. `bash file.sh` Does Not Require Executable Permission

When running:

```bash
bash ./demo.sh
```

you ask a `bash` program to open the file and interpret its contents. The file needs appropriate read permission; it **does not need** `chmod +x` for Bash to read it. If you place a Python shebang in the file yet still call `bash file.py`, Bash **does not switch to Python because of the shebang**: the chosen interpreter is already Bash, so the file is parsed as Bash code.

By contrast:

```bash
sh ./demo.sh
```

runs via the `sh` shell. On many systems, `/bin/sh` may be `dash`, `ash`, or Bash in compatibility mode, so Bash-only features such as arrays, `[[ ... ]]`, `source`, or process substitution may **fail to run**. Never treat `sh file.sh` as a guaranteed shorthand equivalent to `bash file.sh`.

### 2.2. `./demo.sh` Relies on Shebang and Execution Permission

A Bash script commonly starts with:

```bash
#!/usr/bin/env bash

printf 'Hello from Bash\n'
```

The `#!` line at the **start of the file** is the *shebang*: on supporting systems, it helps the launcher pick the interpreter for an executable file. To invoke by path:

```bash
chmod +x ./demo.sh
./demo.sh
```

- `chmod +x` sets execute permission; directory permissions, filesystem policies, and other conditions still apply.
- `./demo.sh` specifies an **explicit path in the current directory**, without needing the current directory in `PATH`.
- `#!/usr/bin/env bash` locates Bash via the execution environment's `PATH`, convenient when Bash's location varies yet **dependent on whether `PATH` is trustworthy**.
- `#!/bin/bash` uses a fixed path, though it is not guaranteed to exist on every machine.
- If the file uses **CRLF** (especially when copied from Windows), some systems may parse `\r` into the shebang interpreter path and throw confusing errors; check line endings.

Without a shebang, what happens when `./demo.sh` is invoked depends on the shell and fallback behavior when `exec` errors. **Do not rely on fallback** for portable scripts: declare a proper shebang or invoke the interpreter explicitly.

### 2.3. Scripts in the Current Directory Are Not Automatically Searched

Typing:

```bash
demo.sh
```

succeeds only if command lookup finds the command via appropriate locations or definitions, usually `PATH`, functions, or aliases. In standard Unix-like setups, the current directory is **not** in `PATH`. Therefore, use `./demo.sh` when intentionally running a file in CWD.

Do not casually add `.` to `PATH`: an untrusted directory could contain an executable sharing the name of a command you intend to run. Check command resolution in Bash with:

```bash
type -a demo.sh
command -v bash
```

If `demo.sh` is not found, `type` reporting an error is normal. Finding a name via PATH does not prove the target file is trustworthy.

## 3. `source` and Dot (`.`): Loading Code into the Current Shell

Bash syntax:

```bash
source ./setup.sh
. ./setup.sh
```

Both execute the file contents **in the calling shell's environment**. `source` is Bash's familiar builtin; `.` is the corresponding syntax in POSIX shell, though details regarding file lookup, arguments, and error rules vary across shells.

A sourced file does not require execute permission; fundamentally, it must be readable and interpretable by the shell. **A shebang does not make `source` spawn a different interpreter:** if Bash sources a file written for PowerShell or Python, it still tries to parse it as Bash syntax and will fail.

### 3.1. Variables and Functions Defined by `source` Persist Afterward

Suppose `helpers.sh` contains:

```bash
# helpers.sh (for Bash)
APP_STAGE='dev'

say_stage() {
  printf 'Stage: %s\n' "$APP_STAGE"
}
```

In interactive Bash:

```bash
source ./helpers.sh
printf '%s\n' "$APP_STAGE"
say_stage
```

After `source`, `APP_STAGE` and `say_stage` are available in the **same Bash session**. If you run `bash ./helpers.sh` instead of sourcing, those definitions are created in a **child Bash** and vanish when the child process exits; they do not appear in the parent Bash.

Keep in mind:

- **Shell variables** are not automatically **environment variables**. Only with `export APP_STAGE` (or equivalent export syntax) do child processes receive that variable via the environment.
- **Bash functions** are not automatically visible to external programs; Bash has a function-export mechanism, yet it is non-universal and carries security implications. Never use exported functions as a general interface across tools.
- **Local variables** declared with `local` inside a Bash function have their own scope; sourcing at top level does not create a new local scope. When sourcing inside a function, Bash's scoping/dynamic scoping rules must be evaluated carefully.

### 3.2. Working Directory Changes Can Affect the Caller

Suppose `move.sh` contains:

```bash
cd /tmp || return 1
```

If you source the file in Bash on a Unix-like system where `/tmp` is available, **the current Bash's CWD changes**. If invoked via `bash ./move.sh`, only the child Bash's CWD changes; the parent Bash stays in the previous directory.

Note that `return` fits when a file **is sourced**, yet is **not** how to terminate a standalone top-level script. A file used in both modes should separate logic and status reporting rather than mixing `return`/`exit`.

To experiment without altering the main session, use a **subshell**:

```bash
(
  printf 'Before: %s\n' "$PWD"
  cd /tmp || exit 1
  printf 'Inside: %s\n' "$PWD"
)
printf 'Caller: %s\n' "$PWD"
```

Because `cd` runs inside `( ... )`, the parent Bash's CWD stays untouched. `{ ...; }` **does not** create a subshell this way; commands in `{}` normally run in the current shell unless placed in a pipeline or context that forces a subshell.

### 3.3. `source` Also Changes Shell Options and Traps

A sourced file may contain:

```bash
set -u
shopt -s nullglob
trap 'printf "Exiting\n"' EXIT
umask 077
```

After sourcing in the current Bash, these changes can **continue affecting subsequent commands**, not just the lines inside the file:

- `set -u` alters how unset variable references behave.
- `nullglob` changes how unmatched globs expand.
- `trap` can overwrite or install signal/`EXIT` handlers for the calling shell.
- `umask` changes the default permission mask for files created in the process and inherited by child processes.

Consequently, **never source a script just to "see what it prints"** without inspecting it first. It can run `cd`, alter shell configuration, call `exit`, open file descriptors, or modify the system under your permissions.

## 4. Safe Experiment: Running and Sourcing the Same File

The example below targets Bash on Unix-like systems with `mktemp`. Changes occur strictly **inside the test subshell**, avoiding altering your active terminal. It creates a single file in a temporary directory and cleans up on exit.

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  cat > "$demo_dir/define.sh" <<'SCRIPT'
DEMO_MARKER='loaded'

show_marker() {
  printf 'Marker: %s\n' "$DEMO_MARKER"
}
SCRIPT

  printf '%s\n' '--- Run in child Bash ---'
  bash "$demo_dir/define.sh"
  if [[ ${DEMO_MARKER+x} ]]; then
    printf 'Unexpected: marker exists\n'
  else
    printf 'Marker not present in caller\n'
  fi

  printf '%s\n' '--- Source in current Bash ---'
  source "$demo_dir/define.sh"
  printf 'Marker now: %s\n' "$DEMO_MARKER"
  show_marker
)
```

Predictions:

1. After `bash "$demo_dir/define.sh"`, **the calling Bash** does not have the new `DEMO_MARKER` because the assignment occurred only in the child Bash.
2. After `source "$demo_dir/define.sh"`, the calling Bash inside the test subshell has `DEMO_MARKER='loaded'` and the `show_marker` function.
3. Once the `( ... )` block ends, variables and functions inside the block **are not propagated back to the parent Bash terminal**.

In this test, `mktemp -d` creates a temporary directory; `trap` deletes that directory upon normal subshell exit. Use `rm -rf` only with **a verified temporary path created by the program itself**, never with arbitrary inputs. `SIGKILL`, power loss, or system crashes can prevent traps from running; cleanup therefore has no absolute guarantee.

### 4.1. Testing Effects on Environment Variables

Bash distinguishes unexported shell variables from exported environment variables:

```bash
(
  INTERNAL_ONLY='private-to-this-shell'
  export SHARED_WITH_CHILD='visible'

  bash -c '
    printf "Internal: [%s]\n" "${INTERNAL_ONLY-}"
    printf "Shared: [%s]\n" "${SHARED_WITH_CHILD-}"
    SHARED_WITH_CHILD="changed-in-child"
  '

  printf 'Back in caller: %s\n' "$SHARED_WITH_CHILD"
)
```

`INTERNAL_ONLY` is not passed to the child Bash via the environment unless exported appropriately. `SHARED_WITH_CHILD` receives the initial value, yet reassigning `changed-in-child` **does not return to the parent Bash**. A child process can still write shared files or cause external side effects; **environment isolation is not a sandbox**.

## 5. How Do Sourced Scripts Receive Arguments and Identity?

A script run standalone via Bash receives:

- `$0`: the name used to invoke the script or Bash depending on context.
- `$1`, `$2`, ...: positional arguments.
- `$#`: argument count.
- `"$@"`: each individual argument, preserving spaces.

Example:

```bash
bash ./worker.sh alpha 'two words'
```

Inside `worker.sh`, `$1` is `alpha`, `$2` is `two words`; `"$@"` preserves both arguments. If run via:

```bash
source ./worker.sh alpha 'two words'
```

**Bash** also supports passing arguments after the sourced filename. While executing that file, those arguments become the corresponding positional parameters, and the caller's prior positional parameters are restored per Bash rules once the file completes. **This is a Bash feature**: do not assume every POSIX `sh` or other shell handles arguments to `.` identically.

### 5.1. What If Sourcing Without Arguments?

When sourcing a file **without providing explicit arguments**, the file can see the caller's current positional parameters. A Bash library should avoid top-level `shift`, `set --`, or relying on `$1` unless that is an **explicit contract** with the caller.

A better pattern is defining functions in the sourced file and passing arguments when **calling the function**:

```bash
# helper-lib.sh
describe_args() {
  printf 'Count: %s\n' "$#"
  printf 'Arg: [%s]\n' "$@"
}
```

After sourcing:

```bash
source ./helper-lib.sh
describe_args alpha 'two words'
```

This keeps the library from occupying top-level positional parameters, while the function receives explicit arguments at call time.

### 5.2. `$0` Is Not the Path of the Sourced File

In a standalone Bash script, `$0` usually reflects the name or path used to launch the script. When **sourcing a file**, however, `$0` still refers to the caller (such as the running Bash name), not the sourced library's filename.

Bash provides the special **`BASH_SOURCE`** array to inspect source files along the current call stack. Within a running or sourced file, `${BASH_SOURCE[0]}` is typically the name or path Bash used to read that specific file.

One way to find the Bash file's directory independently of the caller's CWD:

```bash
script_dir=$(
  cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P
) || return 1
```

This line is **a pattern for a sourced file** (using `return` if the directory cannot be resolved). For a standalone top-level script, design suitable error handling (`exit` or a `main` function with `return`). The pattern also has limits: symlinks to scripts, `PATH` resolution, deleted paths, or environments missing `dirname` may require additional handling. Do not treat it as an absolute security-guaranteed path normalizer.

### 5.3. Do Not Assume CWD Is the Script's Directory

A file `/opt/app/scripts/run.sh` may be called from `/home/user`, a CI working directory, or another folder. If inside it you write:

```bash
source ./helpers.sh
```

Bash resolves `./helpers.sh` against the **process CWD**, not automatically relative to `run.sh`'s directory. To load a file sitting beside the script, derive the path from `${BASH_SOURCE[0]}` with proper validation and quoting.

In production scripts, clarify whether relative paths resolve from the **caller's CWD** or the **script's installation directory**. Never issue a global `cd` just to avoid path reasoning, as sourcing can unintentionally change the caller's CWD.

## 6. `return` vs. `exit`: A Critical Distinction

Two common keywords:

| Keyword | Inside a Bash Function | Inside a Sourced Bash File | Inside a Standalone Bash Script |
| --- | --- | --- | --- |
| `return [n]` | Exits the function, returning status `n`. | Exits the sourced file, returning control to caller. | Invalid at top level of an unsourced script; may cause error and unintended continuation. |
| `exit [n]` | Terminates the current shell process. | **Terminates the shell sourcing the file** (potentially your interactive terminal). | Terminates the Bash running the script, returning status to parent shell. |

Never confuse `return` and `exit` when building shell libraries. A config file containing `exit 1` can **close your entire Bash session** if someone loads it with `source`.

### 6.1. Safely Loading a File Containing `return`

Bash example:

```bash
(
  demo_dir=$(mktemp -d) || exit 1
  trap 'rm -rf -- "$demo_dir"' EXIT

  cat > "$demo_dir/guard.sh" <<'SCRIPT'
printf 'Before return\n'
return 3
printf 'After return (unreachable)\n'
SCRIPT

  if source "$demo_dir/guard.sh"; then
    printf 'Sourced file returned success\n'
  else
    status=$?
    printf 'Sourced file returned: %s\n' "$status"
  fi

  printf 'Caller continues\n'
)
```

Result: `Before return` prints; `After return` does not run; `source` returns status `3`; the calling Bash **continues** into the `else` branch and prints `Caller continues`.

In Bash, `source`'s status is normally the status of the last command executed in the file, or the status specified by `return`. Therefore, when error branching is needed, **check the result of `source`** like any other command.

### 6.2. Never Test `exit` by Sourcing Directly into Your Terminal

Suppose a file contains:

```bash
exit 7
```

When sourced into interactive Bash, this command can **terminate the active Bash session**, rather than simply "returning 7 to the terminal." To test without affecting your main session, isolate the test in a child Bash, for example:

```bash
bash -c 'exit 7'
status=$?
printf 'Child status: %s\n' "$status"
```

This demonstrates **`exit` inside a child Bash**, not sourcing an `exit`-containing file into a live session.

### 6.3. `set -e` Still Has Special Semantics When Sourcing

`source` runs commands directly inside the caller, so active options (`set -e`, `set -u`, `pipefail`) can affect loading. Conversely, the sourced file can **modify those very options**. If `source` appears in `if`, `&&`, or `||`, Bash's `errexit` exceptions can also affect how statuses are evaluated **inside the sourced file**.

A library with a sound error contract should:

- Check fallible steps explicitly with `if`, `case`, and `return`.
- Not rely solely on `set -e` to halt on failure.
- Avoid toggling global options unexpectedly.
- Never mask failures with a trailing successful `printf` after a critical command failed.
- Document clearly if the file **is designed to be sourced** and has side effects.

## 7. `exec`, Subshells, and Command Grouping Are Not `source`

### 7.1. `exec script` Replaces the Current Process

Example using a child subshell so the interactive shell stays safe:

```bash
(
  printf 'Before exec\n'
  exec bash -c 'printf "Child replacement\n"'
  printf 'After exec (unreachable)\n'
)
```

With a successful `exec` call, the shell process executing `exec` **is replaced** by the target program. The line after `exec` does not run; here `( ... )` confines the effect to a subshell, so your Bash terminal continues. Keep in mind that **control never returns to the previous shell** after a successful `exec`.

If you accidentally run `exec ./script.sh` in your active terminal, your current shell session is replaced; when the new program exits, the session is not restored like a function call. **Never use `exec` to "run a file and get control back"** when the caller needs to continue.

### 7.2. `( ... )` Isolates Changes at the Subshell Level

```bash
value=before

(
  value=inside
  printf 'Inside: %s\n' "$value"
)

printf 'Outside: %s\n' "$value"
```

In Bash, the outputs are `inside` and `before` respectively. A subshell has its own execution environment, so variable modifications inside it do not return to the caller. Parentheses **do not require a separate script file**.

By contrast:

```bash
value=before

{
  value=inside
  printf 'Inside block: %s\n' "$value"
}

printf 'Outside block: %s\n' "$value"
```

`{ ...; }` normally runs in the **same shell environment** unless placed in a construct that forces a subshell, so `value` remains `inside`. Note that Bash requires proper whitespace and command separators around `{` and `}`.

### 7.3. `bash -c 'source file'` Still Only Sources Inside the Child Bash

```bash
bash -c 'source ./helpers.sh; say_stage'
```

Here, `source` runs **inside the Bash spawned by `bash -c`**, not in the Bash terminal that called `bash -c`. Functions and variables sourced into the child Bash do not propagate back to the parent terminal. The `source` keyword **does not confer system-wide scope**; scope depends on which shell executes it.

## 8. Designing Library Files and CLI Scripts for Clear Purpose

When a file is meant to be **sourced**, treat it as a **shell library**. When meant to be **run standalone**, treat it as a **CLI/script entry point**. The two have different goals:

| Characteristic | Sourced Library | Standalone Script |
| --- | --- | --- |
| Primary interface | Functions, config variables, aliases, or Bash utilities. | Arguments, options, stdin/stdout/stderr, exit code. |
| Scope of impact | Same shell as caller; risk of mutating caller state. | Usually a separate process; shell state changes do not return to parent. |
| Proper termination | `return` or reaching end of file. | `exit` or ending with an explicit status. |
| Path handling | Needs to know where it is sourced from. | Needs to know where the script lives and what caller's CWD is. |
| Reusability | Avoid heavy work and top-level side effects. | Can run active workflow under `main "$@"`. |
| Testing | Test functions after sourcing in a test shell. | Test with argv, env, and exit status in a child process. |

### 8.1. Well-Designed Library: Primarily Defines Functions

Example `lib.sh`:

```bash
# Intended to be sourced in Bash; performs no automatic work
normalize_mode() {
  case $1 in
    dev|test|prod)
      printf '%s\n' "$1"
      ;;
    *)
      printf 'Invalid mode: %s\n' "$1" >&2
      return 2
      ;;
  esac
}
```

Caller:

```bash
source ./lib.sh

if mode=$(normalize_mode "${APP_MODE:-dev}"); then
  printf 'Mode: %s\n' "$mode"
else
  status=$?
  printf 'Mode error: %s\n' "$status" >&2
  exit "$status"
fi
```

The function defines a **contract**: stdout outputs only the value when valid, stderr emits diagnostics on error, and status is non-zero when invalid. When calling inside `$(...)`, check the assignment's exit status **explicitly** with `if` rather than relying on `set -e`.

### 8.2. A File That Can Be Both Sourced and Executed: The `main` Guard

In Bash, a common pattern separates function declarations from the entry point:

```bash
#!/usr/bin/env bash

say_hello() {
  local name=${1:-world}
  printf 'Hello, %s\n' "$name"
}

main() {
  if (( $# > 1 )); then
    printf 'Usage: %s [name]\n' "$0" >&2
    return 2
  fi

  say_hello "${1:-world}"
}

if [[ ${BASH_SOURCE[0]} == "$0" ]]; then
  main "$@"
fi
```

- When the file **runs directly via Bash** or a Bash shebang, the condition is normally true, so `main "$@"` runs.
- When the file **is sourced from another Bash script**, `${BASH_SOURCE[0]}` is usually the file's path while `$0` is the caller, so the condition is normally false; the file only defines functions.
- `main` uses `return` because it is a function; the top-level script receives the status of the final conditional command where applicable.

This is a **Bash convenience convention**, not an unforgeable identity check. With symlinked paths, unusual invocation methods, or nested structures, test in the real environment. When high clarity is needed, split into **two separate files**: one library and one entry point.

### 8.3. Avoiding Name Collisions When Sourcing Multiple Libraries

Because `source` brings names into the current shell, two files might both declare a `mode` variable or a `log` function and **overwrite each other**. You should:

- Prefix function/variable names per project when sharing a session.
- Use `local` for working variables inside Bash functions.
- Minimize top-level executable code in libraries.
- Clarify which file owns shell options/traps and whether altering them is permitted.
- Avoid sourcing the same library repeatedly if repetition causes non-idempotent side effects.

Bash has no module isolation like many application languages; `source` is **loading and running code** within a shared namespace.

## 9. Environment Variables and Cases Where Sourcing Is Intentional

Some setup scripts are **deliberately designed to alter a shell session**, such as configuring `PATH`, `VIRTUAL_ENV`, toolchain variables, or defining functions/aliases. Running them in a child Bash means changes **do not return to the current session**; users wonder why the command "had no effect."

Example `env-setup.sh`:

```bash
# This file is designed to be sourced from a trusted Bash session
export TOOL_HOME='/opt/example-tool'
export PATH="$TOOL_HOME/bin:$PATH"
```

When loaded:

```bash
source ./env-setup.sh
command -v example-tool
```

`TOOL_HOME` and `PATH` in the **current Bash** are updated; subsequent commands resolve against the new `PATH`.

**Warnings:**

- `/opt/example-tool` and `example-tool` are illustrative only and may not exist.
- Prepending to `PATH` changes **executable precedence**, risking selecting the wrong or an untrusted executable. Use only controlled paths.
- Sourcing a file from a project or the Internet that you **have not inspected** can execute unintended code with your current session's privileges.
- A `.env` file may look like `KEY=value` data, yet sourcing it **allows shell syntax execution** inside the file. If the source is untrusted, use a contract-compliant data parser instead of blindly sourcing it.

### 9.1. Why Does a Child Process Not Modify the Parent's Environment Variables?

```bash
(
  export DEMO_FLAG=original

  bash -c '
    DEMO_FLAG=changed
    export NEW_FLAG=child_only
    printf "Child: %s\n" "$DEMO_FLAG"
  '

  printf 'Caller: %s\n' "$DEMO_FLAG"
  printf 'NEW_FLAG in caller: [%s]\n' "${NEW_FLAG-}"
)
```

The child Bash receives an **initial copy of the environment**, yet has no standard shell API to push variable assignments back into the parent's variable table. Child output, files, sockets, or IPC can transfer **data**, which never turns into variable assignments in the parent on its own. To update caller variables, the caller must **explicitly process data** or source trusted code inside its own environment.

Never solve this with `eval "$(untrusted_command)"`: that turns untrusted output into executable commands. To exchange config, choose structured data or key-value pairs with a safe parser.

## 10. PowerShell: Call Operator `&`, Dot-Sourcing, and Separate Processes

PowerShell uses different syntax from Bash. For `helper.ps1`, three common patterns:

```powershell
.\helper.ps1
& .\helper.ps1
. .\helper.ps1
```

- `.\helper.ps1` and `& .\helper.ps1` both run the PowerShell script; `&` is the **call operator**, useful when the path is stored in a variable or invoking an expression. The script normally runs in its **own script scope**.
- `. .\helper.ps1` is **dot-sourcing**: the dot operator and path are **separated by a space**; variable and function declarations run in the **current scope**.
- **There is no 1-to-1 process equivalence** between `bash ./file.sh` and `& .\file.ps1`: the call operator runs `.ps1` in the **same PowerShell process/runspace** under a separate script scope, rather than spawning a new `pwsh` process by default.

### 10.1. Dots in PowerShell Are Easy to Confuse

| PowerShell Syntax | Meaning |
| --- | --- |
| `.\script.ps1` | Run script file by relative path from CWD. |
| `& .\script.ps1` | Invoke script file via the call operator. |
| `& "$scriptPath"` | Invoke path held in variable via the call operator. |
| `. .\script.ps1` | **Dot-source** file into the current scope. |
| `. "$scriptPath"` | Dot-source file by path held in variable. |
| `pwsh -NoProfile -File .\script.ps1` | Run in a **new PowerShell 7+ process** if `pwsh` is present. |
| `powershell.exe -NoProfile -File .\script.ps1` | Run in a **new Windows PowerShell process** if present. |

Never confuse `.\` (part of a **file path**) with `. ` (the **dot-sourcing** operator, with a space after it).

### 10.2. Scope Is Not Process: An Important Example

Suppose `helper.ps1` contains:

```powershell
$ModuleFlag = 'loaded'

function Show-ModuleFlag {
    "ModuleFlag=$ModuleFlag"
}
```

If you run:

```powershell
& .\helper.ps1
Get-Variable ModuleFlag -ErrorAction SilentlyContinue
```

`$ModuleFlag` normally does not exist in **the caller's scope** because it was created in script scope without being exported to the caller. If you run:

```powershell
. .\helper.ps1
Show-ModuleFlag
```

the function and variable are defined in the **current scope**, so they remain usable after dot-sourcing.

**Important:** PowerShell scope **is not process isolation**. A script invoked with `&` can still alter `$env:NAME` environment variables (the process environment), touch files, access system resources, or modify session state such as working location, preferences, and connections. Do not treat `&` as a sandbox and do not assume all side effects are isolated from the caller. When the goal is **execution isolation**, launch a separate `pwsh`/`powershell.exe` process with appropriate arguments.

### 10.3. Launching a New PowerShell Process

On systems with PowerShell 7+:

```powershell
pwsh -NoProfile -File .\worker.ps1 -Mode test
$nativeCode = $LASTEXITCODE
"Worker exited: $nativeCode"
```

`pwsh` spawns a **separate process**; variable/function changes inside it do not return to the parent PowerShell. `$LASTEXITCODE` holds the exit code of the latest native program in appropriate contexts; read it immediately after the call for accurate handling.

PowerShell script execution may be subject to execution policy and file access permissions. **Execution policy is not a comprehensive security boundary**; do not disable or bypass it arbitrarily without understanding machine and organizational policy. If a script fails to run, check paths, permissions, PowerShell version, and managed policy rather than disabling security controls globally.

### 10.4. PowerShell `return`, `exit`, and Passing Data

In PowerShell, `return` inside a function/script returns control and can emit a value onto the output pipeline; `exit` alters control flow and can set the exit code in script/host contexts. Rules differ from Bash and depend on how the script is invoked. For **dot-sourced** files, avoid `exit` or unexpected scope/session changes; to report errors, design functions using `throw`, structured results, or explicit status, with `try/catch` in the caller where appropriate.

Distinguish **values sent to the PowerShell pipeline** from **caller variables**. A script called with `&` can return objects through the pipeline **without** leaving variables behind in the caller's scope:

```powershell
$result = & .\worker.ps1
```

Here `$result` holds **output**; it does not mean the script's internal variables leaked into the caller's scope. If `worker.ps1` calls native commands or cmdlets that fail, inspect exit codes/exceptions via the appropriate mechanism rather than checking `$result` alone.

## 11. Windows CMD: `call`, `cmd /c`, and `setlocal`

CMD has no direct builtin equivalent to Bash's `source`, yet **`.bat`/`.cmd` batch files can run inside the same command interpreter**, meaning environment changes from a batch file can persist in the CMD session unless isolated.

| CMD/Batch Invocation | Typical Meaning |
| --- | --- |
| `helper.cmd` at CMD prompt | Runs batch in current command interpreter; returns to prompt upon completion. |
| `call helper.cmd` **from another batch file** | Invokes child batch and **returns to the line after `call`** in the calling batch. |
| `helper.cmd` **directly from another batch** | Can **transfer control** to the invoked batch without returning to the next line in the caller. |
| `cmd /d /c helper.cmd` | Runs via a **child `cmd.exe`**; returns to the calling CMD process when finished. |
| `setlocal` / `endlocal` in batch | Scopes environment changes within the managed batch region. |

Example inside a calling batch file:

```bat
@echo off
call "%~dp0helper.cmd"
echo Returned from helper with ERRORLEVEL=%ERRORLEVEL%
```

`%~dp0` is the calling batch's directory per CMD expansion syntax; the path string is quoted. Omitting `call` and writing another batch's name directly **inside a batch** can prevent subsequent code from running as the author expected.

### 11.1. `setlocal` Helps Scope CMD Environment Variables

Sample batch:

```bat
@echo off
setlocal

set "TEMP_MODE=demo"
call "%~dp0helper.cmd"
set "RC=%ERRORLEVEL%"

endlocal & exit /b %RC%
```

With `setlocal`, environment variable changes in that region are reverted at `endlocal` (subject to CMD rules and limits). `endlocal & exit /b %RC%` relies on CMD expanding `%RC%` across the entire line before the local environment ends, returning the child batch's code.

**Caution:** `call` can trigger an extra CMD parsing pass; never feed untrusted strings containing `%`, `!`, quotes, or metacharacters into a concatenated `call` command. `setlocal` is not a security sandbox and does not roll back file or network modifications. If `helper.cmd` calls `exit` instead of `exit /b`, it can terminate the interpreter unexpectedly.

### 11.2. `cmd /c` Provides a Clearer Child-Process Model

On Windows:

```bat
cmd /d /c "echo Running in child CMD"
echo Back in parent CMD
```

`/c` executes the command string and exits the child CMD; `/d` disables CMD AutoRun for that call. This separates child process environment variables from the parent process, though it **does not** isolate file, network, or account effects. `cmd /c` quoting rules are complex: avoid building commands from untrusted user data.

## 12. Which Shell Is Running? Why Does a "Valid" Script Still Fail?

A script may work in a Bash terminal yet fail in CI, an IDE, or when someone invokes it via `sh`. Typical causes:

1. **Interpreter mismatches syntax**: `[[ ... ]]`, Bash arrays, or `source`, yet the file runs via POSIX `sh`.
2. **Missing execute permission**: `./script.sh` fails with permission denied, whereas `bash script.sh` reads it if readable.
3. **Invalid shebang**: missing interpreter, CRLF injecting `\r` into shebang, or `env bash` resolving wrong PATH.
4. **CWD differs from script directory**: `./config.sh` is not beside the script as assumed.
5. **Unexported variable**: parent shell has a variable, child script misses it because it is only a shell variable.
6. **Sourced inside the wrong shell**: `source` ran inside a child Bash via `bash -c`, leaving the parent terminal unchanged.
7. **Data contains spaces**: unquoted paths cause one argument to split into multiple arguments.
8. **Exit code masked**: a sourced script ends with a successful command, or a pipeline only reports the last stage's status by default.
9. **PowerShell scope misunderstood**: `& file.ps1` does not leave script-local variables behind, yet can still change the process environment.
10. **Batch missing `call`**: parent batch never regains control after switching to another batch.
11. **PowerShell permissions/policy**: `.ps1` is blocked by environment settings rather than syntax errors.
12. **Untrusted file loaded**: `source` or dot-sourcing executes commands directly inside the caller's session.

### 12.1. Checking Process Identity in Bash

In Bash, `BASHPID` reports the PID of the **current Bash**; `$$` is the traditional PID variable, yet has special inheritance behavior in **subshells**. Therefore, when studying differences between a parent shell and subshells, `BASHPID` is clearer than assuming `$$` always differs.

Bash example:

```bash
printf 'Caller BASHPID=%s\n' "$BASHPID"

(
  printf 'Subshell BASHPID=%s\n' "$BASHPID"
)

bash -c 'printf "Child Bash BASHPID=%s\n" "$BASHPID"'
```

Do not infer that `source` spawned a process merely because a child tool invoked inside the sourced file has its own PID. `source` itself reads the file in the caller, **while commands inside that file** can still spawn external programs or child processes.

### 12.2. Propagating Status with `if` and `$?`

Whether running a standalone script or sourcing, check the result when the step is critical:

```bash
if bash ./worker.sh 'input with spaces'; then
  printf 'Worker succeeded\n'
else
  status=$?
  printf 'Worker failed: %s\n' "$status" >&2
  exit "$status"
fi
```

For sourcing:

```bash
if source ./trusted-setup.sh; then
  printf 'Setup loaded\n'
else
  status=$?
  printf 'Setup failed: %s\n' "$status" >&2
fi
```

Both files in these examples are placeholders and must exist and be trusted. In a Bash script with `set -e`, placing `source` in an `if` condition can trigger **`errexit` exceptions inside the sourced file**. Do not treat `if source ...` as a guarantee that any failing subcommand forces `source` to return non-zero; the file must define an explicit status contract.

## 13. When to Choose Which Method?

| Need | Reasonable Choice | Reason |
| --- | --- | --- |
| Run standalone task needing an exit code | `bash ./task.sh` or `./task.sh` with proper shebang/permissions. | Separates shell environment; caller gets status and can continue. |
| Load shared Bash functions | `source ./trusted-lib.sh`. | Functions/variables are defined in the active session. |
| Set PATH/toolchain for current Bash session | `source ./trusted-env.sh` when designed for this. | Environment variables update in the caller. |
| Test a file with side effects without altering terminal | Run in a controlled child Bash/subshell. | Isolates shell state; not a system sandbox. |
| Run PowerShell script without keeping local variables | `& .\task.ps1` or `.\task.ps1`. | Uses separate script scope in the same process/runspace. |
| Load PowerShell functions into current scope | `. .\trusted-functions.ps1`. | Dot-sourcing places definitions in caller's scope. |
| Need an independent PowerShell process | `pwsh -NoProfile -File ...`. | New process has a separate environment. |
| Call another batch from CMD batch and continue | `call helper.cmd`. | Returns control to calling batch. |
| Need a child CMD process | `cmd /d /c ...`. | Runs a child command interpreter. |

**There is no rule that "sourcing is always better" or "running a child process is always safer."** Decide based on **whether the calling shell/session must be modified**, **what data must be exchanged**, **who is authorized to execute code**, and **where errors and cleanup belong**.

## 14. Safety When Loading and Running Scripts

### 14.1. `source` Executes Code, Not Just Configuration

If a file contains:

```bash
export API_ENDPOINT='https://example.invalid'
printf 'Config loaded\n'
```

it does not merely provide `KEY=value` pairs; it **executes `printf`**. Likewise, the file can contain arbitrary `rm`, `curl`, `eval`, `exit`, redirections, or shell functions. Only source files from trusted sources whose contents and effects you understand.

For configuration files coming from users, CI, or the network, use a **data parser** or key/value allowlist matching a documented format. Never use `source`, `eval "$(cat config)"`, or PowerShell dot-sourcing to parse untrusted data files.

### 14.2. Separate Process Does Not Make Code "Harmless"

A script running in a child Bash still has permission to **read/write files, access the network, spawn processes, and read exported environment variables** under the current account. Shell state isolation protects only the parent shell's local variables, functions, and CWD; it **does not protect the system from malicious code**.

When true privilege restriction is needed, use least-privilege accounts, filesystem permissions, appropriate containers/sandboxes/OS policies, and code review before execution.

### 14.3. Do Not Trust an Uncontrolled PATH

Commands like `bash`, `sh`, `pwsh`, `git`, or `tool` can resolve through PATH; PowerShell also has aliases/functions, and Windows uses PATHEXT. Use:

```bash
type -a bash
command -v bash
```

or in PowerShell:

```powershell
Get-Command pwsh -All
```

to inspect. Finding a file does not prove it is trustworthy. In sensitive automation, use verified executables and restrict writable directories on PATH.

### 14.4. Do Not Assume Ambiguous Syntax "Switches Shells"

A file may have `#!/usr/bin/env bash`, yet when invoking:

```bash
sh ./tool.sh
```

you are **telling `sh` to process the file**, not automatically "honoring Bash from the shebang." Likewise, `source ./tool.sh` uses the **syntax of the shell doing the sourcing**. Document interpreter requirements clearly in project docs and entry points.

### 14.5. Cleanup Must Not Break the Calling Shell

A sourced file can install traps, open FDs with `exec`, or change CWD without restoring it. When designing a shell library that allocates temporary resources:

- Clarify **who owns and closes** FDs, temporary files, and pipes.
- Minimize global state changes; restore `PWD`/shell options only when designed and tested.
- Use `return` on errors in sourced files, never `exit` that terminates the caller.
- Do not overwrite the interactive session's `trap EXIT` without explicit agreement/policy.
- Do not assume `trap` executes after every signal; `SIGKILL` and system crashes can bypass cleanup.

## 15. Quick Diagnostic Checklist

When running a script fails to produce the expected effect:

1. **Is the goal running a task or loading definitions?** If variables/functions must appear in the current shell, consider `source`/dot-sourcing; if only results/exit codes are needed, run standalone.
2. **Was the right shell invoked?** `bash`, `sh`, shebang, `pwsh`, `powershell.exe`, or CMD?
3. **Does the file have proper permissions?** `./file.sh` requires executable; `bash file.sh` requires readable.
4. **What is the CWD?** Check `pwd`/`Get-Location` and the script path instead of guessing relative paths.
5. **Were arguments quoted?** Filenames with spaces must remain single arguments.
6. **Were variables exported?** Bash variables do not automatically pass to child processes.
7. **Did `source` alter shell options or traps?** Check `set -e`, `set -u`, `nullglob`, `umask`, or `trap`.
8. **Was `$0` confused with `${BASH_SOURCE[0]}`?** Inside a sourced file, `$0` is usually the caller.
9. **Is there an `exit` inside a sourced file?** It can terminate the active parent shell.
10. **In PowerShell, is it scope or process?** `&` does not spawn `pwsh`; dot-sourcing differs from `-File`.
11. **In CMD from a parent batch, was `call` used?** Without it, later statements may not run.
12. **Was the exit code checked?** A success log line or defined function does not prove all preceding steps succeeded.
13. **Is the source content trustworthy?** Read, review, and restrict privileges before running.
14. **Tested in an environment isolated from real data?** Use temporary files/directories, child processes, and controlled cleanup.

## 16. Practice Exercises

### Exercise A — Distinguishing Execution and Sourcing

Use the `define.sh` example from section 4. Predict in the test Bash subshell:

1. Do `DEMO_MARKER` and `show_marker` appear after `bash "$demo_dir/define.sh"`?
2. Do they appear after `source "$demo_dir/define.sh"`?
3. Why do those two definitions no longer exist in the parent Bash terminal after exiting `( ... )`?

### Exercise B — Shebang and Execute Permission

Suppose `demo.sh` starts with `#!/usr/bin/env bash` and is readable yet lacks the executable bit. Explain why `bash ./demo.sh` works while `./demo.sh` may fail. After `chmod +x`, what changes? If you run `sh ./demo.sh`, which interpreter parses the Bash syntax?

### Exercise C — Shell Variables vs. Environment Variables

```bash
(
  ONLY_LOCAL=one
  export EXPORTED=two

  bash -c 'printf "LOCAL=[%s] EXPORTED=[%s]\n" "${ONLY_LOCAL-}" "${EXPORTED-}"'
)
```

Predict the output. If the child Bash assigns `EXPORTED=three`, why does the parent Bash still see `two`? Write an example using `source` from a trusted file to intentionally update a current Bash variable.

### Exercise D — `return` vs. `exit`

Suppose `lib.sh` is designed to be sourced. It must return code `2` when a condition check fails **without closing the caller's Bash session**. Should it use `return 2` or `exit 2` at top level? Design an `if source ...; then ... else status=$?; ... fi` branch to capture the code and report a message.

### Exercise E — Path of the Sourced File

A caller is standing in `/home/user` yet sources `/opt/app/lib/helpers.sh`. Inside that file, where will `source ./constants.sh` look? Why should you not assume CWD is `helpers.sh`'s directory? Show how to use `${BASH_SOURCE[0]}` and quoted paths to locate a file next to the library, and note limitations with symlinks.

### Exercise F — PowerShell `&` vs. Dot-Sourcing

Suppose `helper.ps1` defines `$ModuleFlag` and `Show-ModuleFlag` as in section 10.2. Compare:

```powershell
& .\helper.ps1
. .\helper.ps1
pwsh -NoProfile -File .\helper.ps1
```

Which places variables/functions in the **caller's scope**, which runs in **script scope**, and which spawns a **new process**? Why can `&` still change `$env:NAME` in the PowerShell session even though it leaves no local script variables behind?

### Exercise G — Does a CMD Batch Return?

Given `parent.cmd` invoking `child.cmd` followed by `echo Returned`. Explain when `call child.cmd` is needed and the role of `setlocal`/`endlocal`. If using `cmd /d /c child.cmd`, how do process relationships and environment changes differ?

### Exercise H — Designing a File Both Runnable and Sourceable

Read the `say_hello` and `main` guard example in section 8.2. Identify which lines only define functions and which run when the script executes standalone. Add an argument-count check returning `2`, then load the file via `source` to confirm it does not automatically print `Hello`. Explain why separating library and entry point is preferable when high clarity is required.

### Exercise I — Designing CI Without State Leaks

A CI job needs to (1) load shared Bash functions, (2) run an independent build task, and (3) preserve exit code and logs to decide whether to stop. Evaluate this structure:

```bash
source ./trusted-build-lib.sh

if bash ./build.sh 'input file.txt'; then
  printf 'Build OK\n'
else
  status=$?
  printf 'Build failed: %s\n' "$status" >&2
  exit "$status"
fi
```

Explain why `trusted-build-lib.sh` must be reviewed and have a contract against unexpected environment mutations, why `build.sh` should run independently, and why the build status must be checked before printing "Build OK". If you add `tee`, how would you use `pipefail` or `PIPESTATUS` so a successful log step does not mask a build failure?

**Target outcome:** learners distinguish **executing a script** from **loading a script into the current session**, understand process/scope boundaries, shebangs, and executable permissions, know when to use `source`, `.`, `bash`, `exec`, `&`, PowerShell dot-sourcing, and CMD `call`, and manage environment, paths, side effects, and exit codes properly for safe, easily verifiable automation.
