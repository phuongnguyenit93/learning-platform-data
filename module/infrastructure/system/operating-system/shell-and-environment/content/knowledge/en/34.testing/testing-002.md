# Running Scripts with Deterministic Environment and Working Directory

## 1. Why does a script work on a developer machine but fail in CI?

An automation script can run successfully when you open a terminal in the project directory, yet fail when invoked by cron, CI, Docker, PowerShell, Task Scheduler, or a service manager. Sometimes the script has not changed; the **launch environment** has.

Consider a shell script:

```sh
#!/bin/sh
set -eu

printf 'Mode: %s\n' "$APP_MODE"
cat ./input.txt > ./output.txt
```

The script depends on at least three external conditions:

1. **Environment**: Is `APP_MODE` provided? Can `PATH` locate `cat`?
2. **Current working directory (*CWD*)**: Where is `./input.txt` looked up? Which directory will `./output.txt` be written into?
3. **Interpreter and launch mechanism**: Does the script run under `sh`, Bash, PowerShell, or CMD? Do startup modes, profiles, or shell options affect it?

Running a test from a "working" terminal does not by itself prove the script has been tested. If the terminal happens to have `APP_MODE=test`, a custom `PATH`, an existing `input.txt`, or a profile setting variables, the test may **pass due to preexisting state**, not because the script is truly environment-independent.

This lesson belongs to the **Testing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module aims to build mastery of shells, paths, quoting, environment variables, I/O streams, pipelines, exit codes, scripts, processes, and `PATH`, while distinguishing Bash from PowerShell for safe, testable automation. In this lesson, we construct **tests with deterministic launch conditions**, focusing on **environment, CWD, interpreter, and result collection**.

### 1.1. Learning objectives

After this lesson, you will be able to:

- Explain the difference between **CWD**, the directory containing the script, the directory containing the executable, and the user's config directory.
- Invoke a script in a **specified working directory** without accidentally altering the state of the terminal running the test.
- Construct an **explicit set of environment variables** instead of inheriting the entire environment unchecked.
- Distinguish local shell variables, `export`ed variables, and a child process's environment.
- Choose `PATH`, `HOME`, `TMPDIR`, `LC_ALL`, `TZ`, and other variables according to the **test contract**.
- Use POSIX shell/Bash, PowerShell, CMD, Python, or Node.js to run processes with explicit CWD and environment.
- Understand `cwd`/`env` in process APIs, `working-directory` and `env` in CI, as well as `WORKDIR`/`--workdir` in containers.
- Design test cases for missing variables, paths with spaces, wrong CWD, missing tools in `PATH`, and environments with unexpected configs.
- Capture stdout, stderr, exit codes, and output files accurately; avoid confusing "probe command failed to launch" with "script under test failed".
- Write isolated tests with cleanup that do not alter user files or data.

### 1.2. The most important principle

**A good test controls its inputs and execution context and then measures the result, rather than relying on the accidental state of a terminal.**

For each test case, know:

```text
Executable/interpreter : selected and verified
Script path            : defined
Arguments             : defined
Working directory     : created/set explicitly
Environment           : specific variable set, no secrets printed
Input files           : fixtures with controlled content
Expected stdout/stderr: explicit matching policy
Expected exit status  : defined code
Expected side effects : which files are created/modified
Cleanup               : only test-owned resources
```

There is no single "default right" CWD or environment for every script. The goal is to **define and control them to match the script's contract**.

## 2. Model of a process under test

A launched process can be modeled by a tuple of parameters:

```text
ProcessInvocation = {
    executable,
    argv,
    cwd,
    environment,
    stdin,
    stdout,
    stderr,
    user_or_security_context,
    limits_and_deadline
}
```

In this lesson, the focus is on **cwd** and **environment**. The remaining parameters still affect reproducibility and safety.

```mermaid
flowchart TD
    A["Test runner"] --> B["Create isolated sandbox/fixture"]
    B --> C["Select executable and arguments"]
    C --> D["Assign CWD for child"]
    D --> E["Configure child environment"]
    E --> F["Launch child process"]
    F --> G["Collect stdout, stderr, and exit code"]
    G --> H["Verify files/results inside sandbox"]
    H --> I["Report PASS/FAIL, clean up test resources"]
```

### 2.1. CWD is a property of the process

If a process has CWD `/tmp/case-01`, the relative path `./input.txt` is typically resolved relative to that directory. If the CWD is `/home/developer/project`, **the exact same path string** points to a different file.

CWD **does not automatically mean**:

- The directory holding the shell script file.
- The directory containing `python`, `bash`, or `pwsh`.
- The user's home directory (`HOME` or `USERPROFILE`).
- The root directory of a Git repository.
- The directory containing a Dockerfile or a volume mount.

A script that wants to read a file "next to the script" must determine the **script directory** intentionally; a script that wants to read a file from the caller's workspace must be tested across CWDs.

### 2.2. Environment is data supplied to the process

A process normally receives an environment set from its launcher/parent; many APIs allow **replacing or adjusting that entire map** before spawning. Calling with a deterministic environment avoids interference from unexpected variables like `PYTHONPATH`, `NODE_OPTIONS`, `CDPATH`, or proxy settings.

However, **a minimal environment does not automatically create a security sandbox**. The process can still read system files, use the network, see the real clock, observe the user/permissions, and depend on OS executables/libraries.

### 2.3. Process parameters differ from script source

Two invocations:

```sh
/bin/sh /opt/project/job.sh
```

and:

```sh
cd /opt/project && /bin/sh ./job.sh
```

can invoke the exact same script contents, yet **the child's CWD will not be the same** if the first invocation runs from a different directory. Even a script with `#!/bin/sh` does not automatically jump its CWD to the script's directory.

### 2.4. Parent and child should not unnecessarily share test state

A test that changes the interactive shell's CWD and forgets to switch back can affect subsequent commands. A test that sets exported variables directly in the terminal can cause the next test to pass falsely.

It is better to spawn a **child process** with its own environment and CWD. After the child finishes, the terminal's state remains untouched by `cd` or `export` inside the child.

### 2.5. Different levels of isolation

| Level | Example | Controls | Limitations |
| --- | --- | --- | --- |
| Change CWD before running | `cd workdir && ./script` | Relative paths | Still inherits env |
| CWD + per-process variables | `env NAME=value sh script` | Specific variables | Other variables still inherited |
| CWD + nearly fresh environment | `env -i ... sh script` | Selected environment map | Does not mean OS isolation |
| Spawn API with `cwd` and `env` | Python/Node/.NET | Explicit invocation definition | Still depends on platform/clock/filesystem |
| Container test | Pinned Docker/CI image | Image/process filesystem to a degree | Host kernel, mounts, network/runtime still affect it |
| Dedicated VM/sandbox | Isolated runner | Stronger OS/privilege control | Costly; still needs fixture/clock/output contracts |

**Reproducibility is the goal of this lesson**, whereas security/total isolation is a separate requirement that must be designed around a threat model.

## 3. Write the test contract before writing the harness

A test case should clearly describe **what is supplied** and **what must be produced**.

### 3.1. Example contract for a small script

Suppose we want to test a script whose contract is:

- Reads `input.txt` in **CWD**.
- Runs only when environment `APP_MODE=test`.
- Writes `result.txt` in **CWD**.
- Returns `0` on success, `2` if mode is wrong/missing, `3` if input is missing or unreadable.

These are **values defined by this lesson** for experimentation; they are not universal error codes for every shell.

| Field | Success case |
| --- | --- |
| Interpreter | Available `/bin/sh` |
| CWD | Dedicated test directory, writable |
| Environment | `APP_MODE=test`; `PATH` defined |
| Input fixture | `input.txt` containing demo text |
| Result | `result.txt` with expected contents |
| Exit status | `0` |
| Must not modify | Files outside the test directory |

### 3.2. Include negative cases

A test suite with only a "happy path" easily misses hidden dependencies:

| Case | CWD | APP_MODE | input.txt | Expected |
| --- | --- | --- | --- | --- |
| T1 | Dedicated case A | `test` | Present | Succeeds, creates result |
| T2 | Dedicated case B | Unset | Present | Exit 2, does not create result |
| T3 | Dedicated case C | `prod` | Present | Exit 2, does not create result |
| T4 | Dedicated case D | `test` | Absent | Exit 3, does not create result |
| T5 | Dedicated case E | `test` | Present, directory name contains spaces | Succeeds |
| T6 | Dedicated case F | `test` | Present | Output does not escape CWD |

**Each case uses its own workspace.** If test T2 runs after T1 in the same directory, a leftover `result.txt` from T1 can cause a **false positive**.

### 3.3. Test fixtures must be reproducible data

A fixture is input data created by the test itself or explicitly version-controlled, for instance:

```text
case-success/
  input.txt     <- "sample-42\n"
  result.txt    <- must not exist before running
```

Do not rely on an `input.txt` that happens to sit in a personal directory. Tests must not read real secrets or production files just to confirm the script "still works".

### 3.4. Pass criteria must be verified

A harness should check **all of**:

- **Exit status** of the child process.
- **Output file contents** matching the expected format/values.
- **Unexpected output** on stdout/stderr if that is part of the contract.
- **Unintended side effects** (such as an output file appearing in another directory).

Do not treat "no error message" as PASS. A script can exit 0 while writing output to the wrong directory, or an old file can fool the test into thinking it succeeded.

## 4. Working directory: what do relative paths mean?

### 4.1. Same script, two CWDs, two results

Suppose the script lives at `/opt/project/scripts/job.sh`. You are standing in `/tmp/case-one`:

```sh
/bin/sh /opt/project/scripts/job.sh
```

Inside the script, `./input.txt` is looked up in **`/tmp/case-one`**, not automatically in `/opt/project/scripts`.

If you want to run with CWD `/opt/project`:

```sh
(
    cd /opt/project || exit 1
    /bin/sh ./scripts/job.sh
)
```

Parentheses create a **subshell environment** in common shells; `cd` inside does not alter the parent shell's CWD after the block finishes.

### 4.2. Why use a subshell when testing from a terminal?

Compare:

```sh
# Changes the current shell's CWD:
cd /tmp
/bin/sh /opt/project/scripts/job.sh
```

with:

```sh
# Outer CWD remains unchanged:
(
    cd /tmp || exit 1
    /bin/sh /opt/project/scripts/job.sh
)
```

The second approach is less likely to pollute the context of later commands. However, a subshell **does not isolate the filesystem**: the script still has OS-permitted read/write access to paths.

### 4.3. `pwd`, `PWD`, and physical location

In many shells, `pwd` prints the CWD, while the `PWD` variable may contain a logical path (following symlinks) maintained by the shell. Depending on the shell/OS, `pwd -P` resolves symlinks to the physical path.

Example:

```sh
printf 'Current directory: '
pwd -P
```

When logging in CI, consider that **workspace paths may reveal usernames, project names, or internal details**. Use case labels like `case_01` in public reports instead of dumping absolute paths by default.

Do not treat assigning `PWD=/some/path` as equivalent to calling the process directory-change API. In tests, set CWD via `cd` or the process launcher's `cwd` parameter, not merely by changing an environment string.

### 4.4. `CDPATH` can make `cd` behave unexpectedly

On POSIX shells, `CDPATH` can alter how relative directories are resolved by `cd`, and can even cause `cd` to print a path to stdout. That can corrupt output that a test expects to be pure JSON.

For a harness, you should:

- Use **absolute paths** created inside the sandbox.
- Explicitly set or unset `CDPATH` per the contract.
- Never build logic relying on `cd` behavior influenced by a user profile.

### 4.5. Script directory is not CWD

In Bash, people often locate the script's source directory via `BASH_SOURCE[0]`. However, note:

- When a script is **sourced**, `$0` semantics differ from running a separate process.
- A symlink to the script may mean the "script location" is not the real target file.
- `dirname "$0"` does not equal CWD, especially when the launcher invokes it from elsewhere.
- PowerShell uses `$PSScriptRoot` for the script, which differs from `(Get-Location).Path`.

**A good test intentionally runs the script from a CWD different from the script directory** to catch code that accidentally depends on file placement.

### 4.6. Paths with spaces and special characters

A harness should test a CWD like:

```text
/tmp/case with spaces/
```

