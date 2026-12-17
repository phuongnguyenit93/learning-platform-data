# Testing Missing or Failing Tools

A script invokes `jq` to parse JSON, yet `jq` is not installed on a new runner. Another host has `python3` in `PATH`, yet the executable cannot run due to missing permissions. A pipeline finishes with exit code `0` even though a mid-stage tool failed. A PowerShell job emits red error text yet still reports success. A batch file misuses `if errorlevel 1` and masks the real failure. All of these scenarios require **negative-path testing**, not merely proving a script works when every tool is present and every step succeeds.

This lesson belongs to the **Testing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module scope covers mastering shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; writing scripts, controlling processes, configuring `PATH`, and distinguishing Bash from PowerShell for safe, testable automation. This lesson's direct topic is **"Testing Missing or Failing Tools"**: designing tests for dependent commands that cannot be found, are denied execution, launch yet return error codes, write to stderr, or emit invalid output.

> **Principle:** Finding a program **does not mean** it can run; **running** does not mean **succeeding**; **exit 0** does not automatically mean **valid output**. Tests must separate **lookup -> launch -> execution -> result**, verifying exit codes, error streams, and postconditions.

Examples use dummy data, read-only utilities, or stubs built inside a test environment. Never delete/modify real files, alter system `PATH`, install production packages, or intentionally break live services just to test failure paths.

## 1. Learning objectives

After this lesson, learners will be able to:

1. Identify failure modes: missing command, non-executable command, wrong interpreter, runtime failure, empty result, and schema-invalid output.
2. Determine accurately **which shell** resolves a command and **which executable** is selected via `PATH`, aliases, functions, or wrappers.
3. Use `command -v`/`type` in POSIX/Bash, `Get-Command` in PowerShell, and `where.exe` on Windows within their exact scope.
4. Understand the typical meaning of exit codes `126` and `127` in POSIX-like shells while avoiding absolute assumptions.
5. Check exit status immediately after a command and separate stdout from stderr.
6. Prevent `set -e`, `|| true`, pipelines, or command substitution from masking errors.
7. Design **dependency guards**, timeouts, fail-fast behavior, or fallbacks where appropriate.
8. Inject failures using fake commands/stubs without harming system tools.
9. Write tests for Bash/POSIX shell, PowerShell, and CMD.
10. Build a CI-ready test matrix, pass/fail criteria, and checklists.

## 2. A command can fail at multiple stages

```text
Script wants to run "tool --option input"
            |
            v
[1] Shell/parser: syntax, quotes, variables, expansion
            |
            v
[2] Command resolution: alias/function/builtin/PATH
            |
            v
[3] Launch: execute permission, shebang, architecture, loader
            |
            v
[4] Execution: input processing, network, disk, subprocesses
            |
            v
[5] Completion: exit status, signal/exception, timeout
            |
            v
[6] Contract: stdout/stderr, schema, side effects, data
```

Each failure point demands its own check. For example, `command -v jq` can succeed, yet running `jq` still hits a JSON parsing error. A process can exit `0` after printing a "success" line while never creating the output file.

### 2.1. "Missing" must be defined precisely

In this lesson, "a missing tool" can mean:

- The command name is not found by the current shell.
- The tool exists on the machine yet is absent from the job's `PATH`.
- An alias or function shadows the executable.
- A wrapper or shim exists yet its target interpreter/package is missing.
- The executable exists during preflight yet is deleted before invocation.
- The file exists yet has the wrong OS/architecture or lacks a dynamic loader.
- An application invokes an executable under a different name than the one checked.

Do not lump all of these together as "package not installed".

### 2.2. "Returning an error" also takes many forms

- Command fails to launch and the shell reports an error.
- Command runs and returns nonzero per contract.
- Command terminates by signal, timeout, or OS cancellation.
- Command prints diagnostics to stderr yet returns exit code `0`.
- Command exits `0` yet outputs empty, misencoded, or schema-invalid data.
- A pipeline reports success because the last stage succeeded while an earlier stage failed.
- A PowerShell cmdlet emits a non-terminating error yet the script continues.

**A good test distinguishes the exact states the application must handle**, rather than merely scanning logs for the word "error".

## 3. Three questions before testing

| Question | Example | Meaning |
| --- | --- | --- |
| Which **command type** does the script need? | Native executable, POSIX builtin, shell function, PowerShell cmdlet | Lookup and mocking differ |
| What does the script consider **success**? | Exit `0` and a JSON object containing `items` | Must verify both status and data |
| If missing or failing, what is the **policy**? | Fail-fast, fallback, logged skip, bounded retry | Tests must verify expected consequences |

### 3.1. Examples of differing policies

If `jq` is absent in a release job, a step validating JSON structure must **fail with an explanation**; skipping validation risks shipping corrupt data. Meanwhile, if an optional preview-formatting tool is missing, the job might **skip preview** while still succeeding if business requirements allow.

### 3.2. Do not mechanically equate "nonzero = error" for every command

`grep` normally returns `0` on match, `1` on no match, and a higher code on errors. If a program runs `grep` to ask "does any line match?", code `1` is a normal domain outcome, not a system failure. Conversely, a command expected to generate a report returning `1` usually requires stopping the job.

## 4. Lookup: finding a command does not guarantee it runs cleanly

### 4.1. POSIX/Bash: `command -v`

```sh
if command -v awk >/dev/null 2>&1; then
    printf 'awk is resolvable\n'
else
    printf 'awk is not resolvable\n' >&2
fi
```

POSIX shells support `command -v` to query how a command resolves. It may return a builtin/function name or a path depending on the target. It does not guarantee the executable can launch, its dependencies are present, or required options are supported.

### 4.2. Bash: `type` and `type -a`

```bash
type awk
type -a python3
```

`type` identifies aliases, functions, shell builtins, and external executables. `type -a` is a useful Bash feature to inspect all lookup candidates; it is not mandatory across every POSIX `sh`.

### 4.3. PowerShell: `Get-Command`

```powershell
Get-Command python -All -ErrorAction SilentlyContinue
Get-Command Get-ChildItem -All
```

`Get-Command` discovers aliases, functions, cmdlets, scripts, and applications. If a native executable is required, distinguish `CommandType = Application` from an alias or function sharing the name:

```powershell
$tool = Get-Command -Name 'python' -CommandType Application -ErrorAction SilentlyContinue
if ($null -eq $tool) {
    Write-Error 'Native python executable not found'
}
```

`Get-Command` is still subject to command discovery rules, module autoloading, and PowerShell version; `CommandType Application` does not verify Python package/import dependencies.

### 4.4. CMD: `where.exe`

```bat
@echo off
where.exe python.exe >nul 2>nul
if errorlevel 1 (
    echo python.exe not found on lookup path 1>&2
) else (
    echo python.exe candidate found
)
```

`where.exe` locates executable files using Windows/`PATH`/`PATHEXT` rules, without checking CMD builtins or shell aliases. Finding a candidate does not guarantee the interpreter can execute.

### 4.5. Check resolved tools inside the **job's process**

A developer sees `jq` in an interactive terminal, while cron/CI runs a different shell with a minimal `PATH`. Thus, running `command -v` interactively proves nothing about the binary used by the job. Place diagnostics inside the runner/job environment itself, logging only non-sensitive values.

## 5. `PATH` and why "installed tools cannot be found"

`PATH` lists directories searched by the shell/launcher when invoking commands by bare name.

```sh
# Inspect how commands resolve only:
command -v git
command -v sed
```

Failures can arise from:

1. Executable is not installed in the actual runtime environment.
2. Executable exists, yet its directory is absent from `PATH`.
3. `PATH` was overwritten by a shell profile, script, service, or container entrypoint.
4. Executable name differs across OSes, such as `python3` vs. `python`.
5. An alias, function, or shim takes precedence over the expected binary.
6. Windows `PATHEXT`, executable suffixes, and path syntax differ from Unix.
7. Tool exists only on the host, absent inside the image/container.
8. One CI step installs a tool while another step/job runs on an isolated runner.

### 5.1. Test against the real `PATH`

A solid dependency check inspects the exact process environment that will invoke the command, after all setup/activation steps complete and **before any side effects occur**.

### 5.2. Never add the current directory to `PATH` to "fix" errors

A directory writable by untrusted users placed ahead in `PATH` allows unintended commands with the same name to execute. Use explicit executable paths, version pinning, and managed package sources.

### 5.3. Never alter system-wide `PATH` to create negative tests

To test a missing tool, use an isolated shell, container, or test harness with a custom `PATH` **scoped strictly to the test process** — never edit `/etc/profile`, Windows Machine `PATH`, or the registry. A failed test must never break other jobs' environments.

## 6. Exit status and error messages are not the same thing

In POSIX-like shells, commands return a numeric exit status; `0` conventionally denotes success, and nonzero follows the tool's contract. Stderr carries diagnostics, yet does not dictate exit status on its own.

```sh
sh -c 'printf "diagnostic only\n" >&2; exit 0'
printf 'exit=%s\n' "$?"
```

This command prints to stderr yet returns `0`. Conversely:

```sh
sh -c 'exit 7'
status=$?
printf 'exit=%s\n' "$status"
```

The second command prints no "error" text yet returns nonzero. **Never test failure solely by searching stderr text.**

### 6.1. `$?` reflects only the command that just finished

```sh
sh -c 'exit 7'
status=$?  # capture immediately
printf 'status=%s\n' "$status"
```

Inserting `echo`, `printf`, or another command before saving `$?` overwrites the status.

### 6.2. Common shell exit-code conventions

Many POSIX-like shells (such as Bash) use:

| Code | Common interpretation | What must not be assumed |
| --- | --- | --- |
| `0` | Command reports success | Does not guarantee schema-valid output |
| `1` | Generic error or domain outcome, depending on tool | Not every code 1 is a system failure |
| `2` | Used by several tools for invalid usage | Not universal across all apps |
| `126` | Command found yet could not be invoked | Not solely missing execute permission |
| `127` | Command not found or interpreter missing | An application itself can exit 127 |
| `128 + N` | Used by some shells for termination by signal `N` | Do not assume identical codes across all OSes/runtimes |
| `255` | Common failure value in SSH transport | Remote apps can also exit 255 |

`126`/`127` are important conventions when a shell fails to launch a command, yet **a runnable program can deliberately exit 126 or 127**. A number alone cannot distinguish a launch failure from an app-returned exit code.

