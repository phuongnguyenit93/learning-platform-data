# Comparing Local Variables, Exported Variables, and Persistent Configuration

You type `PROJECT_MODE=dev` in Bash and then run a program: why doesn't that program see the variable? You add `export PROJECT_MODE=dev` and the program sees it, yet opening a new terminal loses the value. Someone else edits `~/.bashrc`, expecting every script and service to pick up the new configuration immediately. On Windows, a PowerShell variable `$projectMode` does not show up in `$env:PROJECT_MODE`; setting a User-scope environment variable does not automatically update an already-open PowerShell session.

These outcomes do not contradict one another. They reflect **three independent axes**: (1) which **scope** a variable exists and can be referenced in, (2) whether the variable is placed into a **child process's environment**, and (3) whether a configuration source is **loaded in future sessions**.

The lesson **“Comparing Local Variables, Exported Variables, and Persistent Configuration”** belongs to the **Hands-On Exercises** chapter in module `OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT`. In line with the module goals, learners practice shells, quoting, environments, `PATH`, scripts, and process control, while distinguishing Bash from PowerShell for verifiable, low-side-effect automation.

> **Key point:** **Export is not persistence.** “Persistence” usually means a *configuration read in future sessions*, not retroactively modifying the environment of running processes. Furthermore, a “local variable” inside a Bash function differs from an “unexported shell variable”: name the exact kind in every experiment.

## 1. Hands-on objectives

After this lesson, you will be able to:

- State the differences among unexported shell variables, exported variables, and startup configurations.
- Distinguish Bash `local` (function scope) from variables that exist only in the current shell.
- Demonstrate that child processes inherit an environment snapshot while unexported shell variables do not.
- Observe why a child cannot automatically write variables back into its parent.
- Compare `VAR=value`, `export VAR=value`, and `VAR=value command`.
- Distinguish `unset VAR` from `VAR=''` and from an unexported variable.
- Know when `source` modifies the current shell versus when running a script spawns a new process.
- Predict outcomes with subshells, command substitution, and pipelines.
- Accurately describe Bash login/interactive/noninteractive startup behavior and related files.
- Simulate persistent configuration **only inside a temporary directory** before deciding to touch real profiles.
- Understand `PATH` idempotency and risks of directory order, empty entries, and duplicates.
- Distinguish PowerShell `$name` from `$env:NAME`, function scope, and profiles.
- Know the differences among PowerShell Process/User/Machine environments on Windows.
- Understand CMD `set` and `setx`, as well as why `setx` should not be used casually.
- Identify differences across terminals, CI, SSH, containers, WSL, and systemd.
- Build a diagnostic table for “terminal sees the variable, script does not.”
- Design safe configurations without sourcing untrusted files or leaking secrets into logs.
- Complete exercises with answers and a verification checklist.

## 2. Three concepts to separate

| Property | Current-shell variable | Exported variable | Saved config for later loading |
| --- | --- | --- | --- |
| Exists in current shell? | Yes, while in scope | Yes | Only when loaded or set |
| Visible to child process? | Not automatically | Normally yes, via environment | Only if launcher/startup code sets and passes it |
| Visible to another open terminal? | Not automatically | Not automatically | Not automatically; requires an appropriate load/refresh mechanism |
| Visible to future terminals? | Not guaranteed | Not guaranteed | Possibly, if that session type reads the config |
| Can mutate parent process? | Not via normal child | Not via normal child | Not retroactively |
| Meaning in Bash | Shell variable, function-local scope | Export attribute on a shell variable | `.bashrc`, profile, or launcher config |
| Meaning in PowerShell | PowerShell variable `$x` | Environment entry `$env:X` | PowerShell profile or User/Machine setting |

**Export is an attribute of a variable inside one shell process**, not a command writing to a system database. Meanwhile, a startup file is **configuration code or data read by a shell/launcher** when creating a session; it is not a variable type.

## 3. Process diagram: parent → child, no automatic reverse flow

~~~mermaid
flowchart TD
    P["Parent shell\nLAB_ONLY=one\nexport LAB_SENT=two"] -->|Launch child with environment| C["Child shell\nLAB_SENT=two\nLAB_ONLY absent"]
    P -->|Launch sibling| S["Another child\nLAB_SENT=two"]
    C -->|Change LAB_SENT=child| D["Child's own environment"]
    D -. "Does not rewrite parent" .-> P
    F["Startup config file"] -->|Read at designated startup| N["Future shell process"]
~~~

- A shell can hold **internal variables** outside the process environment.
- When the shell launches an external command, variables marked **exported** are normally included in the environment provided by the launcher.
- A child receives **the values present at launch time**, not a shared live variable link allowing writes back to the parent.
- A child can set/unset variables on its own, but those changes do not update the parent or already-running siblings.
- A new terminal's environment depends on its **parent process/launcher** and startup steps, not simply another terminal.

> In the labs, all variable names use the `LAB_` prefix to avoid colliding with real configurations. These variables are purely illustrative and must never hold passwords or tokens.

## 4. Bash: variable assignment is not synonymous with export

In Bash, the assignment:

~~~bash
LAB_ONLY='alpha'
printf 'in current shell: %s\n' "$LAB_ONLY"
~~~

creates a shell variable in the current scope. It does not automatically mark the variable to be passed to external commands.

### Observing via a Bash child

~~~bash
LAB_ONLY='alpha'
bash -c 'printf "child sees: <%s>\n" "${LAB_ONLY-unset}"'
~~~

If `LAB_ONLY` was not already exported in the inherited environment, the child prints `<unset>`.

**Important condition:** If the same variable was already exported in the parent shell before the experiment, a new assignment **does not clear the export attribute**. To make the test reproducible, use a fresh variable name or Bash's `export -n LAB_ONLY` after evaluating impact. Do not assume a single assignment always yields an unexported variable.

### Inherited environment variables can have their values changed

If the parent receives `LAB_X` from the environment already exported, assigning `LAB_X=new` normally preserves the export attribute. Therefore, distinguish the **value** from the **export attribute**.

## 5. Bash: `export` makes the current value visible to children

~~~bash
LAB_SENT='bravo'
export LAB_SENT

bash -c 'printf "child sees: <%s>\n" "${LAB_SENT-unset}"'
~~~

Now a child spawned from the parent receives `LAB_SENT=bravo` through the environment (unless the launcher filters the environment).

### Shorthand syntax

~~~bash
export LAB_SENT='bravo'
~~~

Both forms set the value and the export attribute in Bash.

### Not “system-wide”

- Another already-open terminal will not automatically get `LAB_SENT`.
- An already-running process will not automatically pick up the new value.
- Closing the parent shell can lose the value for future sessions if no other configuration source exists.
- Export does not change the environment of system services or separate containers.
- Programs can filter or override variables per security policy.

**Lab takeaway:** `export` is a mechanism for **passing down the process tree**, not a feature saving to a registry/profile.

## 6. Bash: inspecting shell variables and environment are two different observations

~~~bash
LAB_ONLY='only-in-shell'
export LAB_SENT='sent-to-child'

declare -p LAB_ONLY LAB_SENT
env | grep '^LAB_'
~~~

`declare -p` is a Bash builtin displaying declarations/attributes; `env` is an external utility that normally sees only the **exported environment** passed to that process.

### Observation notes

- `declare -p LAB_SENT` can display `declare -x` if the variable is exported.
- `env` does not see variables residing only in the shell when unexported.
- `grep '^LAB_'` is only for filtering **dummy lab data**; do not run `env | sort` in CI containing secrets.
- `declare` is Bash-specific; POSIX `sh` has different syntax/capabilities.
- A variable appearing in `env` only proves the `env` process received that entry, not that every launcher/service will receive the exact same set.

### Cross-checking with `printenv`

~~~bash
printenv LAB_SENT
~~~

Many Unix-like hosts provide `printenv` to inspect exported values. Do not treat a missing `printenv` on a minimal host as proof the variable does not exist: it may simply mean the utility is absent.

## 7. Lab A — Shell variables and exported variables in a process tree

Wrap the experiment in `(...)` so the main shell is unchanged:

~~~bash
(
    unset LAB_ONLY LAB_SENT
    LAB_ONLY='alpha'
    LAB_SENT='bravo'
    export LAB_SENT

    printf 'parent: ONLY=%s SENT=%s\n' "$LAB_ONLY" "$LAB_SENT"
    bash -c '
        printf "child: ONLY=<%s> SENT=<%s>\n" \
            "${LAB_ONLY-unset}" "${LAB_SENT-unset}"
    '
)
~~~

### Predict first

Does the parent print both variables? Does the child print `LAB_ONLY`? Once the closing `)` finishes, are either of these variables altered in your working shell?

### Answer

~~~text
parent: ONLY=alpha SENT=bravo
child: ONLY=<unset> SENT=<bravo>
~~~

The parent holds both variables, but only `LAB_SENT` is passed to the child. The entire block runs in a subshell, so `unset`/export do not directly alter the main shell. The child not seeing `LAB_ONLY` **does not mean** it is function-local: it is an unexported shell variable.

## 8. Lab B — `VAR=value command` applies to a single invocation

