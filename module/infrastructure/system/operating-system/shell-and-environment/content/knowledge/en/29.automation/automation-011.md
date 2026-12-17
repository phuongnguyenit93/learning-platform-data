# Running With a Minimal Variable Set to Uncover Hidden Dependencies

> **Chapter:** Automation  
> **Module:** OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT — Operating the shell, PATH, quoting, environment, I/O streams, exit codes, Bash, and PowerShell for safe, verifiable automation.  
> **Hands-on goal:** Construct a process environment with an **explicitly declared variable set**, test an application/CLI inside that environment, observe failures caused by missing variables, and pinpoint environmental dependencies previously masked by a developer terminal.

## 1. What Will You Be Able to Do After This Lesson?

1. Distinguish **shell variables**, **exported environment variables**, **child process environments**, and configuration stored in files or OS state.
2. Explain why a script works on a personal laptop yet fails in CI, cron, schedulers, containers, or services.
3. Use `env -i` to test with a near-empty environment rather than mutating/wiping your current shell's environment.
4. Build an **allowlist** of required variables: command lookup, home/temp directories, locale, timezone, user identity, config paths, or certificates only when genuinely required.
5. Classify hidden dependencies as **mandatory**, **optional**, **startup-only**, **runtime-dependent**, or **sensitive data**.
6. Build A/B control tests: baseline run vs. minimal environment run, adding back one variable at a time to prove causality.
7. Understand the limits of `env -i`: it does not wipe filesystems, working directories, command arguments, permissions, networking, service managers, or OS defaults.
8. Control quoting, PATH, shell startup, exit statuses, stdout/stderr, timeouts, and child environment propagation.
9. Write equivalent tests using Python `subprocess.run(env=...)` and Windows PowerShell via a **fresh child** process environment.
10. Produce reproducible configuration reports **without leaking tokens/passwords** or breaking your working environment.

**Prerequisites:** Familiarity with `export`, `PATH`, `command -v`, shell quoting, `stdin/stdout/stderr`, exit codes, and parent/child process differences. `sh` snippets apply to Unix/POSIX environments; `env -i` is common on GNU/BSD, though not every `env` implementation shares identical flags. Windows examples explicitly note their scope.

## 2. Problem: A Script That "Just Works" May Lean on Many Hidden Configurations

Suppose a script contains just:

~~~sh
#!/bin/sh
set -eu
some-tool --input ./data.txt
~~~

Actual execution may silently depend on many factors absent from the file:

- `PATH` containing where `some-tool` is installed, or a wrapper/alias.
- `HOME` pointing to default configs like `~/.config`.
- `LANG`/`LC_ALL` changing character handling, sorting, or formatting.
- `TZ` governing how a library renders local timestamps.
- `HTTP_PROXY`/`HTTPS_PROXY` routing requests through an internal proxy.
- `SSL_CERT_FILE`/`REQUESTS_CA_BUNDLE` pointing to extra CAs.
- `PYTHONPATH`, `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS`, or `VIRTUAL_ENV` altering runtime/launcher behavior.
- An environment token letting the tool authenticate without the script mentioning it.
- Current working directory, permissions, filesystem contents, and preinstalled tools altering outcomes even when the environment is unchanged.

Therefore, **"the script succeeded" does not prove its configuration is explicit**. Test inside a controlled environment to uncover true dependencies.

### 2.1. Layered Configuration Propagation Model

~~~text
Terminal / IDE / scheduler / CI runner
           |
           | environment + argv + cwd
           v
       shell / launcher
           |
           | inherited or replaced environment
           v
          tool
           |
           +--> may start other child processes
           |
           +--> may read configs, certificates, home directory,
                locale, PATH, filesystem and remote services
~~~

A variable may be consumed directly by the tool, a shell wrapper, a runtime library, or a deeper grandchild process. During investigation, identify **who actually reads the variable** and **when**.

### 2.2. Finding Hidden Dependencies Does Not Mean Deleting Every Variable

The goal is not forcing every program to run in a completely empty environment. Many programs legitimately need sane baseline variables. The goal is shifting from:

~~~text
"Works because my machine happens to be preconfigured somehow"
                   ↓
"Works with the exact published, controlled, tested input set"
~~~

**Principle:** start small, add variables **with justification**, and supply approved values right at **the child-process creation boundary**.

## 3. Distinguish Three Input Classes: Shell State, Environment, and External System

| Class | Example | Does `env -i` Affect It Directly? |
|---|---|---|
| Current shell's local variables | Unexported `local_name=one` | Children normally do not receive it unless shell-specific mechanisms apply. |
| Exported environment | `export APP_STAGE=test` | **Yes**, when child is launched via `env -i`. |
| Working directory | `pwd`, relative files | **Does not** change working directory. |
| Command arguments | `--config path` | **Does not** strip argv. |
| User/group permissions | User running the process | **Does not** alter UID/GID or ACLs. |
| File/config contents | `./app.yml`, `/etc/...` | **Does not** delete or isolate files. |
| Installed executables | `/usr/bin/sh`, package dependencies | **Does not** uninstall programs. |
| OS / network / services | DNS, firewall, sockets, kernel | **Does not** sandbox or isolate networking. |
| Deeper child environments | Child A spawns Child B | B receives whatever environment A/B's launcher passes. |

On Unix, a process environment is typically a set of name–value strings supplied at process creation. A parent can supply a **custom environment** to a child; when the child edits its own environment, the parent's variables remain unchanged. Windows likewise uses a process **environment block**, with its own naming rules and APIs.

### 3.1. `env -i` Does Not Turn the OS Into an Anonymous Sandbox

A child running with an empty environment still keeps its process ID, user permissions, working directory, file descriptors, current umask, executable/library paths, and system configs. Claiming "completely hermetic" from `env -i` alone is **inaccurate**.

### 3.2. A Program Can Reconstruct Certain Variables Itself

Some shells initialize `PWD`, `SHLVL`, `_`, or internal values at startup. Never assume `env` output **inside a child shell** must contain 0 lines just because the parent invoked `env -i`. Verify instead whether the **target variables** were eliminated.

### 3.3. A Discovered Dependency Is a Hypothesis to Verify

If a tool fails only when `HOME` is removed, it may mean:

1. The tool genuinely requires `HOME` to build a path.
2. The tool reads credentials/configs **under HOME**, rather than needing the variable name itself.
3. The tool hits a **fallback bug** when HOME is absent.
4. A wrapper or package manager needs HOME while the core binary does not.

Change one factor at a time and inspect sanitized stack traces/exit codes before jumping to conclusions.

## 4. POSIX Shell: Running a Command With `env -i`

### 4.1. First Run: Stripping the Inherited Environment

On a Unix machine with `/usr/bin/env` and `/bin/sh`:

~~~sh
/usr/bin/env -i /bin/sh -c '
    printf "demo=%s\n" "${LP_AUTO_DEMO_2026-unset}"
'
~~~

Expected output:

~~~text
demo=unset
~~~

This spawns a **child process** with an empty environment and launches a child shell. It never calls `unset` in the parent shell; once the child exits, the parent terminal's variables remain untouched.

**Portability:** on other Unix systems, `env` may live at a different path. Check `command -v env` and `command -v sh` beforehand. Windows CMD/PowerShell lacks `/bin/sh` unless a POSIX layer is installed.

### 4.2. Supplying Required Variables via an Allowlist

~~~sh
/usr/bin/env -i \
    PATH='/usr/bin:/bin' \
    LC_ALL=C \
    LP_AUTO_DEMO_2026='explicit-value' \
    /bin/sh -c '
        printf "demo=%s\n" "$LP_AUTO_DEMO_2026"
        printf "locale=%s\n" "$LC_ALL"
        command -v printf
    '
~~~

Typical output:

~~~text
demo=explicit-value
locale=C
printf
~~~

`printf` is typically a shell builtin, so `command -v printf` may print `printf` instead of an absolute path. Never deduce from that that `PATH` has no effect: `PATH` still controls **external executables**.

### 4.3. Order Matters: `env -i` Applies Only to the Invoked Command

In:

~~~sh
export LP_AUTO_DEMO_2026='parent-value'
/usr/bin/env -i PATH='/usr/bin:/bin' /bin/sh -c \
    'printf "%s\n" "${LP_AUTO_DEMO_2026-unset}"'
printf 'parent=%s\n' "$LP_AUTO_DEMO_2026"
~~~

The child prints `unset`, while the parent keeps `parent-value`. Using `export` **sets the demo variable in the calling shell**; to avoid touching your interactive shell, wrap in a subshell:

~~~sh
(
    LP_AUTO_DEMO_2026='parent-value'
    export LP_AUTO_DEMO_2026
    /usr/bin/env -i PATH='/usr/bin:/bin' /bin/sh -c \
        'printf "child=%s\n" "${LP_AUTO_DEMO_2026-unset}"'
    printf 'subshell=%s\n' "$LP_AUTO_DEMO_2026"
)
~~~

**Result:**

~~~text
child=unset
subshell=parent-value
~~~

`(...)` isolates environment mutations during the test from the parent shell; it does not isolate the filesystem, network, or user account.

### 4.4. Absolute Commands Keep Tests Independent of Arbitrary PATH

`/bin/sh` and `/usr/bin/env` above use absolute paths. If instead you run:

~~~sh
env -i sh -c 'printf "hello\n"'
~~~

finding `env` uses the parent shell's lookup, while finding `sh` relies on the exec/launcher implementation's behavior under the stripped environment. Never use a `PATH`-less command to claim every environment resolves the right executable.

### 4.5. Never Wipe Variables in Your Live Terminal

Do not run:

