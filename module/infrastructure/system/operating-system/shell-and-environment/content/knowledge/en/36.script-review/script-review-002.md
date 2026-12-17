# Reviewing Inheritance, Scope, and Configuration Precedence

## 1. Why must a script review ask "where did this value come from?"

A shell script might work properly on a developer's machine yet use the wrong database, wrong executable, or wrong permissions when moved to CI. Upon inspection, you see:

~~~bash
printf 'Target environment: %s\n' "$APP_ENV"
deploy-tool --target "$APP_ENV"
~~~

Looking at these two lines alone cannot answer:

- Was <code>APP_ENV</code> set by the script or passed in by a **parent process**?
- Is it an unexported shell variable, or an exported environment variable?
- At which step was it overridden by a config file, command-line option, profile, or CI job?
- If run in a subshell, if the script is <code>source</code>d, invoked via <code>bash script.sh</code>, or called through <code>sudo</code>, does it see the same value?
- Which <code>deploy-tool</code> is chosen from <code>PATH</code>, aliases, functions, or modules?
- Is the final value determined by **the application's own precedence rules** or merely by the order of assignment statements?

The lesson **"Reviewing Inheritance, Scope, and Configuration Precedence"** belongs to the **Script Review** chapter in the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. According to the module objectives, learners must master the shell, paths, quoting, environment variables, pipelines, exit codes, scripting, process control, and PATH configuration, while distinguishing Bash, PowerShell, and CMD for safe, testable automation.

In a review, a script is not merely a sequence of statements. It is also **the intersection of launchers, process environments, startup files, config files, arguments, command resolution, and secret sources**. Ignoring this provenance chain means a seemingly minor change can make local, CI, and service behavior diverge.

**Learning objectives:**

1. Distinguish **inheritance**, **scope**, and **precedence** of configuration, rather than treating them as synonyms.
2. Read process-tree diagrams to determine which variables can flow from parent to child and why the reverse cannot happen directly.
3. Review Bash: <code>export</code>, <code>source</code>, subshells, function <code>local</code>, startup files, <code>PATH</code>.
4. Review PowerShell: process environment, scopes, script/dot-sourcing, modules, profiles, preference variables.
5. Review CMD: <code>set</code>, <code>setlocal</code>, <code>endlocal</code>, percent/delayed expansion, <code>ERRORLEVEL</code>.
6. Build a **config precedence contract** for a CLI or application; do not assume every tool follows the same order.
7. Trace the provenance of the final value without writing credentials to logs.
8. Detect conflicts among flags, environment, config files, defaults, and launchers such as CI/systemd/Task Scheduler.
9. Design tests independent of personal profiles, incidental PATHs, and terminal state.
10. Write code review comments with evidence, remediation, regression tests, and remaining unverified limits.

**Safety scope:** examples use lab directories, dummy values, and unprivileged processes. Do not print the full environment if secrets are present, do not modify production registry/ACLs/sudoers/services, do not <code>source</code> untrusted files, and do not use <code>eval</code>/<code>Invoke-Expression</code> to "grab config quickly".

## 2. Three independent concepts: inheritance, scope, precedence

| Concept | Question | What to review |
| --- | --- | --- |
| **Inheritance** | Where does a new process/session get its initial values? | Launcher, parent-child, exported environment, startup chain |
| **Scope** | Where and until when does an assignment or function exist? | Current shell/subshell, function local/global, PowerShell script/module, CMD setlocal |
| **Precedence** | When multiple sources set the same key, which source wins? | CLI flags, config file, env, defaults, override order, tool-specific rules |

An easily confused example:

~~~bash
APP_MODE=check
bash -c 'printf "Child sees: <%s>\n" "$APP_MODE"'
~~~

In standard Bash, <code>APP_MODE</code> was just assigned as a shell variable and **not exported**, so the child Bash normally **does not receive** that value via the environment. If a variable with the same name was already marked exported earlier, a subsequent assignment can still retain the export attribute; thus a review must check the **initial state** before concluding.

~~~bash
export APP_MODE=check
bash -c 'printf "Child sees: <%s>\n" "$APP_MODE"'
~~~

Now the child inherits the value through the process environment at launch. This is **inheritance**, which says nothing yet about whether a CLI flag <code>--mode=report</code> takes higher precedence than the environment inside the application.

### 2.1. A three-dimensional check

~~~text
Parent shell:   exported APP_MODE=check
  |
  +-- child shell: inherits APP_MODE=check
        |
        +-- config file says APP_MODE=report
        |
        +-- CLI argument --mode=validate

Question A: child initially sees which value?     -> inheritance
Question B: editing APP_MODE in child changes whom? -> scope
Question C: application finally chooses which?     -> precedence policy
~~~

The answer to Question C **cannot be inferred** solely from flag names or how a variable is passed. The application must declare or implement precedence, and the reviewer must verify it from source/tests.

### 2.2. A value can pass through many layers before use

Consider a key <code>TIMEOUT</code>:

- CI sets <code>TIMEOUT=10</code> for the runner.
- A shell startup file changes it to <code>TIMEOUT=15</code>.
- A sourced script file sets <code>TIMEOUT=20</code>.
- The CLI is invoked with <code>--timeout 30</code>.
- The application has a default of 5 when no other source is present.

**Do not assume the final value is 30** without knowing how the application parses flags/config; a launcher may drop the flag, the tool may not support the flag, or the script may place the flag incorrectly. A review must separate the **shell value** before invocation from the **effective value** inside the application.

## 3. Process tree: parents pass environment, children cannot mutate parent upward

A process is created by the operating system with a set of environment strings at launch time, typically based on what the launcher passes or inherits. A child can change **its own** environment, but cannot use an ordinary assignment to directly mutate the environment of an already-running parent process.

~~~mermaid
flowchart TD
    A["Terminal / CI / service launcher"] --> B["Parent Bash or PowerShell"]
    B -->|"Exported/inherited env snapshot"| C["Child shell"]
    B -->|"Exported/inherited env snapshot"| D["Native executable"]
    C -->|"Child sets variable"| E["Grandchild"]
    C -.->|"Cannot mutate parent env upward"| B
    E -.->|"Cannot mutate grandparent env upward"| B
~~~

### 3.1. Environment is not a shared data table

When a child starts, it gets **its own copy of the environment**. If the parent later changes a variable, an already-running child does not automatically update. If the child changes a variable, the parent does not automatically change.

A process can communicate with its parent via stdout, IPC, files, or APIs, and the parent **can deliberately** read that output and update its own state. Do not confuse intentional data exchange with a child directly mutating the parent's environment.

### 3.2. Process environment and shell variables are two separate layers

In Bash, an unexported shell variable is usable in the current shell, but is not automatically placed in the environment when execing a child. In PowerShell, <code>$env:NAME</code> represents the process environment; a regular <code>$NAME</code> is a scoped PowerShell variable and does not automatically become an environment variable.

### 3.3. A launcher may pass a reconstructed environment

Not every launcher simply passes the parent environment verbatim. CI runners, systemd, Windows Task Scheduler, <code>sudo</code>, container runtimes, and SSH servers may construct, sanitize, or inject their own variables. Always inspect the **actual task environment**, rather than inferring from the reviewer's terminal.

## 4. Workflow for reading a script by configuration origin

During code review, before arguing "which value wins", list the sources:

1. **Built-in defaults:** values hardcoded in the tool or wrapper.
2. **Config files:** path, schema, owner, read timing.
3. **Environment:** inherited from launcher plus subsequent assignments/exports.
4. **CLI flags/arguments:** options passed to the actual executable, parsing order.
5. **Startup configuration:** shell profile/rc, BASH_ENV, PowerShell profiles, CMD AutoRun where applicable.
6. **Runtime overlays:** feature flags, network config, secret stores, remote config.
7. **Dynamic state:** cwd, PATH/module path, temporary variables, runtime-reloaded config.

### 4.1. Use a provenance table for each critical key

| Key | Initial source | Overridden in script? | Effective consumer | Risk |
| --- | --- | --- | --- | --- |
| <code>APP_ENV</code> | CI job config | Yes, sourced file | deploy client | Deploy to wrong environment |
| <code>PATH</code> | Runner image | Yes, startup script | command lookup | Run wrong binary |
| <code>HOME</code> | OS/launcher | No | runtime config lookup | Read wrong profile |
| <code>DB_URL</code> | Secret store | Possibly, .env | application | Secret leak / wrong data target |
| <code>LOG_LEVEL</code> | default | CLI flag | logger | Excessive logging / missing logs |
| <code>LC_ALL</code> | launcher | command-scoped | parser/sort | Altered ordering/culture |

Rows are illustrative; the **effective source must be proven** by the tool's behavior/documentation in the real system.

### 4.2. Indicators to look for in code

| Group | Indicators |
| --- | --- |
| Bash | <code>export</code>, <code>unset</code>, <code>source</code>/<code>.</code>, <code>local</code>, <code>readonly</code>, <code>declare -x</code> |
| Shell startup | <code>bash -l</code>, <code>-i</code>, <code>BASH_ENV</code>, <code>.bashrc</code> |
| Path resolution | <code>PATH=...</code>, <code>command -v</code>, function/alias definitions |
| PowerShell | <code>$env:</code>, <code>Set-Variable</code>, <code>Set-Item Env:</code>, <code>. $path</code>, <code>Import-Module</code> |
| CMD | <code>set</code>, <code>setlocal</code>, <code>endlocal</code>, <code>%VAR%</code>, <code>!VAR!</code>, <code>call</code> |
| App CLI | <code>--config</code>, <code>--profile</code>, <code>--env</code>, <code>--no-...</code>, opposing flags |
| CI/services | Workflow env overlays, scheduler account, working directory, service unit environment |

Not every line containing the word <code>config</code> loads data with the same semantics. Read the parser and where the key is consumed, not just the filename.

## 5. Precedence is an application contract, not a universal shell law

A common model is:

~~~text
explicit CLI flag > environment > configuration file > default
~~~

Yet this is **only one design choice**. Another tool may let a config file override the environment, let a profile override global config, resolve multiple <code>--config</code> flags as last-wins, or use an environment variable to **select the config file** rather than set the final value.

### 5.1. Mock table to distinguish "precedence" from "assignment order"

Suppose DemoApp declares:

| Source | Example | Assumed precedence |
| --- | --- | --- |
| CLI flag | <code>--mode validate</code> | 1 (highest) |
| Environment | <code>DEMO_MODE=report</code> | 2 |
| Config file | <code>mode: check</code> | 3 |
| Built-in default | <code>mode=check</code> | 4 |

If all four sources are present and the parser honors this contract, the final mode is <code>validate</code>. However, if a shell wrapper **does not forward the CLI flag** to the application or places it in the wrong position, the result can differ.

### 5.2. Suspicious patterns in review

~~~bash
MODE=check
. ./settings.sh
MODE=report
demo-tool --mode "$MODE"
~~~

At the current shell level, the final assignment normally sets <code>MODE=report</code>. However, the settings file may do other work, trigger side effects, or alter functions/PATH. At the application level, the flag may beat the config file **if the parser supports that flag**. Do not conclude just by reading the order of four lines.

### 5.3. Precedence can vary per key

An application might give CLI precedence for <code>--port</code> while requiring credentials from a protected store, or merge certain lists while overriding scalar keys. Reviewers must ask:

- Is there deep merge or full-object replacement?
- For arrays, is it append or replace?
- Does null/empty mean "clear value", "use default", or error?
- Are keys case-sensitive?
- Which sources are allowed to write secrets?
- Does changing config require restart/reload or is it read per invocation?

**Do not invent a generic precedence table** without a spec or tests for each key group.

## 6. A proper debugging model: separate "passed" from "selected"

A review should distinguish at least three checkpoints:

~~~mermaid
flowchart LR
    A["Launcher env + startup sources"] --> B["Shell effective variables"]
    B --> C["Child process env + argv"]
    C --> D["Application config parser / precedence"]
    D --> E["Effective application settings"]
    E --> F["Observed behavior"]
~~~

- **Checkpoint B:** variables and command resolution in the shell before invocation.
- **Checkpoint C:** argv/environment that actually reaches the child process.
- **Checkpoint E:** configuration the app finally selects after parser/precedence.

### 6.1. A right value at B does not guarantee C

An unexported shell variable may exist at B without entering the child at C. Bad quoting can split `--mode "safe test"` into two arguments. A wrapper might build argv and invoke `eval`, causing the parser to run again.

### 6.2. A right value at C does not guarantee E

The application may read a higher-priority config file, ignore an unrecognized environment key, parse a CLI option last, or apply a policy override. When debugging, look for a safe app API/log for **effective non-secret settings**; do not print all environment variables and assume they are the configuration actually used.

### 6.3. Behavioral tests are essential evidence

Docs may describe precedence while a specific code version has a bug; a log line printing effective config might also be emitted before a final override. When reviewing critical automation, run **small controlled tests** with distinct sentinel values and assert behavior rather than relying on intuition.


## 7. Bash: shell variables vs exported environment variables

In Bash, <code>NAME=value</code> creates or assigns a shell variable in the current shell. <code>export NAME</code> marks the variable to be placed into the environment of child processes. <code>export NAME=value</code> does both.