### 6.3. Signal termination differs from command-returned status

If a process is killed or times out, the shell may report a code per its convention alongside stderr/signal metadata. Never collapse all nonzero codes into "missing tool". In automation, classify outcomes into lookup failure, launch failure, runtime failure, timeout, and output validation failure.

### 6.4. Do not confuse "tool present" with "valid option"

BSD `sed` can exist and run yet reject GNU `sed -i` syntax. A `grep` version might lack `-P`. Dependency guards should verify **needed features** or require pinned versions/implementations.

## 7. Separating "not found" from "cannot run"

Compare three cases:

| Scenario | Does the shell find the command? | What to test |
| --- | --- | --- |
| Name absent from lookup path | Typically no | Missing dependency and fail-fast diagnostics |
| File exists yet lacks permissions / wrong format | Path candidate may resolve | Launch failure, diagnostics, exit status |
| Wrapper runs yet inner interpreter/runtime missing | Wrapper resolves | Transitive dependency, interpreter path |

### 7.1. When a command is genuinely missing

```sh
# Sentinel name for testing, not a real tool:
if command -v __missing_tool_for_lesson_7f4a__ >/dev/null 2>&1; then
    printf 'sentinel unexpectedly exists; choose another name\n' >&2
else
    printf 'missing-command branch reached\n'
fi
```

Choosing an unlikely name **alone does not guarantee strict isolation**; tests should verify the name is absent before expecting the missing branch. Better yet, control the lookup environment directly in the test harness.

### 7.2. File exists yet execution is denied

Common causes: missing execute permission on Unix, incompatible CPU architecture, denied ACL on Windows, `noexec` filesystem mount, missing shebang interpreter, missing dynamic loader, or App Control/security-policy block.

**Never** run `chmod -x` on a system executable to test this. Create a dedicated fixture inside a temporary test directory, change permissions solely on that fixture, verify the child returns an error, and clean up via the test runner.

### 7.3. Missing shebang interpreter can look like a missing script file

For instance, `#!/missing/interpreter` in a script causes the OS to fail launching because the interpreter path does not exist. Operators see the script file on disk yet the shell reports "not found" or similar. Always inspect **shebang bytes, line endings (LF/CRLF), interpreter path, and permissions** before assuming the script isn't installed.

### 7.4. Shared libraries and DLLs

An executable can exist, have execute bits, and match the architecture yet fail when the dynamic linker cannot find a library. That is a **launch/runtime dependency failure**, not a command-lookup failure. Diagnose with appropriate tools and permissions; never run untrusted binaries with elevated privileges just to inspect `ldd` or logs.

### 7.5. Race condition between check and invoke

`command -v tool` succeeds at T1, yet at T2 the executable is removed or swapped. Preflight checks **help fail fast** rather than replacing status checks on the actual invocation. For sensitive jobs, keep paths/toolchains in properly controlled directories.

## 8. A dependency guard for POSIX shell

This pattern checks only whether the shell resolves the command name:

```sh
require_command() {
    if [ "$#" -ne 1 ]; then
        printf 'require_command: expected one name\n' >&2
        return 2
    fi
    if command -v "$1" >/dev/null 2>&1; then
        return 0
    fi
    printf 'Required command not found: %s\n' "$1" >&2
    return 127
}

if ! require_command awk; then
    printf 'Cannot continue: awk is required\n' >&2
    exit 1
fi
```

This makes sense when the command is a **mandatory dependency**. In tests, use a sentinel name to exercise the error branch and `if` to capture status without depending on `set -e`.

### 8.1. A function may match an alias or shell function, not just a binary

`command -v` succeeds for shell builtins and functions too. If an application requires **a specific external executable** and cannot accept a function, verify the resolved command type via target shell mechanisms and use managed binary paths. Never treat `command -v` as absolute proof of provenance.

### 8.2. Check features, not just names

If an app requires GNU `date -d` or `grep -P`, `command -v date` and `command -v grep` do not prove those options exist. Use a pinned **version/feature contract**, or a safe feature probe against dummy input verifying expected output and exit code.

### 8.3. Actionable error messages

```text
ERROR: required tool 'jq' is unavailable in this job environment.
Check runner image, PATH, or provision dependencies during managed setup.
No deployment action was started.
```

Never auto-install packages as admin during production script execution; dependency provisioning belongs to managed image/setup stages.

### 8.4. Run guards before side effects

If a report needs `jq` to validate JSON, catching its absence before uploading/deploying beats creating half-finished state and then hitting `jq: command not found`. Still verify the real invocation because failures can occur **after** the guard.

## 9. When to fail-fast, fall back, skip, or retry?

| Situation | Usually appropriate strategy | What to test |
| --- | --- | --- |
| Mandatory validator missing | Fail-fast | Zero publish/side effects |
| Preview-only formatter missing | Skip with explanation | Primary output still valid |
| Tool A missing, Tool B shares contract | Verified fallback | Output/schema identical |
| Transient network error | Bounded retry | No duplicated side effects |
| Syntax error / permission denied | Fail-fast, fix config | Never retry endlessly |
| Tool returns valid empty data | Accept per business rules | Empty not mistaken for crash |
| Runtime reports parse error | Fail with diagnostics | Never silently drop bad data |

### 9.1. Fallbacks must be semantically equivalent

`curl` and `wget` differ in flags, exit codes, and certificate handling. GNU and BSD `sed` differ on `-i`. `python3` and `python` can select different versions/dependencies. Never fall back merely based on alternate command names.

### 9.2. Retries cannot fix missing dependencies

Running `jq` ten times on a runner without `jq` accomplishes nothing. Launch, syntax, and permission errors require fixing the environment first. Retry only **transient** failure modes with bounded attempts and deadlines.

### 9.3. Retries can duplicate side effects

If a tool wrote remote data and then lost connection before returning status, retrying can re-execute the operation. For state-mutating operations, use idempotency keys, checkpoints, state queries, or transaction policies.

## 10. Testing real exit status without breaking system tools

Use dummy commands executed via `sh -c` children:

```sh
sh -c 'exit 0'
printf 'success exit=%s\n' "$?"

sh -c 'exit 9'
printf 'failure exit=%s\n' "$?"
```

No files are written or deleted. These test handling of known child statuses, though **they do not fully simulate** missing interpreters, signals, permission denials, or timeouts.

### 10.1. A command with separate stdout and stderr

```sh
sh -c 'printf "data\n"; printf "diagnostic\n" >&2; exit 7'
status=$?
printf 'exit=%s\n' "$status"
```

In the harness, capture stdout and stderr **separately** to test the contract. Merging streams with `2>&1` loses each line's origin, risking parsers reading diagnostics as data.

### 10.2. Never read status after another command

```sh
sh -c 'exit 7'
printf 'some log\n'
status=$?   # status of printf, not exit 7
```

This common bug causes tests to miss child failures.

### 10.3. Apps can intentionally return 126 or 127

```sh
sh -c 'exit 127'
status=$?
```

Here `127` was **intentionally returned by the child**, not a shell command-not-found error. Distinguishing root causes requires structured diagnostics or launcher-level classification rather than relying on numeric status alone.

## 11. Explicit assertions in POSIX shell

Pattern for testing a command expected to fail:

```sh
if sh -c 'exit 7'; then
    printf 'FAIL: expected nonzero exit\n' >&2
    exit 1
else
    status=$?
    if [ "$status" -eq 7 ]; then
        printf 'PASS: expected exit=7\n'
    else
        printf 'FAIL: expected 7, got %s\n' "$status" >&2
        exit 1
    fi
fi
```

Inside `else`, `$?` holds the status of the **condition command that just failed**. This pattern tests failure paths independently of `set -e`.

### 11.1. Testing "any error" vs. "the exact expected error"

Asserting only `status != 0` can pass due to a harness syntax error rather than an actually missing dependency. Stronger tests:

- Verify precondition: the tool name genuinely does not resolve in the test environment.
- Verify the designed diagnostic/error identifier for missing dependencies.
- Verify no bad output or publish happened.
- Verify the script did not retry or fall back in violation of contract.

### 11.2. Never rely strictly on English error strings

`command not found`, `No such file`, and `Permission denied` vary across shells, locales, OSes, and versions. For applications you control, emit stable **error identifiers** and assert those; for external programs, combine exit codes, side-effect checks, and diagnostic patterns verified on the target runtime.

### 11.3. An "expected failure" still makes the test PASS

The child intentionally exits `7`; the test harness **must exit 0** when behavior matches expectations, and nonzero if the child unexpectedly succeeds or fails differently. Never confuse **the system under test's exit code** with **the test suite's exit code**.

## 12. `set -e` does not replace failure-path assertions

Many shell scripts start with:

```sh
set -e
```

The intent is to abort when commands fail, yet behavior varies by context: `if`, `while`/`until`, `&&`/`||` lists, pipelines, subshells, functions, and command substitutions.

### 12.1. Testing expected failures with `if`

```sh
set -e
if sh -c 'exit 8'; then
    printf 'unexpected success\n' >&2
    exit 1
else
    status=$?
    printf 'expected failure, code=%s\n' "$status"
fi
```

A failing command inside an `if` condition normally does not trigger `set -e` termination under standard rules. This is safer than running a bare command and hoping the harness keeps running to assert.

### 12.2. `if ! tool` loses the original status

```sh
if ! sh -c 'exit 7'; then
    printf 'inverted status=%s\n' "$?"
fi
```

Inside the `then` body, `$?` is normally `0` because `!` inverted the result. To inspect the actual exit code, use `if tool; then ... else status=$?; ... fi` or capture status directly in a controlled context.

### 12.3. `|| true` can hide errors

```sh
# Anti-pattern if validation is mandatory:
# validator input.json || true
```

After `|| true`, the compound list reports success even when the validator failed. There are cases where ignoring an error is intentional, yet you must document **which error classes are ignored**, log diagnostics, and never ignore critical failures.

### 12.4. `set -e` and shell functions have subtleties

When a function is invoked as the condition of `if func; then ...`, `errexit` behavior **inside** the function differs from calling the function standalone. Do not treat a single `set -e` at the top of a script as catching all failures; propagate statuses explicitly for critical steps.

### 12.5. `set -u` does not catch unexported variables

