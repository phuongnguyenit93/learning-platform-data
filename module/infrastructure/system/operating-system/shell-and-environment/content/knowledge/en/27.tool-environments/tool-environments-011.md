# Restoring Session Configuration After Completing a Task

## 1. A Command Runs, Yet Leaves the Shell Session "Broken" Afterward

You are working in a terminal with Python, Git, and a build toolchain ready. To test an SDK version, you temporarily prepend the tool directory to <code>PATH</code>, change <code>APP_MODE</code>, change the working directory, and enable several shell options:

~~~bash
export APP_MODE=debug
export PATH="$HOME/tools/experimental/bin:$PATH"
cd project-example
~~~

The task finishes, yet subsequent commands keep picking the experimental tool version; another script unexpectedly sees <code>APP_MODE=debug</code>; the current directory is no longer where you started. If the same terminal session continues running other tasks, **temporary configuration becomes a lasting side effect**.

In PowerShell, the same issue arises with <code>$env:PATH</code>, <code>$env:APP_MODE</code>, <code>Set-Location</code>, and <code>$ErrorActionPreference</code>. In CMD batch scripts, a <code>set PATH=...</code> statement affects subsequent commands unless properly bounded with <code>setlocal/endlocal</code>.

The central question of this lesson is:

> After a task finishes, how do you ensure the **calling session returns to its prior configuration**—or at least guarantee temporary changes never escape their intended scope?

The lesson **"Restoring Session Configuration After Completing a Task"** belongs to the **Tool Environments** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**. The module focuses on mastering shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practicing scripting, processes, `PATH`, and distinguishing Bash from PowerShell for safe, verifiable automation. Thus, this lesson covers more than one tool's "deactivate" command: it explains **session boundaries, state objects, change isolation, cleanup mechanisms, and common restoration failures**.

**Learning objectives:**

1. Identify all configuration state modified by a task: environment variables, <code>PATH</code>, cwd, aliases/functions, shell options, <code>umask</code>, and application state.
2. Distinguish changes **scoped to a child process** from changes to the **current shell** or **persistent configuration**.
3. Use **subshells or separate processes** to isolate changes up front whenever possible.
4. Explain why <code>source</code>/<code>.</code> and environment activation commands modify the active session itself.
5. Save and restore **variable existence (set vs. unset)** accurately, not merely string contents.
6. Use <code>trap</code>, <code>try/finally</code>, and <code>setlocal/endlocal</code> properly without masking the primary exit code.
7. Avoid broken restorations involving parallel runs, other shells, config files, and out-of-process changes.
8. Design safe experiments, diagnose session drift, and test both success and failure paths.

**Scope:** Bash examples assume Bash on a compatible Unix/Linux/WSL system; PowerShell examples note differences between PowerShell 7+ and Windows PowerShell 5.1 where relevant; CMD examples target Windows. No persistent `PATH` changes, profile edits, Registry writes, or real system configuration changes are required.

## 2. What Is a "Session"? More Than One Kind of State

In command-line work, a **session** spans the shell process, session state, and spawned child processes. However, the OS, shell, and tools do not store everything in a single place.

| State scope | Examples | Lifetime and control |
| --- | --- | --- |
| Current shell variables | Bash <code>name=value</code>; PowerShell <code>$name</code> | Tied to matching shell/session/scope |
| Process environment | <code>PATH</code>, <code>LANG</code>, <code>VIRTUAL_ENV</code> | Process/child inheritance; does not sync backward |
| Working location (cwd) | <code>cd</code>, <code>Set-Location</code> | Bound to process/runspace context per runtime |
| Shell flags/options | <code>set -u</code>, <code>shopt</code> | Affects subsequent shell execution |
| Aliases and functions | <code>alias ll=...</code>, PowerShell <code>Set-Alias</code> | Shell session state; not environment vars |
| Shell traps/handlers | Bash <code>trap ... EXIT</code> | Bound to shell context; can be overwritten |
| Default file permissions | <code>umask</code> | Process mask affecting newly created files |
| Persistent config files | Shell profiles, project configs, User/Machine Registry | Does not auto-rollback on child exit |
| Background jobs/daemons | Tool servers, build workers | May keep running after terminal/command exits |
| External resources | Temp directories, locks, ports, deployments | Requires explicit cleanup/transactions |

A single task can alter **multiple rows simultaneously**. For example, activating a tool can alter `PATH`, set env vars, and define a <code>deactivate</code> function; running a program afterward may write files in <code>HOME</code> or spawn background processes.

**Restoring `PATH` alone does not mean the entire session returned intact.**

### 2.1. Four-Layer Model

~~~mermaid
flowchart TD
    A["Persistent config: profile, registry, files"] --> B["Running shell/process: environment + cwd"]
    B --> C["Tool scope / script / activation"]
    C --> D["Child process or job"]
    D --> E["Files, services, processes, external resources"]
    C -.->|"Can mutate"| B
    C -.->|"If writing config"| A
    D -.->|"If creating resources"| E
~~~

Cleanup **at layer C** may not restore **layers A or E**. Conversely, editing a config file at layer A does not immediately alter the environment of a shell already running at layer B.

### 2.2. Define "Successful Restoration" Before Running

Do not set a vague goal like "put the shell back to normal." List **which attributes the task owns and is permitted to modify**, along with the post-run state required.

Example contract for a build step:

- Run with <code>PATH</code> prepended with one verified toolchain directory.
- <code>APP_MODE</code> equals <code>test</code> only during the build step.
- Working directory is the project directory during execution.
- Afterward, the calling shell keeps its original `PATH`, `APP_MODE`, and cwd.
- The build's exit code is preserved and returned to the caller.
- Temp directories created by the build step are safely removed, even when the build fails.

Writing a clear contract makes verification objective and stops **one task from wiping state owned by the user or another task**.

## 3. Often the Best Approach Is Never Modifying the Parent Session

Instead of altering the current shell's environment and trying to undo everything afterward, run the specially configured work inside a **child process, subshell, or isolated scope**.

### 3.1. A Variable Scoped to One Bash Command

~~~bash
# /usr/bin/env receives the test value only inside the child.
LESSON_MODE=test /usr/bin/env | grep '^LESSON_MODE='

# Inspects caller shell without modifying persistent environment.
printf 'Caller LESSON_MODE: %s\n' "${LESSON_MODE-unset}"
~~~

A prefix assignment before an **external command** exports only into that command's environment, leaving the calling shell free of persistent <code>test</code> state.

**Limitation:** shell builtins, special builtins, functions, and POSIX/Bash rules behave with subtler edge cases; never treat prefix-assignment syntax as a security sandbox. For external executables, this is a clean, common pattern.

### 3.2. Subshells Isolate a Group of Commands in Bash

~~~bash
printf 'Caller before: %s\n' "$PWD"

(
    export LESSON_MODE=test
    export PATH="$HOME/tools/demo/bin:$PATH"
    cd /tmp || exit 1

    printf 'Subshell cwd: %s\n' "$PWD"
    printf 'Subshell mode: %s\n' "$LESSON_MODE"
)

printf 'Caller after: %s\n' "$PWD"
printf 'Caller mode: %s\n' "${LESSON_MODE-unset}"
~~~

Parentheses <code>( ... )</code> run the command list inside a **subshell environment**. Variables, cwd, and most shell state modifications inside the subshell never copy back to the calling shell.

- Curly braces <code>{ ...; }</code> **do not create a subshell** in Bash for normal command grouping.
- A subshell is not a **security sandbox**: it can still delete/write files, call the network, or spawn processes within your permissions.
- External files or services modified inside **do not automatically roll back** when the subshell exits.

### 3.3. Process Boundaries Do Not Undo File Changes

~~~bash
(
    export LESSON_MODE=test
    # A command running here can still write files to the filesystem.
)
~~~

Giving a child process its own environment **does not** create a filesystem transaction. When a task has side effects, design temp paths, backups, atomic file replacements, and cleanup explicitly.

## 4. What Should You Snapshot Before Restoring?

A **snapshot** records initial state before applying edits. Still, not every piece of state should or may be dumped to logs or files.

| Attribute | What to save if the task modifies it | How to restore |
| --- | --- | --- |
| Environment variable | **Did it exist?** and original value | Reassign or unset/remove |
| `PATH` | Original string and process scope | Reassign exact saved string |
| Cwd | Original path | <code>cd</code>/<code>Set-Location</code>/<code>popd</code> |
| Bash shell options | Specific flags/options modified | <code>set</code>/<code>shopt</code> or child scope |
| Umask | Original mask | <code>umask</code> |
| Shell aliases/functions | Existence and original definition | Prefer not overwriting; controlled restore if unavoidable |
| Traps | Pre-existing handlers | Avoid overwriting or plan explicit restore |
| Temp files | Paths and ownership of resources **created by this task** | Safe cleanup with path checks |
| Persistent config | Version/backup and owner | Rollback procedure, not merely unsetting env |
| Background processes | Specific PID/handle and ownership | Stop/wait the exact process, never kill blindly |

### 4.1. Never Dump All of `env` as a Convenient Snapshot

Commands like <code>env</code>, <code>printenv</code>, or <code>Get-ChildItem Env:</code> can include tokens, proxy credentials, and internal metadata. Never dump the full environment into CI logs or broadly readable temp files.

When restoring one variable, **save only that variable in memory** and never log sensitive values.

### 4.2. "Unset" and "Empty" Are Not Always the Same State

In Bash:

~~~bash
unset LESSON_VALUE
export LESSON_VALUE=''
~~~

These two states differ: one variable **does not exist**, while the other exists with an **empty string**. Recording only <code>''</code> cannot distinguish the original state.

PowerShell and Windows environments also show version-dependent differences for empty vs. null variables. Verify the **exact runtime, existence semantics, and restoration API** before treating a snapshot as complete.

## 5. Bash: Use Subshells to Avoid Undoing `PATH`/cwd Manually

This is usually the cleanest pattern for a short check that must not mutate the calling shell's state:

~~~bash
#!/usr/bin/env bash

run_check() (
    # (...) after the function name executes the entire body in a subshell.
    local tool_dir="/opt/example-toolchain/bin"
    export PATH="$tool_dir:$PATH"
    export LESSON_BUILD_MODE=check

    cd "/tmp" || return 2

    # Illustrates a check command that leaves production data untouched.
    printf 'Inside cwd=%s\n' "$PWD"
    printf 'Mode=%s\n' "$LESSON_BUILD_MODE"
    command -v sh >/dev/null
)