In POSIX shell:

```sh
workdir='/tmp/case with spaces'
(
    cd "$workdir" || exit 1
    /bin/sh /absolute/path/to/script.sh
)
```

You must quote `"$workdir"`. Writing `cd $workdir` exposes values containing spaces to word splitting.

Do not use production paths like `/var/lib/service` or `C:\Program Files` as a place for tests to write files unless it is a dedicated test environment.

### 4.7. Missing or inaccessible CWD

A "No such file or directory" error can mean:

- Wrong script path.
- Interpreter in the shebang does not exist.
- CWD does not exist or was deleted.
- Relative input file does not exist in the new CWD.
- Permission denied on a parent directory or file.

Do not blame `PATH` for every file-open failure. Identify **which file, under which CWD, and at which stage** access failed.

## 5. Environment: inherit, partially override, or build a minimal set?

### 5.1. An inline assignment before a command is scoped to that command

In POSIX shell:

```sh
APP_MODE=test /bin/sh /absolute/path/to/job.sh
```

This syntax places `APP_MODE=test` into the environment for that specific command invocation per shell semantics. It **does not mean the rest of the environment was sanitized**: `PATH`, `HOME`, `TZ`, and other variables can still be inherited.

### 5.2. `export` affects child processes

```sh
APP_MODE=test
export APP_MODE
/bin/sh /absolute/path/to/job.sh
```

A shell variable assigned via `APP_MODE=test` alone is not passed to children unless exported. A variable **that already had the export attribute** earlier can still be inherited after being reassigned.

For readable tests, construct the environment at the spawn call itself rather than relying on accumulated terminal export state.

### 5.3. `env -i` helps start with fewer variables

On many Unix/Linux systems, the `env` utility supports `-i`:

```sh
env -i \
    PATH=/usr/bin:/bin \
    HOME=/tmp/test-home \
    APP_MODE=test \
    LC_ALL=C \
    TZ=UTC \
    /bin/sh /absolute/path/to/job.sh
```

The idea: `env -i` starts the process with an initially empty environment and then adds the listed key/value pairs.

**Portability note:** verify the `env -i` option on your target system; do not assume GNU coreutils, BusyBox, macOS, POSIX `sh`, and Windows CMD share identical syntax. The example above assumes `/bin/sh` and the configured directories actually exist.

Do not point `HOME=/tmp/test-home` at a shared folder and let tests write arbitrary files there; create a **dedicated `HOME` under the test's own workspace**.

### 5.4. A minimal set is not always enough

A program may require:

- `PATH` to locate child executables.
- `HOME`/`USERPROFILE` to locate config/cache.
- `TMPDIR`/`TMP`/`TEMP` for temporary files.
- `LANG`/`LC_ALL` for locale/encoding.
- `TZ` for timezone interpretation.
- Platform variables such as `SystemRoot` on Windows.
- Runtime- or toolchain-specific variables.

If a required system variable is missing, the process may **fail to start**. A good test does not necessarily inherit zero variables; it uses a **controlled environment contract** and documents which exceptions must be kept.

### 5.5. Do not inherit secrets indiscriminately

A common mistake is writing:

```python
# Risky if it accidentally passes all parent secrets to the child:
# child_env = dict(os.environ)
# child_env["APP_MODE"] = "test"
```

Copying the entire environment can pass credentials, proxy passwords, internal paths, or debug flags to the test program. With untrusted code or third-party executables, the impact is even more significant.

Prefer a map containing **only reviewed variables**, adding only the platform variables truly needed. Use **fake credentials** in tests, never production tokens.

### 5.6. Do not print the entire environment to debug

Commands like:

```sh
# DO NOT RUN in environments containing secrets:
# env
# printenv
# export -p
```

and equivalents like `Get-ChildItem Env:` or `print(dict(os.environ))` can expose secrets to consoles and logs. Write probes that report only **reviewed config names and PRESENT/MISSING/INVALID status** if needed.

### 5.7. A clean environment does not mean a clean runtime

Even after `env -i`:

- The filesystem still exists.
- Invoked executables can still read configs in system directories.
- Network and DNS may still work.
- The clock, random sources, and kernel remain unchanged.
- Variables may be **re-initialized** by the shell or runtime itself.

Therefore, do not describe this test as "completely hermetic". Call it **controlling the process environment**.

## 6. A sample script for testing CWD- and environment-dependent behavior

To illustrate end to end, we use a small script named `app.sh`. **Place it only in your exercise/test directory**; do not run it on real data.

```sh
#!/bin/sh
set -eu

# Contract: run only in test mode.
case "${APP_MODE-}" in
    test) ;;
    *)
        printf 'configuration: invalid APP_MODE\n' >&2
        exit 2
        ;;
esac

# Contract: read input from CWD, not from the script directory.
if [ ! -f ./input.txt ] || [ ! -r ./input.txt ]; then
    printf 'input: missing or unreadable\n' >&2
    exit 3
fi

# Contract: write output in CWD.
if ! cat ./input.txt > ./result.txt; then
    printf 'output: failed\n' >&2
    exit 4
fi

printf 'job: completed\n'
exit 0
```

### 6.1. What the script itself guarantees

- `APP_MODE` unset or not `test`: exits before writing the output file.
- Missing or unreadable `input.txt`: returns code 3.
- Valid input and mode: attempts to write `result.txt` in CWD.
- If `cat` or writing fails: returns code 4.
- Success output on stdout is a fixed message **containing no secrets**.

### 6.2. What is not yet guaranteed

- `cat` is actually found on `PATH` if `PATH` is missing or altered.
- `input.txt` could be a symlink pointing outside the sandbox if fixtures are uncontrolled.
- CWD is writable and has sufficient disk space.
- No other process is concurrently writing to the same `result.txt`.
- File writing is atomic or durable on power loss.

Those conditions are why we need a **harness that creates an explicit workspace and environment**.

### 6.3. Do not use the sample script as a production file processor

The script intentionally overwrites `./result.txt` in CWD. It is only safe when run inside **a dedicated, clean test directory** where all outputs are owned by the test. Before deploying a similar script to production, design proper staging, symlink/race handling, permissions, validation, and publishing.

## 7. POSIX shell harness: running tests with deterministic CWD and environment

A harness is a script that **sets up the test environment, runs the subject under test, and matches the results**. The template below uses a dedicated test root, one success case, and two negative cases.

### 7.1. Practical prerequisites

This pattern targets Linux/macOS or systems with:

- `/bin/sh`.
- `env -i`, `mktemp -d`, `mkdir`, `cat`, `cmp`, and `rm` with common behavior.
- Permission to create a private temporary directory.

Some utilities/options are not guaranteed to behave identically across all POSIX/minimal images. **Verify the real runner's toolchain**. Test only on the saved demo `app.sh` script; never pass an arbitrary production script path to the harness.

### 7.2. Complete harness

Save the following as `test-app.sh` in your exercise directory:

```sh
#!/bin/sh
# Demo harness. Use only with the exercise app.sh.
set -u
umask 077

if [ "$#" -ne 1 ]; then
    printf 'Usage: test-app.sh /absolute/path/to/app.sh\n' >&2
    exit 64
fi

script_path=$1
case "$script_path" in
    /*) ;;
    *)
        printf 'Script path must be absolute\n' >&2
        exit 64
        ;;
esac

if [ ! -f "$script_path" ] || [ ! -r "$script_path" ]; then
    printf 'Demo script not readable\n' >&2
    exit 64
fi

# mktemp -d creates a unique test-owned workspace.
test_root=$(mktemp -d "${TMPDIR:-/tmp}/script-test.XXXXXX") || exit 70

cleanup() {
    old_status=$?
    trap - 0
    case "$test_root" in
        /*)
            if [ -d "$test_root" ]; then
                rm -rf "$test_root" || {
                    printf 'Cleanup failed\n' >&2
                    if [ "$old_status" -eq 0 ]; then old_status=70; fi
                }
            fi
            ;;
        *)
            printf 'Refusing cleanup of a non-absolute path\n' >&2
            if [ "$old_status" -eq 0 ]; then old_status=70; fi
            ;;
    esac
    exit "$old_status"
}
trap cleanup 0

ok_dir="$test_root/case with spaces"
missing_mode_dir="$test_root/case-missing-mode"
missing_input_dir="$test_root/case-missing-input"

mkdir -p "$ok_dir/home" "$ok_dir/tmp" \
         "$missing_mode_dir/home" "$missing_mode_dir/tmp" \
         "$missing_input_dir/home" "$missing_input_dir/tmp" || exit 70

# Create test-owned demo data.
printf 'sample-42\n' > "$ok_dir/input.txt" || exit 70
printf 'sample-42\n' > "$missing_mode_dir/input.txt" || exit 70

# T1: success, with test mode and input in the right CWD.
(
    cd "$ok_dir" || exit 90
    env -i \
        PATH=/usr/bin:/bin \
        HOME="$ok_dir/home" \
        TMPDIR="$ok_dir/tmp" \
        LC_ALL=C TZ=UTC APP_MODE=test \
        /bin/sh "$script_path" > stdout.log 2> stderr.log
)
rc=$?
if [ "$rc" -ne 0 ] ||
   [ ! -f "$ok_dir/result.txt" ] ||
   ! cmp -s "$ok_dir/input.txt" "$ok_dir/result.txt"; then
    printf 'T1: FAIL (exit=%s)\n' "$rc" >&2
    exit 1
fi
printf 'T1: PASS\n'

# T2: missing APP_MODE; expected exit 2.
(
    cd "$missing_mode_dir" || exit 90
    env -i PATH=/usr/bin:/bin \
        HOME="$missing_mode_dir/home" \
        TMPDIR="$missing_mode_dir/tmp" \
        LC_ALL=C TZ=UTC \
        /bin/sh "$script_path" > stdout.log 2> stderr.log
)
rc=$?
if [ "$rc" -ne 2 ] || [ -e "$missing_mode_dir/result.txt" ]; then
    printf 'T2: FAIL (exit=%s)\n' "$rc" >&2
    exit 1
fi
printf 'T2: PASS\n'

# T3: valid mode but input.txt missing from CWD.
(
    cd "$missing_input_dir" || exit 90
    env -i PATH=/usr/bin:/bin \
        HOME="$missing_input_dir/home" \
        TMPDIR="$missing_input_dir/tmp" \
        LC_ALL=C TZ=UTC APP_MODE=test \
        /bin/sh "$script_path" > stdout.log 2> stderr.log
)
rc=$?
if [ "$rc" -ne 3 ] || [ -e "$missing_input_dir/result.txt" ]; then
    printf 'T3: FAIL (exit=%s)\n' "$rc" >&2
    exit 1
fi
printf 'T3: PASS\n'
printf 'All demo cases: PASS\n'
```

Run **in the exercise environment**:

```sh
# From the directory containing app.sh and test-app.sh:
/bin/sh ./test-app.sh "$PWD/app.sh"
```

### 7.3. Why is this test considered controlled?

- **Script path:** passed as a quoted absolute path.
- **CWD:** each case runs in a subshell and `cd`s into its own fixture directory.
- **Environment:** `env -i` creates a specified map without normally inheriting parent shell tokens.
- **HOME/TMPDIR:** each case uses its own directory under the test root.
- **Locale/timezone:** `LC_ALL=C`, `TZ=UTC` reduce certain environmental variations.
- **Input:** `input.txt` is created by the test itself.
- **Output:** `result.txt` is byte-compared against the fixture and resides inside the case directory.
- **Exit:** both success and failure cases verify the exit code.
- **Cleanup:** removes only `test_root` returned by `mktemp`, after confirming it is absolute.

**Limitations:** the test does not guarantee an immutable filesystem, frozen clock, disabled network, no lingering child processes, or cleanup after `SIGKILL`/power loss. The safety model here assumes **the test workspace is not tampered with via symlinks by an adversary**. For threat models with adversaries and higher privileges, stronger file descriptor, namespace, and permission APIs are needed.

### 7.4. Reading status accurately

After the child exits, `$?` holds the status of the command that just ran. The harness saves it immediately:

```sh
(
    cd "$case_dir" || exit 90
    /bin/sh "$script_path"
)
rc=$?
```