~~~sh
# DO NOT RUN in your main working terminal:
# unset PATH HOME TMPDIR
# export PATH=''
~~~

That can break your terminal, installed tools, or recovery scripts. Testing inside a **dedicated child environment** keeps risk bounded.

## 5. Choosing Minimal Variables: Mandatory, Conditional, and Excluded Groups

There is no "one true minimal environment" for every tool. A binary invoked by absolute path that touches neither home nor network needs very little; a toolchain running package managers/SSH needs more.

| Group | Examples | Allowlist Rule |
|---|---|---|
| Command lookup | `PATH` | Set an **explicit, controlled** search path if invoking executables by name. |
| User directories | `HOME`, `USERPROFILE` | Supply only when config/cache requires it, pointing to an authorized directory. |
| Temporary files | `TMPDIR`, `TMP`, `TEMP` | Set per runtime contract to a writable directory. |
| Locale | `LANG`, `LC_ALL`, `LC_CTYPE` | Choose a locale installed on the host; `C` fits byte/ASCII, not UTF-8. |
| Timezone | `TZ` | Set per contract for deterministic time formatting; does not alter all clock APIs. |
| TLS certificates | `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE` | Supply only if the network stack reads them from a trusted source. |
| Proxies | `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` | Set deliberately to avoid silent proxy routing shifts. |
| Runtime options | `PYTHONPATH`, `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS` | **Exclude by default** from developer machines unless approved. |
| Credentials/agents | `AWS_*`, `SSH_AUTH_SOCK`, `GITHUB_TOKEN` | Never pass to unneeded children; use proper secret mechanisms. |
| XDG directories | `XDG_CONFIG_HOME`, `XDG_CACHE_HOME`, `XDG_RUNTIME_DIR` | Supply when used and paths have proper semantics/permissions. |
| OS/platform | `SystemRoot`, `WINDIR`, `ComSpec`, `PATHEXT` | On Windows, certain platform variables may be needed to spawn processes/tools. |

### 5.1. "Minimal" Means Just Enough for a Chosen Workflow

Two reasonable allowlists:

~~~text
A — Testing an ASCII parser, no network:
    PATH=/usr/bin:/bin
    LC_ALL=C

B — Reporting tool using config and timestamps:
    PATH=toolchain-path
    HOME=isolated-home
    TMPDIR=isolated-temp
    LANG=valid-UTF8-locale
    TZ=UTC
~~~

These are **illustrations**, not mandatory lists for every OS. In workflow B, `isolated-home` and `isolated-temp` must be **pre-created under control** if the tool needs them; `env -i` does not create directories.

### 5.2. Allowing a Variable Is a Design Decision

For each variable, answer:

1. Which process reads it?
2. Does it need **the value** or merely **key presence**?
3. When missing, does it fail or silently fall back?
4. Does the value depend on OS/container/user?
5. Could it hold secrets or sensitive internal paths?
6. Is it read at startup or mid-task?
7. Is an explicit CLI flag or config file clearer?

Never keep a variable just because "it makes the run pass" if it masks invoking the wrong binary or touching the wrong credential.

## 6. Evidence-Based A/B Procedure to Uncover Hidden Dependencies

### 6.1. Prepare a Deterministic Test Case

Pick a **read-only or harmless** task with fixed inputs and measurable post-conditions—e.g., reading a sample file, hashing fake input, or emitting a small report. Never use commands that send email, deploy, process payments, or delete data for A/B tests.

### 6.2. Investigation Steps

~~~text
1. Identify the exact executable and argv
2. Record working directory, runtime version, OS, and test input
3. Run baseline in the normal environment, checking exit + output
4. Run the same command with a minimal allowlist
5. Compare exit code, sanitized stderr, and post-conditions
6. On failure, add back exactly one variable/input group at a time
7. Narrow down to the minimal required variable and value
8. Document the contract and add a regression test
~~~

### 6.3. A Variable Can Alter Behavior Without Failing

Suppose both runs exit 0, yet:

- One uses local timezone, the other UTC.
- One sorts by locale collation, the other by raw bytes.
- One uses an env proxy/credential, the other connects directly.
- One reads config under HOME, the other falls back to defaults.
- One invokes the developer's `PATH` tool, the other CI's binary.

**Comparing exit codes alone is insufficient.** Compare **meaningful results**: schema, normalized checksums/outputs, tool versions, accessed files, remote endpoints, or test assertions.

### 6.4. Add Variables by Group, Then by Individual Name

Suppose you hit "cannot locate config":

~~~text
Minimal baseline: FAIL
 + PATH only:      FAIL
 + HOME only:      PASS
 + HOME=temp-home: FAIL
 + HOME=real-home: PASS
~~~

Reasonable conclusion: the tool likely depends on **content inside real HOME**, not merely `HOME` existing. Never conclude "must pass real HOME" until identifying the exact file/credential being read.

### 6.5. A/B Tests Must Separate Environment Causes From Filesystem Causes

If changing `HOME` also changes which config files lie underneath it, you implicitly swapped **filesystem data**. To test the variable itself cleanly, provision a controlled test-home or pass `--config` pointing to a test file—never copy secrets from real HOME.

## 7. Removing Just One Variable: `env -u` and `unset` in a Subshell

### 7.1. Running an Isolated Single-Variable Test

On GNU/BSD implementations supporting `env -u NAME`:

~~~sh
env -u LP_AUTO_DEMO_2026 /bin/sh -c \
    'printf "value=%s\n" "${LP_AUTO_DEMO_2026-unset}"'
~~~

`env -u` is common yet **not guaranteed across all `env` implementations**. Check the target manual; alternatively use a **subshell**:

~~~sh
(
    unset LP_AUTO_DEMO_2026
    /bin/sh -c 'printf "value=%s\n" "${LP_AUTO_DEMO_2026-unset}"'
)
~~~

This strips the variable from the child's environment without altering the parent shell. Note that **all other variables remain inherited**; this is a single-variable probe, not a full allowlist.

### 7.2. Empty Variables Differ From Missing Variables

~~~sh
(
    LP_AUTO_DEMO_2026=''
    export LP_AUTO_DEMO_2026
    /bin/sh -c '
        if [ "${LP_AUTO_DEMO_2026+x}" = x ]; then
            printf "present (possibly empty)\n"
        else
            printf "missing\n"
        fi
    '
)
~~~

In POSIX shell, `${NAME+x}` tests **whether the variable is set**; `${NAME:-fallback}` uses the fallback when missing **or empty**. Applications may treat empty values as valid or invalid; define that in the contract.

### 7.3. Command-Scoped Assignment Differs From Persistent Variables

~~~sh
LP_AUTO_DEMO_2026='one-command' \
    /bin/sh -c 'printf "%s\n" "$LP_AUTO_DEMO_2026"'
~~~

The variable exists only for that invocation and never writes to profiles or global config. Never expect it to survive into the next CI step or process.

### 7.4. Parent Variables Can Sneak Back via Shell Expansion

~~~sh
/usr/bin/env -i PATH="$PATH" \
    /bin/sh -c 'printf "PATH was copied intentionally\n"'
~~~

`$PATH` is **expanded by the parent shell before running `env`**, deliberately passing the old PATH into the child. Likewise `HOME="$HOME"` or `TOKEN="$TOKEN"` does not isolate anything. To test independently of developer settings, specify vetted literal values rather than copying blindly.

## 8. PATH and Command Lookup Are Frequent Hidden Dependencies

### 8.1. Two PATHs Can Pick Two Different Executables

~~~text
Developer: /home/dev/.local/bin:/opt/tool/bin:/usr/bin:/bin
CI:        /usr/bin:/bin
~~~

Running `some-tool` may succeed in one and fail in the other, or resolve different versions. Record **the actual executable** and version, not merely "tool present".

### 8.2. Checking Command Resolution

~~~sh
command -v sh
command -v env
command -v sort
~~~

In Bash:

~~~bash
type -a sh
type -a sort
~~~

`type -a` is a Bash feature absent from strict POSIX `sh`. Results in an interactive shell **do not prove** how a child shell resolves commands under a different PATH.

### 8.3. Verify Inside the Minimal Environment Itself

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C \
    /bin/sh -c '
        printf "sort-path="
        command -v sort
        printf "sh-path="
        command -v sh
    '
~~~

Returned paths depend on the host, e.g., `/usr/bin/sort` and `/bin/sh`. If a tool isn't in the allowlisted PATH, it reports missing—evidence of an undeclared toolchain dependency, **not an excuse to copy your personal PATH**.

### 8.4. Shell Builtins Do Not Prove PATH Works

`cd`, `printf`, and `export` are usually shell builtins. `command -v printf` simply prints `printf`. Test an actual **external** executable such as `sort`:

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' /bin/sh -c '
    if command -v sort >/dev/null 2>&1; then
        printf "sort available\n"
    else
        printf "sort missing\n" >&2
        exit 127
    fi
'
~~~

Here `exit 127` is a test-chosen convention; not every app uses identical exit contracts.

### 8.5. Aliases, Functions, Wrappers, and Cached Lookup

Commands in interactive shells may be aliases/functions or hashed paths. A fresh `/bin/sh -c` does not load interactive startup files or inherit shell functions. Wrapper scripts can also alter PATH before invoking the real tool. Reports must record **executable, argv, working directory, launcher, and target process environment**, not merely command text.

## 9. HOME, TMPDIR, and XDG: Variables Pointing Outside the Environment

### 9.1. Missing HOME Can Expose Dotfile Dependencies

A CLI may look up `$HOME/.config/tool/config` or query the OS user database. When stripping `HOME` causes failure, distinguish whether the app needed **the `HOME` variable**, a **writable directory**, or **config files inside real HOME**.