### 7.1. Isolated experiment using a subshell

~~~bash
(
    unset LESSON_SCOPE

    LESSON_SCOPE=local-only
    printf 'Current shell: %s\n' "$LESSON_SCOPE"

    /bin/sh -c 'printf "Child before export: <%s>\n" "$LESSON_SCOPE"'

    export LESSON_SCOPE
    /bin/sh -c 'printf "Child after export: <%s>\n" "$LESSON_SCOPE"'
)
~~~

**Expected result:** inside the subshell, the first line displays <code>local-only</code>; the child before export sees an empty/absent variable; the child after export receives <code>local-only</code>. The lab uses <code>unset</code> inside a subshell to clear any prior export attribute without altering the learner's terminal shell.

**Review point:** an unexported variable is a common cause when a script contains <code>APP_CONFIG=...</code> and then runs <code>python</code>, <code>node</code>, <code>git</code>, or a binary that reads environment from its own process.

### 7.2. Export attribute does not mean snapshot timing

~~~bash
(
    export LESSON_SCOPE=first
    /bin/sh -c 'printf "Child A: %s\n" "$LESSON_SCOPE"'

    LESSON_SCOPE=second
    /bin/sh -c 'printf "Child B: %s\n" "$LESSON_SCOPE"'
)
~~~

If the variable retains its export attribute, child A receives <code>first</code> while child B receives <code>second</code>. There is no shared environment object between the two children. Each child receives the environment at **the moment it is created**.

### 7.3. Temporary variable prefix before a command

~~~bash
(
    unset LESSON_SCOPE

    LESSON_SCOPE=only-this-command /bin/sh -c \
        'printf "Child: %s\n" "$LESSON_SCOPE"'

    printf 'Parent after: <%s>\n' "${LESSON_SCOPE-}"
)
~~~

In Bash/POSIX shells, an assignment prefix before a simple command executing an external executable typically applies to that command's environment without necessarily persisting in the calling shell afterward. Certain **special builtins, functions, and shell options** have different semantics: when reviewing complex code, inspect the exact invocation form instead of generalizing from a single external command.

### 7.4. unset differs from setting an empty string

~~~bash
unset APP_MODE
APP_MODE=''
~~~

These are two distinct states for an application with logic:

- **Unset:** key is absent from the environment; a default may apply.
- **Present but empty:** key exists with an empty value; may be interpreted as "clear", invalid, or a meaningful setting.

In Bash, parameter expansions <code>${APP_MODE-default}</code> and <code>${APP_MODE:-default}</code> also syntactically distinguish unset from empty. Reviewers must check both the application parser and the exact shell expansion.

### 7.5. Readonly is not a security sandbox

<code>readonly NAME</code> causes the shell to reject subsequent assignment/unset in that scope according to shell rules. However, code running under the same account still has that account's filesystem and network privileges; <code>readonly</code> **does not prove a config source is trusted** and does not replace authorization.

## 8. Bash: source, subshell, function local, and how state leaks out

A script file can be invoked as:

~~~bash
# Only use scripts you own and have reviewed.
bash ./trusted-task.sh
. ./trusted-task.sh
( . ./trusted-task.sh )
~~~

These three forms have **different scope boundaries**:

| Form | Process/scope | Where do variables and cwd change? |
| --- | --- | --- |
| <code>bash file.sh</code> | Bash child process | Child state; parent is not automatically modified |
| <code>. file.sh</code> | Sourced in current shell | Current shell state may be modified |
| <code>( . file.sh )</code> | Sourced in subshell | Subshell state, does not propagate back to parent |
| <code>./file.sh</code> | Direct execution via shebang if valid | Separate child process; needs execute/path permissions |

### 8.1. Loading a config file via source is **executing shell code**

~~~bash
# This is source-code loading, not a generic .env parser:
. "$config_file"
~~~

A sourced file can alter <code>PATH</code>, cwd, functions, traps, and options, invoke commands, or access secrets with the caller's privileges. If the file has inappropriate write permissions, the problem goes beyond precedence: it is also a **trust-boundary risk**.

When only key-value data is needed, use a parser with a schema and allowlist rather than sourcing untrusted files.

### 8.2. Function local: shadowing and lifetime

~~~bash
(
    MODE=outer

    show_mode() {
        local MODE=inner
        printf 'Function: %s\n' "$MODE"
    }

    show_mode
    printf 'Outside: %s\n' "$MODE"
)
~~~

**Expected in Bash:** the function sees <code>inner</code>; after the function finishes, the outer variable remains <code>outer</code>. <code>local</code> is not a standard POSIX sh keyword; when using Bash-specific code, declare <code>#!/usr/bin/env bash</code> or pin the Bash interpreter.

### 8.3. Dynamic scoping and nested functions

In Bash, local variables of a calling function can be seen by inner called functions via **dynamic scoping**. Therefore, a <code>local PATH=...</code> or <code>local APP_ENV=...</code> can affect commands and functions invoked while that function is active.

Do not read <code>local</code> as "a variable cannot affect other functions". Review side effects across the **call tree**, not only the current file.

### 8.4. Using output to return data from child to parent

~~~bash
(
    result=$(/bin/sh -c 'printf "computed-value"')
    printf 'Captured result: %s\n' "$result"
)
~~~

The child does not assign a variable directly in the parent; the parent **explicitly captures stdout** and assigns the variable. Command substitution strips trailing newlines and does not preserve NUL bytes in a binary-safe way. If a config value is binary or structured data, use an appropriate file/IPC/API channel.

### 8.5. Export inside a subshell does not exist in the parent

~~~bash
(
    unset APP_ENV
    ( export APP_ENV=staging )
    printf 'Outer subshell sees: <%s>\n' "$APP_ENV"
)
~~~

**Expected:** the value does not appear in the scope outside the inner subshell. Reviewers frequently see bugs where a script runs <code>./activate-env.sh</code> and expects the parent shell's PATH to change. If the goal is to modify the current shell, use an appropriate mechanism such as sourcing a **trusted file**; if the goal is automation, prefer a launcher passing explicit env instead of ambiguous profile activation.

## 9. Bash: startup files, BASH_ENV, and login/interactive modes

Initial inheritance can be modified by **startup scripts** before business logic runs. Bash reads startup files depending on invocation flags and mode.

| Typical mode | Commonly involved startup sources | What to check |
| --- | --- | --- |
| Interactive login Bash | <code>/etc/profile</code> and one of the user's login files | PATH, aliases/functions, exports |
| Interactive non-login Bash | <code>~/.bashrc</code> | Terminal/tool-specific settings |
| Noninteractive Bash | May read file via <code>BASH_ENV</code> | Launcher env and BASH_ENV path |
| Bash with <code>--noprofile</code> | Skips corresponding login profile lookup | Does not mean an empty env |
| Bash with <code>--norc</code> | Skips corresponding interactive .bashrc lookup | Does not skip all config/app files |
| POSIX sh mode | Rules differ by shell and mode | Do not assume directly from Bash |

### 9.1. Testing a child Bash without reading normal profiles

~~~bash
# Only if /bin/bash exists and env supports -i.
env -i PATH=/usr/bin:/bin HOME=/tmp \
    /bin/bash --noprofile --norc -c '
        printf "Bash=%s\n" "$BASH_VERSION"
        command -v sh
    '
~~~

This is **environment minimization**, not a sandbox. The child still runs with the launcher's user rights, filesystem, and network permissions. Because the environment is rebuilt, <code>BASH_ENV</code> from the parent is not carried over unless redeclared; however, an application can still read its own config files.

### 9.2. Do not rely on interactive profiles to fix CI

If a CLI is only added to <code>PATH</code> in <code>~/.bashrc</code>, a noninteractive CI job may not find it. The proper fix is usually **pinning the toolchain and PATH in the job contract**, not editing shell startup files to smuggle in dependencies.

### 9.3. BASH_ENV is a code-loading path

If <code>BASH_ENV</code> points to a file writable by a lower-trust principal while the shell runs with elevated privileges, that is a security risk. Do not source or print the whole suspect file from a privileged shell to observe its behavior; review path/ownership/provenance using an appropriate process.

### 9.4. Startup also affects configuration order

Example:

~~~text
Launcher:            PATH=/usr/bin:/bin
Bash startup file:    PATH=/opt/tools/bin:/usr/bin:/bin
Script:               PATH=/usr/local/bin:$PATH
Child tool lookup:    /usr/local/bin -> /opt/tools/bin -> /usr/bin -> /bin
~~~

This **illustrates an assignment chain**. On a real machine, inspect what PATH holds after each layer and who can modify those directories. A directory prepended to PATH can cause a different executable with the same name to be selected.

## 10. PATH, command resolution, and command name precedence

<code>PATH</code> is a list of search directories for external commands; it is not the executable itself and does not guarantee the right binary. When reviewing a command like:

~~~bash
converter --input "$input"
~~~

ask whether `converter` is:

- A Bash function?
- An alias in an interactive context?
- A builtin/shell keyword?
- An executable resolved from PATH?
- A command cached in the shell's command-hash table?
- A file/script from a directory with inappropriate write permissions?

### 10.1. Observing name resolution in the right shell

~~~bash
# In Bash, read metadata:
type -a converter 2>/dev/null || :
command -v converter || :
~~~

<code>type -a</code> is a common Bash builtin/utility; <code>command -v</code> suits many shells. If the command does not exist, the example simply reports not found without needing to install a program named `converter`.

### 10.2. PATH order is only part of precedence

Aliases, functions, and builtins have shell resolution rules that precede or differ from external PATH lookup depending on the shell. For privileged automation, using an absolute executable path in a trusted directory reduces ambiguity, but **an absolute path does not itself prove the file or its parent directories were not tampered with**.

### 10.3. Quoting a path does not make the source trusted

~~~bash
export PATH="$HOME/bin:$PATH"
~~~

Quoting preserves the intended value, yet if <code>$HOME/bin</code> is writable by someone untrusted relative to the job consumer, PATH can select an unexpected binary. Code review must inspect **provenance, owner/ACLs, and the directory chain**, not only syntax.

### 10.4. Do not use global PATH mutation as an experiment

To test a PATH order, spawn a child process with a custom environment or a subshell. Never edit <code>/etc/profile</code>, Windows System PATH, or a shared CI runner image just to see which tool gets picked.

## 11. Scope of shell options, traps, and aliases also affects configuration

Configuration is not just variables named <code>APP_MODE</code>. Shell behavior also depends on:

- <code>set -e</code>/<code>errexit</code>, <code>set -u</code>/<code>nounset</code>.
- <code>pipefail</code> in Bash and supporting shells.
- <code>IFS</code> for word splitting.
- <code>CDPATH</code> when changing directories.
- <code>shopt</code> (Bash-specific) for globbing and shell behavior.
- Aliases and functions overriding command names.
- Traps and startup logic.

### 11.1. A sourced file can alter the caller's options

~~~bash
# Demonstrated in a subshell; run only self-authored/reviewed code.
(
    set +e
    printf 'Before: errexit disabled\n'
    set -e
    printf 'After: errexit enabled inside subshell\n'
)
~~~

If <code>set -e</code> is enabled in a sourced file, the caller may continue with altered control flow. **Do not review only values in .env**; a sourced file is shell code that can alter options, aliases, traps, and functions.

### 11.2. Option scope in a subshell

~~~bash
(
    set -o pipefail
    false | cat
    code=$?
    printf 'Subshell pipefail status=%s\n' "$code"
)
~~~

Subshell options do not modify the parent shell. If the script is invoked via <code>bash -c</code> or sourced, behavior differs; reviewers must identify the invocation model.

### 11.3. Shell options can prevent a test itself from running

When testing an expected failure under <code>set -e</code>, place the command inside <code>if</code>/<code>else</code> or isolate test options to capture the numeric code. However, if evaluating the behavior of <code>errexit</code> itself, changing the control-flow context can **mask the original bug**. Tests must preserve the exact precondition.

## 12. Building multi-layer configuration in Bash: contracts and sentinel values

A script may need operators to choose a mode via config file, environment, and CLI. **Define explicit precedence before coding.** For this lesson's sample application:

~~~text
default mode=check
    -> config file mode=report
        -> environment DEMO_MODE=validate
            -> explicit CLI --mode=check
~~~

A later source overrides an earlier one **if supplied and valid**. This is DemoApp's design choice, not a built-in rule of Bash.

### 12.1. Sentinel values to identify the winning layer

| Layer | Key | Value |
| --- | --- | --- |
| Default | mode | <code>check</code> |
| File | mode | <code>report</code> |
| Environment | <code>DEMO_MODE</code> | <code>validate</code> |
| CLI | <code>--mode</code> | <code>check</code> |

You should also test:

1. No additional sources → uses default.
2. File → file overrides default.
3. File + env → env overrides file.
4. File + env + CLI → CLI overrides env.
5. Env unset → no override from environment.
6. Env present but empty → reject or fall back **per spec**.
7. File has unsupported key → fail clearly or warn per contract.
8. Duplicate CLI flag → reject/last-wins/first-wins must be specified.
9. Explicit config file missing → report error intentionally.
10. Invalid value at a lower layer overridden by a higher layer → specify whether all layers are validated.