if run_check; then
    printf 'Check completed\n'
else
    printf 'Check returned failure\n' >&2
fi

# Caller shell PATH/cwd/LESSON_BUILD_MODE remain unchanged by the function.
~~~

**Note:** <code>tool_dir</code> here is purely an illustrative path. The script does not verify that directory exists or is trusted; in real builds, verify ownership/permissions and tool versions before prepending to `PATH`.

- <code>function-name() ( ... )</code> is valid Bash syntax executing the function body in a subshell.
- Edits to environment, cwd, and shell options inside the body never propagate back to the caller.
- If the function creates files, extra processes, or services, those external resources still need cleanup.
- The check's exit code must be returned explicitly to the caller.

### 5.1. Pitfall to Avoid: Curly Braces Instead of Parentheses

~~~bash
run_check_in_caller() {
    export LESSON_BUILD_MODE=check
    cd /tmp || return 2
}
~~~

A function using <code>{ ...; }</code> runs inside the **current shell** when invoked directly. If you call it and continue using your terminal, cwd and variables have changed. If the task must not alter the caller, use a subshell or explicit snapshot/restore with error handling.

### 5.2. Pipes and Command Substitution Also Have Separate Scopes

~~~bash
result=$(command -v sh)
~~~

Command substitution runs in a subprocess/subshell per Bash rules, capturing stdout into the caller's variable. Note it strips trailing newlines, so it is not a byte-exact transport.

Pipeline stages also typically run in separate process/subshell contexts, with Bash exceptions under <code>lastpipe</code> and job control. Never rely on pipeline subtleties for ambiguous state restoration; an explicit subshell is far easier to verify.

## 6. Bash: `source`, Dot-Sourcing, and Why "Activate" Modifies the Active Session

Not every script invocation spawns a new process. When Bash runs:

~~~bash
./setup.sh
~~~

it executes the script in a **child process/interpreter** (given path, shebang, and execute permissions). Environment assignments in that child never modify the calling shell.

By contrast:

~~~bash
source ./setup.sh

# Or equivalent syntax in Bash:
. ./setup.sh
~~~

runs the contents inside the **current shell**. Any <code>export</code>, <code>cd</code>, alias/function definitions, or shell option edits remain in effect in your terminal after the script finishes.

### 6.1. A Thought Experiment Requiring No Tool Installs

Imagine a small script with two commands:

~~~bash
export LESSON_TOOL_MODE=active
export PATH="/opt/example/bin:$PATH"
~~~

- Execute as a child process: environment edits apply only to that child and its descendants.
- <code>source</code> the script: both commands mutate the **current Bash shell itself**.
- <code>source</code> inside a subshell: edits stay inside the subshell without reaching the caller.

~~~bash
(
    source ./setup.sh
    # Use the setup configuration here.
)
# Caller Bash shell was not directly modified by setup.sh.
~~~

**Never `source` untrusted files.** Sourcing executes code directly in your shell—not passive "config reading"—and can alter traps, aliases, cwd, shell options, or invoke external commands.

### 6.2. Why Is `deactivate` Usually a Function?

When an environment is activated via `source`, undoing `PATH` and variables inside the **calling shell itself** typically requires a **function or sourced script**. A normal child executable cannot rewrite its parent's environment after exiting.

Common Python virtual environment pattern:

~~~bash
# Run only when a venv exists at a trusted path:
# source .venv/bin/activate
# python --version
# deactivate
~~~

<code>deactivate</code> normally restores variables touched by activation. Still, it does not promise to undo every edit you or another program performed while the environment was active.

### 6.3. Why "Activate Then Run Tool" May Be Unnecessary

For some environments, you can invoke the specific executable directly without sourcing activation at all:

~~~bash
# Example, if the venv exists and you know its path:
# .venv/bin/python -m pip --version
# .venv/bin/python your_script.py
~~~

Advantage: avoids modifying the caller shell's `PATH`, cwd, or aliases. Still, not every toolchain is activation-independent; some require multiple variables, runtime hooks, and configs. Check the tool's contract to decide.

## 7. Bash: Saving and Restoring One Variable Properly, Including Unset State

When you **must** mutate a variable inside the current shell, accurate restoration requires saving two facts:

1. Was the variable set beforehand?
2. If set, what was its original value?

Example for a test variable, intended for an isolated shell:

~~~bash
# Save existence flag and original value without printing to logs.
if [[ -v LESSON_CONFIG ]]; then
    lesson_config_was_set=1
    lesson_config_old=$LESSON_CONFIG
else
    lesson_config_was_set=0
fi

export LESSON_CONFIG='temporary'

# ... run tasks requiring LESSON_CONFIG ...

if (( lesson_config_was_set )); then
    export LESSON_CONFIG="$lesson_config_old"
else
    unset LESSON_CONFIG
fi

unset lesson_config_was_set lesson_config_old
~~~

The <code>[[ -v NAME ]]</code> syntax requires a supporting Bash version and is not portable POSIX <code>sh</code>. This pattern saves **value and existence**; Bash shell variables also carry attributes (such as export or read-only), so it is not a full attribute snapshot.

### 7.1. Why `old=$VAR` Alone Is Insufficient

~~~bash
original=$LESSON_CONFIG
export LESSON_CONFIG='temporary'
export LESSON_CONFIG="$original"
~~~

If <code>LESSON_CONFIG</code> was originally **unset**, this creates a new variable holding an empty string instead of removing it; the final state differs from the starting state.

For any config variable where the app distinguishes **unset** from **empty**, this bug silently alters behavior. PowerShell also has version differences around empty environment variables.

### 7.2. Bash Variables Also Have Attributes Beyond Value

Bash variables can carry attributes like <code>export</code>, <code>readonly</code>, integer, etc. If a variable existed unexported beforehand, running <code>export VAR=...</code> and restoring via <code>export VAR=old</code> leaves it **exported**, even though its value returned to original.

Therefore:

- To configure **one external command**, use prefix syntax <code>VAR=value command</code>.
- To run multiple commands in an isolated environment, use a **subshell**.
- If mutating the current shell is unavoidable, account for **variable attributes** and permitted scope; never assume restoring the string value restores all shell state.

### 7.3. Avoid `eval` for Restoring Arbitrary Variables

Printing variables into a command string and passing it to <code>eval</code> is dangerous. Any quote, command substitution, or shell metacharacter in the value can turn into unintended code execution. Never run <code>eval "$snapshot"</code> on untrusted data.

Keep original values in safe variables, use shell/tool APIs, or **isolate inside a subshell from the start**.

## 8. Bash: Restore `PATH` Properly Instead of "Deleting a Substring"

A common mistake:

~~~bash
export PATH="/some/tool/bin:$PATH"

# After finishing:
# Trying to "undo" PATH via string replacement or deleting a prefix.
~~~

Removing <code>/some/tool/bin:</code> via string replacement fails when:

- The original `PATH` **already contained** that entry.
- Paths contain symlinks, duplicate entries, or differing separators.
- Another tool also modified `PATH` in between.
- The user intentionally edited `PATH` while the environment was active.
- Linux and Windows `PATH` use different separators and shell syntax.

### 8.1. Restoring a `PATH` You Modified Yourself in Bash

~~~bash
original_path=$PATH

export PATH="/opt/example-toolchain/bin:$PATH"

# ... work ...

export PATH="$original_path"
unset original_path
~~~

This works only when you **exclusively own `PATH` edits in that interval**, no concurrent logic modifies `PATH`, and the initial `PATH` was valid. It still does not restore shell flags, aliases, or external configs.

In Bash, `PATH` affects executable lookup for **restoration commands too**. Never temporarily wipe `PATH` to a nonexistent directory and then try to run external utilities; rely on builtins or explicit paths when needed.

### 8.2. Preserve Order, Empty Entries, and Important Details

Unix `PATH` uses colons as separators. An empty entry in `PATH` can cause the shell to search the **current directory** in some contexts, creating security risk. Rebuilding `PATH` by "splitting into a list and rejoining" can silently alter empty entries, duplicates, and search order.

If your goal is strictly **restoring**, reassign the **exact snapshotted string** rather than normalizing on the fly. Conversely, if the original `PATH` was unsafe, restoring it does not make it safe—that is a separate security policy problem.

### 8.3. Command Hash Table Can Make Lookups Appear Unchanged

Bash maintains a **hash cache** of resolved executable paths in certain situations. Editing `PATH` normally interacts with Bash's cache invalidation, yet when debugging command resolution, inspect:

~~~bash
type -a python
command -v python
hash
~~~

If using <code>hash -r</code> to clear the cache, note that it too is a **shell state mutation**, not merely a `PATH` change. Run it only with clear reason and context; inside a subshell, the caller's hash table stays untouched.

## 9. Bash: Cwd and Directory Stack Also Need Undoing

Unlike `PATH`, current working directory is a **process attribute**, not merely an environment string.

~~~bash
starting_dir=$PWD
cd /tmp || exit 1

# ... work ...

cd -- "$starting_dir" || {
    printf 'Cannot restore original directory\n' >&2
    exit 1
}
unset starting_dir
~~~

The final <code>cd</code> can fail if the original directory was deleted, unmounted, or lost permissions. Never claim cwd was restored if <code>cd</code> exits non-zero.

### 9.1. Prefer `pushd`/`popd` Where Supported by the Shell

In Bash:

~~~bash
pushd /tmp >/dev/null || exit 1

# ... work ...

if ! popd >/dev/null; then
    printf 'Failed to restore directory stack\n' >&2
    exit 1
fi
~~~

<code>pushd/popd</code> manages a directory stack, yet the stack itself is **shell state**; if another command modifies the stack mid-task, <code>popd</code> can land you somewhere unexpected.

### 9.2. Why Not Simply Assign `PWD=old`?

~~~bash
# DO NOT substitute for cd:
# PWD=/original/path
~~~

In Bash, <code>PWD</code> reflects the shell's current directory, yet assigning a string to <code>PWD</code> **is not equivalent** to the OS syscall changing the process's cwd. To change working directories, use <code>cd</code> or an equivalent OS/runtime API.

### 9.3. Subshells Cannot Rescue Deleted Paths

~~~bash
(
    cd /tmp || exit 1
    # Do work in subshell.
)
~~~

The caller keeps its cwd, yet if the subshell deletes the very directory the caller sits in (or unmounts that filesystem), the filesystem state still breaks. Process isolation stops **cwd edits in the child from leaking to the parent**, not destructive external filesystem operations.