If it only passes with your real `HOME`, it is likely using undeclared credential/cache dotfiles. Reliable tests use an **isolated test-home fixture** holding only approved files.

### 9.2. Supply a Fresh Test-Home Instead of Real HOME

Unix example using `mktemp`:

~~~sh
(
    set -eu
    test_home=$(mktemp -d)
    trap 'test -n "$test_home" && rm -r "$test_home"' EXIT

    /usr/bin/env -i HOME="$test_home" PATH='/usr/bin:/bin' \
        LC_ALL=C /bin/sh -c '
            printf "home-configured=%s\n" "${HOME+x}"
            if [ -d "$HOME" ]; then printf "directory-exists=yes\n"; fi
        '
)
~~~

Output:

~~~text
home-configured=x
directory-exists=yes
~~~

`mktemp -d` is not guaranteed on every POSIX system; elsewhere use the platform's safe temp-directory API. Cleanup must touch **only the single path created by the lab**. On shared/production machines, verify `mktemp` and path checks before deleting; never run `rm -rf "$HOME"` to "clean a test".

### 9.3. `TMPDIR`, `TEMP`, and `TMP` Are Not Identical

`TMPDIR` commonly affects Unix utilities, while `TMP`/`TEMP` are common on Windows and other runtimes. Some tools ignore all three and hardcode defaults. When allowlisting temp dirs, check:

- Does the temp directory **exist and permit writes**?
- Is there enough free space/quota?
- Are **private permissions** needed for sensitive temp files?
- Is the path compatible with the runtime, container mounts, and sandboxing?
- Does the tool reuse cached files from prior runs?

### 9.4. `XDG_CONFIG_HOME` and `XDG_RUNTIME_DIR` Have Distinct Roles

`XDG_CONFIG_HOME` points to configuration, `XDG_CACHE_HOME` to caches, while `XDG_RUNTIME_DIR` on desktop Linux is typically provisioned by the user session with strict ownership, permissions, and lifetime rules. Never point `XDG_RUNTIME_DIR` to an arbitrary folder just to silence errors from apps needing session sockets.

### 9.5. Omitting HOME Does Not Isolate the Filesystem

`env -i` does not stop apps from reading `/etc/tool.conf`, files in cwd, or OS user databases. If you must **prevent reading external files**, use test fixtures, filesystem sandboxes, containers, or process permissions. Never treat a minimal environment as a security sandbox.

## 10. Locale, Timezone, and Encoding: Can Alter Output While Still Exiting 0

### 10.1. Choose Locale to Match Data Requirements

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C \
    /bin/sh -c 'printf "locale=%s\n" "$LC_ALL"'
~~~

The `C` locale usually exists and makes POSIX utilities handle ASCII/bytes consistently. However, it is normally **not a UTF-8 locale**: when processing Vietnamese/Unicode text, select an installed encoding/locale and verify availability in the target environment:

~~~sh
locale -a
locale charmap
~~~

`C.UTF-8` or `en_US.UTF-8` **are not guaranteed present** in every container/image. Never hardcode an uninstalled locale into an allowlist and ignore warnings.

### 10.2. `TZ` Controls Timezone Rules, Not Freezing Time

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' TZ=UTC LC_ALL=C \
    /bin/sh -c 'date'
~~~

When tools and the OS honor `TZ`, timestamps render in UTC. Still, it does not freeze the clock or control every time API. Fully deterministic timestamp tests require fixed input timestamps or clock injection.

### 10.3. Permissible Variance vs. Environment Bugs

Suppose two runs both exit 0:

~~~text
Normal:  04/12/2026 10:00
Minimal: 2026-12-04T03:00:00Z
~~~

This illustrates how **the exact same instant** renders differently by timezone/locale; it is not output from a specific command. Tests must define expected time semantics, format, and allowed variance.

### 10.4. Set Variables Before Runtime Startup

Some runtimes read locale/timezone/encoding only at process startup or stream creation. Mutating environment mid-process does not guarantee subsystems reload. In minimal-env tests, pass variables **at child creation time**, not after libraries initialize.

## 11. Shell Startup Files and Interpreter Config Variables

### 11.1. A Fresh Shell Does Not Necessarily Load Your Profile

Login, interactive, and non-interactive shells follow different startup-file rules:

| Shell Type | Typical Behavior | Pitfall |
|---|---|---|
| Interactive Bash | Aliases, functions, shell options, user profile/rc | Scripts may rely on aliases absent in CI. |
| Non-interactive Bash | Runs scripts/`-c`, honors `BASH_ENV` | `BASH_ENV` can silently inject startup code. |
| POSIX sh | Startup depends on mode/implementation | Do not assume Bash behavior. |
| Interactive PowerShell | May load `$PROFILE` | `-NoProfile` automation sees a different command table. |
| Scheduler/service | Often skips login shells entirely | PATH/HOME/locale differ from terminal. |

### 11.2. `BASH_ENV` Is a Real Environment Dependency

Under certain non-interactive Bash invocations, Bash sources the file named by `BASH_ENV`. `bash --noprofile --norc` skips several profile/rc paths, yet **does not disable every non-interactive startup hook**. Using `env -i` strips `BASH_ENV` from the inherited environment unless explicitly re-added.

### 11.3. Never Source a Profile Just to Make Commands Work

If a script succeeds only after:

~~~sh
# Approach requiring extreme caution:
# . "$HOME/.profile"
~~~

it pulls in uncontrolled state—PATH, proxies, credentials, and side effects. Instead, pinpoint the exact variables/paths needed, configure them in the launcher/CI config, and re-test under the minimal environment.

### 11.4. Non-Interactive Mode Is Part of Testing

Where Bash is installed, e.g.:

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C \
    /bin/bash --noprofile --norc -c \
    'printf "non-interactive-bash\n"'
~~~

`/bin/bash` is not guaranteed on every Unix (common on macOS, absent on minimal images). If production requires Bash, specify its exact path/version; never swap `/bin/sh` blindly while keeping Bash-only syntax.

## 12. Secrets, Proxies, and Runtime Flags: Riskier Hidden Dependencies Than PATH

### 12.1. Sensitive Variables Leak Into Child Processes Unintentionally

Cloud tokens, SSH agent sockets, package registry credentials, and DB URLs propagate to every child if launchers inherit full environments. A test command needing no cloud access **must not receive tokens** in its environment.

Never run:

~~~sh
# DO NOT RUN in real environments holding secrets:
# env | sort
# printenv
# set
~~~

Those expose values in terminal recordings, CI logs, or support tickets. When auditing, emit only **approved variable names**, never values.

### 12.2. Variables That Silently Alter Behavior Without Code Changes

| Category | Examples | Possible Impact |
|---|---|---|
| Credentials | `AWS_PROFILE`, `AWS_ACCESS_KEY_ID`, `GITHUB_TOKEN` | Authentication or account selection. |
| Proxies | `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY` | Network routing. |
| Certificate paths | `SSL_CERT_FILE`, `REQUESTS_CA_BUNDLE` | Trust store / CA verification in supporting libraries. |
| Interpreter lookup | `PYTHONPATH`, `PYTHONHOME`, `NODE_PATH` | Module/package resolution. |
| Runtime flags | `NODE_OPTIONS`, `JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS` | Runtime startup or launcher options. |
| Dynamic loader | `LD_PRELOAD`, `LD_LIBRARY_PATH` | Shared library loading on Unix/Linux. |
| Build/exec context | `VIRTUAL_ENV`, `CONDA_PREFIX` | Toolchain/config chosen by wrappers. |

Semantics vary by OS, runtime, and version; stripping inherited environment with `env -i` **does not solve all injection or privilege boundary issues**. Executable provenance and trust boundaries still matter.

### 12.3. Report Sources Without Exposing Values

Example report:

~~~text
toolchain: configured and validated
HOME source: isolated test directory
proxy: intentionally absent
credentials: intentionally absent
runtime option injection: intentionally absent
locale: C
result: PASS
~~~

For real secrets, even reporting `present/missing` can leak sensitive metadata in certain contexts; omit presence flags when unnecessary. Never put literal tokens in exercise files, command arguments, or logs.

### 12.4. Minimal Environment Is Not a Security Sandbox

A command lacking `AWS_ACCESS_KEY_ID` can still access instance roles, metadata services, credential files, agent sockets, cloud workload identities, or network endpoints if OS/runner permissions allow. Enforce authorization and isolation at the proper layer; minimal environment is **one step** in dependency testing and minimizing variable exposure.

## 13. Windows and PowerShell: Child Process Environment, Not Terminal Window State

### 13.1. Key Differences to Understand

On Windows, process environments have distinct rules:

- Variable names are normally **case-insensitive**, unlike typical Unix.
- `Path` separates directories with `;`, while `PATHEXT` affects how command processors resolve executable extensions.
- `SystemRoot`/`WINDIR` and other core OS variables may be required by programs/Windows APIs. Clearing everything does not guarantee a runnable environment.
- `$env:NAME` edits the **current PowerShell process** environment only; it does not persist in User/Machine settings.
- Windows PowerShell 5.1 and PowerShell 7 differ in `Start-Process` capabilities/options across versions.

Never use `setx` or edit User/Machine Registry keys for minimal-env tests. Persistent changes pollute other sessions and are hard to undo cleanly.

### 13.2. Never Test by Deleting Variables in Your Live PowerShell Session

Avoid:

~~~powershell
# DO NOT RUN in your live working session:
# Remove-Item Env:\PATH
# Remove-Item Env:\SystemRoot
# $env:TEMP = ''
~~~