### 12.2. Do not rely on ambiguous sourcing order

~~~bash
# Error-prone pattern because these files are shell code:
# MODE=check
# . ./shared.env
# . ./local.env
# MODE=${MODE:-report}
~~~

Bash's <code>${MODE:-report}</code> chooses <code>report</code> if MODE is unset or empty; it does not override nonempty values. Sourced files can modify variables, options, cwd, PATH, or execute commands. Reviewers should require provenance and a loader with tested semantics.

### 12.3. Validate before side effects

If `mode` controls deletion, data transmission, or deployment, validation and authorization must occur **before** executing side effects. Do not start a backup/deploy and only then discover an invalid CLI override.

## 13. Shell .env is not automatically a data parser

The <code>.env</code> extension does not guarantee the contents are pure data. **How it is loaded** determines semantics:

| Loading method | Parser | Meaning |
| --- | --- | --- |
| Bash <code>. ./file.env</code> | Shell parser | Executes shell code/expansions |
| Bash <code>source ./file.env</code> | Bash parser | Executes code in current shell |
| Dotenv library | Library-specific grammar | Key-value per custom quote/escape rules |
| systemd <code>EnvironmentFile=</code> | systemd parser | Environment assignments per custom grammar |
| JSON parser | JSON grammar | Data, does not automatically execute shell |
| PowerShell dot-source <code>.ps1</code> | PowerShell parser | Executes in caller scope |

### 13.1. KEY=value can contain shell command substitution

~~~bash
# Harmless shell code line to observe syntax:
APP_MODE=$(printf 'check')
~~~

When sourcing the file, the <code>$(...)</code> portion is executed. Do not treat a regex like "every line has an equals sign" as proof of safety. For files with untrusted writers, never use `source` to read configuration data.

### 13.2. Schema-driven data parser

A file containing only:

~~~text
mode=check
attempts=2
~~~

Illustrative contract:

- UTF-8/ASCII, LF, no BOM if required by parser.
- One key/scalar value per line.
- Only accept keys <code>mode</code>, <code>attempts</code>.
- Mode in <code>check</code>, <code>report</code>.
- Attempts is an integer 1..5.
- Duplicate/unknown/invalid → reject.
- Enforce input size/line limits in real applications.

Do not pass data through <code>eval</code>, <code>bash -c</code>, or <code>Invoke-Expression</code>; use a parser returning typed values and validate them.

### 13.3. Data-only still requires write-access control

A config parsed as JSON does not directly run shell code, yet an untrusted writer can alter endpoints, output paths, or job modes. Depending on business impact, write permissions on the file and parent directories must match the privilege level required to alter the consumer's behavior.

### 13.4. Quoting a path does not change provenance

~~~bash
. "$config_file"
~~~

Quotes keep the path as one argument; **they do not verify its contents**. Likewise, <code>Import-Module</code>/dot-sourcing in PowerShell from an untrusted path still loads code even when the path is properly quoted.

## 14. Precedence and merging take many forms

| Value type | Possible policy | Risk |
| --- | --- | --- |
| Scalar string | Replace | Unexpected source wins |
| Boolean | True/false/tri-state | Empty/<code>0</code>/<code>false</code> misinterpreted |
| Number | Parse/validate/cast | Locale, negative values, overflow |
| List | Append, prepend, replace | Unwanted stale entries remain |
| Object/map | Shallow merge/deep merge | Lower-layer fields survive |
| Path | Relative-to-cwd/config-file or absolute | Wrong file read/written |
| Secret | Store-only or env override | Wrong credential routing / secret leak |
| Repeated flag | First-wins/last-wins/error | Different outcomes when flag repeats |
| Undefined key | Ignore/warn/fail | Typos go undetected |
| Empty value | Clear/fallback/error | Lost default or wiped secret |

### 14.1. File path is also a configuration value

<code>DEMO_CONFIG=/path/settings.json</code> selects the file; the file contains <code>mode</code>. When reviewing `mode`, inspect **two layers**: authority to choose the file and key precedence inside the file.

### 14.2. App precedence is not shell precedence

A shell profile may set <code>DEMO_MODE=report</code> while the app receives <code>--mode=check</code>. The shell only passes the environment and argv; it does not know which option outranks which. **The app parser decides.**

### 14.3. Includes and multiple config files

A program may accept multiple <code>--config</code> flags or include files. Determine file ordering, first/last-wins, array/object merging, include cycles, relative path bases, permissions, and the order of applying env/CLI after merging. Use sentinel keys and tests on the **exact version** when docs are vague.

## 15. Precedence and scope also depend on load timing

A service starting at 09:00 may snapshot environment/config then. If a user edits PATH/config at 09:05, the running process **does not automatically update** unless the app has a refresh/reload mechanism.

### 15.1. Three common timings

- **Startup-only:** read once and stored in memory.
- **Per-invocation:** a new tool invocation reads config each run.
- **Dynamic reload:** watch/poll/signal/notification per contract.

Do not check only whether "the file was edited"; verify whether **the consumer has observed the new version**.

### 15.2. Multiple cache layers

The shell may cache command resolution; the application may cache settings, module loads, connection pools, or feature flags. Do not restart an entire system simply because a file changed and a process has not reflected it; first verify the reload contract and permitted scope.

### 15.3. Printing current env does not show historical env

If a script overrides <code>APP_ENV</code> and then prints logs, the logged value is **post-override**, not the original launcher environment. Use checkpoints/sentinel tests in a lab environment; print only non-sensitive keys.

### 15.4. Negative case on change timing

If business policy requires a restart before changing a production endpoint, an unexpected live reload can introduce risk. Tests should verify not only **which value wins** but also **when the new value takes effect**.
## 16. PowerShell: distinguishing $env:NAME from regular PowerShell variables

PowerShell has multiple variable systems and scopes. These two statements are **not equivalent**:

~~~powershell
$Mode = 'check'
$env:DEMO_MODE = 'check'
~~~

- <code>$Mode</code> is a PowerShell variable in the appropriate scope, accessed through the PowerShell language and variable provider.
- <code>$env:DEMO_MODE</code> is an environment variable of the **current process**. Native child processes or PowerShell child processes launched with an inherited environment can receive it.
- A regular PowerShell variable <code>$Mode</code> **does not automatically** become an environment variable <code>MODE</code> for native executables.

### 16.1. Experiment in a PowerShell test session

~~~powershell
$Mode = 'local-value'
$env:DEMO_MODE = 'environment-value'

[pscustomobject]@{
    PowerShellVariable = $Mode
    EnvironmentValue   = $env:DEMO_MODE
}
~~~

These belong to two separate systems. If a native program reads <code>DEMO_MODE</code> solely from the process environment, it will not see <code>$Mode</code> unless the wrapper **explicitly passes it via argv, stdin, file, or environment**.

### 16.2. Avoid polluting a real session

~~~powershell
# Demo scope: use a fresh variable name and restore state.
$wasPresent = Test-Path Env:DEMO_MODE
$oldValue = if ($wasPresent) { $env:DEMO_MODE } else { $null }

try {
    $env:DEMO_MODE = 'temporary-demo-value'
    Write-Output "Demo variable present: $([bool](Test-Path Env:DEMO_MODE))"
}
finally {
    if ($wasPresent) {
        $env:DEMO_MODE = $oldValue
    }
    else {
        Remove-Item Env:DEMO_MODE -ErrorAction SilentlyContinue
    }
}
~~~

This pattern illustrates restoring within a session; PowerShell 5.1 and 7.x can handle empty vs unset environment values differently. For tests requiring exact empty/unset semantics, launch a **fresh child process with an explicit environment map**, rather than relying on an old session's state.

### 16.3. Environment values in PowerShell are strings

Even if <code>$Retries = 3</code> is numeric, the corresponding environment variable is text. A native tool parses the string <code>"3"</code> per its own contract. Text such as <code>false</code>, <code>0</code>, <code>1</code>, or an empty string does not automatically evaluate to equivalent Booleans in every program.

## 17. PowerShell scopes: Global, Script, Local, Private, and module boundaries

PowerShell has a scope chain. Assignments and lookups can affect parent/child scopes according to specific rules, distinct from the process environment.

### 17.1. A function scope example

~~~powershell
$Mode = 'outer'

function Show-LessonMode {
    $Mode = 'inner'
    Write-Output "Function scope: $Mode"
}

Show-LessonMode
Write-Output "Caller scope: $Mode"
~~~

Normally, assigning <code>$Mode='inner'</code> inside a function creates/updates the variable in the function's scope; when the function exits, <code>$Mode</code> in the caller remains <code>outer</code>. However, if the function intentionally uses <code>$global:Mode</code>, <code>$script:Mode</code>, or <code>Set-Variable -Scope ...</code>, it can mutate another scope.

### 17.2. Scope prefixes

| Prefix/Scope | Common meaning | What to review |
| --- | --- | --- |
| <code>Local</code> | Current scope | Could a function/script accidentally shadow a variable name? |
| <code>Script</code> | Nearest script scope | Do multiple functions in the same script share mutable state? |
| <code>Global</code> | Global scope in runspace/session | Does library code pollute the session? |
| <code>Private</code> | Attribute restricting visibility to child scopes | Not OS security or a secret vault |
| <code>Using</code> | Reference mechanism in certain remote/job/thread contexts | Serialization/copy/reference semantics differ |

### 17.3. Dot-sourcing and invocation

~~~powershell
# Illustrated only with reviewed scripts:
# . './trusted-settings.ps1'  # Executes in caller scope
# & './trusted-settings.ps1'  # Invokes script in script scope
~~~

Dot-sourcing exposes variables and functions defined in the script inside the caller scope. Invoking with <code>&</code> typically creates an appropriate script scope, yet **does not create a sandbox**: the invoked file still holds the process's read/write and network permissions. When process-level isolation is required, use a child PowerShell process with a controlled environment.

### 17.4. Modules have their own session state

A module can maintain private/module session state and module-scoped variables while exporting functions/cmdlets to the caller. Do not assume a <code>$script:</code> variable inside a module is the same <code>$script:</code> as the importing file. Review module boundaries and exported commands instead of treating all scopes as a single global dictionary.

### 17.5. State leaking to callers via dot-sourcing can be a bug

If a dot-sourced reusable library alters <code>$ErrorActionPreference</code>, <code>$PSDefaultParameterValues</code>, or a function matching an existing command name, subsequent steps can change behavior. Tests should record caller state before/after library invocation if the contract forbids side effects.

## 18. PowerShell preference variables are scoped configuration

PowerShell includes preference variables such as:

- <code>$ErrorActionPreference</code>: handling of non-terminating errors from PowerShell commands.
- <code>$WarningPreference</code>: warning behavior.
- <code>$VerbosePreference</code>: verbose output behavior.
- <code>$InformationPreference</code>: information stream behavior.
- <code>$ProgressPreference</code>: progress reporting.
- <code>$PSDefaultParameterValues</code>: default parameter values for cmdlets/functions.
- <code>$PSNativeCommandArgumentPassing</code>: native argument passing in modern PowerShell 7 versions.
- <code>$PSNativeCommandUseErrorActionPreference</code>: native error behavior in supporting versions.

These variables are not like Unix exported environment variables: they are **PowerShell session/config state** with their own rules and scope persistence.

### 18.1. Explicit parameters can override general preferences

~~~powershell
# Illustrating cmdlet invocation in a lab:
Get-Item -LiteralPath './missing-fixture.txt' -ErrorAction SilentlyContinue
~~~

<code>-ErrorAction</code> at invocation is an **explicit common parameter** for supporting cmdlets that can override how non-terminating errors are handled relative to the current scope preference. Do not assume all native programs also support <code>-ErrorAction</code>.

### 18.2. Preference state can be altered in a wide scope

~~~powershell
# Test inside a function to isolate assignment to local scope.
function Invoke-LessonCheck {
    $ErrorActionPreference = 'Stop'
    Get-Item -LiteralPath './missing-fixture.txt' |
        Out-Null
}
~~~

When the function is called, qualifying errors can become terminating errors. In real scripts, use <code>try/catch</code> for expected failures. If a library sets <code>$global:ErrorActionPreference</code> without authorization, that is a **side effect on caller configuration** worth flagging in review.

### 18.3. $PSDefaultParameterValues and hidden effects

~~~powershell
# Session configuration can change defaults for many commands:
# $PSDefaultParameterValues['*:ErrorAction'] = 'Stop'
~~~

If set in a profile or module, a command that omits <code>-ErrorAction</code> can still behave differently. Reviewers must look for sources of default parameter values, not just the failing line.

### 18.4. Native exit status remains a separate layer

<code>$LASTEXITCODE</code> tracks native executable status; <code>$?</code> reflects Boolean success of a PowerShell statement/pipeline; preference variables apply per engine/version. A failure-propagation review must distinguish **PowerShell error policy** from **application config precedence** and **numeric native exit status**.

## 19. PowerShell profiles, module paths, and command selection

In Windows PowerShell 5.1 and PowerShell 7.x, profile paths and module paths can differ. A script that runs in an interactive terminal may fail in CI under <code>pwsh -NoProfile</code> because the profile configured PATH, modules, or aliases.

