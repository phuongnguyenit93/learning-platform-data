# BASH_ENV in Non-Interactive Bash Sessions

## 1. Why Can the Same Bash Command Behave Differently Between a Terminal and CI?

Suppose you declared a helper function in <code>~/.bashrc</code>:

~~~bash
say_hello() {
    printf 'Hello from Bash\n'
}
~~~

When you open an interactive Bash terminal, the function is usable. Yet when running:

~~~bash
bash -c 'say_hello'
~~~

you may receive:

~~~text
bash: line 1: say_hello: command not found
~~~

That is not necessarily a `PATH` bug or a misspelled function name. **An ordinary non-interactive Bash does not automatically read <code>~/.bashrc</code> the way interactive Bash does.** It has its own startup rules; the environment variable **<code>BASH_ENV</code>** can specify a file for Bash to read and execute *before* running the assigned script or command.

Conceptual example:

~~~bash
BASH_ENV='/absolute/path/to/noninteractive-init.bash' bash -c 'say_hello'
~~~

If that file defines <code>say_hello</code>, the child Bash can use the function right inside the <code>-c</code> snippet without modifying <code>~/.bashrc</code>.

This lesson belongs to the **Startup Configuration** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module builds mastery over the command-line environment: shells, paths, quoting, environment variables, stdin/stdout/stderr, pipelines, exit codes, processes, and scripts; practicing `PATH` configuration, Bash automation, and distinguishing Bash from PowerShell. In this context, <code>BASH_ENV</code> sits at the intersection of **startup files**, **inherited environment variables**, **process scope**, and **automation script security**.

**Learning Objectives:**

1. Understand when Bash reads <code>BASH_ENV</code> and how it differs from <code>~/.bashrc</code>, profiles, and <code>ENV</code>.
2. Know how to declare/export <code>BASH_ENV</code> for the right process, choose safe paths, and verify configuration sources.
3. Distinguish the effect of <code>source</code> on a child shell from modifying the parent shell's environment.
4. Avoid repeated startup issues in nested Bash, CI scripts, cron, or <code>bash -c</code> calls.
5. Recognize when exceptions such as invoked-as-<code>sh</code>, POSIX mode, privileged execution, and SSH cause different behavior.
6. Design a minimal initialization file that does not depend on a TTY, is testable, and does not pollute stdout.
7. Diagnose "works in terminal, fails in automation" commands using safe inspection commands.

## 2. What Is BASH_ENV?

<code>BASH_ENV</code> is an **environment variable that Bash may inspect when launching in non-interactive mode**. When Bash is invoked with ordinary Bash behavior, it checks this variable and uses the expanded value as a **filename to read and execute** before the main script/command body.

Flow diagram:

~~~mermaid
flowchart TD
    A["Parent process launches Bash"] --> B["Bash initializes"]
    B --> C{"Non-interactive Bash, applicable startup mode?"}
    C -->|Yes| D{"Is BASH_ENV in environment and specifying a file?"}
    D -->|Yes| E["Read/execute BASH_ENV file in new Bash"]
    D -->|No| F["No BASH_ENV file to load"]
    C -->|No| G["Apply startup rules of another mode"]
    E --> H["Run bash -c / main script"]
    F --> H
    G --> H
~~~

Intuitively, Bash behaves similarly to running:

~~~bash
# CONCEPTUAL MODEL ONLY, not literal Bash injected code:
if [[ -n ${BASH_ENV-} ]]; then
    . "$BASH_ENV"
fi
~~~

Key points:

- The file's contents execute **inside the new Bash's environment**, much like <code>source</code>/<code>.</code>, rather than as an executable running in a separate process just because it is a startup file.
- The loaded file can **define functions, set variables, alter PATH, set shell options, print messages, or invoke external commands itself**.
- Those effects occur *before* the <code>bash -c</code> command or main script and can alter its outcome.
- **Bash does not use PATH to search for the filename in <code>BASH_ENV</code>.** Therefore, use an explicit path, preferably an absolute path to a trusted file.
- Loading the file does not require the startup file to have an executable bit or its own shebang: it is shell code **read** by Bash.

> **Scope:** This mechanism applies to Bash in appropriate startup modes. It is not a universal standard across all <code>sh</code> implementations, not a default PowerShell feature, and does not replace every type of startup file.

### 2.1. What Does "Non-Interactive" Mean?

An **interactive** shell normally reads commands from a user and manages prompts/job control in interactive mode. **Non-interactive Bash** usually runs commands passed with <code>-c</code> or the contents of a script.

~~~bash
bash -c 'printf "One command\n"'
bash './job.sh'
~~~

Inside a running Bash, check the interactive flag using the special variable <code>$-</code>:

~~~bash
case $- in
    *i*) printf 'interactive\n' ;;
    *)   printf 'non-interactive\n' ;;
esac
~~~

A shell **whose stdin is a TTY** is not automatically interactive, and a shell running a script can have stdout attached to a terminal while still being non-interactive. The <code>-i</code> flag when invoking Bash requests interactive mode; that is a **different mode** with a different set of startup rules.

### 2.2. BASH_ENV Is a Path to a Script, Not a Command List

A valid usage:

~~~bash
BASH_ENV='/opt/project/config/bash-env.bash' bash -c 'printf "ready\n"'
~~~

Do not write:

~~~bash
# Wrong intent: Bash interprets this string as a FILENAME,
# not as startup commands to execute.
BASH_ENV='export PATH=/some/path'
~~~

The value of <code>BASH_ENV</code> is used by Bash to identify a **file**. If you need to execute multiple initialization commands, put them in a controlled shell file and point <code>BASH_ENV</code> to that file.

### 2.3. How Does This Model Differ from Manual `source`?

When you write:

~~~bash
source './setup.bash'
bash -c '...'
~~~

the setup file runs in the **calling shell**, and the child Bash created afterward can inherit **exported variables**, without automatically inheriting all local shell variables and unexported functions.

Conversely, when <code>BASH_ENV</code> is **passed to the child Bash**, the child Bash itself loads the file in its own environment. Thus, functions in the file can exist in the child shell without needing to export functions from the parent shell.

## 3. Startup Rules: Where Does BASH_ENV Fit?

Four dimensions must be distinguished:

1. **Interactive or non-interactive?**
2. **Login or non-login shell?**
3. **Invoked under the name Bash or <code>sh</code>, with or without POSIX mode?**
4. **Are there exceptions from remote shells, privileged mode, or runtime configuration?**

### 3.1. Common Reference Table

| Invocation / context | Startup files usually involved | Does BASH_ENV play a role? |
| --- | --- | --- |
| Interactive login Bash | <code>/etc/profile</code> and user profiles per Bash rules | Not the primary mechanism of this session |
| Interactive non-login Bash | <code>~/.bashrc</code> when permitted and present | Not the primary mechanism of this session |
| <code>bash -c '...'</code> (ordinary Bash mode, non-interactive) | File pointed to by <code>BASH_ENV</code> when eligible | **Yes** |
| <code>bash ./script.sh</code> (non-interactive) | File pointed to by <code>BASH_ENV</code> when eligible | **Yes** |
| <code>bash -i -c '...'</code> | Interactive Bash rules, typically <code>~/.bashrc</code> | Does not apply by default like non-interactive |
| Bash invoked as <code>sh</code> | <code>sh</code> compatibility rules | Do not assume BASH_ENV is read |
| Bash POSIX mode | POSIX mode's own startup rules and <code>ENV</code> for interactive shells | Does not use BASH_ENV per ordinary Bash-mode rules |
| Script run with <code>dash</code> or another <code>sh</code> | Rules of the actual shell | No guarantee of using BASH_ENV |

This table is practical guidance, **not an exhaustive table for every combination of flags/OS**. Non-interactive **login** Bash may also be subject to profile rules; Bash invoked via an SSH/rsh daemon has a special startup exception. To be certain, verify the **executable, argv, actual mode, and version**, then test.

### 3.2. Non-Interactive Does Not Automatically Read `~/.bashrc`

~~~bash
bash -c 'printf "hello\n"'
~~~

In ordinary non-interactive Bash, <code>~/.bashrc</code> is not loaded simply because the file exists. Therefore, aliases, functions, or `PATH` entries declared only in <code>~/.bashrc</code> may not appear.

Do not fix this by having every script <code>source ~/.bashrc</code>. That file may contain prompts, <code>stty</code>, <code>tput</code>, shell option changes, interactive plugins, or unintended output. Separate **minimal batch configuration** from interactive user configuration.

