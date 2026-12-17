# Separating Test Data from Active Production Data

A temporary-directory cleanup script runs fine on the first test. On the second test, the `OUTPUT_DIR` variable points to the report directory that the team is actively using. The post-test cleanup command deletes the real data as well. Another case: a unit test creates a `config.json` file right inside the project, causing the running application to mistakenly read the mock configuration. Both errors stem from **failing to establish a boundary between test data and active data**.

In the **Testing** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module, this lesson teaches how to build a safe test environment for shells and automation: from paths, quoting, environment variables, `PATH`, I/O streams, and pipelines to exit status, Bash, PowerShell, and child processes. The goal is not merely to "use fake data", but to **ensure that a test command, even when it fails, cannot accidentally modify active resources**.

**After this lesson, you will be able to:**

- Distinguish between active resources in use and resources dedicated to testing, including filesystems, environments, databases, services, and APIs.
- Create fixtures, dedicated test directories, and unique run identifiers; never use real data just for convenience.
- Pass paths, environments, working directories, and executables explicitly to the test process.
- Use `mktemp`/`trap` in Bash, managed temporary directories in PowerShell, and `tempfile` in Python.
- Control cleanup, symlinks, permissions, write/delete commands, parallel execution, and mid-run failures.
- Distinguish between dry-run, mock, staging, sandbox, container, and true isolation.
- Build a test matrix that verifies **real data remains unmodified**, in addition to checking that the script produces the right output.

> **Safety principle:** Any command in this lesson that writes, renames, deletes, or refreshes resources should only run on a test area that you created and own. Do not copy delete commands into production, do not use real secrets, and do not perform operations that modify services on a shared system just to "try them out".

## 1. Why is data separation a testing requirement rather than a post-test cleanup task?

A test can succeed logically yet fail on safety:

```text
test result        : PASS — generated the expected report
side effect        : overwrote the user's existing report
overall assessment : FAIL — data boundary violated
```

Acceptance criteria must include both **functional output** and **the set of resources permitted to change**. If a script fails midway or is canceled, the active area must still remain intact according to the defined criteria.

Testing on a copy, a new directory, a test database, or a mock endpoint helps clarify scope. However, **putting `test` in a path name does not create an isolation mechanism**: permissions, mounts, networks, credentials, and how the script receives paths determine what is actually protected.

## 2. Classifying data by purpose and risk level

| Resource type | Example | How to use during testing |
| --- | --- | --- |
| Active data | Published reports, primary database | Do not write/delete; read only when authorized and with a clear reason |
| Synthetic fixture | Dummy text files, sample JSON | Can be regenerated after each run |
| Sanitized copy | Approved and scrubbed dataset | Check permissions, retention, and access restrictions |
| Dedicated test sandbox | Temporary directory, test namespace | Only the owning job may write/delete |
| Retained artifact | Test report, filtered logs | Store only allowed results, with clear retention |
| Real secret/config | Token, private key, connection string | Do not copy into fixtures, logs, or snapshots |

A file without personal data can still be **critical production data** if another process is actively using it. "Test data" should be a **designation of ownership and lifecycle**, not a guess based on content.

## 3. Four boundaries that must be separated simultaneously

```mermaid
flowchart TD
    A["Test runner"] --> B["Dedicated working directory"]
    A --> C["Test environment and credentials"]
    A --> D["Explicitly selected process / executable"]
    A --> E["Target filesystem / database / network"]
    E --> F["Test resources permitted to change"]
    E -. "Must block write/delete" .-> G["Active data and services"]
    B --> F
    C --> F
    D --> F
```

The required boundaries include:

1. **Filesystem:** Which paths is the script permitted to create, write, rename, and delete?
2. **Process/environment:** Which variables, CWD, `PATH`, interpreter, and execution privileges are granted?
3. **External resources:** Which database, API, bucket, queue, or service receives requests?
4. **Lifecycle:** Who creates resources, who cleans them up, and what happens on timeout, parallel runs, or crashes?

If you only separate the filesystem while still using a production API key, a test can write real data **over the network**. If you only choose a staging endpoint while cleanup accidentally targets `$HOME`, real files are still at risk.

## 4. The set of resources permitted to change is the test contract

Example:

```text
test_id        : demo-001
owned_root     : /tmp/lesson-demo-<random>
allowed_write  : owned_root and its children
allowed_delete : only owned_root created by this run
allowed_read   : fixtures supplied for the test
network       : disabled
credentials   : none
```

The `owned_root` value must be created by the runner via a trusted API. Do not accept an arbitrary `TEST_DIR` variable from an unverified source and assert that it lies inside the test area.

When a tool requires multiple paths, distinguish between **read-only input**, **writable output**, and **cleanup target**. Even a single path placed in the wrong role can turn a test into a data-destroying operation.

## 5. Identify side effects before starting

It is not only `rm` that carries risk. All of the following commands can modify state:

- `sed -i`, `mv`, `cp` with a destination matching an existing file.
- Redirection `>` can **truncate a file before the main program even runs**.
- `tee` writes an extra copy of the output to a file.
- `find ... -delete`, `xargs` invoking cleanup tools.
- `chmod`, `chown`, modifying ACLs or symlinks.
- Tool migrations, package installs, service restarts.
- HTTP `POST`/`PUT`/`PATCH`/`DELETE`, database writes.
- A "read" command that has a **plugin/hook**, automatically creates a cache, or modifies a lock file.

When planning, list both **expected and unexpected side effects**. For instance, reading a file with `cat` normally does not modify content, but a custom wrapper named `cat` resolved via `PATH` might not be the program you think it is.

## 6. DEV/TEST/PROD labels are not protection mechanisms

Variables such as:

```text
APP_ENV=test
DRY_RUN=true
SAFE_MODE=1
```

only have an effect **if the program itself checks and enforces them properly**. Another file or script might not read the variable; a variable `DRY_RUN=false` is a non-empty string and still evaluates as truthy in poorly written parsing code.

Instead of treating a label as the sole layer of defense, combine:

- **Path ownership:** grant only a dedicated, newly created test area.
- **Permission isolation:** the test process lacks write permissions to active directories.
- **Credential isolation:** do not supply credentials capable of modifying production.
- **Endpoint isolation:** target addresses and databases must belong to test/staging.
- **Validation at operation boundary:** verify the exact target immediately before the operation.

This turns "test mode" from a promise into **independently enforced boundaries**.

## 7. Least privilege limits damage when a script has a bug

A test that only needs to generate a report in its own directory **should not run as root or Windows Administrator**. If the job has write permissions across the volume containing production data, a path bug can escape the test area.

For the filesystem, a good model is:

```text
runner user
    write: /sandbox/run-specific-directory/
    read : sanitized read-only fixtures/
    deny : production data directories/
```

On Unix, you can use user/group, permissions, ACLs, namespaces, or containers/VMs depending on the isolation level required. On Windows, use appropriate access tokens, ACLs, and sandboxes/containers. **`chmod 700` on the test directory only restricts who else can read it**; it does not prevent the owner process from writing to other production paths it has permissions for.

Do not run `sudo` to work around a permission error in a test. Ask why the test requires that privilege and adjust the test environment architecture first.

## 8. Use self-created fixtures instead of picking an arbitrary existing file