`set -u` catches expanding unset variables in certain contexts. However, a shell variable set yet **unexported** still reads cleanly in the parent. Testing inheritance requires spawning an actual child process.

## 13. Pipelines: a middle stage fails, yet the pipeline reports success

```sh
sh -c 'exit 7' | cat
printf 'pipeline exit=%s\n' "$?"
```

In traditional POSIX shells, a pipeline's exit status defaults to the **last command's** status; `cat` returns `0` even though the first stage failed.

### 13.1. Bash `pipefail`

```bash
set -o pipefail
sh -c 'exit 7' | cat
status=$?
printf 'pipeline with pipefail=%s\n' "$status"
```

In Bash, `pipefail` sets pipeline status to the **rightmost failing command's** status, or `0` if none failed. It still does not identify which stage failed.

### 13.2. `pipefail` is not guaranteed across every POSIX `sh`

Shells vary in support and semantics. If a script requires Bash-specific `pipefail`, specify a Bash shebang/interpreter explicitly and test on supporting versions; never invoke it with `/bin/sh` just because the file ends in `.sh`.

### 13.3. Bash `PIPESTATUS` must be copied immediately

```bash
false | true
codes=("${PIPESTATUS[@]}")
printf 'left=%s right=%s\n' "${codes[0]}" "${codes[1]}"
```

`PIPESTATUS` holds the statuses of every command in the most recent pipeline. Copying the array must happen immediately before any other command overwrites it. This feature is Bash-specific and not portable to POSIX `sh` or PowerShell.

### 13.4. Pipelines hiding failures inside command substitution

```bash
# Do not look only at output and assume the pipeline succeeded:
# data=$(producer | parser)
```

Verify pipeline status, `pipefail` where supported, and output validation. `errexit` inside command substitution also depends on Bash POSIX mode, `inherit_errexit`, and shell version.

### 13.5. `grep` not matching is not necessarily a failure

```sh
printf '%s\n' alpha beta | grep -F gamma
status=$?
```

For `grep`, code `1` normally means no match. If that is a valid domain outcome, handle it in `if`/`case` rather than letting `set -e` turn it into an unexpected failure.

## 14. Stderr, stdout, and machine-readable data

### 14.1. Never mix diagnostics into JSON/CSV

```sh
# Conceptual pattern, where tool is an app you control:
# app --json > result.json 2> error.log
```

When saving output, manage target directories, permissions, filenames, and cleanup. Tests must verify **exit code + stdout schema + stderr contract**, not merely file existence.

### 14.2. Non-empty stderr does not always mean failure

A command can emit warnings and exit `0`. Some tools write progress to stderr. Failing purely on `[ -s error.log ]` is wrong whenever the contract permits warnings.

### 14.3. Nonzero exit with empty stderr is still failure

If a child crashes or exits nonzero silently without printing diagnostics, the harness must catch it via exit status. Never write tests that merely `grep -qi error error.log`.

### 14.4. ANSI colors, locales, and line wrapping

Error text may contain escape sequences, localized language, varying paths, and TTY wrapping. For automated parsing, rely on stable error identifiers/schemas or separate machine output instead of checking whether the terminal printed red text.

### 14.5. Encoding can also cause misleading errors

PowerShell native output, Windows console code pages, and UTF-8/UTF-16/BOM files can garble diagnostic characters. Never assume a command "was not found" just because a log parser decoded the error with the wrong encoding; inspect raw bytes where permitted and define a decoding contract.

## 15. Never lose error codes while logging

### 15.1. Bash/POSIX

```sh
if sh -c 'exit 11'; then
    printf 'step succeeded\n'
else
    status=$?
    printf 'step failed with status=%s\n' "$status" >&2
    exit "$status"
fi
```

If this is a critical step and policy requires propagating status, `exit "$status"` after logging ensures the caller receives nonzero. For multi-stage jobs, determine the final status from the business contract instead of masking the original error with logger success.

### 15.2. Avoid `exit 0` inside cleanup traps when the main step fails

```sh
# Anti-pattern:
# trap 'echo cleaning; exit 0' EXIT
```

A cleanup/trap can accidentally overwrite a failure status. When writing traps, preserve the primary status and handle cleanup errors intentionally; avoid unconditional `exit 0`.

### 15.3. Never use `echo ... | grep ...` as a diagnostic substitute for status

A program might print "success" and fail at a subsequent step. Tests must rely on exit codes, schemas, and side effects from the actual command rather than grepping log text from another process.

## 16. Designing fake commands/stubs for fault injection

A **stub** is a test-controlled fake tool returning configured exit codes, streams, and data for each scenario. The goal is testing wrapper logic without breaking real system utilities.

### 16.1. Stubbing with a shell function

```sh
fake_tool() {
    case "$1" in
        ok)
            printf 'id=42\n'
            return 0
            ;;
        fail)
            printf 'simulated failure\n' >&2
            return 9
            ;;
        empty)
            return 0
            ;;
        *)
            return 2
            ;;
    esac
}

if fake_tool fail; then
    printf 'FAIL: expected error\n' >&2
else
    status=$?
    [ "$status" -eq 9 ] || exit 1
    printf 'PASS: failure was handled\n'
fi
```

This is an **in-shell function**, great for testing branching logic yet incapable of simulating executable lookup, file permissions, or native process behavior.

### 16.2. Stubs cannot test everything

A shell function skips `execve`, dynamic loaders, executable arguments, and child process environments. For integration tests, place an executable/script stub inside a sandbox invoked through **the exact production launcher** and filesystem permissions.

### 16.3. Never name stubs identically to real tools on a machine-wide `PATH`

Never place fake `rm`/`git`/`sudo` files in shared folders, and never prepend untrusted workspaces to global `PATH`. Inject stubs only through test-specific launchers or private temporary directories managed with clean teardown.

### 16.4. Fault injection by stage

| Stub scenario | Output/status | What to observe |
| --- | --- | --- |
| Missing tool | Fails command resolution | Dependency guard fails fast |
| Startup failure | Fails to launch | Diagnostics differ from runtime failure |
| Exit 9, text on stderr | `9`, warning | Caller propagates nonzero |
| Exit 9, empty stderr | `9`, no text | Does not rely on grepping error text |
| Exit 0, empty output | `0`, empty | Empty-data policy |
| Exit 0, invalid schema | `0`, malformed | Data validation fails |
| Exit 0, warning on stderr | `0`, warning | Does not fail on stderr alone |
| Timeout | Exceeds deadline | Cleanup/cancel/reporting |
| Partial side effect then fail | Nonzero, partial output | Rollback/idempotency |
| Intentional exit 127 | `127` returned by app | Not misclassified as missing tool |

## 17. Executable fixtures in a private temporary directory

Integration tests need a real process capable of returning chosen exit codes. The Bash/POSIX-like snippet below uses `mktemp -d`, common on GNU/BSD, though **not a strict POSIX guarantee on every system**.

```sh
# Run only inside a test sandbox permitting fixture creation/deletion.
tmp=$(mktemp -d) || exit 1
case "$tmp" in
    ''|/|.) printf 'unsafe temporary path\n' >&2; exit 1 ;;
esac

cleanup_fixture() {
    # Delete only the exact file created by this test; no recursive deletion.
    [ ! -f "$tmp/mocktool" ] || rm -f "$tmp/mocktool"
    rmdir "$tmp" 2>/dev/null || :
}
trap 'cleanup_fixture' 0

printf '#!/bin/sh\nexit 23\n' > "$tmp/mocktool" || exit 1
chmod 700 "$tmp/mocktool" || exit 1

if "$tmp/mocktool"; then
    printf 'FAIL: unexpected success\n' >&2
    exit 1
else
    status=$?
    [ "$status" -eq 23 ] || exit 1
    printf 'PASS: stub returned 23\n'
fi
```

File creation, permission changes, and cleanup touch **only** the newly created `mktemp` directory. If your environment enforces custom temporary-directory policies, use the test framework's fixture API. Never copy a cleanup snippet to production without verifying ownership and path uniqueness.

### 17.1. Put stubs on the child's `PATH`, never machine-wide `PATH`

Building on the snippet after creating `mocktool`:

```sh
# Test illustration only; $tmp must come from a verified fixture:
# PATH="$tmp" /bin/sh -c 'mocktool'
```

`PATH="$tmp"` applies solely to the **child shell** without mutating persistent system `PATH`. Putting the executable inside a private directory tests status `23` handling across command lookup, assuming `/bin/sh` exists on the target platform.

### 17.2. Testing "not executable"

Create **another fixture** lacking execute permission on Unix to verify the command cannot run and the caller reports an error. Do not assert a single hardcoded status across all shells, filesystems, and policies: lookup may skip non-executable files, return permission denied, or behave differently.

### 17.3. When test cleanup fails

If extra files remain inside the fixture directory, `rmdir` fails; tests must not silently recursively wipe directories they are unsure they own. Use framework lifecycle/teardown, delete only created paths, and surface cleanup errors whenever they jeopardize subsequent test isolation.

### 17.4. Tests need teardown even when assertions fail

`trap ... 0` runs on normal shell exits. However, on hard kills, crashes, or forced job cancellation, cleanup may never execute. Runners need external sandbox workspace reclamation; never rely on `trap` as an absolute guarantee.

## 18. Separating unit tests, integration tests, and end-to-end tests

| Level | Objective | Example |
| --- | --- | --- |
| Unit test | Failure/status classification logic | Function stub returning 0, 7, 23 |
| Integration | Launcher and real external executable | Fixture on isolated `PATH`, permission test |
| Contract test | Real dependency's output/exit schema | Tool `--version`/flags, JSON parser on dummy input |
| End-to-end | Real job workflow on sandbox data | Missing dependency halts publish |
| Regression | Prevent historical bugs from returning | Missing tool on BusyBox runner |
| Security negative | Block untrusted fallbacks/paths | `PATH` with writable untrusted dir rejected |

### 18.1. Unit tests can miss launch errors

Shell function stubs spawn no processes, so they never test shebangs, executable permissions, ABI, missing loaders, or Windows DLL resolution. Catching those requires integration fixtures on the target platform.

### 18.2. Integration tests can miss business outcomes

A `mocktool` stub returning `23` proves the script captured status, not that the workflow rolled back file uploads, preserved release artifacts, or suppressed success notifications. End-to-end tests must verify **postconditions** inside the sandbox.

### 18.3. Never alter production services to "test missing dependencies"