### 3.3. A Login Shell Does Not Mean an Interactive Shell

A Bash process can be invoked with a login option yet execute a command from <code>-c</code>. It can be affected by login profile startup mechanisms **and** non-interactive Bash's `BASH_ENV` reading conditions, depending on the actual mode.

Do not claim "if <code>--login</code> is present, BASH_ENV definitely won't apply" or vice versa. When debugging, check <code>$-</code>, <code>shopt login_shell</code> (Bash), loaded startup files, and actual environment variables.

### 3.4. SSH and Remote Shells Have Exceptions

Bash has special logic when it detects it is run non-interactively by certain remote shell daemons: under conditions documented by Bash, it may read <code>~/.bashrc</code> even when non-interactive. When invoked under the name <code>sh</code>, this behavior differs.

Therefore, **do not deduce BASH_ENV policy merely from <code>ssh host 'cmd'</code>**. The SSH client/server, remote account configuration, login shell, and how the daemon launches all matter. Use a small probe on the remote to confirm before relying on startup side effects.

## 4. Shell Variables vs Environment Variables: BASH_ENV Must Be Passed to Child Processes

A child Bash sees only variables that the launcher passes through the **environment**. Setting a variable only in the parent shell without exporting may not suffice:

~~~bash
BASH_ENV='/absolute/path/to/setup.bash'
bash -c 'printf "hello\n"'
~~~

This is a **shell variable** in the caller; if it does not yet have the export attribute, the child will not automatically receive it. Note that if <code>BASH_ENV</code> was previously exported, a new assignment can retain the export attribute. To experiment accurately, use a clean process/session or check with <code>export -p</code>.

### 4.1. Safe Approach: Per-Invocation Environment Assignment

~~~bash
BASH_ENV='/absolute/path/to/setup.bash' \
    bash -c 'printf "Command executed\n"'
~~~

The assignment syntax sets the **environment for the invoked child Bash command**, without permanently altering <code>BASH_ENV</code> for every subsequent process.

This generally suits tests, CI, or a scoped build step.

### 4.2. Exporting for Subsequent Child Invocations

~~~bash
export BASH_ENV='/absolute/path/to/setup.bash'

bash -c 'printf "First child\n"'
bash -c 'printf "Second child\n"'
~~~

Each child Bash within environment inheritance scope has the opportunity to read the `BASH_ENV` file, not just the first one.

When no longer needed:

~~~bash
unset BASH_ENV
~~~

<code>unset</code> removes the variable from the current shell and environments created from it thereafter. **It does not retroactively alter the environment** of already-running child processes.

### 4.3. Verifying the Value Actually Passes Through the Environment

From the caller, this command can inspect the value passed via the environment:

~~~bash
env | grep '^BASH_ENV='
~~~

<code>env</code> lists the current environment; note that the environment may contain **secrets**. Do not paste full <code>env</code> output into tickets/CI logs. To inspect just that variable inside the current Bash:

~~~bash
printf 'BASH_ENV=<%s>\n' "${BASH_ENV-}"
~~~

However, printing a shell variable's value **does not prove it is exported**; distinguish the two.

## 5. How Is the Value of BASH_ENV Processed?

Bash takes the value from the environment, performs expansion steps per Bash rules, and uses the result as the **filename to read**. There is no `PATH` search for that filename.

### 5.1. Absolute Paths Are a Good Default for Automation

~~~bash
BASH_ENV='/opt/app/config/noninteractive.bash' bash -c ':'
~~~

Benefits:

- Independent of the job's current working directory.
- Cannot accidentally point to a file with the same name in an untrusted directory.
- Easier to control owner/permissions and review.
- Logs/diagnostics can identify the exact loaded file.

The example path need not exist on your machine; the hands-on section later uses a file created in a temporary directory under your control.

### 5.2. `PATH` Is Not Used to Locate the BASH_ENV Filename

If a directory in `PATH` contains <code>setup.bash</code>, the following command **does not mean** Bash will find that file via `PATH`:

~~~bash
BASH_ENV='setup.bash' bash -c 'printf "hello\n"'
~~~

A relative name, if used, is interpreted relative to the process's working directory at startup (and may undergo expansion per Bash rules), **not executable lookup via PATH**.

If <code>setup.bash</code> in the current working directory can be modified by others, loading it automatically poses a security risk.

### 5.3. Tilde `~` and Variable Expansion in the Value

Bash expands the value of <code>BASH_ENV</code> according to the rules applicable to startup files. In practice, you may encounter paths containing components such as <code>$HOME</code> or a leading <code>~</code>.

**Do not turn an untrusted string into shell code to guess expansion results.** For CI and system services, pass an **absolute path already resolved by a trusted launcher**. This is easier to verify than relying on multiple layers of quoting/expansion.

### 5.4. What If the File Does Not Exist or Is Unreadable?

If <code>BASH_ENV</code> points to a wrong or unreadable file, exact outcomes can vary by Bash version/startup mode and file condition. Do not assume you can use it as an "optional file that is always silently ignored."

For reliable initialization, verify the file in the launcher before invoking child Bash, or create an explicit startup file per configuration procedures. In testing, inspect Bash's **stderr and exit status**, not only the main script's stdout.

## 6. Distinguishing Easily Confused Mechanisms

| Mechanism | Who loads it? | Typical purpose |
| --- | --- | --- |
| <code>~/.bashrc</code> | Interactive non-login Bash per rules | Aliases, prompt, completion, user configuration |
| <code>/etc/profile</code> and user profiles | Login Bash per rules | Login setup and session environment |
| <code>BASH_ENV</code> | Eligible non-interactive Bash when variable is in environment | Minimal initialization before script/<code>-c</code> |
| <code>ENV</code> | Certain POSIX/interactive shells per their own rules | Startup for compatible interactive shells |
| <code>source file</code> / <code>. file</code> | Current shell when code directly requests it | Load code in the same shell |
| <code>export VAR=value</code> | Current shell | Pass variable via environment to children |
| <code>bash --rcfile file</code> | Interactive Bash when applicable | Select startup file instead of <code>~/.bashrc</code> |
| <code>PATH</code> | Shell/exec lookup | Find program names, **not BASH_ENV files** |

**Key point:** <code>PATH</code> helps locate executables; <code>BASH_ENV</code> specifies an initialization file for non-interactive Bash. One variable is **data specifying a file path**, while the other is a **list of directories for finding programs**. They can interact (the startup file can modify `PATH`), but they do not substitute for each other.

## 7. Lab: Observing Bash Load BASH_ENV Before `bash -c`

The following hands-on examples are for **Bash on Linux/macOS or a suitable Unix environment**. They only create files inside a **dedicated temporary directory** and spawn child Bash; they do not modify <code>~/.bashrc</code> or system config.

### 7.1. Creating the Startup File in a Temporary Directory

~~~bash
lab_dir=$(mktemp -d) || exit 1
init_file="$lab_dir/startup.bash"

cat > "$init_file" <<'BASH_INIT'
# File loaded by BASH_ENV; do not print business data to stdout.
printf 'BASH_ENV loaded: BASHPID=%s\n' "$BASHPID" >&2

lesson_greet() {
    printf 'Hello from lesson_greet\n'
}

LESSON_COLOR='blue'
BASH_INIT

printf 'Startup file: %s\n' "$init_file"
~~~

Notice the quotes in <code>&lt;&lt;'BASH_INIT'</code>: they prevent the shell **creating the file** from expanding <code>$BASHPID</code> or other variables prematurely. The startup-load log line goes to **stderr**, while the function <code>lesson_greet</code> and variable <code>LESSON_COLOR</code> will exist in the Bash that **loaded the file**.

The path is created with <code>mktemp -d</code>, so there is no need to hardcode someone else's directory. On some systems <code>mktemp</code> has differing options; this example uses the common <code>-d</code> form on Linux/macOS.

### 7.2. With BASH_ENV: The Function Is Loaded

~~~bash
BASH_ENV="$init_file" bash -c '
    lesson_greet
    printf "LESSON_COLOR=%s\n" "$LESSON_COLOR"
'
~~~

Expected output in an eligible non-interactive Bash:

~~~text
BASH_ENV loaded: BASHPID=<child-shell-pid>
Hello from lesson_greet
LESSON_COLOR=blue
~~~

This ordering shows **the startup file runs before** the <code>-c</code> body. The actual PID will vary per machine. Because the first line is on stderr, when stdout and stderr are redirected separately it does not mix with primary data.

### 7.3. Without Passing BASH_ENV: The Function Does Not Appear Automatically