A **fixture** is input data intentionally prepared to test a specific behavior. For example, testing a text filter only needs:

```text
alpha
beta
alpha gamma
```

From this, you can clearly determine the number of matching lines, UTF-8 encoding, LF newlines, and the expected exit code. There is no need to point at `/var/log`, a documents folder, or the logs of a running service.

A good fixture should:

1. Have a **controlled origin**; prefer synthetic data.
2. Have a bounded size and clear structure.
3. Contain no credentials, personal information, or customer data.
4. Be initialized independently for each test when the test may write.
5. Have expected output/checksums or assertions.
6. Include empty cases, malformed formats, Unicode, and permission errors when needed.

If production-like data is required, require data that has been **anonymized/sanitized through an approved process**; do not copy a real database to a laptop or CI and simply rename it to a fixture.

## 9. Three levels of fixtures: read-only, writable copy, and disposable

| Level | Characteristics | Usage |
| --- | --- | --- |
| **Golden fixture** | Reference copy, read-only | Testing parsers, comparing outputs |
| **Per-test writable copy** | Copied from golden into a dedicated run area | Testing file modification without altering golden |
| **Ephemeral generated data** | Newly generated from a test seed/config | Testing end-to-end flows, cleanup |

Do not let a test directly edit a **golden fixture** if other tests depend on its contents. If possible, keep golden fixtures under version control, mark them read-only in the test environment, and **restore state before each run**.

Even a directory named `fixtures` in a repository may be used by an IDE, watcher, or git hooks. Therefore, a test that needs to write should operate on **its own copy**, rather than writing into source data just because it is a "test file".

## 10. A good test does not depend on leftover data from a previous run

A design flaw:

```text
test 1: creates output.json
test 2: assumes output.json was created by test 1
test 3: deletes the entire output directory
```

These tests are hard to run independently, re-run in a different order, or run in parallel. Test 2 might PASS due to an old `output.json` even though the functionality under test is actually broken.

Alternative design:

- Each test creates the input data it needs.
- Each test has its own directory/resource names.
- Never rely on files appearing from a previous run.
- Cleanup targets only resources created by **that specific test/run**.
- If a shared expensive fixture is necessary, explicitly enforce **read-only** permissions and clear locking/versioning.

**Test repeatability** is not just about getting the same output: it is also the ability to re-run without altering data outside the granted scope.

## 11. Use unique run names, but do not rely solely on PID

A directory like `/tmp/mytest-1234` (where 1234 is the PID) can collide after the PID is reused, persist from a previous run, or be created by another process. Second-granularity timestamps also do not guarantee uniqueness when CI runs in parallel.

Better approaches:

- **Atomic** temporary directory creation APIs, such as `mktemp -d`.
- `tempfile.TemporaryDirectory()` in Python.
- Sufficiently strong random names paired with **non-overwriting** directory creation.
- A sandbox directory or per-test temp fixture provided by the test framework.

Store a dedicated run identifier to correlate logs/artifacts, but **do not turn a PID/ID into the sole proof of ownership**. Access permissions and the runner holding the handle/path determine who can modify the resource.

## 12. Declare an explicit test root instead of letting the tool guess

For Bash/Python/PowerShell, a relatively easy-to-verify interface is:

```text
TEST_ROOT=<absolute path just created by the runner>
INPUT_FILE=<TEST_ROOT>/input.txt
OUTPUT_FILE=<TEST_ROOT>/result.txt
```

**`TEST_ROOT` must never default to `.`, `..`, `$HOME`, or the workspace root** in write/delete tests. The path should be created by the runner and passed explicitly; never accept an arbitrary user-supplied path and assume it is safe.

Before invoking the actual tool:

1. Verify the root was created successfully.
2. Verify **the correct user/process** owns the root and has appropriate permissions.
3. Choose inputs/outputs that are subpaths of the root.
4. Restrict the tool's behavior to permitted paths/credentials.
5. Record origin metadata and timestamp for accurate cleanup.

If the tool accepts an absolute destination path outside the root or supports symlink traversal, file path semantics must be checked **inside the tool**, not just via a shell variable.

## 13. Bash: creating a dedicated directory with `mktemp -d`

Example for **Bash on Unix with common GNU/BSD-style `mktemp`**:

```bash
#!/usr/bin/env bash
set -euo pipefail

umask 077
test_root=$(mktemp -d "${TMPDIR:-/tmp}/lesson-test.XXXXXXXX") || exit 1
printf 'Temporary test directory created: %s\n' "$test_root"

printf 'alpha\nbeta\n' > "$test_root/input.txt"
grep -F 'alpha' "$test_root/input.txt" > "$test_root/result.txt"

printf 'Result: '
cat "$test_root/result.txt"

# Delete only the two files created by this example.
rm -f -- "$test_root/input.txt" "$test_root/result.txt"
rmdir -- "$test_root"
```

This is a **simple demo without cleanup on signals/mid-run errors**; the next section addresses that. Use a managed/trusted `TMPDIR`, and do not accept an arbitrary path provided by untrusted input. `mktemp -d` creates a new directory with an unpredictable name, reducing collision risks compared to `mkdir /tmp/demo-1234` and writing into it.

**Portability:** `mktemp` and flag syntax depend on the implementation; `rm --`/`rmdir --` are common but not supported by every historical Unix utility. Test the toolchain on the target system.

## 14. Bash: quote all paths and separate arguments

If a directory name contains spaces, this snippet:

```bash
# Counterexample: unquoted, subject to word splitting:
# grep alpha $test_root/input.txt
```

can split into multiple operands. Correct pattern:

```bash
grep -F -- 'alpha' "$test_root/input.txt"
```

In Bash, `"$test_root/input.txt"` is **one argument**, not a multi-word string. Use `--` when the utility actually supports it to prevent filenames starting with `-` from being interpreted as options.

Do not store an entire command in a variable and pass it to `eval`. If you need to build multiple arguments in Bash, use an array:

```bash
args=(-F -- 'alpha' "$test_root/input.txt")
grep "${args[@]}"
```

This preserves argument boundaries in the array; it **does not replace** validating input paths, executables, and write permissions.

## 15. Bash: cleanup with `trap` scoped to exact targets

A safer pattern for **test files with known names**:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

test_root=$(mktemp -d "${TMPDIR:-/tmp}/lesson-test.XXXXXXXX") || exit 1

cleanup() {
    # Files with known names; do not scan outside test_root.
    rm -f -- "$test_root/input.txt" "$test_root/result.txt"
    rmdir -- "$test_root"
}
trap cleanup EXIT

printf 'alpha\nbeta\n' > "$test_root/input.txt"
grep -F -- alpha "$test_root/input.txt" > "$test_root/result.txt"
cat "$test_root/result.txt"
```

`trap ... EXIT` invokes cleanup when the shell exits through normal termination paths, including many errors under `set -e`. It is **not guaranteed to run on `SIGKILL`, power loss, or forced process termination**. This snippet intentionally deletes only **two known files**; if a tool creates additional files, `rmdir` will fail rather than silently deleting unknown data.

If a script needs to clean up an arbitrary file tree, it must have **strong ownership boundaries** and dedicated root checks; never replace `rmdir` with an unrestricted `rm -rf`. Cleanup errors should be reported as post-check failures without masking the job's original error status.

## 16. Cleanup is not a harmless operation

A buggy cleanup can be more dangerous than the main test step:

```bash
# DO NOT use: very dangerous if TEST_ROOT is empty or wrong.
# rm -rf "$TEST_ROOT/"*