Never uninstall `git` or `jq` on shared runners, mutate system `PATH`, or `chmod` system binaries. Use disposable containers, VMs, test runners, or process-scoped test environments.

### 18.4. Keep tests independent of developer machines

A unit test expecting `__missing_tool_for_lesson...` to be absent could collide unexpectedly. An integration test expecting `python` might depend on workstation `PATH`. Make preconditions explicit and fail/skip with clear reasons when the environment does not match.

## 19. Testing "no side effects" when dependencies are missing

A failing step might still create files, wipe old state, or upload partially. When policy requires **failing before any mutations**, verify side effects too.

### 19.1. Structure of a behavioral test

```text
GIVEN:
  - Job inside a clean sandbox
  - Mandatory validator simulated as missing
  - Separate destination/output workspace

WHEN:
  - Run wrapper/pipeline via the actual launcher

THEN:
  - Wrapper returns nonzero and a clear error identifier
  - No new artifacts published
  - No unauthorized network mutations
  - Logs contain no secrets
  - Cleanup touches only test-owned fixtures
```

### 19.2. Missing optional tools can still succeed

If a preview formatter is absent, the business contract may require returning `0`, logging `PREVIEW_SKIPPED`, and omitting the preview file. Tests must verify **primary output presence** and **valid preview absence** rather than turning every missing tool into a fatal failure.

### 19.3. Partial files: separate temp files from published output

If a transform writes a temporary file and then fails, tests should verify whether temp files are cleaned up or retained for debugging per policy. Crucially, the final output must never be published as "success" before validation finishes.

### 19.4. Do not rely on timestamps alone as proof

A file might predate the test or share mtime granularity; use unique sandboxes, hashes/schemas/contents, and before/after state snapshots. Never rely on `test -f output` if that file could be a stale artifact.

## 20. Validating output even when the process exits `0`

A command succeeding by exit code can still produce bad output that breaks downstream stages.

### 20.1. Is empty valid or missing data?

```sh
sh -c 'exit 0'
```

For a "check condition with no matches" command, empty output may be valid. For "emit required config", empty output is a business failure. **Define this up front** so tests are never arbitrary.

### 20.2. JSON parsers must validate schemas, not just syntax

Output `{}` is syntactically valid JSON yet lacks the required `items` field. Validation must check properties, types, ranges, and constraints rather than merely parsing JSON. When `jq` is required, test missing `jq`, parse errors, and JSON missing required fields.

### 20.3. STDERR must not contaminate machine output

```sh
sh -c 'printf "42\n"; printf "warning\n" >&2; exit 0'
```

If downstream reads stdout as a number, tests should treat stdout `42` as data and stderr warnings as diagnostics per policy. Merging streams before parsing causes parser failures even when the command succeeded.

### 20.4. Exit code does not replace data integrity

A download tool might report success per its contract while the file fails its expected checksum, or a converter might corrupt encoding. When high reliability is required, test checksums, lengths, schemas, and semantics per contract.

## 21. PowerShell: command discovery and cmdlet errors

In PowerShell, a command may be an alias, function, cmdlet, script, or native executable. Checking "whether a tool exists" must specify **which command type is expected**.

### 21.1. Checking a specific native executable

```powershell
$toolName = 'git'
$found = Get-Command -Name $toolName -CommandType Application -ErrorAction SilentlyContinue

if ($null -eq $found) {
    Write-Error "Required native executable '$toolName' not found"
    exit 2
}
```

This is a **presence check**; it does not prove `git` runs or matches the needed version. When selecting a trusted binary, verify `$found.Source`/path/version/provenance and directory permissions per policy.

### 21.2. Checking cmdlets and aliases vs. native tools

```powershell
Get-Command -Name ls -All -ErrorAction SilentlyContinue
Get-Command -Name Get-ChildItem -CommandType Cmdlet
```

`ls` may alias `Get-ChildItem`; never run `ls --color=auto` expecting GNU behavior. In cross-platform scripts, use full command names and pin platforms/dependencies.

### 21.3. Cmdlets have terminating and non-terminating errors

```powershell
try {
    Get-Item -LiteralPath './file-not-in-fixture' -ErrorAction Stop | Out-Null
    throw 'Expected failure did not occur'
}
catch [System.Management.Automation.ItemNotFoundException] {
    Write-Output 'PASS: missing item produced the expected exception type'
}
```

Actual exception types vary by cmdlet, provider, and version; pin the target runtime and fail on mismatched exception types. `-ErrorAction Stop` upgrades **non-terminating errors** to terminating ones so `catch` runs, without guaranteeing one uniform exception type everywhere. Never put a broad `catch` printing "PASS" regardless of cause.

### 21.4. Do not assume all stderr means cmdlet failure

PowerShell has multiple streams (success, error, warning, verbose, debug, information), unlike a native program's typical two output streams. Select appropriate stream/error handling in tests and distinguish object output from text.

## 22. PowerShell: native executable exit codes

PowerShell provides:

- `$LASTEXITCODE`: exit code of the latest native executable per applicable rules.
- `$?`: Boolean success indicator of the last command/pipeline under PowerShell semantics.
- `$ErrorActionPreference` and related preference variables: control how PowerShell handles errors.
- PowerShell 7+ features around native command error handling; these vary by version and settings.

### 22.1. Checking native exit status immediately after invocation

```powershell
# Illustration on a host with a trusted native executable:
& $env:ComSpec /D /C "exit /B 7"
$code = $LASTEXITCODE

if ($code -ne 7) {
    throw "FAIL: expected native exit=7, got $code"
}
Write-Output 'PASS: native process returned 7'
```

`ComSpec` is normally defined on Windows pointing to `cmd.exe`. This snippet is **Windows-only**, not for PowerShell on Linux/macOS; verify `$env:ComSpec`/executable trust first.

### 22.2. `$LASTEXITCODE` can be stale

Running a cmdlet after a native executable does not necessarily reset `$LASTEXITCODE` like a new native invocation. Never read `$LASTEXITCODE` long after the command under test, or assume it is populated in every PowerShell session.

### 22.3. `$?` does not replace numeric status

```powershell
# After native invocation, capture exit code immediately:
# & 'C:\Tools\report.exe' '--check'
# $code = $LASTEXITCODE
```

Use numeric status whenever the application contract defines distinct error codes. Boolean `$?` indicates only success/failure per PowerShell semantics and cannot distinguish codes `7`, `23`, and `127`.

### 22.4. Preferences vary by PowerShell version

In certain PowerShell 7.x versions/settings, `$PSNativeCommandUseErrorActionPreference` affects whether nonzero native exits raise errors; Windows PowerShell 5.1 behaves differently. Never write tests assuming a native exit `7` **always** throws a catchable exception; check runtime/preferences and capture `$LASTEXITCODE`.

## 23. PowerShell tests for command-not-found errors

### 23.1. Verify missing-tool preconditions explicitly

```powershell
$name = '__missing_tool_for_lesson_7f4a__'
$existing = Get-Command -Name $name -ErrorAction SilentlyContinue
if ($null -ne $existing) {
    throw "Test precondition failed: $name already exists"
}
Write-Output 'PASS: missing-tool precondition is satisfied'
```

Even a dummy sentinel name is not guaranteed unique forever; checking preconditions keeps tests from drawing false conclusions.

### 23.2. Use error classification instead of localized strings

Invoking a nonexistent command directly can raise `CommandNotFoundException`, whose full message varies by locale and host. In production code you control, prefer `Get-Command` with `-ErrorAction Stop`/proper exception handling and emit a stable application error ID.

### 23.3. Use Pester mocks when available

Pester supports mocking and expectations per version. When a project pins Pester, you can mock wrapper functions around external utilities to test error paths; however, **unit stubs do not replace integration tests** covering processes, `argv`, `PATH`, and native status.

### 23.4. Never import unreviewed modules just to test missing errors

PowerShell `Import-Module` executes module code. For "module missing" scenarios, use managed test module discovery/fixtures/paths; never download or import random modules from the Internet to create a test case.

## 24. Windows CMD: `where.exe`, `ERRORLEVEL`, and `exit /B`

CMD has builtins, external executables, and batch scripts with error mechanics distinct from Unix shells.

### 24.1. Checking for a missing Windows executable

```bat
@echo off
setlocal
where.exe __missing_tool_for_lesson_7f4a__.exe >nul 2>nul
if errorlevel 1 (
    echo PASS: lookup did not find the sentinel
) else (
    echo FAIL: sentinel unexpectedly exists 1>&2
    exit /B 1
)
exit /B 0
```

This checks the precondition for a dummy name. `where.exe` finds filesystem candidates; it does not prove an app can run or check batch builtins. No real executables need installing or deleting.

### 24.2. `if errorlevel N` means "at least N"

In CMD, `if errorlevel 1` is true whenever the last exit status is **greater than or equal to 1**, not strictly equal to 1. To test an exact code, save `%ERRORLEVEL%` immediately and compare properly.

### 24.3. Checking native child exit status

```bat
@echo off
setlocal
cmd.exe /D /C "exit /B 7"
set "child_code=%ERRORLEVEL%"

if not "%child_code%"=="7" (
    echo FAIL: expected exit 7, got %child_code% 1>&2
    exit /B 1
)
echo PASS: expected exit 7
exit /B 0
```

`/D` suppresses AutoRun registry commands in the child `cmd.exe`, and `/C` runs the command and exits. Using `exit /B` avoids closing an interactive calling session inside batch scripts; never test bare `exit` without `/B` in an active CMD terminal.

### 24.4. Percent expansion inside blocks

```bat
@echo off
set "child_code=old"
(
    set "child_code=new"
    echo %child_code%
)
```

`%child_code%` expands **when CMD parses the entire block**, printing `old`. That is expansion timing, not the child failing to return status. When using delayed expansion `!child_code!`, account for `!` risks in input data.

### 24.5. CMD command-not-found has no single POSIX-like exit code

CMD often returns `9009` when a command is missing, yet never treat `9009` as universal across every launcher, batch/PowerShell/Windows API, or environment. Observe error categories via verified lookups and app-level contracts instead of asserting one fixed numeric missing-command code everywhere.

### 24.6. `%ERRORLEVEL%` can be shadowed by an environment variable