~~~bash
(
    unset LAB_PHASE
    LAB_PHASE='normal'
    LAB_PHASE='temporary' bash -c 'printf "child: %s\n" "$LAB_PHASE"'
    printf 'parent: %s\n' "$LAB_PHASE"
)
~~~

### Answer

~~~text
child: temporary
parent: normal
~~~

An assignment immediately before an external command creates an environment entry for that invocation without writing `temporary` back to the parent.

**Limitation:** `VAR=value command` is shell syntax, not an automatic parameter of Python/Node APIs. POSIX special builtins and special shell contexts have nuances; the example intentionally invokes external `bash`.

## 9. Lab C — `unset` differs from assigning an empty string

Three important states: **unset**, **set-empty**, **set-nonempty**.

~~~bash
(
    unset LAB_FLAG
    printf 'unset: <%s> / present=%s\n' \
        "${LAB_FLAG-unset}" "${LAB_FLAG+x}"

    LAB_FLAG=''
    printf 'empty: <%s> / present=%s\n' \
        "${LAB_FLAG-unset}" "${LAB_FLAG+x}"

    LAB_FLAG='on'
    printf 'value: <%s> / present=%s\n' \
        "${LAB_FLAG-unset}" "${LAB_FLAG+x}"
)
~~~

### Answer

~~~text
unset: <unset> / present=
empty: <> / present=x
value: <on> / present=x
~~~

`${LAB_FLAG+x}` checks whether the variable **is set**. `${LAB_FLAG-unset}` uses the fallback when unset; `${LAB_FLAG:-unset}` uses the fallback both when unset and when empty.

### When exporting an empty value

~~~bash
(
    unset LAB_FLAG
    export LAB_FLAG=''
    bash -c 'printf "entry present: %s\n" "${LAB_FLAG+x}"'
)
~~~

A child can receive an environment entry `LAB_FLAG=` with an empty value. `unset` and `export NAME=''` lead to different application handling if the app checks variable presence.

## 10. Lab D — Bash `local` is function-scoped

~~~bash
(
    LAB_COLOR='outer'
    show_color() {
        local LAB_COLOR='inner'
        printf 'inside: %s\n' "$LAB_COLOR"
    }
    show_color
    printf 'after: %s\n' "$LAB_COLOR"
)
~~~

### Answer

~~~text
inside: inner
after: outer
~~~

`local` in Bash creates a variable scoped to the function. Bash uses **dynamic scoping** for function locals: a callee invoked inside can see a caller's local per lookup rules unless shadowed.

### Function-local is not synonymous with exported

~~~bash
(
    unset LAB_LOCAL
    demo() {
        local LAB_LOCAL='inside'
        bash -c 'printf "child: <%s>\n" "${LAB_LOCAL-unset}"'
    }
    demo
)
~~~

The child sees `<unset>` because the variable is not exported. A function-local variable can still carry the export attribute if declared appropriately: **scope** and **export** are two independent properties.

`local` is not guaranteed to work identically across all POSIX `sh` implementations; this example is Bash-specific.

## 11. Lab E — Child does not update parent's environment

~~~bash
(
    export LAB_PARENT='before'
    bash -c '
        LAB_PARENT="after"
        export LAB_PARENT
        printf "in child: %s\n" "$LAB_PARENT"
    '
    printf 'after child in parent: %s\n' "$LAB_PARENT"
)
~~~

### Answer

~~~text
in child: after
after child in parent: before
~~~

A child can alter **its own** environment, but cannot push an assignment back to its parent. The parent must explicitly read output/files/IPC and update its own variables if desired. This is also why `bash -c 'cd /tmp'` does not change the parent's CWD to `/tmp`.

## 12. Lab F — Running a script differs from `source`ing it

Suppose a **reviewed, trusted** file contains:

~~~bash
LAB_FROM_FILE='loaded'
export LAB_FROM_FILE
~~~

Compare:

~~~bash
bash ./trusted-env.sh
# Child reads script and exits; parent is not automatically updated.

. ./trusted-env.sh
# Current shell reads and executes script; parent values change immediately.
~~~

`source`/`.` executes **shell code** inside the current session: the file can modify `PATH`, CWD, traps, functions, shell options, invoke commands, and cause side effects. Do not use `source` on `.env` files or scripts from untrusted sources merely because they resemble `KEY=value` data.

### Environment condition

In Bash, `source` is familiar syntax; `.` is the dot command present in POSIX shell, though file lookup rules can differ when an explicit path is not used. Writing `. ./trusted-env.sh` makes the target clear and avoids `PATH` lookup.

## 13. Subshells, command substitution, and pipelines

The following constructs can make variables “disappear after the command”:

~~~bash
(
    LAB_INNER='subshell'
)
# Changes inside (...) do not automatically propagate back to the calling shell.
~~~

~~~bash
LAB_RESULT=$(printf 'generated')
# stdout string is captured and assigned in the calling shell.
# However, separate assignments inside command substitution do not propagate back.
~~~

~~~bash
printf 'hello\n' | while IFS= read -r line; do
    LAB_LINE="$line"
done
# In standard Bash, loops run in a subshell when part of a pipeline stage.
~~~

Bash has the `lastpipe` option with specific conditions that sometimes let the final stage run in the current shell. Other shells have different behaviors. Do not assume every pipeline always or never spawns a subshell.

To preserve variables in Bash after a loop, use input redirection (on a readable text file):

~~~bash
while IFS= read -r line; do
    LAB_LINE="$line"
done < input.txt
~~~

Do not use this example to process **arbitrary filenames containing newlines**; that requires a NUL-delimited protocol or filesystem APIs.

## 14. Exported functions differ from exported variables

Bash provides `export -f function_name` to pass function definitions to certain child Bash processes via a specialized environment encoding. This is not a standard feature of POSIX `sh`, PowerShell, Windows processes, or arbitrary runtimes.

### Points to remember

- Functions are **not automatically exported** merely by being defined in Bash.
- Standard environments pass name/value strings, not structured functions portably.
- Bash-specific function export has a history of security risks and may be stripped by launchers/runtimes.
- Do not use `export -f` as a stable configuration interface between applications.
- When code reuse is needed, place functions in a **trusted library file** and load it via controlled procedures.

### Portable design

For a child program written in Python/Node/Go, pass configuration via **exported string environment entries**, command arguments, or schema-parsed config files. Do not expect the program to understand Bash functions, associative arrays, or shell aliases.

## 15. Persistence means saving a **configuration source**, not saving process state

When you run:

~~~bash
export LAB_MODE='development'
~~~

the current Bash environment and new children can contain `LAB_MODE`. However, closing the shell and opening an independent shell does not automatically replay that command.

For configuration to take effect across **a class of future sessions**, you need an appropriate mechanism, such as:

- A startup file read by Bash in the corresponding mode.
- Environment passed to the terminal by a desktop/session manager.
- Windows User/Machine settings paired with a launcher that refreshes environment.
- Service manager, scheduled task, container, or CI job configuration.
- Application-specific config file (read by **the program**, not necessarily exported).

### Lifecycle diagram

~~~mermaid
flowchart TD
    C["Config file / user setting"] -->|Read during startup| L["Launcher or shell process"]
    L --> E["Process environment"]
    E -->|Inherit when created| K["New child process"]
    C -. "Does not retroactively update" .-> R["Already running processes"]
    K -. "Child assignment does not update" .-> L
~~~

### Two meanings of “persists”

- **Config file still exists on disk:** its contents await a specific loading mechanism.
- **Variable remains in environment:** true only for processes that set/inherited it and have not altered it.

This is why “added it to profile, yet current terminal doesn't see it” can be completely normal behavior.

## 16. Bash startup files depend on login/interactive mode

Common cases when Bash is invoked normally:

| Bash mode | Files/sources typically read | What to remember |
| --- | --- | --- |
| **Interactive login Bash** | `/etc/profile` and **the first readable file** among `~/.bash_profile`, `~/.bash_login`, `~/.profile` | Those files may source `~/.bashrc` themselves |
| **Interactive non-login Bash** | `~/.bashrc` | Does not read `~/.profile` by default |
| **Noninteractive Bash script** | Does not auto-read `~/.bashrc`; Bash may read a file via `BASH_ENV` | `BASH_ENV` must be explicitly configured/provided, carries risks if untrusted |
| **Bash invoked as `sh`** | Has dedicated compatibility/startup rules | Do not assume full normal Bash rules apply |
| **Remote, SSH, vendor integration** | Shell/launcher-specific exceptions exist | Must observe the actual session |

This table models **Bash**, not fixed rules for every terminal emulator. Many modern macOS setups default to Zsh; Fish and PowerShell have their own profiles.

### Prediction experiment

If you add:

~~~bash
export LAB_TEAM='alpha'
~~~

to `~/.bashrc`, a new **interactive non-login Bash** can see the value, whereas `bash -c '...'` invoked non-interactively normally **does not read `~/.bashrc`**. It may still see the value **if the parent already exported it**, because inheritance is independent of startup files.

### Uncertainty in startup files

A startup file may contain guards like `[[ $- == *i* ]]` or `case $- in *i*) ...`, return early, overwrite `PATH`, source other files, or trigger side effects. Therefore, never equate “file has an export line” with “every Bash process receives that value.”

## 17. `.bashrc` and `.profile` are not blindly interchangeable

Some systems have:

~~~text
~/.bashrc         interactive Bash (often non-login)
~/.bash_profile   user login Bash, if present and read
~/.bash_login     login Bash fallback if prior file not read
~/.profile        login Bash fallback if prior two files not read
~~~

### Not all files run simultaneously

A Bash login shell reads **the first readable file** in the order above (plus the global profile conditionally). If `~/.bash_profile` exists, Bash normally does not continue reading `~/.profile` automatically as part of the same selection chain.

Distros often adopt the convention where `~/.profile` or `~/.bash_profile` **sources `~/.bashrc`** when appropriate. That is code placed by the distro/user, not an automatic mandatory Bash built-in behavior.

### Problems from putting config in the wrong file

- Putting output/interactive prompts into a startup file can break SSH/automation.
- Putting an export only in an interactive startup file may miss standalone non-interactive CI scripts.
- Putting slow commands in a login file slows down or breaks every login shell.
- Using another shell's dotfile (Zsh, Fish, PowerShell) will not cause Bash to read it.

### Safe changes

Only edit profiles authorized by the user/administrator, after backing up and reviewing. This lesson favors **simulating via files in a temporary directory** instead of directly editing personal dotfiles.

## 18. Lab G — Simulating “persistent configuration” without editing real profiles

The Bash snippet below creates `config.sh` **in a temporary directory**, loads it in one child shell, and compares against a child that does not load it. It does not touch `~/.bashrc` or `/etc/profile`.

~~~bash
(
    lab_dir=$(mktemp -d) || exit 1
    trap 'rm -f -- "$lab_dir/config.sh"; rmdir -- "$lab_dir"' EXIT

    printf '%s\n' "export LAB_PERSIST_SIM='from-file'" > "$lab_dir/config.sh"

    unset LAB_PERSIST_SIM
    printf 'no load: '
    bash -c 'printf "<%s>\n" "${LAB_PERSIST_SIM-unset}"'

    printf 'explicit load: '
    bash -c '. "$1"; printf "<%s>\n" "$LAB_PERSIST_SIM"' \
        bash "$lab_dir/config.sh"

    printf 'another child, no load: '
    bash -c 'printf "<%s>\n" "${LAB_PERSIST_SIM-unset}"'
)
~~~

### Expected output

~~~text
no load: <unset>
explicit load: <from-file>
another child, no load: <unset>
~~~

The file containing `export LAB_PERSIST_SIM=...` remains in the lab **until cleanup**, yet only the child running `. "$1"` gets the value set by the file. That is the critical difference between **saving config on disk** and **loading config into a process**.

### Safety condition

This code `source`s a file **created by the lab itself with fixed content**, not someone else's file. If `mktemp` is unavailable or temp mount policies differ, do not work around with `sudo`; choose a suitable lab environment.

## 19. `BASH_ENV` and noninteractive Bash: hard-to-spot effects

When Bash runs non-interactively under normal rules, it may check `BASH_ENV` and execute the specified file's contents. This is a **startup mechanism**, distinct from `export LAB_MODE` passing a variable directly.

### Conceptual example (do not apply to real CI)

~~~bash
# Concept: when BASH_ENV is passed to a child Bash,
# the shell may load the config file per Bash semantics.
# Do not run with an unreviewed file.
~~~

### Risks

- Configuration can run code when you think you are running a standalone Bash script.
- If `BASH_ENV` or the target file is attacker-controlled, the script can execute unintended code/config.
- Bash startup behavior also depends on invocation mode, privileged mode, and exceptions.
- A CI runner/container may actively filter or override this variable.

### Reliable design

For automation, prefer **explicit environment/config** on the job, service, or command launcher. Never treat a developer laptop's invisible dotfiles or `BASH_ENV` as an implicit dependency.

## 20. Lab H — Configuration in a file differs from direct export

Suppose you have a data config file (example):

~~~text
LAB_REGION=ap-southeast
LAB_RETRIES=3
~~~

This file **does not automatically** change a process environment. It only takes effect when:

- A shell/launcher **runs code to assign and export**.
- An application explicitly parses the file and uses the values.
- A service manager/config loader is configured to read the file per its schema.

### Distinguishing three designs

| Design | Behavior | Trade-off |
| --- | --- | --- |
| `export LAB_REGION=...` in current shell | New children inherit value | Temporary, bound to process tree |
| Source trusted shell file containing `export` | Alters current shell then descendants | Sourcing executes **shell code**, broad side effects |
| App reads JSON/TOML/YAML/INI per schema | App reads config per contract | Does not require modifying the entire environment |

### Do not assume every `.env` is auto-loaded

Dotenv is a **convention** with many differing parsers/libraries; neither Unix shells nor Windows automatically load `.env` from the current directory. A tool's parser may not support shell substitutions, quotes, or the `export` keyword. Define a schema and test with **the exact loader in use**.

## 21. `PATH`: a special exported variable that still follows the three layers

`PATH` contains a list of directories many shells/processes use when looking up commands. On POSIX, entries are typically delimited by `:`; Windows typically uses `;`.

~~~bash
printf 'Current PATH contains %s bytes\n' "${#PATH}"
~~~

Printing only the **length** is safer for observation than dumping all paths. Real diagnostics may require inspecting entries while weighing privacy/trust.

### Pitfall when appending to PATH

~~~bash
PATH="$PATH:$HOME/.local/bin"
export PATH
~~~

Placed in a startup file and executed repeatedly, this can create **duplicate entries**. If `PATH` starts empty, this concatenation can introduce an empty entry; on many POSIX implementations, an empty `PATH` component implies searching the current directory—a security hazard.

### Do not treat PATH as permanent app config

`PATH` is stored/initialized per shell/launcher/OS. Editing `PATH` in a child does not change the current desktop session or Windows Registry. Editing a config file does not trigger re-resolution in already-running processes.

## 22. Bash pattern to add to PATH without duplicates, clearly scoped

A Bash/POSIX-like pattern with a trusted directory:

~~~bash
# Use only for a trusted directory with proper owner and permissions.
lab_bin="$HOME/.local/bin"

case ":${PATH-}:" in
    *":$lab_bin:"*) ;;
    *) PATH="$lab_bin${PATH:+:$PATH}" ;;
esac
export PATH
~~~

### Explanation

- `case ":$PATH:"` wraps with colons to match **a complete entry**, avoiding confusing `/bin` with `/bin-extra`.
- `${PATH:+:$PATH}` inserts `:` only when `PATH` is non-empty, avoiding an empty entry.
- `export PATH` ensures new children receive the value.
- Re-running when the directory is already in `PATH` avoids adding it again.

### Limitations

This is a lexical check for simple `PATH` entries; it does not canonicalize symlinks or equivalent path spellings. A directory containing special path/list delimiter characters can break the check; production hardening requires strict conventions. Before adding a directory to `PATH`, verify **ownership and that others cannot write to it**. Never prepend a user-writable executable directory to `PATH` for a high-privilege script.

## 23. Adding to profiles requires **idempotency** and session testing

A startup file can be sourced multiple times, e.g., when a login profile sources an interactive config. Therefore, configuration snippets should not:

- Duplicate `PATH` entries on every read.
- Spawn background processes or write heavy logs uncontrolled.
- Write to stdout when SSH/CI commands require clean output.
- Include commands unsafe if run across both interactive and non-interactive contexts.
- Leak secrets into terminal history, shell traces, or repositories.

### Governed change workflow

1. Identify the **shell type** and **session type** needing the configuration.
2. Choose the right file or session/service manager per policy.
3. Back up before editing; keep edits small and easy to roll back.
4. Use only executable/trusted files; never source untrusted files.
5. Test in a separate shell/temporary profile if possible.
6. Open a **new session** of the exact target type to observe; never merely source in the current shell and declare persistence proven.
7. Test child inheritance, duplicate `PATH`, stdout pollution, and independent sessions.
8. Document ownership, scope, and cases where CI/SSH/services use different configuration.

In this hands-on lesson, you do not need to edit personal or real system profiles; simulation is enough to master the mechanics.

## 24. PowerShell has separate language variables and an environment provider

In PowerShell, these two statements are not equivalent:

~~~powershell
$labMode = 'development'
$env:LAB_MODE = 'development'
~~~

- `$labMode` is a **PowerShell variable** scoped to the session/runspace/script/function.
- `$env:LAB_MODE` is an entry in the **PowerShell process's environment**.
- Native executables or child PowerShell processes normally receive `$env:LAB_MODE` when launched, not `$labMode`.
- Neither assignment **automatically saves to User/Machine environment settings** for future sessions.

### Comparison with Bash

| Bash | PowerShell | Meaning |
| --- | --- | --- |
| `LAB_MODE=value` | `$labMode = 'value'` | Language/shell-private variable |
| `export LAB_MODE=value` | `$env:LAB_MODE = 'value'` | Process environment for descendants |
| `unset LAB_MODE` | `Remove-Item Env:LAB_MODE` | Remove environment entry in process |
| `source ./file.sh` | `. ./file.ps1` | Execute code in current scope per shell syntax |
| Bash startup file | PowerShell `$PROFILE` | Code source optionally loaded at startup for matching session type |

Syntax looks analogous, yet **scope, language/runtime, and startup mechanics differ**. Do not copy Bash `export` into PowerShell and expect it to work.