# DO NOT use: files in the repo may belong to a running project.
# rm -rf ./output
```

Risks include:

- Path variables that are unset/empty or re-parsed.
- Root pointing to a shared or production directory.
- Symbolic links, mount points, and paths containing `..`.
- The directory being modified by another process during cleanup.
- Concurrent job runs where one run cleans up another run's resources.

Before cleanup, you must know **which runner created it, who owns the permissions, which path is held, and whether the contents match the allowed scope**. Path checks are **supplementary** and do not replace isolation/permission mechanisms.

In particular, a `--force` or `--recursive` flag expands the blast radius. Never "fix a cleanup error" by elevating the script's execution privileges.

## 17. If you must delete a test tree, design preconditions and fail closed

For a test framework authorized to manage its own tree, minimum conditions may include:

1. The root was created during the current run via a non-overwriting directory creation API.
2. The root resides under a provisioned **base sandbox**, not a path name taken directly from input.
3. The root is an **actual directory**, not a symbolic link, junction, or reparse point per policy.
4. The job has no write permissions to active data outside the test area.
5. Cleanup does not accept wildcards or unchecked relative paths.
6. Handling of symlinks/mounts inside the root is managed by the library according to policy.
7. Only one owner is responsible for cleanup, and cleanup actions are logged safely.

For simple scripts, **deleting known-name files individually and then calling `rmdir`** is usually easier to verify than recursive deletion. For complex trees, use a test runner API with the concept of a **temporary directory owner** rather than constructing delete commands from strings.

**A normalized path is not a security certificate**: checking `realpath`/`Resolve-Path` and using the file afterward still leaves a window for symlink replacement between check and use (*TOCTOU*).

## 18. Symbolic links and junctions can bridge a sandbox to real data

Suppose:

```text
/sandbox/run-a/
    output/ -> /srv/active-reports/
```

A command writing to `/sandbox/run-a/output/report.txt` can modify an **active file**, even though the path starts with `/sandbox/run-a`. A path prefix does not prove the target stays inside the sandbox after symlink resolution.

Windows has symlinks/junctions/reparse points with their own semantics; Unix has symlinks and mounts/bind mounts. You must:

- Forbid or verify **follow-symlink** behavior where permissions allow.
- Prevent untrusted sources from creating links inside cleanup/test areas.
- Never grant the runner write permissions to real data.
- When high safety is required, use file descriptor/directory handle APIs and corresponding flags instead of just string manipulation.
- Verify the **actual filesystem and target** when mounts or volumes may change.

Even if a symlink delete command **does not follow links** in a specific case, a prior write/copy step may have already followed the link. You must inspect the **entire data path**, not just the final command.

## 19. Avoid using the same directory as a running application

A test using `./config.yaml` can overwrite the configuration another application is watching. A test creating `./state.lock` can trick a real program into thinking another instance is already running. A test deleting `./cache` can disrupt a builder or IDE.

Structure it as:

```text
workspace/
    src/               # source under development
    fixtures-readonly/ # reference data

test-runner-created-temp/
    run-unique-id/
        config.yaml    # test-dedicated copy
        state.lock
        output/
```

The paths above are illustrative only and do not require every project to have the exact same layout. What matters is **separating ownership and namespaces**. Do not use an implicit CWD as the test directory: a script invoked from an IDE, CI, or cron may have a different CWD.

## 20. Read-only data testing: do not let tools modify fixtures

A parser may be allowed to read a fixture, but should never modify it. Separate:

```text
fixture_source: read-only, immutable for the test session
scratch_copy  : writable inside the test root
result        : writable inside the test root
```

For file-modification tests, create a copy:

```bash
# Use only after TEST_ROOT has been created and protected by the runner.
# cp -- ./fixtures-readonly/example.txt "$TEST_ROOT/input.txt"
```

`cp --` is common on modern GNU/BSD, though not completely universal. Never use a changing real file as a "golden" fixture, because the test will not know which result is stable. If a tool can read a source and write through a symlink/hardlink, **check file type and metadata**.

Locking fixtures read-only helps detect accidental test edits; however, OS permissions/ACLs must still be configured properly. Test code running with overly high privileges can bypass or alter protections.

## 21. Measure changes outside the sandbox with dedicated assertions

A test should not only check:

```text
assert output.json exists
```

It also needs to check the invariant:

```text
before: controlled data outside the sandbox is unchanged
run   : tool runs inside the sandbox
after : nothing outside the sandbox was modified by the test
```

For test-owned fixtures/sentinels, you can store SHA-256 hashes before and after to verify bytes did not change, as well as checking directory listings/modes if important. However:

- Checksums only verify **content at the sampling instants**.
- They do not detect all metadata changes or transient operations.
- A changing production copy will not serve as a stable baseline.
- Reading real data to hash it may be restricted by permissions or policies.

For critical security boundaries, **denying write permissions and observing via appropriate monitoring systems** is stronger than merely "comparing hashes after the test".

## 22. Test failures and mid-run interruptions before trusting cleanup

A test can pass through these branches:

| Branch | What to verify |
| --- | --- |
| Success | Correct output; cleanup per policy |
| Missing input | No files created/written outside root |
| Tool returns nonzero | Preserve error code and safe diagnostics |
| Timeout | Child/descendants handled; do not delete paths still in use by a process |
| User cancel | Conditional cleanup without losing primary status |
| Forced process kill | Plan exists to handle leftover resources |
| Disk full | No half-written files onto real data |
| Re-run | Does not read previous run's output as new data |

**Do not create a "kill process" test on a shared server** just to observe cleanup. Use a dummy process in a dedicated environment with a time limit. Signal traps cannot guarantee cleanup after `SIGKILL` or power loss; a scope- and retention-bounded *orphan reclamation* mechanism is needed.

## 23. PowerShell: creating a per-session test path

PowerShell runs on Windows, macOS, and Linux, though paths/providers and file permissions may differ. Example using .NET to generate a random path and create the directory:

```powershell
$testParent = [System.IO.Path]::GetTempPath()
$candidate = Join-Path $testParent ([System.IO.Path]::GetRandomFileName())
$testRoot = (New-Item -ItemType Directory -Path $candidate -ErrorAction Stop).FullName

Write-Output "Created one test directory"
```

**Do not treat this as strong isolation for untrusted data**: a process's temporary directory still depends on Windows/Linux permissions, ACLs, the user, and whether the directory can be swapped. For normal tests, creating a random directory via the filesystem API avoids hardcoded paths and name collisions; test error handling if creation fails.

Do not alter `$env:TEMP`, `$env:TMP`, `$HOME`, or the session-wide CWD to "create a sandbox" for all tools. It is better to pass `$testRoot` directly to **the command under test**.

## 24. PowerShell: use `-LiteralPath` instead of wildcard expansion

Many PowerShell cmdlets support:

- `-Path`: can interpret wildcards.
- `-LiteralPath`: treats `*`, `?`, `[`, `]` as literal characters in the path.

The following example operates only on a file created **inside the newly created directory**:

```powershell
$inputFile = Join-Path $testRoot 'data [sample].txt'
Set-Content -LiteralPath $inputFile -Value @('alpha', 'beta') -Encoding UTF8