In CMD, `ERRORLEVEL` reflects command status unless shadowed by an explicit environment variable of the same name under specific conditions. A test harness must never `set ERRORLEVEL=...` and expect `%ERRORLEVEL%` to keep reporting internal status. Test in a clean batch environment with `if errorlevel` as appropriate.

## 25. Failures caused by quoting, globbing, and argument passing

Not every "tool failed" report means the tool is broken. The shell might have passed **different arguments** than expected.

### 25.1. Quoting a path containing spaces

```sh
# Illustration:
# report_tool --input "$file_path"
```

Without quotes, `$file_path` undergoes word splitting/pathname expansion in POSIX shells, sending multiple operands and triggering usage errors. Verify `argv` boundaries in a safe test before concluding the tool lacks support for an option.

### 25.2. Filenames starting with `-`

A filename `-report.json` may be parsed as an option. Use `--` to end options when supported, or use a `./`-prefixed path per contract. Never test by deleting or modifying real files.

### 25.3. PowerShell native argument passing vs. cmdlet binding

PowerShell handles objects/strings and native argument serialization differently across versions; PowerShell 7.3+ improved native argument passing relative to Windows PowerShell 5.1. A command failing due to quoting/`argv` differences does not mean the binary is missing. Test arguments with spaces, quotes, Unicode, and empty strings on the target runtime.

### 25.4. CMD special characters

`&`, `|`, `<`, `>`, `%`, `!`, and parentheses carry syntax meaning in CMD. Interpolating data into `cmd /C ...` improperly causes syntax errors or injection. Avoid building shell command strings from untrusted input; use process APIs passing `argv` explicitly whenever possible.

### 25.5. Unmatched globbing

`tool *.json` in many POSIX shells passes literal `*.json` when nothing matches, whereas Bash `nullglob`/`failglob` or PowerShell/providers differ. Test unmatched paths separately from missing tools. A parser unable to find a file is not a missing-executable bug.

### 25.6. Separating parser failures from runtime failures

When a tool exits with an error, log redacted `argv` counts and command IDs rather than secret values. Tests should ensure proper quoting at the launcher before measuring runtime behavior. Never use `eval`/`Invoke-Expression` to "fix quoting" on untrusted input.

## 26. Timeouts, hangs, and killed processes differ from nonzero exits

A child failing to finish before a deadline is not the same as a child exiting with code `7`.

### 26.1. Define timeout contracts clearly

- Connection timeout: failed to reach dependency/remote endpoint.
- Execution deadline: program exceeded allowed runtime.
- Idle timeout: no progress/heartbeat within a window.
- Cancellation: caller requested termination.
- Forced termination: process killed after failing graceful stop.

### 26.2. Do not use `ConnectTimeout` to bound total runtime

For SSH, `ConnectTimeout` governs establishing the connection; it does not limit total remote command runtime. Job schedulers and test runners need overall execution deadlines and cancellation.

### 26.3. Prove the child actually stopped

Sending a signal or calling `Stop-Process` does not by itself prove the process and all descendants exited. In timeout tests, confirm completion/reaping/waiting per runtime, clean up resources, and verify no stray background work runs outside the sandbox.

### 26.4. Avoid infinite-hang tests

Never put an unbounded `sleep` into CI without a runner timeout. To stub a hang, use a short harness deadline with cleanup and assert no background processes linger afterward.

### 26.5. Timeout exit codes are not universal

GNU `timeout` uses conventions like `124` in typical cases, yet does not exist on every platform and varies with options. PowerShell `WaitForExit`/jobs and Windows `taskkill` follow different semantics. Never assume "every timeout is 124"; define expected status by your test harness.

## 27. Testing status propagation through wrappers and scripts

A shell wrapper might invoke an external tool yet accidentally return the exit status of its trailing log command.

### 27.1. Broken wrapper

```sh
# Illustrative anti-pattern:
# tool --check
# printf 'check finished\n'
# exit 0
```

`tool` may fail while the wrapper still exits `0`.

### 27.2. Wrapper with explicit status propagation

```sh
run_step() {
    if sh -c 'exit 13'; then
        printf 'step succeeded\n'
        return 0
    else
        status=$?
        printf 'step failed: %s\n' "$status" >&2
        return "$status"
    fi
}

if run_step; then
    printf 'FAIL: expected failure\n' >&2
    exit 1
else
    status=$?
    [ "$status" -eq 13 ] || exit 1
    printf 'PASS: wrapper preserved status=13\n'
fi
```

Here `sh -c 'exit 13'` acts as a controlled failure stub. The test proves **the wrapper** preserved numeric status, rather than checking logs alone.

### 27.3. When cleanup also fails

If the main step fails with `13` and cleanup fails with `5`, the script needs a policy: preserve the primary error, log the cleanup failure alongside it, or map to a distinct job error code. Never overwrite the main step's status with `printf`'s success.

### 27.4. Killed/signaled steps

If a wrapper receives no normal exit code because a child was killed or timed out, tests should classify that failure accordingly instead of returning `0` because cleanup or notification succeeded.

### 27.5. Different pipeline stages

For `producer | validator | publisher`, test failure at each stage: producer failure must block publishing; validator failure must block publishing; publisher failure must be reported and partial state handled. `pipefail` helps yet is insufficient if stages perform side effects concurrently.

## 28. Check shell syntax first, but do not stop there

In Bash:

```bash
# Example only on sandboxed, reviewed scripts:
# bash -n ./script.sh
```

`bash -n` checks **Bash syntax** without running script logic or proving external tools or flags exist. POSIX-like shells offer `sh -n`, yet extensions vary across shells. `shellcheck` (when installed and appropriate) catches many shell anti-patterns, yet static analysis cannot replace runtime negative tests.

### 28.1. Test under the actual target interpreter

A script using `[[ ... ]]`, Bash arrays, or process substitution can pass `bash -n` yet fail when CI runs `sh script.sh` because the shebang is ignored. Include **the real CI invocation command** in your test contract.

### 28.2. File encoding and shebang matter too

CRLF can leave `\r` on a Unix shebang interpreter path; a UTF-8 BOM before `#!` can stop the kernel from recognizing the interpreter. When a script exists yet reports "not found", inspect raw bytes, line endings, and interpreter paths before blaming missing packages.

### 28.3. Syntax checks do not guarantee option support

`bash -n` will not tell you GNU `date -d` fails on macOS or `sed -i` differs on BSD. Run integration tests against the exact utility implementations used in production.

## 29. Wrapper with a required dependency and explicit exit policy

This is an **illustrative template** for an app requiring a managed JSON validator.

```sh
#!/bin/sh

check_dependency() {
    if ! command -v jq >/dev/null 2>&1; then
        printf 'E_DEPENDENCY_MISSING: jq not found\n' >&2
        return 20
    fi
    return 0
}

validate_config() {
    if [ "$#" -ne 1 ]; then
        printf 'E_USAGE: expected input file\n' >&2
        return 21
    fi

    if ! check_dependency; then
        return 20
    fi

    # Illustrates app-managed data/files only:
    if jq -e 'type == "object" and has("name")' "$1" >/dev/null; then
        return 0
    else
        status=$?
        printf 'E_VALIDATION_FAILED: jq status=%s\n' "$status" >&2
        return 22
    fi
}

# Integration tests/launchers invoke validate_config on appropriate fixtures.
```

### 29.1. Why doesn't the wrapper auto-install `jq`?

Applications often lack package-management privileges; runtime installs mutate images/dependencies, require network access, and cause drift. When a mandatory dependency is absent, emit a **stable error identifier** and setup guidance.

### 29.2. Do not test `command -v jq` alone

If `jq` is present yet lacks a feature or cannot read the input, `E_VALIDATION_FAILED` must also be tested. Real contracts may distinguish syntax errors, schema violations, and I/O failures as needed.

### 29.3. Do not treat this wrapper as production-ready for all filenames/OSes

`jq` has its own CLI grammar and option rules; filenames starting with `-` need explicit paths; inputs might be symlinks, huge files, unreadable, or modified mid-flight. The example illustrates **test seams**, not an all-edge-case security library.

### 29.4. Key test cases for the wrapper

| Test case | Given | Then |
| --- | --- | --- |
| Dependency absent | `jq` unresolvable in child launcher | `E_DEPENDENCY_MISSING`, code 20 |
| Tool fails | Fake `jq` exits 7 | `E_VALIDATION_FAILED`, code 22 |
| Schema invalid | JSON missing `name` | `E_VALIDATION_FAILED` |
| Invalid JSON input | Parser reports syntax error | Failure with diagnostic |
| Valid input | JSON object with `name` | Success, no error identifier |
| Missing input arg | No file passed | `E_USAGE`, code 21 |
| Tool exits 0 with wrong semantics | Stub `jq` exits 0 regardless of file | Contract test exposes insufficient fixture check |

## 30. Test matrix across platforms and environments

| Environment | Scenarios to test |
| --- | --- |
| Ubuntu + GNU utilities + Bash | Missing dependency, exit 126/127, `pipefail`, permissions |
| Debian `dash` shell | POSIX `sh` grammar, no Bash-only flags |
| Alpine/BusyBox | Missing utility options, unbuilt applets |
| macOS/BSD utilities | GNU option differences (`-i`/`-d`/`-printf`) |
| Windows PowerShell 5.1 | Native vs. cmdlet errors, `$LASTEXITCODE` |
| PowerShell 7.x on Windows/Linux | Native `argv`/error preferences and cross-platform lookup |
| Windows CMD | `where.exe`, `ERRORLEVEL`, block expansion |
| Minimal container image | Missing shell, tool, or dynamic loader |
| Non-interactive CI runner | `PATH`, `HOME`, user account, TTY, command output |
| Remote SSH/service | Tool missing on **target machine**, not local machine |

### 30.1. Scope the matrix to actually supported platforms

You do not need every row if the product targets only a pinned Linux image. However, if a script claims macOS and Windows support, include smoke/integration tests on those exact shells and binary implementations.

### 30.2. Test clean environments

Interactive shells carry aliases, cached paths, and profiles. Clean runners uncover hidden dependencies; yet overly stripped environments can drop OS-required variables. Never run `env -i` on Windows or production services and wonder why the runtime breaks irrelevantly.

### 30.3. Test missing dependencies via controlled **negative paths**

In a disposable container, omit `jq` from the image to verify guards; in integration harnesses, inject private tool paths or wrappers. Never uninstall `jq` from a shared runner.