If you run `echo "Finished"` before saving `$?`, the value becomes `echo`'s status instead of the script's. In Bash, `set -e` also has subtle semantics inside `if`, pipelines, and functions; the harness above intentionally uses **explicit status checks**.

### 7.5. Do not print child stdout/stderr unconditionally

In the demo, `stdout.log` and `stderr.log` are written inside the case directory and cleaned up after the test. If the program under test could accidentally print tokens or private data, **do not dump the raw contents of those files to CI logs on failure**.

For production tests, define which logs may be published, redact sensitive contents, and enforce retention and permissions on artifacts. A report of **T1: FAIL (exit=4)** is usually enough to start investigating.

### 7.6. Why not keep the test root forever after failure?

Keeping artifacts for debugging can be useful, but temporary files may contain sensitive inputs. The safe default is to **clean up the demo workspace**, and if retention is needed:

- Apply it only to dummy data.
- Use an opt-in mechanism with a test-owned storage path.
- Never retain real credentials.
- Enforce clear retention and ACLs.

Do not disable cleanup system-wide just to make inspecting a failed test easier.

## 8. Understanding `env -i`, `PATH`, and variables that affect tests

### 8.1. `PATH` is a critical dependency

In the sample script:

```sh
cat ./input.txt > ./result.txt
```

`cat` is normally resolved by the shell via `PATH`. If the runner sets `PATH` to point where another executable with the same name lives, or omits `cat`, the result will be wrong.

Three options:

1. **Fixed PATH:** e.g., `/usr/bin:/bin` on a suitable Unix runner.
2. **Absolute executable:** invoke `/bin/cat` if that exact binary is guaranteed on the pinned image/OS.
3. **No external executable needed:** use the application language's file I/O API if requirements allow.

A fixed `PATH` **does not pin tool versions by itself**; two runners with different versions of `/usr/bin/cat` can still differ.

### 8.2. Do not set `PATH` to empty and assume all commands will fail

In Bash or many shells:

```sh
PATH='' /bin/sh /absolute/path/to/job.sh
```

The script can still run the shell via an absolute path, while the child command `cat` may not be found. Some shells/tools have special search rules for builtins or default paths; to test `PATH` clearly, **identify which commands are builtins and which are external executables**.

### 8.3. `HOME`, XDG config, and temporary directories

Many tools look up config or cache using:

- `HOME`, `USERPROFILE`.
- `XDG_CONFIG_HOME`, `XDG_CACHE_HOME`, and other XDG variables.
- `TMPDIR` on Unix; `TEMP`/`TMP` on Windows.

When testing, point them to **dedicated directories** if the application uses them. Otherwise, an existing config file in a developer's home directory can make a test pass locally while CI fails.

### 8.4. `LC_ALL=C` reduces several sources of variation

Locale can affect:

- Sort/collation order.
- Tool error messages.
- Case folding/handling.
- Character classification and text encoding in some tools.

Setting `LC_ALL=C` can suit ASCII byte-matching tests; however, if the script must support **Unicode/Vietnamese**, you need a **dedicated test case with a UTF-8 locale supported by the runner**. Never assume the `C` locale represents all user scenarios.

### 8.5. `TZ=UTC` does not freeze the clock

`TZ=UTC` normally standardizes timezone display/interpretation for processes that honor `TZ`, but **it does not stop the system clock**.

If a script reads the "current time", pass a fake clock, a date/time parameter, or use appropriate mocking/fake-time APIs. Do not merely set `TZ` and expect timestamps generated across two runs to match.

### 8.6. `BASH_ENV`, `ENV`, and shell startup files

Noninteractive and interactive shells have distinct startup rules. Some shells read a file named by variables like `BASH_ENV`/`ENV` under specific conditions. Bash, POSIX `sh`, Zsh, and PowerShell do not share identical policies.

When testing, if you want to prevent profiles from interfering:

- Invoke the interpreter with a **no-profile option** when supported.
- Strip unnecessary startup variables from the child's environment.
- Do not source a developer's config file.
- Verify whether the launcher defaults to starting a login or interactive shell.

### 8.7. `umask` and new file permissions

On Unix, `umask` is a process attribute inherited across fork/exec by the OS, **not a regular environment variable**. Running `env -i` alone does not reset `umask`.

If a test needs to verify newly created file modes, set:

```sh
(
    umask 077
    cd "$workdir" || exit 1
    env -i PATH=/usr/bin:/bin APP_MODE=test /bin/sh "$script_path"
)
```

This example uses `umask 077` to restrict new file permissions, though ACLs, filesystem properties, and application behavior still need attention when writing permission tests.

### 8.8. Potentially impactful variables to exclude deliberately

Depending on the tool, variables such as `PYTHONPATH`, `PYTHONSTARTUP`, `NODE_OPTIONS`, `GIT_CONFIG_*`, `CDPATH`, `IFS`, proxy settings, `LD_PRELOAD`, and equivalent runtime variables can alter behavior.

Do not rely on a "denylist of dangerous variables" instead of explicit environment design. An **allowlist** environment map is easier to review, though you must still include the exact system variables required by executables on the target platform.

## 9. PowerShell: process `WorkingDirectory` and environment

PowerShell has two main approaches for testing:

1. **Run in the current PowerShell session**, using `Push-Location`/`Pop-Location` and restoring variables in `finally`.
2. **Spawn a dedicated child process** via .NET `ProcessStartInfo`, setting `WorkingDirectory` and environment explicitly — usually better for tests requiring isolation.

### 9.1. Testing CWD with `Push-Location`

Example solely for a demo script **that does not exit the entire host**:

```powershell
$caseDir = 'C:\test-work\case with spaces'
$scriptPath = 'C:\test-work\scripts\demo.ps1'

Push-Location -LiteralPath $caseDir
try {
    # Execute script using an absolute path.
    & $scriptPath
}
finally {
    Pop-Location
}
```

This is a structural pattern; the two paths are examples only, and you do not need to create folders on a live system's C: drive. In real tests, use **a dedicated directory created by the test**.

`Push-Location` saves the location so `Pop-Location` can restore it. However, this approach **does not replace the environment** and runs in the same PowerShell process, so variables, functions, modules, and other state can still interfere.

### 9.2. Temporarily setting and restoring a variable in PowerShell

If forced to run a test inside the same process:

```powershell
$oldMode = [Environment]::GetEnvironmentVariable(
    'APP_MODE', [EnvironmentVariableTarget]::Process
)

try {
    [Environment]::SetEnvironmentVariable(
        'APP_MODE', 'test', [EnvironmentVariableTarget]::Process
    )
    # Test-only operations, do not print sensitive variable contents.
}
finally {
    [Environment]::SetEnvironmentVariable(
        'APP_MODE', $oldMode, [EnvironmentVariableTarget]::Process
    )
}
```

This only **restores a single variable** in the current process per runtime contract. If the script inside `try` modifies additional variables or paths, each one must be restored manually. Furthermore, concurrent threads/tasks in **the same process** can observe the temporary environment; therefore, do not treat this as strong isolation.

Never use this technique to inject real secrets when the process has logging or debug transcripts enabled. For complex tests, **spawning a dedicated child process** is usually clearer.

### 9.3. PowerShell 7: using `ProcessStartInfo`

Illustrative pattern for **PowerShell 7 running on modern .NET**:

```powershell
# Precondition: pwsh 7, demo script, and caseDir exist.
$pwshExe = (Get-Command pwsh -CommandType Application -ErrorAction Stop).Source
$scriptPath = 'C:\test-work\scripts\demo.ps1'
$caseDir = 'C:\test-work\case with spaces'

$psi = [System.Diagnostics.ProcessStartInfo]::new()
$psi.FileName = $pwshExe
$psi.WorkingDirectory = $caseDir
$psi.UseShellExecute = $false

# ArgumentList preserves argument boundaries via the .NET API.
$psi.ArgumentList.Add('-NoLogo')
$psi.ArgumentList.Add('-NoProfile')
$psi.ArgumentList.Add('-File')
$psi.ArgumentList.Add($scriptPath)

# Build child environment instead of copying Env: unconditionally.
$psi.Environment.Clear()
$psi.Environment['APP_MODE'] = 'test'
if ($IsWindows) {
    $psi.Environment['SystemRoot'] = $env:SystemRoot
    $psi.Environment['PATH'] = 'C:\Windows\System32;C:\Windows'
}
else {
    $psi.Environment['PATH'] = '/usr/bin:/bin'
    $psi.Environment['HOME'] = $caseDir
    $psi.Environment['LC_ALL'] = 'C'
}

$child = [System.Diagnostics.Process]::Start($psi)
if ($null -eq $child) {
    throw 'Could not start the test process'
}
try {
    $child.WaitForExit()
    $status = $child.ExitCode
}
finally {
    $child.Dispose()
}
Write-Output ("Child exit: {0}" -f $status)
```

**Detailed explanation:**

- `WorkingDirectory` is set **before `Start`**, so the child process uses the chosen CWD.
- `Environment.Clear()` followed by adding required keys prevents accidentally passing the entire parent environment.
- `-NoProfile` reduces PowerShell profile interference, though it does not isolate OS-level or child-module/tool configs.
- `ArgumentList` belongs to the modern .NET API; **Windows PowerShell 5.1 running on legacy .NET Framework does not have identical support**.
- The example shows Windows paths for illustration; on Linux/macOS use real script/case paths.
- This short sample does not redirect stdout/stderr; they may be inherited/displayed per the runtime host. If you capture via pipes, **both streams must be read properly** to avoid deadlock.

Paths like `C:\test-work` are **illustrative placeholders**, not preexisting files. Real tests should obtain them from a created and verified fixture root.

### 9.4. Verify the real executable instead of trusting `PATH` blindly

`Get-Command pwsh` resolves via the current shell's `PATH`/command resolution. In high-trust environments, specify **an approved executable path** and version from a pinned toolchain. Do not leave untrusted directories at the front of the test launcher's `PATH`.

### 9.5. Windows PowerShell 5.1 has different limitations than PowerShell 7

Windows PowerShell 5.1 uses .NET Framework and handles native-argument passing differently from modern PowerShell versions. Do not copy the `ProcessStartInfo.ArgumentList` snippet to Windows PowerShell 5.1 and assume it will run.

If you need to support 5.1:

- Use `Push-Location` and `try/finally` for simple test scripts, acknowledging the same-process limitations.
- Or use a **.NET Framework-compatible process launcher** with tested escaping/argument serialization rules.
- Avoid constructing strings like `powershell.exe -Command "..."` by concatenating untrusted input.
- When using `Start-Process -WorkingDirectory`, verify argument-passing semantics and environment-setting capabilities on **the running PowerShell version**.

### 9.6. `$LASTEXITCODE` and `$?`

When running a **native executable** in PowerShell, `$LASTEXITCODE` typically reflects the exit code of the most recent native process; `$?` reflects the success/failure of the last operation according to PowerShell semantics.

Do not use `$?` by default as a substitute for application exit codes. If you need the child's status, capture it **immediately after completion**; in the .NET API, read `Process.ExitCode` after `WaitForExit()`.

### 9.7. Testing PowerShell scripts that use relative paths

A `demo.ps1` script might use:

```powershell
$inputFile = Join-Path (Get-Location).Path 'input.txt'
$outputFile = Join-Path (Get-Location).Path 'result.txt'
```

This uses **CWD**. If it needs a file adjacent to the script, `$PSScriptRoot` is usually the right tool:

```powershell
$configFile = Join-Path $PSScriptRoot 'defaults.json'
```

Those two meanings differ; tests should include cases where **script directory differs from working directory**.

## 10. CMD/batch: use `setlocal` and manage CWD carefully

CMD does not share the same environment/process APIs as Bash or PowerShell. In batch, `setlocal` helps scope variables and certain CMD environment state, while changing CWD requires `pushd`/`popd`.

### 10.1. Batch test template on a demo directory

A batch harness for a **trusted test script** taking two arguments:

- `%~1` is the created case directory path.
- `%~2` is the batch script path to invoke.

```bat
@echo off
setlocal DisableDelayedExpansion

if "%~1"=="" exit /b 64
if "%~2"=="" exit /b 64

set "CASE_DIR=%~1"
set "TEST_SCRIPT=%~2"
set "APP_MODE=test"

rem Use only with trusted caseDir/scriptPath inside tests.
pushd "%CASE_DIR%" || exit /b 90
call "%TEST_SCRIPT%"
set "RC=%ERRORLEVEL%"
popd

echo Child exit code: %RC%
endlocal & exit /b %RC%
```