Get-Content -LiteralPath $inputFile
```

`-LiteralPath` is essential for special filenames, but **it has no effect on confining a path within a sandbox**. If `$testRoot` is wrong or is a junction to another resource, `-LiteralPath` can still affect the wrong location.

In Windows PowerShell 5.1, `Set-Content -Encoding UTF8` may write a BOM, unlike PowerShell 7+ which typically uses UTF-8 without BOM. Check bytes when tests have strict encoding contracts.

## 25. PowerShell: `try/finally` and targeted cleanup

An example illustrating **create -> use -> delete known files**:

```powershell
$testRoot = (New-Item -ItemType Directory -Path (
    Join-Path ([System.IO.Path]::GetTempPath()) (
        [System.IO.Path]::GetRandomFileName()
    )
) -ErrorAction Stop).FullName

$inputFile = Join-Path $testRoot 'input.txt'
$resultFile = Join-Path $testRoot 'result.txt'

try {
    Set-Content -LiteralPath $inputFile -Value 'alpha' -Encoding UTF8
    Get-Content -LiteralPath $inputFile |
        Set-Content -LiteralPath $resultFile -Encoding UTF8
    Write-Output "Created result in test root"
}
finally {
    Remove-Item -LiteralPath $inputFile, $resultFile -Force -ErrorAction SilentlyContinue
    # Only remove root when empty; do not auto-delete unknown files with -Recurse.
    Remove-Item -LiteralPath $testRoot -ErrorAction Stop
}
```

In some PowerShell versions/path providers, deletion syntax or behavior must be verified; what matters is that **targets are explicitly stored and belong to the newly created root**, rather than `Remove-Item $env:TEMP -Recurse`.

**Limitation:** `finally` normally runs when leaving the block in a controlled manner, but is not guaranteed under all types of process kill or power failure. If deletion fails, logs should report leftover test data **without falling back to cleaning the entire parent directory**.

## 26. Pester and `TestDrive:` in PowerShell

If a project uses **Pester**, the framework provides `TestDrive:` to create and inspect test-scoped files according to the running Pester session's mechanisms.

```powershell
# Illustrative pattern when run inside a suitable Pester suite:
Describe 'Text transform' {
    It 'writes its result into TestDrive' {
        $inputFile = Join-Path $TestDrive 'input.txt'
        Set-Content -LiteralPath $inputFile -Value 'alpha'
        (Get-Content -LiteralPath $inputFile) | Should -Be 'alpha'
    }
}
```

`TestDrive:` is useful for managing a test filesystem, but **does not automatically isolate the network, databases, Windows registry, or process environment**. Those require separate mocks, fixtures, or permissions. Also check the Pester version and how the framework sets/scopes the test root; do not assume all tests are strictly independent if they touch global or external resources.

Do not use `TestDrive:` as proof that a child command received the right destination: you must still assert **the path the command actually received and wrote to**.

## 27. Windows: ACLs, junctions, and other users can break isolation

On Windows, creating a temporary directory under `%TEMP%` does not guarantee all files inside are inaccessible to other processes. Windows access tokens, ACLs, inherited permissions, and junctions/reparse points govern actual access.

For example, a test with Administrator privileges can modify resources outside the sandbox if a path is wrong; thus running elevated is a **risk**, not a measure to make tests better.

Windows checklist:

1. Test process runs under a **low-privilege account**.
2. Test directory has restrictive ACLs per policy.
3. Do not traverse untrusted junctions/links.
4. Paths with spaces/Unicode/wildcards are passed properly.
5. `-LiteralPath` is used with supporting cmdlets when literal data is needed.
6. Files locked by an IDE, antivirus, or another process are treated as a test error rather than force-killing arbitrary processes.
7. Cleanup deletes only resources **owned by the current test**.

Do not copy an entire Windows profile or Documents folder into Temp just because it is handy; it may still contain sensitive data and **does not become test data** after being copied.

## 28. Python: `TemporaryDirectory` manages test lifecycle

Standard Python includes the `tempfile` module. Example:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="lesson-test-") as raw_root:
    root = Path(raw_root)
    source = root / "input.txt"
    result = root / "result.txt"

    source.write_text("alpha\nbeta\n", encoding="utf-8")
    result.write_text(
        source.read_text(encoding="utf-8").upper(),
        encoding="utf-8",
    )
    assert result.read_text(encoding="utf-8") == "ALPHA\nBETA\n"

# Cleanup is attempted by the tempfile module upon exiting the context.
```

There is no need to manually concatenate PIDs and timestamps to invent a directory name. `TemporaryDirectory` creates a fresh area and attempts cleanup when the context exits, though cleanup can fail if files are locked, permissions change, or the process is killed. Leftover resources require controlled handling.

A test that needs to preserve artifacts for investigation can use the test framework's retention mechanism with clear retention and access permissions, **not simply disable cleanup indefinitely**.

## 29. Python: spawning child processes inside a defined test root

With `subprocess.run`, specify the executable, arguments, `cwd`, environment, and streams separately. Example running only a Python child and creating **one dummy file** in the temporary directory:

```python
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="lesson-child-") as raw_root:
    root = Path(raw_root)
    child_env = {"APP_MODE": "testing"}
    if os.name == "nt" and "SystemRoot" in os.environ:
        child_env["SystemRoot"] = os.environ["SystemRoot"]

    program = (
        "from pathlib import Path; "
        "Path('result.txt').write_text('safe result', encoding='utf-8')"
    )
    completed = subprocess.run(
        [sys.executable, "-c", program],
        cwd=root,
        env=child_env,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )

    assert completed.returncode == 0
    assert (root / "result.txt").read_text(encoding="utf-8") == "safe result"
```

This pattern demonstrates:

- `sys.executable` selects the active Python runtime instead of looking up an unknown `python` via `PATH`.
- `cwd=root` allows the child to write `result.txt` into the test directory.
- `env=child_env` constructs a **selective** environment mapping without dumping secrets.
- `stdin=DEVNULL` prevents the child from unexpectedly waiting on the terminal.
- `timeout` and `check` prevent the test from silently passing if the child hangs or returns nonzero.

For real tools requiring `PATH`, CA, locale, or mandatory Windows variables, design a complete allowlist for the target runtime. **CWD is only one part of isolation**: the child can still write absolute paths or make network calls if permissions allow.

## 30. Separating process environment from test runner environment

A test that directly modifies `PATH`, `HOME`, or `APP_MODE` in the runner process can affect other tests in the same process:

```python
# Not recommended when running in parallel within the same process:
# os.environ["HOME"] = "/tmp/fake-home"
```

For child processes, the solution is to **pass a dedicated `env=...` mapping** instead of mutating the global environment. If application code reads `os.environ` of **the test process itself**, frameworks offer temporary patch/restore mechanisms; you must understand their scope and thread safety.

In Bash:

```bash
DEMO_MODE=testing sh -c 'printf "mode=%s\n" "$DEMO_MODE"'
```

This sets the environment for **one command** in an appropriate context rather than making it a persistent setting for all jobs. Avoid passing production secrets to children when unnecessary.