### 30.4. Test "right name, wrong executable"

When multiple versions or shims exist, verify command resolution hits the expected path/source. In sensitive environments, an untrusted executable on `PATH` is a security issue; inject fixtures strictly into private child test scopes, never global environments.

### 30.5. Test exit codes and system signals

Shells and OSes represent process termination differently. If an app's API must separate timeouts, kills, and child exits, emit explicit **error categories** from the launcher/test harness instead of forcing every platform into one numeric table.

## 31. CI: testing negative paths while keeping pipeline status accurate

### 31.1. A test expecting command failure must report PASS when it fails as expected

Running `missing_tool` directly as a CI step turns the step red as expected yet fails the whole suite. Build an **assertion harness** that catches the expected nonzero status, checks against expectations, and exits `0` on PASS.

### 31.2. Never use `continue-on-error` to mask all failures

CI platforms allow steps to fail gracefully, yet using that broadly lets real test bugs pass unnoticed. Use explicit test harnesses separating *expected nonzero from child* from *unexpected test harness failure*.

### 31.3. The final command's exit code can hide test failures

```sh
# Anti-pattern:
# ./tests.sh
# echo "tests finished"
```

Without fail-fast options or if a job wrapper returns `echo`'s status, CI reports green despite `tests.sh` failing. Capture and propagate the real status.

### 31.4. Pipeline logs are not test verdicts

A log showing `FAIL` inside a green job may stem from a masked status; a log showing `Error` in a passing test can simply be a negative testcase expecting an error. Job status must come from **assertions**, not grepping log text alone.

### 31.5. Separate CI steps run in separate processes

Setting `PATH` or exporting a stub path in one step often does not carry into the next step. Pass test config via the platform's job/step env mechanism or keep setup and assertions in the same controlled process/job context.

### 31.6. Never run untrusted code alongside publish secrets

Negative tests may execute fake tools or unreviewed pull-request code. Isolate them on low-privilege runners lacking production secrets and restricted from network/filesystem mutations; keep publish/deploy in a separate trusted stage.

## 32. Diagnose by error category instead of guessing from one line

A helpful application log classification model:

```text
E_DEPENDENCY_MISSING  -> required tool not found
E_DEPENDENCY_INVALID  -> tool present yet wrong version/feature
E_LAUNCH_FAILED       -> executable failed to launch
E_TIMEOUT             -> child failed to finish before deadline
E_CHILD_FAILED        -> child ran and returned nonzero
E_OUTPUT_INVALID      -> child emitted schema-invalid output
E_OUTPUT_EMPTY        -> no data emitted, where disallowed
E_PERMISSION          -> access denied
E_CANCELLED           -> job intentionally canceled
E_CLEANUP_FAILED      -> temporary resources not cleaned properly
```

These are **sample app-defined labels**, not standard POSIX/PowerShell/CMD error codes. Real failures can cross multiple layers: for instance, a wrapper script resolves yet its shebang interpreter is absent.

### 32.1. Tie error categories to direct observations

`E_DEPENDENCY_MISSING` is accurate only when the launcher or guard confirms lookup failed in the target environment — not merely from exit `127`, which an app can return itself.

### 32.2. Log actionable information

Include a stable error code, non-sensitive dependency name, OS/runtime/version, job/step name, exit code, and remediation hint. Never dump `env`, secret arguments, tokens, or full internal filesystem paths.

### 32.3. Categories guide retry decisions

`E_TIMEOUT` may be retried when operations are idempotent and policy allows; `E_DEPENDENCY_MISSING` requires fixing setup. `E_OUTPUT_INVALID` can indicate bad data or version mismatch and must not retry endlessly.

## 33. Eight-step diagnostic playbook

**Step 1 — Identify the failing process:** OS, shell, job user, launcher, container/SSH/service context, timestamp, and exact command. Never assume a developer terminal mirrors CI.

**Step 2 — Identify the failure layer:** shell syntax, lookup, launch/permission, runtime exit, timeout, output validation, or side effects. Record concrete evidence.

**Step 3 — Check lookup inside the target environment:** `command -v`/`type`, `Get-Command`, or `where.exe` per shell, distinguishing aliases/functions/native binaries.

**Step 4 — Inspect the actual executable:** path, architecture, mode/ACLs, shebang interpreter, runtime/version, shared libraries, and `PATH` precedence. Never run untrusted tools elevated just to inspect them.

**Step 5 — Run a harmless test:** dummy command or isolated fixture with known exit/output; never uninstall/`chmod` system binaries or alter global `PATH`.

**Step 6 — Capture exit codes and streams immediately:** `$?`/`PIPESTATUS`/`$LASTEXITCODE`/`ERRORLEVEL` per shell; separate stdout/stderr and validate output schema.

**Step 7 — Verify postconditions:** no bad artifacts published, no lingering children, no secret leaks, and test-owned resources cleaned up.

**Step 8 — Fix the root layer and add a regression test:** update dependency/image, path/permissions, parser/`argv`, error handling, or job config where evidenced; re-run both success and failure paths.

## 34. Troubleshooting table for common failures

| Observation | Likely cause | Priority check / fix |
| --- | --- | --- |
| `command not found` | Missing from `PATH` / tool uninstalled | Check resolution inside job context |
| `command -v` succeeds yet run fails | Permissions, loader, options, race | Test launch and status separately |
| `Permission denied` | Mode/ACL/`noexec`/identity | Check fixture/target permissions |
| Script exists yet reports not found | Shebang interpreter/CRLF/BOM | Inspect raw bytes/interpreter path |
| `Exec format error` | Wrong architecture/binary format | Verify OS/ABI compatibility |
| `jq` exists yet `-e` fails | Bad JSON / schema mismatch | Contract tests with fixtures |
| `grep` exits 1 | Valid no-match | Handle per business logic |
| Pipeline exits 0 despite stage fail | Last stage status | Bash `pipefail`/`PIPESTATUS` |
| `set -e` ignores error | Command inside conditional context | Explicit status checks |
| `if ! tool` yields `$?` = 0 | Inversion overwrote status | Use `else status=$?` pattern |
| Script prints FAIL yet CI is green | Wrapper log/`exit 0` masked error | Propagate harness exit code |
| Non-empty stderr, exit 0 | Valid warning/progress | Test stream contract |
| Nonzero exit, empty stderr | Silent child failure | Test status directly |
| PowerShell native nonzero skips `catch` | Version/preference settings | Check `$LASTEXITCODE` |
| PowerShell cmdlet logs red then continues | Non-terminating error | `-ErrorAction Stop` when required |
| CMD errors yet `%ERRORLEVEL%` is wrong | Expansion timing / shadowing | Capture outside blocks immediately |
| CMD missing tool returns 9009 | CMD launcher convention | Do not assume POSIX code 127 |
| Missing in CI yet present locally | Different runner image/`PATH` | Test in actual job context |
| Host has tool, Docker image lacks it | Tool not installed in image | Pin image / provision tool |
| Timed-out job leaves child running | Incomplete cleanup/cancellation | Process lifecycle test |
| Retry creates duplicate reports | Non-idempotent side effects | Keys/checkpoints/transactions |
| Missing-tool test suddenly passes falsely | Sentinel name exists or stub leaked | Verify preconditions/teardown |
| Fake stub breaks real commands | Unscoped `PATH` injection | Private child scope, never global |
| Tool returns success yet bad data | Schema/encoding/semantic error | Validate output + postconditions |

## 35. Twelve test cases with conclusions

### 35.1. Case 1 — `jq` missing on a new runner

**Context:** A Bash script uses `jq` to validate a file before publishing. Laptops have `jq`; the minimal runner does not.

**Given:** Test runner has no `jq` on command lookup; artifact folder is empty.

**When:** Wrapper runs preflight dependency guard.

**Then:** Wrapper returns a stable missing-dependency exit code, logs setup guidance, and **does not publish**; CI test harness PASSES upon observing this. Never auto-install `jq` as admin at runtime.

### 35.2. Case 2 — `jq` exists yet option is unsupported

**Context:** `command -v jq` passes, yet a different version/runtime rejects a flag.

**Classification:** Feature/version mismatch, not missing binary.

**Testing:** Use dummy input and a feature contract verifying exit status and testable diagnostics. If mandatory, fail fast instead of skipping validation.

### 35.3. Case 3 — Script exists yet fails to launch

**Context:** `run-report` has execute bits and sits on `PATH`; job reports interpreter not found.

**Possibilities:** Shebang points to a missing interpreter; CRLF leaves `\r` in the path; or architecture/loader mismatch.

**Testing:** Inspect shebang bytes and interpreter path in the sandbox under allowed permissions. Never conclude "script not installed" while the file exists; never alter system binary permissions to test.

### 35.4. Case 4 — `command -v` passes yet running gets "Permission denied"

**Context:** A candidate binary exists yet lacks execute permission in the job environment.

**Testing:** Create a non-executable fixture in a private temp directory, invoke via the exact launcher, and verify **launch failure** with zero published output. Must be handled distinctly from a tool that launched and returned app exit `7`.

### 35.5. Case 5 — `grep` finds no match

**Context:** Script checks for `ENABLED` in a config file.

**Observation:** `grep -F ENABLED` returns `1`.

**Conclusion:** This can represent Boolean "no match", not a system error. Tests should distinguish `0` (match), `1` (no match), and file-read/parser errors per contract.

### 35.6. Case 6 — Pipeline passes while producer fails

**Context:** Script runs `producer | parser`; producer exits nonzero while parser exits `0` on empty input.

**Testing:** Capture each stage via Bash `PIPESTATUS` or separate tracking; assert no "success" artifact is created. Relying on default pipeline status causes a false PASS.

### 35.7. Case 7 — `set -e` silently ignores an error inside a function

**Context:** A checking function runs inside `if helper; then...`; an inner command fails yet the function finishes with a succeeding command.

**Testing:** Inject an inner failure via stub and check whether the function propagates failure in both **direct invocation** and **conditional invocation**. Fix with explicit return/status handling rather than adding `set -e` again.

### 35.8. Case 8 — PowerShell cmdlet error does not halt the job

**Context:** `Get-Item` reports file not found, yet the script continues and exits green.

**Testing:** Run mandatory cmdlets with `-ErrorAction Stop`, catch the exact error category, and fail the test on unexpected success. Never write a catch-all `catch { 'PASS' }` that hides harness errors.