### 19.1. Inspect profile paths without loading files

~~~powershell
$PROFILE.CurrentUserCurrentHost
$PROFILE.CurrentUserAllHosts
$PROFILE.AllUsersCurrentHost
$PROFILE.AllUsersAllHosts
~~~

Printing a path does not prove the file exists or was loaded. To verify, check metadata/provenance with appropriate permissions; never dot-source a suspect file into a privileged session.

### 19.2. -NoProfile is startup isolation, not a security sandbox

~~~powershell
# Invoke only if the engine is installed and executable path is pinned:
# pwsh -NoProfile -NonInteractive -File './approved-job.ps1'
~~~

<code>-NoProfile</code> skips PowerShell profiles per launcher rules, yet the child still inherits process environment, PATH, PSModulePath, filesystem permissions, and network access. The script can still import modules/configs itself at runtime.

### 19.3. Inspecting module search paths

~~~powershell
$env:PSModulePath -split [IO.Path]::PathSeparator

Get-Module -ListAvailable |
    Select-Object Name, Version, Path
~~~

PowerShell can auto-load modules during command resolution. If a low-trust user-writable directory sits in a privileged process's PSModulePath, command selection may be affected. Review **paths, owners/ACLs, and the exact module loaded**, not just the command name.

### 19.4. Get-Command to see what the shell selects

~~~powershell
Get-Command git -All -ErrorAction SilentlyContinue
Get-Command curl -All -ErrorAction SilentlyContinue
Get-Command where -All -ErrorAction SilentlyContinue
~~~

A command name can resolve to an alias, function, cmdlet, or native executable. Default command aliases differ between Windows PowerShell 5.1 and PowerShell 7; do not hardcode conclusions from one machine. When testing a job, record actual command type/source and executable version.

### 19.5. PSModulePath is not a "harmless app variable"

It governs module resolution and code loading. Do not prepend shared/untrusted workspaces to a privileged PSModulePath just to make an import succeed. Pin module source, version, and trust; prefer reviewed build/release artifacts.

## 20. PowerShell: Process/User/Machine config layers on Windows

On Windows, an environment variable can be stored at User/Machine scope so that **new processes** created by an appropriate launcher receive or build it into their environment. Running processes maintain their own environment; editing registry-backed environment settings does not automatically update every running process.

### 20.1. Reading by target scope

~~~powershell
# Windows-oriented, read-only:
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'Process')
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'User')
[Environment]::GetEnvironmentVariable('DEMO_MODE', 'Machine')
~~~

Do not treat User/Machine as **application precedence**. They are simply sources of OS-managed persistent environment data combined by the launcher/shell into a process environment per OS mechanisms. Services, schedulers, and remote sessions may receive different environments.

### 20.2. Process assignment does not update the registry

~~~powershell
# Operate only on lab names and restore afterward:
$env:DEMO_MODE = 'check'
~~~

This assignment updates the current process environment. It does not modify User/Machine persistent settings. A native child launched afterward may see the new value if inherited; already-running processes are not updated automatically.

### 20.3. Be careful with setx and PATH

On Windows, <code>setx</code> and persistent environment mutation APIs affect **future launches**, not immediately the current process. Writing PATH improperly can drop entries or mis-expand values; do not alter the learner's Machine/User PATH for labs. Use child/process-scoped PATH when testing precedence.

### 20.4. App-level config still has its own precedence

A PowerShell script might read User-level env <code>DEMO_MODE</code> initially, then read JSON config, and also accept <code>-Mode</code>. The final value is determined by **script logic**. The OS does not automatically enforce <code>-Mode</code> over JSON over environment for custom scripts.

## 21. CMD/batch: set, setlocal, and environment inheritance

In CMD, environment variables are typically read/written via <code>set</code> and <code>%NAME%</code> syntax. When executed inside a batch file or current CMD session, changes from <code>set</code> affect that CMD process's environment and are passed to new child processes per launcher rules. It does not mutate an external parent's environment.

### 21.1. A batch file with temporary scope via setlocal

~~~bat
@echo off
setlocal
set "LESSON_MODE=check"
echo Inside=%LESSON_MODE%
endlocal
rem After endlocal, local environment changes are restored.
~~~

<code>setlocal</code> saves/restores environment variables within the batch per CMD semantics. It is **not** Unix <code>env -i</code>: it does not clear all inherited variables. Nor does it isolate filesystem or network state.

### 21.2. Do not mislead reviewers by saying "endlocal deletes all variables"

If the caller previously had <code>LESSON_MODE=outer</code>, a <code>setlocal</code> block setting <code>LESSON_MODE=inner</code> followed by <code>endlocal</code> typically restores <code>outer</code> rather than unsetting the variable. Distinguish **restoring the previous value** from **removing the key**.

### 21.3. Returning variables out of a batch scope requires a contract

Idioms exist to pass a value out of a <code>setlocal</code> block before <code>endlocal</code> back into the caller, yet they are prone to escaping/expansion bugs. Reviewers should ask:

- Is the batch file intentionally meant to mutate the caller's environment?
- Can the value contain <code>!</code>, <code>%</code>, quotes, or spaces?
- Is it executed at top-level, inside a block, via <code>call</code>, or in a child CMD?
- Can it instead return output data or write a file rather than mutating caller state?

### 21.4. cmd.exe /c and cmd.exe /k are different launchers

<code>cmd.exe /c</code> executes a command and exits; <code>/k</code> keeps the CMD session open. <code>/d</code> disables CMD AutoRun settings per CMD behavior. None of the three guarantees identical PATH/cwd/user identity as the parent. When testing CI, use the exact launcher contract; do not double-click a batch file to infer scheduled-job behavior.

## 22. CMD expansion timing: values can appear "stale" even right after set

CMD uses percent expansion and supports delayed expansion. Inside parenthesized blocks, <code>%NAME%</code> can be expanded when the parser reads the entire block, before any command inside executes.

### 22.1. Common pitfall example

~~~bat
@echo off
setlocal
set "MODE=old"
(
    set "MODE=new"
    echo Inside percent: %MODE%
)
echo After block: %MODE%
endlocal
~~~

In CMD, the <code>echo</code> inside the block may print <code>old</code> due to early percent expansion; the line after the block typically sees <code>new</code>. Reviewers sometimes mistake this for config precedence when it is actually **parsing/expansion timing**, not multiple config sources.

### 22.2. Delayed expansion has trade-offs too

~~~bat
@echo off
setlocal EnableDelayedExpansion
set "MODE=old"
(
    set "MODE=new"
    echo Inside delayed: !MODE!
)
endlocal
~~~

Delayed expansion reads the value after assignment inside a block, yet if data contains exclamation marks, expansion can alter the content. Do not add <code>EnableDelayedExpansion</code> to scripts processing arbitrary user data just to print updated values. Test quoting, encoding, and metacharacters in context.

### 22.3. CALL and additional expansion passes

CMD <code>call</code> and certain idioms cause text to be parsed/expanded again, which can alter the meaning of special characters in data. Never treat <code>call set ...</code> or concatenated command strings as a safe config parser. When constructing arguments, quote/escape according to the exact command contract and constrain inputs.

### 22.4. ERRORLEVEL is status, not a config layer

A batch script may use <code>IF ERRORLEVEL N</code> to check a command's exit status. This syntax normally checks **greater than or equal to N**, not exact equality with N. <code>%ERRORLEVEL%</code> inside blocks is also subject to expansion timing. Do not place error status into a config precedence table alongside <code>MODE</code> or <code>PATH</code>.

## 23. How CMD, PowerShell, and Bash differ in reviews

| Aspect | Bash | PowerShell | CMD |
| --- | --- | --- | --- |
| Internal variable | <code>NAME=value</code> | <code>$Name</code> | <code>set "NAME=value"</code> uses environment |
| Export to native child | <code>export NAME</code> | <code>$env:NAME=...</code> | <code>set "NAME=value"</code> |
| Local function scope | <code>local NAME</code> (Bash) | Function scope / <code>$local:</code> | No equivalent lexical function model |
| Script code loading | <code>. file</code>/<code>source</code> | <code>. file.ps1</code> | <code>call file.cmd</code> runs batch |
| Child isolation | <code>bash file</code>, subshell | Child <code>pwsh</code> / script scope | Child <code>cmd /c</code>, <code>setlocal</code> |
| Startup | login/rc/BASH_ENV per mode | profiles per host/edition | AutoRun per settings/invocation |
| PATH | Directories + shell lookup | Env:PATH + PowerShell command resolution | PATH/PATHEXT + CMD/Windows lookup |
| Expansion | Quotes, parameter expansion, word splitting | PowerShell expression/argument parsing | Percent/delayed expansion |
| Exit status | <code>$?</code>, <code>PIPESTATUS</code> in Bash | <code>$LASTEXITCODE</code>, <code>$?</code> | ERRORLEVEL |

**Note:** this table is an orientation map, not a rule claiming mechanisms across the three shells have identical scope or security properties. For instance, <code>call file.cmd</code> is not a semantic clone of Bash <code>source</code>, and PowerShell script scope is not automatically a child process.

### 23.1. Same PATH name, different delimiters and resolution rules

On Unix, PATH uses <code>:</code>. On Windows, PATH entries use <code>;</code>. In PowerShell, <code>[IO.Path]::PathSeparator</code> provides the OS-specific delimiter. When writing cross-platform scripts, never split a Windows PATH on <code>:</code>, because drive prefixes like <code>C:</code> will be broken.

### 23.2. Variable casing and case sensitivity

Environment variable names are generally case-sensitive on Unix-like systems and case-insensitive under Windows environment semantics. PowerShell variable name resolution follows its own rules. Reviewers should not assume <code>APP_MODE</code> and <code>app_mode</code> are always two independent keys across every OS.

### 23.3. One test script cannot prove all three shells

If an application uses Bash syntax, testing PowerShell takes more than renaming the extension to <code>.ps1</code>. Shell languages differ in parsing, expansion, stream semantics, and scope. Test each adapter/wrapper against its declared contract, pinning the interpreter and shell invocation.

## 24. CI/CD: scopes of workflow, job, step, and child process

CI platforms typically have configuration layers:

~~~text
Repository/workflow defaults
    -> workflow/job environment
        -> step environment
            -> shell wrapper/process environment
                -> application config / CLI options
~~~

This is a **general model**, not a universal priority order across every CI provider. Key names and precedence among workflow-level, job-level, and step-level settings vary across platforms and versions.

### 24.1. Items reviewers must check

- Does the job actually invoke the intended shell (Bash, PowerShell, CMD)?
- How is the working directory chosen for the step?
- Does the environment variable live at workflow/job/step scope, or is it an expression output from another step?
- Will an <code>export</code> set in one step be inherited by the next step? Usually **no** if each step runs in a separate process, unless the provider offers dedicated environment/output files.
- Does secret injection occur only in trusted deployment jobs?
- Are runner images and tool versions pinned or using mutable tags?
- Is PATH modified by the workflow launcher or by an untrusted shell startup file?
- Is CI output from an earlier step parsed as data rather than code?

### 24.2. An export in one step does not automatically carry to the next

~~~bash
# Step A, shell process A:
export DEMO_MODE=report

# Step B, shell process B:
printf 'Mode: %s\n' "$DEMO_MODE"
~~~

If each step executes in its own process without a provider-specific persistence mechanism, Step B does not automatically inherit Step A's assignment. Some CI providers supply **special environment/output files** to pass values to subsequent steps; use official APIs rather than assuming <code>export</code> in one process mutates the parent runner.

### 24.3. Secrets and precedence

A job may receive <code>API_TOKEN</code> from a secret store while a script sources another <code>.env</code> and overwrites it. Review which identity may set secrets, `.env` provenance, precedence, and leakage risks via stdout/stderr/traces.

**Do not grant deployment secrets to untrusted PR scripts** just to test the same precedence as production. Use a test token with the same format when testing parsers.

### 24.4. "It runs locally" is not proof for CI

A local shell has personal profiles, PATH, and modules. CI has a different runner image, shell, checkout root, environment scope, and credentials. The fix is to **declare dependencies explicitly** and verify in CI against the supported environment contract, rather than replicating an entire local environment.

## 25. Cron, systemd, and service scripts: who builds the initial environment?

Cron typically launches jobs with a different environment from an interactive shell. systemd services have directives such as <code>Environment=</code>, <code>EnvironmentFile=</code>, <code>WorkingDirectory=</code>, and <code>User=</code> affecting the process. These launchers establish **pre-script configuration**; scripts do not automatically see personal profiles just because they run as the same user.

### 25.1. Cron does not read ~/.bashrc by default

A cron job invokes <code>sh</code> or a specified script interpreter; startup behavior depends on the scheduler and how the shell is called. Do not add <code>source ~/.bashrc</code> inside cron just to locate a tool, because an interactive profile may print output, alter aliases, cause side effects, or live in an inappropriately writable path.

### 25.2. systemd EnvironmentFile has its own grammar

~~~ini
# Unit model for analysis, not for production deployment.
[Service]
User=example-worker
WorkingDirectory=/var/lib/example-worker
Environment=APP_MODE=check
EnvironmentFile=/etc/example-worker/app.env
ExecStart=/usr/local/libexec/example-worker
~~~