PowerShell script blocks `& { ... }` **do not automatically roll back changes to the `Env:` provider** on exit. To test cleanly, launch a **child process** with its own custom environment.

### 13.3. .NET `ProcessStartInfo` Gives a Child Its Own Environment

**Windows-only** example using `cmd.exe` from `ComSpec` without mutating the parent PowerShell environment:

~~~powershell
& {
    $cmdExe = $env:ComSpec
    if (-not $cmdExe -or -not (Test-Path -LiteralPath $cmdExe)) {
        throw 'cmd.exe path is unavailable in ComSpec'
    }

    foreach ($includeDemo in @($false, $true)) {
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = $cmdExe
        $psi.Arguments = '/d /c "if defined LP_AUTO_DEMO_2026 (echo present) else (echo missing)"'
        $psi.UseShellExecute = $false
        $psi.CreateNoWindow = $true
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $false

        $psi.EnvironmentVariables.Clear()
        if ($env:SystemRoot) {
            $psi.EnvironmentVariables['SystemRoot'] = $env:SystemRoot
        }
        if ($env:WINDIR) {
            $psi.EnvironmentVariables['WINDIR'] = $env:WINDIR
        }
        if ($includeDemo) {
            $psi.EnvironmentVariables['LP_AUTO_DEMO_2026'] = 'test-value'
        }

        $child = [System.Diagnostics.Process]::Start($psi)
        try {
            $output = $child.StandardOutput.ReadToEnd().Trim()
            $child.WaitForExit()
            Write-Output ("include={0}; result={1}; exit={2}" -f
                $includeDemo, $output, $child.ExitCode)
        }
        finally {
            $child.Dispose()
        }
    }
}
~~~

Expected output on standard Windows:

~~~text
include=False; result=missing; exit=0
include=True; result=present; exit=0
~~~

`SystemRoot`/`WINDIR` are passed because this runs on Windows, not as proof they aren't OS dependencies. `ComSpec` is used strictly by the parent to locate the executable and is not forwarded automatically to the child. The CMD snippet prints only **present/missing**, never the value.

**Lab limits:** results depend on Windows config and `cmd.exe`. Because the child prints a single short line and `stderr` is unredirected, sequential `ReadToEnd()` suffices here; **never copy this read order** to tools redirecting both stdout and stderr with unbounded output.

### 13.4. `Start-Process` Features Vary Across Versions

Modern PowerShell versions support overriding environment directly when starting processes; inspect `Get-Help Start-Process -Full` on your version first. `-UseNewEnvironment` on Windows **does not mean** "an empty environment": it can pick up machine-scope defaults. To verify a strict allowlist, process-creation APIs with explicit environment dictionaries are clearest.

### 13.5. Windows CMD `setlocal` Is Useful Yet Not `env -i`

In CMD batch:

~~~bat
@echo off
setlocal
set "LP_AUTO_DEMO_2026=temporary"
echo %LP_AUTO_DEMO_2026%
endlocal
~~~

`setlocal` scopes environment changes inside the batch file and restores them at `endlocal`, yet **does not clear the inherited environment**. To test hidden dependencies, construct a clean environment block for a child or run in an isolated test environment.

## 14. Python `subprocess.run(env=...)`: Replacing the Whole Inherited Environment

### 14.1. `env=None` vs. `env=dict`

In Python:

~~~python
import subprocess

# env=None: normally inherits the current process environment.
# env={"KEY": "VALUE"}: supplies a dedicated mapping to the child.
~~~

`env=None` differs from `env={}`: an empty dict requests **an environment stripped of inherited keys**, within OS/runtime limits. Some OSes enforce special variables or system requirements; if a child fails to launch, check platform requirements before blaming the API.

### 14.2. Safe Python A/B Pattern Without `shell=True`

~~~python
import os
import subprocess
import sys

code = (
    "import os; "
    "print('value=' + os.environ.get('LP_AUTO_DEMO_2026', 'missing'))"
)

minimal = {}
if os.name == "nt":
    # Some Windows tools require OS paths; preserve only approved keys.
    for name in ("SystemRoot", "WINDIR"):
        if name in os.environ:
            minimal[name] = os.environ[name]
else:
    minimal["PATH"] = "/usr/bin:/bin"
    minimal["LC_ALL"] = "C"

for include in (False, True):
    child_env = minimal.copy()
    if include:
        child_env["LP_AUTO_DEMO_2026"] = "from-child-allowlist"

    result = subprocess.run(
        [sys.executable, "-c", code],
        env=child_env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )
    print("include:", include)
    print("stdout:", result.stdout.strip())
    print("exit:", result.returncode)
~~~

Expected output:

~~~text
include: False
stdout: value=missing
exit: 0
include: True
stdout: value=from-child-allowlist
exit: 0
~~~

The child runs via `sys.executable` instead of searching `python` on PATH, so the test isolates **variable behavior** without accidentally swapping interpreters. `capture_output=True` fits single-line output; unbounded outputs need streaming and memory caps.

### 14.3. Do Not Confuse Python Startup Flags With Normal Env Data

`PYTHONPATH`, `PYTHONHOME`, `PYTHONUTF8`, and `PYTHONIOENCODING` affect interpreter startup. If launching Python with `env={}` breaks importing a separately installed package, check **venv, packaging, site paths, executable**, and import configuration instead of blindly cloning the developer environment.

### 14.4. Grandchild Process Environments

If Python child A uses `subprocess.Popen` to spawn grandchild B without passing a custom `env`, B inherits A's environment. Yet if A alters/sanitizes env or a runner enforces policy, B can differ. Across multi-layer launchers, inspect **the actual target process**, not only the outer Python wrapper.

## 15. Node.js: `spawn` With Explicit `env` Instead of Global `process.env`

### 15.1. Node Can Pass a Dedicated `env` Object

~~~javascript
const { spawn } = require("node:child_process");

const childScript = [
  "console.log('value=' + (process.env.LP_AUTO_DEMO_2026 || 'missing'));"
].join("");

const minimal = {};
if (process.platform === "win32" && process.env.SystemRoot) {
  minimal.SystemRoot = process.env.SystemRoot;
}

for (const include of [false, true]) {
  const env = { ...minimal };
  if (include) env.LP_AUTO_DEMO_2026 = "node-child";

  const child = spawn(process.execPath, ["-e", childScript], {
    env,
    shell: false,
    stdio: ["ignore", "pipe", "pipe"]
  });

  let output = "";
  child.stdout.on("data", chunk => { output += chunk.toString("utf8"); });
  child.stderr.on("data", chunk => {
    process.stderr.write("child error output: " + chunk.length + " bytes\n");
  });
  child.on("error", err => {
    process.stderr.write("spawn failed: " + err.message + "\n");
  });
  child.on("close", (code, signal) => {
    console.log("include=" + include +
      " output=" + output.trim() + " exit=" + code + " signal=" + signal);
  });
}
~~~

In a normal Node environment:

~~~text
include=false output=value=missing exit=0 signal=null
include=true output=value=node-child exit=0 signal=null
~~~

Output line ordering from **two asynchronously spawned children** is not guaranteed. This lab produces tiny output; production code needs **deadlines**, spawn-error handling, and **bounded capture** to avoid hangs/OOM.

### 15.2. `process.env` Is Mutable Global State of the Node Process

Mutating `process.env.PATH` inside a request-handling web server affects subsequent children spawned by unrelated requests. Instead of mutating global state, pass `spawn(executable, args, { env: sanitizedEnv })` at **each child invocation boundary**.

### 15.3. Do Not Use Shell Command Strings to Replicate Tests

`spawn` uses `shell: false` and an argv array, avoiding shell command reparsing on untrusted input. Similarly Python `subprocess.run([...], shell=False)` and Java `ProcessBuilder("exe", "arg")` pass separate arguments. That brings **safety and reproducibility** independently of the environment allowlist.

## 16. Java: `ProcessBuilder.environment().clear()`

### 16.1. Parent JVM and Child Environment Are Separate

In Java, `System.getenv()` returns a view of **the current JVM's environment**. `ProcessBuilder.environment()` returns the map configuring **the environment for children spawned by that ProcessBuilder**. You can prepare a minimal child without touching global JVM state.

~~~java
import java.io.File;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public class MinimalChildEnv {
    public static void main(String[] args) throws Exception {
        String os = System.getProperty("os.name", "");
        String executable = new File(
            new File(System.getProperty("java.home"), "bin"),
            os.startsWith("Windows") ? "java.exe" : "java"
        ).getPath();

        ProcessBuilder builder = new ProcessBuilder(executable, "-version");
        Map<String, String> env = builder.environment();
        env.clear();
        env.put("LP_AUTO_DEMO_2026", "from-allowlist");

        if (os.startsWith("Windows")) {
            String root = System.getenv("SystemRoot");
            if (root != null) env.put("SystemRoot", root);
        } else {
            env.put("PATH", "/usr/bin:/bin");
            env.put("LC_ALL", "C");
        }

        // Never redirect output to pipes without draining them.
        builder.inheritIO();
        Process child = builder.start();
        if (!child.waitFor(10, TimeUnit.SECONDS)) {
            child.destroyForcibly();
            child.waitFor();
            throw new IllegalStateException("child timeout");
        }
        System.out.println("exit=" + child.exitValue());
    }
}
~~~

This is a Java 11+ test example. `java -version` does not print the test variable, yet demonstrates configuring an allowlist for a child JVM. To verify **the child reads the variable**, run a child Java/Python/test program inspecting that key rather than checking `exit=0` on `-version` alone. Stripped JRE installs may lack the launcher in `java.home/bin`, requiring an explicit toolchain executable path.

### 16.2. Java Flags and Environment Differ