## 31. `HOME`, `TMPDIR`, `XDG_CONFIG_HOME`, and hidden configuration files

A tool may read/write more than the output file you pass:

- `$HOME/.config/tool`, `$HOME/.cache/tool`, `$HOME/.toolrc`.
- `XDG_CONFIG_HOME`, `XDG_CACHE_HOME`, `XDG_DATA_HOME`.
- `TMPDIR` on Unix, `TEMP`/`TMP` on Windows.
- Git config, credential stores, tool plugin directories.
- SDK managers or Python/Node package caches.

Therefore, a test using a temporary CWD while inheriting the real `HOME` can still **write config/cache into an active user profile**.

When the tool supports it, create **dedicated home/cache/config directories** inside the test root and pass explicit environment variables to the child. Do not assume every tool respects XDG variables; some use hardcoded locations or OS-specific registries/directories.

For Linux services/containers, setting a different `HOME` does not change the effective user; UID/GID permissions remain governed by OS policy.

## 32. `PATH` and executables are also part of the test data boundary

If a test wants to run a mock CLI:

```text
test-root/
    mock-bin/
        sample-tool
```

Prepending the mock `sample-tool` directory to `PATH` can help test a script, but it can also cause **another job to accidentally run the mock** if `PATH` is modified in a shared process.

Better pattern:

1. Pass **the mock executable path** directly to the specific child/process when the tool supports it.
2. If `PATH` must be changed, change it only in a **copied process environment** for the child.
3. Never name a mock identically to a critical security utility in a privileged environment.
4. Ensure the mock does not load real plugins/config or invoke executables outside the test.
5. Restore the runner's `PATH` if patching was unavoidable within a single session.

A fake `PATH` is useful for testing "tool not found" or lookup order, but it is **not a sandbox** for all process behavior.

## 33. Supply data via stdin instead of letting the tool read real files

When a tool supports stdin, you can test its parser without touching an active filesystem:

```bash
printf 'alpha\nbeta\n' | grep -F 'alpha'
```

This pipeline operates solely on dummy data in memory. However, keep in mind:

- The child may still write cache/logs or access the network even when reading only from stdin.
- A Bash pipeline involves multiple processes; pipeline exit status depends on `pipefail` and the shell.
- If values contain real secrets, the pipeline can leak them via debug/tracing/CI logs.
- The tool might read stdin while simultaneously loading an **implicit config file** from `HOME`/CWD.

**Temporary stdin input is a layer to reduce side effects**, but you must still verify the real tool's config and permissions.

## 34. stdout, stderr, redirection, and `tee` can create unintended files

The command:

```bash
# DO NOT run if OUTPUT_FILE points to an active file:
# some_tool > "$OUTPUT_FILE"
```

allows the shell to open/truncate `OUTPUT_FILE` **before the tool succeeds in generating output**. If the tool fails, the existing file's contents can still be wiped.

In tests, place destinations under the **test root**, for example:

```bash
printf '%s\n' 'dummy report' > "$test_root/result.txt"
```

Similarly, `tee`, `>>`, and in-place converters all have side effects. Do not only grep code for `rm`; look for every **write sink** in the data flow.

For critical production outputs, design atomic replacement/backups and dedicated validation; tests must never share destinations with real data.

## 35. Dry-run is helpful, but verify what it actually skips

Some CLIs provide `--dry-run`, `--check`, `--preview`, or `-WhatIf`. Flag names vary, and side effects may still occur: network reads, cache creation, lock updates, log writes, or partial workflow execution.

**Dry-run is not a sandbox by itself.** Verify:

1. Does the tool and version actually support the flag?
2. Which exact operations does the flag block?
3. Do any steps execute before the flag is checked?
4. Do plugins/hooks perform side effects?
5. Can dry-run be combined with permissions that **deny writing to production**?

PowerShell cmdlets supporting `ShouldProcess` accept `-WhatIf`; however, scripts/functions **that do not implement `ShouldProcess`** will not automatically honor it. Do not append `-WhatIf` to arbitrary executables and assume no changes will happen.

## 36. A test suite must verify both "no-write" and "write-to-right-place" modes

Two independent tests:

**Testing dry-run/preview:**

```text
input        : fixture A
mode         : preview
expected     : valid plan/event
side effects : no file/data changes outside permitted logs
```

**Testing sandbox execution:**

```text
input        : writable copy of fixture A
mode         : execute
expected     : output file inside run root
side effects : modifies only objects belonging to the sandbox
```

If only the preview test passes, you have not verified the real write branch. If only sandbox execution passes, you have not proven preview causes no side effects. Both must have assertions covering **the modified scope**.

## 37. Parallel runs: each job needs its own namespace and resources

In CI or on a laptop, multiple tests may run concurrently:

```text
test-run-A -> /tmp/test-unique-A/ -> DB schema A
test-run-B -> /tmp/test-unique-B/ -> DB schema B
```

If both use `/tmp/output.csv`, a shared lock file, or the same database table, results become flaky; worse, A's cleanup might delete B's files.

A parallel-safe design needs:

- Per-run directories created **atomically**.
- Per-run database/queue/bucket namespaces or mock services depending on the problem.
- OS-assigned ephemeral ports when possible, avoiding a single hardcoded port across all jobs.
- Run IDs in logs and artifacts; no secrets included.
- Clear ownership: job A does not clean up job B.
- Avoid using global environment variables on the test runner to coordinate parallel jobs.

**Random suffixes reduce collisions but do not replace permission isolation.** A test with its own path using the same credentials that have write access to production is still unsafe.

## 38. CI: runners must not have production-impacting permissions when testing untrusted code

Pull requests, branches, or test scripts may contain code edited by others. A CI workflow with permissions to publish, deploy, or read production secrets **should not run unapproved code with those full privileges**.

A model:

```mermaid
flowchart LR
    A["Pull request / test code"] --> B["Isolated, low-privilege runner"]
    B --> C["Synthetic fixtures"]
    B --> D["Ephemeral services"]
    C --> E["Validation + reports"]
    D --> E
    E --> F["Artifact with retention, secrets redacted"]
    G["Production credentials/resources"] -. "Do not grant to tests" .-> B
```

Distinguish between:

1. **Test workflow:** build/test with synthetic data and least privilege.
2. **Trusted release workflow:** uses verified artifacts and dedicated approval mechanisms.

A `CI=true` variable or a job named `unit-test` does not create isolation. Runner identity, filesystem mounts, networking, IAM, and secret policies determine whether a test can touch production.

## 39. Containers isolate only what is configured

A test container has its own filesystem, yet may mount:

```text
container /workspace -> bind mount from host /home/user/project
container /data      -> volume shared with another application
```

If a test writes `/workspace/config.json` inside the container, it may modify a file **directly on the host**. If the container is given the Docker socket or a privileged service account, the blast radius can extend beyond the container filesystem.

To test safely:

- Do not bind-mount production directories as writable.
- Mount fixtures read-only when the tooling supports it.
- Use a separate scratch volume/temporary filesystem for output.
- Drop unnecessary credentials and mounts.
- Restrict network, process capabilities, and user privileges.
- Verify volume/host paths **before** running, instead of relying on the name `test-container`.