To avoid inheriting <code>BASH_ENV</code> from the caller environment when comparing, you can specify an **empty** value for the child Bash:

~~~bash
BASH_ENV= bash -c '
    if declare -F lesson_greet >/dev/null; then
        printf "Function exists\n"
    else
        printf "Function missing\n"
    fi
'
~~~

Unless another mechanism predefines the function, Bash prints <code>Function missing</code>. The example uses <code>declare -F</code>, a Bash builtin, avoiding calling a nonexistent command just to test.

**Note:** with <code>BASH_ENV=</code>, the variable may still exist in the environment with an **empty value**. This is not strictly identical to <code>unset BASH_ENV</code>, though both normally leave Bash with no startup filename to load in this situation.

### 7.4. Using `bash script.sh` Also Loads the File

Create a short script in the same temporary directory:

~~~bash
job_file="$lab_dir/job.sh"

cat > "$job_file" <<'BASH_JOB'
#!/usr/bin/env bash
lesson_greet
printf 'SCRIPT_COLOR=%s\n' "$LESSON_COLOR"
BASH_JOB

BASH_ENV="$init_file" bash "$job_file"
~~~

If Bash is launched non-interactively and reads <code>BASH_ENV</code>, the function is already available before the main script calls it. No <code>source</code> is needed inside <code>job.sh</code> for this test.

### 7.5. Cleaning Up Lab Files Intentionally

After inspecting, you may clean up **only the temporary directory you created**. Do not run recursive deletion commands with unverified variables. This lesson does not require running an automated cleanup command; if cleaning up, verify the value of <code>lab_dir</code> first and delete only files you created per test machine policy.

## 8. Timing Order: BASH_ENV Before the Main Script

Suppose the startup file sets <code>LESSON_COLOR=blue</code> and the main script prints that variable. Reading `BASH_ENV` **occurs during Bash's startup phase**, before Bash starts executing the body of <code>-c</code> or the script.

This explains several situations:

- Startup file contains <code>exit</code>: Bash may terminate **before** the main script runs.
- Startup file calls a missing external executable: it may print an error right at startup.
- Startup file alters `PATH`: command lookup in the main script uses the modified `PATH`.
- Startup file sets shell options: the main script may run under unexpected <code>nounset</code>, <code>errexit</code>, or <code>pipefail</code> conditions.
- Startup file prints to stdout: CLI output can appear before the JSON/CSV the main script intends to produce.
- Startup file defines functions: the main script can use those functions in the same Bash process.

### 8.1. BASH_ENV Does Not Modify the Parent Shell

Example startup file:

~~~bash
export LESSON_FEATURE='enabled'
cd /tmp || return 1
~~~

If this file is loaded by a child Bash, the variable and current working directory take effect in the **child Bash**; the outer calling shell **does not automatically change its cwd**.

On Unix, a child process cannot directly alter its parent's environment/cwd just using <code>export</code> or <code>cd</code>. To pass results back, use output, files, or IPC with an explicit contract.

**Warning:** do not put <code>cd /tmp</code> into a production `BASH_ENV` arbitrarily. It causes scripts using relative paths to run from an unexpected directory, risking reading or writing the wrong files.

### 8.2. Which Variables Travel to Subsequent Child Programs?

If the startup file contains:

~~~bash
UNEXPORTED_FLAG='local-only'
export EXPORTED_FLAG='child-visible'
~~~

then:

- <code>UNEXPORTED_FLAG</code> can be read by the main Bash process, but **is not automatically placed into the environment** of external commands.
- <code>EXPORTED_FLAG</code> has the export attribute and is passed to children created afterward (unless a launcher filters/alters variables).
- Shell variables of the parent Bash **do not automatically travel backward** from the non-interactive child Bash.

Distinguishing **existing in the shell** from **being exported to child processes** is crucial when configuring build tools, `PATH`, and credentials.

## 9. Nested Bash: BASH_ENV Can Run Repeatedly

Suppose Bash A has <code>BASH_ENV</code> exported and runs Bash B; then Bash B in turn runs Bash C:

~~~mermaid
flowchart TD
    A["Caller has BASH_ENV in environment"] --> B["Bash B starts"]
    B --> BI["B loads startup file"]
    BI --> C["B runs bash -c ..."]
    C --> D["Bash C starts, inherits BASH_ENV"]
    D --> DI["C loads startup file again"]
    DI --> E["C runs main script"]
~~~

Each **newly started** Bash instance can read `BASH_ENV` again. It is not the same Bash process loading the same file repeatedly; the issue is **multiple child Bash instances inheriting the same variable**.

### 9.1. Experiment Counting Load Invocations

Replace the temporary startup file with:

~~~bash
cat > "$init_file" <<'BASH_INIT'
printf 'startup in BASHPID=%s\n' "$BASHPID" >&2
BASH_INIT

BASH_ENV="$init_file" bash -c '
    printf "outer bash BASHPID=%s\n" "$BASHPID"
    bash -c '\''printf "inner bash BASHPID=%s\n" "$BASHPID"'\''
'
~~~

You will typically see two startup messages on stderr, corresponding to **two distinct non-interactive Bash processes**. The quoting sequence <code>'\''</code> embeds a single quote inside a shell single-quoted string; it illustrates why nested <code>bash -c</code> can become hard to read.

If quoting becomes difficult to manage, use **two separate script files** in the test directory to avoid parser mistakes. Do not try to work around it with <code>eval</code> on untrusted data.

### 9.2. Repeatedly Appended `PATH` Can Grow Unusually Long

A startup file containing:

~~~bash
export PATH="$HOME/my-tools:$PATH"
~~~

when loaded across nested Bash shells can prepend the same directory multiple times:

~~~text
/home/user/my-tools:/home/user/my-tools:/usr/bin:/bin
~~~

This is not a syntax error, yet it makes `PATH` hard to read, can impact program-lookup performance, and makes executable precedence harder to track.

One way to curb duplicates when needing **a specific `PATH` segment** is checking component boundaries before adding:

~~~bash
tool_dir="$HOME/my-tools"

case ":$PATH:" in
    *":$tool_dir:"*) ;;
    *) PATH="$tool_dir:$PATH" ;;
esac

export PATH
~~~

**Limitation:** this snippet assumes the path does not contain <code>:</code>, consistent with how `PATH` is delimited on Unix. It does not verify that the directory exists or is a trusted executable source; control ownership/permissions and system `PATH` policy separately.

### 9.3. Gating with a Guard Variable Has Benefits and Limitations

A startup file might set a guard variable (such as <code>MY_INIT_DONE=1</code>) to avoid repetition **within the same shell**. However, if the guard is exported, child Bash instances inherit it too and may **skip initialization needed for themselves** (such as unexported shell functions).

Therefore, clarify the goal:

- Need it to run **once per new Bash**: do not use an exported guard that causes children to skip it.
- Need to avoid repeating side-effect operations: make the step **idempotent** or run it only in the launcher.
- Need it once for the entire workflow: place it in the initial orchestrating process, not inside every `BASH_ENV`.

No simple guard variable replaces clearly designing **initialization scope**.

## 10. Functions, Aliases, and Limitations of Non-Interactive Shells

Some users try moving aliases from <code>~/.bashrc</code> into `BASH_ENV` so scripts automatically recognize shorthand commands. That can be an unstable choice.

### 10.1. Functions Are a Clearer Choice Than Aliases When Writing Scripts

Startup file:

~~~bash
log_info() {
    printf 'INFO: %s\n' "$*" >&2
}
~~~

Main script:

~~~bash
log_info 'Starting job'
~~~

Bash functions can be defined in `BASH_ENV` and used within the same Bash process. However, a function name can **override** another function of the same name elsewhere; choose namespaced/prefixed names suited to the project.

### 10.2. Aliases Are Usually Not Expanded by Default

In non-interactive Bash, alias expansion is normally **off by default** (controlled by <code>expand_aliases</code>):

~~~bash
alias ll='ls -l'
~~~

Even if the alias exists in the alias table after sourcing, a command <code>ll</code> in the script will not necessarily be expanded.

It can be enabled:

~~~bash
shopt -s expand_aliases
~~~

Yet alias expansion happens when Bash **reads/parses commands**, so defining and using an alias inside the same compound command can yield unexpected results. For automation, **prefer functions or explicit executable invocations** to avoid depending on alias expansion.

### 10.3. Changing Shell Options from Startup Requires a Contract

~~~bash
set -o pipefail
set -u
~~~