`JAVA_TOOL_OPTIONS`, `JDK_JAVA_OPTIONS`, or build-tool variables can alter launched JVMs. Calling `env.clear()` and restoring vetted keys prevents inheriting terminal runtime flags. However, `System.getProperty("lesson.mode")` in the child only exists if the launcher/code **explicitly sets the system property**—it does not appear automatically from similarly named environment keys.

### 16.3. Avoid Deadlocking on Two Redirected Pipes

If `ProcessBuilder` redirects stdout/stderr to pipes, **drain both concurrently** while the child runs, or merge/redirect deliberately. Calling `waitFor()` before reading can deadlock when pipes fill. The sample uses `inheritIO()` because no capture is needed, though if CI pipes the parent's stdout, an upstream consumer must still drain it.

### 16.4. Never Mutate `System.getenv()` via Reflection

Never use reflection or unsupported APIs to tamper with the current JVM's environment map for testing. Behavior varies across JDKs/OSes and corrupts cached configs. Always **spawn children with explicit environments** or inject config through official APIs.

## 17. Inventorying Variables Without Leaking Values

### 17.1. Inspecting Key Names Only Still Needs Output Protection

Where Python 3 is installed, use the environment mapping API to print **names only**, never values:

~~~sh
# Use only when authorized to inventory variable names in this process.
# Emits no raw values; variable names can still be sensitive metadata.
python3 -c 'import os; print("\n".join(sorted(os.environ.keys())))'
~~~

Never use `env | sed 's/=.*//'` as a safe redactor: environment values can contain **newlines**, causing part of a secret value to print on the next line before `=`. The Python snippet omits values, though variable names containing odd characters can still break line-oriented parsers. For real audits, check **approved keys** only or use properly escaped formats with restricted access.

### 17.2. Check a Known List Instead of Dumping Everything

~~~sh
for name in PATH HOME LANG LC_ALL TZ LP_AUTO_DEMO_2026; do
    case "$name" in
        PATH)    [ "${PATH+x}" = x ] && present=yes || present=no ;;
        HOME)    [ "${HOME+x}" = x ] && present=yes || present=no ;;
        LANG)    [ "${LANG+x}" = x ] && present=yes || present=no ;;
        LC_ALL)  [ "${LC_ALL+x}" = x ] && present=yes || present=no ;;
        TZ)      [ "${TZ+x}" = x ] && present=yes || present=no ;;
        *)       [ "${LP_AUTO_DEMO_2026+x}" = x ] && present=yes || present=no ;;
    esac
    printf '%s: %s\n' "$name" "$present"
done
~~~

This snippet is verbose specifically to show that **indirect variable expansion is not directly portable in POSIX sh**. For many keys, use a language with a proper environment dictionary and an approved key list. Never use `eval` to construct variable names from untrusted input.

### 17.3. Bash and PowerShell Provide APIs to List Names

Bash can inspect exported lists via shell mechanisms with care; never treat `export -p` as secret-safe since it prints values too.

PowerShell:

~~~powershell
Get-ChildItem Env: |
    Select-Object -ExpandProperty Name |
    Sort-Object
~~~

This omits values, yet **variable names alone can expose service names, project names, or secret providers**. Never paste full key lists into public tickets.

### 17.4. Report Findings Without Snapshotting the Entire Environment

Recommended record:

~~~text
test-id: minimal-env-001
target: /absolute/path/to/tool
working-dir: isolated-lab
allowlist-key-count: 4
missing-expected-key: LP_AUTO_DEMO_2026
runtime: checked
exit-code: 2
stderr: sanitized, bounded
result: FAIL (missing explicit config)
~~~

Exact reproduction may also require config files, tool versions, and input fixtures, yet **raw secret values never belong in test artifacts**.

## 18. CI, Cron, Services, and Containers: Why Terminal Testing Is Insufficient

### 18.1. Each Launcher Enforces Its Own Environment Policy

~~~text
Developer shell / IDE
    -> inherited shell environment

CI runner
    -> job / step / container / secret scope

Cron or scheduler
    -> often sparse or specially constructed environment

systemd or Windows service
    -> service manager environment + declared settings

Container
    -> image ENV + runtime overrides + orchestrator injection
~~~

The same script can be launched by **very different parent processes**. Cron, systemd, IDEs, and CI runners do not all source `.bashrc` or read profiles like a personal terminal.

### 18.2. Make Minimal-Environment Testing an Explicit Step

POSIX-style example when real toolchains and test files exist:

~~~sh
/usr/bin/env -i \
    PATH='/usr/bin:/bin' \
    LC_ALL=C \
    /bin/sh -c '
        set -eu
        # Invoke approved read-only/unit test commands with explicit paths here.
        printf "minimal-env smoke test\n"
    '
~~~

In real CI, replace `printf` with **read-only or unit tests** carrying clear exit codes and post-conditions. Never turn smoke tests into deploy/DB-write steps just because the runner holds tokens.

### 18.3. Minimal Environments Must Be Built by a Controlled Parent

If a CI job runs:

~~~sh
env -i PATH='/usr/bin:/bin' /bin/sh -c './run-tests.sh'
~~~

the child shell still reads `./run-tests.sh` from the current filesystem. Yet if the script invokes `node`, `python`, or `java` in other directories, stripping PATH causes **command missing** errors that do not prove a secret dependency. Add the **right toolchain paths** to the allowlist or invoke absolute executable paths.

### 18.4. Cron, Task Scheduler, and Services Need Explicit Working Directories

Even with identical environments, a script reading `./config.json` fails when the working directory differs. In tests, log `pwd` and configure working directory via launcher APIs/explicit `cd` rather than abusing `HOME` to paper over relative-path bugs.

### 18.5. Container `ENV` Is Configuration, Not Total Isolation

`ENV` in a Dockerfile or orchestrator settings can make apps work, yet containers still depend on mounts, networks, service identities, OS images, and toolchain PATHs. Running `env -i` **inside a container** still does not isolate those resources. Never put secrets into Dockerfile `ENV` assuming they are safe merely because the image runs in CI.

### 18.6. A Job Often Spawns a Chain of Child Processes

~~~text
CI step shell
  |
  +-- package manager
         |
         +-- build tool
               |
               +-- test runner
                    |
                    +-- external CLI
~~~

Wrapper tools can inject variables or load configs. A test at the outer step shell checks only **that step**; verify key/value visibility inside **the exact target process**. If a test runner passes overly broad inherited environments to children, sanitize at that spawn boundary too.

## 19. Designing Tests to Separate Real Dependencies, Fallbacks, and Bugs

### 19.1. Matrix Should Cover at Least Four Cases

| Case | Environment | Prediction to Confirm |
|---|---|---|
| Normal | Standard developer/runner environment | Baseline task succeeds. |
| Minimal | Mandatory OS baseline variables only | Missing required config is caught cleanly. |
| Explicit | Minimal + published app variables | Task succeeds with right output. |
| Negative | Explicit with missing/invalid value | App fails clearly without silently falling back to another config/secret. |

Running only Normal and Explicit can **miss hidden dependencies** if both accidentally carry the same inherited config.

### 19.2. Test Missing and Empty Variables Separately

~~~text
Key not present:          LP_AUTO_REQUIRED_2026 = missing
Key present but empty:    LP_AUTO_REQUIRED_2026 = ""
Key with invalid value:   LP_AUTO_REQUIRED_2026 = "unknown"
Key with valid value:     LP_AUTO_REQUIRED_2026 = "test"
~~~

Well-behaved apps distinguish every state per contract. Invalid values should return validation errors rather than silently defaulting to production settings.

### 19.3. Check Stability Against Ordering and Unrelated Noise

Inject an unrelated variable:

~~~text
LP_AUTO_NOISE_2026=unrelated
~~~

If output changes, check for wildcard-env parsing bugs, config precedence flaws, or overly broad env readers. Do not assume the prefix `LP_AUTO_` has special meaning anywhere outside this lesson's demo namespace.

### 19.4. Mutation Testing: Change One Input at a Time

Example sequence:

~~~text
Minimal baseline: FAIL missing APP_CONFIG
 + APP_CONFIG=sample-path: PASS
 + HOME=real-home only: PASS
 + HOME=temp-home only: FAIL
~~~

Reasonable analysis: config may load from `APP_CONFIG` or fall back to a file under real-home. Pin down **the effective config source** and ensure tests cannot pass accidentally using sensitive files in real-home.

### 19.5. Assertions Must Check Real Business Outcomes

A test passes when:

1. The process launches the exact executable and working directory.
2. No deadline expires and no I/O errors occur.
3. Exit code matches the contract.
4. Output matches expected schema/content without truncation.
5. No data is read outside allowlisted sources when isolation is required.
6. No unauthorized side effects occur.

When output includes timestamps/random IDs, use pinned fake data or **defined comparison normalization**, never stripping arbitrary differences just to force tests green.

## 20. Lab 1: Shell Test Detecting Missing Required Variables

**Goal:** illustrate the difference between "missing variable caught cleanly" and "right variable explicitly provided", needing no files, network, or admin privileges.

### 20.1. Missing Variable Must Fail Clearly

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C \
    /bin/sh -c '
        set -eu
        : "${LP_AUTO_REQUIRED_2026:?LP_AUTO_REQUIRED_2026 is required}"
        printf "mode=%s\n" "$LP_AUTO_REQUIRED_2026"
    '
~~~

stderr outputs a message containing `LP_AUTO_REQUIRED_2026 is required` and the process returns **a nonzero code**. `: "${NAME:?message}"` catches missing/empty variables upfront instead of failing obscurely deep inside the script.