## 10. Bash: Shell Options, `umask`, Traps, and Aliases

Restoring environment variables is only part of session state. Other shell attributes directly govern subsequent commands:

| State | Modifying command | Restoration note |
| --- | --- | --- |
| <code>errexit</code> / <code>nounset</code> / <code>pipefail</code> | <code>set -e</code>, <code>set -u</code>, <code>set -o pipefail</code> | Alters error-handling control flow |
| Bash shell options | <code>shopt -s nullglob</code> | Alters glob expansion |
| <code>IFS</code> | <code>IFS=...</code> | Alters word splitting |
| Umask | <code>umask 077</code> | Affects default permissions of new files |
| Traps | <code>trap ... EXIT</code> | Overwriting prior handler breaks earlier cleanup |
| Aliases/functions | <code>alias</code>, <code>my_func()</code> | Alters command lookup |
| Positional parameters | <code>set -- ...</code> | Replaces <code>$1</code>, <code>$2</code> in calling scope |
| Directory stack | <code>pushd</code>, <code>popd</code> | Requires strict paired order |

### 10.1. `umask` Is Frequently Overlooked

~~~bash
original_umask=$(umask)
umask 077

# ... create temp files accessible only to owner ...

umask "$original_umask"
unset original_umask
~~~

On many Linux shells, <code>umask</code> prints a value that can be passed back to <code>umask</code>; verify on your target shell. Inside a subshell, changing `umask` leaves the parent process untouched and is usually simpler than manual restoration.

**Caution:** `umask` affects default permissions only **at file creation**, neither changing permissions on pre-existing files nor deleting files created in the meantime.

### 10.2. Sourcing a Script That Enables `set -e` Affects the Whole Session

~~~bash
# A sourced script might contain:
# set -e
# set -u
# shopt -s nullglob
~~~

After sourcing, subsequent terminal commands inherit altered error handling and globbing. Thus you should never assume a tool's "deactivate" restores options set by **another sourced script** it does not own.

To run commands under custom options, **put them inside a dedicated subshell**. When sourcing in the current shell is unavoidable, snapshot original option states and restore only what you changed, avoiding blanket enable/disable tricks that clobber intentional user settings.

### 10.3. Traps Are Shell State, Not Independent Resources

~~~bash
trap 'printf "cleanup A\n"' EXIT
trap 'printf "cleanup B\n"' EXIT
~~~

In a standard shell, the second command **replaces the previous `EXIT` handler** rather than stacking two cleanup callbacks. If an activation script set a trap and another script overwrites it, the first cleanup never executes.

To avoid colliding with an interactive shell's traps, place cleanup inside a **dedicated script process or subshell you own**, rather than installing global traps on the user's session.

## 11. Bash: Cleanup on Success, Failure, and Signals

Inside a **dedicated script process**, <code>trap</code> helps run cleanup across exit paths. Still, traps are neither "undo everything" nor guaranteed on every termination path.

### 11.1. `EXIT` Trap Pattern in Scripts

~~~bash
#!/usr/bin/env bash

temporary_dir=$(mktemp -d) || exit 1

cleanup() {
    local original_status=$?

    # Capture status before any cleanup command runs.
    # Remove only files created by this script.
    if [[ -f $temporary_dir/result.txt ]]; then
        rm -f -- "$temporary_dir/result.txt" ||
            printf 'Warning: cannot remove result file\n' >&2
    fi

    rmdir -- "$temporary_dir" 2>/dev/null ||
        printf 'Warning: temp directory still exists\n' >&2

    # Without an explicit exit here, a Bash EXIT trap normally
    # preserves the original exit status per shell rules.
    return 0
}

trap cleanup EXIT

printf 'example result\n' > "$temporary_dir/result.txt"
printf 'Work finished\n'
~~~

**Key points:**

- <code>mktemp -d</code> creates an isolated temp path instead of a collision-prone fixed name.
- <code>cleanup</code> deletes only files it **knows it created**, never running <code>rm -rf</code> on a path derived from unvalidated input.
- <code>original_status=$?</code> must appear before cleanup commands if you need to inspect or preserve the task's original exit status.
- <code>EXIT</code> traps run on normal exit paths, yet are **not guaranteed** on <code>SIGKILL</code>, power loss, or forced process termination.
- If cleanup fails, policy should dictate whether to warn or surface a new error—never silently mask business failures.

In production scripts, guard the real exit status carefully in case cleanup calls <code>exit</code> or helpers alter status. Never assume every handler automatically "preserves the exit code."

### 11.2. Protecting Exit Status with an Isolated Wrapper

An even simpler approach than traps for **caller state** is running the task in a subshell function and capturing its exit code immediately:

~~~bash
run_isolated() (
    export LESSON_MODE=build
    cd /tmp || return 2

    /usr/bin/true
    task_rc=$?

    # Cleanup runs inside the subshell without mutating the caller shell.
    # Returning the final status is the wrapper's responsibility.
    return "$task_rc"
)

if run_isolated; then
    printf 'Task succeeded\n'
else
    rc=$?
    printf 'Task failed: %s\n' "$rc" >&2
fi
~~~

When a wrapper uses traps or signal handling, define exit-status and signal behavior explicitly per the tool's API. Never mask cleanup errors with <code>|| true</code> unless that is an explicit, documented policy.

### 11.3. `RETURN` Traps Are Not a Default Fix for the Current Shell

Bash provides traps on <code>RETURN</code>, <code>ERR</code>, and <code>DEBUG</code> along with handler inheritance via shell options. Those mechanisms interact subtly across nested functions and sourced scripts, risking accidental overrides or unexpected side effects.

To contain side effects, **a subshell plus cleanup in an isolated script process** is far more testable than installing a `RETURN` trap in a user's interactive terminal.

### 11.4. Signal Handling Cannot Restore All State

You can handle <code>INT</code>/<code>TERM</code> per policy to stop children and clean up resources. However:

- `SIGKILL` cannot be caught or deferred for cleanup.
- Detached child processes or daemons can outlive the script.
- Written files and modified external services do not roll back automatically.
- Traps may not execute at the exact instant expected while the shell waits on a foreground child.

Never promise "try/finally/trap always runs" across all termination modes. For critical resources, add timeouts, ownership markers, leases, and independent orphan reconciliation.

## 12. Bash: A Self-Contained Workflow with Isolation and Cleanup

Suppose a build step needs <code>LESSON_BUILD_MODE</code>, a temporary toolchain folder on `PATH`, runs inside a project directory, and creates a temporary file. Wrapping it in a **subshell** keeps the caller shell's `PATH`/cwd untouched whether the job passes or fails:

~~~bash
#!/usr/bin/env bash

run_build_example() (
    # Run in a subshell so caller PATH/cwd are unaffected.
    local temp_dir
    temp_dir=$(mktemp -d) || return 2

    cleanup() {
        # Script creates only this output, so clean it explicitly.
        if [[ -f $temp_dir/status.txt ]]; then
            rm -f -- "$temp_dir/status.txt" ||
                printf 'Could not remove status.txt\n' >&2
        fi
        rmdir -- "$temp_dir" 2>/dev/null ||
            printf 'Temporary directory remains\n' >&2
    }

    trap cleanup EXIT
    umask 077

    export LESSON_BUILD_MODE=check
    export PATH="/usr/bin:/bin:$PATH"

    cd "$temp_dir" || return 2

    # Replace with organization-controlled checks as needed.
    printf 'PASS\n' > status.txt
    grep -qx 'PASS' status.txt
)

run_build_example
rc=$?

if (( rc == 0 )); then
    printf 'Demo check passed\n'
else
    printf 'Demo check failed: %s\n' "$rc" >&2
fi

exit "$rc"
~~~

Key details in this pattern:

1. <code>run_build_example</code> uses a <code>( ... )</code> body, keeping `PATH`, cwd, and `umask` edits inside the subshell.
2. The temp directory comes from <code>mktemp -d</code>. If another process leaves unexpected files inside, <code>rmdir</code> refuses to delete a non-empty directory—signaling a cleanup issue to investigate instead of blind recursive deletion.
3. <code>trap cleanup EXIT</code> belongs to the function's subshell; it sets no `EXIT` trap in the calling shell.
4. <code>grep</code> provides the function's exit status. In Bash, a function body's exit status is the last command's status (or explicit `return`) unless altered afterward.
5. The caller captures <code>rc</code> immediately and propagates it externally for CI.
6. Real workflows using tools from `PATH` still require version/source verification; this example is for learning.

**Safety note:** this example assumes `mktemp`, `rm`, `rmdir`, and `grep` exist in a POSIX-like environment. For cross-platform CI, pin runtimes and test compatibility rather than copying Bash snippets to Windows CMD.

## 13. PowerShell: Scoped Variables Differ from Process Environment

PowerShell treats **ordinary variables** and **environment variables** differently.

~~~powershell
$LessonCounter = 1
$env:LESSON_MODE = 'one'
~~~

- <code>$LessonCounter</code> is a PowerShell variable in the current session state/scope.
- <code>$env:LESSON_MODE</code> accesses the **PowerShell process's** environment.
- When a PowerShell function returns, its local variables go out of scope; however, modifying <code>$env:LESSON_MODE</code> inside a function **does not automatically revert** when the function exits.

### 13.1. A Function Can Leave Environment Variables Altered After Returning

~~~powershell
function Enable-LessonMode {
    $env:LESSON_MODE = 'active'
}

Enable-LessonMode
Write-Output $env:LESSON_MODE
Remove-Item Env:LESSON_MODE -ErrorAction SilentlyContinue
~~~

Output before deletion is <code>active</code>. **Function scope is not environment isolation.**

### 13.2. PowerShell Scoping Works for Ordinary Variables

~~~powershell
$LessonState = 'caller'

& {
    $LessonState = 'child'
    Write-Output "Inside: $LessonState"
}

Write-Output "After: $LessonState"
~~~

Invoking a script block via <code>&</code> creates a child scope, so assigning ordinary variables inside **shadows** the caller's variable. Note that if a reference-type object is passed in, mutating its properties still affects the caller's object; scopes do not deep-copy objects.

### 13.3. Dot-Sourcing a PowerShell Script Mutates the Caller Scope

~~~powershell
# Illustration only: dot-sourcing runs code in the current scope.
# . ./setup.ps1
~~~

In PowerShell, dot-sourcing executes the script directly in the current scope. Never dot-source untrusted files just to "load `PATH`," because they can define functions, aliases, preference variables, or run arbitrary code.