## 25. PowerShell Lab A — Regular variables and environment entries

This lab changes only process variables prefixed with `LAB_`, then restores the previous environment value in `finally`. It does not modify User/Machine settings.

~~~powershell
$old = [Environment]::GetEnvironmentVariable('LAB_PS_EXAMPLE', 'Process')

try {
    $labOnly = 'local-ps'
    $env:LAB_PS_EXAMPLE = 'env-ps'

    Write-Output "PowerShell variable: $labOnly"
    Write-Output "Environment entry: $env:LAB_PS_EXAMPLE"

    if (Get-Command pwsh -ErrorAction SilentlyContinue) {
        & pwsh -NoProfile -NonInteractive -Command @'
Write-Output "Child PowerShell variable: <$($labOnly)>"
Write-Output "Child env: <$env:LAB_PS_EXAMPLE>"
'@
    } else {
        Write-Output 'pwsh not available: child portion skipped'
    }
}
finally {
    if ($null -eq $old) {
        Remove-Item Env:LAB_PS_EXAMPLE -ErrorAction SilentlyContinue
    } else {
        $env:LAB_PS_EXAMPLE = $old
    }
}
~~~

### Prediction/answer

- Current PowerShell prints `local-ps` and `env-ps`.
- Child `pwsh` does not automatically receive `$labOnly`, because that is a parent PowerShell variable.
- Child sees `$env:LAB_PS_EXAMPLE` with value `env-ps` unless the launcher filters variables.
- `-NoProfile` prevents the child from loading a PowerShell profile; it **does not** prevent environment inheritance from the parent.
- `finally` restores the process environment entry to its prior value, but does not remove `$labOnly` in the parent PowerShell session. This lab deliberately demonstrates both variable types; you can use a fresh name or remove `$labOnly` afterward if desired.

### Runtime limits

`pwsh` is the PowerShell 7+ executable. Windows PowerShell 5.1 is typically `powershell.exe`; if testing that edition, adjust the child launcher to match the host and check version. A newly spawned process has its own default scopes; do not infer from a child missing `$labOnly` that global/script-scoped variables in the parent vanished.

## 26. PowerShell scope: Local, Script, Global are not User/Machine environment

A PowerShell script/function has scoping semantics, for example:

~~~powershell
$labScope = 'outer'

function Show-LabScope {
    $labScope = 'inner'
    Write-Output "inside: $labScope"
}

Show-LabScope
Write-Output "after: $labScope"
~~~

In a normal function, assigning locally inside the function does not automatically alter the same-named variable in the calling scope like a reverse environment export.

### Scope modifiers

- `$local:name`: current local scope.
- `$script:name`: script scope.
- `$global:name`: global scope of the PowerShell session/runspace.
- `Set-Variable -Scope ...`: selects a PowerShell variable scope when actually required.

**Do not confuse `global` with machine-wide environment.** `$global:labName` does not become a Windows Machine setting, nor does it automatically appear in an independent process.

### PowerShell dot-sourcing

~~~powershell
. .\trusted-setup.ps1
~~~

Dot-sourcing runs the script in the current scope instead of the separate scope created by a normal invocation. It also executes **code**; only do this with trusted scripts, never as an untrusted data parser.

## 27. PowerShell environment exists at **Process** scope

~~~powershell
$env:LAB_REGION = 'test'
[Environment]::GetEnvironmentVariable('LAB_REGION', 'Process')
~~~

Both show the environment in the current process. Child processes spawned afterward normally inherit the corresponding snapshot.

### Removing a process environment entry

~~~powershell
Remove-Item Env:LAB_REGION -ErrorAction SilentlyContinue
~~~

Do not use `$env:LAB_REGION = ''` and assume **preserving an empty entry** behaves identically in Windows PowerShell 5.1 and all PowerShell 7.x versions: handling of empty/null environment variables varies across versions.

### Not shared back to other shells

A child `pwsh` can set `$env:LAB_REGION` without changing the parent PowerShell's environment. As in Bash, the parent must explicitly read output/config and update itself if needed.

## 28. PowerShell profile: configuration **when starting a matching session**

PowerShell provides the automatic variable `$PROFILE` and profile paths by user/host, typically including `CurrentUserCurrentHost`, `CurrentUserAllHosts`, `AllUsersCurrentHost`, and `AllUsersAllHosts`.

### Read-only inspection

~~~powershell
$PROFILE
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
Test-Path -LiteralPath $PROFILE.CurrentUserCurrentHost
~~~

### Key points

- Profile files can execute **PowerShell code**: never source unreviewed ones.
- Different hosts and PowerShell versions can use different profile paths.
- `pwsh -NoProfile` intentionally **skips loading profiles**, yet still receives the inherited environment.
- PowerShell `ExecutionPolicy`/App Control can affect whether profile scripts run on Windows.
- PowerShell invoked in CI, remoting, scheduled tasks, or services does not necessarily use profiles the way a personal terminal does.
- Editing a profile file does not automatically alter the environment of **already-running processes**.

### Design

If automation depends on a variable, pass it via runner/service configuration or explicit process environment; do not make an interactive profile a hidden dependency of CI.

## 29. Windows User/Machine environment differs from Process environment

On Windows, .NET provides overloads to **read** environment targets:

~~~powershell
[Environment]::GetEnvironmentVariable('LAB_EXAMPLE', 'Process')
[Environment]::GetEnvironmentVariable('LAB_EXAMPLE', 'User')
[Environment]::GetEnvironmentVariable('LAB_EXAMPLE', 'Machine')
~~~

The targets describe different **sources**:

| Target | Typical role on Windows | Impact |
| --- | --- | --- |
| `Process` | Current process's environment block | Can be passed to new children |
| `User` | Account's environment configuration in Windows settings/registry | Can affect future sessions once launchers reload |
| `Machine` | Machine-wide configuration managed by admin/policy | Requires appropriate admin privileges and refresh/session rules |

### Analyze the write API only; do not run it in the lab

~~~powershell
# Illustrates API capable of changing persisted Windows User settings.
# DO NOT run without authorization and a rollback plan:
# [Environment]::SetEnvironmentVariable('LAB_EXAMPLE', 'value', 'User')
~~~

On non-Windows .NET/PowerShell, `User`/`Machine` targets behave differently or are unsupported compared to Windows. Never infer cross-platform semantics from target names.

### Why do old terminals not reflect a changed Windows User setting?

An existing process has its **own environment block**. Updating registry/user settings does not automatically mutate every live process. A launcher/desktop may need to handle change notifications, refresh its environment, or start a new session. Children started from a **parent still holding the old environment** can continue inheriting the old value.

**Core answer:** “Persisted for future sessions” is a conditional promise about **launchers and load times**, not “every open terminal sees it immediately.”

## 30. CMD `set` only changes the current `cmd.exe` environment

In CMD:

~~~bat
set "LAB_CMD=alpha"
echo %LAB_CMD%
~~~

`set "NAME=value"` is a common pattern avoiding accidental trailing spaces in values. If you open a new `cmd.exe` from a launcher that does not inherit the value, the variable will not exist in the new session.

### Effect on a child

~~~bat
set "LAB_CMD=alpha"
cmd /c echo %LAB_CMD%
~~~

In CMD, `%LAB_CMD%` is normally **expanded by the outer calling CMD before** the child parses the command. To verify inheritance without confusion from parent expansion, use proper CMD quoting/escaping and batch context. Do not take the single line above as proof the child read the variable itself.

### Safer observation method

Spawn a child CMD that reads its own environment via controlled syntax, or check via an executable reporting its own process environment. For instance, `set LAB_CMD` in the parent CMD checks only the parent itself.

### Conclusion

`set` does not write to the Windows User/Machine environment. It differs from `setx`.

## 31. CMD `setx` can save for future sessions, but does not update current CMD

Windows provides the `setx` utility to write environment settings to the target/scope it supports. However, that is **persisted configuration**, not `set` in the current CMD.

### Do not use `setx` carelessly

- `setx` does not automatically update the value inside the currently open CMD process.
- Already-running processes' environments do not automatically update.
- There are length limits and version-specific behaviors regarding expansion and `PATH` handling.
- With `PATH`, an improper string concatenation can **lose or corrupt the entire list**.
- Writing `Machine` scope may require admin privileges; corporate policy may forbid it.
- Commands with secrets in arguments can leak through history/process logging.

Therefore, this lesson **does not run `setx`**. When configuring real Windows systems, prefer governed Settings/admin API workflows, back up prior values, confirm User/Machine scope, verify process inheritance in a fresh session, and keep a rollback plan.

## 32. PowerShell Lab B — Comparing three scopes by **reading**, without writing to the registry

In Windows PowerShell/`pwsh`, using a dummy variable name:

~~~powershell
$varName = 'LAB_COMPARE_READONLY'

Write-Output 'Current Process:'
[Environment]::GetEnvironmentVariable($varName, 'Process')

Write-Output 'Current User setting:'
[Environment]::GetEnvironmentVariable($varName, 'User')

Write-Output 'Machine setting:'
[Environment]::GetEnvironmentVariable($varName, 'Machine')
~~~

### Prediction/explanation