### 20.2. Supply the Value via Allowlist

~~~sh
/usr/bin/env -i \
    PATH='/usr/bin:/bin' \
    LC_ALL=C \
    LP_AUTO_REQUIRED_2026=test \
    /bin/sh -c '
        set -eu
        : "${LP_AUTO_REQUIRED_2026:?LP_AUTO_REQUIRED_2026 is required}"
        printf "mode=%s\n" "$LP_AUTO_REQUIRED_2026"
    '
~~~

Output:

~~~text
mode=test
~~~

### 20.3. Empty Variable Also Fails

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C \
    LP_AUTO_REQUIRED_2026='' /bin/sh -c '
        : "${LP_AUTO_REQUIRED_2026:?must not be empty}"
    '
~~~

Exits nonzero. If an app assigns a valid meaning to empty values, do not apply `:?` blindly; validate per the app's contract.

### 20.4. Interpreting Outcomes

| Input | `:?` Check | Post-condition |
|---|---|---|
| No `LP_AUTO_REQUIRED_2026` | Fails | Catches undeclared dependency. |
| Present yet empty | Fails | Catches invalid input. |
| Variable = `test` | Passes | Task reads explicit configuration. |

**Pass criterion:** confirm success **did not come from the parent shell's environment**, since `env -i` stripped inherited variables and the test supplied only what was required.

## 21. Lab 2: Automated Python A/B Test Without External Files

**Goal:** reproduce `missing`, `invalid`, and `valid` across **three isolated child processes**. Writes no files, makes no network calls, uses no secrets.

### 21.1. Running in Python 3

~~~python
import os
import subprocess
import sys

child_script = """
import os
import sys

value = os.environ.get('LP_AUTO_REQUIRED_2026')
if value is None:
    print('missing')
    sys.exit(4)
if value != 'test':
    print('invalid')
    sys.exit(5)
print('valid')
sys.exit(0)
"""

minimal = {}
if os.name == "nt":
    for key in ("SystemRoot", "WINDIR"):
        if key in os.environ:
            minimal[key] = os.environ[key]
else:
    minimal["PATH"] = "/usr/bin:/bin"
    minimal["LC_ALL"] = "C"

cases = [
    ("missing", None, 4, "missing"),
    ("invalid", "wrong", 5, "invalid"),
    ("valid", "test", 0, "valid"),
]

for label, value, expected_code, expected_output in cases:
    child_env = minimal.copy()
    if value is not None:
        child_env["LP_AUTO_REQUIRED_2026"] = value

    result = subprocess.run(
        [sys.executable, "-c", child_script],
        env=child_env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=5,
        check=False,
    )

    observed_output = result.stdout.strip()
    passed = (
        result.returncode == expected_code
        and observed_output == expected_output
    )
    print(label, "PASS" if passed else "FAIL")
    if not passed:
        raise AssertionError(
            f"{label}: exit={result.returncode}, stdout={observed_output!r}"
        )
~~~

Output:

~~~text
missing PASS
invalid PASS
valid PASS
~~~

### 21.2. Why Doesn't This Test Use the Parent Environment?

`child_env` is cloned from `minimal.copy()` and receives only the test key when needed. `sys.executable` selects the absolute Python interpreter. `stdin=subprocess.DEVNULL` prevents waiting on terminal input. Output is tiny so `capture_output=True` fits; `timeout=5` prevents hanging in most cases, though process-creation stalls behave by OS.

### 21.3. Why Does a Failure Case Still Print PASS?

`missing` expects exit `4`; `invalid` expects exit `5`. That is **negative testing**: when the app rejects invalid inputs per contract, the test case passes. Never use "exit code must always be 0" as the sole criterion in a suite containing deliberate negative cases.

### 21.4. Extension Exercises

1. Add case `("empty", "", 5, "invalid")`. Why can it differ from `missing`? Because `os.environ.get` returns `""` when present yet empty.
2. Add unrelated `LP_AUTO_NOISE_2026` to child env. Should output change? Under this code, **no**.
3. Modify child code to fall back to `HOME`. Which test starts depending on the host if someone mistakenly swaps `minimal` for `os.environ.copy()`? Any test inheriting real `HOME`.
4. Why avoid printing raw `result.stderr` into public CI logs by default? On real tools stderr may carry sensitive details, even though this lab uses synthetic values.

**Pass criterion:** all three cases produce matching output and exit codes without relying on the parent Python process's full environment.

## 22. Lab 3: Proving PATH and Working Directory Are Two Distinct Dependencies

**Goal:** when a command reports "missing", distinguish PATH lookup errors from relative-path/cwd errors. Creates and deletes no files.

### 22.1. Run 1: PATH Lacks the Executable Directory

~~~sh
/usr/bin/env -i PATH='/dev/null' LC_ALL=C /bin/sh -c '
    if command -v sort >/dev/null 2>&1; then
        printf "sort available\n"
    else
        printf "sort unavailable in this PATH\n"
    fi
'
~~~

Typical output:

~~~text
sort unavailable in this PATH
~~~

`/dev/null` is a special file, not a directory containing `sort`. `/bin/sh` was specified by absolute path so it launched without needing PATH to find `sh`.

### 22.2. Run 2: PATH Contains Standard System Utilities

~~~sh
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C /bin/sh -c '
    if command -v sort >/dev/null 2>&1; then
        printf "sort available\n"
    else
        printf "sort unavailable\n"
    fi
'
~~~

Typical output:

~~~text
sort available
~~~

If the OS does not install `sort` in those directories, output differs—signaling an **installation/toolchain check**, not a reason to add random directories.

### 22.3. Run 3: Changing Environment Does Not Change CWD

~~~sh
printf "parent-cwd=%s\n" "$PWD"
/usr/bin/env -i PATH='/usr/bin:/bin' LC_ALL=C \
    /bin/sh -c 'printf "child-cwd="; pwd'
~~~

Normally both paths match, unless the parent's `PWD` holds a logical symlink path while child `pwd` resolves differently. This reminds you that **working directory is inherited as process state**—a process knows its directory without needing a `PWD` variable.

### 22.4. Classifying Three Symptoms

| Symptom | Likely Cause | Check |
|---|---|---|
| `command -v tool` fails | PATH or tool not installed | Check absolute executable and PATH allowlist. |
| `tool: not found` though binary exists | Missing loader/interpreter/path/runtime | Check shebang, shared libraries, executable path. |
| `./config: No such file` | Relative path and CWD | Check working directory and test fixture path. |

**Pass criterion:** never "fix PATH" when the true bug is CWD or runtime loader, and never assume `env -i` alters working directory.

## 23. Common Errors When Running With Minimal Environments

### 23.1. "With `env -i`, not even `sh` is found"

**Cause:** stripped PATH while invoking executables by bare name. **Fix:** pass `/bin/sh` or an absolute executable path, or supply a PATH allowlist. Verify those absolute paths exist on the target OS.

### 23.2. "Why does `PWD` still appear in the child shell after `env -i`?"

**Cause:** shells/runtimes can initialize certain variables/state on startup. **Fix:** check specifically for the keys you wanted stripped; do not insist every child shell show 0 environment entries.

### 23.3. "I set PATH, yet the script still runs the old tool version"

**Cause:** launcher uses an absolute executable path, wrapper/alias, shell command hashing, package manager, or toolchain config. **Fix:** verify executable and version **inside the target process**, not just PATH.

### 23.4. "Works in terminal, fails in cron"

**Cause:** cron/services use different environments and working directories than interactive shells. **Fix:** explicitly set PATH, toolchain, cwd, and required variables in scheduler config or child launcher.

### 23.5. "Works once I `source .bashrc`"

**Cause:** script relies on undeclared startup config. **Fix:** identify the exact variable/tool path, declare it in launcher/CI config, and re-test in minimal env rather than permanently sourcing user profiles.

### 23.6. "`env -i` yet tool still reads config in real home"

**Cause:** tool queries OS/user databases, uses hardcoded defaults, or reads absolute configs regardless of `HOME`. **Fix:** use test-home fixtures and sandboxing to control filesystem access.

### 23.7. "Set `HOME=temp` and now permission fails"

**Cause:** directory doesn't exist or isn't writable. **Fix:** create a private test-home with proper permissions and inspect path/ACLs/quotas.

### 23.8. "All unit tests fail with `LC_ALL=C`"

**Cause:** tests genuinely require a UTF-8 locale or language-specific collation. **Fix:** select an installed valid locale and pin input/output encoding.

### 23.9. "`C.UTF-8` works locally yet CI warns on locale"

**Cause:** that locale name is absent on the CI image. **Fix:** inspect `locale -a`, pick an installed locale, and verify charmap.

### 23.10. "Same date, different timestamp output"

**Cause:** `TZ`, locale, or default runtime timezone differs. **Fix:** pin test timestamps, timezone, and format per contract instead of raw string comparisons.

### 23.11. "Tool fails TLS checks after clearing env"

**Cause:** lost proxy/CA bundle configuration or hit different network rules. **Fix:** verify approved trust stores and TLS config; **never** disable certificate verification just to turn tests green.

### 23.12. "Without proxy vars, tool cannot reach the network"

**Cause:** infrastructure genuinely requires explicit proxy config. **Fix:** document proxy as a workflow dependency, supply intentionally, and avoid logging credentials in proxy URLs.

### 23.13. "Build tool cannot find packages after removing HOME"

**Cause:** package caches, configs, or registry credentials live under HOME. **Fix:** use approved cache/repository fixtures, explicit configs, and least-privilege credentials.

### 23.14. "Python fails to import module without `PYTHONPATH`"