### 35.9. Case 9 — PowerShell native exit code misread

**Context:** A native executable exits `9`. The script runs another native command before reading `$LASTEXITCODE`.

**Testing:** Capture status **immediately** after the target command, assert the expected code, and store it in a dedicated variable; use `$?` only for Boolean semantics where appropriate.

### 35.10. Case 10 — CMD misuses `if errorlevel 1`

**Context:** Someone assumes `if errorlevel 1` means "exactly 1"; a native command returning `7` still triggers the branch.

**Testing:** Run child `cmd /D /C "exit /B 7"` in a batch sandbox; separate threshold checks from exact-code checks. Also avoid reading `%ERRORLEVEL%` in the same block where early expansion occurs.

### 35.11. Case 11 — Timeout leaves child running

**Context:** A CI job cancels at deadline yet a child/subprocess keeps writing temporary files.

**Testing:** On a disposable runner with a controlled deadline, verify cancellation, process exit/wait, cleanup, and zero publishing. Never assert only "client saw timeout code", as children/descendants can still mutate state.

### 35.12. Case 12 — Test stub pollutes the entire runner

**Context:** A test prepends a fake `git` folder to user-level `PATH` and forgets to restore it, causing subsequent jobs to invoke the fake binary.

**Mistake:** Test injection was not scoped.

**Fix:** Use child process environments or private fixture directories with recorded ownership/teardown. Never create stubs matching system utility names in shared directories or global `PATH`.

## 36. Exercises with answers

The following exercises are primarily **scenario analyses** and do not ask you to break machines, uninstall packages, edit system `PATH`, or run dangerous commands. Syntax examples should run only against non-sensitive variables and test fixtures.

### Exercise A — Does `command -v` passing prove the command works?

**Answer:** No. It checks only shell command resolution, not execution, features, or output.

### Exercise B — Command missing yet exit code is 0?

**Answer:** If a wrapper uses `missing_tool || true` or catches the error and exits `0`, the job can exit `0` despite lookup failure. Test status propagation and side effects.

### Exercise C — When does a POSIX shell typically return 127?

**Answer:** Conventionally when the shell cannot find a command, though an application can also explicitly `exit 127`. Never infer the cause from the number alone.

### Exercise D — When does a POSIX shell typically return 126?

**Answer:** Conventionally when a command is found yet cannot be invoked; not solely missing execute permissions.

### Exercise E — Is `grep` exiting 1 always a system error?

**Answer:** No. It normally indicates no match, which can be a valid domain outcome depending on the workflow.

### Exercise F — `date` exists yet `date -d` fails on macOS

**Answer:** That is likely a GNU/BSD option incompatibility, not a missing tool. Test features/versions against the actual implementation.

### Exercise G — Tool resides in a directory outside `PATH`

**Answer:** `command -v tool` fails in the job shell; the tool is not necessarily uninstalled. Inspect `PATH`/launchers and managed binary paths.

### Exercise H — Alias shadows an executable

**Answer:** `command -v` can resolve to aliases/functions. When a native executable is required, check command type and provenance per shell/OS.

### Exercise I — Script file exists yet interpreter is absent

**Answer:** Launch failure from the shebang interpreter; check path, CRLF/BOM, permissions, and runtime image instead of blindly deleting/reinstalling the script.

### Exercise J — Shell command writes to stderr yet exits 0

```sh
sh -c 'printf "warning\n" >&2; exit 0'
```

**Answer:** By status the child succeeded; stderr may hold warnings. Tests must follow the contract instead of failing on any stderr output.

### Exercise K — Child exits 9 without printing anything

**Answer:** Nonzero status must still be caught. Never rely on grepping for "error" in output.

### Exercise L — `$?` after `printf`

```sh
sh -c 'exit 9'
printf 'done\n'
status=$?
```

**Answer:** `status` reflects `printf`, not the child. Capture immediately after the target command.

### Exercise M — Test expects child failure without `set -e` aborting

**Answer:** Use `if command; then ... else status=$?; ... fi` or an equivalent harness rather than running a bare command under `errexit` and expecting assertions to still execute.

### Exercise N — `if ! tool` and status in `then`

**Answer:** `$?` there is the **inverted** status, typically `0` when `tool` failed. To keep the original code, use `else status=$?` with `if tool`.

### Exercise O — `|| true` after a mandatory validator

**Answer:** It masks errors and turns failing jobs green. Remove unconditional ignoring; classify allowed statuses and fail on others.

### Exercise P — `false | true` in POSIX shell

**Answer:** The pipeline can return `0` from the last command; tests must check the status of the stage that matters.

### Exercise Q — Does Bash `pipefail` cover all output validation?

**Answer:** No. It surfaces nonzero stage statuses, yet does not validate JSON/schemas or side effects.

### Exercise R — Bash `PIPESTATUS` read after a log command

**Answer:** The log command overwrites `PIPESTATUS`; copy the array immediately after the pipeline.

### Exercise S — Does `set -u` catch missing external tools?

**Answer:** No. `nounset` applies to shell variable expansion, not external command lookup.

### Exercise T — Does a stub function test execute permissions?

**Answer:** No. Functions run inside the shell without executable file loading. Use an integration fixture to test launch mechanics.

### Exercise U — What do private-directory fixtures solve?

**Answer:** They allow testing custom executables/paths without polluting system tools or global `PATH`; ensure directories are uniquely created with proper permissions and scoped cleanup.

### Exercise V — Stdout output with exit 0 yet invalid JSON

**Answer:** That is an output-contract failure when JSON/schema is required. Tests must parse and validate data, not check exit status alone.

### Exercise W — Can network errors be retried endlessly?

**Answer:** No. Retries must be bounded and governed by idempotency/timeout policies; missing dependencies and permission errors rarely benefit from retries.

### Exercise X — Tool creates a partial file and then fails

**Answer:** Tests must verify bad output is not published, temporary artifacts follow cleanup policy, and rollback/idempotency works if required.

### Exercise Y — Bash wrapper returns the trailing `echo`'s status

**Answer:** That is a propagation bug: a succeeding final command masks an earlier failure. Capture status immediately and return/exit per contract.

### Exercise Z — Child intentionally exits 127

**Answer:** Do not assume missing executable. This is an app-returned 127; add launcher diagnostics to classify accurately.

### Exercise AA — Does `Get-Command ls` in PowerShell prove GNU `ls` exists?

**Answer:** No; `ls` is commonly an alias for `Get-ChildItem`. Verify command type and required native executable.

### Exercise AB — Is `Get-Command python -CommandType Application` enough?

**Answer:** It checks only a native executable candidate; it does not prove Python starts, imports modules, or matches version/architecture.

### Exercise AC — PowerShell cmdlet errors yet the script continues

**Answer:** Likely a non-terminating error. For mandatory steps, use `-ErrorAction Stop` and catch the exact error category, or validate results explicitly.

### Exercise AD — Are PowerShell `$?` and `$LASTEXITCODE` identical?

**Answer:** No. `$?` is a Boolean success flag under PowerShell semantics; `$LASTEXITCODE` is the numeric native exit status.

### Exercise AE — `$LASTEXITCODE` after another native command

**Answer:** It may reflect the most recent native command rather than the one under test. Capture it immediately after the target invocation.

### Exercise AF — Do native nonzero exits always throw catchable exceptions in PowerShell?

**Answer:** No. Behavior depends on edition, version, and preference settings; test on the target runtime and inspect explicit native status when needed.

### Exercise AG — Does CMD `if errorlevel 1` mean exactly code 1?

**Answer:** No; it means status `>= 1`. To match an exact code, capture and compare according to batch expansion rules.

### Exercise AH — Does a CMD missing tool always exit 127?

**Answer:** No; CMD uses different conventions such as `9009` in many cases. Never copy Bash exit-code logic straight into CMD.

### Exercise AI — CMD printing `%ERRORLEVEL%` inside a block after a command

**Answer:** Percent expansion can occur before commands run; account for evaluation timing, delayed expansion, or alternative batch structure.

### Exercise AJ — Testing missing commands by uninstalling `git` on a shared runner

**Answer:** Unsafe. Use disposable runners or process-scoped `PATH`/private stubs; never break dependencies for other workloads.

### Exercise AK — Is a shell syntax check enough to prove `jq` works?

**Answer:** No. `bash -n` does not invoke external tools or validate runtime options/JSON schemas.

### Exercise AL — Missing-validator test still creates a published artifact

**Answer:** Fail: negative-path contracts must block side effects when a mandatory validator is absent.

### Exercise AM — Is GNU `timeout`'s code `124` universal?

**Answer:** No. It is a tool/flag convention, not universal across OSes, PowerShell, or test runners. Use error categories and harness contracts.

### Exercise AN — Why re-test the success path after fixing error handling?

**Answer:** A wrapper can become overly "fail-closed", rejecting valid dependencies or outputs. Regressions must cover both success and negative cases.

## 37. Self-check questions