These options can help scripts catch certain errors, yet they also change behavior in the main script and subsequent call stages.

In particular, <code>set -e</code> is not a complete error-catching mechanism in Bash: it has exceptions with <code>if</code> conditions, command lists, pipelines, and many other contexts. Do not enable global <code>set -e</code> from `BASH_ENV` for all scripts on a machine if they have not been tested under that policy.

**Design principle:** shell options are **the contract of the entrypoint/main script**; `BASH_ENV` should only set elements genuinely agreed upon across multiple scripts in the same project.

## 11. BASH_ENV Is a Code-Execution Point: Security Before Convenience

The fundamental difference between <code>BASH_ENV</code> and data config variables like <code>APP_LOCALE</code> is: **the BASH_ENV file is executed by Bash as shell code**. When a process receives an untrusted environment, a modified `BASH_ENV` value can cause **unintended commands to run before the main code**.

### 11.1. Basic Threat Chain

~~~mermaid
flowchart TD
    A["Launcher receives environment"] --> B{"What value does BASH_ENV have?"}
    B --> C["Startup file path"]
    C --> D{"Is the file properly owned and protected?"}
    D -->|No| E["Untrusted code can run before script"]
    D -->|Yes| F["Load intended startup file"]
    F --> G["Bash runs main command/script"]
    E --> H["Risk of altering PATH, variables, output, and logic"]
~~~

Logical risk example: a job runs <code>bash -c 'deploy'</code>, but the environment comes from an untrusted source and <code>BASH_ENV</code> is pointed to a file writable by others. Bash can read and execute that file before handling <code>deploy</code>.

**Defensive lesson:** do not grant control over <code>BASH_ENV</code> or write permissions on startup files to untrusted data/users, especially when the caller runs with elevated privileges.

### 11.2. Controls Worth Applying

- Use an **absolute path** to a fixed, reviewed startup file in a trusted environment.
- Control **owner and write permissions** of the file as well as all parent directories along the path; the file must not be modifiable by unauthorized users.
- Do not place the startup file inside a project directory where untrusted contributors could replace it with a symlink or edit it before a privileged job runs.
- Pass <code>BASH_ENV</code> only within the **process scope that needs it**, rather than exporting it across an entire machine session or login user without reason.
- When executing privileged tasks, ensure the **environment is sanitized or intentionally restricted**, using mechanisms supported by administrators and the runtime.
- Review changes to <code>PATH</code>, <code>CDPATH</code>, shell options, and variables interacting with build tools; do not inspect only the main script's content.
- Do not let the `BASH_ENV` file fetch code from the network or <code>eval</code> untrusted data for "flexible configuration."

### 11.3. `PATH` Is Not the Only Thing That Can Be Manipulated

A startup file can create a function shadowing a command name, alter shell options, install traps, change <code>IFS</code>, change working directory, configure aliases, or redirect output.

Therefore, when a script behaves strangely **only on one machine/CI runner**, inspect the actual startup file rather than hastily patching only the main script. A different inherited environment may be the root cause.

### 11.4. `sudo` and Privileged Environments

<code>sudo</code> has environment filtering/preservation policies (such as <code>env_reset</code>, <code>env_keep</code>) depending on system configuration. Do not assume <code>BASH_ENV</code> is always passed intact across <code>sudo</code>, nor use ways of forcing environment preservation to bypass policy.

When needing to run a privileged job, let administrators choose an **explicit startup file and environment** aligned with the target process's privileges. If a current job unexpectedly receives an untrusted `BASH_ENV`, that issue must be fixed at the launcher/privilege boundary, not just in logs.

### 11.5. Bash's Privileged Mode Has Its Own Rules

Bash has a **privileged** mode and special rules when effective UID/GID differs from real UID/GID. In those cases, Bash may **skip reading startup files** normally and ignore certain environment variables/functions to reduce risk.

Do not rely on `BASH_ENV` as a **mandatory** configuration mechanism for privileged execution contexts; instead, use initialization mechanisms designed for privileged processes. Consult the Bash documentation for the target system and runner policy.

## 12. Designing a Minimal, Reproducible BASH_ENV File

An initialization file for non-interactive Bash should have these properties:

1. **Purposeful:** few lines, configuring only what scripts depend on.
2. **No manual input required:** never call <code>read -p</code>, password prompts, menus, or pagers.
3. **No terminal dependencies:** never use <code>stty</code>, <code>tput</code>, or control sequences without a TTY.
4. **No out-of-contract stdout:** script output may be piped to a JSON/CSV parser.
5. **Safe to load repeatedly:** avoid unbounded `PATH` appends, file creation, or unintended data overwrites.
6. **No arbitrary cwd changes:** the main script may use relative paths.
7. **No untested global shell options:** <code>set -e</code>, <code>set -u</code>, traps, and <code>IFS</code> can alter script behavior.
8. **Clear ownership and permissions:** a startup file is executable code, not a harmless comment.
9. **Independently testable:** no reliance on network access or the author's login session state.
10. **Conditional diagnostics:** stderr only when debug is enabled, avoiding log spam across thousands of child tasks.

### 12.1. A Safer BASH_ENV Pattern

The sample <code>noninteractive-init.bash</code> file below illustrates a file with **minimal side effects**. Example paths for project tools must be replaced with verified controlled paths:

~~~bash
# BASH_ENV file for a group of project scripts.
# No prompts, no stdout output, no cwd changes.

project_log() {
    printf '[project] %s\n' "$*" >&2
}

# Add tool dir only when path is trusted by project and exists.
project_tools="$HOME/.local/project-tools"
if [[ -d $project_tools ]]; then
    case ":$PATH:" in
        *":$project_tools:"*) ;;
        *) PATH="$project_tools:$PATH" ;;
    esac
    export PATH
fi

# Variable for code in current Bash; do not export unless needed.
PROJECT_INIT_VERSION='1'
~~~

**Safety conditions:** the example assumes <code>$HOME/.local/project-tools</code> belongs to a trusted environment. Merely checking <code>-d</code> **does not guarantee safe owner/permissions**; in privileged/CI environments, verify externally. A directory at the front of `PATH` containing untrusted executables can take precedence over system utilities.

### 12.2. Why Not Load `~/.bashrc` Verbatim in BASH_ENV?

Some people configure:

~~~bash
export BASH_ENV="$HOME/.bashrc"
~~~

This may work in some environments, yet easily breaks because <code>~/.bashrc</code> typically contains settings for **interactive prompts**: aliases, completions, colors, terminal sizing, nvm/conda prompt hooks, <code>stty</code>, early <code>return</code> when non-interactive, or slow commands.

If you need to share a function or `PATH`, extract a **shared non-interactive config file** that both <code>~/.bashrc</code> and `BASH_ENV` load when genuinely needed. This reduces unwanted coupling and makes startup faster and more predictable.

### 12.3. Avoiding Startup Output for Machine-Readable Jobs

Suppose the main script prints JSON:

~~~bash
bash -c 'printf "{\"ok\":true}\n"'
~~~

If `BASH_ENV` prints <code>Loaded profile</code> to stdout beforehand, the result is no longer **a pure JSON document**:

~~~text
Loaded profile
{"ok":true}
~~~

A downstream JSON parser can fail even though the main script is valid. Good initialization should **write nothing to stdout**; if debugging is needed, write conditionally to stderr and avoid leaking secrets.

## 13. Handling `PATH` and Command Lookup in BASH_ENV

<code>BASH_ENV</code> is frequently used to configure `PATH` for build tools. Yet this is also where many scripts become non-reproducible.

### 13.1. `PATH` Order Determines Which Program Runs

When a script runs:

~~~bash
my_compiler --version
~~~

Bash locates <code>my_compiler</code> via command lookup rules. If `PATH` was altered by a startup file, **a different executable with the same name** may be chosen compared to running manually.

To diagnose in Bash:

~~~bash
type -a my_compiler
command -v my_compiler
~~~

Both commands are meaningful only when the program/function exists; <code>type -a</code> can also list aliases, functions, and executables per Bash's capabilities.

When CI requires a specific tool version, it is better to configure **an explicit tool path** or use a controlled toolchain manager rather than relying on the runner account's <code>~/.bashrc</code>.

### 13.2. Do Not Prepend Relative Directories to `PATH` in Privileged Jobs

Example:

~~~bash
# Avoid in privileged jobs:
PATH=".:$PATH"
~~~

The <code>.</code> in `PATH` puts the **current working directory** into the executable search space. If the directory can be written to by others, this risks running the wrong program.