**Semantic warnings:**

- `pushd` changes CWD and `popd` restores it when executed.
- `setlocal` scopes environment changes to the batch context.
- `call` is needed to return to the calling batch script after a `.cmd`/`.bat` finishes.
- Child batch scripts use `exit /b` to return; `exit` without `/b` can close the entire CMD process before cleanup.
- CMD has `%VAR%`, `!VAR!`, and re-parsing rules distinct from POSIX shell; **never pass untrusted user-supplied paths as command text** just because they are inside double quotes.
- `pushd` on a UNC path may create a temporary drive mapping in supporting environments; for simple tests, prefer a **controlled local workspace**.

This template does not create the test directory itself and should not be used directly on production files. In complex Windows test systems, **a launcher in PowerShell/.NET or an application with a spawn API** generally controls CWD and environment more cleanly.

### 10.2. The `%ERRORLEVEL%` trap inside blocks

CMD can expand `%ERRORLEVEL%` **when parsing an entire parenthesized block**, before commands inside run. For example:

```bat
@echo off
rem Be careful reading %ERRORLEVEL% multiple times
rem inside the same IF (...) ELSE (...) block.
```

A safer pattern to reason about is to **save the exit status immediately after the call**, outside complex blocks, and then use the saved variable. For jobs requiring strict semantics and multiple child processes, use a launcher with an explicit process API instead of stacking layers of `cmd /c`/`CALL`.

### 10.3. Batch script directory and CWD

In batch, `%~dp0` usually points to the drive+directory of **the running batch script**, while `%CD%` usually represents CWD. Just like in Bash, those two locations can differ.

```bat
@echo off
rem For illustration only; not for production logging.
rem script directory: %~dp0
rem working directory: %CD%
```

In real tests, there is no need to print sensitive host paths; use known fixtures to verify files are read and written in the right location.

### 10.4. Windows process environment depends on the launcher

User/Machine-scoped variables in the registry do not automatically update an already-running process. Tests must check the **process environment** of the child created by the runner, not just inspect values in Control Panel or another terminal.

Never assume CMD, Windows PowerShell 5.1, PowerShell 7, and .NET applications distinguish unset/empty or handle quoting identically.

## 11. Python: `subprocess.run(cwd=..., env=...)`

In Python, `subprocess.run` lets you define a process invocation structurally:

- `args` is **a list of the executable and its arguments**, avoiding shell string concatenation.
- `cwd` is the child's **working directory**.
- `env` is the **environment mapping** passed to the child.
- `timeout` sets the wait deadline.
- `capture_output`/`text` control how stdout/stderr are collected.

### 11.1. Basic pattern

```python
from pathlib import Path
import subprocess

script = Path("/absolute/path/to/app.sh")
case_dir = Path("/absolute/path/to/test-case")

child_env = {
    "PATH": "/usr/bin:/bin",
    "APP_MODE": "test",
    "HOME": str(case_dir / "home"),
    "TMPDIR": str(case_dir / "tmp"),
    "LC_ALL": "C",
    "TZ": "UTC",
}

completed = subprocess.run(
    ["/bin/sh", str(script)],
    cwd=case_dir,
    env=child_env,
    stdin=subprocess.DEVNULL,
    stdout=subprocess.PIPE,
    stderr=subprocess.PIPE,
    text=True,
    encoding="utf-8",
    errors="replace",
    timeout=10,
    check=False,
)

print("Exit status:", completed.returncode)
```

**Preconditions:** this example targets Unix systems with `/bin/sh`; `script`, `case_dir`, `home`, and `tmp` must already exist or be created beforehand. **Do not copy placeholder paths into a script and assume it is ready to run.**

Note: the runner script prints only the **exit status** and does not automatically print child stdout/stderr. If the child might emit secrets, do not copy raw `completed.stdout` and `completed.stderr` into logs.

### 11.2. `env=...` instead of `os.environ.copy()`

In Python:

```python
# Inherits the entire parent environment:
# child_env = os.environ.copy()

# Set only the required keys:
child_env = {
    "APP_MODE": "test",
    "PATH": "/usr/bin:/bin",
}
```

Passing `env=child_env` instructs the child to receive that mapping per platform rules. This does not mean the OS or runtime will not inject special variables; what matters is that **the caller does not arbitrarily forward every parent variable to the child**.

On Windows, a process may require system keys such as `SystemRoot` and suitable `PATH` entries. The minimal environment set must be **defined for the specific OS and executable**.

### 11.3. Self-contained example using Python as the child

This test **needs no external shell script**. It verifies `cwd + env` by invoking the Python interpreter itself, creating files only inside a test-managed temporary directory:

```python
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

CHILD_CODE = """
import os
from pathlib import Path
import sys

if os.environ.get("APP_MODE") != "test":
    print("mode: invalid", file=sys.stderr)
    raise SystemExit(2)

source = Path("input.txt")
if not source.is_file():
    print("input: missing", file=sys.stderr)
    raise SystemExit(3)

Path("result.txt").write_bytes(source.read_bytes())
print("job: completed")
"""

def make_environment(case_dir: Path) -> dict[str, str]:
    environment = {"APP_MODE": "test", "PYTHONIOENCODING": "utf-8"}
    if os.name == "nt":
        # Selectively include platform keys; do not copy secrets.
        for name in ("SystemRoot", "WINDIR", "ComSpec", "PATH"):
            if name in os.environ:
                environment[name] = os.environ[name]
        environment["TEMP"] = str(case_dir / "tmp")
        environment["TMP"] = str(case_dir / "tmp")
    else:
        environment.update({
            "PATH": "/usr/bin:/bin",
            "HOME": str(case_dir / "home"),
            "TMPDIR": str(case_dir / "tmp"),
            "LC_ALL": "C",
            "TZ": "UTC",
        })
    return environment

with TemporaryDirectory(prefix="cwd-env-test-") as root_name:
    root = Path(root_name)
    case_dir = root / "case with spaces"
    (case_dir / "home").mkdir(parents=True)
    (case_dir / "tmp").mkdir(parents=True)
    (case_dir / "input.txt").write_bytes(b"sample-42\n")

    completed = subprocess.run(
        [sys.executable, "-c", CHILD_CODE],
        cwd=case_dir,
        env=make_environment(case_dir),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=10,
        check=False,
    )

    assert completed.returncode == 0, "child exited with an error"
    assert (case_dir / "result.txt").read_bytes() == b"sample-42\n"
    assert completed.stdout == "job: completed\n"
    assert completed.stderr == ""
    print("CWD/environment test: PASS")
```

In Python code, `\n` inside byte/string literals produces a newline character. The test compares **fixture and output contents by bytes** when byte-for-byte fidelity is required. `TemporaryDirectory` handles cleanup on normal `with`-block exit; it cannot run if the process receives `SIGKILL` or loses power.

### 11.4. Capturing stdout/stderr without leaking data

With `capture_output=True`, `subprocess.run` captures stdout and stderr and waits for the child to finish. That enables output comparison, but **output can be large and contain secrets**.

In the `app.sh` test example, you can check status and a fixed line of text:

```python
assert completed.returncode == 0
assert completed.stdout == "job: completed\n"
assert completed.stderr == ""
```

Do not automatically `print(completed.stderr)` verbatim on every failure. For scripts that may output tokens or sensitive data, classify the failure and emit only **a safe diagnostic**. If logs must be preserved for investigation, enforce read permissions and clear retention.

### 11.5. Large output, timeouts, and descendants

`capture_output=True` normally buffers output in the Python parent's memory. For tools that may emit very large outputs, redirect stdout/stderr to dedicated files inside the test workspace or stream with bounds.

`timeout=10` limits the direct invocation's wait time, but **does not guarantee that every grandchild/background process spawned by the shell has stopped**. When testing scripts that manage multiple processes, use OS-appropriate process groups/job objects/supervisors and cleanup.

### 11.6. `check=True` does not fit every negative test

`check=True` makes Python raise `CalledProcessError` if the child exits nonzero. That is handy when expecting success, whereas negative tests **expecting exit 2 or 3** are clearer with `check=False` and explicit assertions:

```python
assert completed.returncode == 2, "expected invalid-mode failure"
```

In testing, a script returning nonzero can be a **passing test outcome**, not a harness failure.

### 11.7. Avoid `shell=True` when you only need to set cwd/env

```python
# UNNECESSARY to concatenate commands containing external paths:
# subprocess.run("cd " + directory + " && APP_MODE=test ./job.sh",
#                shell=True)
```

Since the API already provides `cwd` and `env`, there is no need to glue `cd`, `export`, or `&&` into a shell string. Argument lists are easier to control, especially with paths containing spaces or shell metacharacters.

## 12. Node.js and other spawn APIs

### 12.1. Node.js `spawnSync` with CWD, environment, and dedicated fixture

```javascript
const { spawnSync } = require('node:child_process');
const path = require('node:path');
const fs = require('node:fs');
const os = require('node:os');

const root = fs.mkdtempSync(path.join(os.tmpdir(), 'cwd-env-demo-'));

try {
  const caseDir = path.join(root, 'case with spaces');
  fs.mkdirSync(caseDir, { recursive: true });
  fs.writeFileSync(path.join(caseDir, 'input.txt'), 'sample-42\n');

  const childCode = [
    "const fs=require('node:fs')",
    "if(process.env.APP_MODE!=='test') process.exit(2)",
    "fs.copyFileSync('input.txt','result.txt')",
    "console.log('job: completed')"
  ].join(';');

  const childEnv = {
    APP_MODE: 'test',
    PATH: process.platform === 'win32'
      ? (process.env.PATH || '')
      : '/usr/bin:/bin'
  };
  if (process.platform === 'win32') {
    if (process.env.SystemRoot) childEnv.SystemRoot = process.env.SystemRoot;
    childEnv.TEMP = caseDir;
    childEnv.TMP = caseDir;
  } else {
    childEnv.HOME = caseDir;
    childEnv.TMPDIR = caseDir;
    childEnv.LC_ALL = 'C';
  }

  const result = spawnSync(
    process.execPath,
    ['-e', childCode],
    {
      cwd: caseDir,
      env: childEnv,
      shell: false,
      encoding: 'utf8',
      timeout: 10000,
      maxBuffer: 1024 * 1024,
      stdio: ['ignore', 'pipe', 'pipe']
    }
  );

  if (result.error) throw result.error;
  if (result.status !== 0) throw new Error('Unexpected child status');
  if (result.stdout !== 'job: completed\n') {
    throw new Error('Unexpected stdout');
  }
  if (fs.readFileSync(path.join(caseDir, 'result.txt'), 'utf8') !==
      'sample-42\n') {
    throw new Error('Unexpected file output');
  }
  console.log('Node cwd/env test: PASS');
} finally {
  // Delete only the root just created by mkdtempSync.
  fs.rmSync(root, { recursive: true, force: true });
}
```

This example targets **modern Node.js** with `fs.rmSync`. `spawnSync` is straightforward to illustrate, though it blocks the event loop; Node services typically use asynchronous `spawn` for long-running jobs.

### 12.2. Asynchronous calls must wait for completion

With `spawn()`, the caller must:

- Handle the `error` event if the child fails to spawn.
- Collect or forward stdout/stderr with bounds.
- Wait for the appropriate completion event and check the exit code/signal.
- Clean up the workspace only after all related processes and file handles have genuinely closed.

Do not treat a Promise resolving when **spawn starts** as proof that the script **finished and passed**. If the job spawns descendants, cleanup may require a process-tree management policy.

### 12.3. `shell: false` does not replace checking the executable

`spawn(executable, args, {cwd,env,shell:false})` avoids invoking a shell, yet the executable may still be resolved via `PATH` or have its own argument parser. In high-trust environments, pick a pinned path/version instead of untrusted user directories.

### 12.4. Go: `exec.Cmd.Dir` and `exec.Cmd.Env`