1. **Does finding a tool mean it can run?** No; permissions, interpreter, loader, and runtime still apply.
2. **Does running mean returning the right result?** No; exit status and output contract still apply.
3. **What is a negative-path test?** Checking behavior when dependencies are missing, commands fail, or output is invalid.
4. **Are missing executables and missing packages identical?** No; `PATH` or launcher may simply differ.
5. **What does `command -v` check?** Command resolution in the current shell.
6. **Can `command -v` return a function or builtin name?** Yes.
7. **What does Bash `type -a` help inspect?** Multiple candidates along command lookup.
8. **Which command types can PowerShell `Get-Command` find?** Aliases, functions, cmdlets, scripts, applications, and other supported types.
9. **Does CMD's `where.exe` find all builtins?** No; it primarily searches filesystem candidates per Windows rules.
10. **Is CI `PATH` guaranteed to match a developer's terminal?** No.
11. **Is an `ls` alias in PowerShell guaranteed to be GNU `ls`?** No.
12. **What does exit code `0` normally signify?** Command reported success per its contract.
13. **Does exit `0` guarantee a valid JSON schema?** No.
14. **What does code `126` typically indicate?** Command found yet unable to invoke in many POSIX-like shells.
15. **What does code `127` typically indicate?** Command not found in shell conventions, though not exclusively.
16. **Can a program intentionally return 127 itself?** Yes.
17. **What does `grep` exit `1` normally mean?** No match found, which may be valid.
18. **Does non-empty stderr with status 0 always mean failure?** No; it may be warnings.
19. **Must nonzero status with empty stderr still be handled?** Yes.
20. **What does `$?` hold in POSIX shells?** Exit status of the latest command/pipeline per shell rules.
21. **Why save `$?` immediately?** Subsequent commands overwrite it.
22. **Does `if ! tool` keep the original status in `then`?** No; status is inverted.
23. **Is `set -e` a complete exception handler?** No.
24. **Does `set -u` check for missing executables?** No.
25. **Can `|| true` create a false success?** Yes.
26. **Which status does a normal POSIX pipeline report?** Usually the last command's status.
27. **What does Bash `pipefail` change?** How aggregate pipeline exit is computed when a stage returns nonzero.
28. **Is `pipefail` a universal POSIX `sh` option?** No.
29. **What is Bash `PIPESTATUS`?** Array of statuses from every command in the latest pipeline.
30. **When must `PIPESTATUS` be captured?** Immediately after the pipeline.
31. **Do stub functions test executable permissions?** No.
32. **Do executable integration fixtures test launch behavior?** Yes, when run through the right launcher/platform.
33. **Why do fixtures need private temporary directories?** Avoid collisions, global `PATH` pollution, and out-of-scope cleanup.
34. **Should you `chmod` system binaries to test permission denied?** No.
35. **Which exit code should an expected-failure test return when behavior matches expectations?** Typically `0` from the test harness.
36. **Why avoid asserting only `nonzero`?** It can pass for the wrong reason, such as a harness syntax error.
37. **Is status 0 with empty output always a failure?** Depends on the business contract.
38. **Should stdout and stderr be merged and parsed together as JSON?** No, unless diagnostics belong to the JSON contract.
39. **Which paths must be re-tested after fixing a wrapper?** Both success and negative paths.
40. **What is PowerShell `$LASTEXITCODE` used for?** Numeric exit code of native executables per PowerShell rules.
41. **Are PowerShell `$?` and `$LASTEXITCODE` equivalent?** No.
42. **Can non-terminating errors in PowerShell let a script continue?** Yes.
43. **What does `-ErrorAction Stop` do?** Converts many non-terminating errors into terminating ones for handling.
44. **Do all native nonzero exits become exceptions in every PowerShell version?** No.
45. **Does CMD `if errorlevel 1` check strictly for code 1?** No, typically `>= 1`.
46. **Does CMD use POSIX exit 127 for every command-not-found?** No.
47. **Why can `%ERRORLEVEL%` inside a CMD block be wrong?** Percent expansion happens before inner commands run.
48. **Should real tools be removed from a CI runner to test missing dependencies?** No; use disposable runners or isolated fixtures.
49. **Does `bash -n` check whether `jq` exists?** No.
50. **Do timeouts always return code 124?** No; depends on harness/tool/platform.
51. **Why is retrying a missing tool usually pointless?** The dependency remains absent; the error is not transient.
52. **What side effect can retries cause?** Repeating partially completed operations.
53. **What should happen if a mandatory validator is missing?** Fail-fast, publish no output.
54. **Is one numeric exit code enough to distinguish lookup, launch, runtime, and timeout?** Not always.
55. **What makes a negative-path test trustworthy?** Verifying preconditions, status/error categories, streams, cleanup, side effects, and postconditions on the target runtime.

## 38. Checklist for testing missing or failing tools

### 38.1. Define the test contract

- [ ] Listed required commands/dependencies of the workflow?
- [ ] Distinguished mandatory tools from optional/preview tools?
- [ ] Identified actual target shell, OS, runtime, and CI runner?
- [ ] Identified whether each command is a builtin, function, alias, cmdlet, or native executable?
- [ ] Defined success by exit status **and** data/postconditions?
- [ ] Specified whether empty output is valid or invalid per business rules?
- [ ] Defined which errors should fail-fast, skip, fall back, or retry?
- [ ] Defined timeout/deadline and cancellation policies?
- [ ] Separated tool errors from test-harness errors?
- [ ] Designed stable error identifiers where the app is under your control?
- [ ] Defined output, stderr, and diagnostic schemas?
- [ ] Named exact paths/artifacts forbidden from creation upon failure?

### 38.2. Command discovery and launch

- [ ] Verified resolution inside the actual job shell/process?
- [ ] Used `command -v` and `type` properly for POSIX/Bash?
- [ ] Avoided treating `command -v` as a full runtime feature/permission check?
- [ ] Distinguished applications from aliases/functions/cmdlets in PowerShell?
- [ ] Accounted for `where.exe` not finding CMD builtins?
- [ ] Checked executable path, architecture, and version from managed sources?
- [ ] Checked `PATH` and precedence exclude untrusted directories?
- [ ] Handled tools present on the host yet absent inside containers/runners?
- [ ] Tested missing executables as a dedicated test case?
- [ ] Tested existing-yet-unlaunchable files as a separate test case?
- [ ] Accounted for shebang, CRLF/BOM, and loaders causing launch errors?
- [ ] Verified needed options/features, not just command names?
- [ ] Avoided altering permissions or deleting system tools to force failures?
- [ ] Mitigated races between dependency checks and actual invocations?

### 38.3. Exit status, pipelines, and I/O streams

- [ ] Saved the exact command's exit status immediately after invocation?
- [ ] Treated `126`/`127` as conventions, not sole proof?
- [ ] Distinguished app-returned `127` from shell lookup failure?
- [ ] Recognized `grep` exit `1` can be a valid no-match?
- [ ] Avoided failing on any stderr text when warnings are permitted?
- [ ] Avoided passing on empty stderr when exit status is nonzero?
- [ ] Tested `set -e` with expected failures inside `if`?
- [ ] Avoided `if ! tool` when original status is needed in `then`?
- [ ] Avoided `|| true` bypassing mandatory validators?
- [ ] Checked pipelines do not mask earlier stage exits?
- [ ] Used `pipefail` only in shells that genuinely support it?
- [ ] Copied Bash `PIPESTATUS` immediately after pipelines?
- [ ] Kept machine stdout data separate from stderr diagnostics?
- [ ] Validated output schema/encoding even when exit status is `0`?
- [ ] Verified wrappers return failure status instead of logger status?

### 38.4. Stubs, fixtures, and test isolation

- [ ] Separated unit stubs from integration executable fixtures?
- [ ] Created private directories with proper ownership and permissions?
- [ ] Never added fake command directories to machine-wide or shared `PATH`?
- [ ] Injected fake tools strictly into child process/test scopes?
- [ ] Verified sentinel names do not collide with real commands?
- [ ] Included absent-tool scenarios?
- [ ] Included launch permission-denied scenarios?
- [ ] Included nonzero child exit with stderr text?
- [ ] Included nonzero child exit with empty stderr?
- [ ] Included exit 0 with empty or schema-invalid output?
- [ ] Included warning on stderr with success status?
- [ ] Included timeouts and child process cleanup?
- [ ] Built teardown removing only test-owned files?
- [ ] Ensured test fixtures clean up even when assertions fail?
- [ ] Avoided `rm -rf` on unverified temporary paths?
- [ ] Ensured tests never touch production services, data, or credentials?

### 38.5. Bash, PowerShell, and CMD

- [ ] Ran Bash tests under the exact target interpreter and version?
- [ ] Remembered Bash-specific `pipefail`/`PIPESTATUS` do not exist in every POSIX `sh`?
- [ ] Recognized `bash -n` is syntax-only, not a runtime test?
- [ ] Avoided command substitution/pipelines masking measured status?
- [ ] Distinguished PowerShell `$?` from `$LASTEXITCODE`?
- [ ] Captured native `$LASTEXITCODE` immediately after target invocations?
- [ ] Handled non-terminating cmdlet errors with `-ErrorAction Stop` where needed?
- [ ] Avoided assuming every native nonzero throws identically across PowerShell versions?
- [ ] Remembered `Get-Command -CommandType Application` does not prove launchability?
- [ ] Tested `pwsh`/`powershell.exe` and version-specific parameters?
- [ ] Understood CMD `if errorlevel N` is a threshold check?
- [ ] Avoided reading `%ERRORLEVEL%` in grouped blocks with early expansion?
- [ ] Tested `cmd /D /C` and `exit /B` in suitable batch harnesses?
- [ ] Avoided mechanically applying POSIX `126`/`127` rules to CMD?

### 38.6. CI and postconditions

- [ ] Tested on the exact supported runner, container, and image?
- [ ] Included a clean runner to catch hidden dependencies?
- [ ] Tested both success and negative paths after fixes?
- [ ] Tested missing dependencies prior to any side effects?
- [ ] Verified bad output is never published when validators fail?
- [ ] Verified partial outputs and temp artifacts per cleanup policy?
- [ ] Enforced explicit contracts for retry/backoff and idempotency?
- [ ] Avoided infinite retries on lookup/permission/syntax errors?
- [ ] Verified child processes stopped after timeouts/cancellations?
- [ ] Kept test harness exit `0` when expected child errors occurred?
- [ ] Avoided `continue-on-error` hiding overall test failures?
- [ ] Avoided assertions tied strictly to localized error prose?
- [ ] Verified stdout/stderr separately for machine-readable data?
- [ ] Blocked untrusted PR code from accessing deploy secrets during tests?
- [ ] Restricted verbose logs that leak environments or credentials?
- [ ] Recorded failure category, owner, and minimal reproduction?
- [ ] Added regression tests so historical bugs do not recur?
- [ ] Verified final job status and artifacts match the contract?

**Takeaway:** Testing missing or failing tools goes far beyond running a nonexistent command and watching terminal text. Separate **lookup**, **launch**, **execution**, **exit/timeout**, **stdout/stderr**, and **postconditions**. In POSIX/Bash, `command -v` does not replace invocation tests; `126`/`127` are conventions; `set -e`, `|| true`, and pipelines can mask status. In PowerShell, `Get-Command`, cmdlet errors, and `$LASTEXITCODE` belong to separate mechanisms; in CMD, `where.exe`, `if errorlevel`, and expansion timing follow their own rules. Use **isolated stubs/fixtures in a sandbox** without harming system tools; test both expected failures and successes; verify error categories, output schemas, cleanup, and zero unauthorized side effects. A good test suite fails cleanly when error handling is broken — and **PASSES when the program handles errors exactly per contract**.