### 13.4. Spawn a Separate `pwsh` Process for Environment Isolation

~~~powershell
# Run only if pwsh is installed:
pwsh -NoProfile -Command '$env:LESSON_MODE = "child"; $env:LESSON_MODE'
~~~

A new PowerShell process gets its own environment, inheriting from the parent at launch while preventing child assignments from flowing back to the parent.

If only Windows PowerShell 5.1 is installed, the executable is typically <code>powershell.exe</code>. <code>-NoProfile</code> skips profile scripts that might alter settings, though it does not clear environment inherited from the launcher.

## 14. PowerShell: `try/finally` to Restore Process Environment

When a PowerShell script **running inside the current process** must temporarily alter the environment, save the original state and restore inside <code>finally</code>.

### 14.1. Preserving Both Existence and Value

~~~powershell
$name = 'LESSON_TEMP_MODE'

$before = [Environment]::GetEnvironmentVariables('Process')
$hadOriginal = $before.Contains($name)
$previousValue = if ($hadOriginal) { [string]$before[$name] } else { $null }

try {
    [Environment]::SetEnvironmentVariable($name, 'temporary', 'Process')

    Write-Output "Inside has value: $([Environment]::GetEnvironmentVariable($name, 'Process'))"

    # ... work that requires the temporary environment ...
}
finally {
    if ($hadOriginal) {
        [Environment]::SetEnvironmentVariable($name, $previousValue, 'Process')
    }
    else {
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
}
~~~

Because <code>finally</code> runs when leaving the `try` block along supported execution paths, it also executes during normal unwinding after a terminating error.

**Limitations:** <code>finally</code> cannot run if the OS forcibly kills the process, power fails, or the runtime crashes fatally. Moreover, in multi-threaded/multi-runspace processes, environment variables are **shared process state**, so concurrent tasks can observe the temporary value between <code>try</code> and <code>finally</code>.

### 14.2. Unset vs. Empty Can Differ Across PowerShell Versions

Across PowerShell versions and OSes, assigning an empty string to an environment variable behaves differently: some runtimes keep the variable as <code>''</code>, while others delete it. If an application strictly distinguishes **absent** from **present-empty**, test the exact target version and API.

The snippet above checks existence via the process environment dictionary, yet you cannot guarantee **every** PowerShell/.NET version preserves empty-vs-unset 100% identically if the underlying API collapses them.

### 14.3. `PATH` Edits Also Mutate Process Environment

~~~powershell
$originalPath = $env:PATH

try {
    $trustedToolDir = 'C:\Tools\Verified'

    if (-not (Test-Path -LiteralPath $trustedToolDir -PathType Container)) {
        throw "Tool directory not found: $trustedToolDir"
    }

    $env:PATH = "$trustedToolDir;$originalPath"

    # Invoke executable whose path and version have been verified.
}
finally {
    $env:PATH = $originalPath
}
~~~

This example targets **Windows**, using semicolon as the `PATH` separator. Unix uses colon; never copy Windows `PATH` concatenation into PowerShell on Linux.

<code>Test-Path</code> checks only directory existence, **not trustworthiness**. For critical tools, verify ownership, permissions, and provenance per your workflow.

### 14.4. Never Change `User`/`Machine` Environment Just to Run One Task

~~~powershell
# Do not use as temporary setup:
# [Environment]::SetEnvironmentVariable('PATH', $something, 'User')
# [Environment]::SetEnvironmentVariable('PATH', $something, 'Machine')
~~~

On Windows, <code>User</code> and <code>Machine</code> targets write **persistent** OS environment settings, not just the current process. Modifying them affects many future applications and does not update already-running processes.

For single-task configuration, use <code>Process</code> scope, command arguments, or a **separate child process with a custom environment** instead of modifying `User`/`Machine` settings.

## 15. PowerShell: Location, Preferences, Aliases/Modules, and Session State

In PowerShell, <code>$env:PATH</code> is far from the whole session state. These states can also change:

| State | Example operation | How to scope or restore |
| --- | --- | --- |
| PowerShell location | <code>Set-Location</code> | <code>Push-Location</code>/<code>Pop-Location</code> or snapshot |
| Preferences | <code>$ErrorActionPreference</code>, <code>$VerbosePreference</code> | Child scope or save/restore |
| Aliases | <code>Set-Alias</code> | Avoid overwriting existing names; check definitions |
| Functions | <code>function Name { ... }</code> | Define in appropriate scope; never overwrite global |
| Imported modules | <code>Import-Module</code> | Distinguish session module state from process env |
| PS drives | <code>New-PSDrive</code> | Clean up task-created drives |
| Output formatting | <code>Format-Table</code>, stream settings | Never treat display formatting as data source |
| Background jobs | <code>Start-Job</code>, <code>Start-ThreadJob</code> | Wait/receive/remove/stop the exact job |

### 15.1. Using `Push-Location`/`Pop-Location` Inside `try/finally`

~~~powershell
$locationPushed = $false

try {
    Push-Location -LiteralPath ([IO.Path]::GetTempPath()) -ErrorAction Stop
    $locationPushed = $true

    Write-Output "Inside: $(Get-Location)"

    # ... work requiring this location ...
}
finally {
    if ($locationPushed) {
        Pop-Location
    }
}
~~~

Only call <code>Pop-Location</code> if <code>Push-Location</code> succeeded. If another command manipulates the location stack mid-task, <code>Pop-Location</code> may return to the wrong place; enforce clear stack ownership.

PowerShell supports multiple providers (filesystem, registry, variables...), so <code>Set-Location</code> is not always identical to a native OS process cwd (`cd`). When passing working directories to native executables, verify the real filesystem path inside the target process.

### 15.2. Preferences Are Not Environment Variables

~~~powershell
$ErrorActionPreference = 'Stop'
$VerbosePreference = 'Continue'
~~~

These affect PowerShell engine behavior per scope/session. Native executables generally **do not read them** as environment variables, though PowerShell wrappers invoking native commands can be affected by PowerShell error handling.

When a function needs specific settings, scope the preference inside that function/script block or use per-cmdlet parameters like <code>-ErrorAction Stop</code>. Never blindly alter <code>$global:ErrorActionPreference</code> and leave it behind.

### 15.3. Module Imports Do Not Always Roll Back via `Remove-Module`

A module can run initialization code, start processes, mutate environment variables, register event handlers, or alter external state. <code>Remove-Module</code> unloads the module from session state, yet **does not automatically undo all side effects**.

For complex toolchains, running in a separate PowerShell process that exits afterward—plus cleaning up any external resources created—is cleaner. Before modifying an existing interactive session loaded with modules, carefully audit scope before calling `Remove-Module`.

### 15.4. Do Not Confuse PowerShell Scoping with Process Isolation

~~~powershell
& {
    $LocalCounter = 3
    $env:LESSON_MODE = 'from-scriptblock'
}

Write-Output $env:LESSON_MODE
Remove-Item Env:LESSON_MODE -ErrorAction SilentlyContinue
~~~

A script block invoked in a child scope keeps <code>$LocalCounter</code> local, yet modifying <code>$env:LESSON_MODE</code> still mutates the **PowerShell process's environment**.

To isolate environment variables too, launch a separate process or use a launcher with an explicit environment contract rather than relying on a child PowerShell script-block scope.

## 16. PowerShell Jobs, Runspaces, and Concurrency Risks

### 16.1. `Start-Job` Typically Spawns a Separate Process

~~~powershell
$env:LESSON_JOB_INPUT = 'caller-value'

$job = Start-Job -ScriptBlock {
    [pscustomobject]@{
        WorkerPid = $PID
        Value = $env:LESSON_JOB_INPUT
    }
}

Wait-Job $job | Out-Null
Receive-Job $job
Remove-Job $job
Remove-Item Env:LESSON_JOB_INPUT -ErrorAction SilentlyContinue
~~~

<code>Start-Job</code> typically executes out-of-process. The worker can inherit the caller's environment at launch, yet edits inside the worker never propagate back to the parent. Nor do caller PowerShell variables/functions appear automatically as a child scope.

Pass inputs explicitly via <code>-ArgumentList</code> or <code>$using:</code> where supported. Inspect job state, errors, and output; <code>Remove-Job</code> cleans up only the job record, not files or subprocesses created by the worker.

### 16.2. `ThreadJob` Typically Shares the Same Process

<code>Start-ThreadJob</code> and parallel runspaces run as **separate runspaces inside the same OS process**. Each gets its own PowerShell session state, yet the OS `Process` environment is **shared across the entire process**.

If Thread A sets <code>$env:MODE=A</code>, Thread B sets <code>$env:MODE=B</code>, and Thread A restores <code>MODE=original</code>, Thread B observes inconsistent or overwritten values.

Never treat this pattern as "thread-local environment":

~~~powershell
# UNSAFE if run concurrently in the same process:
# $old = $env:MODE
# try { $env:MODE = 'A'; Invoke-Work }
# finally { $env:MODE = $old }
~~~

<code>try/finally</code> provides zero isolation between concurrent threads; it describes only cleanup along **one** execution flow.

### 16.3. Designing Safely for Concurrency

When workers need **different configurations**:

- Pass explicit parameters or immutable configuration objects whenever APIs permit.
- Launch **separate processes** with dedicated environments per worker.
- Avoid using a mutable Process environment variable as a channel between runspaces.
- For shared resources, use explicit locking/ownership and never mutate process-wide settings while other workers run.

Note also that spawning any child process while the parent temporarily altered its environment causes that child to inherit the temporary value—creating **race conditions between process-level temporary env edits and child creation**.

### 16.4. `-NoProfile` Does Not Mean `-NoEnvironment`

~~~powershell
# Run only when pwsh is available:
pwsh -NoProfile -Command '$PSVersionTable.PSVersion'
~~~

<code>-NoProfile</code> skips PowerShell profile scripts at startup, yet the process still inherits environment variables from its launcher. For a strictly curated environment, use a launcher/API that sets an explicit environment block and test on your target version/platform.

## 17. CMD Batch: `setlocal`/`endlocal` Covers Most Temporary Variables

In Windows CMD, the foundational mechanism for scoping environment edits inside a batch file is **<code>setlocal</code> and <code>endlocal</code>**.

~~~bat
@echo off
set "LESSON_MODE=outer"

setlocal EnableExtensions DisableDelayedExpansion
set "LESSON_MODE=inner"
set "PATH=C:\Tools\Demo;%PATH%"

echo Inside=%LESSON_MODE%
endlocal

echo Outside=%LESSON_MODE%
~~~

When executed in the current CMD process, `setlocal` snapshots the batch environment and `endlocal` restores it. Output for the demo variable is typically <code>Inside=inner</code>, <code>Outside=outer</code>.

**Note:** <code>PATH=C:\Tools\Demo;%PATH%</code> is illustrative only and does not verify the path exists or is safe. Never put a directory writable by untrusted users at the front of `PATH` for elevated tools.

### 17.1. `setlocal`/`endlocal` Does Not Restore the Current Directory

Common mistake:

~~~bat
@echo off
setlocal
cd /d "%TEMP%"
endlocal

rem Do NOT assume cwd returned to its previous location.
~~~

<code>setlocal/endlocal</code> scopes **environment variables and command-processor extensions**, yet **does not automatically push/pop the current working directory**. When restoring cwd after <code>cd</code>, pair <code>pushd</code>/<code>popd</code> or save/restore cwd explicitly.

### 17.2. Pairing `pushd`/`popd` in CMD

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

pushd "%TEMP%" || (
    echo Cannot enter temporary directory 1>&2
    endlocal
    exit /b 2
)

rem Do work here.

popd
endlocal
~~~

<code>pushd</code> pushes the current directory onto the directory stack, and <code>popd</code> restores it if successful and the stack was not altered unexpectedly. With command extensions enabled, <code>pushd</code> on a UNC path maps a temporary drive letter on Windows and <code>popd</code> cleans up that mapping per CMD rules.

If <code>pushd</code> or <code>popd</code> fails, report an error instead of claiming the stack was restored. Never assume <code>%TEMP%</code> always exists and is writable under every service account.

### 17.3. Delayed Expansion Is Also Managed by `setlocal`

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "count=0"

for /L %%I in (1,1,3) do (
    set /a count+=1 >nul
    echo Round %%I: !count!
)

endlocal
~~~

After <code>endlocal</code>, delayed expansion options revert to their prior state. That matters because subsequent batch code handling data containing <code>!</code> can get mangled if delayed expansion remains unexpectedly enabled.

### 17.4. Passing Variables Past `endlocal`

Sometimes an inner scope computes a value needed by the caller. A trick like <code>endlocal & set "RESULT=%RESULT%"</code> is sometimes used to export a **simple, controlled** value across the boundary because percent expansion occurs before <code>endlocal</code> on the same command line.

Never use that trick on arbitrary text containing quotes, metacharacters, percent signs, or control characters: it creates parser fragility and command-injection risk. To pass structured data cleanly, use output files, pipes, or a runtime with proper data APIs.

## 18. CMD: Preserving Exit Codes While Restoring the Session

A practical trap: commands like <code>setlocal</code>, <code>popd</code>, <code>echo</code>, and cleanup steps can overwrite <code>ERRORLEVEL</code>. Returning the final cleanup command's status hides the primary task's failure from CI.

### 18.1. Sample Batch Script Preserving Exit Status Intentionally

~~~bat
@echo off
setlocal EnableExtensions DisableDelayedExpansion

pushd "%TEMP%" || (
    echo Cannot enter work directory 1>&2
    endlocal
    exit /b 2
)

set "LESSON_MODE=temporary"

rem Command simulating a task failing with exit code 7:
cmd.exe /d /c exit /b 7

rem Capture immediately before popd/endlocal:
set "task_rc=%ERRORLEVEL%"

popd

rem Percent expansion on the same line preserves task_rc across endlocal:
endlocal & exit /b %task_rc%
~~~

This sample intentionally **returns exit status 7** from the simulated task. <code>popd</code> restores cwd and <code>endlocal</code> restores the batch environment. <code>task_rc</code> is expanded into a number before <code>endlocal</code> discards local variables, forwarding it cleanly to <code>exit /b</code>.

Use this pattern strictly for **script-controlled numeric status codes**, never for arbitrary untrusted text across <code>endlocal & ...</code>.

### 18.2. Avoid Capturing `%ERRORLEVEL%` Too Early Inside a Block

~~~bat
@echo off
setlocal EnableDelayedExpansion

(
    cmd.exe /d /c exit /b 7
    set "task_rc=!ERRORLEVEL!"
    echo Task exit code: !task_rc!
)

endlocal
~~~

Inside a compound <code>( ... )</code> block, <code>%ERRORLEVEL%</code> is percent-expanded **before the failing command runs**. When reading updated status inside the same block, use delayed expansion <code>!ERRORLEVEL!</code> when enabled. Never create a custom variable literally named <code>ERRORLEVEL</code>, as it conflicts with CMD's dynamic `ERRORLEVEL` pseudo-variable.

### 18.3. `endlocal` Does Not Delete Created Files

A batch script can create files, edit the Registry, or spawn processes. <code>endlocal</code> restores only the command processor's environment; it **never undoes** file changes, running child processes, or persistent Windows `User`/`Machine` edits. Those require separate cleanup and management controls.

## 19. Tool Environments: Activation, Deactivation, and Their Limits

Many tool environments "activate" by altering `PATH` and adding variables in the current shell. Yet each tool defines its own contract; there is no single universal `deactivate` command.

| Tool category | Typical modifications | How ending works (verify per tool) |
| --- | --- | --- |
| Python <code>venv</code> | `PATH`, <code>VIRTUAL_ENV</code>, prompt/`deactivate` function | <code>deactivate</code> in the activated shell |
| Conda | `PATH`, <code>CONDA_*</code>, shell hooks | <code>conda deactivate</code>, following stack rules |
| <code>direnv</code> | Exported vars per directory/project | Hook adjusts on leaving directory per policy/trust |
| Node version managers | `PATH`, shell version state, hooks | `use`/`default` commands; state depends on manager |
| Java/SDK managers | `PATH`, <code>JAVA_HOME</code>, shell functions | SDK switch/restore commands per manager |
| Compiler toolchains | `PATH`, `INCLUDE`/`LIB`, related vars | Run in dedicated shell or official undo script |
| Cloud/container CLIs | Env endpoints, contexts, credentials | May require restoring CLI context/profile files too |
| Interactive tool shells | Aliases, prompt, cwd, functions | Exiting the dedicated shell gives clear isolation |

### 19.1. Python `venv`: `deactivate` Applies Only to the Activated Shell

~~~bash
# Only when a venv exists in a trusted directory:
# source .venv/bin/activate
# python -c 'import sys; print(sys.executable)'
# deactivate
~~~

Activation normally edits `PATH`, sets `VIRTUAL_ENV`, adjusts the prompt, and defines `deactivate`. Yet any other edits you performed while the venv was active **are not guaranteed to roll back**.

When you simply need to run the venv's Python, calling <code>.venv/bin/python</code> directly avoids mutating the active shell altogether.

### 19.2. Conda: Understand Stacking

A session can stack multiple Conda environments, so <code>conda deactivate</code> may step back to the previous environment or `base` depending on stack and config. Never assume one `deactivate` returns to the **pre-activation baseline**.

In projects using Conda, track activation depth, loaded shell hooks, and `PATH`/env after each step; never manually `unset` `CONDA_*` variables as a generic "cleanup."

### 19.3. `direnv`: Directory Changes and Session Hooks

<code>direnv</code> relies on shell hooks and an authorized per-directory config to apply/remove variables upon entering and leaving a project. Behavior depends on shell integration, allow status, and the current session.

Running <code>cd</code> inside a subshell does not trigger the **calling shell's** prompt hook as you might expect. Nor does leaving the directory undo arbitrary side effects executed from <code>.envrc</code>; external files or processes must be cleaned up explicitly.

### 19.4. Version Managers and Auto-Switching Hooks

Some managers use hooks to switch versions on `cd` or shell startup. Disabling hooks or opening a new shell with a different profile changes tool selection even if `PATH` looks similar at first glance.

To reduce session coupling, pin runtime versions in build configs/lockfiles and test in fresh shells per project policy. Never edit machine-wide profiles just because a version manager selected the wrong version in your current terminal.

## 20. Persistent Config Never Auto-Rolls Back on Process Exit

There is a massive gap between **temporary `Process` environment edits** and **writing persistent configuration**.

| Change | Typical scope | Auto-reverted on process exit? |
| --- | --- | --- |
| Bash <code>export PATH=...</code> in subshell | Subshell and children | Parent remains untouched |
| PowerShell <code>$env:PATH=...</code> in child `pwsh` | Child process and descendants | Parent remains untouched |
| CMD <code>set PATH=...</code> inside <code>setlocal</code> | Local batch environment | Restorable by <code>endlocal</code> |
| Editing shell profile <code>~/.bashrc</code> | User config file | **No** |
| Editing Windows User/Machine env | Persistent OS config | **No** |
| <code>git config --global ...</code> | User config file | **No** |
| <code>npm config set ...</code> persistent | npm config | **No** |
| <code>pip config set ...</code> config file | pip config | **No** |
| Creating shortcuts/symlinks or installing packages | Filesystem | **No** |
| Creating services/containers | Out-of-shell resources | **No** |

### 20.1. Changing Config Files Requires a Different Mechanism

Suppose a task edits a line in a tool's config file. Snapshotting initial shell environment variables **cannot revert an edited config file**.

A safe workflow typically includes:

1. Identifying the exact file, owner, permissions, and config version to edit.
2. Reading and validating current config via the tool's official API.
3. Keeping a backup/transaction or tool-supported rollback plan.
4. Writing the edit at the narrowest scope.
5. Testing application behavior.
6. Restoring or committing per policy without clobbering concurrent edits.
7. Reporting errors if rollback fails, rather than printing a vague "done."

This is **configuration change management**, not an environment-variable reset trick.

### 20.2. Windows User/Machine `PATH` Differs from Process `PATH`

In Windows PowerShell, `GetEnvironmentVariable` / `SetEnvironmentVariable` with target `User` or `Machine` affect persistent configuration. Already-open processes do not automatically pick up those edits, and Registry/config edits are separate from `$env:PATH` in the current process.

Thus, when a build step needs a custom `PATH`, **never edit `User`/`Machine` `PATH`**. Use a launcher-scoped or process-scoped environment instead.

### 20.3. Git and Tool Configs Are Not Environment Variables

<code>git config --global</code> writes to the user's Git config file per Git rules, not an environment variable you can undo with <code>unset</code>. Similarly, package manager config commands write to system/user/project files with their own precedence.

Never expect a tool's "deactivate" to undo config commands executed while the environment was active.

## 21. Child Processes, IDEs, Terminals, and Unfinished Jobs

Even after restoring your terminal's environment, an **already-spawned child process** can still retain the temporary configuration.

### 21.1. Parent Restoring Env After Child Launch Does Not Update the Child

~~~text
T0 Caller PATH=original
T1 Caller temporarily sets PATH=tool-A
T2 Caller spawns long-running child B; B receives PATH=tool-A
T3 Caller restores PATH=original
T4 Child B can still retain PATH=tool-A
~~~

Environment is typically copied to a child **at spawn time**; afterward each process owns its environment independently. Never assume restoring the caller's `PATH` updates already-running daemons, IDEs, or background jobs.

### 21.2. Different Terminal Tabs Are Usually Separate Processes

Two tabs in a terminal app normally run independent shell processes. Activating a tool in Tab A does not change `PATH` in Tab B just because both tabs live in one window.

Conversely, an IDE or launcher may spawn integrated terminals inheriting the IDE process's environment. After persistent OS config updates, terminals spawned from an **unrefreshed launcher** still see the stale snapshot.

Always trace the **process tree** and spawn timing instead of guessing from window/tab UI.

### 21.3. Background Jobs and Services Have Separate Lifecycles

A tool may start:

- A compiler daemon or language server.
- A local dev web server.
- A database proxy or cloud tunnel.
- A background queue worker.
- A container or un-waited child process.

Ending shell activation does not stop those processes. Track **exact PIDs, handles, or resource IDs created by the task**, use official lifecycle APIs, and verify ownership before stopping them. Never run blanket <code>kill -9</code> or <code>Stop-Process -Name</code> that might terminate someone else's processes.

### 21.4. Session Shells vs. Dedicated Automation Shells

A CI runner should ideally launch each step in a process with a clean, explicitly defined environment. If all steps share **one** long-lived shell, a tool activated in one step leaks state into the next.

Better practices:

- Give each task its own process/environment whenever possible.
- Use absolute executable paths or pinned tool versions.
- Exchange outputs via structured artifacts, stdout, or exit codes under clear contracts.
- Clean up per-step resources by ownership and timeouts.
- Test consecutive task runs specifically to catch state leakage.

## 22. Security Considerations During Session Restoration

Flawed cleanup routines can leak secrets, enable `PATH` hijacking, or delete unrelated data.

### 22.1. Never Log Raw Secret Values

~~~bash
# Discouraged:
# env > debug-environment.txt
# set -x
# export API_TOKEN=...
~~~

- <code>env</code> can contain credentials.
- <code>set -x</code> prints expanded variable values and arguments.
- Dumping all variables, aliases, or traps into artifacts exposes internal paths and secrets.
- Deleting a secret variable from the environment **does not guarantee** erasing copies already lingering in memory, logs, CLI args, or child processes.

When diagnosing, print **allowed variable names** and "set/unset" status rather than sensitive values. Use automation secret stores for credentials.

### 22.2. A Restored `PATH` Is Not Automatically a Safe `PATH`

If the original `PATH` contained a directory writable by other users, restoring it returns the session to prior state without **hardening** it. Likewise, an installer prepending an arbitrary directory can shadow trusted executables.

When invoking critical tools:

- Verify resolved executables via <code>command -v</code>, <code>Get-Command</code>, or equivalent APIs.
- Use absolute paths and verify provenance/versions where feasible.
- Never place untrusted writable directories ahead of system folders in privileged toolchains.
- Limit `PATH` edits to the smallest scope rather than editing machine-wide config for one task.

### 22.3. Cleanup Must Verify Resource Ownership

Avoid patterns like:

~~~bash
# Extremely dangerous if temp_dir is empty/wrong or points to someone else's path:
# rm -rf "$temp_dir"
~~~

No recursive-delete command knows by itself which resources belong to your task. For scripts using temp dirs:

1. Create them via trusted APIs such as <code>mktemp -d</code>.
2. Never pass a shared parent directory like <code>/tmp</code> to recursive deletion.
3. Track exact returned paths and created filenames.
4. Delete only task-owned resources after validating paths and permissions.
5. If unexpected files appear, fail/warn and leave them for inspection instead of wiping blindly.

On Windows, apply the same discipline to <code>Remove-Item -Recurse</code>: resolve paths, guard roots, and avoid unverified wildcards.

### 22.4. Restoration Can Clobber Intentional Concurrent Changes

If two tasks inside the **same process** mutate an environment variable or global config—Task A saves old value, Task B updates to a new value, then Task A "restores"—A **overwrites B's legitimate update**.

Snapshot/restore is not a lock-protected, conflict-detecting transaction. Enforce ownership, serialization, or process isolation so "restoration" does not cause lost updates.

### 22.5. Never Trust Unreviewed Activation Scripts

A script executed via <code>source</code> can run arbitrary commands and alter your shell state. Review sources and use official toolchain activation mechanisms. Never <code>source</code> a URL or untrusted user-supplied file just to "set up the environment."

## 23. Diagnostic Table: After a Task Finishes, What Was Not Restored?

| Symptom | Common cause | Check / fix |
| --- | --- | --- |
| Next command picks wrong Python | `PATH`, hash cache, or activation unrestored | Inspect command lookup and `PATH` scope |
| `APP_MODE` variable still set | Script was `source`d or omitted cleanup | Check variable state; use a subshell |
| Variable turned from unset to empty | Saved value only, not existence | Snapshot both presence and value |
| Bash variable empty yet still exported | Restored value only, forgot attributes | Use a subshell or track attributes |
| `deactivate` command missing | Not activated in this shell, or another tool | Check the exact tool's mechanism |
| Conda `deactivate` enters different env | Stacked activations | Check activation stack depth |
| Left directory yet env unchanged | `direnv` hook did not run, or different shell | Inspect shell integration |
| Cwd did not return after `cd` | Restored `PATH` only, forgot cwd | Use subshell or paired Push/Pop stack |
| PowerShell function ends yet `$env:` stayed changed | Function scope does not isolate Process env | Use `try/finally` or a child process |
| PowerShell `Pop-Location` lands in wrong place | Directory stack mutated by another command | Manage stack ownership or explicit snapshot |
| `ThreadJob` reads another worker's env var | Shared process environment | Avoid mutable process env; isolate processes |
| CMD `endlocal` finished yet cwd stayed in temp | `endlocal` does not restore cwd | Pair `pushd`/`popd` |
| Batch returns 0 despite task failure | Cleanup overwrote `ERRORLEVEL` | Capture status and propagate via `exit /b` |
| `set -e` still active in Bash | Sourced script changed shell options | Use a subshell; unsetting env is not enough |
| `umask` stuck at `077` | `umask` changed in calling shell | Use a subshell or save/restore `umask` |
| Old `EXIT` trap cleanup stopped running | New trap overwrote prior handler | Never install global traps you don't own |
| Temp directory left behind | Cleanup failed or process killed | Inspect path/errors; add orphan cleanup policy |
| Service still uses old config | Spawned before parent restore/reload | Follow official lifecycle/restart policy |
| Git config stayed modified | Wrote persistent config file | Roll back config; `unset` env does nothing |
| `HOME` changed in fresh terminal | Shell profile or launcher config | Trace startup files / OS config |
| `PATH` looks right yet wrong executable runs | Alias/function, symlink, hash, version manager | Inspect resolution and provenance |
| Tool fails only in CI | Clean runner lacks personal profile/activation | Declare toolchain + env in job config |
| `Permission denied` on files | Owner/ACL/`umask`/file state differs from env | Inspect identity and file permissions |
| Cleanup killed wrong job | Ambiguous PID/name without ownership check | Track explicit handle/process ID |
| Logs contain secret after cleanup | Secret was logged earlier | Minimize logging, rotate, handle incident |
| Server still running after terminal closes | Detached background process | Manage resource lifecycle explicitly |
| Restoring `PATH` erased another worker's edit | Two tasks shared mutable process env | Process isolation, locking, conflict policy |

### 23.1. Ten Diagnostic Questions in Order

1. Did I modify **process environment**, shell variables, cwd, tool config, or persistent config files?
2. Was the setup script **sourced** or run as a separate process?
3. Does the state needing restoration belong to the **calling shell**, a child process, or a runner service?
4. Did I snapshot **before changing**, including unset/empty distinction and key attributes?
5. Could I have used a **subshell/child process** to avoid mutating the caller at all?
6. Were `deactivate`/`popd`/`endlocal`/`finally` executed on all relevant exit paths?
7. Did any cleanup step **clobber the primary exit status**?
8. Are there lingering **task-owned** files, processes, or services needing explicit cleanup?
9. Did concurrency or another process invalidate the snapshot before restoration?
10. Did I test both **happy path and failure path** in a fresh shell/job without harming real configs?

Never treat "the session printed no errors" as proof configuration was restored. Verify the exact attributes specified in your contract before and after running.

## 24. Hands-On Experiments Requiring No Administrative Privileges

Run these exercises only inside a **dedicated test shell**. None require altering the Registry, profiles, package managers, `User`/`Machine` `PATH`, or real services. `LESSON_*` variable names minimize collisions; if already defined, save/restore them or open a fresh session.

### 24.1. Experiment A — Subshell Isolates Variables and Cwd in Bash

~~~bash
printf 'Before dir: %s\n' "$PWD"
printf 'Before flag: %s\n' "${LESSON_FLAG-unset}"

(
    export LESSON_FLAG='inside'
    cd /tmp || exit 1

    printf 'Inside dir: %s\n' "$PWD"
    printf 'Inside flag: %s\n' "$LESSON_FLAG"
)

printf 'After dir: %s\n' "$PWD"
printf 'After flag: %s\n' "${LESSON_FLAG-unset}"
~~~

**Expected:** outer cwd and flag remain unchanged because <code>( ... )</code> runs inside a subshell. No files are written.

### 24.2. Experiment B — Brace Group Does Not Isolate Bash State

~~~bash
# Run only in an isolated test shell.
LESSON_FLAG='before'
{
    LESSON_FLAG='inside'
    printf 'Inside: %s\n' "$LESSON_FLAG"
}
printf 'After: %s\n' "$LESSON_FLAG"
unset LESSON_FLAG
~~~

**Expected:** after <code>{ ...; }</code>, the variable stays <code>inside</code>; curly braces only group commands inside the current shell. Compare with Experiment A to see why <code>{ ...; }</code> never substitutes for <code>( ... )</code> when isolation is needed.

### 24.3. Experiment C — Distinguishing Unset from Empty

~~~bash
unset LESSON_FLAG
if [[ -v LESSON_FLAG ]]; then
    printf 'Set\n'
else
    printf 'Unset\n'
fi

LESSON_FLAG=''
if [[ -v LESSON_FLAG ]]; then
    printf 'Set but empty\n'
fi

unset LESSON_FLAG
~~~

**Expected:** the two states branch differently. During restoration, if a variable started unset and ends up empty, checking string equality alone hides the bug.

### 24.4. Experiment D — Isolating `PATH` Edits via Subshell

~~~bash
before_path=$PATH

(
    export PATH="/opt/demo/bin:$PATH"
    printf 'Inside PATH prefix: %s\n' "${PATH%%:*}"
)

if [[ $PATH == "$before_path" ]]; then
    printf 'Caller PATH unchanged\n'
else
    printf 'Unexpected PATH change\n' >&2
fi

unset before_path
~~~

**Expected:** caller `PATH` matches the snapshot. <code>/opt/demo/bin</code> is illustrative only; no executables are invoked from it.

### 24.5. Experiment E — Observing `umask` in a Subshell

~~~bash
before_umask=$(umask)
(
    umask 077
    printf 'Inside umask: %s\n' "$(umask)"
)
printf 'Before: %s; After: %s\n' "$before_umask" "$(umask)"
unset before_umask
~~~

**Expected:** caller <code>umask</code> stays unchanged. If you create a real test file to observe modes, use a private temp directory you own and inspect permissions with OS tools—never in an uncontrolled shared directory.

### 24.6. Experiment F — Restoring PowerShell Process Env

~~~powershell
$name = 'LESSON_SESSION_FLAG'
$oldEnvironment = [Environment]::GetEnvironmentVariables('Process')
$had = $oldEnvironment.Contains($name)
$old = if ($had) { [string]$oldEnvironment[$name] } else { $null }

try {
    [Environment]::SetEnvironmentVariable($name, 'temporary', 'Process')
    Write-Output "Inside: $env:LESSON_SESSION_FLAG"
}
finally {
    if ($had) {
        [Environment]::SetEnvironmentVariable($name, $old, 'Process')
    }
    else {
        [Environment]::SetEnvironmentVariable($name, $null, 'Process')
    }
}

Write-Output "Restored exists: $([Environment]::GetEnvironmentVariables('Process').Contains($name))"
~~~

**Expected:** the variable returns to its original existence state per runtime/API behavior. Where a version collapses empty vs. unset, document that limitation and verify on the target OS/version.

### 24.7. Experiment G — PowerShell Location Stack

~~~powershell
$original = Get-Location
$pushed = $false

try {
    Push-Location -LiteralPath ([IO.Path]::GetTempPath()) -ErrorAction Stop
    $pushed = $true
    Write-Output "Inside: $(Get-Location)"
}
finally {
    if ($pushed) { Pop-Location }
}

Write-Output "Outside: $(Get-Location)"
~~~

**Expected:** location returns to start if push/pop succeed and nothing else alters the stack.

### 24.8. Experiment H — CMD `setlocal` and Current Directory

In a **test batch file**:

~~~bat
@echo off
set "LESSON_FLAG=outer"

setlocal
set "LESSON_FLAG=inner"

pushd "%TEMP%" || (
    endlocal
    exit /b 2
)

echo Inside=%LESSON_FLAG%
popd
endlocal

echo Outside=%LESSON_FLAG%
~~~

**Expected:** <code>Inside=inner</code>, <code>Outside=outer</code>; the directory stack is restored by <code>popd</code>, not by <code>endlocal</code> alone.

### 24.9. Experiment I — Capturing CMD Exit Status

In **another test batch file**:

~~~bat
@echo off
setlocal
cmd.exe /d /c exit /b 9
set "rc=%ERRORLEVEL%"
endlocal & exit /b %rc%
~~~

**Expected:** the script returns code <code>9</code>. From the caller, inspect status right after invoking per shell rules. Never insert extra commands between the simulated failure and the status capture.

### 24.10. Experiment J — Cleanup Error vs. Task Failure

**Question:** if the main task exits with code 7 and cleanup also fails, which exit code should the job return?

**Guidance:** there is no universal rule. A contract may prioritize **preserving business exit code 7 while reporting cleanup failure separately**, or escalate cleanup failure as fatal if sensitive state remains uncleaned. What is mandatory is **defining the policy explicitly instead of accidentally returning 0 because a final `echo` succeeded**.

## 25. Twenty Self-Check Exercises and Answers

### Exercise 1. When Is No `PATH` Restore Needed?

**Answer:** when `PATH` was modified only inside a child process or subshell that has exited, the calling shell's `PATH` was never touched. You still must clean up external files or services created by the task.

### Exercise 2. Why Does `source activate` Differ from Running `./activate`?

**Answer:** <code>source</code> runs in the current shell, mutating caller `PATH`/cwd/aliases/functions; executing as a standalone script normally runs in a child process without altering the parent's environment.

### Exercise 3. Does Bash `{ ...; }` Create a Subshell?

**Answer:** no, for ordinary grouping. It runs in the current shell context, unlike <code>( ... )</code> which spawns a subshell environment.

### Exercise 4. Can You Restore a Variable Accurately from Its String Value Alone?

**Answer:** not always, because you must distinguish unset from empty. In Bash, variables also carry attributes like `export`/`readonly`; restoring **all** state requires handling attributes or choosing process isolation.

### Exercise 5. Why Avoid Removing a Substring from `PATH`?

**Answer:** `PATH` may have duplicates, meaningful order, similar prefixes, empty entries, or edits from another task. If you own the edit, save and restore the exact original string—or better yet, use a subshell.

### Exercise 6. Is Assigning `PWD=...` Equivalent to `cd`?

**Answer:** no. Current working directory is a process state; use <code>cd</code>/<code>Set-Location</code> or OS/runtime APIs rather than assigning a string variable.

### Exercise 7. Does `setlocal`/`endlocal` Restore CMD's Cwd?

**Answer:** not automatically. Pair <code>pushd/popd</code> or save/restore cwd with error checking.

### Exercise 8. Why Can Sourcing a Bash Script Make Your Terminal Exit on Error?

**Answer:** because it can enable <code>set -e</code>, replace traps, or change shell options in the active shell. Avoid sourcing untrusted scripts; use subshells/child processes for isolated work.

### Exercise 9. Does `umask 077` Inside a Subshell Affect the Parent?

**Answer:** normally no. However, files created inside the subshell keep the permissions assigned at creation time; exiting the subshell does not change existing file permissions.

### Exercise 10. Is an `EXIT` Trap Guaranteed to Run When a Process Is Killed?

**Answer:** no. On `SIGKILL`, power loss, or fatal crashes, cleanup handlers may never run. Critical resources need independent detection and orphan cleanup.

### Exercise 11. Why Don't Two Consecutive `trap EXIT` Calls Register Two Callbacks?

**Answer:** a new `trap` definition replaces the previous handler for that signal/condition in the shell context. Never overwrite a user's global trap without an integration/restoration plan.

### Exercise 12. When a PowerShell Function Exits, Does `$env:MODE` Revert Automatically?

**Answer:** no. Process environment is process-wide shared state, not rolled back by function scope. Use <code>try/finally</code> or a child process with its own environment.

### Exercise 13. Does Child `pwsh -NoProfile` Start with a Completely Empty Environment?

**Answer:** it is a separate process, yet typically inherits initial environment from its parent; <code>-NoProfile</code> skips startup profiles rather than stripping inherited environment.

### Exercise 14. Does PowerShell `ThreadJob` Isolate Environment Like `Start-Job`?

**Answer:** `ThreadJob` typically runs another runspace **inside the same OS process**, sharing the `Process` environment. `Start-Job` normally runs out-of-process; distinguish their contexts when designing cleanup.

### Exercise 15. Does PowerShell `try/finally` Prevent Races Across Runspaces?

**Answer:** no. It defines restoration along a single execution thread; if other runspaces mutate `Process` environment concurrently, races and lost updates still occur.

### Exercise 16. Does Python `venv` `deactivate` Undo Package Installs?

**Answer:** no. `deactivate` normally restores shell variables/state managed by activation, without uninstalling packages, deleting files, or reverting global tool configs.

### Exercise 17. Does One `conda deactivate` Always Return to the Baseline System?

**Answer:** no, if stacked activations exist or Conda config behaves differently. Understand prior environment state and activation depth.

### Exercise 18. Does `git config --global` Revert When the Shell Exits?

**Answer:** no. It writes persistent config per Git rules. Use controlled config/rollback tooling rather than unsetting env vars.

### Exercise 19. Will a Long-Running Child Spawned Under Temporary `PATH` See the Parent's Restored `PATH`?

**Answer:** typically no. Running processes own separate environments; use official lifecycle/config/restart policies if it must pick up changes.

### Exercise 20. Cleanup Prints "OK" While the Task Exited 7—What Should You Test?

**Answer:** capture the primary exit status right after the task and verify caller/CI receives that exact code per contract. Test both pass/fail task paths and pass/fail cleanup paths; never treat printed "OK" as proof of clean exit status.

## 26. Comprehensive Scenario: CI Uses a Temporary Toolchain Without Polluting Later Steps

A CI pipeline has three steps: **Build** using a pinned compiler, **Test** using another runtime, and **Package** exporting artifacts. The team hits a bug: Build prepends a toolchain to `PATH`, sets <code>APP_MODE</code>, and writes a cache; afterward, Test picks Build's Python, and Package saves outputs to the wrong directory because cwd still points to a temporary folder.

### 26.1. Boundary Diagram

~~~mermaid
flowchart TD
    A["CI runner / initial shell"] --> B["Build sets PATH + APP_MODE + cwd"]
    B --> C{"Is the task isolated?"}
    C -->|No| D["State leaks into Test and Package"]
    C -->|Yes| E["Child/subshell holds isolated config"]
    E --> F["Exit status + output returned to runner"]
    E --> G["Cleanup Build-created files/processes"]
    F --> H["Test runs with its own config"]
    G --> H
    H --> I["Package runs with its own config"]
~~~

The root fault is not a single variable, but the **decision to reuse a stateful shell without clear ownership and lifecycle**.

### 26.2. Recommended Design

For each step:

- Select executables/versions via build tooling or trusted explicit paths.
- Run inside a **separate process/subshell** with explicitly designed environment.
- Set cwd at the task boundary instead of relying on the previous step's cwd.
- Exchange outputs via schema-validated artifacts, stdout, or exit codes.
- When creating cache/temp files, use job-scoped paths with verified cleanup.
- Never dump environment into logs to avoid leaking CI secrets.
- Never edit shell profiles, `User`/`Machine` `PATH`, or machine-wide configs just to run a job.
- When runners execute steps in parallel, never let workers mutate a shared process-wide environment.
- Test Build pass, Build fail, cleanup fail, and lingering child processes.

### 26.3. Bash Pattern for an Isolated Build Step

~~~bash
#!/usr/bin/env bash

build_step() (
    set -o pipefail

    local work_dir
    work_dir=$(mktemp -d) || return 2

    cleanup_build() {
        if [[ -f $work_dir/result.txt ]]; then
            rm -f -- "$work_dir/result.txt" ||
                printf 'Build cleanup warning: file remains\n' >&2
        fi
        rmdir -- "$work_dir" 2>/dev/null ||
            printf 'Build cleanup warning: directory remains\n' >&2
    }

    trap cleanup_build EXIT
    umask 077

    export APP_MODE=build
    export PATH="/usr/bin:/bin:$PATH"

    cd "$work_dir" || return 2

    # Illustrative substitute for a real compiler, writing only inside temp dir.
    printf 'build-ok\n' > result.txt
    grep -qx 'build-ok' result.txt
)

build_step
build_rc=$?

if (( build_rc != 0 )); then
    printf 'Build failed: %s\n' "$build_rc" >&2
    exit "$build_rc"
fi

printf 'Proceed to test step\n'
~~~

This **illustrates isolation**, not a complete CI build. Real workflows must verify compilers, versions, dependencies, file permissions, timeouts, error records, and artifact contracts.

### 26.4. Explicit State-Leakage Verification

If <code>build_step</code> is defined in the same script and forbidden from modifying caller `PATH`/cwd:

~~~bash
before_cwd=$PWD
before_path=$PATH

build_step
build_rc=$?

if [[ $PWD != "$before_cwd" || $PATH != "$before_path" ]]; then
    printf 'State leaked into caller\n' >&2
    exit 2
fi

printf 'Build exit: %s\n' "$build_rc"
~~~

This checks **two chosen attributes**, not proof that every possible state was restored; still verify files, processes, services, and external configs when part of the task's responsibility.

### 26.5. When You Must Source Activation into the Current Shell

Some toolchains require sourcing hooks/scripts to configure a session. In that case:

1. Spawn a **dedicated shell process for that exact CI step** if the runner permits.
2. Source only trusted activation scripts inside that process.
3. Run the command and capture exit status immediately.
4. Invoke official `deactivate` if prescribed by the tool, without assuming it rolls back files/services.
5. Exit the step process instead of reusing a shell whose global state was mutated.
6. Pass schema-validated outputs to subsequent steps rather than expecting globals to appear or vanish on cue.

If multiple steps are forced to share one shell, you must manage snapshots/restores across committed variables, traps, options, cwd, and concurrency—far more complex and brittle than **process-per-step**.

### 26.6. Acceptance Criteria

- Build uses the right toolchain; Test and Package never inherit `PATH`, cwd, or `APP_MODE` from Build outside contract.
- Build's exit code is never masked by cleanup.
- Temporary resources are cleaned up by ownership whenever cleanup gets to run.
- Failure paths report clear errors without deleting another task's files.
- Fresh runners succeed without any developer's personal profile.
- No secrets appear in debug logs.
- Persistent config edits, if any, undergo separate review and rollback controls.

## 27. Matrix for Choosing Restoration Mechanisms

| Situation | Prefer | Avoid by default |
| --- | --- | --- |
| Bash needs temp var for external command | <code>VAR=value command</code> | Session-wide export then manual unset |
| Bash needs multiple commands with new `PATH`/cwd | Subshell <code>( ... )</code> | Brace group then forgetting to restore |
| Bash must `source` a tool environment | Dedicated shell or official `deactivate` | Sourcing unfamiliar files in main terminal |
| Bash needs temp files in a script | Private temp dir + cleanup handler | Recursive delete from unverified paths |
| Bash temporarily alters `umask`/options | Subshell | Mutating interactive shell without restoring |
| PowerShell alters Process env | Child process or <code>try/finally</code> | Expecting function scope to roll back env |
| PowerShell runs parallel tasks with different envs | Separate processes / immutable params | Mutating shared <code>$env:VAR</code> across runspaces |
| PowerShell changes location | Checked `Push/Pop-Location` | Assigning string to <code>$PWD</code> |
| CMD batch alters `PATH`/temp vars | <code>setlocal/endlocal</code> | Editing User/Machine `PATH` |
| CMD batch changes cwd | <code>pushd/popd</code> | Expecting <code>endlocal</code> to change cwd |
| CMD batch must preserve exit code | Capture <code>ERRORLEVEL</code> promptly | Letting trailing cleanup decide status |
| Python `venv` | Direct interpreter or activate/deactivate | Deleting `VIRTUAL_ENV`/`PATH` blindly |
| Conda with activation stack | Deactivate per stack/manager rules | Assuming one deactivate hits baseline |
| `direnv` hook | Follow dir/hook/allow policy | Expecting arbitrary file edits to undo |
| Tool writes persistent config | Config API + backup/rollback | Simply unsetting shell env |
| Long-running service | Explicit lifecycle/reload/restart policy | Assuming terminal restore updates running child |
| Multi-step CI | Separate pinned process/env per step | Reusing mutated shells unchecked |
| Secrets | Secret store and minimal logging | Dumping entire environment |
| Critical tools | Absolute path/version and provenance | `PATH` containing untrusted directories |
| Post-crash cleanup | Independent lease/TTL/reconciliation | Blindly assuming `trap`/`finally` always runs |

## 28. Checklist Before Closing a Toolchain Session

### 28.1. Scope of Impact

- **Know which changes the task owns** before setup.
- **Distinguish shell variables from OS process environment.**
- **Distinguish `Process` environment from persistent `User`/`Machine` config.**
- **Prefer not modifying the caller**: command-scoped env, subshells, or child processes.
- **Never confuse `source`/dot-sourcing with spawning a new process.**
- **Never `source` untrusted files**, even if named `activate`.
- **When mutating a caller variable, save both existence and value.**
- **In Bash, account for `export`/`readonly` attributes** if full state restoration is required.
- **Assign the exact `PATH` snapshot** instead of guessing substring removals.
- **Never call an old `PATH` safe** merely because restoration succeeded.

### 28.2. Non-Environment Shell State

- **Use real `cd`/`Set-Location`** to change cwd, not merely assigning `PWD`.
- **Pair `pushd`/`popd` and check exit status** when modifying the stack.
- **Never rely on CMD `endlocal` to restore cwd.**
- **Check Bash options**: `errexit`, `nounset`, `pipefail`, `shopt`, `IFS`.
- **Check `umask`** if the task adjusts file creation masks.
- **Never overwrite an interactive shell's traps** you do not own.
- **Never assume PowerShell function scope isolates <code>$env:</code>**: Process environment still mutates.
- **Never use process environment as thread-local storage** across PowerShell runspaces.
- **Distinguish aliases, functions, and module state** from OS executable lookup.
- **Verify both `PATH` and the actual resolved executable/version.**

### 28.3. Lifecycle, Cleanup, and Exit Codes

- **Run cleanup in a task-owned scope** with appropriate <code>trap</code>/<code>finally</code>/<code>endlocal</code>.
- **Never assume cleanup always runs** on `SIGKILL`, crashes, or power loss.
- **Save the primary exit code before cleanup commands** that can alter status.
- **Return exit codes per contract**, never the exit status of a trailing `echo` log.
- **Delete only task-created files, processes, and services** with clear ownership/IDs.
- **Never run recursive deletion on unverified paths.**
- **Never confuse `deactivate` with rolling back config files, package installs, or services.**
- **Remember long-running children retain their launch-time environment** even after parent restoration.
- **If cleanup fails, report residual state** instead of claiming everything is clean.
- **Provide reconciliation/TTL mechanisms** if resources must be reclaimed after crashes.

### 28.4. Tool Environments and Automation

- **With Python `venv`/Conda/`direnv`**, follow official activation/deactivation APIs.
- **Avoid manually stripping `VIRTUAL_ENV`/`CONDA_*`** when a manager owns the stack.
- **Never edit `User`/`Machine` `PATH` or profiles** just for a short-lived task.
- **Never let concurrent workers mutate one shared process environment** without synchronization.
- **Separate CI steps into isolated processes/environments** wherever feasible.
- **Never depend on personal login profiles** in reproducible builds.
- **Never dump full env or secrets to logs** for snapshotting or debugging.
- **Persistent config changes require separate backups, review, and rollback.**
- **Test both success paths and failure paths**, not merely one happy run.
- **Verify post-task state against the initial contract**, not just prompt text.
- **Do not treat drafting as a specialized Content QA review**; formal QA belongs to the subsequent stage.

### 28.5. Five Final Questions

1. **Where did configuration change?** Current shell, child process, persistent config, or external resources?
2. **Who owns the change?** Does this task have authority to restore or delete it?
3. **How is it restored?** Process isolation, snapshot/restore, deactivate, cleanup hook, or config rollback?
4. **What happens on failure?** Are primary exit code, cleanup failures, signals, and residual resources handled cleanly?
5. **How do you prove it?** Do tests verify exact variables, cwd, `PATH`, tool versions, and resource ownership before and after?

---

**Key takeaway:** Restoring session configuration **is far more than reassigning `PATH`**. First identify whether changes live in the current shell, `Process` environment, script scope, persistent config, or external resources. Whenever possible, **isolate work in a subshell or separate process** so the caller session is never altered in the first place. In Bash, <code>source</code> mutates the current shell while <code>( ... )</code> spawns a subshell; in PowerShell, `Process` environment does not roll back when a function returns, requiring child processes or <code>try/finally</code>; in CMD, use <code>setlocal/endlocal</code> for variables and <code>pushd/popd</code> for cwd. Tool `deactivate` commands manage only tool-owned state and do not undo files, processes, or `User`/`Machine` configs. **Preserving exit codes, cleaning up only resources you own, protecting secrets, and verifying the session afterward** are the foundations of safe, reproducible automation.