```go
package main

import (
    "os"
    "os/exec"
)

func main() {
    // Linux/Unix illustration: paths must exist in a real test.
    script := "/absolute/path/to/app.sh"
    workdir := "/absolute/path/to/test-case"

    cmd := exec.Command("/bin/sh", script)
    cmd.Dir = workdir
    cmd.Env = []string{
        "PATH=/usr/bin:/bin",
        "APP_MODE=test",
        "HOME=" + workdir,
        "LC_ALL=C",
        "TZ=UTC",
    }
    cmd.Stdin = nil
    cmd.Stdout = os.Stdout
    cmd.Stderr = os.Stderr
    if err := cmd.Run(); err != nil {
        os.Exit(1)
    }
}
```

`cmd.Dir` sets CWD and `cmd.Env` is the environment provided to the child. This is an API illustration, **not a complete harness**: real tests must distinguish spawn vs. exit errors, verify outputs, and clean up. If capturing output instead of printing to the terminal, never blindly print raw stderr that might hold secrets.

### 12.5. Java: `ProcessBuilder.directory` and `environment`

```java
import java.io.File;

class Example {
    static ProcessBuilder configure(String scriptPath, String workDir) {
        ProcessBuilder pb = new ProcessBuilder("/bin/sh", scriptPath);
        pb.directory(new File(workDir));
        pb.environment().clear();
        pb.environment().put("APP_MODE", "test");
        pb.environment().put("PATH", "/usr/bin:/bin");
        return pb;
    }
}
```

This only **configures the process** without calling `pb.start()`. In real usage, read/consume stdout and stderr in a deadlock-free manner, wait for exit, and close resources.

### 12.6. .NET: `ProcessStartInfo.WorkingDirectory`

In modern C#/.NET:

```csharp
using System;
using System.Diagnostics;

public static class Launcher
{
    public static int Run(string trustedExecutable, string scriptPath,
                          string workDir)
    {
        var psi = new ProcessStartInfo
        {
            FileName = trustedExecutable,
            UseShellExecute = false,
            WorkingDirectory = workDir
        };
        psi.ArgumentList.Add(scriptPath);
        psi.Environment.Clear();
        psi.Environment["APP_MODE"] = "test";
        psi.Environment["PATH"] = "/usr/bin:/bin";

        using var child = Process.Start(psi)
            ?? throw new InvalidOperationException("Could not start");
        child.WaitForExit();
        return child.ExitCode;
    }
}
```

This is a **Linux/Unix pattern** with `PATH=/usr/bin:/bin`. On Windows, supply appropriate platform environment variables and executables/interpreters. `UseShellExecute=false` avoids an implicit shell launcher; `ArgumentList` belongs to modern .NET, so do not assume legacy .NET Framework versions support it identically.

### 12.7. Common rule across languages

```text
executable = approved_interpreter_or_binary
args       = [script_path, arg1, arg2, ...]
cwd        = isolated_case_directory
env        = reviewed_environment_map
stdin      = controlled_fixture_or_closed
stdout     = captured_or_streamed_with_limit
stderr     = captured_or_streamed_with_limit
timeout    = finite_deadline
result     = exit_status + outputs + side_effects
```

When an API supports `cwd` and `env`, **you do not need to construct a command string with `cd`, `set`, or `export`** to achieve those two effects.

## 13. CI/CD: defining a job's environment and working directory

CI runners come with a default working directory, platform-supplied environment variables, and a step shell/interpreter. **Do not rely on developers running tests from the repository root**: CI may run in a different working directory or a different image.

### 13.1. Setting working directory per step

Example GitHub Actions-style YAML structure:

```yaml
jobs:
  demo-tests:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run script fixture tests
        working-directory: ./scripts
        shell: bash
        env:
          APP_MODE: test
          LC_ALL: C
          TZ: UTC
        run: |
          ./test-app.sh "$PWD/app.sh"
```

This **selects a working directory and a few variables**, yet does not guarantee a completely clean environment: the runner can still supply extra CI variables, `PATH`, tokens, or configurations. When a test requires the fewest variables possible, the inner harness should construct a **dedicated child environment**, such as via `env -i` or a spawn API.

**This example will not run out of the box** if the repository lacks those two scripts in `scripts/` or lacks execute permissions. When you do not want to depend on the executable bit yet, invoke `/bin/sh ./test-app.sh "$PWD/app.sh"` on a Unix runner with POSIX `sh`.

### 13.2. Do not put real secrets into test logic

Environment tests should use **dummy values** like `APP_MODE=test`, `DEMO_API_KEY=not-a-real-secret`. If a script must verify behavior with credentials, separate:

- **Unit test:** fake values; no network.
- **Integration test:** tightly scoped credentials against a test account/service, never printed to logs.
- **Production smoke test:** dedicated access controls and auditing.

Just because CI allows `env: API_KEY: ...` does not mean every test should receive that key.

### 13.3. Step shell affects semantics

`shell: bash` and `shell: pwsh` do not share syntax:

| Item | Bash step | PowerShell step |
| --- | --- | --- |
| Read env | `$APP_MODE` | `$env:APP_MODE` |
| Change CWD | `cd "$dir"` | `Set-Location -LiteralPath $dir` |
| Check file | `[ -f "$file" ]` | `Test-Path -LiteralPath $file -PathType Leaf` |
| Exit nonzero | `exit 2` | `exit 2` |
| Arrays | `args=(...)` | `$args = @(...)` |
| Quoting | POSIX/Bash rules | PowerShell rules |

Do not drop a Bash script containing `export` and `[[ ... ]]` straight into a PowerShell step without rewriting its syntax and contract.

### 13.4. A job's `working-directory` does not change every service's CWD

CI may execute:

- A step directly on the runner.
- A process inside a Docker container.
- A command sent over SSH.
- A Pod in Kubernetes.

The **runner step's** working directory does not guarantee the CWD of a **process inside a container or on a remote machine**. When calling `docker run` from CI, set the working directory **inside the container** using Docker semantics; when calling `ssh`, control CWD **on the remote host**.

### 13.5. Pin tool and image versions

Even with deterministic environment and CWD, the toolchain can differ:

- Bash 3.2 vs. Bash 5.
- PowerShell 5.1 vs. PowerShell 7.
- Python/Node runtime versions.
- GNU, BSD, or BusyBox `grep`, `sed`, `find`.
- Locales supported on the runner.

A reproducible test must **document or pin the interpreter, toolchain, and image** per policy. `PATH=/usr/bin:/bin` only determines where executables are looked up; **it does not pin versions**.

### 13.6. Do not infer environment errors from an aggregate CI exit code

If a step runs:

```sh
test-command
printf 'done\n'
```

then, depending on shell options/wrappers and error handling, the step's status may differ from `test-command`'s status. The test runner must capture **the exit code of the script under test** rather than letting a trailing `echo`/`printf` mask a failure.

In CI environments with preset shell flags, verify the exact execution mode; do not guess whether the runner enables or disables `set -e` or `pipefail`.

### 13.7. Parallel jobs need separate workspaces

Two jobs both writing `result.txt` in a shared working directory will race. Give **each job/case its own directory**, avoiding paths based solely on timestamps or PIDs when strong collision resistance is needed.

Artifacts and caches should also be keyed by job/run/platform when appropriate; never let job A read leftover files from job B and report PASS.

## 14. Docker/containers: setting `WORKDIR`, `--workdir`, and `-e` at the right layer

In Docker there are at least two distinct filesystems/CWDs:

- The CWD of the shell/CLI **on the host or runner**.
- The CWD of the **process running inside the container**.

A host path can be mounted into the container, yet the two sides **do not share path rules or CWD** unless configured.

### 14.1. Dockerfile `WORKDIR` sets the default

```dockerfile
FROM alpine:3
WORKDIR /work
COPY app.sh /usr/local/bin/app.sh
CMD ["/bin/sh", "/usr/local/bin/app.sh"]
```

When the image is built and the container runs without overrides, `WORKDIR /work` sets the default working directory for the runtime command, as well as affecting subsequent Dockerfile instructions per Docker semantics.

**What is still missing:** `/work/input.txt` must actually exist, and `APP_MODE` must be supplied. Setting `WORKDIR` in an image **does not automatically provide fixtures or environment variables**.

### 14.2. Overriding the working directory on `docker run`

Assuming an image `demo-app` has been built:

```sh
docker run --rm \
    --workdir /work \
    --env APP_MODE=test \
    demo-app
```

`--workdir` sets CWD **inside the container**, and `--env` passes the specified environment variable to the container process per the runtime contract.

The image must contain the executables and fixtures the script needs. For tests reading `input.txt`, supply the fixture via build context, a volume, or controlled copying; do not assume host files automatically appear in the container.

### 14.3. Bind mounts are a security and reproducibility decision

Suppose the test runner has `/home/runner/cases/case01` and wants to mount it into the container at `/work`:

```sh
# Example only on a Linux host with a verified Docker context.
docker run --rm \
    --mount type=bind,source=/home/runner/cases/case01,target=/work \
    --workdir /work \
    --env APP_MODE=test \
    demo-app
```

Requirements:

- The host path must exist and belong to a permitted test workspace.
- The Docker daemon/context must have permission to access the mount source.
- The container must have appropriate read/write permissions.
- Tests must not mount user/production data just to obtain `input.txt`.

If the Docker daemon runs **on another machine**, the bind mount source is resolved on **the daemon's host**, not automatically on the laptop typing the Docker CLI command.

### 14.4. Using `docker exec -w` only creates an extra process

A running container can be inspected via:

```sh
docker exec \
    --workdir /work \
    --env APP_MODE=test \
    demo-container \
    /bin/sh /usr/local/bin/app.sh
```

Depending on the Docker CLI/runtime version, `--workdir`/`--env` for an exec'd process affects only **that additional invocation**. It does not rewrite the Dockerfile, alter PID 1's environment, or change the container's startup config.

Do not treat a passing `docker exec` as proof that the PID 1 service itself received the same env/CWD.

### 14.5. `docker run` does not automatically insert a shell to parse operators

```sh
docker run --rm alpine:3 sh -c 'pwd && printf "ok\n"'
```

Here you **explicitly invoke `sh -c`**. If you want to run an executable directly, pass the executable and arguments separately; never concatenate untrusted paths into a shell string just to change CWD. Docker already has `--workdir`.

### 14.6. Compose `working_dir` and `environment`

Structural example:

```yaml
services:
  demo-test:
    image: demo-app
    working_dir: /work
    environment:
      APP_MODE: test
      LC_ALL: C
```

`working_dir` and `environment` belong to **the service/container configuration**, not the CWD and environment of the terminal invoking `docker compose`.

Compose has its own variable interpolation rules from host environment/project config; do not assume a `.env` file automatically passes **every** variable into the container, and do not print raw `docker compose config` when it may contain secrets.

### 14.7. Containers without a shell

Distroless/scratch images may lack `/bin/sh`. In that case, test commands like `sh -c 'cd /work && ...'` cannot run.

Set `WORKDIR`/`--workdir` in the runtime/manifest and invoke the executable directly. For shell-less images, tests can still use **an executable designed to accept explicit paths/env**, without installing a shell into a production image.

## 15. Kubernetes, SSH, and remote environments

### 15.1. Kubernetes `workingDir` and `env`

A Pod spec can define:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: demo-test
spec:
  restartPolicy: Never
  containers:
    - name: demo
      image: demo-app
      workingDir: /work
      env:
        - name: APP_MODE
          value: "test"
        - name: LC_ALL
          value: "C"
```

Here `workingDir` is the container process's CWD when launched by the runtime; `env` sets the container's environment per Kubernetes semantics. Fixtures must still reside in the container filesystem or an appropriate volume.

Do not create this Pod on a production cluster just to test; use a dedicated test namespace/permissions, quotas, and trusted images.

### 15.2. `kubectl exec` and limitations on setting CWD

Unlike Docker CLI's `docker exec --workdir`, `kubectl exec` does not have a universal CWD option guaranteed across all versions. If the image has a shell:

```sh
kubectl exec demo-test -- sh -c '
  cd /work || exit 90
  APP_MODE=test /bin/sh /usr/local/bin/app.sh