Use absolute paths to controlled tool directories; do not assume every directory in `PATH` is safe merely because the script lacks <code>eval</code>.

### 13.3. `BASH_ENV` Itself Is Not Located via `PATH`

Two separate variables:

~~~bash
export PATH='/opt/app/tools:/usr/bin:/bin'
export BASH_ENV='/opt/app/config/noninteractive-init.bash'
~~~

Bash searches for executables using `PATH`, whereas `BASH_ENV` is interpreted as a **startup filename**. Adding <code>/opt/app/config</code> to `PATH` does not substitute for providing the file path in `BASH_ENV`.

## 14. Settings That Can Affect Script Correctness

Beyond speed, a startup file can **change the meaning of commands** in the main script.

| Setting / action in BASH_ENV | Possible consequence | Recommendation |
| --- | --- | --- |
| <code>set -e</code> | Script exits early on certain errors; still has exceptions | Let the main script choose and test it |
| <code>set -u</code> | Accessing unset variables can trigger errors | Use only if scripts are designed for compatibility |
| <code>set -o pipefail</code> | Pipelines reflect earlier stage failures | Useful, but requires a status contract |
| <code>shopt -s expand_aliases</code> | Alias expansion changes parser behavior | Prefer functions/executables |
| <code>trap ... EXIT</code> | Overwrites cleanup of scripts/libraries | Let the entrypoint manage lifecycle |
| <code>IFS=...</code> | Changes word splitting for certain expansions/reads | Avoid changing globally |
| <code>cd ...</code> | Script relative paths break | Do not alter cwd automatically |
| <code>export PATH=...</code> | Selects different program/version | Review toolchain and permissions |
| <code>umask ...</code> | New file permissions differ from expectations | Set in launcher or script intentionally |
| <code>LANG</code>/<code>LC_ALL</code> | Regex, sorting, encoding/locale differ | Set consistently per job when needed |

### 14.1. Mini Case Study: `pipefail` Alters Status

~~~bash
false | true
printf 'Default pipeline status (typical)=%s\n' "$?"
~~~

If a startup file enables <code>pipefail</code>, <code>false | true</code> can return non-zero, whereas default Bash normally returns 0 because the final stage <code>true</code> succeeds.

Do not see a different status in CI and conclude one Bash "executed wrongly." Inspect <code>set -o</code>, how startup files set options, and the Bash version.

### 14.2. Be Cautious with Command Substitution in Startup

A startup file might contain:

~~~bash
PROJECT_ROOT=$(some_tool --print-root)
~~~

This launches an external command on **every child Bash startup**, which can introduce high latency, network failures, and state changes across calls.

If the result can be computed once in a trusted launcher, precompute it, export a stable value, and let child Bash read the environment. Do not turn every <code>bash -c</code> invocation into a toolchain setup run.

### 14.3. Avoid Depending on Data Sources That Do Not Exist Yet

`BASH_ENV` loads **before** the main script. If the main script is responsible for creating config files, mounting volumes, or initializing secrets, the startup file cannot assume those resources already exist.

Place setup steps at the right workflow layer: launcher/job setup first, `BASH_ENV` using only already-prepared values, and the main script performing the task and owning its outcome.

## 15. When Does BASH_ENV Not Work as You Expected?

There are many cases where users **set BASH_ENV yet the script does not see the configuration**. Most relate to **which mode Bash was actually launched in**, not a typo in the variable name.

### 15.1. `bash -i` Changes Startup Rules

~~~bash
BASH_ENV='/trusted/init.bash' bash -i -c 'printf "hello\n"'
~~~

An invocation with <code>-i</code> requests interactive Bash mode. Reading <code>~/.bashrc</code> under interactive rules is separate from `BASH_ENV` meant for non-interactive startup.

Do not pass <code>-i</code> in CI just "so the script picks up config": it can enable prompts and user interactive startup, making workflows hard to reproduce.

### 15.2. `bash --noprofile` and `--norc` Do Not Automatically Disable BASH_ENV

~~~bash
bash --noprofile -c 'printf "hello\n"'
bash --norc -c 'printf "hello\n"'
~~~

<code>--noprofile</code> relates to Bash login profiles; <code>--norc</code> relates to <code>~/.bashrc</code> in applicable contexts. **Do not treat them as a master switch disabling BASH_ENV.**

To avoid loading `BASH_ENV`, control the environment passed to the child:

~~~bash
BASH_ENV= bash -c 'printf "No BASH_ENV filename\n"'
~~~

This does not disable every startup mechanism across all other Bash modes, yet sets `BASH_ENV` to an empty value for that invocation.

### 15.3. `sh` Differs from Ordinary Bash

~~~bash
sh -c 'printf "hello\n"'
~~~

The name <code>sh</code> may point to <code>dash</code>, <code>ash</code>, or Bash in compatibility mode. **Do not assume every `sh` reads BASH_ENV.**

When Bash is invoked under the name <code>sh</code>, non-interactive <code>sh</code> does not use `BASH_ENV` under the usual Bash-mode mechanism. Under corresponding POSIX behavior, <code>ENV</code> applies to **interactive shells**, not as a general substitute for non-interactive Bash.

If a script requires Bash, specify the **Bash executable or Bash shebang** explicitly rather than running under <code>sh</code> merely because a command previously seemed to work.

### 15.4. `bash --posix` Has Its Own Rules

~~~bash
bash --posix -c 'printf "hello\n"'
~~~

Bash POSIX mode differs in startup and command semantics. Do not apply ordinary Bash-mode `BASH_ENV` conclusions verbatim. When a project requires POSIX `sh`, initialize at the launcher/main script rather than relying on the `BASH_ENV` extension.

### 15.5. Privileged Bash Does Not Follow Ordinary Startup Rules

Bash has startup/environment protection rules when running in **privileged** mode or when effective UID/GID differs from real UID/GID. In such cases, it may skip reading `BASH_ENV` or standard startup files.

Do not use `BASH_ENV` as a mandatory mechanism for privileged processes. Let a **governed launcher/privilege boundary** decide configuration and environment.

### 15.6. Remote Bash Has an Exception for `.bashrc`

When non-interactive Bash is started by certain remote shell daemons, Bash may detect the environment and read <code>~/.bashrc</code> per special rules. That does not mean `BASH_ENV` turns into <code>.bashrc</code>; the remote environment, login shell, SSH daemon, and exact invocation path all matter.

When <code>ssh host 'cmd'</code> behaves differently from local <code>bash -c</code>, verify the actual shell and startup files rather than inferring from a single rule.

## 16. CI: Scoping BASH_ENV in a Controlled Manner

CI runners typically have steps for checkout, installing toolchains, creating secrets, building/testing, and collecting artifacts. `BASH_ENV` can let child Bash processes share some setup, yet can also make the pipeline depend on **hidden startup code**.

~~~text
CI runner (trusted)
  ├── prepare workspace and configuration
  ├── verify trusted startup file
  ├── launch Bash with BASH_ENV=/absolute/path
  │     ├── Bash loads init
  │     └── run build/test
  └── collect exit status and artifacts
~~~

### 16.1. Scoping BASH_ENV to One Step

~~~bash
init='/absolute/trusted/path/init.bash'

if [[ ! -r $init ]]; then
    printf 'Missing trusted init: %s\n' "$init" >&2
    exit 2
fi

BASH_ENV="$init" bash './scripts/build.sh'
rc=$?

printf 'Build status=%s\n' "$rc"
exit "$rc"
~~~

This launcher example assumes the files already exist in an authorized workspace. The assignment passes `BASH_ENV` only to the **child Bash**. If the build script spawns additional child Bash processes, `BASH_ENV` may continue being inherited.

### 16.2. Do Not Print Debug Output to Stdout

For scripts emitting JSON/CSV, the startup file should not print progress or banners to stdout. If debug logging is needed, send it to stderr **conditionally**:

~~~bash
if [[ ${PROJECT_INIT_DEBUG:-0} == 1 ]]; then
    printf 'Loaded BASH_ENV in BASHPID=%s\n' "$BASHPID" >&2
fi
~~~

Do not enable <code>set -x</code> indiscriminately when CI holds secrets; xtrace can write expanded values to logs.

### 16.3. CI May Run `sh` or PowerShell, Not Bash

Some runners use <code>sh</code> or PowerShell. Some invoke Bash through wrappers or build shells with specific options. **`BASH_ENV` only matters when an eligible Bash process is actually started**.

When debugging, inspect the job's shell configuration and exact launch command rather than just looking at a file's <code>.sh</code> extension.