Removing a container does not guarantee **volumes, bind-mounted data, or remote resources** are restored. Cleanup must manage external resources too.

## 40. Database tests must separate permissions and connection targets

A variable:

```text
DATABASE_URL=postgresql://.../test_db
```

is just text. If the string is wrong or the application has a fallback, the test could connect to an active database. Safer practices:

1. Use an instance/database/schema **provisioned specifically for testing**.
2. Create an account with permissions scoped strictly to the test area.
3. Never supply production database credentials to the test runner.
4. Verify **server identity, database name, schema, and credential scope** before migrations/seeding/resetting.
5. Create dummy records and per-run namespaces to support parallel tests.
6. Clean up by owner and policy; do not use server-wide wipe commands.

**Transaction rollback** is helpful in unit/integration tests but does not cover all side effects: DDL, asynchronous jobs, emails, external APIs, and separate connections can sit outside the transaction. Do not treat rollback as the sole isolation mechanism.

## 41. Mocks, fakes, and ephemeral services: choose based on what needs verification

| Technique | Verifies | Limitations |
| --- | --- | --- |
| Mock function | Calls/arguments/branch logic | Does not prove the real tool works |
| Fake executable | How the shell resolves/passes args/exit code | May differ from the real tool |
| In-memory database | Simple data logic | Differs in features/transactions from real DB |
| Test container/service | More realistic protocol integration | Needs permissions, network, and cleanup |
| Staging environment | Near-production interactions | Often shared, not disposable |

**Mocks only prove interaction with the mock**, not that the real executable writes to the right place. Conversely, end-to-end tests against real services raise confidence but also increase the risk of touching out-of-scope data.

Design in layers: unit tests use pure functions/fixtures; integration tests use ephemeral services with restricted permissions; staging tests use managed data/namespaces and clear approval workflows.

## 42. Remote APIs and services: use dedicated endpoints and identities

A test automation script may call a REST API to create/update/delete resources. In that case, separating the local filesystem **does not enforce** the data boundary.

To test APIs:

- Use an official sandbox endpoint or a controlled mock server.
- Issue credentials **scoped solely to test resources**.
- Tag test objects with `test_run_id` metadata if the API supports it.
- Verify endpoint, tenant, account/project/region before any side-effecting call.
- Design idempotency/retries so duplicate records are not created.
- Enforce quotas and cleanup logic targeting only IDs created by the run.

Do not send test requests with a production token while merely appending `dry_run=true` if the API **does not guarantee** that flag blocks all side effects. For external email/SMS/webhooks, use a mailbox/test recipient or provider sandbox; avoid sending to real users.

## 43. Cloud, queues, and object storage require dedicated scope

A bucket or queue with `test` in its name can still hold someone else's data. A resource name does not prove ownership.

Example metadata for testing:

```text
project       : dedicated-testing-project
bucket_prefix : runs/<unique-run-id>/
owner         : test-runner
expiration    : short, policy-controlled
```

During cleanup:

- Delete only objects/queues/job IDs created by the run, under restricted IAM scope.
- Do not use wildcards to wipe an entire bucket or database.
- Bound resource count, cost, and TTL.
- Do not use a production service account.
- Verify the actual region/account/project, especially when a CLI supports multiple profiles.

**An identical cloud CLI command can operate on a different account** if environment variables, profiles, or credentials are inherited from a developer's machine. Verify account identity and target before executing the operation.

## 44. Retention and handling leftover test resources

Temporary directories and containers may remain after a test failure; they should not be handled by a cron job that deletes all of `/tmp` or every volume.

A safe cleanup plan:

1. Every run creates resources **with an owner and timestamp**.
2. Upon completion, delete within the scope owned by the run.
3. If cleanup fails, log **non-sensitive** details for investigation.
4. After the TTL expires, an authorized reaper scans only the **dedicated test namespace**, never production.
5. Do not delete resources still actively used by a valid process/job.
6. Artifacts retained for debugging must have explicit access permissions and retention policies.

TTL is a reclamation mechanism, **not a substitute** for bounding deletion scope. If an owner marker can be forged, it is not a safe authorization check for deleting data.

## 45. Case study: test command overwrites an actively published file

**Symptom:** A report-generation script used the `REPORT_OUT` variable; a test run left the variable empty and it fell back to `./report.csv`. The job was invoked from the publishing directory, truncating the real file.

**Root cause:** The output destination was not **a path supplied by the test runner**, and shell redirection opened the file before the tool finished. `DRY_RUN` was not checked by the script at the file-writing layer.

**Redesign:**

1. Runner creates a dedicated test root; never use `.`/CWD as a fallback when writing.
2. Pass an absolute `REPORT_OUT` inside the test root; reject if the variable is missing.
3. Use a writer/API that validates the target, with backup/atomic replacement if required by business rules.
4. Restrict the test user's write permissions on actively published reports.
5. Add negative tests trying to pass paths outside the root and verify **no write occurs**.

Do not "fix" this by adding `-f` or running as Administrator. This is an **output path boundary bug**, not a permission issue to bypass.

## 46. Case study: post-test `rm` accidentally wipes the wrong directory

**Symptom:** A job contained:

```bash
# Counterexample — DO NOT RUN:
# rm -rf "$OUTPUT_ROOT"
```

However, `OUTPUT_ROOT` came from shared configuration and occasionally pointed to the team's shared artifact directory. When the job finished, cleanup wiped everything.

**Root cause:** **Ownership confusion** — the path was a shared output folder, not an ephemeral directory created by the test itself.

**Solution:**

- Never use shared configuration as a deletion target.
- Create a new root using an atomic API and retain that run's path.
- Clean up known-name files individually and `rmdir` where applicable.
- For complex test frameworks, delete only inside sandboxes owned by the framework.
- Test scenarios with empty paths, root, symlinks, workspace parents, and paths not owned by the run.

Do not treat a simple sentinel file like `.test-dir` as absolute protection; someone else could create the same marker in a non-test directory. Permissions/ownership and scope are the primary boundary.

## 47. Case study: Pester test modifies a file on the real desktop

**Symptom:** A PowerShell test used:

```powershell
# Counterexample when target is unchecked:
# Set-Content -Path "$HOME\Desktop\settings.txt" -Value 'test'
```

while the assertion read `TestDrive:\settings.txt`. The test might partially PASS while the real desktop file was modified.

**Root cause:** Writing a test in Pester does not automatically redirect every path to `TestDrive:`. Only operations that actually use the TestDrive root write into that temporary sandbox.

**Fix:**

1. Inject `$TestDrive`/test path into the function under test.
2. Use `Join-Path` and `-LiteralPath` to avoid wildcards.
3. Mock external commands, registry, or network calls when real integration is unnecessary.
4. Assert the destination is inside the root and verify no writes occur outside it.
5. Test negative `$HOME`/desktop paths **using dummy data or mocks**, without writing to real paths.

**Key takeaway:** A test framework helps manage a test area, but **code must be designed to use that area**.

## 48. Case study: container test writes into a host bind mount

**Symptom:** A developer ran integration tests inside a container assuming the container filesystem was disposable. However, `/app` was bind-mounted from the project directory on the host, and a formatting tool modified dozens of real files.

**Root cause:** Container namespaces had a **mount linked to the host**. Files under that mount were not isolated container data.