'
```

However, this sets CWD/environment only for **the additional exec invocation**, without altering the Pod's startup `workingDir`/`env` configuration. If the image has no shell, prefer setting them directly in the Pod spec and using application-level tests.

### 15.3. SSH from a host to a remote machine

A command like:

```sh
ssh test-host '/bin/sh /opt/project/job.sh'
```

executes on the **remote machine**, where CWD may be the remote user's home directory or a location dictated by the SSH server/config. Do not assume the laptop's CWD is forwarded over SSH.

If you need to set CWD in the remote shell:

```sh
ssh test-host '
    cd /opt/project/test-workspace || exit 90
    APP_MODE=test /bin/sh /opt/project/job.sh
'
```

This pattern is only for **an authenticated host, a POSIX-compatible remote shell, and a provisioned test workspace**. It can still inherit remote environment variables beyond `APP_MODE`.

For stronger isolation, keep a fixed test script on the remote host and pass **parameters/fixtures over a data channel**, rather than building a remote shell command by concatenating user-provided paths.

### 15.4. Remote command strings carry multi-layer quoting risks

When a command travels from a host Bash shell over SSH to a remote shell, there are **at least two shell parsers**. A value properly quoted for the host shell is not necessarily properly quoted for the target shell.

For environment/CWD tests:

- Avoid concatenating `"cd " + user_dir + " && ..."`.
- Use reviewed remote scripts and fixed workspaces.
- Pass arguments via supported separated mechanisms or a stdin protocol.
- Check the output/exit of **the remote command**, distinguishing SSH transport errors.

You do not need to create shell injection just to test a script in a remote CWD.

### 15.5. Connection errors differ from script errors

If a Docker/Kubernetes/SSH client fails to connect, the target script may **never have run**. Do not report "script exited 1 because `APP_MODE` is missing" when `kubectl` actually lacked permissions or SSH authentication failed.

A remote test system should classify:

```text
LAUNCH_FAILED       <- failed to spawn/reach target
SCRIPT_EXIT_NONZERO  <- real script ran and returned nonzero
SCRIPT_EXIT_ZERO     <- script returned 0
RESULT_INVALID       <- script returned 0 but output is wrong
TIMED_OUT_OR_UNKNOWN <- insufficient evidence of remote state
```

### 15.6. Disconnection does not prove the child stopped

When an SSH/API client drops connection, the remote process may keep running or be affected depending on session/TTY/runtime rules. For side-effecting jobs, do not unconditionally retry just because the client reported a timeout.

Use job IDs/attempt IDs, idempotency, and independent status-query mechanisms if testing long-running tasks or remote publishing.

### 15.7. A script "succeeding" in a container does not prove portability

A container image pins the shell, toolchain, and locale, so tests can be stable in that image while behaving differently on Windows, macOS, or another Linux distribution.

If the product aims to support **multiple platforms**, run a dedicated test matrix for each OS/shell/version. Never run `env -i` on a single image and claim the script is portable everywhere.

## 16. Designing a test matrix to uncover hidden dependencies

A single run with the right CWD and environment is not enough to prove a script behaves reliably under common failure conditions. You need **negative tests** and **boundary tests**.

### 16.1. Environment variable matrix

| Case | APP_MODE | PATH | HOME/TMPDIR | Expected |
| --- | --- | --- | --- | --- |
| E1 | `test` | Valid | Case-specific | Succeeds |
| E2 | Unset | Valid | Case-specific | Returns mode error per contract |
| E3 | Empty string | Valid | Case-specific | Returns mode error |
| E4 | `prod` | Valid | Case-specific | Does not run test branch |
| E5 | `TEST` | Valid | Case-specific | Per app's case-sensitivity policy |
| E6 | `test` | Omit `cat` from lookup path | Case-specific | Command-not-found or shell-specific error |
| E7 | `test` | Directory with colliding binary name | Case-specific | Tests binary identity/allowlist |
| E8 | `test` | Valid | Different HOME | Does not read real user config |
| E9 | `test` | Valid | Unwritable TMPDIR | Handles temp errors properly |
| E10 | `test` | Valid | Missing HOME | Fails cleanly if app requires HOME |

Not every script needs all 10 cases. Select based on **which environment variables the script actually consumes**.

### 16.2. CWD and filesystem matrix

| Case | CWD | Input file | What to verify |
| --- | --- | --- | --- |
| D1 | Normal test root | Present | Succeeds |
| D2 | Test root containing spaces | Present | Proper quoting |
| D3 | Test root containing Unicode | Present | Encoding/path handling |
| D4 | CWD different from script directory | Present | No dependency on source location |
| D5 | CWD missing input | Absent | Proper error code, no output created |
| D6 | CWD has stale unused input | Wrong content | Test does not pass via old fixture |
| D7 | Unwritable CWD | Present | Reports write error; modifies nothing outside test |
| D8 | CWD existed then moved/deleted pre-spawn | N/A | Distinguishes launch failure |
| D9 | CWD resolved through symlink | Present | Path resolution rules per contract |
| D10 | Two cases run concurrently | Each has input | No race or overwriting results |

When testing permissions, never alter real user folders; use **a test-owned demo directory** or dedicated sandbox and restore permissions after the test. On Windows, ACLs differ from POSIX mode bits.

### 16.3. Shell/runtime matrix

| Platform | Interpreter | Risks to verify |
| --- | --- | --- |
| Linux | `/bin/sh` | POSIX syntax, symlink to dash/BusyBox/other |
| Linux | Bash | Arrays, `[[ ]]`, startup files |
| macOS | Built-in Bash | Version may be older than Linux CI |
| Windows | CMD | `%VAR%`, delayed expansion, paths/drives |
| Windows | PowerShell 5.1 | .NET Framework, native argument passing |
| Windows/Linux/macOS | PowerShell 7 | `pwsh`, environment, and .NET versions |
| Minimal container | Direct binary exec, no shell | Shell utilities may not exist |
| CI runner | Job-declared shell | Runner-managed CWD/env/profile |

The goal is not "every script runs on every shell"; rather, **declare supported platforms explicitly and test that exact set**.

### 16.4. Testing environment variables does not mean testing real secrets

If a script uses `API_TOKEN`, a unit test should use:

```text
API_TOKEN=DEMO_NOT_A_REAL_CREDENTIAL
```

and assert that the script **does not print the token** to stdout, stderr, or output files. Only dedicated integration tests should use real secrets with narrow scope and controlled logging.

Do not commit production tokens into fixtures, test snapshots, or `.env.test` files.

### 16.5. Locale, timezone, and Unicode characters

Two useful cases:

- **Deterministic ASCII:** `LC_ALL=C`, `TZ=UTC` when testing normal bytes/sorting.
- **Unicode support:** a runtime-supported UTF-8 locale; fixtures containing Vietnamese text or Unicode filenames.

If app output includes the current time, a **mock clock** is needed; `TZ=UTC` is only part of the contract.

### 16.6. Run order and side-effect testing

If T2 ("missing mode") runs after T1 in the same directory, `result.txt` may remain from T1. Therefore:

- Each test uses a **new directory**.
- Initialize fixtures before spawning.
- Assert the output file **does not exist before running**.
- Assert no files are created outside the contract.
- Clean up after the test, even on assertion failures, within the limits of process cleanup.

### 16.7. Parallel runs must avoid mutable global state

Do not do:

```python
# Unsuitable for tests running in parallel in one process:
# os.chdir(case_dir)
# os.environ["APP_MODE"] = "test"
# run_async_tasks()
```

`os.chdir()` changes the CWD **of the current process**; multiple threads/tasks in the same process will observe that change. `os.environ` is also shared process-wide state, not thread-local.

Prefer:

```python
subprocess.run(
    [trusted_executable, script_path],
    cwd=case_dir,
    env=case_environment,
    check=False,
)
```

Each child receives its own invocation-scoped environment and CWD, avoiding races from the parent repeatedly calling `chdir`/`setenv` while spawning children.

### 16.8. Random seeds, clocks, file order, and network

Even with CWD and environment fixed, tests can still vary due to:

- Unseeded random number generators.
- System clock/timezone/DST.
- Unspecified directory traversal order.
- Network dependencies and DNS.
- Temporary file names.
- Concurrent processes.
- System command and library versions.
- Cache/config residing outside the overridden `HOME`.

**This lesson focuses on CWD and environment**, but test documentation must note remaining sources of nondeterminism. When strict hermeticity is required, mock clocks/networks, pin images/toolchains, and enforce additional filesystem/permission controls.

### 16.9. Do not test by breaking the real environment

There is no need to:

- Edit `~/.bashrc` or User/Machine registry env to "simulate a missing variable".
- Delete real files to simulate missing input.
- Permanently modify the system `PATH`.
- Disable security policies or run as Administrator/root to test permissions.
- Kill a production process to test cleanup.

All of these scenarios can be **simulated inside a child process, sandbox, or test VM** without damaging your workstation state.

## 17. Diagnosing failures with controlled environment and CWD

### 17.1. Symptoms and hypotheses table

| Symptom | Possible cause | Verification step |
| --- | --- | --- |
| Passes in terminal, fails in CI | Different environment/CWD/toolchain | Record launcher contract without dumping secrets |
| `input.txt not found` | Wrong CWD | Verify actual process CWD |
| Script path exists yet file not found | Relative path uses wrong directory | Distinguish script directory from CWD |
| `cat: not found` | `PATH` missing entries or tool absent in image | Pin tool or appropriate `PATH` |
| Passes on macOS, fails on Linux | BSD/GNU/tool/shell/locale differences | Test per supported platform |
| CMD sees variable in terminal, task does not | Task's process environment differs | Probe inside actual Task Scheduler context |
| Bash sees variable, Python child does not | Unexported variable or custom env | Check child inheritance |
| `env -i` breaks script immediately | Required platform variables stripped | Add OS/runtime-specific allowlist entries |
| PowerShell `Push-Location` leaves shell in wrong dir | `Pop-Location` skipped on error | Use `try/finally` or a child process |
| CWD with spaces breaks `cd` | Unquoted argument | Use `cd "$dir"` |
| CMD runs on wrong drive | CWD/drive context not switched properly | Use `pushd`/`cd /d` properly |
| `HOME` points to real user | Test inherited overly broad env | Create dedicated `HOME` under test root |
| `TMPDIR` points to unwritable path | Temp path not prepared | Create directory with right permissions |
| `LC_ALL=C` breaks Unicode tests | Locale/encoding mismatch | Add UTF-8 case |
| `TZ=UTC` yet timestamps differ | Real clock is still ticking | Fake clock or tolerance-based matching |
| Result file holds stale content | Fixture not reset | Fresh directory per case |
| Concurrent test runs corrupt output | Shared CWD/result filename | Per-case/attempt workspace |
| Process exits 0 yet output is wrong | Test checks status only | Assert file/stdout contents |
| Probe returns nonzero yet script never ran | Spawn/transport error | Distinguish `LAUNCH_FAILED` from `SCRIPT_FAILED` |
| Docker `--workdir` differs from CI `working-directory` | Two distinct processes/layers | Set CWD explicitly inside container |
| `kubectl exec` passes, Pod startup fails | Exec creates a separate process | Inspect Pod command/`workingDir`/`env` |
| SSH command reads different config | Different remote account/profile/CWD | Fixed script and remote test workspace |
| CI log leaks token | Xtrace/env dump/verbose logging | Never print secrets; rotate if exposed |
| Test times out yet child keeps running | Killed only direct process | Process tree/supervisor cleanup |
| Error messages change language | Unpinned locale | Pin locale or assert error codes |
| `rm -rf` deletes wrong path | Cleanup uses unverified input | Delete only test-created directories with guards |
| Script resolves fake executable | `PATH` contains untrusted dir | Use trusted absolute executable |
| Minimal container lacks `sh` | No interpreter installed | Run executable directly or use test image |
| File written elsewhere yet test passes | Checking stale output | Assert path/side effects inside sandbox |

### 17.2. Eight-step investigation workflow

1. **Identify the process under test:** executable, interpreter, script path, version.
2. **Identify actual CWD:** what working directory did the launcher provide?
3. **Identify actual environment passed to child:** check only necessary names; do not print secret values.
4. **Identify fixtures:** where are input files, who owns them, are they reset per case?
5. **Separate spawn errors from script errors:** was the child even created, and who returned the exit code?
6. **Capture status and output per contract:** do stdout/stderr contain sensitive data needing redaction?
7. **Reproduce a minimal case in a sandbox:** do not alter user profiles, system `PATH`, or production environments.
8. **Fix the right layer:** script, launcher, CI job, container manifest, or remote SSH wrapper; add a regression test.

### 17.3. Checking "does the child environment have variable X?"

Do not run `env`/`printenv` and send it to logs. A probe can simply print:

```text
APP_MODE: PRESENT
SERVICE_TOKEN: MISSING
HOME: PRESENT
configuration_status: FAILED
```

In environments with secrets, **variable names themselves can be sensitive**. Use approved config labels/codes and avoid printing raw values, hashes, lengths, or prefixes of credentials unnecessarily.

### 17.4. Diagnosing with a small known executable

To confirm CWD and arguments, you can use **a demo program that prints only statuses/labels** instead of a tool reading secrets. For example, a Python child can self-check:

```python
from pathlib import Path
import os