### 16.4. BASH_ENV Does Not Replace Toolchain Pinning

If CI needs a specific compiler version, manage tool version and location in the installation step or image. Editing `PATH` in a startup file does not guarantee the tool has the right version.

## 17. Cron, Schedulers, and Service Managers

A scheduler may run jobs **non-interactively**, yet not all schedulers launch Bash. Cron on many systems uses <code>/bin/sh</code> by default; service managers can run executables **directly**, without a shell.

### 17.1. Cron and Shell Selection

Conceptual example of cron configuration:

~~~text
SHELL=/bin/bash
BASH_ENV=/absolute/trusted/init.bash
0 2 * * * /absolute/path/to/job.sh
~~~

Outcomes depend on the cron implementation, actual executable, shebang of <code>job.sh</code>, environment, and file permissions. If cron invokes <code>sh</code> rather than Bash, `BASH_ENV` will not automatically take effect for that shell.

If Bash is needed, specify the executable explicitly and ensure the startup path is prepared in the runner environment. Do not treat crontab like an interactive Bash terminal.

### 17.2. Service Managers Do Not Spawn Bash by Default

~~~text
service manager -> my_server (not Bash)
~~~

If <code>my_server</code> is launched directly, having `BASH_ENV` in the environment **does not make the server read a Bash file**. Only if an eligible **Bash process** is later spawned will the `BASH_ENV` mechanism apply.

### 17.3. Do Not Use Terminal Commands in Startup for Cron

~~~bash
# Do not place in cron's BASH_ENV:
stty sane
read -r -p 'Continue? ' answer
~~~

Cron/CI normally lack a controlling terminal; <code>stty</code> may error, while <code>read</code> may hit EOF, read unintended data, or hang indefinitely. All required inputs should be passed explicitly by the scheduler/launcher.

## 18. Docker/Containers: Environment and Shells Inside Images

`BASH_ENV` does not take effect automatically just because a container has an environment variable:

- The image may have <code>/bin/sh</code> but lack Bash.
- The **shell-form** of container commands may use <code>/bin/sh -c</code> depending on image/platform configuration.
- The **exec-form** launches the specified executable directly without necessarily involving an intermediate shell.
- The `BASH_ENV` path must exist **inside the container's filesystem**, not only on the host.
- Entrypoints/launchers may filter or alter the environment, and Bash still has its own startup mode rules.

An **illustrative-only** Dockerfile snippet:

~~~dockerfile
# Assumes image has Bash and startup file has been prepared securely.
ENV BASH_ENV=/opt/app/config/noninteractive-init.bash
CMD ["/bin/bash", "/opt/app/scripts/serve.sh"]
~~~

In real deployments, ensure the startup file and script are placed into the image with proper ownership/permissions, avoid baking secrets directly into layers, and verify Bash is invoked in the right mode. This is not a complete Dockerfile.

### 18.1. `ENV` in an Image Has Broad Scope

Setting `BASH_ENV` in a Dockerfile means many child Bash processes inside the container can **inherit and load the same file**, including workers or Bash shells opened for debugging.

If only one step needs `BASH_ENV`, consider setting it in **that step's launcher** instead of image-wide. This prevents subtle side effects when Bash is spawned repeatedly.

### 18.2. BASH_ENV Does Not Solve PID 1 Responsibilities

`BASH_ENV` controls Bash startup files. It does not handle SIGTERM forwarding, zombie reaping, restarts, or container health checks. When a server is the main process, a properly designed entrypoint/supervisor is still needed.

## 19. Windows, WSL, Git Bash, and PowerShell

### 19.1. PowerShell Does Not Read BASH_ENV Like Bash

PowerShell has its own profile mechanism. A PowerShell process **does not execute a BASH_ENV file itself**; however, if it spawns Bash and passes the environment, the **child Bash** may load the file.

Example on a host with Bash in `PATH`:

~~~powershell
# Use only when knowing BASH_ENV was not already set beforehand.
$env:BASH_ENV = '/absolute/path/visible/to/bash/init.bash'
bash -c 'printf "Bash child started\n"'
Remove-Item Env:BASH_ENV
~~~

In a session with real config, **save and restore the original BASH_ENV value** instead of deleting it. The path must follow the syntax the target Bash expects, not solely Windows/PowerShell syntax.

### 19.2. WSL Requires Paths Matching the Linux Environment

When Bash runs inside WSL, the startup file must use a Bash path **inside the distribution**:

~~~bash
BASH_ENV='/home/user/project/init.bash' bash -c 'printf "ready\n"'
~~~

A <code>C:\...</code> path is not usable verbatim by default inside WSL Bash. Variables from the Windows host do not automatically pass unchanged across every WSL launcher layer. To be sure, set/check `BASH_ENV` inside the Linux environment of the Bash command itself.

### 19.3. Git Bash/MSYS Handles Paths Differently from WSL

Git Bash still has Bash's `BASH_ENV` mechanism, yet the Windows/MSYS compatibility layer resolves paths, native programs, filesystem permissions, and `PATH` differently from WSL. Do not copy a Linux distro path into Git Bash without testing.

### 19.4. When PowerShell Invokes Bash, Ask Four Questions

1. Which program does <code>bash</code> in `PATH` point to—Git Bash, a WSL wrapper, or another binary?
2. Is `BASH_ENV` an environment variable in the launcher process or merely a regular PowerShell variable?
3. Is the `BASH_ENV` value a path readable by **that Bash**?
4. Does any SSH, WSL, container, or runner layer filter/alter the environment?

`BASH_ENV` also does not resolve differences in argument passing, native quoting, and encoding between Windows PowerShell 5.1 and PowerShell 7. Those must be tested per runtime.

## 20. Diagnostics: Why Was BASH_ENV Not Loaded?

### 20.1. Verify the Actual Bash and Mode

~~~bash
bash -c '
    printf "BASH_VERSION=%s\n" "$BASH_VERSION"
    printf "flags=%s\n" "$-"
    printf "BASH_ENV=<%s>\n" "${BASH_ENV-}"
'
~~~

<code>$-</code> contains <code>i</code> if the current Bash is interactive. <code>BASH_VERSION</code> verifies the process actually uses Bash. Note that the probe runs **after** startup; if a startup file modified `BASH_ENV`, the printed value may differ from what the launcher originally passed.

### 20.2. Check Export in the Launcher

~~~bash
printf 'Shell BASH_ENV=<%s>\n' "${BASH_ENV-}"
export -p | grep 'BASH_ENV'
~~~

The first line only proves the shell holds a value; the second indicates whether the variable is exported. Do not write full <code>env</code>/<code>export -p</code> output to CI logs containing secrets.

### 20.3. Check That the File Exists and Is Readable

~~~bash
init='/absolute/trusted/path/init.bash'

if [[ -f $init && -r $init ]]; then
    printf 'Startup file appears readable\n'
else
    printf 'Missing/unreadable init: %s\n' "$init" >&2
fi
~~~

The <code>-r</code> check does not fully verify safe ownership/permissions of parent directories, symlinks, or races. In privileged jobs, files and paths must be managed from a trusted launcher.

### 20.4. Minimal Startup Experiment and Log Comparison

In a test environment you control:

~~~bash
lab_dir=$(mktemp -d) || exit 1

cat > "$lab_dir/init.bash" <<'BASH_INIT'
printf 'Loaded in BASHPID=%s\n' "$BASHPID" >&2
BASH_INIT

BASH_ENV="$lab_dir/init.bash" bash -c 'printf "Main command\n"'
~~~

If you see <code>Loaded...</code> on stderr and <code>Main command</code> on stdout, Bash loaded the startup file in the test case. Otherwise, inspect the mode, stderr, privileged/`sh`/POSIX status, and how the environment flows through the launcher.

### 20.5. If the File Loaded Yet Results Are Still Wrong

Check:

- Is there an early <code>return</code> or condition blocking non-interactive code?
- Is there an <code>exit</code>, parse error, or <code>set -e</code> halting mid-startup?
- Were functions/variables created inside a conditional branch that did not run?
- Did the main script overwrite loaded variables/functions itself?
- Did nested Bash reload the file multiple times?
- Does `PATH` point to another executable of the same name, or is an alias/function shadowing it?
- Do working directory or mount paths differ from local?

### 20.6. Trace Only in Safe Environments

<code>bash -x</code> or <code>set -x</code> can print commands and expanded values to stderr, including credentials. Do not enable xtrace in CI containing secrets and then paste logs publicly. Use non-sensitive test data and save only needed diagnostics.
## 21. Common Error Table: Identifying the Right Root Cause