**Cause:** module was resolved only via a developer's custom module path, or venv/packaging is broken. **Fix:** fix packaging and interpreter selection rather than cloning `PYTHONPATH` into CI.

### 23.15. "Node app changes behavior without `NODE_OPTIONS`"

**Cause:** runtime/launcher received startup flags via environment. **Fix:** pass only approved flags explicitly, checking Node version and required CLI options.

### 23.16. "Java loses behavior without `JAVA_TOOL_OPTIONS`"

**Cause:** JVM properties/options were injected via environment. **Fix:** identify which options belong in the contract, declare them in launcher/build tools, and drop uncontrolled env inheritance.

### 23.17. "Removing `SSH_AUTH_SOCK` breaks git over SSH"

**Cause:** tool depends on an SSH agent unintentionally or genuinely requires authentication. **Fix:** decide whether the task needs network/auth; use offline fixtures for tests, and scope agents/secrets explicitly when auth is needed.

### 23.18. "Python with `env={}` still launches the interpreter"

**Cause:** executable was specified absolutely and the runtime locates its standard library relative to install location. **Fix:** do not assume launching cleanly proves zero remaining OS/config dependencies.

### 23.19. "PowerShell `& { ... }` finishes yet `Env:` wasn't reset"

**Cause:** `Env:` belongs to the process environment, not lexical block scope. **Fix:** use a child process with its own environment; if modifying process env temporarily, save and restore in `finally`.

### 23.20. "PowerShell `Start-Process -UseNewEnvironment` still has variables"

**Cause:** that mode is not defined as an empty dictionary across all systems/versions. **Fix:** use child-creation APIs with explicit environment blocks and inspect the real child environment.

### 23.21. "Windows `cmd.exe` won't start when `SystemRoot` is removed"

**Possible cause:** Windows loaders/APIs depend on core platform variables. **Fix:** explicitly pass **truly required** OS variables in minimal environments rather than insisting on zero keys.

### 23.22. "PowerShell `Start-Process` lacks an option shown in another machine's docs"

**Cause:** different PowerShell/OS versions. **Fix:** check `$PSVersionTable` and `Get-Help Start-Process -Full` on the actual host instead of assuming PS 5.1 and PS 7 match.

### 23.23. "`env -i` test exits 0 yet produces wrong output"

**Cause:** app silently fell back to different default locale/timezone/config and still succeeded. **Fix:** assert exact values, versions, schemas, and config sources.

### 23.24. "Test passes because real HOME holds credentials"

**Cause:** config/credential paths resolved via HOME or OS lookup. **Fix:** use isolated fixtures and negative no-credential tests; never copy real credentials into fixtures.

### 23.25. "Logged `env | sort` in CI and exposed tokens"

**Cause:** `env` prints both names and values. **Fix:** never dump all variables; log allowlisted key validation only, redact, and restrict log access.

### 23.26. "Printed variable names only and still leaked metadata"

**Cause:** variable names can reveal internal system names, environments, or secret providers. **Fix:** log only approved names as needed rather than dumping all key names in sensitive environments.

### 23.27. "Passed `PATH=$PATH` to `env -i` thinking it was isolated"

**Cause:** the parent shell expanded `$PATH` before invoking the child, retaining old dependencies. **Fix:** pass explicit PATH strings or absolute executables.

### 23.28. "`env -i` didn't block the app from making network calls"

**Cause:** it is not a network or privilege sandbox. **Fix:** use network/firewall/container policies when access isolation is the goal.

### 23.29. "A grandchild process still got secrets even though the first child used an allowlist"

**Possible cause:** a downstream launcher loaded configs, metadata identity, or secrets from files/OS APIs. **Fix:** audit downstream boundaries and real credential sources.

### 23.30. "Updated env yet the app keeps using the old value"

**Cause:** runtime/framework read config at startup, cached it, or the process was never restarted. **Fix:** supply env before startup and distinguish dynamic reload from immutable startup config.

### 23.31. "An empty variable was treated as missing"

**Cause:** shell `:-` or app falling back to defaults on empty strings. **Fix:** test missing vs. empty independently and specify validation contracts.

### 23.32. "Works when copying the entire dev-machine environment"

**Cause:** you restored hidden dependencies instead of identifying them. **Fix:** shrink the allowlist and verify every single source; never treat copy-all as reproducible or secure.

## 24. Self-Check Questions

1. Why doesn't a script succeeding on your personal machine prove its configuration is explicit?
2. Does `env -i` modify the current shell's environment or the child process it creates?
3. On Unix, are unexported variables normally passed to child processes?
4. Does `env -i` delete config files, change working directories, or disable networking?
5. Why can a child shell after `env -i` still contain `PWD` or `SHLVL`?
6. How does `env -u NAME` differ from `env -i`?
7. Why can't `env -u` be assumed supported on every POSIX `env` implementation?
8. Why prefer subshells `(...)` over unsetting variables in your main terminal?
9. Are `LP_AUTO_FLAG=''` and an unset variable always equivalent?
10. In the shell, do `${NAME+x}` and `${NAME:-fallback}` test the same condition?
11. What happens when passing `PATH="$PATH"` into `env -i`?
12. When `command -v printf` returns a builtin, does it prove PATH resolves external tools properly?
13. Is `PATH` the same as Java classpath or Python `sys.path`?
14. Why must tests verify exact executables and versions instead of command names alone?
15. Can a missing `HOME` failure come from the variable itself or from files beneath `HOME`?
16. Is creating an empty test-home the same as using real `HOME`?
17. Is `TMPDIR` the only variable name runtimes use for temporary files?
18. Why shouldn't you point `XDG_RUNTIME_DIR` to an arbitrary directory?
19. Is `LC_ALL=C` always suitable for Vietnamese text data?
20. Why check `locale -a` before choosing `C.UTF-8`?
21. Does setting `TZ=UTC` freeze the current time?
22. Which Bash mode can `BASH_ENV` affect?
23. Why can reading all of `.bashrc` in automation mask hidden dependencies?
24. Why shouldn't `SSH_AUTH_SOCK` or `GITHUB_TOKEN` be copied into children that don't need them?
25. Does running under `env -i` guarantee an application has no cloud or network access?
26. On Windows, why must `SystemRoot` sometimes be preserved even in minimal environments?
27. Does `setlocal` in CMD clear the inherited environment to empty?
28. In Python, how does `subprocess.run(env=None)` differ from `subprocess.run(env={})`?
29. Which hidden dependency does launching Python children with `sys.executable` avoid?
30. In Node.js, why use `spawn(..., {env: childEnv})` instead of mutating `process.env` across concurrent requests?
31. In Java, does `ProcessBuilder.environment().clear()` wipe the parent JVM's environment?
32. Why test missing, empty, invalid, and valid values separately?
33. Why is comparing only exit code 0 between Normal and Minimal runs insufficient?
34. If a tool runs only with real `HOME`, is concluding "real HOME is required" complete?
35. If a child created with an allowlist spawns a grandchild that still gets secrets, where should you investigate?
36. When running minimal-environment tests in CI, what should be logged without leaking secrets?

## 25. Suggested Answers

1. Because it may rely on undeclared PATH, HOME, credentials, proxies, locales, tool versions, files, and shell startup state.
2. It constructs the environment for the **child**, leaving the calling shell untouched.
3. Not by default; requires `export` or another explicit passing mechanism.
4. No; `env -i` only replaces the process environment mapping—it is not a sandbox.
5. Shells/runtimes may initialize those variables/states after starting.
6. `env -u` strips **a single variable**; `env -i` clears inherited environment to rebuild from an allowlist.
7. Because `env` options/syntax vary across implementations; check the OS manual.
8. Subshells isolate changes to the test block without breaking your interactive session.
9. No; apps can distinguish missing keys from empty string values.
10. No; `+x` tests presence, while `:-` falls back when missing **or empty**.
11. The parent shell expands `$PATH` first, passing the old PATH into the child and retaining developer dependencies.
12. No; shell builtins prove nothing about external command lookup.
13. No; PATH locates executables, Java classpath locates classes, and Python `sys.path` handles module imports.
14. Wrappers, aliases, or PATH ordering can resolve different binaries or versions across environments.
15. Either is possible; compare real HOME against a controlled test-home to confirm.
16. No; real HOME may hold config files, cached packages, and secrets absent from the fixture.
17. No; there are `TMP`, `TEMP`, API/runtime defaults, and tool-specific settings.
18. `XDG_RUNTIME_DIR` enforces ownership, permission, session lifetime, and socket rules that random directories cannot replicate.
19. No; locale `C` is usually non-UTF-8 and lacks proper Unicode text handling.
20. Because many images/distros do not install locales with identical names.
21. No; `TZ` sets timezone formatting/conversion rules without freezing the clock.
22. It can affect non-interactive Bash per Bash startup rules.
23. Profiles carry side effects and hidden settings, keeping tests tied to the developer's machine.
24. Children could read or leak secrets/agent sockets; least privilege applies.
25. No; credential files, workload identities, OS permissions, and networking remain accessible.
26. Several Windows programs/APIs need core platform variables to run or locate system resources.
27. No; `setlocal` only scopes environment mutations inside the batch block.
28. `env=None` inherits the parent's environment; `env={}` requests an empty child mapping within OS limits.
29. Avoids searching `python` on PATH and accidentally picking another interpreter.
30. Because `process.env` is shared mutable global state; altering it affects children spawned for other requests.
31. No; it clears only the map **destined for the ProcessBuilder's child**.
32. Because presence and validity differ; negative tests prove the app fails transparently.
33. Because outputs can shift due to locale/timezone/config/credentials/tool versions while still exiting 0.
34. Not yet; the true dependency may be a file/config/cache under real HOME rather than the variable value itself.
35. Inspect downstream launchers, config files, agent sockets, workload identities, runtime hooks, and the process tree.
36. Log test ID, absolute executable (if non-sensitive), sanitized argv, OS/runtime versions, cwd, **allowlisted variable names**, validation outcomes, exit code, bounded stderr, and post-conditions—never raw secret values.