assert Path("input.txt").is_file()
assert os.environ.get("APP_MODE") == "test"
print("context_check: PASSED")
```

Running this snippet with the same launcher's `cwd/env` catches mismatches before running a large script. **However, a passing probe test does not mean all side effects of the real script are right.**

### 17.5. Reports should enable reproduction without secrets

A structured report:

```yaml
case_id: T4
runner_platform: linux
interpreter: /bin/sh
working_directory: isolated-case
environment_profile: minimal-test
input_fixture: absent
expected_exit: 3
actual_exit: 3
result: PASS
secrets_redacted: true
```

This is **illustrative data**, not real machine output. Record statuses and fixture IDs rather than exporting full environments or private absolute paths to shared artifacts.

### 17.6. Mistake: "fixing" a test error by changing everything at once

If a script fails solely because of CWD, do not simultaneously swap the shell, `PATH`, Python version, and Docker image. Doing so destroys your ability to identify **the root cause**.

Good methodology **changes one condition at a time**, re-runs both success and negative tests, and keeps a regression test matching the discovered cause.

## 18. Lab: designing independent tests without altering the real machine

The following exercises target **dedicated test environments** using dummy data only. Do not use production folders, do not edit shell profiles, User/Machine environments, or system-wide `PATH`.

### 18.1. Exercise A — Same script, two working directories

**Prompt:** `app.sh` lives in `scripts/`, while fixture `input.txt` lives in `case-a`. You have two invocations:

```sh
# Case A: run from the project directory:
/bin/sh ./scripts/app.sh

# Case B: run from the fixture directory:
(
    cd ./case-a || exit 90
    /bin/sh /absolute/project/scripts/app.sh
)
```

**Question:** Given the same script source, where is `./input.txt` looked up?

**Answer:** Case A looks in the calling shell's CWD (the project directory); Case B looks in `case-a`. The directory containing the script does not become CWD automatically. To run the test accurately, specify **the working directory matching the contract**.

### 18.2. Exercise B — `env -i` and missing variables

With `app.sh` from Section 6:

```sh
(
    cd "$case_dir" || exit 90
    env -i PATH=/usr/bin:/bin HOME="$case_dir" \
        /bin/sh "$script_path"
)
```

**Assume** `case_dir` already has `input.txt` and `APP_MODE` is absent from the supplied environment.

**Answer:** The script returns code `2` per the example contract, because `APP_MODE=test` is not satisfied. The result does not depend on any `APP_MODE` accidentally present in the parent terminal, provided `env -i` operates under the stated semantics.

### 18.3. Exercise C — Test case with spaces

Design a fixture directory:

```text
test-root/
  case with spaces/
    input.txt