| Symptom | Hypothesis to check | How to verify |
| --- | --- | --- |
| Child Bash does not see function defined in <code>~/.bashrc</code> | Child Bash is non-interactive, does not auto-load `.bashrc` | Provide function via trusted `BASH_ENV` or source explicitly where appropriate |
| Set `BASH_ENV` yet child Bash did not load it | Variable not exported or not passed by launcher | Check assignment/export in the process spawning Bash |
| `BASH_ENV` is just a filename, not found | Relative name and different working directory; `PATH` is not used to find file | Use a verified absolute path |
| Script runs under <code>sh</code> yet `BASH_ENV` does not work | Actual shell is not in matching Bash mode | Check executable and shebang |
| Command with <code>bash --posix</code> behaves differently | Startup/mode rules differ from ordinary Bash | Do not rely on `BASH_ENV` extension in POSIX mode |
| <code>bash -i</code> reads different config than <code>bash -c</code> | Interactive startup differs from non-interactive | Inspect flags <code>$-</code> and `.bashrc`/profile |
| Passed <code>--norc</code> yet startup side effects still appear | <code>--norc</code> is not a switch disabling `BASH_ENV` | Inspect `BASH_ENV` environment separately |
| CI has extra log line before JSON | Startup file prints to stdout | Never write stdout from `BASH_ENV`; log conditionally to stderr |
| Pipeline has different exit status than local | Startup enables <code>pipefail</code>/<code>set -e</code> | Inspect shell options and per-stage errors |
| Multiple copies of directory at start of `PATH` | Nested Bash loads file and prepends `PATH` repeatedly | Use component boundary checks or move setup to launcher |
| Job is slow despite tiny main script | Startup runs external tools, network, or heavy logic per child Bash | Measure spawn count and init overhead |
| Function exists in init yet script still says command not found | Branch not executed, startup error, or different shell | Probe minimal init file, read stderr |
| Alias exists yet does not expand | Non-interactive Bash normally disables <code>expand_aliases</code> | Use functions/executables instead of aliases |
| Cron reports <code>stty</code> error | No terminal FD | Remove interactive setup from `BASH_ENV` |
| Remote SSH behaves differently from local | Remote daemon/login shell and startup files differ | Probe executable/mode/environment on remote side |
| Bash inside container cannot find file | Path exists only on host or image uses `sh` | Check container paths and actual shell |
| `sudo` job does not receive `BASH_ENV` | Environment filtering/privileged mode | Use admin-authorized configuration |
| Script runs yet toolchain is wrong version | `PATH` in init prioritizes a different executable | Use <code>type -a</code> and pin toolchain |
| Xtrace exposes sensitive data | Startup enables <code>set -x</code> | Disable trace, collect minimal secret-free logs |
| Same PID unchanged even though config "already ran" | Init file is sourced inside the starting Bash | Do not expect a separate process solely for `BASH_ENV` |

### 21.1. In What Order Should You Investigate?

An effective workflow:

1. **Identify binary/mode:** what invokes Bash—is it <code>sh</code>, <code>--posix</code>, <code>-i</code>, login, or privileged?
2. **Check parent environment:** was the variable exported/passed to child Bash?
3. **Check filename:** does the file exist and is it readable in Bash's actual filesystem/cwd?
4. **Ensure file trustworthiness:** owner, write permissions, and path are not controlled by another party.
5. **Test minimal startup:** print one marker to stderr, independent of toolchains or network.
6. **Check main script:** are functions, variables, `PATH`, shell flags, and status as expected?
7. **Check nested shells:** does a script spawn multiple child Bash instances causing init to re-run?
8. **Check output:** does startup print text corrupting JSON/logs?
9. **Check platform:** do containers, SSH, WSL, Git Bash, and CI runners share the same environment?
10. **Enable tracing only when permitted:** do not leak secrets or edit dotfiles/machine-wide config before knowing root cause.

## 22. Self-Check Exercises with Guided Answers

### Exercise 1. When Is BASH_ENV Used?

Suppose you declare a function in <code>~/.bashrc</code> and then invoke:

~~~bash
bash -c 'my_function'
~~~

**Question:** why might it report <code>command not found</code>? Can `BASH_ENV` help?

**Answer:** Ordinary non-interactive Bash does not automatically load <code>~/.bashrc</code>. If a trusted `BASH_ENV` file defines the function, child Bash can load it before running <code>-c</code>. Ensure `BASH_ENV` is passed in the environment.

### Exercise 2. Shell Variable Assignment vs Export?

~~~bash
BASH_ENV='/trusted/init.bash'
bash -c 'printf "running\n"'
~~~

**Question:** is child Bash guaranteed to receive `BASH_ENV`?

**Answer:** No. Unless the variable already has the export attribute, assigning it in the parent shell does not automatically place it into the child's environment. Use a single-command assignment or <code>export BASH_ENV=...</code> when intentionally applying to subsequent children.

### Exercise 3. Does `PATH` Locate BASH_ENV?

~~~bash
PATH='/opt/tools:/usr/bin:/bin'
BASH_ENV='my-startup.bash' bash -c ':'
~~~

**Question:** will Bash automatically search for <code>my-startup.bash</code> inside <code>/opt/tools</code>?

**Answer:** No. The value of `BASH_ENV` is a startup filename; Bash does not search `PATH` for it. Use an absolute path for clarity and safety.

### Exercise 4. Can Startup Modify the Parent Shell?

The initialization file contains:

~~~bash
export LESSON_FLAG='yes'
cd /tmp
~~~

**Question:** after child Bash finishes, has the caller automatically changed <code>PWD</code> to <code>/tmp</code> or gained <code>LESSON_FLAG</code>?

**Answer:** Not automatically. Commands running inside child Bash affect its own environment and children created afterward. The parent does not receive environment/cwd back from the child.

### Exercise 5. How Many Times Can Nested Bash Load It?

~~~bash
BASH_ENV='/trusted/init.bash' bash -c '
    printf "outer\n"
    bash -c "printf inner"
'
~~~

**Question:** if both Bash processes run in non-interactive Bash mode and inherit the variable, how many times can init be loaded?

**Answer:** Typically **twice**: once when the outer Bash starts, and once when the inner Bash starts. Each new Bash process reads the file according to its own conditions.

### Exercise 6. Aliases and Non-Interactive Bash

The startup file has:

~~~bash
alias gs='git status'
~~~

**Question:** is the main script guaranteed to run <code>gs</code>?

**Answer:** No. Non-interactive Bash usually disables alias expansion; even when enabled, parse-time rules still apply. Use explicit functions or executables in automation.

### Exercise 7. Broken JSON Despite Valid Main Script

`BASH_ENV` prints:

~~~bash
printf 'Init completed\n'
~~~

The main script prints:

~~~bash
printf '{"ok":true}\n'
~~~

**Question:** is the combined output a valid JSON document?

**Answer:** No, if both write to stdout; the init line appears before the JSON. `BASH_ENV` should be silent on stdout. Write diagnostics only to stderr when requested.

### Exercise 8. Does `bash --norc` Disable BASH_ENV?

**Question:** can you treat <code>bash --norc -c ...</code> as guaranteed not to load a `BASH_ENV` startup file?

**Answer:** No. <code>--norc</code> controls loading <code>~/.bashrc</code> in applicable contexts, rather than replacing control over the `BASH_ENV` environment variable.

### Exercise 9. Cron Running Under `sh`

Cron invokes <code>/bin/sh</code> to execute a job line, yet the author set only the `BASH_ENV` variable.

**Question:** why are the Bash functions unavailable?

**Answer:** `BASH_ENV` is not a universal startup mechanism of <code>sh</code>. Verify the job's actual shell and invoke Bash intentionally if the task requires Bash.

### Exercise 10. An Untrusted Init File

A privileged job receives `BASH_ENV` pointing to a file in a directory where contributors have write access.

**Question:** is this just a `PATH` bug, or is there a security issue?

**Answer:** It is a risk of executing **untrusted shell code before the main script**. Control the environment from the launcher, file/dir ownership, and privilege boundary, not just `PATH` inside the script.

### Exercise 11. Does Configuring in PowerShell Automatically Apply to WSL Bash?

**Question:** does setting <code>$env:BASH_ENV</code> to a Windows path guarantee WSL Bash will read that exact file?

**Answer:** No. WSL uses a Linux environment and path syntax; the launcher layer has its own variable-forwarding rules. Set/inspect directly inside the running Bash process using a path readable by that Bash.