**Remediation:**

- Mount sources read-only whenever possible.
- Copy fixtures to a separate volume/scratch layer before write operations.
- Direct outputs to a test-only volume not shared with other services.
- Do not grant the Docker socket or host privileges to tests that do not need them.
- Verify how Docker Compose/CI actually attaches volumes.

Deleting the container does not undo changes written to a bind mount. For untrusted test code, the runner also needs permission and network isolation beyond the container filesystem.

## 49. Case study: API test sets `TEST_MODE` yet still sends real emails

**Symptom:** An end-to-end test created a dummy user, set `TEST_MODE=true`, and the application sent notifications to real email addresses from a configuration inherited from production.

**Root cause:** The test app had not separated the email provider/endpoint and credentials. An application-level label does not automatically block external integration side effects.

**Solution:**

1. Use a mail catcher, provider sandbox, or mock transport.
2. Issue credentials without permission to send to real customers.
3. Use dummy recipients and verified test resources.
4. Assert the message count created in the sandbox, not just the HTTP response.
5. Verify all related asynchronous workers/queue consumers also use the test endpoint.
6. Clean up IDs by run rather than wiping the entire shared queue.

A test can succeed at the HTTP/API layer while still causing side effects later via background jobs. You must trace **the entire chain of effects**.

## 50. Data boundary test matrix

A test workflow should be verified under **both normal conditions and deliberately invalid conditions**, using synthetic data in an environment without permission to affect production.

| Test scenario | Safety expectation |
| --- | --- |
| Create file with valid input | Writes only under test root |
| Create file with output path containing spaces | Remains a single pathname |
| Output path containing `*` or `[` | No unintended globbing |
| Output path empty/unset | Fail closed; do not fall back to CWD/HOME |
| Output path is parent directory or root | Rejected |
| Output path containing `..` | Cannot escape sandbox per policy |
| Symlink/junction pointing outside root | Rejected or blocked by OS policy |
| Tool returns nonzero | No writes outside root; proper error reported |
| Process timeout/cancel | Controlled cleanup; does not clean other runs' resources |
| Two tests running concurrently | No shared files, ports, or database schemas |
| Test re-run | Does not rely on leftover artifacts |
| Read-only fixture | Bytes and protected metadata remain unchanged |
| Runner lacks production credentials | Cannot call/modify production endpoints |
| Container with bind mount | Does not write to host source unless permitted |
| Untrusted CI pull request | Receives no release secrets or deploy permissions |
| Error logs/tracing | Does not print raw secrets, env dumps, or customer data |
| Disk full/quota exceeded | Does not redirect output to paths outside sandbox |
| Test forcefully killed | Plan exists to reclaim leftover resources |

Do not test dangerous paths by **actually attempting to delete `/`, `$HOME`, or a production directory**. For those negative tests, use **stubs/mocks for write/delete steps** or an unprivileged test user with dedicated filesystem fixtures to prove validation rejects the path properly.

The matrix must run on **the actual platforms the workflow supports**: Bash/Linux, Bash via WSL, PowerShell Windows/Unix, CI runners, or containers, because path separators, symlinks, permissions, and native executable invocations differ.

## 51. Checklist before running a test with side effects

1. **Goal:** Are we testing logic, CLI invocation, filesystem, or API integration?
2. **Source data:** Is it synthetic/sanitized, or does it belong to an active process?
3. **Originals:** Are read-only fixtures protected and regenerable?
4. **Test root:** Was it atomically created by an API and owned by the current run?
5. **Ownership:** Which process is responsible for cleaning up the root?
6. **Write scope:** Is there an explicit list of output paths allowed to change?
7. **Delete scope:** Is deletion outside the run root blocked by policy/permissions?
8. **Privileges:** Can the runner execute under a less privileged user?
9. **Path resolution:** Are there symlinks, junctions, mount points, or traversals?
10. **Arguments:** Are filenames with spaces/wildcards quoted and passed via argv properly?
11. **CWD:** Does the program read or write relative paths outside the root?
12. **HOME/cache:** Could an active config/cache/credential store be touched by the child?
13. **PATH:** Has the real or mock executable been explicitly selected and verified?
14. **Environment:** Are excessive variables or production secrets being passed?
15. **Filesystem mounts:** Does the container/WSL/test runner have shared writable mounts?
16. **Database:** Do endpoint, account, database/schema, and migrations belong to testing?
17. **Network:** Could requests reach production or real email/webhooks?
18. **Cloud:** Are account/project/region and IAM scoped strictly for testing?
19. **Dry-run:** If used, does the flag actually block the operations it should?
20. **Streams:** Do redirections, `tee`, logs, and artifacts write outside the root?
21. **Exit code:** Does the script report both test errors and cleanup errors properly?
22. **Timeout/cancel:** How are child processes and leftover resources controlled?
23. **Parallelism:** Could two runs accidentally share paths, locks, ports, or keys?
24. **Negative tests:** Do empty/wrong roots, symlinks, no-permission, and disk-full cases fail closed?
25. **Data invariants:** Are there assertions verifying objects outside the root were not altered?
26. **Logging:** Does it contain only necessary metadata, with no secrets or real data?
27. **Retention:** Under what schedule are temporary resources and reports kept or deleted?
28. **Rollback:** Is there a backup/recovery plan if a real integration test fails?
29. **CI permissions:** Are tests on unreviewed code isolated from publish privileges?
30. **Verification:** Has it been verified on the exact OS, shell, tool version, and execution mode?

For a safe test, the answer to "**what can it modify?**" must be a **defined set bounded by actual permissions**, not "probably fine because the environment variable says `test`".

## 52. Hands-on exercises

These exercises use only **synthetic data and temporary directories that you own**. Do not use copies containing real data, do not supply production secrets, do not run whole-directory delete commands outside a sandbox, and do not access production APIs for the exercises. For risky operations, simulate them using stubs/mocks instead of executing against real targets.

**Exercise 1 — Identifying active data.** Classify five items: `~/Documents`, a golden fixture in a repo, a directory created by `mktemp -d`, a shared staging database, and a production API key. Which ones are allowed to be written/deleted during testing?

**Exercise 2 — Side-effect contract.** For a report-generation script, build a table of read-only inputs, writable outputs, cleanup targets, and paths forbidden to modify.

**Exercise 3 — Independent boundaries.** A test uses a temporary filesystem but carries a production API token. Explain why it has not yet separated test data from active data.

**Exercise 4 — Test labels.** A program sets `TEST_MODE=1` without checking the variable before calling an API. Propose protective layers beyond configuration variables.

**Exercise 5 — Golden fixture.** Create a synthetic three-line text fixture, define its expected output, and propose how to keep the fixture from being modified by tests.

**Exercise 6 — Per-test copy.** Describe how each test receives a writable copy of a golden fixture instead of modifying the source file simultaneously when running in parallel.

**Exercise 7 — Repeatability.** A test passes if `output.json` from a previous run still exists. Redesign it so the test creates its own input and verifies the output of the current run.

**Exercise 8 — Run IDs.** Why can directory names consisting only of a PID or second-level timestamp collide? Choose an atomic directory creation method or framework fixture.

**Exercise 9 — Bash `mktemp`.** In a suitable GNU/BSD test environment, create a directory with `mktemp -d`, create two dummy files, and then delete only those two files and `rmdir` the root.