This is data parsed by systemd according to its own rules, not Bash sourcing a file. If the environment file sets a different <code>APP_MODE</code> than <code>Environment=</code>, precedence must be verified against the **systemd version/manual/override semantics**. In particular, systemd directives can be reset/overridden via drop-ins or manager settings. Do not infer purely from line order in one snippet.

### 25.3. systemd drop-ins and effective units

Many service units have drop-in overrides. Reading a single unit file is not always sufficient to know the effective environment, working directory, or ExecStart. In production reviews, inspect the effective unit configuration with authorized tools, distinguish environment files from actual process environments, and do not edit units simply to "test".

### 25.4. Sudo/su, privileged launchers, and env filtering

<code>sudo</code> or <code>su</code> can change user, HOME, PATH, and environment according to policy. A script running under sudo may lose variables exported from the terminal or receive a policy-enforced secure PATH. Using <code>sudo -E</code> to pass the entire environment just to make a test pass can carry over unsafe secrets or PATHs; do not pick it as a default fix.

## 26. Windows Task Scheduler, Services, and PowerShell launchers

On Windows, Task Scheduler typically specifies:

- Program/script executable.
- Arguments passed to the program.
- The <code>Start in</code> field (working directory).
- Account/logon method and privileges.
- Triggers, concurrency/retry, and execution conditions.

### 26.1. A profile shortcut is not equivalent to a scheduled task

Opening PowerShell via Windows Terminal may load a profile and inherit PATH from the launcher; Task Scheduler has a different cwd, account, and process environment. Scripts relying on <code>$PROFILE</code> or personal aliases frequently fail when run by the scheduler.

### 26.2. Process/User/Machine environments do not live-sync

If User PATH is modified, already-running processes (Task Scheduler launcher/service/IDE) may hold an older environment snapshot or construct environments via their own rules. When a scheduled task runs next, the outcome depends on the launcher/service and logon session; do not claim "once PATH is edited, every process sees it immediately".

### 26.3. Cwd and executable paths must be explicit

~~~text
Program/script: C:\Program Files\PowerShell\7\pwsh.exe
Arguments:      -NoProfile -NonInteractive -File "C:\Ops\Scripts\job.ps1"
Start in:       C:\Ops\Work
Run as:         Dedicated service account
~~~

This is strictly a **configuration example**, not a guarantee the paths exist on every machine. The <code>Start in</code> field is not automatically inferred from the location of <code>job.ps1</code>. Review the actual installed executable path, script source ACLs, and working directory.

### 26.4. Do not fix errors by defaulting to Administrator

If a task fails due to path/permission issues, elevating privileges can mask broken access controls. Use a least-privilege service identity, dedicated config/output paths, and test under the job's actual token in an authorized environment.

## 27. SSH, containers, and remote execution: chained boundaries

A remotely executed command is affected by more than the local shell:

~~~text
Local terminal + shell + env
    -> SSH client / container runtime
        -> remote process launcher
            -> remote shell startup + env + cwd
                -> application parser / config
~~~

### 27.1. Local SSH and remote shells have different semantics

~~~bash
# Illustrated only against a verified and authorized remote host:
# ssh test-host 'printf "%s\n" "$HOME"'
~~~

If local Bash uses single quotes, <code>$HOME</code> stays inside the remote command for the remote shell to evaluate. A version using local double quotes would expand <code>$HOME</code> on the local machine first. When reviewing, identify **at which layer the value expands** before drawing conclusions about environment inheritance.

### 27.2. SSH does not forward the entire environment by default

SSH has `SendEnv`/`AcceptEnv` mechanisms, server policies, and remote shell behavior. Do not assume every locally exported variable exists on the remote host. If an application depends on a key, provision it via an official channel and security policy rather than sending tokens on a loggable command line.

### 27.3. Container ENV, runtime -e, and application flags

A container image has default ENVs; the runtime can override environment, mounts, and cwd; an entrypoint script may reassign values; and the final application has its own CLI flags/config precedence. A useful mental model:

~~~text
Image defaults
  -> container runtime environment
      -> entrypoint/script assignments
          -> application CLI/config
~~~

Yet effective precedence of variables and settings depends on the runtime, orchestration system, and application. Under Kubernetes, ConfigMaps, Secrets, and Pod env configs have their own rules; do not infer them from Docker CLI defaults.

### 27.4. Pin image/tool versions for reproducibility

A <code>latest</code> tag can drift. If an application fails on only one runner, record the image digest/version and environment allowlist, rather than mounting host secrets or running <code>--privileged</code> to reproduce it.

## 28. Security review: precedence can let lower-trust sources seize control

A script loading config from multiple sources faces more than correctness bugs. If an untrusted writer can set a **config source with higher precedence than a protected source**, they can alter endpoints, output paths, executable/module paths, policy toggles, or secret references of a privileged job.

### 28.1. Classifying sources by trust tier

| Source | Who normally has write access? | What to check for privileged consumers |
| --- | --- | --- |
| Trusted release artifact | Maintainers/deployment identity | Provenance, signature/version, directory ACL |
| User profile | Respective user | Could a privileged job load it accidentally? |
| CI pull request workspace | Unapproved contributor | Must not receive deployment secrets/privileges |
| Shared folder | Multiple users/groups | File/directory replacement risks? |
| Launcher environment | Parent/runner/service | Who controls launcher config? |
| CLI arguments | Caller/API/workflow | Validation and authorization enforced? |
| Network config/remote flags | Service/remote admin | Auth, integrity, freshness, failed reload |
| Secret store | Authorized principal | Key access, scope, rotation, and logging |

### 28.2. Env overrides can bypass security policy

Suppose an application allows <code>VERIFY_TLS=false</code> from the environment. If a CI runner lets untrusted pull-request scripts set environment variables for a privileged deploy job, a low-trust config could disable validation. Reviewers must examine not only parser precedence, but also **who is authorized to override a sensitive setting**.

One design approach is removing the option to disable TLS in release mode or requiring a higher-trust policy source than any env override. Do not treat all keys as eligible for CLI/environment overrides merely because they share the same config schema.

### 28.3. PATH and module paths are code-selection configuration

<code>PATH</code>, <code>PSModulePath</code>, <code>PYTHONPATH</code>, <code>NODE_PATH</code> (where applicable), or library loading paths govern **which code gets loaded and run**. An improperly writable source at a higher-precedence layer can escalate a config mismatch into a code-loading vulnerability. Review write permissions on both files and parent directories, symlinks/reparse points, and artifact integrity.

### 28.4. Environment variables can contain secrets

Do not run:

~~~bash
# DO NOT run in public logs:
# env
# set -x
~~~

to capture the full environment of a production process. Variables such as tokens, passwords, proxy credentials, and cloud secrets can end up in logs. Use an **allowlist of keys**, log present/missing status or origin labels, and for sensitive values log only type/validation results rather than contents.

### 28.5. Protect "effective config" from secret leakage

A command like <code>--show-config</code> can be very useful, yet if it prints passwords/tokens, the output creates exposure risk. In production, use a **redacted effective-config view** or policy-compliant audit metadata. Do not assume output is safe just because a command is read-only.

### 28.6. Config files may have been tampered with before chmod

If a script/config source was previously writable by a low-trust user, tightening current permissions does not prove the contents were never modified. Compare against a trusted release/provenance and follow incident response if tampering is suspected. Absolute paths, proper quoting, or self-computed hashes of untrusted files **do not establish independent trust**.

## 29. Workflow for tracing an overridden value

When reviewing a script with tangled config precedence, follow an ordered workflow instead of changing variables indiscriminately:

### 29.1. Step 1 — state the exact mismatch

> When the job runs under noninteractive PowerShell 7 on runner X, the expected mode is <code>check</code> from the CLI flag, but the app actually uses <code>report</code> from the config file. No secrets are present in the fixture.

The description must distinguish the **passed value**, the **value chosen by the app**, and the **final behavior**.

### 29.2. Step 2 — list writers/sources and trust

Record all sources for the specific key: default, file, env, CLI, profile, remote config. Mark who can edit each source, which file is read, and which process consumes it.

### 29.3. Step 3 — capture baseline from working/failing contexts

| Field | Working | Failing |
| --- | --- | --- |
| Shell/edition | Bash interactive | Bash noninteractive |
| Launcher | Developer terminal | CI step |
| App version | 1.2.0 | 1.2.0 |
| Config file | local example | checkout example |
| Env key present | yes | no |
| CLI flag | explicit | explicit |
| Effective mode | check | report |
| Secrets | Redacted | Redacted |

Table data is **hypothetical**. Real review tables must record observed measurements, not guesses.

### 29.4. Step 4 — isolate shell/launcher

- Bash: child <code>env -i</code> with approved explicit PATH/HOME.
- PowerShell: child <code>pwsh -NoProfile -NonInteractive</code> with an explicit env map when needed.
- CMD: <code>cmd /d</code> and properly scoped batch <code>setlocal</code>.
- CI/service: staging runner or equivalent fixture; do not alter production setup.

Experiments must hold OS/tool versions and input fixtures constant when comparing a single variable.

### 29.5. Step 5 — inspect checkpoints B/C/E

~~~mermaid
flowchart TD
    A["Value differs from expectation"] --> B{"Shell pre-launch value right?"}
    B -->|No| C["Trace launcher env, startup, source assignments"]
    B -->|Yes| D{"Child argv/env right?"}
    D -->|No| E["Check export, quoting, process boundary"]
    D -->|Yes| F{"Effective app config right?"}
    F -->|No| G["Check parser precedence/merge/overrides"]
    F -->|Yes| H["Check reload timing, cache, command selection"]
    C --> I["Create single-factor test"]
    E --> I
    G --> I
    H --> I
    I --> J["Fix at right layer + regression test"]
~~~

### 29.6. Step 6 — write an explicit precedence contract

Example for DemoApp only:

~~~text
mode precedence:
  1. CLI --mode if explicitly present
  2. DEMO_MODE env if present and non-empty
  3. config file "mode" if config file is selected and valid
  4. built-in "check"

duplicate CLI --mode: reject
empty DEMO_MODE: reject
invalid value: reject before any side effects
unknown config key: reject
config file absent when explicitly requested: reject
~~~

### 29.7. Step 7 — test all layers and negative cases

Use sentinel values, fresh child processes, and deterministic outputs. Capture numeric exit codes, stdout/stderr, and verify no unintended side effects. If an experiment uncovers another bug, keep its **failure signature** separate rather than lumping failures together.

### 29.8. Step 8 — hand off a fix with evidence

Review comments should state **selected value, test evidence, layer causing the discrepancy, required change, and regression case**. Do not write "PATH is wrong, re-export it" unless you have proven it is PATH rather than an alias, working directory, or config parser.

## 30. Complete example: Bash loader with explicit precedence and no config sourcing

This section presents a demo program **with no deployment/network side effects**. Its purpose is to give reviewers a clear test contract and an implementation readable layer by layer.

### 30.1. DemoApp contract

- Default <code>mode=check</code>.
- If <code>--config PATH</code> is specified, the file must exist and contain exactly one valid <code>mode=VALUE</code> line; comments and blank lines are allowed.
- Env <code>DEMO_MODE</code>, if present, must specify a valid mode.
- Flag <code>--mode VALUE</code> has highest precedence.
- Only modes <code>check</code>, <code>report</code>, and <code>validate</code> are allowed.
- Duplicate flags, unknown flags, unknown config keys, duplicate config keys, missing/empty/invalid values → exit code 2.
- Success → stdout <code>mode=...</code>; stderr contains provenance <code>origin=...</code>; exit code 0.
- Opens no network connections and creates no artifacts outside harness-managed test files.

| Source | Priority |
| --- | --- |
| Explicit CLI <code>--mode</code> | Highest |
| Present env <code>DEMO_MODE</code> | Second |
| Explicit file <code>--config</code> | Third |
| Default <code>check</code> | Lowest |

### 30.2. Illustrative program

~~~bash
#!/usr/bin/env bash
set -euo pipefail

die() {
    printf 'Config error: %s\n' "$1" >&2
    exit 2
}

valid_mode() {
    case $1 in
        check|report|validate) return 0 ;;
        *) return 1 ;;
    esac
}

mode=check
origin=default
config_file=''
has_config=0
cli_mode=''
has_cli=0