- The three results can differ or return `$null`.
- `Process` is what the current process currently holds.
- User/Machine are settings used by the OS when constructing future environments per launcher/policy.
- A value in User/Machine is not guaranteed to appear immediately in Process due to inheritance timing and refresh rules.
- On non-Windows, check .NET behavior: do not treat `$null` as proof “no system configuration exists anywhere.”

**Do not substitute real tokens as test variables.** Use a dummy `LAB_` name and read settings only.

## 33. Comparison table: Bash, PowerShell, and CMD

| Task | Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Assign language/shell variable | `LAB_X=one` | `$labX='one'` | CMD primarily has `set` for environment |
| Pass to child | `export LAB_X=one` | `$env:LAB_X='one'` | `set "LAB_X=one"` |
| Function-local variable | `local LAB_X=one` | Function scope/`$local:labX` | Batch `setlocal` scopes environment within batch |
| Remove environment entry | `unset LAB_X` | `Remove-Item Env:LAB_X` | `set "LAB_X="` |
| Create config for later use | Startup file/launcher/service config | `$PROFILE` or Windows User/Machine settings | Windows settings or `setx` per policy |
| Load code into current shell | `source` or `.` | Dot-sourcing `. .\file.ps1` | CMD `call` has batch-specific semantics |
| Child alters parent env? | Not automatically | Not automatically | Not automatically |

### A note on CMD `setlocal`

`setlocal` in batch limits environment changes within the batch scope; `endlocal` restores per `cmd.exe` semantics. This is **scope control** within batch, not a persistent User setting.

### Do not mix syntaxes

`export LAB_X=one` is not a universal PowerShell command; `$env:LAB_X=one` is not a Bash variable assignment; and `setx` is not “export this session.”

## 34. CI: variables “persisted” on a laptop are not runner config

A CI job is typically launched in its own process tree, on a runner/host/container managed by the CI system. It does not need to read a developer's `~/.bashrc` or PowerShell `$PROFILE`.

### Three config levels to distinguish

- **Step-level:** variables scoped only to one step/command.
- **Job-level:** variables provided by the runner to steps within a job per provider contract.
- **Pipeline/project/organization-level:** config stored in the CI service that can be injected when new jobs start.

Scope and persistence here are **CI provider concepts**, not Bash/PowerShell language scopes.

### GitHub Actions example (illustrative)

~~~yaml
jobs:
  verify:
    runs-on: ubuntu-latest
    env:
      LAB_PROJECT_MODE: ci
    steps:
      - name: Check inherited environment
        shell: bash
        run: |
          printf 'job value=%s\n' "$LAB_PROJECT_MODE"
      - name: Override for one step
        shell: bash
        env:
          LAB_PROJECT_MODE: verify
        run: |
          printf 'step value=%s\n' "$LAB_PROJECT_MODE"
~~~

This example configures **dummy values** and does not alter the runner user's environment or desktop Bash profile. The value in the second step applies only within that step's scope.

### CI persistence does not necessarily mean filesystem persistence

Some CI providers offer ways to pass values to subsequent steps via special output/environment files. That is a **runner protocol**; an `export FOO=bar` inside one step's Bash process is not guaranteed to carry over to an independent step. Always use mechanisms documented by the provider.

## 35. SSH: the remote shell is not automatically your local shell

~~~bash
export LAB_LOCATION='local-machine'
ssh user@remote.example.invalid 'printf "%s\n" "${LAB_LOCATION-unset}"'
~~~

### Do not assume “remote always sees local exports”

By default, SSH does not copy the client's entire local environment into the remote shell. Only configured/permitted variables can be forwarded via `SendEnv`/`AcceptEnv`/`SetEnv` or deployment policy, and the remote launcher may reset the environment.

### Three differences

- The local shell has its own parent/child tree.
- The remote session is initialized by `sshd` and the server's shell under server policy.
- Remote interactive login, non-interactive remote commands, and SFTP subsystems have different startup behaviors.

**Do not run examples against unauthorized hosts.** `remote.example.invalid` is a placeholder. Verify remote behavior through authorized server/SSH config, never by disabling security checks just to force variables across.

### Design approach

For remote automation, use explicit remote configs/arguments or governed environment forwarding; do not expect the remote user profile to match your local laptop.

## 36. Containers: Dockerfile `ENV` does not alter the host environment

Conceptual Dockerfile example:

~~~dockerfile
FROM alpine:3
ENV LAB_MODE=container
CMD ["sh", "-c", "printf '%s\\n' \"$LAB_MODE\""]
~~~

### Separating sources

- Dockerfile `ENV` sets image/default environment configuration for container processes per runtime.
- `docker run --env LAB_MODE=...` can override for a single container invocation.
- `docker exec` can spawn a new process receiving the container environment per runtime policy; it does not necessarily receive `export`s performed inside another interactive shell inside the container.
- Host PowerShell/Bash does not get its environment changed by Dockerfile `ENV`.
- Changing image/container config does not retroactively update already-running processes' environments.

### Kubernetes

Kubernetes Pods can inject environment variables from pod specs, ConfigMaps, or Secrets per configuration. Entries injected into a **container process's environment at creation time** normally do not update mid-flight when a ConfigMap/Secret changes; mounted file mechanisms have separate lifecycle/refresh behavior to evaluate.

### Never bake secrets into images

Never embed credentials in Dockerfile `ENV`, image layers, build logs, or source repositories. Use secret managers/runtime injection with least privilege and auditing; placing secrets in environment variables also carries leakage risks via process inspection/logs.

## 37. Service managers, cron, and schedulers have their own environments

A service running under systemd does not necessarily load `~/.bashrc`. It receives an environment constructed by the system manager, unit configuration, manager state, and process launcher.

Conceptual `systemd` unit file example:

~~~ini
[Service]
Environment=LAB_REGION=service
ExecStart=/usr/local/bin/example-service
~~~

### Notes

- `Environment=` is systemd syntax, not a Bash line.
- `EnvironmentFile=` also has its own parsing rules—**not** arbitrary shell code to `source`.
- Editing a unit file does not automatically update a running service process; deploy/reload/restart per governed procedure.
- Scheduler/cron jobs typically run with a minimal environment and do not read full interactive shell profiles.
- Tools can be invoked by absolute executable path to avoid relying on a login terminal's `PATH`.

### Debugging “works manually, fails as a service”

Ask: under **what identity** does the service run, **what environment** does the launcher provide, what is the working directory, what is `PATH`, and which config file is actually read? Never edit system-wide profiles to patch a service that has explicit configuration.

## 38. WSL: Linux process environments and Windows settings belong to different domains

In WSL, a Bash process follows Linux shell/export semantics; Windows PowerShell has its own environment/settings per the Win32 process model.

### Not identical

- `export LAB_X=foo` inside WSL Bash does not write to the Windows User Registry.
- `$env:LAB_X = 'foo'` in PowerShell does not automatically update an already-running WSL Bash process.
- A Windows parent launching WSL can pass environment entries per interoperability and policy, though mapping has special rules.
- `WSLENV` has specific semantics for bridging environment variables between Windows and WSL per config; do not treat it as a universal export.
- Filesystem paths like `C:\Users\...` and `/mnt/c/...` do not have identical semantics across all processes.

### A thought experiment

If two terminals—one PowerShell, one WSL Bash—are opened independently and each changes `LAB_X`, do they automatically sync with each other? **No.** An explicit bridge, launcher, or configuration source is required.

## 39. The environment is not a structured data store

Ordinary environment entries pass **string name/value pairs**. They do not automatically become Bash associative arrays, PowerShell objects, or typed JSON documents.

### Example

~~~bash
export LAB_TIMEOUT='30'
export LAB_ENABLED='false'
export LAB_OPTIONS='{"retry":3,"strict":true}'
~~~

The child receives **strings**. The application must explicitly parse numbers, booleans, and JSON against a schema, handling invalid values and defaults.

### Do not confuse “variable exists” with “valid value”

- `LAB_TIMEOUT=abc` is still an environment entry.
- `LAB_ENABLED=false` is still a non-empty string; in Bash, `[[ -n "$LAB_ENABLED" ]]` evaluates to true.
- `LAB_OPTIONS` holds JSON text that is unvalidated and could be malformed.
- The environment is normally unsuitable for transporting binary payloads containing NULs or large structures.
- Name/value representation and size limits depend on OS, APIs, and launchers.

### Design approach

Use the environment for a small set of **schema-defined string configs**; complex data belongs in structured config files, service APIs, or IPC with clear validation and permissions.

## 40. Managing persistent configuration without leaking secrets

Not every variable belongs in a shell profile. Common leak vectors:

- Dotfiles accidentally committed/shared.
- Bash history or PowerShell transcripts/command history.
- CI logs, shell tracing, command arguments.
- Process environment inspection with sufficient privileges.
- Container image metadata and build layers.
- Core dumps, crash reports, and debug tooling.

### Grouping

| Data kind | Preferred implementation |
| --- | --- |
| Non-secret preferences like locale, color mode | User profile/settings if needed |
| `PATH`/toolchain directories | Trusted startup/service config, checking order and ownership |
| Service endpoint/feature flag | Per-environment config with schema and rollout control |
| Password/API token/private key | Secret manager, scoped credentials, minimal injection |
| Large JSON/binary | Protected config file/IPC, never stuffed wholesale into env |