### Exercise 12. Which Items Belong in BASH_ENV?

Classify four actions: defining a function that logs to stderr; running an interactive password prompt; prepending a trusted tool directory to `PATH` non-duplicatively; downloading and running a new script over the network.

**Answer:** The logging function and controlled `PATH` may fit if genuinely shared. Interactive prompts are unsuitable for non-interactive startup; downloading and running network code on every Bash startup is a security/stability hazard.

### Exercise 13. Unexpected Exit Status Change

`BASH_ENV` enables <code>set -o pipefail</code>, and the main script runs:

~~~bash
false | true
printf 'status=%s\n' "$?"
~~~

**Question:** why can the status differ from the same script run without `BASH_ENV`?

**Answer:** <code>pipefail</code> causes the pipeline to reflect the earlier failing stage, whereas default Bash normally takes the status of the final stage. Scripts must know and test the shell options they rely on.

### Exercise 14. Confusing File Existence with Ownership

**Question:** is <code>[[ -r $BASH_ENV ]]</code> sufficient to guarantee a startup file is safe?

**Answer:** No. Readability does not prove the file/path is managed by a trusted party; ownership, write permissions, parent directories, symlinks, and privilege/race risks must be checked at the appropriate level.
## 23. Synthesis Scenario: Configuring Child Bash for a CI Reporting Step

A pipeline needs to generate a machine-readable report. Requirements:

- The main script needs a shared logging function.
- Do not source the CI runner's <code>~/.bashrc</code>.
- Do not let the startup file print log lines to the JSON's **stdout**.
- Pass `BASH_ENV` only to one child Bash in the reporting step.
- Failure status must return to CI, not be masked by log-printing commands.
- Startup code and main script must reside in a controllable test directory.

### 23.1. Self-Contained Bash Example for Experimentation

~~~bash
#!/usr/bin/env bash

# Practice on Linux/macOS with Bash and mktemp -d.
lab_dir=$(mktemp -d) || exit 2
init_file="$lab_dir/init.bash"
main_file="$lab_dir/report.sh"
out_file="$lab_dir/report.json"
err_file="$lab_dir/report.stderr"

cleanup() {
    # Delete only files created by this exercise.
    rm -f -- "$init_file" "$main_file" "$out_file" "$err_file"
    rmdir -- "$lab_dir" 2>/dev/null || true
}
trap cleanup EXIT

cat > "$init_file" <<'BASH_INIT'
# Runs in child Bash, before main script.
project_note() {
    printf '[project] %s\n' "$*" >&2
}
PROJECT_REPORT_MODE='demo'
BASH_INIT

cat > "$main_file" <<'BASH_MAIN'
#!/usr/bin/env bash
project_note "Starting report; mode=$PROJECT_REPORT_MODE"

# Only business data on stdout.
printf '{"ok":true,"source":"bash"}\n'
BASH_MAIN

# BASH_ENV applies only to this child Bash and descendants
# if descendants inherit the environment.
if BASH_ENV="$init_file" bash "$main_file" \
      > "$out_file" 2> "$err_file"; then
    child_rc=0
else
    child_rc=$?
fi

printf 'Child status=%s\n' "$child_rc"
printf '%s\n' '--- stdout (report) ---'
cat "$out_file"
printf '%s\n' '--- stderr (startup log) ---'
cat "$err_file"

if (( child_rc != 0 )); then
    exit "$child_rc"
fi
~~~

In ordinary non-interactive Bash, output printed by the illustrative orchestrator script looks like:

~~~text
Child status=0
--- stdout (report) ---
{"ok":true,"source":"bash"}
--- stderr (startup log) ---
[project] Starting report; mode=demo
~~~

**Do not confuse launcher output with report output:** the standalone <code>report.json</code> file contains only the JSON line generated by the main script. The screen displays headers because the **launcher** is demonstrating stream separation. In real CI, the JSON artifact should be published separately after schema validation.

### 23.2. What Proves BASH_ENV Was Loaded?

The main script uses the <code>project_note</code> function and <code>PROJECT_REPORT_MODE</code> variable **without defining them itself**. They were created in child Bash when the `BASH_ENV` file was read before the main script.

For comparison, try calling the same child Bash with <code>BASH_ENV=</code>; without another definition source, <code>project_note</code> will not exist. The script might print an error to stderr yet still exit 0 if the final <code>printf</code> succeeds — illustrating why you must test **output correctness** and script error handling, not only exit status.

### 23.3. Why Is This Example Not Yet a Production CI System?

- <code>mktemp -d</code> creates a temporary directory, yet the example has no retention policy for reports after script exit: cleanup deletes temp files as a lab exercise.
- The JSON output is just a static string, without **schema validation**.
- The startup file is not yet governed by a trusted image/repository or checked for ownership at privilege boundaries.
- There is no timeout/cancellation/supervision for complex workers.
- When running multiple concurrent workers, filenames, lifecycles, and outputs must be isolated.
- Programs in startup files can create side effects or leak sensitive data into logs if unreviewed.

For real CI, prepare trusted startup files beforehand, launch Bash with minimal `BASH_ENV` scope, capture status, validate artifacts, and only then publish. When sharing just one simple setting, sometimes **exporting an environment variable or using explicit parameters** is clearer than creating an auto-sourced startup script.

## 24. BASH_ENV Implementation Checklist

1. **Identify actual shell:** is the process run with <code>bash</code>, <code>sh</code>, PowerShell, or a non-shell executable?
2. **Identify mode:** ordinary non-interactive Bash, interactive, login, POSIX, or privileged?
3. **Know when startup loads:** before <code>-c</code> body or main script, not after the script has already started.
4. **Distinguish <code>BASH_ENV</code> from <code>~/.bashrc</code>:** interactive files must not be implicitly pulled into CI.
5. **Pass variable via environment:** use single-command assignment or intentional <code>export</code>.
6. **Use trusted absolute paths:** do not expect Bash to find startup files via `PATH`.
7. **Check ownership and write permissions:** a `BASH_ENV` file is **executable shell code**.
8. **Minimize scope:** avoid global `BASH_ENV` across all jobs if only one step needs it.
9. **No prompts or TTY dependencies:** never let startup wait for input in cron/CI.
10. **Do not write to stdout:** primary data output must stay clean; conditional diagnostics to stderr.
11. **Do not change cwd arbitrarily:** main scripts may rely on relative paths.
12. **Do not change shell options for all scripts:** <code>set -e/-u</code>, <code>pipefail</code> need explicit contracts.
13. **Limit aliases:** functions/executables are easier to test in non-interactive Bash.
14. **Manage `PATH` carefully:** avoid untrusted directories and duplicate prepends.
15. **Do not download/run network code at startup:** reduce supply-chain risk.
16. **Account for nested Bash:** multiple processes may load the startup file repeatedly.
17. **Understand OS differences:** cron, SSH, containers, WSL, Git Bash, and PowerShell do not share the same startup environment.
18. **Do not rely on `BASH_ENV` across disallowed privilege boundaries:** let trusted launchers choose startup files.
19. **Check version and options:** <code>BASH_VERSION</code>, <code>$-</code>, <code>shopt</code>, <code>set -o</code> as needed.
20. **Test missing/unreadable file cases:** emit proper errors and exit status rather than assuming silent ignore.
21. **Test unset `BASH_ENV` case:** scripts behave predictably when the variable is unset/empty.
22. **Test stdout/stderr separately:** prevent banners/debug output from breaking JSON/CSV.
23. **Verify main script exit code:** do not let logging/cleanup mask failure codes.
24. **Do not log secrets:** xtrace, env dumps, and status reports must all be controlled.
25. **Prefer explicit config when simpler:** `BASH_ENV` is useful, not the default choice for every script.

---

**Key Takeaway:** <code>BASH_ENV</code> is a startup mechanism **specific to Bash in eligible non-interactive modes**. When this variable is passed through the environment, Bash can read and execute the specified file **before** <code>bash -c</code> or the main script; it **does not search for the file via PATH**. Commands in the initialization file alter **the new Bash's environment**, do not automatically modify the parent shell, and can re-run in **each child Bash** inheriting the variable. Do not confuse `BASH_ENV` with <code>~/.bashrc</code>, POSIX-compatible <code>ENV</code>, or PowerShell profiles. In automation/CI, use a short, non-interactive, stdout-silent file with trusted path and ownership; actively manage `PATH`, shell options, variable scope, and exit codes. When local and CI behaviors differ, identify **the exact process, mode, environment, and startup file** before editing the main script.