# Parse CLI, explicit duplicates are rejected.
while (( $# > 0 )); do
    case $1 in
        --config)
            (( $# >= 2 )) || die 'Missing --config value'
            (( has_config == 0 )) || die 'Duplicate --config'
            config_file=$2
            has_config=1
            shift 2
            ;;
        --mode)
            (( $# >= 2 )) || die 'Missing --mode value'
            (( has_cli == 0 )) || die 'Duplicate --mode'
            cli_mode=$2
            has_cli=1
            shift 2
            ;;
        *)
            die 'Unknown argument'
            ;;
    esac
done

# Layer 1: explicit config file, parsed as DATA.
if (( has_config )); then
    [[ -n $config_file && -f $config_file && -r $config_file ]] ||
        die 'Config file missing/unreadable'

    seen_mode=0
    file_mode=''

    while IFS= read -r line || [[ -n $line ]]; do
        [[ -z $line || $line == \#* ]] && continue

        case $line in
            mode=*)
                (( seen_mode == 0 )) || die 'Duplicate mode key'
                file_mode=${line#mode=}
                valid_mode "$file_mode" || die 'Invalid file mode'
                seen_mode=1
                ;;
            *)
                die 'Unknown config key'
                ;;
        esac
    done < "$config_file"

    (( seen_mode == 1 )) || die 'Missing file mode'
    mode=$file_mode
    origin=file
fi

# Layer 2: environment (distinguish unset from empty).
if [[ ${DEMO_MODE+x} ]]; then
    valid_mode "$DEMO_MODE" || die 'Invalid environment mode'
    mode=$DEMO_MODE
    origin=environment
fi

# Layer 3: explicit CLI flag.
if (( has_cli )); then
    valid_mode "$cli_mode" || die 'Invalid CLI mode'
    mode=$cli_mode
    origin=cli
fi

printf 'mode=%s\n' "$mode"
printf 'origin=%s\n' "$origin" >&2
~~~

**Reviewable highlights:**

- Does not <code>source</code> or <code>eval</code> the file.
- Does not expand config values as shell syntax.
- Unknown/duplicate/invalid values are rejected with code 2.
- Missing explicit paths are not silently ignored.
- Unset and present-but-empty env have distinct semantics.
- The config file is validated **even when** a higher-precedence layer exists, per the chosen contract.
- <code>set -euo pipefail</code> is not used in place of input validation; expected nonzero returns from <code>valid_mode</code> are handled intentionally with <code>|| die</code>.
- The code only prints mode and origin without touching any real system.

### 30.3. Creating fixtures and running in a child environment

In a learner-owned test directory, save the code above as <code>config-demo.sh</code>. Do not use files from the network or improperly writable shared directories. Create a fixture:

~~~bash
printf 'mode=report\n' > ./settings.lesson.cfg
~~~

Then run:

~~~bash
# Default:
env -u DEMO_MODE bash ./config-demo.sh

# File:
env -u DEMO_MODE bash ./config-demo.sh --config ./settings.lesson.cfg

# Environment overrides file:
DEMO_MODE=validate bash ./config-demo.sh --config ./settings.lesson.cfg

# CLI overrides environment and file:
DEMO_MODE=validate bash ./config-demo.sh \
    --config ./settings.lesson.cfg --mode check
~~~

In common GNU/BSD environments, <code>env -u</code> unsets a variable for the child; availability/options can vary across platforms. Do not run the exact example verbatim in CMD/PowerShell. If <code>DEMO_MODE</code> is already set in the environment, unsetting it for the child keeps default and file tests free from accidental overrides.

### 30.4. Expected results

| Test | Stdout | Stderr origin | Exit |
| --- | --- | --- | --- |
| Default | <code>mode=check</code> | <code>origin=default</code> | 0 |
| File only | <code>mode=report</code> | <code>origin=file</code> | 0 |
| File + env | <code>mode=validate</code> | <code>origin=environment</code> | 0 |
| File + env + CLI | <code>mode=check</code> | <code>origin=cli</code> | 0 |
| Empty env | No success stdout | Config error | 2 |
| Unknown flag | No success stdout | Config error | 2 |
| Duplicate file key | No success stdout | Config error | 2 |

### 30.5. Limitations to address before production use

This example only demonstrates precedence and validation. It does not yet handle strict file-size limits, CRLF/BOM, Unicode normalization, symlink races, ownership/ACLs, TOCTOU-safe file handling, config-reload races, rich parser schemas, or structured error codes. If applied to a privileged service, use an appropriate parser/library and deployment policy rather than treating path-based <code>-f</code>/<code>-r</code> checks as sufficient proof of source trust.

### 30.6. Why is an invalid file still rejected even when CLI wins?

This is a **contract decision**: every explicitly selected source must be valid, preventing broken configs from hiding behind a CLI override. Another application might validate only the final **effective value**; that can also be valid if clearly specified. Reviewers must compare source behavior against the declared contract rather than claiming only one choice fits every system.
## 31. Four real-world review scenarios

### 31.1. Scenario A — deploy script picks the wrong environment in CI

**Symptom:** a developer runs <code>deploy-tool --target staging</code> successfully locally, but the CI deployment job targets an unintended environment.

**Configuration chain:**

~~~text
CI workflow variable:
  DEPLOY_ENV=staging

Step A:
  export DEPLOY_ENV=testing

Step B:
  ./deploy.sh

deploy.sh:
  source ./deploy.env
  deploy-tool --target "$DEPLOY_ENV"
~~~

A reviewer cannot determine the effective target from this chain alone, because:

- Step A and Step B may execute in **two separate processes**, so export does not carry across automatically.
- <code>deploy.env</code> may reassign <code>DEPLOY_ENV</code>.
- <code>deploy-tool</code> may have its own config/flag parsing.
- A path/config file from a PR checkout may not belong to a trusted release.

**Checks:**

1. Identify the CI provider and how environment is passed between steps via official APIs.
2. Inspect the value injected into Step B before the script runs.
3. Verify where <code>deploy.env</code> is loaded from, who has write access, and whether shell sourcing is necessary.
4. Check the actual argv received by <code>deploy-tool</code> in a safe test launcher.
5. Use a fake deploy client with sentinel modes and no production credentials.
6. Inspect effective environment inside the app if a sanitized config diagnostic API exists.

**Remediation:** configure deploy targets from a clearly authorized source, pass an explicit flag through the wrapper, validate against an allowlist, separate trusted deploy jobs from untrusted PRs, and use mock/staging fixtures in CI. Do not merely add <code>echo "$DEPLOY_ENV"</code> and treat that as proof the app used that target.

### 31.2. Scenario B — PowerShell module works locally, fails in Task Scheduler

**Symptom:** <code>Get-Report</code> works in the operator's terminal, yet the scheduled script reports command not found.

**Hypotheses:**

- Interactive PowerShell profile added the module directory to <code>PSModulePath</code>.
- Task Scheduler invokes <code>pwsh</code> instead of <code>powershell.exe</code> or vice versa.
- Module is installed in CurrentUser scope while the task runs under a different service identity.
- Task uses a different cwd/config path.
- Module resolution is shadowed by a same-named module on another path.

**Measurements without executing suspect modules:**

~~~powershell
$PSVersionTable.PSVersion.ToString()
$PSVersionTable.PSEdition
$env:PSModulePath -split [IO.Path]::PathSeparator

Get-Command Get-Report -All -ErrorAction SilentlyContinue
Get-Module -ListAvailable |
    Select-Object Name, Version, Path
~~~

These commands are **metadata observations** inside the running process. Test under the task's actual identity and engine, rather than inferring from an interactive session. If the module directory has inappropriate ACLs, report the risk to the owner; do not grant Everyone Modify to make the error disappear.

**Remediation:** pin runtime, module artifact/version, and path managed by the deployment identity; explicitly <code>Import-Module</code> from a trusted location when needed; declare the task's correct working directory and run with least privilege. Test with <code>-NoProfile</code> directly in the matching CI environment.

### 31.3. Scenario C — Bash function "local" makes downstream tools use the wrong PATH

**Symptom:** outside the function, <code>formatter</code> resolves to a trusted executable; inside the function, <code>formatter</code> picks another version.

~~~bash
# Model for analysis:
format_report() {
    local PATH="$HOME/custom-bin:$PATH"
    formatter --output ./report.txt
}
~~~

<code>local PATH</code> creates a binding inside the function. In Bash, exported environment variables can retain their export attribute per shell rules, and commands executed within the function can see the modified PATH value. Furthermore, the function can be affected by alias/function definitions and command hashing; measure actual resolution.

**Measurement:** inside a subshell/test function with safe path fixtures, compare <code>type -a formatter</code> before and inside the function; check tool path and version. Never create a same-named executable in a shared writable directory or root PATH just to prove the risk.

**Remediation:** pin dependencies using managed executable paths/versions; if a local PATH adjustment is necessary, verify permissions/trust and scope explicitly rather than silently mutating PATH inside a generic helper.

**Takeaway:** <code>local</code> governs variable binding scope; **it does not guarantee** child processes or functions called inside that scope remain unaffected.

### 31.4. Scenario D — CMD prints a stale value and the team suspects config precedence

**Symptom:** batch file:

~~~bat
@echo off
setlocal
set "MODE=check"
(
    set "MODE=report"
    echo MODE=%MODE%
)
endlocal
~~~

The <code>echo</code> inside the block prints <code>check</code>, leading a reviewer to think an older config file had higher priority. Yet this can be CMD **percent expansion timing**: the block is parsed before commands inside alter the value.

**Verification:** using a non-sensitive fixture, print after the block and compare against delayed expansion in an isolated batch test. Do not change machine policy or environment since this is a parser context.

**Remediation:** structure batch code to avoid expanding mutable state inside parenthesized blocks, or use delayed expansion while checking for <code>!</code> in data; even better for complex workflows is moving parsing/configuration to a scripting language with clearer structured data and types per organizational policy.

### 31.5. Comparing the four root causes

| Scenario | Layer causing confusion | Common mistake |
| --- | --- | --- |
| CI deploy | Step process boundaries + source precedence | Thinking Step A export applies to Step B |
| Task Scheduler | Engine/account/module path | Thinking personal profile is loaded by task |
| Bash local PATH | Function scope + child lookup | Thinking local does not affect child commands |
| CMD block | Expansion timing | Thinking mode was overridden by a config source |

All four look like "configuration got overridden", yet **each has a different fix**. A helpful reviewer pinpoints the exact layer causing the error instead of just suggesting another assignment at the end of the script.
## 32. Twenty-two safe experiments on inheritance, scope, and precedence

These exercises use variable names prefixed with <code>LESSON_</code> or <code>DEMO_</code>, dummy data, and unprivileged processes. Do not alter User/Machine PATH, registry, cron, systemd units, CI secrets, or real scheduled tasks. For Bash/POSIX, examples use <code>/bin/sh</code>/<code>/bin/bash</code> assuming they are installed; on Windows use a separate PowerShell/CMD lab. **Each experiment includes a question and guiding answer**, requiring no access to any other module files.

### 32.1. Exercise A — does a shell variable pass to a child before export?

~~~bash
(
    unset LESSON_FLAG
    LESSON_FLAG=local
    /bin/sh -c 'printf "Child=<%s>\n" "$LESSON_FLAG"'
)
~~~

**Answer:** in typical Bash/POSIX shells, the child does not see <code>LESSON_FLAG</code> because the variable was not exported. The current shell still holds the value <code>local</code>.

### 32.2. Exercise B — export and launch child

~~~bash
(
    unset LESSON_FLAG
    export LESSON_FLAG=visible
    /bin/sh -c 'printf "Child=<%s>\n" "$LESSON_FLAG"'
)
~~~

**Answer:** the child receives <code>visible</code>. This is environment inheritance; the child does not share the parent's shell variable by reference.

### 32.3. Exercise C — child cannot mutate parent upward

~~~bash
(
    export LESSON_FLAG=outer
    /bin/sh -c 'LESSON_FLAG=inner; printf "child=%s\n" "$LESSON_FLAG"'
    printf 'parent=%s\n' "$LESSON_FLAG"
)
~~~

**Answer:** child prints <code>inner</code>, parent prints <code>outer</code>. Process state is isolated per process lifecycle.

### 32.4. Exercise D — assignment for a single command only

~~~bash
(
    unset LESSON_FLAG
    LESSON_FLAG=once /bin/sh -c 'printf "child=%s\n" "$LESSON_FLAG"'
    printf 'parent=<%s>\n' "${LESSON_FLAG-}"
)
~~~

**Answer:** with external <code>/bin/sh</code> in Bash, the child receives <code>once</code> and the parent does not retain the assignment. Special builtins and functions can differ, so do not generalize across every invocation form.

### 32.5. Exercise E — source and subshell

~~~bash
(
    LESSON_FLAG=outer
    ( LESSON_FLAG=inner )
    printf 'After subshell=%s\n' "$LESSON_FLAG"
)
~~~

**Answer:** still <code>outer</code>. Sourcing a trusted file directly in the current shell can alter caller variables; sourcing inside a subshell keeps changes from propagating back to the parent.

### 32.6. Exercise F — function local

~~~bash
(
    LESSON_MODE=outer
    f() {
        local LESSON_MODE=inner
        printf 'function=%s\n' "$LESSON_MODE"
    }
    f
    printf 'caller=%s\n' "$LESSON_MODE"
)
~~~

**Answer:** function prints <code>inner</code>, caller prints <code>outer</code> when using Bash <code>local</code>. Do not use this snippet verbatim for POSIX sh if the shell lacks <code>local</code>.

### 32.7. Exercise G — unset differs from empty

~~~bash
(
    unset LESSON_MODE
    printf 'unset fallback=%s\n' "${LESSON_MODE-default}"
    LESSON_MODE=''
    printf 'empty-but-present fallback=%s\n' "${LESSON_MODE:-default}"
)
~~~

**Answer:** an expansion falling back only when unset (no colon) and one falling back when unset **or** empty (with colon) behave differently. In this example both print `default`, yet using <code>${LESSON_MODE-default}</code> after setting empty prints an empty string. Reviewers must write tests distinguishing these cases.

### 32.8. Exercise H — export attribute stays active on reassignment

~~~bash
(
    export LESSON_MODE=one
    LESSON_MODE=two
    /bin/sh -c 'printf "child=%s\n" "$LESSON_MODE"'
)
~~~

**Answer:** the child sees <code>two</code> if the export attribute is preserved. Do not assume every assignment after <code>export</code> makes a variable "unexported".

### 32.9. Exercise I — PATH resolution is behavior, not just text

~~~bash
type -a sh 2>/dev/null || :
command -v sh || :
~~~

**Answer:** prints command resolution in the current shell; it does not prove executable ownership/trust or whether the tool version matches CI. Do not modify system-wide PATH to test.

### 32.10. Exercise J — minimal environment drops profile vars

~~~bash
env -i PATH=/usr/bin:/bin HOME=/tmp \
    /bin/sh -c 'printf "PATH=%s HOME=%s\n" "$PATH" "$HOME"'
~~~

**Answer:** the child receives explicit PATH/HOME plus any variables the shell sets itself; it does not inherit arbitrary parent keys by default. Yet env minimization is not a sandbox.

### 32.11. Exercise K — DemoApp precedence with default only

**Task:** run the Section 30 loader with no <code>DEMO_MODE</code>, no <code>--config</code>, and no <code>--mode</code>.

**Answer:** stdout <code>mode=check</code>, stderr <code>origin=default</code>, exit 0; if another source appears, check the launcher's actual environment.

### 32.12. Exercise L — file beats default, env beats file

**Task:** create fixture <code>mode=report</code>; run the loader with env unset and with <code>DEMO_MODE=validate</code>.

**Answer:** file-only chooses <code>report</code>; file + env chooses <code>validate</code> per **DemoApp's contract**, not a universal Bash rule.

### 32.13. Exercise M — CLI beats both file and env

**Task:** with config <code>mode=report</code> and env <code>DEMO_MODE=validate</code>, pass <code>--mode check</code>.

**Answer:** chooses <code>check</code>, origin <code>cli</code>, exit 0. If a wrapper drops the flag before the child, results differ; check argv before blaming the parser.

### 32.14. Exercise N — is an empty environment variable equal to unset?

~~~bash
(
    DEMO_MODE='' bash ./config-demo.sh
)
~~~

**Expected:** Section 30's loader returns 2 because env is present with an invalid empty value. It does not silently fall back to default: that choice is stated in the lesson contract.

### 32.15. Exercise O — duplicate configuration key

**Task:** create a fixture with two lines <code>mode=check</code> and <code>mode=report</code>; pass that file explicitly.

**Answer:** the sample parser must reject with exit 2. While some applications let a later line win, DemoApp chose **duplicate keys as an error**, not last-wins.

### 32.16. Exercise P — PowerShell variable vs Env: variable

~~~powershell
$LessonMode = 'local'
$env:LESSON_MODE = 'environment'

[pscustomobject]@{
    Variable = $LessonMode
    EnvValue = $env:LESSON_MODE
}
~~~

**Answer:** output shows two distinct values. A native tool reading environment key <code>LESSON_MODE</code> does not automatically see <code>$LessonMode</code>. In real labs, run in a child session or restore the environment key afterward.

### 32.17. Exercise Q — PowerShell function scope

~~~powershell
$LessonMode = 'outer'
function Get-LessonMode {
    $LessonMode = 'inner'
    $LessonMode
}
Get-LessonMode
$LessonMode
~~~

**Answer:** output inside the function is <code>inner</code>, after the function is <code>outer</code>. Using <code>$global:LessonMode</code> changes behavior and must be reviewed as a side effect.

### 32.18. Exercise R — profiles and module paths are not one value

~~~powershell
$PROFILE.CurrentUserCurrentHost
$env:PSModulePath -split [IO.Path]::PathSeparator
Get-Command git -All -ErrorAction SilentlyContinue
~~~

**Answer:** the three commands reflect profile paths, module search directories, and command resolution. Do not treat them as one config layer. Printed paths may be internal metadata; sanitize before sharing.

### 32.19. Exercise S — CMD percent expansion inside a block

~~~bat
@echo off
setlocal
set "LESSON_MODE=before"
(
    set "LESSON_MODE=after"
    echo inside=%LESSON_MODE%
)
echo outside=%LESSON_MODE%
endlocal
~~~

**Answer:** in CMD, `inside` can print <code>before</code> due to early expansion; outside the block prints <code>after</code>. This is parsing, not user-level config precedence.

### 32.20. Exercise T — CMD setlocal restores the prior value

**Task:** in a test batch script, set <code>LESSON_MODE=outer</code>, enter <code>setlocal</code>, change to <code>inner</code>, then call <code>endlocal</code>.

**Answer:** after <code>endlocal</code>, the environment state prior to <code>setlocal</code> is typically restored rather than always unsetting the variable. Avoid using real system environment key names.

### 32.21. Exercise U — reviewing CI step boundaries

**Scenario:** Step 1 runs <code>export VERSION=1.2</code>; Step 2 runs <code>./build.sh</code> expecting the variable, yet the step launcher isolates processes.

**Answer:** exporting in Step 1 does not mutate the parent CI runner's environment for Step 2 to inherit automatically. Use provider-supported value-passing mechanisms or set env at the appropriate job/step scope. Do not dump/copy the entire environment to fix it.

### 32.22. Exercise V — writing an evidence-backed code review comment

**Task:** a PowerShell task under Task Scheduler resolves a different module than an interactive terminal for the same command name. Write a comment covering: assumption, observed path/engine/account, source trust, fix, and test.

**Guiding answer:** do not write "Import-Module failed, add to PATH". Request pinning the PowerShell edition, script/module version/path, checking PSModulePath and ACLs, running under the service identity with <code>-NoProfile</code> per contract, and testing command resolution and output. Do not import an untrusted module in a privileged shell just to inspect its behavior.

## 33. Twenty self-check questions with answers

### Question 1. Are inheritance, scope, and precedence the same mechanism?

**Answer:** no. **Inheritance** describes initial environment/process sources; **scope** describes where/how long a binding lives; **precedence** defines which source wins when multiple sources provide a value. For example, an exported variable can pass to a child (inheritance), be shadowed by a function local (scope), and still be overridden by a CLI flag (precedence).

### Question 2. Why does an unexported shell variable usually not reach a child executable?

**Answer:** Bash maintains shell variables separately; only variables marked for export or passed in invocation enter the process environment upon child exec. An unexported assignment works in the current shell without automatically appearing in a native program's environment.

### Question 3. Does a child process assigning a variable modify a running parent?

**Answer:** not through standard environment variable mechanics. A child has its own environment. A parent changes state only if it explicitly processes output/IPC or another channel; a child cannot directly write back into the parent's environment memory.

### Question 4. Why can a previously exported variable remain exported after reassignment?

**Answer:** in Bash, export is a variable attribute. Assigning a new value normally preserves that attribute. To test an "unexported" variable, use a fresh variable name or unset/strip the attribute in the test environment first.

### Question 5. When should you use a subshell instead of sourcing directly?

**Answer:** when you want shell state changes confined to the subshell without polluting the caller. Direct sourcing runs code in the current shell, potentially changing variables, cwd, options, functions, and traps. Neither should be used on untrusted files, because a subshell is not a security sandbox.

### Question 6. Does Bash `local` guarantee other functions remain unaffected?

**Answer:** no. Bash uses dynamic scoping for local variables in functions; nested called functions can observe the caller's bindings per shell semantics. Native commands launched inside the function can also receive exported env values from that scope. <code>local</code> is not process isolation.

### Question 7. Why must unset and empty environment variables be tested separately?

**Answer:** an application might apply a default when a key is absent yet reject or treat empty as "clear". Bash parameter expansions with and without <code>:</code> before the hyphen also distinguish unset-only from unset-or-empty. Conflating the two causes wrong overrides or hidden misconfigurations.

### Question 8. Does CLI always take highest precedence across all tools?

**Answer:** no. That is common in many CLIs, not a universal shell/OS law. An application may prioritize a file, policy server, user profile, or merge sources per key. Review docs, parser, and tests for the exact version.

### Question 9. Should an invalid config source fail even if CLI overrides it?

**Answer:** it depends on the contract. DemoApp in this lesson chooses **validate all explicitly selected sources** and fail if a file is invalid. Another app might validate only the effective value. What matters is documenting and testing the policy so behavior is never surprising.

### Question 10. Is a `.env` file automatically data-only?

**Answer:** no. If Bash loads it via <code>source</code>/<code>.</code>, the file is shell code and can execute command substitutions. Dotenv libraries and systemd EnvironmentFile have their own grammars, not automatically matching the shell. Use a schema-driven data parser for untrusted config sources.

### Question 11. Does using an absolute path guarantee trusted code execution?

**Answer:** not yet. Absolute paths reduce relative lookup/PATH ambiguity, yet the file or parent directories could be writable by untrusted principals, a symlink could redirect the target, or the artifact could have been swapped. Trust/provenance and write permissions still require review.

### Question 12. Do PowerShell `$Mode` and `$env:MODE` pass the same value to a native child?

**Answer:** not automatically. <code>$Mode</code> is a scoped PowerShell variable; <code>$env:MODE</code> is a process environment variable inheritable by children. Explicit mapping is required to turn a regular variable's value into an executable's environment.

### Question 13. How do dot-sourcing `.ps1` and `& .ps1` differ?

**Answer:** dot-sourcing runs the script in the caller's scope, potentially altering caller variables/functions; the call operator runs the script in its own script scope. Both still execute code with the process's OS rights and are not sandboxes. If a file has untrusted writers, security risk remains.

### Question 14. Are PowerShell profiles loaded in CI `pwsh -NoProfile`?

**Answer:** <code>-NoProfile</code> suppresses profile startup per PowerShell invocation rules. However, the process still has inherited environment, PATH, PSModulePath, toolchains, and config files loaded by the script/app itself. Thus no-profile does not mean clean of every external source.

### Question 15. How do `$ErrorActionPreference` and `$LASTEXITCODE` relate?

**Answer:** preference controls PowerShell error behavior per cmdlet/engine/version semantics; <code>$LASTEXITCODE</code> stores the numeric code from the most recent relevant native program. They are distinct state mechanisms. Failure-handling reviews must separate terminating/non-terminating cmdlet errors from native exit status.

### Question 16. Why can CMD `echo` inside a block print an old value?

**Answer:** percent expansion inside a parenthesized block typically happens when the parser reads the whole block, before inner assignments execute. Delayed expansion evaluates at a different time yet can alter data containing <code>!</code>. This is parser behavior rather than config source precedence.

### Question 17. Why might an `export` in one CI step not reach the next step?

**Answer:** many CI providers run each step in a separate process/shell. Step A's assignment/export does not mutate the parent runner's environment. Use provider-specific environment/output passing or configure env at the right job/step scope instead of assuming upward process inheritance.

### Question 18. Do running processes see a newly updated User PATH immediately?

**Answer:** not automatically. Each process holds its environment snapshot/runtime state, and launchers/schedulers build environments per their own rules. Changing User/Machine settings affects how new processes are spawned, and apps may cache PATH/config. Inspect the consumer, timing, and reload contract.

### Question 19. If two configs set a list, which source wins?

**Answer:** check the application's merge semantics: replace, append, prepend, deep merge, or deduplication. Do not extrapolate scalar precedence to lists/objects. If the list holds executable search paths or network endpoints, leftover entries can introduce risk.

### Question 20. When spotting an unexpected config override, what must the reviewer prove?

**Answer:** document (1) writers/sources of each layer, (2) pre-launch shell state, (3) argv/env received by the child, (4) effective parser value, (5) observed behavior, (6) single-variable sentinel test, and (7) fix at the right boundary plus regression tests. Never print a shell variable alone and claim the app used it.

## 34. Review checklist: inheritance, scope, and precedence

### 34.1. Context and execution subject

- **Identify the actual script entrypoint**: is it sourced, run via Bash, PowerShell, CMD, scheduler, or CI wrapper?
- **Identify committed OS, shell/engine version, and launcher** support.
- **Identify process identity, account/group/token, and permissions** of the consumer.
- **Know whether cwd differs from the script directory**.
- **Know whether the environment is inherited from a parent or rebuilt by the launcher**.
- **Do not infer CI/service environments from a developer's interactive terminal**.
- **Know whether config is read at startup, per invocation, or dynamically reloaded**.
- **Do not assume existing sessions/launchers see updated PATH immediately after OS settings changes**.
- **Distinguish environment variables from application-level effective configuration**.

### 34.2. Bash variable inheritance

- **Locate assignments with and without export** before native child invocations.
- **Check pre-existing export attributes** on variables.
- **Check command-prefix assignments** whose scope differs from regular shell assignments.
- **Distinguish unset from empty**, especially with default expansions.
- **Do not assume a child mutates the parent environment upward**.
- **Identify commands executing in subshells, pipelines, command substitutions, or child scripts**.
- **Do not expect a child script to activate PATH in the parent via ordinary assignments**.
- **Recognize <code>readonly</code> is not a security boundary**.
- **When returning values from a child, use appropriate structured output/IPC**, not assumed shared variables.
- **Never print environments containing secrets to logs just to prove a key passed**.

### 34.3. Bash scope and startup

- **Distinguish source/dot from direct interpreter/file execution**.
- **Audit functions using local/global variables**, especially PATH/IFS/CDPATH.
- **Remember Bash dynamic scoping** when one function calls another.
- **Check whether shell options, shopt, aliases, functions, and traps are altered by sourced files**.
- **Identify the actual login/interactive/noninteractive Bash mode**.
- **Inspect BASH_ENV and profile/rc paths** when the launcher allows loading them.
- **Do not source untrusted `.env` files merely because they are named config**.
- **Do not use `eval` or `bash -c` on config/user input** to recover semantics.
- **Do not treat `set -euo pipefail` as a sandbox or proof of config validation**.
- **If using Bash-only syntax, declare a Bash interpreter explicitly** instead of calling it POSIX sh portable.

### 34.4. PATH and command resolution

- **Identify whether a command is an alias, function, builtin, or external executable**.
- **Read PATH order with the right OS delimiter**: <code>:</code> on Unix, <code>;</code> on Windows.
- **Never add untrusted/user-writable directories to privileged PATH/PSModulePath**.
- **Pin executable/tool versions in critical automation**.
- **Verify full paths still have proper ACLs/owners/provenance**, rather than assuming absolute paths are automatically trusted.
- **Account for command hashing, module autoloading, and startup aliases**.
- **Verify command resolution inside the actual CI/service process**.
- **Never modify system PATH just for a small test**.
- **Do not equate command name resolution with application config precedence**.

### 34.5. PowerShell scope and preferences

- **Distinguish PowerShell variables <code>$Name</code> from process environment <code>$env:NAME</code>**.
- **If a native child tool needs a value, ensure it is passed explicitly via env/argv/input**.
- **Distinguish function, script, global, private, and module boundaries**.
- **Assess whether dot-sourcing alters caller state outside the contract**.
- **Check profile paths, PSModulePath, and module versions for the real engine/identity**.
- **Confirm <code>-NoProfile</code> only reduces profile loading without wiping env or isolating the OS**.
- **Check whether <code>$ErrorActionPreference</code> or <code>$PSDefaultParameterValues</code> is mutated in a wide scope**.
- **Remember preference variables differ from native exit codes and app config**.
- **Do not assume PowerShell 5.1 and 7.x share identical encoding/argv/module behavior**.
- **Print only redacted diagnostics**, never exposing tokens via environment dumps.

### 34.6. CMD and Windows environment

- **Know whether set/setlocal/endlocal runs in a batch file or child CMD**.
- **Do not treat setlocal as `env -i` or a process sandbox**.
- **Check percent expansion and delayed expansion in parenthesized blocks**.
- **Test inputs containing <code>!</code>, <code>%</code>, and spaces when using delayed expansion**.
- **Do not abuse CALL as an extra parsing layer for untrusted data**.
- **Distinguish User/Machine registry-backed environment from process environment**.
- **Never alter system PATH/registry with setx just to test config precedence**.
- **Review Task Scheduler Program/Arguments/Start in/account** against the real host.
- **Do not default to Administrator to mask access-control failures**.

### 34.7. Config precedence and parsing contract

- **List all sources**: defaults, files, env, CLI, profiles, remote configuration.
- **Document per-key or key-group precedence** instead of assuming one universal rule.
- **Clarify merge vs replace** for lists/maps and repeated flags.
- **Define absent, unset, null, and empty** in the parser schema.
- **Define duplicate/unknown key and invalid-source behavior**.
- **Define who may select config paths and include files**.
- **Determine whether config paths resolve relative to cwd or to the config file**.
- **Verify actual file format/grammar**: shell source, dotenv, systemd, JSON, or YAML.
- **Validate before any privileged or irreversible side effects**.
- **Do not ignore an invalid source if the contract requires validation**.
- **Know load/reload timing and caches holding stale values**.
- **Use distinct sentinel values per layer when testing precedence**.
- **Do not confuse app parser precedence with shell assignment order**.

### 34.8. CI, services, SSH, and containers

- **Check workflow/job/step scopes per the exact CI provider**.
- **Do not assume exports from Step A carry to Step B** if they run in separate processes.
- **Pass data between steps via controlled provider-supported mechanisms**.
- **Never let untrusted PR code load deployment secrets**.
- **For cron/systemd, identify startup shell, WorkingDirectory, User, and env files**.
- **For systemd, check effective unit/drop-ins rather than a single unit snippet**.
- **For sudo/su, check policies filtering/altering environment, PATH, and HOME**.
- **For SSH, separate local expansion from the remote shell environment**.
- **Do not assume SSH automatically forwards all local exported keys**.
- **For containers, record image/runtime overrides, entrypoint, and app parser layers**.
- **Pin tool/image versions or digests when reproducibility matters**.
- **Use test/staging credentials; never disable TLS/host-key verification for debugging**.

### 34.9. Trust, secrets, and code review evidence

- **Identify which principals can write each source**, including parent directories.
- **Prevent lower-trust configs from arbitrarily overriding security-critical values**.
- **Prevent user-writable startup/profile/scripts from controlling privileged code loading**.
- **Do not treat quotes, read-only attributes, or leaf file chmods as sufficient provenance**.
- **If a source was ever improperly writable, verify artifact content from a trusted release**.
- **Redact secrets in logs and effective config dumps**.
- **Do not dump entire environments or enable shell tracing in jobs holding secrets**.
- **Never use eval/Invoke-Expression to parse config strings**.
- **Verify output files and remote endpoints pointed to by config match authorized scope**.
- **Have rollback/incident response ready if unauthorized source tampering is found**.

### 34.10. Tests and handoff

- **Establish working/failing baselines** using a consistent schema, not just a screenshot.
- **Use safe fixtures and isolated child processes to test variables**.
- **Test default/file/env/CLI precedence** alongside absent/empty/invalid/duplicate keys.
- **Verify actual child argv/env when needed**, not just shell values.
- **Verify effective app configuration rather than trusting a pre-override console print**.
- **Test the exact engine, launcher, cwd, permissions, and PATH of supported environments**.
- **Include negative tests proving the parser rejects invalid configs before side effects**.
- **Assert outputs, numeric exit status, and side effects in tests**.
- **Keep tests independent of developer profiles, history, or stale artifacts**.
- **Store sanitized evidence and regression tests for confirmed failure modes**.
- **Document unknowns and measurement timing limits**.
- **Keep content-writing steps separate from subsequent technical QA/refactor rounds per workflow**.

### 34.11. Seven final questions for reviewing a configuration key

1. **Who sets it?** Default, config, launcher, startup, env, flag, or remote policy?
2. **Who sees it?** Current shell, function, subshell, child process, or app parser?
3. **When is it seen?** Startup, invocation, reload, or read from cache?
4. **Who wins?** Is there a spec for precedence, merging, and absent/empty/duplicate handling?
5. **Who may edit it?** Are the file, parent directory, environment, and CLI in the proper trust tier?
6. **What proves it?** Sentinel tests and sanitized effective configuration?
7. **What if it is wrong?** Are there failure codes, side-effect boundaries, rollback, and regression tests?

**Reviewers do not need every script to share the same precedence order. Reviewers need every script to have a clear, controlled, and verifiable precedence order.**

## 35. Terminology, foundational references, and conclusion

### 35.1. Terms to use accurately

| Term | Definition in this lesson | Confusion to avoid |
| --- | --- | --- |
| **Inheritance** | Environment/state passed from launcher/parent to child per process-creation contract | Does not mean child mutates parent upward |
| **Scope** | Visibility region and lifetime of a binding | Not synonymous with OS permissions |
| **Precedence** | Rule selecting a value when multiple sources define the same key | Not a universal rule across all shells |
| **Default** | Value used when no valid override exists | Not always equal to empty/unset |
| **Override** | Source replacing another layer's value | Sensitive keys require authorization to override |
| **Merge** | Combining multiple values/structures | Not always last-wins |
| **Export** | Placing a shell variable into child environments via shell mechanics | Does not create shared parent-child memory |
| **Subshell** | Child shell context/process for commands/groups per shell semantics | Not a security sandbox |
| **Source/dot-source** | Loading script code into current shell/scope | Not a harmless data parser |
| **Profile/rc** | Startup files read by a shell/host per invocation mode | Not loaded by every process |
| **Effective config** | Values actually used by the app after parsing/merging/overrides | Not merely the output of an env dump |
| **Provenance** | Origin and issuance chain of a value/artifact | Cannot be inferred from filename alone |
| **Sentinel value** | Distinct test value identifying the winning layer | Not a production secret |
| **Unset** | Environment/key absent from the evaluated context | Not identical to an empty string |
| **Reload** | Mechanism for an app to refresh previously loaded settings | File edits alone do not prove reload |
| **Trust boundary** | Boundary between writers/sources and consumers of differing trust/privilege | Not merely root vs regular user |
| **Snapshot** | Copy of environment/state at a point in time | Does not mean continuously synced data |
| **Launcher** | Component spawning a process: terminal, CI, scheduler, service, SSH, runtime | Does not automatically forward parent env verbatim |
| **Command resolution** | How a shell resolves a command name | Not application parser precedence |
| **Regression test** | Test locking in a failure condition to prevent recurrence | Not just capturing changed output |

### 35.2. Official technical references

1. [GNU Bash Manual — Shell Parameters](https://www.gnu.org/software/bash/manual/html_node/Shell-Parameters.html): variable/parameter rules in Bash.
2. [GNU Bash Manual — Bourne Shell Builtins](https://www.gnu.org/software/bash/manual/html_node/Bourne-Shell-Builtins.html): <code>export</code>, <code>.</code>, and related builtins.
3. [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): profile, rc, noninteractive startup, and <code>BASH_ENV</code>.
4. [GNU Bash Manual — Shell Functions](https://www.gnu.org/software/bash/manual/html_node/Shell-Functions.html): functions and local variables/dynamic scoping.
5. [POSIX Shell Command Language](https://pubs.opengroup.org/onlinepubs/9799919799/utilities/V3_chap02.html): shell assignments, expansion, command execution, and environment.
6. [Linux man-pages — environ(7)](https://man7.org/linux/man-pages/man7/environ.7.html): Unix process environment.
7. [Microsoft Learn — about_Environment_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): PowerShell environment provider/process environment, platform details.
8. [Microsoft Learn — about_Scopes](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_scopes): Global, Script, Local, Private, and module scopes.
9. [Microsoft Learn — about_Profiles](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_profiles): profile files and host-specific behavior.
10. [Microsoft Learn — about_Preference_Variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_preference_variables): PowerShell preference variables.
11. [Microsoft Learn — about_Parsing](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_parsing): argument/parser differences.
12. [Microsoft Learn — Get-Command](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/get-command): PowerShell command resolution.
13. [Microsoft Learn — setlocal (Windows commands)](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/setlocal): CMD batch environment scoping.
14. [Microsoft Learn — set (Windows commands)](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/set_1): CMD environment variable assignment.
15. [systemd.exec manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.exec.html): service execution environment, WorkingDirectory, Environment/EnvironmentFile.
16. [systemd.unit manual](https://www.freedesktop.org/software/systemd/man/latest/systemd.unit.html): unit overrides/drop-ins and effective configuration.

**Source note:** links may open different default doc versions over time. When reviewing production systems, verify against the exact Bash/PowerShell/CMD version, OS distro, shell mode, CI provider, and systemd release. A shell's documentation does not replace a specific application's precedence specification.

### 35.3. Boundaries of these examples

- Paths, environment keys, output values, and app names are **illustrative** and do not describe a real internal system.
- The <code>env -i</code> and <code>-NoProfile</code> snippets reduce environment or startup dependencies; they **do not create a sandbox**.
- The data-only parser in Section 30 is written for demonstration and lacks full Unicode/size/security protections required for production.
- Tests observing a value at one point in time do not prove another process never read stale config.
- No single config precedence order applies universally across all CLIs, shells, CI tools, or services.
- Correct permissions/ownership on a leaf file are insufficient if parent directories or artifacts in the release chain are untrusted.
- A configuration-precedence fix is only backed by evidence when both effective app behavior and relevant side effects are verified.

---

**Takeaway:** When **reviewing scripts**, keep three questions distinct. **Inheritance** answers "which values did the launcher/parent put into the new process?"; **scope** answers "where does this assignment, variable, function, or preference live, and does it alter the caller/child?"; **precedence** answers "when CLI, environment, config files, and defaults conflict, which parser determines the final value?". Bash <code>export</code>, <code>source</code>, subshells, dynamic function scope, and startup files differ from PowerShell <code>$env:</code>, script/module scopes, profiles, and preferences; CMD has <code>setlocal</code> and percent/delayed expansion timing. Never guess full effective configuration from a single variable print: **build a provenance table, inspect checkpoints shell → child argv/env → app parser, use sentinel values and negative tests, verify source trust, and protect secrets**. A trustworthy script has a **clear configuration contract, controlled scope, verifiable precedence, and consistent behavior across all committed launchers**.