### `PATH` hazard

A directory writable by an untrusted user in the `PATH` of a high-privilege process creates binary hijacking risk. Exporting `PATH` does not validate command provenance. Never prepend current directory or user-writable paths to trusted `PATH` in privileged scripts.

### Never source untrusted secrets

A `.env` file becomes shell code if you `source` it, not inert data. For untrusted configs, use a format-specific parser, validate fields, and restrict file write permissions.

## 41. Evidence checklist when a variable “disappears”

Before editing a profile, verify:

| Question | Evidence to collect |
| --- | --- |
| Exact variable name? | Name, case, scope; do not print secret value |
| Who is the parent process? | Launcher, terminal, CI runner, service manager |
| Who is the child process? | Bash, PowerShell, CMD, native app, container process |
| Shell-only or exported? | Bash `declare -p`, child `printenv`; PowerShell `$env:...` |
| Invoked in current shell or child? | `source` vs `bash file`, dot-sourcing vs `& file` |
| Which config file actually loaded? | Startup mode/launcher/profile flags |
| Interactive/login/noninteractive shell? | Invocation mode, startup rules |
| Updated before or after child start? | Timestamps/process ancestry |
| Process holding stale environment? | Registry/profile recently changed, launcher not refreshed |
| Any overrides present? | CI step env, Docker `ENV`, service `EnvironmentFile`, app defaults |
| Empty or unset? | Check existence, avoid misreading default expansions |
| Any filtering policy? | `sudo`, SSH, sandbox, secure launcher, privileged runtime |

### Diagnostic sequence

1. Inspect the variable in the current shell/PowerShell using a dummy `LAB_` name without dumping the full environment.
2. Spawn a separate child to check whether the entry is exported/inherited.
3. Observe a fresh session from the **exact launcher** exhibiting the failure.
4. Inspect saved files/settings and loading mechanisms (whether actually read).
5. Compare scopes/overrides and policies.
6. Fix the right layer: shell value, export attribute, startup config, or service launcher.

## 42. Environment-isolation test to avoid profile interference

On Unix-like systems with the `env` utility, you can launch a child with a narrow environment:

~~~bash
env -i PATH='/usr/bin:/bin' LAB_TEST='clean' \
    /bin/sh -c 'printf "value=%s\n" "$LAB_TEST"'
~~~

### Meaning

`env -i` typically starts a child with an empty environment and adds only the specified entries. It separates “variables inherited from parent” from “variables explicitly supplied” for diagnostics.

### Warnings

- `/usr/bin`, `/bin`, and `/bin/sh` paths can vary across platforms.
- Omitting `HOME`, `LANG`, `TERM`, locale, or app-specific dependencies can alter behavior without being a tool bug.
- A shell may initialize certain internal variables at startup.
- `env -i` **is not a security sandbox**; the child retains the OS permissions of its process identity.
- `env -u NAME` exists in many GNU/BSD variants, though flags are not guaranteed on every POSIX host; verify portability.

## 43. Decision table: how far should the effect reach?

| Goal | Suitable mechanism |
| --- | --- |
| Use a value in current Bash | `LAB_X=value` |
| New Bash children can read it too | `export LAB_X=value` |
| Only one command gets another value | `LAB_X=value command` |
| Only inside a Bash function | `local LAB_X=value`, check inheritance/export separately |
| Load file into current shell | `source`/`.` with a **trusted shell code file** |
| New interactive Bash gets value | Appropriate startup file or launcher env config |
| CI job gets value | CI provider's job/step-level env mechanism |
| Service gets value | Unit/service manager config, then deploy/restart per policy |
| Container gets value | Image/runtime/pod env config, not modifying host |
| PowerShell child process gets it | `$env:LAB_X='value'` |
| Future Windows user sessions | Governed User setting, appropriate launcher refresh |
| Machine-wide Windows per policy | Machine setting/admin policy, never modified via lab commands |
| Storing secrets | Secret manager, scoped runtime injection, never loose dotfiles |

**The answer is not a single command to “persist every variable.”** It lies in identifying **when and which processes must receive the value**.

## 44. Scenario A — `export` then opening another terminal does not show it

**Context:** In terminal A:

~~~bash
export LAB_MODE='dev'
~~~

Terminal B, already open or launched by a desktop launcher that does not inherit terminal A's environment, lacks `LAB_MODE`.

**Cause:** Environment passes **parent → new child** at process creation, not broadcast by username across all sessions.

**Fix:** If only needed in the current terminal, `export` suffices. If needed in new sessions, pick the appropriate startup/launcher config and test from that exact launcher. For services/CI, configure directly in the service/CI instead of personal dotfiles.

**Do not:** Add `sudo`, change file permissions, or conclude `export` “does not work.”

## 45. Scenario B — Bash has the variable, Python/Node child does not see it

**Context:**

~~~bash
LAB_API_BASE='https://example.invalid'
python app.py
~~~

Python calls `os.getenv("LAB_API_BASE")` and gets `None`.

**Primary cause:** The shell variable was not exported. An external Python process cannot read the parent Bash's internal variable table.

**Fix per contract:**

~~~bash
export LAB_API_BASE='https://example.invalid'
python app.py
~~~

Or for a single invocation:

~~~bash
LAB_API_BASE='https://example.invalid' python app.py
~~~

**Do not confuse:** This is a dummy URL, not an invitation to send real network traffic. When the app runs in a separate container/CI process tree, a dedicated environment mechanism is needed.

## 46. Scenario C — Variable inside a function vanishes after return

~~~bash
(
    LAB_COLOR='outer'
    demo() {
        local LAB_COLOR='inner'
        printf '%s\n' "$LAB_COLOR"
    }
    demo
    printf '%s\n' "$LAB_COLOR"
)
~~~

**Explanation:** `local` creates a function binding; once the function returns, that binding ends and lookup reverts to `outer`.

**Do not confuse with export:** If the function uses `export LAB_COLOR`, that marks child propagation for **the applicable binding**. It does not make the local binding persist outside the function.

**Fix per goal:** To return data from a function, use stdout (mindful of command substitution) or clear APIs/parameters; avoid abusing global variables as hidden state.

## 47. Scenario D — Edited `.bashrc`, CI still misses the new PATH

**Context:** On a laptop, interactive Bash finds `mytool`; CI runs `bash -c 'mytool --version'` and reports command not found.

**Possible causes:** The CI runner has its own environment; non-interactive Bash normally does not read `~/.bashrc`, and the tool might not be installed in the runner image.

**Checks:** Runner image/tool version, `command -v mytool`, explicit `PATH` in the job, shell startup mode, executable permissions.

**Fix:** Install dependencies/provision `PATH` in CI config using trusted paths and verify reproducibility. Do not create hidden dependencies on developer dotfiles.

## 48. Scenario E — PowerShell prints `$name`, child `pwsh` does not see it

**Context:**

~~~powershell
$labName = 'hello'
& pwsh -NoProfile -Command 'Write-Output $labName'
~~~

The child lacks the parent's PowerShell variable `$labName`.

**Explanation:** PowerShell variables belong to session/runspace scopes; an external child's environment receives `$env:NAME`, not arbitrary PowerShell variables.

**Fix:**

~~~powershell
$env:LAB_NAME = 'hello'
& pwsh -NoProfile -Command 'Write-Output $env:LAB_NAME'
~~~

`-NoProfile` only skips profile loading; it does not clear inherited environment entries. Labs should use dummy `LAB_NAME` and restore any prior value in long-lived sessions.

## 49. Scenario F — Windows User environment changed, yet old terminal misses it

**Context:** An administrator updated a Windows User environment setting via an authorized workflow; an open PowerShell still prints the old value.

**Explanation:** A process environment is a separate block. Persisted settings do not mutate all running processes. New children of a process **still holding the old value** may continue inheriting the old value.

**Checks:** Compare `[Environment]::GetEnvironmentVariable('NAME','User')` with `'Process'`; identify launcher, refresh/session policy, and overrides.

**Fix:** Refresh the appropriate launcher/session per procedure; do not spam `setx` or recklessly alter Machine settings.

## 50. Scenario G — Two shells in the same container do not share a recent `export`

**Context:** `docker exec` into container A, run `export LAB_REGION=one` in the interactive shell. A second `docker exec` into the same container does not see `one`.

**Cause:** The two exec shells are separate processes, not a parent–child pair that would pass the first interactive shell's value.

**Fix:** Set the variable in the image/runtime/pod spec or explicit invocation environment per policy; do not use an interactive debug shell as a persistent config store.

**Note:** Containers can still share data via volumes/config files, which are explicitly read by apps/launchers rather than auto-synced environment blocks.

## 51. Capstone lab — Predicting three observation points

**Goal:** Compare a shell-only variable, an exported variable, and a value loaded from a **config file existing on disk** across two independent Bash children. Do not edit `~/.bashrc` or system config.

### Self-contained Bash experiment