```

Sequence:

1. Create root using the runner's temp-directory API.
2. Create `case with spaces`.
3. Pass CWD as **a single separate value**.
4. Use `cd "$case_dir"` in shell or `cwd=case_dir` in Python.
5. Verify the result file belongs to the right case.

**Answer:** Paths containing spaces must be preserved as **one argument**, never concatenated into a shell command string or passed to an unquoted `cd $case_dir`.

### 18.4. Exercise D — A false PASS caused by a leftover file

A test only checks:

```sh
test -f result.txt
```

The working directory already contains a `result.txt` from a previous run, and the script just failed.

**Answer:** The test produces a **false positive**. Create a fresh case directory, verify the result file does not exist beforehand, check the exit status, **and** compare output contents.

### 18.5. Exercise E — Independent tests running in parallel

Suppose two tests A and B run concurrently in one Python test runner. A calls `os.chdir(path_A)` and B calls `os.chdir(path_B)` before invoking a script.

**Answer:** `os.chdir` mutates the CWD **of the shared Python process**, so the two tests can race when running concurrently. Each test should spawn its own child via `subprocess.run(..., cwd=path_A, env=env_A)` (and similarly for B); do not mutate global CWD to control multiple children.

### 18.6. Exercise F — `HOME` causing unexpected test changes

A CLI reads config from `$HOME/.config/tool/config.yml`. On the developer's laptop, that file exists; in CI, it does not.

**Answer:** The test has a **hidden dependency on personal `HOME`**. Point `HOME` to a test-specific directory and create a fixture config (if required by the contract), or pass an explicit config path. Never read or copy production config files into tests.

### 18.7. Exercise G — `PATH` lacking a required executable

With `app.sh` calling `cat`, the runner configures a `PATH` that cannot find `cat`.

**Answer:** The script can fail during command resolution even though CWD and `APP_MODE` are valid. Test a valid `PATH` environment or use a verified absolute executable. Never modify system `PATH` permanently; configure only the **child environment**.

### 18.8. Exercise H — Locale causing different output

A script uses `sort` to sort names with diacritics. Testing on machine A with `LC_ALL=C` and machine B with a UTF-8 locale yields different orders.

**Answer:** Locale is an input. If the test requires deterministic byte ordering, pin the appropriate locale; if it requires linguistic sorting, test under the exact supported locale. Do not use `LC_ALL=C` as a guarantee for all Unicode cases.

### 18.9. Exercise I — `TZ` does not freeze time

A test creates a filename containing the current date/time while setting only `TZ=UTC`.

**Answer:** The timezone is fixed, yet **the clock still ticks**. Inject a fake timestamp or use a fake-clock API so outputs repeat identically.

### 18.10. Exercise J — stderr and exit code

A script returns code 3 and writes `input: missing` to stderr. Yet the harness runs:

```sh
/bin/sh "$script_path"
printf 'after\n'
echo "exit code=$?"
```

**Answer:** `$?` after `printf`/`echo` is no longer the script's status. Save it immediately:

```sh
/bin/sh "$script_path"
rc=$?
printf 'script exit=%s\n' "$rc"
```

When testing under `set -e`, use `if ...; then ...; else rc=$?; ... fi` or another construct so negative tests do not abort the harness before assertions run.

### 18.11. Exercise K — Container has a different working directory than the runner

In CI, the step has CWD `/home/runner/project`, while `docker run` starts the image in `/` by default. The container script reads `./input.txt`.

**Answer:** The host runner's CWD is not passed automatically into the container. Use `--workdir /work` or `WORKDIR /work`, and supply fixtures inside the container filesystem. Mounts or copied inputs must also have proper permissions and match the Docker daemon's host.

### 18.12. Exercise L — Distinguishing remote transport errors

A runner calls SSH to execute a script on a test server. SSH authentication fails and returns nonzero.

**Answer:** The script **may never have started**. The test framework should report **`LAUNCH_FAILED`/`TRANSPORT_ERROR`**, not assume the script exited for "missing `APP_MODE`". Validate output contracts only when there is evidence the remote process actually launched.

### 18.13. Exercise M — Verifying a dummy secret is not printed

Create a test variable:

```text
DEMO_TOKEN=CANARY_VALUE_NOT_REAL
```

Run the demo script and assert:

- `CANARY_VALUE_NOT_REAL` does not appear in stdout.
- It does not appear in stderr.
- It does not appear in any retained artifacts.

**Answer:** This is a **logging regression check**, not a guarantee that secrets cannot leak through other channels such as xtrace, process arguments, or crash dumps. Do not use production tokens.

### 18.14. Exercise N — Cleanup when a test fails

A harness creates `/tmp/test-unique-xyz` and then an assertion fails. Should `rm -rf` simply sit on the last line of the script?

**Answer:** No. The last line may never run if the script exits early. Use `trap 0`/`finally` for handled exit paths, cleaning only **directories created and verified by the test**. Crashes/kills still need separate reclamation/reaper logic; never run recursive deletion on unverified user paths.

### 18.15. Exercise O — Designing a minimal test matrix

Given a script requiring `APP_MODE=test` and `input.txt` in CWD, producing `result.txt` in CWD.

**Sample answer:**

| ID | CWD | APP_MODE | Input | Expected code |
| --- | --- | --- | --- | --- |
| 01 | Fresh case | `test` | Present | 0 |
| 02 | Fresh case | Unset | Present | 2 |
| 03 | Fresh case | `prod` | Present | 2 |
| 04 | Fresh case | `test` | Missing | 3 |
| 05 | Directory with spaces | `test` | Present | 0 |

For each case, verify `result.txt` has **the right contents in the right place**, not just the exit code.

## 19. Self-check exercises with answers

### Exercise A — CWD differs from script directory

**Question:** A script is at `/srv/app/bin/process.sh` and invoked with `/bin/sh /srv/app/bin/process.sh` from CWD `/tmp/case-a`. Where is `./input.txt` resolved?

**Answer:** In `/tmp/case-a`, because `./input.txt` is relative to the CWD of the shell process running the script. The source file's directory does not automatically become CWD.

### Exercise B — Why use a subshell with `cd`?

```sh
(
    cd "$test_dir" || exit 90
    /bin/sh "$script_path"
)
```

**Answer:** `cd` changes the subshell's CWD without permanently changing the parent shell's directory. This reduces interference between consecutive tests, though it does not block the child from accessing files outside the sandbox if OS permissions allow.

### Exercise C — Variable assigned inline before a command

```sh
APP_MODE=test /bin/sh "$script_path"
```

**Question:** Can we say the child's environment is completely clean?

**Answer:** No. The invocation sets/overrides `APP_MODE` for the launched process, yet many other variables may still be inherited from the launcher. Use an explicit mapping or `env -i` on supporting platforms to control more variables.

### Exercise D — `env -i` and `PATH`

A test runs:

```sh
env -i APP_MODE=test /bin/sh "$script_path"
```

The script calls the external command `cat` and fails to find it. Why?

**Answer:** The initial environment has no `PATH` because the test supplied only `APP_MODE`. Lookup behavior varies by shell, but scripts should not rely on out-of-contract defaults. Supply a valid `PATH` (or use a verified absolute tool path). Do not modify the system-wide `PATH`.

### Exercise E — Bash has a variable but the Python child does not

**Question:** `APP_MODE=test` is assigned in Bash without exporting; is a child Python process guaranteed to see it?

**Answer:** No. Unexported shell variables are normally not passed to child processes. Supply the variable via `APP_MODE=test python3 ...`, `export APP_MODE`, or the launcher's `env`, depending on the contract.

### Exercise F — Why avoid `os.chdir` in parallel tests?

**Answer:** `os.chdir` changes the CWD of **the entire Python process**, causing races among concurrent workers/threads/tests in that process. Use `subprocess.run(..., cwd=case_dir)` per child instead.

### Exercise G — Is `env=dict(os.environ)` a clean environment?

**Answer:** No. It copies the parent's environment, which may contain secrets, `PATH`/debug variables, and unrelated proxy configs. When tests need tight control, construct an allowlist map and include only the platform variables needed by the OS/executable.

### Exercise H — Does `LC_ALL=C` guarantee identical behavior for all Unicode?

**Answer:** No. The `C` locale can stabilize byte/ASCII tests, but does not represent Unicode handling or specific human-language locales. Add UTF-8 locale tests on runners that actually support them.

### Exercise I — Does `TZ=UTC` keep timestamps identical?

**Answer:** No. `TZ` controls timezone handling, not freezing the clock. For outputs depending on current time, use a fake/injected clock or assertions tailored to the requirement.

### Exercise J — What is `HOME` used for in testing?

A tool reads `~/.config/tool/settings.yml`. Tests pass on a laptop but fail in CI.

**Answer:** The tool depends on an unmanaged `HOME`/user config. Use a test-created `HOME`, supply an appropriate fixture config, or let the tool take an explicit config path. Never copy production secrets into tests.

### Exercise K — Does `TemporaryDirectory` guarantee cleanup after a crash?

**Answer:** No. It cleans up when the context exits along executable cleanup paths, not when a process is forcefully killed or loses power. CI/job workspaces need crash-recovery reclamation.

### Exercise L — Is a negative test returning nonzero a FAIL?

A script is designed to return code 2 if `APP_MODE` is missing. A test intentionally omits the variable and observes status 2.

**Answer:** This test **PASSES** if status 2 and side effects match the contract. The framework must match against expected status instead of treating exit 0 as the only passing outcome.

### Exercise M — Script status masked by `printf`

```sh
/bin/sh "$script_path"
printf 'finished\n'
echo "$?"
```

**Answer:** The final `$?` reflects `printf`'s status, not the script's. Save `rc=$?` **immediately after the script**, before running any other command; under `set -e`, use an explicit control check.

### Exercise N — Is checking file existence enough?

A test checks only `[ -f result.txt ]`, while the output remains from a previous run.

**Answer:** Insufficient. Create a fresh directory, verify the output file does not exist beforehand, and verify exit code, contents, and side effects. Leftover files cause false positives.

### Exercise O — `$PSScriptRoot` and `Get-Location`

A PowerShell script needs to read a config file placed **next to the script itself**, not in the caller's current directory. Which value should it use?

**Answer:** Typically `$PSScriptRoot` to locate the script's directory when run as a script file. `(Get-Location).Path` represents the PowerShell host's current location/CWD and may differ. Test with script directory and CWD distinct.

### Exercise P — `Push-Location` without `Pop-Location`

A PowerShell test script changes location, then throws an exception before restoring it.

**Answer:** The parent shell may remain in the new CWD. Use `try/finally` to call `Pop-Location`, or better, run a separate child process with `ProcessStartInfo.WorkingDirectory` when isolation is needed.

### Exercise Q — Does `setlocal` restore CWD in CMD?

**Answer:** Do not rely on `setlocal` to restore CWD. If using `pushd`, pair it with `popd` while the script still has a chance to run; since batch scripts can `exit` the whole process, test launchers should choose an appropriate lifecycle boundary.

### Exercise R — CWD on the Docker host vs. inside the container

**Question:** A CI step runs from `/home/runner/project`. Will `docker run image script` run with that same CWD inside the container?

**Answer:** No. The container uses its default `WORKDIR` or `--workdir`/runtime config. Host paths do not appear inside the container unless supplied/mounted. Set CWD and fixtures **at the container layer**.

### Exercise S — SSH connection failure: did the script return code 255?

An SSH call fails to connect. The runner logs "script returned code 255, wrong output".

**Answer:** You cannot claim the script ran; that is a **client/transport or launcher error**. Classify failures to launch the remote process separately from exit codes returned by an executed script.

### Exercise T — Designing a harness for a reproducible shell job

**Requirement:** A job reads relative `input.txt`, requires `APP_MODE=test`, and creates `result.txt`; it must run from local Bash and Linux CI. List at least six controls.

**Sample answer:**

1. Pick a pinned/supported interpreter, such as `/bin/sh` with POSIX syntax.
2. Specify the script using a **trusted absolute path**.
3. Create a **dedicated directory per case** via a proper temp-creation API.
4. Launch the child with an explicit CWD, never mutating a shared CWD across tests.
5. Supply an explicit environment: `APP_MODE=test`, `PATH`, `HOME`/`TMPDIR`, locale/timezone per contract.
6. Do not inherit unnecessary production secrets.
7. Create fixture `input.txt` in the case's CWD, ensuring `result.txt` does not exist yet.
8. Capture status immediately; compare output contents by bytes or schema.
9. Test missing-mode/missing-input cases and directory names containing spaces.
10. Distinguish spawn/transport failures, timeouts, and nonzero exits.
11. Clean up only the test-created directory via trap/finally; provide crash recovery.
12. Pin/record toolchain and CI runner versions; never claim `env -i` provides full OS isolation.

### 19.1. Connecting questions

1. **Can you reproduce the child invocation using its exact executable, argv, cwd, and environment?**
2. **If two tests run concurrently, is any state accidentally shared?**
3. **If a process fails to spawn, does the harness distinguish that from a script that ran and returned nonzero?**
4. **If an output file exists from a prior run, can the test produce a false PASS?**
5. **If CI logs are shared, could any sensitive variables be printed accidentally?**

A strong test suite does not merely contain many assertions; it **properly controls the exact conditions those assertions depend on**.

## 20. Operational checklist: know environment and CWD on every run

### 20.1. Before running tests

- **Scope:** Is the script an exercise/test or an operation with real side effects?
- **Executable:** Which interpreter/binary and version is invoked, and is its path trusted?
- **Script path:** Is it a verified absolute path or a caller-dependent relative path?
- **CWD:** What specific working directory is given to the child?
- **Script directory:** Does the script distinguish CWD from its source file location?
- **Arguments:** Are they passed as an array/argv rather than concatenated into a shell string with untrusted input?
- **Environment:** Is there an allowlist map with only the needed variables?
- **PATH:** Are child tools resolved to the right versions/paths?
- **HOME/TMPDIR:** Do they point to the test workspace instead of reading real user config?
- **Locale/TZ:** Are they chosen to match output and Unicode requirements?
- **Umask/permissions:** Do OS attributes beyond environment variables need control?
- **Secrets:** Are production credentials excluded from tests?

### 20.2. When setting up fixtures

- **Test root:** Created via a dedicated directory primitive in an allowed location?
- **Paths:** Properly quoted for Bash/PowerShell/CMD and the target OS?
- **Input:** Written by the test with known contents, encoding, and line endings?
- **Output:** Verified absent beforehand to prevent false positives?
- **Ownership:** Only files owned by the test are written or deleted?
- **Case isolation:** Does each case have its own directory/home/tmp as needed?
- **Concurrency:** Could concurrent cases overwrite one another's files?
- **Permission tests:** Real folder permissions left untouched?
- **Expected state:** Output, exit code, and stderr defined before spawning?

### 20.3. At launch

- **New process:** Prefer spawning a child with explicit `cwd` and `env`?
- **Host vs. child:** Is the launcher's CWD/environment kept distinct from the target process's?
- **Shell mode:** Is the script executed by `/bin/sh`, Bash, `pwsh`, or CMD per contract?
- **Startup files:** Any unwanted profiles/`BASH_ENV`/module configs eliminated?
- **Stdin:** Closed, fixture-backed, or streamed explicitly; will not hang waiting on input?
- **TTY:** Avoided pseudo-TTY for JSON/stdout requiring exact parsing?
- **Timeout:** Finite deadline and classification distinguishing timeout from nonzero exit?
- **Child tree:** Mechanism to stop descendants if the script spawns background jobs?
- **Remote:** Correct target context, namespace, daemon, or SSH host?
- **Privileges:** Test avoids root/Administrator unless specifically required?

### 20.4. During verification

- **Exit code:** Captured directly from the child without being overwritten by the next command?
- **Spawn status:** Distinguishes failure to launch from script-returned error?
- **Stdout:** Matched against contract and encoding?
- **Stderr:** Checked/redacted on test failure?
- **Files:** Output exists **in the right CWD** with the right contents?
- **No stale files:** Verified the result is not an artifact from an earlier case?
- **Negative tests:** Unset/invalid mode, missing input, and wrong CWD covered?
- **Portability:** Platforms, shells, and locales covered within the supported matrix?
- **No secret leaks:** Logs/artifacts contain no canaries or credentials?
- **Evidence:** Case ID, toolchain/version, and status recorded safely?

### 20.5. After testing

- **Cleanup:** Removes only the test root created by this job?
- **Error reporting:** Cleanup failures reported without masking the original error?
- **Crash recovery:** Orphaned workspaces after kill/power loss reclaimed by a mechanism?
- **Logs:** Appropriate retention and access permissions configured?
- **Parent state:** Terminal/user session free of unintended CWD or export changes?
- **Artifacts:** Retain only permitted data, never files holding secrets?
- **Regression:** Regression test added whenever a hidden dependency is found?
- **Documentation:** Document which conditions are pinned and which still depend on the OS?

### 20.6. Quick-reference table by environment

| Environment | How to set CWD | How to set environment | Key reminders |
| --- | --- | --- | --- |
| POSIX `sh` | `(cd "$dir" && command)` | `VAR=value command`, `env -i` when available | Subshell still shares real filesystem/OS |
| Bash | Subshell, quoted `cd` | Arrays, `export`, `env -i` | Do not rely on `.bashrc`/accidental `PATH` |
| Python | `subprocess.run(cwd=dir)` | `env=mapping` | Avoid `os.chdir` in parallel tests |
| Node.js | `spawn(...,{cwd:dir})` | `env: mapping` | Do not confuse spawned with completed |
| .NET | `ProcessStartInfo.WorkingDirectory` | `Environment` | .NET versions/native args vary |
| PowerShell 7 | Child `ProcessStartInfo` | Process env map | `-NoProfile` does not isolate all config |
| PowerShell same session | `Push-Location`/`Pop-Location` | `$env:NAME` or Environment API | Use `try/finally`, avoid concurrency |
| CMD/batch | `pushd`/`popd`, `cd /d` | `setlocal`/`set` | `%VAR%`/`CALL` parsing and exit semantics |
| CI runner | Step `working-directory` | Step/job `env` | Runner still injects env and toolchain |
| Docker | Dockerfile `WORKDIR`, `--workdir` | `--env`, Compose environment | Host CWD differs from container CWD |
| Kubernetes | Pod `workingDir` | Container `env` | `kubectl exec` is an additional process |
| SSH | `cd` in remote shell/script | Remote launcher/supplied env | Local CWD/env do not auto-forward |

### 20.7. A concise test contract to include in a repository

You can document this directly in Markdown within your project's test docs:

```text
Test: verify-report-generation
Interpreter: /bin/sh in pinned Linux runner
CWD: unique per-case workspace, not script directory
Environment allowlist:
  APP_MODE=test
  PATH=/usr/bin:/bin
  HOME=<case>/home
  TMPDIR=<case>/tmp
  LC_ALL=C
  TZ=UTC
Input fixture: <case>/input.txt, UTF-8, deterministic content
Expected exit: 0 for success, 2 mode error, 3 missing input
Expected output: <case>/result.txt, byte-equal to input
Stdout/stderr: checked; secrets must not appear
Cleanup: only owned test workspace
Known gaps: actual clock, OS/kernel/filesystem, toolchain versions
```

This is a **conceptual structural template**; placeholders like `<case>` are not literal paths to paste into a script. Readers must know **where test paths are created, who supplies them, and when they are cleaned up**.

## 21. Summary: turning "it works" into a reproducible test result

A shell script depends on **the CWD and environment of the launching process**, rather than automatically using the script's directory or variables from the author's terminal. If tests run only in a preconfigured environment, results can hide dependencies on `PATH`, `HOME`, locale, config files, or stale fixtures.

To test reproducibly:

1. **Specify the interpreter/executable and arguments explicitly.**
2. **Create a dedicated workspace** per case and set the child's working directory accurately.
3. **Supply an allowlisted environment**, including `PATH`/`HOME`/`TMPDIR`/locale/timezone only as needed.
4. **Create test-owned fixtures**, never relying on personal files or production data.
5. **Measure exit status, stdout/stderr, and side effects**, including negative cases.
6. **Clean up test resources safely**, without claiming cleanup always runs after crashes.

Bash can use subshells with `cd` and `env -i`; PowerShell uses `ProcessStartInfo.WorkingDirectory`; Python uses `subprocess.run(cwd=..., env=...)`; Node.js uses `spawn(..., {cwd, env})`. CI, Docker, Kubernetes, and SSH also have working directories and environments **at distinct layers**, which must be configured independently.

**Rule of practice:** *A script run is trustworthy when you can accurately describe its executable, argv, CWD, environment, fixtures, and expected results — and then reproduce those exact conditions in a fresh process without relying on accidental terminal state.* That is the foundation for writing shell automation that is **safe, testable, and reproducible**.