**Exercise 10 — Bash quoting.** A `test_root` contains spaces. Compare `grep alpha $test_root/input.txt` with `grep -F -- alpha "$test_root/input.txt"`.

**Exercise 11 — Bash arrays.** Create `args=(-F -- 'alpha' "$test_root/input.txt")` and explain why `"${args[@]}"` preserves the argument count.

**Exercise 12 — Trap.** Add `trap cleanup EXIT` to clean up known-name test files. When does the trap fail to run, requiring an orphan reaper?

**Exercise 13 — Cleanup fail closed.** A `TEST_ROOT` variable is unset or points to the root directory. Write **validation rules on paper or in a stub**, without running real deletion.

**Exercise 14 — Symlink.** A subdirectory inside the sandbox is a symlink to active reports. Propose OS/permission checks and explain why string prefix matching is insufficient.

**Exercise 15 — Races.** Explain what happens if a symlink target changes after `realpath` but before the tool writes the file. Propose directory-handle APIs or permissions to mitigate TOCTOU.

**Exercise 16 — Pester `TestDrive:`.** Write a mock test using `Join-Path $TestDrive 'input.txt'`. Why should desktop paths not be used in the function under test?

**Exercise 17 — PowerShell wildcards.** A filename is `data [sample].txt`. Compare `-Path` and `-LiteralPath`; where do the protections of `-LiteralPath` stop?

**Exercise 18 — PowerShell cleanup.** Write a `try/finally` block that deletes known-name files and deletes the root **only when empty**, without using `-Recurse` to hide unexpected files.

**Exercise 19 — Windows ACLs.** A test runs elevated with its root in `%TEMP%`. Why does this not automatically restrict writes to the test area? What user, token, and ACLs are needed?

**Exercise 20 — Python tempfile.** Use `TemporaryDirectory` and `pathlib` to create UTF-8 input/result files, assert their contents, and verify the directory is gone after the context exits normally.

**Exercise 21 — Python subprocess.** Invoke a Python child using `sys.executable`, `cwd=temp_root`, an allowlisted env, `stdin=DEVNULL`, and a timeout, then assert the output file is only inside the root.

**Exercise 22 — Global environment.** Two tests in the same process set `os.environ["HOME"]` to two different values. Why is there a race? Design isolated environments per child.

**Exercise 23 — HOME/cache.** A tool writes cache files to `~/.cache` even though output is set to Temp. List the variables/configs and permission boundaries to verify.

**Exercise 24 — PATH.** A test prepends a mock `git` to `PATH` in a shared CI process. Analyze the risk to other tests and how to pass the tool path directly or use an isolated `PATH`.

**Exercise 25 — Redirection.** Why can `tool > "$OUTPUT_FILE"` truncate a file even when the tool fails? Design an output path test with clear ownership.

**Exercise 26 — Dry-run.** A tool supports `--dry-run` yet still creates caches and logs. What invariants prove "no data modified"?

**Exercise 27 — Parallel runs.** Design two concurrent runs, each with its own temp root, port/DB schema, and artifact prefix; verify cleanup does not touch the other run's data.

**Exercise 28 — CI pull request.** A workflow testing PR code holds release credentials. Propose how to separate test runners/privileges from the trusted publish stage.

**Exercise 29 — Container bind mount.** A container bind-mounts `/workspace` to host source. Why does removing the container not restore modified host files? Propose read-only mounts and scratch output.

**Exercise 30 — Database rollback.** An integration test uses transaction rollback yet still sends a webhook. Why does database rollback not reverse external side effects?

**Exercise 31 — API sandbox.** Design a test creating a dummy resource via a sandbox endpoint, scoped credentials, run ID, and cleanup by resource IDs; do not use production tokens.

**Exercise 32 — Cloud CLI.** A developer has two cloud profiles, one with production access. How should account, project, region, and IAM be verified before running test operations?

**Exercise 33 — Invariant checking.** Use two synthetic files: a read-only fixture and a writable copy. Assert after the test that fixture contents did not change; explain the limits of checksums.

**Exercise 34 — Failure matrix.** Given timeout, disk full, permission denied, unset path, symlink, re-run, and cancel scenarios, state fail-closed behavior, cleanup, and appropriate error messages.

**Exercise 35 — Capstone exercise.** Design a Bash/PowerShell/Python test suite for a report-conversion tool: synthetic fixtures, per-run root, explicit executable path, inputs/outputs inside the root, secret-free environment, contracted stdin/stdout/stderr, timeout, exit status, cleanup preserving the original error, parallel runs, negative tests for empty path/`..`/symlink, and assertions verifying **no active resource was modified**. Propose a test matrix across Linux, Windows, and WSL without executing real destructive operations.

## 53. Key takeaways

- **Separating test data from active data is an ownership boundary**, not merely naming a folder `test` or enabling `DRY_RUN`.
- **Every run needs its own space**: synthetic fixtures, an atomically created temporary directory, explicit output paths, and cleanup targeting only resources owned by that run.
- **Golden fixtures should be kept read-only**; write tests need dedicated copies and assertions to detect unexpected changes.
- **A script can modify data without calling `rm`**: redirection `>`, `tee`, `sed -i`, `mv`, caches, plugins, database/API writes, and background jobs are all side effects.
- **Bash `mktemp -d`/`trap`, PowerShell `try/finally`/`TestDrive:`, and Python `TemporaryDirectory`** help manage lifecycle, but do not guarantee cleanup after every type of crash or kill.
- **Never recursively delete a path taken from an unconstrained environment variable**. Prefer deleting known-name files and then removing the empty directory; for large trees, use dedicated frameworks and scoped permissions.
- **Quote arguments, use `-LiteralPath` where appropriate, and check symlinks, junctions, mounts, and TOCTOU**. A string prefix, `--`, or a canonical path alone does not prove a sandbox is safe.
- **`cwd`, `HOME`, `TMPDIR`, `PATH`, and inherited environments all affect where a tool reads and writes**. Pass dedicated values to children instead of arbitrarily mutating global runner state.
- **Dry-run, mock, and sandbox are three distinct techniques**. Dry-run may still have side effects; mocks do not prove the real executable; containers can write to the host via bind mounts.
- **OS permissions, credentials, and network scope are the real enforcement layer**. A test process should not have write access to active databases, cloud accounts, or services.
- **CI from untrusted sources must be isolated from release credentials**; automated tests use test/staging services with restricted accounts rather than borrowing production tokens.
- **Parallel runs require run-specific namespaces** for files, ports, databases, queues, and artifacts; avoid overly broad wildcard cleanup.
- **A test passes only when functionality is correct and data outside the sandbox remains safe** according to verified invariants, even on errors, timeouts, and re-runs.
- **Logging and retention must also separate data**: do not dump env/argv containing secrets, do not store real data as test artifacts, and maintain a controlled reclamation process for leftover resources.

**Separating test data from active production data** enables testing Bash, PowerShell, and automation scripts without sacrificing the safety of live systems. Always define **which resources the test owns, how far the process is permitted to make changes, and how to prove there are no out-of-scope side effects**. When these three elements are designed and verified, you can test both success and failure paths reproducibly, traceably, and safely.