~~~bash
(
    unset LAB_ALPHA LAB_BETA LAB_GAMMA

    LAB_ALPHA='one'
    export LAB_BETA='two'

    config=$(mktemp) || exit 1
    trap 'rm -f -- "$config"' EXIT
    printf '%s\n' "export LAB_GAMMA='three'" > "$config"

    printf 'child A: '
    bash -c 'printf "A=%s B=%s C=%s\n" \
        "${LAB_ALPHA-unset}" "${LAB_BETA-unset}" "${LAB_GAMMA-unset}"'

    printf 'child B (loads config): '
    bash -c '. "$1"; printf "A=%s B=%s C=%s\n" \
        "${LAB_ALPHA-unset}" "${LAB_BETA-unset}" "${LAB_GAMMA-unset}"' \
        bash "$config"

    printf 'child C (without load): '
    bash -c 'printf "A=%s B=%s C=%s\n" \
        "${LAB_ALPHA-unset}" "${LAB_BETA-unset}" "${LAB_GAMMA-unset}"'
)
~~~

### Fill in the table before checking the answer

| Process | `LAB_ALPHA` | `LAB_BETA` | `LAB_GAMMA` |
| --- | --- | --- | --- |
| Child A | ? | ? | ? |
| Child B loading file | ? | ? | ? |
| Child C not loading file | ? | ? | ? |

### Answer

~~~text
child A: A=unset B=two C=unset
child B (loads config): A=unset B=two C=three
child C (without load): A=unset B=two C=unset
~~~

**Why?**

1. `LAB_ALPHA` in the parent was not exported, so children do not receive it.
2. `LAB_BETA` was exported before all three children spawned.
3. The config file contains `export LAB_GAMMA`, yet only Child B reads/loads that file.
4. Exporting inside Child B does not write `LAB_GAMMA` back into the parent or Child C.
5. `(...)` and trap cleanup ensure the lab does not alter the main shell and removes only its own temporary config.

### Extension challenge

Add `LAB_GAMMA='in-parent'` in the parent without exporting before Child A, then predict why Child B still prints `three` after sourcing the file. Try changing `export` on `LAB_BETA` to an ordinary assignment and observe all three children. Do this only on dummy variables, never touching real secrets.

## 52. Review exercises and answers

The following exercises are designed so learners predict first, explain **scope + inheritance + load time**, and only then check answers. None require altering the registry, real profiles, or someone else's machine. They can be done on paper if Bash/PowerShell/CMD are unavailable.

### Exercise 1 — Shell variable definition

**Question:** In Bash, does `LAB_X=one` automatically make an external executable receive `LAB_X`?

**Answer:** No, unless the variable previously had the export attribute. It is a shell variable; child environments receive only exported entries.

### Exercise 2 — Export is not persistence

**Question:** Does `export LAB_X=one` automatically make an independent terminal opened tomorrow receive the value?

**Answer:** No. Export passes to new children of the process; it does not write a persisted startup setting.

### Exercise 3 — Variable in current shell

**Question:** Bash hasn't exported `LAB_X`, yet `printf '%s' "$LAB_X"` still prints it—is that a contradiction?

**Answer:** No. The current shell has access to its own shell variables; child processes simply do not automatically receive them.

### Exercise 4 — Prefix environment

**Question:** What does `LAB_X=temporary python app.py` normally do?

**Answer:** Passes an environment entry for the `python app.py` invocation without writing that value back to the parent shell, assuming external `python` is launched through a shell supporting the syntax.

### Exercise 5 — Child does not write back

**Scenario:** A Bash child runs `export LAB_X=child` and exits; the parent still has `LAB_X=parent`.

**Answer:** Expected. Process environments are separate; a child cannot mutate its parent's environment block.

### Exercise 6 — Unset and empty

**Question:** How does `unset LAB_X` differ from `export LAB_X=''`?

**Answer:** `unset` removes the binding/entry in the shell context; exporting empty creates an exported variable with an empty value. Applications checking presence can behave differently.

### Exercise 7 — Parameter fallback

**Question:** How do `${LAB_X-default}` and `${LAB_X:-default}` differ when `LAB_X` is empty?

**Answer:** `:-` applies the fallback when unset **or empty**; without the colon it falls back only when unset.

### Exercise 8 — Bash function local

**Question:** Is `local LAB_X=inside` inside a Bash function automatically inherited by an external child?

**Answer:** Not merely because it is local. An export attribute (or explicit environment assignment) is needed for a child process.

### Exercise 9 — Scope and export

**Question:** Can a variable be both function-local and exported?

**Answer:** Yes in Bash when appropriate attributes are set. Binding scope and child propagation are two separate properties.

### Exercise 10 — Source

**Question:** How does `source ./trusted.sh` differ from `bash ./trusted.sh`?

**Answer:** `source` executes code inside the current shell so it can alter shell state; invoking `bash` runs the script in a child process whose changes do not return to the parent.

### Exercise 11 — Subshell

**Scenario:** In Bash `( LAB_X=inside )`, then the parent reads `LAB_X`. Is the parent guaranteed to see `inside`?

**Answer:** No. The change occurred inside a subshell; the parent process is not automatically updated.

### Exercise 12 — Command substitution

**Question:** What data does `result=$(printf 'abc')` normally capture into `result` and what is lost?

**Answer:** It captures stdout text and typically strips trailing newlines of the substitution. It does not automatically bring stderr or variable assignments made inside the child back to the parent.

### Exercise 13 — Pipeline loop

**Question:** Is a variable assigned inside `producer | while read ...` guaranteed to persist after the loop in Bash?

**Answer:** No. Pipeline stages normally run in a subshell; `lastpipe` options/conditions alter behavior. Use input redirection if you need to retain state in the current shell.

### Exercise 14 — Function export

**Question:** Does Bash `export -f demo` make PowerShell/Python understand the `demo` function as structured data?

**Answer:** No. That is a Bash-specific function export, not a portable mechanism across interpreters.

### Exercise 15 — Bash login startup

**Question:** In what order does a Bash login shell normally select a user startup file?

**Answer:** The first readable file among `~/.bash_profile`, `~/.bash_login`, `~/.profile`, after the global profile per Bash rules. It does not read all three user files by default.

### Exercise 16 — Bash interactive non-login

**Question:** Which file does an interactive non-login Bash normally read?

**Answer:** `~/.bashrc` (per Bash startup rules), unless invocation flags/options/configuration alter it.

### Exercise 17 — Noninteractive Bash

**Question:** Does `bash -c '...'` source `~/.bashrc` by default?

**Answer:** Not normally. Non-interactive Bash can conditionally use `BASH_ENV`, and receives exported environment from its parent.

### Exercise 18 — File exists, process lacks variable

**Question:** File `config.sh` contains `export LAB_X=value`, but a new Bash does not load it. Will it definitely see `LAB_X`?

**Answer:** No. A file existing on disk differs from startup/launcher/application actually reading and applying it.

### Exercise 19 — `.bash_profile` and `.profile`

**Question:** When `~/.bash_profile` is readable, does login Bash automatically continue to read `~/.profile`?

**Answer:** Not via the standard user startup selection chain, unless code inside the earlier file explicitly sources the later one.

### Exercise 20 — Re-sourcing a file

**Question:** Why can a line like `PATH="$PATH:$HOME/bin"` in a profile create duplicate entries?

**Answer:** Repeatedly sourcing the file appends the same path each time. Check for existing entries/idempotency and avoid empty `PATH` components.

### Exercise 21 — PATH separator

**Question:** What are the standard `PATH` entry separators on POSIX and Windows?

**Answer:** POSIX normally uses `:`; Windows normally uses `;`. Different from the directory separator.

### Exercise 22 — Empty PATH

**Question:** Why must concatenating `"$HOME/bin:$PATH"` when `PATH` is empty be handled carefully?

**Answer:** It can introduce an empty component or alter command lookup unexpectedly. Use a conditional separator and trusted directories.

### Exercise 23 — PATH and security

**Question:** Should a user-writable directory be placed ahead of `/usr/bin` in `PATH` for a privileged script?

**Answer:** No. It creates the risk of the process invoking an untrusted replacement executable.

### Exercise 24 — PowerShell variable

**Question:** Does `$labMode='dev'` automatically create `$env:LAB_MODE`?

**Answer:** No. PowerShell variables and process environment entries are distinct.

### Exercise 25 — PowerShell environment

**Question:** Does `$env:LAB_MODE='dev'` normally pass to a native child?

**Answer:** Yes, if the child is launched afterward and the launcher does not filter/override the environment.

### Exercise 26 — PowerShell function scope

**Question:** Does `$local:labValue` or a function assignment automatically save to the User environment?

**Answer:** No. That is PowerShell variable scope, distinct from Windows User/Machine environment targets.

### Exercise 27 — PowerShell profile

**Question:** Does `pwsh -NoProfile` always strip environment entries inherited from the parent?

**Answer:** No. It prevents loading PowerShell profile code; it does not erase inherited process environment.

### Exercise 28 — Windows User settings

**Question:** Can `[Environment]::GetEnvironmentVariable('X','User')` and `'Process'` differ?

**Answer:** Yes. Persisted User settings and the current process environment block can differ due to load timing, launchers, and overrides.

### Exercise 29 — CMD set

**Question:** Is `set "LAB_X=one"` in CMD equivalent to writing a Windows User setting?

**Answer:** No. `set` alters the current `cmd.exe` environment and child processes via inheritance.

### Exercise 30 — CMD setx

**Question:** Why not use `setx PATH ...` as the default way to edit `PATH` in the lab?