## 26. Checklist for Scripts, Test Harnesses, and CI

| Question to Answer | Action Required |
|---|---|
| **Is the task safe to test?** | Use read-only commands/test fixtures; never deploy, bill, or delete data. |
| **Identified the real executable?** | Record absolute executable and tool version, not bare command names. |
| **Pinned argv?** | Use argv arrays from applications; quote cleanly in shells. |
| **Is working directory explicit?** | Set cwd explicitly; never rely on terminal location. |
| **Does the program need a shell?** | If not, invoke executable directly—skip `sh -c` or `shell=True`. |
| **Is the environment a true allowlist?** | Start from `env -i`/child env map; include only approved keys. |
| **Did developer PATH sneak in?** | Avoid `PATH="$PATH"` when testing PATH independence. |
| **Are OS/toolchain paths valid?** | Verify `/bin/sh`, `/usr/bin/env`, or target platform paths. |
| **Does the script need PATH for subcommands?** | Supply a controlled PATH or use absolute executable paths. |
| **Passed HOME for configs?** | Use an isolated test-home instead of implicitly reading real HOME. |
| **Temp directory exists and writable?** | Provision privately with proper permissions and cleanup. |
| **Locale/encoding consistent?** | Pick an installed locale and enforce UTF-8 per contract. |
| **Timezone pinned?** | Set `TZ` where needed and pin test timestamps. |
| **Do shell startup files interfere?** | Audit login/interactive/`BASH_ENV`/PowerShell profiles. |
| **Any inherited runtime flags?** | Audit `NODE_OPTIONS`/`JAVA_TOOL_OPTIONS`/`PYTHONPATH`... |
| **Proxies/TLS certs managed properly?** | Add only if needed by workflow; never disable TLS validation. |
| **Are credentials over-provisioned?** | Scope down permissions; never copy secrets to test children. |
| **Empty environment vs. empty values?** | Test missing, empty, invalid, and valid separately. |
| **Verified outputs beyond exit code?** | Assert schemas/contents/side effects per contract. |
| **Enforced timeouts and resource limits?** | Prevent infinite child hangs or unbounded output. |
| **Drained stdout/stderr properly?** | Consume redirected pipes concurrently and boundedly. |
| **Cleanup scoped strictly to lab files/processes?** | No wide wildcards, no killing out-of-scope processes. |
| **Multi-layer child processes?** | Inspect environment inside the target process, not only the first launcher. |
| **Tested on Windows?** | Preserve OS-required keys using explicit process environment maps. |
| **Filesystem/network dependencies?** | Track separately; `env -i` does not isolate those resources. |
| **Is reporting secret-safe?** | Never log raw env, credentials, secret-bearing argv, or sensitive paths. |
| **Regression suite covers Normal/Minimal/Explicit/Negative?** | Ensure no hidden fallback masks dependencies. |
| **Conclusions backed by evidence?** | Vary one group at a time, reproduce, and document allowlist rationale. |

### 26.1. Sample Allowlist Contract for an Application

~~~text
Command:   absolute-path-to-validated-tool
Argv:      fixed and quoted/structured
CWD:       isolated test workspace
Stdin:     explicitly provided or closed
Stdout:    bounded capture, validated
Stderr:    bounded diagnostics, sanitized
Timeout:   finite, with cleanup of owned child

Environment:
  PATH:    explicit toolchain search path
  LANG:    supported locale if text needs it
  HOME:    isolated directory if config/cache is needed
  TMPDIR:  controlled writable temporary directory
  APP_*:   only keys accepted by this tool

Omitted:
  Credentials and cloud agent sockets unless required
  Developer-specific runtime flags
  Undocumented config and proxy overrides
~~~

This is a **sample contract**, not implying every app needs PATH, LANG, HOME, and TMPDIR. A tool invoked by absolute path on a fixed input may need even less. If an app genuinely needs proxies/CAs or OS variables, add them with verifiable justification.

### 26.2. Decision Tree When Minimal Tests Fail

~~~text
                Minimal environment test FAIL
                             |
                             v
                     Spawn succeeded?
                       /           \
                     No             Yes
                      |              |
                      v              v
                Executable,     Exit code/output?
                loader, PATH,       /        \
                OS variables     Missing      Invalid result
                                   |               |
                                   v               v
                            Check config      Locale/TZ,
                            and input presence  cwd, files,
                                   |            tool version
                                   v               |
                           Add one variable/       |
                           source per turn         |
                                   \               /
                                    v             v
                                 Re-test and verify
                                          |
                                          v
                           Document dependency + regression
~~~

### 26.3. Minimum Information to Record During Review

Every environment key added to an allowlist should document: **key name**, **consuming process**, **purpose**, **trusted source**, **validation**, **secret sensitivity**, **platform support**, and **the test proving removing it causes failure or altered output**. That prevents allowlists from bloating back into copies of a developer's environment.

## 27. Official References

Consult these specifications for environment, startup, and process creation; verify your target OS/runtime version before relying on specific flags:

- [POSIX — env utility](https://pubs.opengroup.org/onlinepubs/9699919799/utilities/env.html): running commands in a modified environment, `-i` semantics.
- [GNU Coreutils — env](https://www.gnu.org/software/coreutils/manual/coreutils.html#env-invocation): `-i`, `-u`, and setting variables before commands.
- [POSIX — Environment Variables](https://pubs.opengroup.org/onlinepubs/9699919799/basedefs/V1_chap08.html): standard environment variables and locale impact.
- [GNU Bash Manual — Bash Startup Files](https://www.gnu.org/software/bash/manual/html_node/Bash-Startup-Files.html): interactive/login/non-interactive rules and `BASH_ENV`.
- [GNU Bash Manual — Environment](https://www.gnu.org/software/bash/manual/html_node/Environment.html): how shells export variables to command environments.
- [Python Standard Library — subprocess](https://docs.python.org/3/library/subprocess.html): `env` parameter, `run`, `Popen`, timeouts, and streams.
- [Python Standard Library — os.environ](https://docs.python.org/3/library/os.html#os.environ): Python process environment mapping.
- [Node.js — child_process](https://nodejs.org/api/child_process.html): `spawn()`, `env`, and standard streams.
- [Node.js — process.env](https://nodejs.org/api/process.html#processenv): process environment in the Node runtime.
- [Java SE — ProcessBuilder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ProcessBuilder.html): `environment()`, `directory()`, `redirectErrorStream()`.
- [Microsoft Learn — Environment Variables in PowerShell](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_environment_variables): `Env:` provider, Process/User/Machine scopes.
- [Microsoft Learn — ProcessStartInfo.EnvironmentVariables](https://learn.microsoft.com/en-us/dotnet/api/system.diagnostics.processstartinfo.environmentvariables): supplying child process environments.
- [freedesktop.org — XDG Base Directory Specification](https://specifications.freedesktop.org/basedir-spec/latest/): `XDG_CONFIG_HOME`/`XDG_RUNTIME_DIR` semantics and runtime directory rules.
- [Dockerfile reference — ENV](https://docs.docker.com/reference/dockerfile/#env): declaring environment inside images/containers.

**Note:** details for `env -u`, `Start-Process` flags, and toolchain variables vary by OS. Never treat GNU/Linux examples as specifications for Windows PowerShell, CMD, or every Unix.

## 28. Summary

**Running with a minimal variable set** is a technique to verify **completeness of explicit configuration**, not an obligation to force every command into an empty environment. The idea is replacing broad inherited environments with a **justified allowlist**, then observing what changes.

~~~text
Normal run
   |
   v
Minimal environment run (env -i / child env mapping)
   |
   +-- FAIL?  ->  Check executable, cwd, input, PATH,
   |               HOME/config, locale, proxy/CA, runtime flags
   |                  |
   |                  v
   |              Add one evidenced input at a time
   |                  |
   |                  v
   |              Explicit run + negative tests
   |
   +-- PASS?  ->  Compare output/side effects, not exit 0 alone
                      |
                      v
                Document contract and regression test
~~~

| Tool | Mechanism to Build Minimal Child Environment |
|---|---|
| POSIX/GNU-BSD Unix shell | `env -i KEY=value ... executable argv...`. |
| POSIX shell, drop one name | `env -u NAME ...` where supported, or `(...)` + `unset`. |
| Python | `subprocess.run(..., env=explicit_dict)`. |
| Node.js | `spawn(executable, args, {env: explicitObject})`. |
| Java | `ProcessBuilder.environment().clear()` then `put` approved keys. |
| Windows/PowerShell | Launch child via `ProcessStartInfo` with explicit env map keeping OS-required keys. |

Variables like `PATH`, `HOME`, `TMPDIR`, `LANG`, `LC_ALL`, `TZ`, or proxy/CA settings **need not look identical for every tool**. Add them only when tests prove their role, permitted values, and behavior when missing or invalid. Use isolated fixtures instead of accidentally leaning on real-home, user profiles, or developer credentials.

**Most importantly:** `env -i` does not isolate filesystems, working directories, permissions, networking, tool versions, or identity. Thorough tests control those factors as needed, enforce timeouts/quotas, and keep secrets out of logs.

**Final takeaway:** **Never clone a developer machine's environment to hide failures. Run inside a minimal child environment, restore each dependency with evidence, verify output behavior, and preserve the allowlist as part of your automation contract.**