**Answer:** `setx` writes persisted settings for future contexts rather than the current process, and has limits/risks around expansion, length, and overwriting `PATH`. Policy, backup, and rollback are required.

### Exercise 31 — CI variables

**Question:** Does `export LAB_X=foo` in CI step A's Bash process automatically appear in an independent CI step B?

**Answer:** Not guaranteed. Use job/step environment config or value-sharing mechanisms supported by the CI provider.

### Exercise 32 — SSH remote

**Question:** Does local Bash `export LAB_X=one` make a remote SSH command always see `LAB_X`?

**Answer:** No. SSH only forwards variables per specific config/policy; the remote session has its own launcher/environment.

### Exercise 33 — Dockerfile ENV

**Question:** Does Dockerfile `ENV LAB_X=one` change `$env:LAB_X` in the Windows PowerShell host?

**Answer:** No. It configures default environment for container runtime/image contexts, not host process environments.

### Exercise 34 — Docker exec shells

**Scenario:** One `docker exec -it ... sh` exports a variable; another exec shell does not see it. Is the container broken?

**Answer:** Not necessarily. Two independent shells are not parent–child, so they do not share process environment updates.

### Exercise 35 — systemd

**Question:** Does a service unit setting `Environment=LAB_X=foo` need the user's `~/.bashrc`?

**Answer:** No. systemd supplies environment per unit/manager configuration; its syntax and lifecycle differ from shell startup files.

### Exercise 36 — WSL

**Question:** Does `export LAB_X=foo` inside WSL Bash directly modify the Windows User Registry environment?

**Answer:** No. WSL Linux process environment and Windows persisted user settings belong to separate domains.

### Exercise 37 — Secrets in profiles

**Question:** Should an API token be written directly into `~/.bashrc` and committed with dotfiles?

**Answer:** No. Use a secret manager/scoped injection, proper access controls, and logging policy; avoid placing secrets in repos/profiles/history.

### Exercise 38 — Structured data

**Question:** Does `export LAB_ENABLED=false` mean Boolean false in Bash `[[ -n "$LAB_ENABLED" ]]`?

**Answer:** No. `false` is a non-empty string, so `-n` evaluates to true. Apps must parse types explicitly.

### Exercise 39 — Variable gone after reboot

**Scenario:** You exported `LAB_X` in an interactive terminal, rebooted, and the variable vanished. Is that a bug in `export`?

**Answer:** No. `export` does not persist; future processes need proper settings/startup/launcher configuration.

### Exercise 40 — Diagnostic workflow

**Task:** List six items to check when a terminal sees `LAB_X` but CI/service does not.

**Answer:** (1) OS/shell/launcher, (2) shell-only vs exported variable, (3) process tree and launch timing, (4) login/interactive/noninteractive startup mode, (5) which config file/settings actually loaded, (6) CI/service/container overrides and security policy. Do not print secret values or edit profiles blindly.

## 53. Post-lab verification checklist

- [ ] I distinguish current-shell variables, exported variables, and configuration sources on disk.
- [ ] I do not use the word “local” to refer to every unexported variable.
- [ ] I understand Bash `local` limits function scope.
- [ ] I know scope and export attributes are independent.
- [ ] I can predict which children see shell-only variables.
- [ ] I know a parent can read its own variables even when unexported.
- [ ] I know exported environments propagate parent → new child.
- [ ] I do not assume a child can alter its parent's environment.
- [ ] I know already-running siblings do not auto-update when the parent mutates a variable.
- [ ] I distinguish `VAR=value`, `export VAR=value`, and `VAR=value command`.
- [ ] I use `unset` when removing a variable rather than assigning an empty value.
- [ ] I know `${VAR-x}` differs from `${VAR:-x}` when the value is empty.
- [ ] I do not treat `source` as a harmless data parser.
- [ ] I only source shell code from trusted sources.
- [ ] I know `bash file.sh` normally does not modify the current shell.
- [ ] I can explain the effects of `(...)` subshells and command substitution.
- [ ] I understand Bash pipeline loops can run inside a subshell.
- [ ] I do not use Bash `export -f` as a portable config interface.
- [ ] I understand exported values are normally strings, not objects/Booleans.
- [ ] I can distinguish unset, set-empty, and set-nonempty entries.
- [ ] I understand “persisted” means a source loaded later, not retroactively.
- [ ] I know a config file existing does not guarantee a process loaded it.
- [ ] I know shell startup files depend on login/interactive mode.
- [ ] I know interactive non-login Bash normally reads `.bashrc`.
- [ ] I know login Bash picks user startup files in a specific order.
- [ ] I know non-interactive Bash does not auto-read `.bashrc` like an interactive shell.
- [ ] I recognize code-injection risks via `BASH_ENV`/startup files.
- [ ] I know a `.env` file is not auto-loaded by every runtime.
- [ ] I do not edit real dotfiles before verifying in a sandbox/temporary profile.
- [ ] I verify persistence with a fresh session of the right type/launcher.
- [ ] I add `PATH` entries idempotently when required.
- [ ] I avoid empty `PATH` entries and untrusted directories.
- [ ] I understand `PATH` changes in a child do not affect the parent.
- [ ] I distinguish Bash `LAB_X` and PowerShell `$labX`/`$env:LAB_X`.
- [ ] I know PowerShell `$global:name` differs from Machine environment settings.
- [ ] I know PowerShell `$PROFILE` has multiple scopes/hosts.
- [ ] I understand `pwsh -NoProfile` does not clear inherited environment.
- [ ] I know `$env:LAB_X` affects the process, not automatically saving to User/Machine.
- [ ] I distinguish PowerShell `Remove-Item Env:...` from assigning an empty value.
- [ ] I read Process/User/Machine settings when distinguishing sources.
- [ ] I do not write to the Windows registry to test a lab that needs no real persistence.
- [ ] I know a persisted Windows User setting is not guaranteed to enter running processes.
- [ ] I know CMD `set` only changes process environment.
- [ ] I understand the risks of `setx` regarding `PATH` and secrets.
- [ ] I distinguish CMD `setlocal` from User/Machine settings.
- [ ] I know one CI step does not automatically inherit exports from another step.
- [ ] I use the CI provider's proper env/config mechanisms.
- [ ] I do not expect local exports to be sent over SSH by default.
- [ ] I know Dockerfile `ENV` does not alter the host's environment.
- [ ] I know two independent `docker exec` shells do not share `export`s.
- [ ] I do not assume services/cron auto-read my interactive Bash profile.
- [ ] I distinguish systemd `EnvironmentFile=` from shell `source`.
- [ ] I do not confuse WSL Bash environment with Windows User Registry.
- [ ] I do not store secrets directly in dotfiles, repositories, or image metadata.
- [ ] I do not dump full `env`/tokens into CI logs for diagnostics.
- [ ] I check process tree, startup mode, overrides, and load timing.
- [ ] I distinguish missing export from un-loaded configuration errors.
- [ ] I know how to roll back a faulty startup config without widening permissions.
- [ ] I can explain all three results in the capstone lab.

## 54. Takeaways

**There are three distinct questions:** “In what scope can a variable be referenced?”, “Is the variable placed into a new child process's environment?”, and “Is the configuration source saved to be reloaded by a future session?”. In Bash, `LAB_X=foo` normally creates a shell variable; `export LAB_X=foo` allows children to receive the environment entry; `local LAB_X=foo` controls bindings inside a function. `VAR=value command` supplies a value for a single invocation. A child mutating a variable cannot write back to the parent's environment; `source` is executing code in the current shell rather than persistence.

**Persisted configuration must be loaded at the right moment.** `~/.bashrc`, `~/.bash_profile`, or `~/.profile` take effect only according to Bash startup mode and actual file contents. Non-interactive scripts/CI/services/SSH have their own launchers and do not automatically carry personal terminal dotfiles. A file remaining on disk does not prove a process loaded it; an export active in the current process does not prove independent terminals or running processes will receive the value.

**On PowerShell and Windows, do not mix scopes.** `$labX` is a PowerShell variable in session/runspace scope, `$env:LAB_X` is a process environment entry, and `$PROFILE` or Windows User/Machine settings are configuration mechanisms for their respective contexts. CMD `set` likewise affects only the current environment, whereas `setx` writes persisted settings and poses risks when altering `PATH`; it should not be a default lab operation. Changing a Windows persisted setting does not auto-update all live processes.

**Automation environments need explicit contracts.** CI jobs, services, containers, WSL, and SSH each have their own process trees, startup rules, configuration sources, and policies. A variable can appear on a laptop yet be absent in CI with no bug in `export`: the runner is not a child of that terminal. Configure dependencies directly on the job/service/runtime, test in the real process, and avoid interactive profile dependencies.

**Security goes hand in hand with correctness.** Never source untrusted files, never print full environments/secrets, never place untrusted executable directories ahead of trusted `PATH`, and never put tokens into profiles/images/CI logs. For persistent configuration, apply backups, review, idempotency, fresh-session testing of the proper type, and rollback. The capstone lab highlights a key fact: **Child B sees `LAB_GAMMA` not because the file propagated itself, but because Child B actually read that file.** Understanding load timing and process boundaries makes Bash/PowerShell automation portable, secure, and far easier to troubleshoot.
