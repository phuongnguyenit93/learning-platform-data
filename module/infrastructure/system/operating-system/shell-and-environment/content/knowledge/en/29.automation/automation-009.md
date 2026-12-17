# Temporary Files, Cleanup, and Recovery After Interruption

## 1. Why Does an Automation Task Need a Cleanup Plan?

Imagine a periodic script that downloads data, extracts it, validates it, and outputs a report. It produces several intermediate files. If every step succeeds, the script deletes them and finishes. Yet what happens when the network drops during download, an operator presses Ctrl+C, the disk fills up, the process gets killed, or the machine loses power?

An under-designed script can leave behind **sensitive files inside a shared temp directory**, a half-written report, a bogus lock blocking future runs, or overwrite good data with corrupt content. Worse, a cleanup command using an unvalidated path can delete **real data by mistake**.

This lesson belongs to the **Automation** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. We apply knowledge of the shell, paths, quoting, environment variables, I/O streams, pipelines, exit codes, and processes—while distinguishing Bash from PowerShell—to write safe, testable jobs. The focus is not "a trick to delete one file", but **the lifecycle of temporary resources and recoverability when a process terminates abnormally**.

### 1.1. Objectives

After this lesson, you will be able to:

- Distinguish temporary scratch data, output artifacts, checkpoints, locks, and data retained for recovery.
- Create **unpredictable, collision-resistant** temporary files/directories, understanding permissions and symlink hazards.
- Use `mktemp`, `umask`, and `trap` in Bash to clean up resources on normal exits or catchable signals.
- Preserve the task's exit code even when cleanup itself can fail.
- Use `try/finally` and `-LiteralPath` in PowerShell, understanding limits when the host is killed.
- Recognize limitations of batch/CMD and use external task/process managers when required.
- Distinguish **atomic visibility** of a rename from **durability** across crashes/power loss.
- Design temp-file staging, pre-publish validation, idempotent retries, and recovery of interrupted jobs.
- Test Ctrl+C, `SIGTERM`, timeouts, disk-full, races, process crashes, and concurrent runs.

### 1.2. Lifecycle of a Safe Job

```mermaid
flowchart TD
    A["Receive request / job ID"] --> B["Validate inputs and target paths"]
    B --> C["Create isolated temp workspace with proper permissions"]
    C --> D["Write intermediate data"]
    D --> E{"Processing step valid?"}
    E -->|"No"| F["Mark failed and run safe cleanup"]
    E -->|"Yes"| G["Validate artifact + prepare commit"]
    G --> H{"Can publish intact?"}
    H -->|"No"| F
    H -->|"Yes"| I["Publish via defined protocol"]
    I --> J["Clean temp files + record outcome"]
    F --> K["Return error code, retain recovery info if needed"]
    J --> L["Return success code"]
```

Key point: **cleanup is a designed phase**, not hoping the final line of a script always executes.

## 2. Classify Resources Before Deleting

Not every file appearing mid-run is a "deletable temp file".

| Category | Example | Common Policy |
| --- | --- | --- |
| **Scratch/intermediate** | Extracted archives, intermediate transform files | Delete on job finish or failure unless needed for investigation |
| **Staged output** | `.report.tmp.XYZ` prepared for publish | Promote to official artifact only after validation |
| **Published artifact** | Committed `report.json` | Never delete during routine cleanup |
| **Checkpoint** | Processed up to record 5,000 | Retain per retention policy to resume if designed |
| **Journal/manifest** | Job state `PREPARED`/`COMMITTED` | Used for recovery; never delete casually |
| **Lock/lease** | Signal that a job holds a resource | Must enforce ownership and stale-lock rules |
| **Diagnostic** | Secret-redacted error logs | Retain/delete per investigation and security policy |

### 2.1. Temporary Files Differ From Published Artifacts

A `report.tmp` file may hold **unvalidated** data. Publishing transitions it into a trusted artifact. Never let consumers read a temp file as if it were the final result.

In checkpointed systems, some "intermediate files" are actually **recovery state**. Wiping everything in `finally` destroys resumability. Identify explicitly **what to delete immediately**, **what to delete only after commit**, and **what requires retention**.

### 2.2. Ownership Determines Cleanup

A script should delete only resources **it created itself or was explicitly assigned to manage**. Never run `rm -rf /tmp/*` or `Remove-Item -Recurse $env:TEMP\*` to "tidy up": those directories belong to other processes and users too.

Safety rules:

1. Create an **isolated workspace per run** with a distinct name.
2. Save the real workspace path right upon creation.
3. Clean up **only that exact workspace**.
4. Never pass raw user input into recursive deletion.
5. Never assume files sharing a prefix share the same owner.

### 2.3. State Labels Mean More Than File Existence

File existence of `report.json` does not prove all bytes were written. One clean layout:

```text
job-84/
  state.json             # checkpoint/manifest state
  staging/               # owned solely by job 84
  logs/                  # governed by retention
published/
  report-84.json         # considered complete only after publish
```

This is a conceptual layout; you do not need to create these files for the exercises. Larger systems may use databases/object stores instead of filesystems; **ownership and commit principles remain similar**, while atomicity/durability mechanics differ.

## 3. Creating Temporary Files Safely: Do Not Hardcode Fixed Names

Dangerous pattern:

```sh
# DO NOT USE in shared locations or with real data:
temporary=/tmp/export.tmp
echo "data" > "$temporary"
```

Another process could use the same path; in shared environments, an attacker could pre-plant a file/symlink pointing to a sensitive location. `>` redirection **overwrites** existing targets if permissions allow.

### 3.1. Random Names Are Not Enough: Creation Must Be Exclusive

A sound strategy uses an API that **atomically creates a new file and fails if it already exists**, typically `O_CREAT | O_EXCL` on POSIX or `FileMode.CreateNew` in .NET. That matters more than appending a PID/timestamp to the filename.

Names like `report-$$.tmp` collide over time and are predictable. GUIDs/UUIDs have tiny collision odds yet should still pair with **exclusive-creation primitives** to avoid TOCTOU (*time-of-check to time-of-use*).

### 3.2. Choose the Right Temp Directory

Environments may set `TMPDIR` on Unix or `TEMP`/`TMP` on Windows. These are **location hints**, not absolute guarantees. An env-supplied temp directory may be missing, full, unpermitted, or on a different filesystem from the target output.

Some jobs should create temp files inside **the target directory** to enable same-filesystem atomic renames. Jobs handling secrets need **isolated workspaces with strict permissions**. Pick based on security/commit goals rather than one immutable default path.

### 3.3. Permissions and `umask`

In POSIX shells, `umask` restricts permissions on newly created files/directories. For intermediate files holding sensitive data, commonly use:

```sh
umask 077
```

When programs create files with standard modes, `umask 077` strips group/others permissions. **It does not fix existing files' permissions**, override default ACLs on every filesystem, or defend against same-UID attackers/superusers.

Set `umask` inside a **scoped script/subshell**, avoiding mutating an operator's interactive session permanently.

### 3.4. Sticky Bit Does Not Solve Every Risk

On Unix, shared temp directories usually carry the sticky bit restricting who may unlink entries. Yet relying solely on the sticky bit **does not prevent** predictable names, symlink races, overly permissive modes, or unauthorized reads of unprotected data.

Never alter `/tmp` permissions; create **private workspaces with proper permissions**.

### 3.5. Symlinks, Hard Links, and Target Paths

If cleanup runs with elevated privileges or follows untrusted paths, a symlink/hard link can divert writes, `chmod`, or deletes onto unintended targets. OSes provide various race/symlink protections, yet practical rules remain:

- Never use predictable temp names in directories writable by others.
- Never reopen a file by an untrusted path after an `exists` check assuming it is still the same object.
- Hold open file descriptors/handles when APIs permit.
- Never run recursive cleanup on paths read from untrusted input.

## 4. Bash: `mktemp` for Private Workspaces

`mktemp` is common on GNU/Linux, BSD, and macOS, though **not mandated by every POSIX sh**. Options/templates vary across implementations. When adopting these patterns, confirm the environment provides `mktemp -d`.

### 4.1. Creating a Dedicated Temporary Directory

```bash
#!/usr/bin/env bash
set -u
umask 077

work_dir="$(mktemp -d)" || {
    printf 'Cannot create temp directory\n' >&2
    exit 2
}

printf 'Workspace: %s\n' "$work_dir"
```

`mktemp -d` creates a uniquely named directory per implementation; the script uses the result **only if creation succeeded**. Double quotes keep the path as one argument even when containing spaces.

This snippet **has no cleanup yet**; it illustrates creation only. Next, we combine `trap` and path checks to clean up on time.

### 4.2. Do Not Blindly Reuse Old Workspaces

Every fresh run should create a fresh directory. If **resuming** is needed, track checkpoints/manifests by job ID and ownership rather than scanning temp prefixes and assuming everything belongs to your job.

An old directory might belong to a live process, hold artifacts from an interrupted session, or have been tampered with. Cleanup needs **strict ownership scope**, never blindly matching `job-*`.

### 4.3. Temp Files vs. Temp Directories Serve Different Needs

- A single temp file fits a single output, e.g., `mktemp "$target_dir/.report.XXXXXX"` inside the destination directory on systems supporting that template syntax.
- A workspace directory fits multi-file staging, archive extraction, and logs.
- Staging files must live on the same filesystem as the destination if relying on **same-filesystem atomic rename**.

Never mix **processing temp** in `/tmp` with **commit staging** on another volume expecting `mv` to remain atomic: cross-filesystem moves fall back to copy+delete.

## 5. Bash: Cleaning Up Temp Files With `trap` While Preserving Exit Status

In Bash, `trap` registers actions on signals or shell exit (`EXIT`). This ties **cleanup to the script's lifecycle**.

### 5.1. Complete Pattern for a Private Workspace

This example runs in Bash with common `mktemp -d` and `rm --`. It creates/deletes only the temp directory **created by this run**, touching nothing outside the workspace.

```bash
#!/usr/bin/env bash
set -u
umask 077

work_dir=''

cleanup() {
    local original_status=$?
    local final_status="$original_status"

    # Prevent EXIT trap from re-firing when this function calls exit.
    trap - EXIT HUP INT TERM

    if [[ -n "$work_dir" && -d "$work_dir" ]]; then
        if ! rm -rf -- "$work_dir"; then
            printf 'Cannot remove private workspace\n' >&2
            if (( final_status == 0 )); then
                final_status=70
            fi
        fi
    fi
    exit "$final_status"
}

trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP

work_dir="$(mktemp -d)" || {
    printf 'Could not create workspace\n' >&2
    exit 2
}

printf 'staged value\n' > "$work_dir/result.txt" || exit 3
[[ -s "$work_dir/result.txt" ]] || exit 4
printf 'Demo completed\n'
```

Key details:

1. `work_dir=''` is initialized before registering traps: if temp creation fails, cleanup will not see an uninitialized variable.
2. `mktemp -d` returns the path **only on success**.
3. `trap cleanup EXIT` runs cleanup whenever the shell **performs an exit**.
4. `trap 'exit 130' INT` and `trap 'exit 143' TERM` turn catchable signals into `exit`, triggering the `EXIT` trap.
5. `local original_status=$?` must be the very first statement inside `cleanup` to preserve the prior exit code.
6. `trap - EXIT ...` clears traps before the final `exit` to avoid infinite recursion.
7. `rm -rf -- "$work_dir"` runs strictly on the script-created, private path; never replace `work_dir` with untrusted input.
8. If the main work succeeded yet cleanup failed, code `70` ensures **cleanup failures are not silently masked as clean success**. That is an **application-chosen example code**, not a universal standard.

**Guarantee scope:** this pattern does not run if the script receives `SIGKILL`, loses power, suffers disk failure, or is terminated before traps execute. Nor does it auto-clean temp files created **elsewhere by child processes**.

### 5.2. Why Must `$?` Be Saved Before Cleanup?

Broken snippet:

```bash
cleanup_wrong() {
    rm -f -- "$temp_file"
    printf 'cleanup done\n'
    exit $?
}
```

`$?` at `exit` holds the status of **printf** (usually 0), discarding the main task's failure. The script can report success even though the main step failed.

Conceptually sound pattern:

```bash
cleanup_correct() {
    local status=$?
    # Remove only a file created by this script.
    if [[ -n "$temp_file" ]]; then
        rm -f -- "$temp_file" || true
    fi
    return "$status"
}
```

Inside an `EXIT` trap, `return` lets the shell proceed exiting with the proper status, though when an explicit **cleanup-failure policy** or signal handling is required, section 5.1's explicit `exit` is clearer. Never let cleanup commands dictate the task's exit code without an explicit policy.

### 5.3. `set -e` Does Not Replace Deliberate Error Checking

`set -e` (*errexit*) in Bash has contextual exceptions: `if` conditions, AND/OR lists, command substitutions, functions called from conditionals, and pipelines. Hence:

```bash
set -e
step_a
step_b
```

is not a guarantee that "every failure anywhere triggers cleanup as I expect". Instead:

- Check critical steps with `if command; then ... else ... fi` or `command || exit code` where appropriate.
- Check **producer** status in pipelines, not only log viewers.
- Avoid errors in cleanup before saving the original exit code.
- Maintain explicit error paths for validation, timeouts, and write failures.

With `set -u`, never read uninitialized variables inside traps. Using `${work_dir-}` also protects against unset variables.

### 5.4. Idempotent Cleanup

A good cleanup function can run repeatedly without harm:

- File already missing: never delete another file by mistake.
- Workspace never created: never run delete on an empty path.
- Artifact already published: never delete the official artifact.
- Child or reader already stopped: never send kill to a recycled PID.

`rm -f` ignores nonexistent files, yet **does not automatically make arbitrary commands idempotent** if paths could point elsewhere or cleanup has side effects.

## 6. Signals, Ctrl+C, and Limits of `trap`

On POSIX, processes receive signals like `SIGINT`, `SIGTERM`, and `SIGHUP`. Bash supports `trap` for catchable signals, yet **some terminations cannot be caught or cleaned up in-process**.

### 6.1. Common Signals in a Job

| Signal | Typical Trigger | Trappable? |
| --- | --- | --- |
| `INT` | User presses Ctrl+C in terminal in many setups | Normally yes, depending on process setup |
| `TERM` | Scheduler/CI/service requests termination | Normally yes |
| `HUP` | Controlling terminal/session hangs up in some setups | Normally yes |
| `KILL` | Forced process termination | **No** |
| `STOP` | Suspends process | **No** |

Never promise Ctrl+C triggers a specific trap identically in every case. Terminals send signals to the **foreground process group**; shells, children, wrappers, and interactive/non-interactive modes behave differently.

### 6.2. `EXIT` Is Not a System-Wide `finally`

`trap 'cleanup' EXIT` runs when the shell exits along a supported exit path. It **cannot run** if:

- The process receives `SIGKILL`.
- The machine loses power or the kernel panics.
- The process is killed before the shell can run handlers.
- Runtime corruption prevents the shell from continuing.

Critical jobs therefore need **next-run recovery mechanisms** alongside normal-exit cleanup.

### 6.3. Traps Can Be Delayed While the Shell Waits on a Child

In Bash, while waiting for a foreground command, trapped signal delivery may wait until that child finishes or wait state changes. A child ignoring signals or blocked on I/O can make a trap appear "broken".

Never treat traps as millisecond-accurate deadlines or assume they kill all children/grandchildren. For reliable cancellation, use timeouts/process supervisors paired with process groups or Job Objects.

### 6.4. Why `trap cleanup INT TERM` Alone May Not Exit

If a handler cleans up and simply returns without exiting, the script can keep executing subsequent commands. That is why section 5 uses:

```bash
trap 'exit 130' INT
trap 'exit 143' TERM
```

to route through `EXIT`. Codes 130/143 follow **Bash convention** (`128 + signal`), not a universal OS business-error standard.

### 6.5. Killing the Shell Does Not Automatically Kill Children

A script may start background tools. When the script stops, those children **may keep running** depending on process groups, OS, and launch flags. During cleanup, sending `kill` to an unverified PID risks hitting an unrelated process after PID reuse.

To manage children, retain **proper handles/process objects**, wait for exit where possible, and use job-scoped process groups/Job Objects. Never read a stale PID from a file and signal it blindly.

### 6.6. Never Keep a Lock Just to "Guard Cleanup" After Death

A plain lock file can remain after a crash. Checking existence alone to conclude "job is still running" blocks future runs forever. Conversely, deleting locks arbitrarily because they "look old" lets two jobs run simultaneously.

Later sections distinguish **kernel-managed locks** from **marker files**, along with recovery strategies.

## 7. PowerShell: `try/finally` and Script-Owned Temporary Files

In PowerShell, `try { ... } finally { ... }` runs cleanup whenever control exits `try` along handleable paths. To create a temp file, .NET offers `[IO.Path]::GetTempFileName()`: this **actually creates a new file**, rather than merely returning an unused name to open later.

### 7.1. Creating, Writing, and Deleting a Temp File

```powershell
$ErrorActionPreference = 'Stop'
$tempFile = [System.IO.Path]::GetTempFileName()

try {
    Set-Content -LiteralPath $tempFile -Value 'demo data' -Encoding UTF8

    if (-not (Test-Path -LiteralPath $tempFile -PathType Leaf)) {
        throw 'Staging file is missing.'
    }

    Write-Output 'Demo file has been staged'
}
finally {
    if (Test-Path -LiteralPath $tempFile -PathType Leaf) {
        Remove-Item -LiteralPath $tempFile -Force -ErrorAction Stop
    }
}
```

The file holds demo data only, sits in the process temp directory, and cleans up **strictly the exact path the API created**. Never replace `$tempFile` with `$env:TEMP` or a parent folder with `-Recurse`.

`GetTempFileName()` can fail if temp is inaccessible, full, or hits internal limits in older runtimes. It creates **one file**; jobs needing multiple intermediates need an isolated workspace directory created securely for the threat model.

### 7.2. Why Does `-LiteralPath` Matter?

In PowerShell, `-Path` interprets wildcards like `*`, `?`, or `[ ]`. When acting on exact generated temp files or literal data filenames, `-LiteralPath` prevents unintended wildcard expansion.

However, `-LiteralPath` **does not verify path trustworthiness** or shield untrusted paths from symlinks/races. Verify path origin and filesystem permissions separately.

### 7.3. Cleanup When Exceptions Occur

```powershell
$tempFile = [IO.Path]::GetTempFileName()
$primaryError = $null

try {
    throw 'Processing failed'
}
catch {
    $primaryError = $_
    throw
}
finally {
    try {
        if ([IO.File]::Exists($tempFile)) {
            [IO.File]::Delete($tempFile)
        }
    }
    catch {
        if ($null -ne $primaryError) {
            Write-Warning 'Cleanup also failed; primary error is retained.'
        } else {
            throw
        }
    }
}
```

This example **intentionally throws** to prove `finally` executes; it is a test, not a success script. Real apps should emit structured, non-sensitive cleanup diagnostics and choose an explicit exit code if cleanup fails. Unhandled exceptions inside `finally` can mask the original exception.

### 7.4. PowerShell `finally` Cannot Survive Every Interruption

Normally `finally` executes when `try` exits or handles exceptions. However, **process kills, host crashes, and power loss** bypass it. Ctrl+C behavior also depends on host, PowerShell version, and pipeline state; never guarantee `finally` always runs on every Ctrl+C.

For power-loss resilience, pair `try/finally` with **staged outputs, manifests/checkpoints, and startup recovery**.

### 7.5. Save Native Process Exit Codes Before Cleanup

```powershell
& some-native-tool --check
$taskCode = $LASTEXITCODE

# Cleanup managed inside try/finally in the appropriate scope.
if ($taskCode -ne 0) {
    exit $taskCode
}
```

This is a syntax pattern; run only when `some-native-tool` is installed and trusted. Capture `$LASTEXITCODE` immediately after the native call before another native tool updates it. Spawn failures need separate handling; stale `$LASTEXITCODE` does not reflect spawn errors.

### 7.6. Close Handles Before Deleting Files

On Windows, deleting a file fails if a process or library still holds an open handle without delete sharing. `Remove-Item -Force` does not mean "override all handle locks".

A clean order is: stop/wait for children using the file → flush/close streams → dispose handles → delete **only the exact temp file** → log errors if cleanup fails.

For .NET `FileStream` or `Process` objects, call `Dispose()` or use scoped wrappers rather than deleting filenames while handles remain open.

## 8. CMD/Batch: Cleaning Up Along Planned Paths and Interruption Limits

CMD has no full equivalent to Bash `trap EXIT` or PowerShell `try/finally`. `setlocal/endlocal` scopes batch environment changes, **not file cleanup hooks when killed**.

### 8.1. Controlled Demo Directory Pattern

```bat
@echo off
setlocal

rem Example only: %RANDOM% is NOT cryptographically secure.
set "WORK=%TEMP%\batch-demo-%RANDOM%-%RANDOM%"
if exist "%WORK%\" (
    echo Demo folder already exists 1>&2
    exit /b 2
)

mkdir "%WORK%"
if errorlevel 1 exit /b 3

> "%WORK%\stage.txt" echo Demo data
if errorlevel 1 (
    set "TASK_RC=4"
) else (
    set "TASK_RC=0"
)

rem Remove only the directory created in this demo.
if exist "%WORK%\" rd /s /q "%WORK%"
endlocal & exit /b %TASK_RC%
```

**Mandatory limitation to understand:** this is a **batch illustration**, not a secure temp-creation technique against adversaries able to plant files/symlinks/reparse points in shared directories. `%RANDOM%` is non-cryptographic and `if exist` before `mkdir` has a **race condition**.

For sensitive data or privileged jobs, prefer .NET/dedicated executable exclusive-create APIs in properly permissioned directories. `rd /s /q` is highly destructive on wrong paths; run only in lab exercises, never turning it into `rd /s /q "%TEMP%"`.

### 8.2. Capture `ERRORLEVEL` Before Cleanup

```bat
@echo off
some-tool.exe
set "TASK_RC=%ERRORLEVEL%"
rem Cleanup happens here, targeting only this job's files.
exit /b %TASK_RC%
```

Syntax illustration; run only when `some-tool.exe` exists. Never read `%ERRORLEVEL%` after `del`/`rd` commands expecting it still reflects the earlier tool. Inside parenthesized blocks, `%VAR%` expands at parse time; if placing operations inside one block, design variable expansion carefully for CMD.

### 8.3. Ctrl+C, Console Close, and Task Scheduler

Batch Ctrl+C/console control behavior varies by host; there is no language-level `finally` guaranteeing cleanup across all interruptions. Task Scheduler can terminate overdue tasks, leaving **batch-created files behind**.

Therefore, for durable batch workflows:

- Keep temporary resources inside a job-owned workspace.
- Use status/manifests to track which step the job reached.
- Run recovery/garbage collection on rerun.
- Never wipe all of `%TEMP%` just because the scheduler reported a task failure.
- When complex transactions/cancellations are needed, switch to PowerShell or a language with proper process/filesystem APIs.

### 8.4. Do Not Use `%DATE%` and `%TIME%` for Exclusive Temp Names

Date/time formatting depends on locale and can include `/` or `:`, which are illegal in Windows filenames. Two processes launching in the same tick also collide. **Human-readable log names** differ from **exclusive file-creation primitives**.

## 9. Atomic Publish: Write to Temp First, Publish Second

A reporting job must ensure readers never observe **half-written** files. Common pattern:

1. Create a staging file **on the same filesystem as the target**.
2. Write all data into the staging file.
3. Flush/close handles and **validate data**.
4. Use an OS-appropriate rename/replace operation to **publish**.
5. Clean up staging if publishing fails.

### 9.1. Flow From Staging to Published

```mermaid
flowchart LR
    A["Create staging file on same filesystem"] --> B["Write content"]
    B --> C["Flush/close + validate"]
    C --> D{"Schema and permissions valid?"}
    D -->|"No"| E["Do not publish; cleanup or quarantine"]
    D -->|"Yes"| F["Rename/replace per FS mechanism"]
    F --> G{"Publish succeeded?"}
    G -->|"Yes"| H["Consumer receives published artifact"]
    G -->|"No"| E
```

**Crucial distinction:** *atomic visibility* means readers observe **either the old name or the new name**, never a half-renamed intermediate state within filesystem guarantees. *Durability* across power loss is separate, potentially requiring `fsync`/flushing file and directory metadata plus storage/hardware guarantees.

### 9.2. Bash Example: Publishing a Small File in a Lab Directory

**Run strictly inside an exercise directory** where you have write permissions, ensuring `report.json` holds no data worth keeping; this example **replaces the target file**.

```bash
#!/usr/bin/env bash
set -u
umask 077

target_dir="$(pwd -P)" || exit 2
target="$target_dir/report.json"
stage=''

cleanup() {
    local result=$?
    trap - EXIT
    if [[ -n "$stage" && -e "$stage" ]]; then
        rm -f -- "$stage" || true
    fi
    exit "$result"
}
trap cleanup EXIT

# GNU/BSD mktemp supports template endings with six X chars.
stage="$(mktemp "$target_dir/.report.XXXXXX")" || exit 3

printf '{"result":"ok","rows":12}\n' > "$stage" || exit 4
[[ -s "$stage" ]] || exit 5

# Replace this check with real parser/schema validation.
mv -f -- "$stage" "$target" || exit 6
stage=''
printf 'Published: %s\n' "$target"
```

Here, `stage` sits in **the same directory** as the target, avoiding cross-filesystem moves. On common POSIX filesystems, same-filesystem renames provide atomic **name-publication visibility**, though not every environment, mount, network filesystem, or operation shares identical guarantees.

**Never treat `[[ -s "$stage" ]]` as full JSON validation.** It checks only non-empty size. In production, parse JSON/schema, verify record counts, checksums, and business invariants before publishing.

**Never assume `mv -f` guarantees crash durability:** data may still sit in caches. Where strict durability is needed, use proper write/flush/fsync APIs on both file and directory, and verify filesystem guarantees.

### 9.3. Atomic Rename Has Limitations

| Scenario | Immediately Safe to Assume Atomic? |
| --- | --- |
| Same-filesystem rename on supporting POSIX FS | Usually provides rename atomic visibility |
| Copying file from drive A to drive B | **No** atomic rename across filesystems |
| Replacing an open file on Windows | Depends on API, sharing modes, and filesystem |
| Network/object storage | Must follow service contract, never infer from local POSIX |
| Process dies mid-write to staging | Staging may be partial; prior artifact remains intact |
| Power loss right after `rename` | Atomic visibility alone does not guarantee durability |

When multiple files must publish **together**, single-file renames do not form a multi-file transaction. Use **versioned manifests/pointers** or database/object-store transactions depending on the application.

### 9.4. PowerShell/Windows: Do Not Automatically Treat `Move-Item` as Atomic Replace

PowerShell provides `Move-Item`, yet behavior when the target exists, is open, or spans filesystems varies across versions and platforms. For Windows atomic replacement, .NET provides `File.Replace` under supported conditions or OS-level APIs; design backup/recovery and test on the actual target filesystem.

No single `Move-Item -Force` expression guarantees **atomicity + durability + rollback** across all paths and Windows versions.

### 9.5. Public Artifacts Should Have Clear Identifiers/Versions

Another strategy produces immutable artifacts:

```text
published/
  report-20261204-001.json
  report-20261204-002.json
  current-manifest.json
```

Consumers read the manifest to find the **committed version**. Updating only the manifest at publish time prevents readers from seeing mixed-version file sets. Publishing the manifest itself still requires matching atomic/durable commits, checksums, and handling missing-target edge cases.

## 10. After a Crash, Who Cleans Up Leftovers?

A process killed by `SIGKILL` or power loss **cannot run its own cleanup after dying**. To prevent unbounded temp buildup and enable recovery, a mechanism must run **on the next execution or via an independent component**.

### 10.1. Recovery Does Not Mean Deleting All Old Files

A temp folder from yesterday could be:

- Leftovers from a crashed job safe to delete.
- Workspace of a legitimately long-running active job.
- A checkpoint needed to resume.
- A staged artifact awaiting commit.
- Forensic evidence retained for incident investigation.
- Another user's directory with a similar name.

Therefore, "delete everything older than 24 hours" **is unsafe by default**. File age proves neither ownership nor job status.

### 10.2. Minimal Metadata for a Recoverable Job

Example logical manifest:

```json
{
  "job_id": "export-84",
  "attempt_id": "a1",
  "state": "STAGING",
  "created_at": "2026-12-04T07:30:00Z",
  "workspace": "work/export-84/a1",
  "output": "published/report-84.json",
  "expected_format": "json",
  "owner": "report-service"
}
```

This is an **illustrative model**, not a file to hand-create on shared machines. In practice, never trust a `workspace` field from an unverified manifest to pass to `rm -rf`. Verify **provenance, canonical path, permitted root scope, ACLs, and ownership**.

### 10.3. State Machine Enabling Recovery

A state model:

```text
NEW -> RUNNING -> STAGED -> VERIFIED -> COMMITTED
                \            \
                 \-> FAILED     \-> FAILED
                       |
                       v
                    CLEANED
```

Each state transition must carry clear meaning:

- `RUNNING`: job may be writing intermediates.
- `STAGED`: temporary artifact exists, not yet validated.
- `VERIFIED`: artifact passed validation, not necessarily published yet.
- `COMMITTED`: consumers are permitted to read the official artifact.
- `FAILED`: error occurred; partial output may remain.
- `CLEANED`: job temporary resources reclaimed or moved to retention.

A crash can occur **between writing data and updating the manifest**. Thus define handling for *every ambiguous state* rather than assuming manifest and filesystem always stay in sync.

### 10.4. Invariant-Driven Recovery

Instead of timestamps alone, define **invariants**:

1. Only the job owning a workspace may modify it.
2. Consumers use a file only when a **valid commit marker/manifest** exists.
3. Retries never publish the same business result twice.
4. Inactive workspaces are reclaimed only after **verifying lease/ownership**.
5. Cleanup failures are recorded and safely retryable.

These are design invariants; tools do not enforce them automatically just because you named those states.

### 10.5. Startup Recovery Check Order

A job controller can:

1. Verify **manifest and permissions** of the recovering job.
2. Determine via reliable locks/leases whether the prior attempt/owner is still active.
3. Reconcile manifest state against staging files and published artifacts.
4. If validly committed, **do not republish**; clean up leftovers only.
5. If staging is valid yet uncommitted, consider resuming commit if protocol allows.
6. If staging is incomplete/invalid, mark failed and clean/quarantine per retention.
7. Log recovery outcome and never delete outside workspaces proven owned by the job.

If only a PID was stored in a file, **the PID may have been reused** after the old process died. Hence `kill -0 PID` or seeing a matching PID running **is insufficient** to confirm the old job is still alive.

### 10.6. Dedicated Recovery Workers

Some systems run a periodic **janitor/reaper** rather than expecting each job to clean all orphans. A janitor needs:

- A registered list of workspaces/jobs with explicit ownership.
- Retention, TTL, and quota policies.
- Reliable checks preventing touching live active resources.
- Least-privilege permissions, logging, and dry-run modes.
- Quarantine for suspicious data rather than instant deletion.

Never schedule a cron job sweeping all of `/tmp` or Windows temp deleting "unfamiliar" files.

## 11. Retries and Idempotency

An interrupted job may have already **sent a server request, created a file, updated a database, or sent an email** before failing. Uncontrolled retries can duplicate side effects.

### 11.1. "Safe to Re-Run" Differs From "Emits Identical stdout"

An idempotent operation satisfies the idea: executing it again **causes no extra side effects beyond the desired target state**. It does not need to print identical stdout, especially when timestamps, temp IDs, or "already exists" messages appear.

Examples:

| Action | Can Be Idempotent? | Condition |
| --- | --- | --- |
| Writing same file by content hash | Yes | Touch no out-of-scope files; verify hash |
| Sending a plain email | Usually no | Retries can double-send |
| `mkdir` on an existing directory | Possibly | Verify exact owner/path |
| Overwriting report after validation | Possibly | Deterministic content and no concurrent writers |
| Appending a log line | Usually no | Every retry adds a line |
| Creating an order via API | Depends | Needs idempotency key and server support |

### 11.2. Job ID and Attempt ID Serve Two Needs

A **job ID** represents one business request; an **attempt ID** represents one execution attempt. During retries:

```text
job-84
  attempt-a1   -> crashed at STAGED
  attempt-a2   -> resumed / recomputed
  final output -> report-84.json
```

Keeping the two IDs separate lets cleanup target **strictly the attempt's workspace**, while idempotency logic prevents the job from publishing/repeating business effects.

### 11.3. You Cannot Deduce the Whole Transaction From `exit code`

A process may return code 1 after mutating a file or firing a request. A timed-out process may still be executing. Before retrying:

- Confirm the previous run stopped and ownership transferred.
- Inspect artifact/server state.
- Ensure valid locks/idempotency keys or transactions.
- Identify which steps can repeat and which need compensation.

**Never** treat `exit code != 0` as proof that zero side effects occurred.

### 11.4. Checkpoints Must Be Verifiable

A checkpoint like `last_line=5000` helps only if:

- Inputs did not change between runs or carry a version/hash.
- It clearly distinguishes "committed through line 5000" from temporary processing.
- Outputs are written in a resumable way without duplicating records.
- Checkpoint state is stored durably per requirements.

If inputs changed yet execution resumes by line number, data gets dropped or duplicated. You may need **input digests, source snapshot IDs, or durable offsets** instead of a bare line counter.

### 11.5. Interruption Errors Must Appear in the Contract

A job orchestration API should distinguish at least:

```text
SUCCEEDED
FAILED_VALIDATION
FAILED_EXECUTION
CANCELLED
TIMED_OUT
RECOVERY_REQUIRED
```

After a timeout, it may be unknown whether the child stopped; a `RECOVERY_REQUIRED` status prevents callers from **declaring success or retrying blindly**.

## 12. Locks, Leases, and Concurrency

Two jobs writing the same target file can corrupt data even when both have clean cleanup handlers. You need **target-resource ownership**.

### 12.1. An Existing Lock File Is Not a Kernel Lock

Example:

```text
/var/run/report.lock
```

If a program checks existence and then creates it, **check-then-create** has a race. If it crashes, the file lingers forever.

Stronger approaches use OS atomic lock/creation primitives or proper APIs, holding a **lock handle** while working. Still, guarantees vary between local and network filesystems.

### 12.2. `flock` Is One Mechanism, Not Universal Across All OSes

Many Linux hosts provide `flock`:

```bash
flock -n /path/to/trusted/report.lock command args...
```

This is a **syntax illustration**; never run against untrusted paths or unverified commands. `flock` is not a mandatory POSIX command, and behavior on network filesystems, NFS, and non-cooperating processes must be tested.

Advisory locks block only processes **cooperating under the same lock mechanism**; a writer bypassing the lock can still overwrite files.

### 12.3. `mkdir` as an Ownership Primitive

On some filesystems, atomically **creating a new directory if absent** can serve as a simple job lock. Yet if the process dies, the lock directory remains and needs recovery.

Never delete a lock directory merely because it is "older than 5 minutes": valid jobs can run longer than 5 minutes. Use leases/heartbeats and fencing suited to your system's concurrency guarantees.

### 12.4. Time-Bounded Leases and Fencing Tokens

In distributed systems, a lease can expire while the old process **is still running** (e.g., due to network stalls or GC pauses). If the old process can still write after a new job takes the lease, two writers overlap.

Monotonically increasing **fencing tokens** issued by a trusted coordinator let storage/servers reject writes from stale owners. This is an advanced invariant: timestamps in lock files never provide fencing.

### 12.5. Locks Also Need Cleanup Without Deleting Others' Locks

When holding a lock by handle, release/close it during cleanup. When using lock marker files, verify tokens/ownership before deleting. No generic "delete old lock files" command is universally safe.

### 12.6. Multiple Processes Publishing the Same Filename

If jobs A and B both publish `report.json`, even with atomic `mv`, **last writer wins** can violate business rules. Strategies:

- Each job publishes a file with a **unique version/ID**.
- Lock around publishing the shared path.
- Compare version/generation for conditional commits.
- Route writes through a single-writer service.

"Atomic replace" does not mean "no logical race between two writers".

## 13. Resource Limits, Sensitive Data, and Temp Lifecycles

Temp files are not free. A job creating 10 GiB of intermediate files per run, interrupted 20 times, rapidly fills disks even inside a folder named "tmp".

### 13.1. Out of Space Is a Normal Failure to Handle

File writes can fail when:

- Disk or quota runs out.
- Inodes or file-count limits exhaust.
- Write permissions revoke.
- The filesystem remounts read-only.
- Another process unlinks/swaps the path mid-run.
- Process file descriptor limits are reached.

**Never assume a write succeeded merely because the file exists.** Check I/O return codes, flush/close handles, and validate size/checksum/schema afterward.

### 13.2. Reservations and Quotas

Before heavy processing, estimate staging size and check free space. Still, **an initial space check does not reserve space for you**: another job can fill the filesystem immediately afterward.

Therefore:

- Enforce per-job byte/file limits if supported by the framework.
- Bound concurrent jobs and retry counts.
- Monitor workspace disk usage and file counts.
- Catch real write failures rather than trusting upfront estimates.
- Run garbage collection governed by ownership and retention.

### 13.3. Temporary Data Still Needs Security Protection

Temp files may hold access tokens, PII, decrypted outputs, or database extracts. A random folder name **does not protect data** if permissions are overly broad.

Principles:

1. Pick parent directories with strict ACLs/permissions.
2. Create files/directories exclusively, never with guessable names.
3. Restrict permissions at creation time; avoid "create world-readable then chmod" windows.
4. Avoid printing sensitive paths or raw content into public logs.
5. Maintain clear retention and cleanup policies.
6. Where at-rest protection is required, enforce encryption/storage policies.

### 13.4. Deleting a File Does Not Guarantee Physical Erasure

`rm` or `Remove-Item` removes directory entries/metadata, **without guaranteeing bytes were overwritten** across SSD wear-leveling, snapshots, backups, journals, caches, or copy-on-write filesystems.

For truly sensitive data, enforce encryption at rest, key lifecycle, retention, and system-supported sanitization mechanisms. Never promise "cleanup securely wiped all traces" just because delete exited 0.

### 13.5. Temporary Storage in Containers and CI

In containers/job runners, temporary storage may:

- Vanish when the container/job exits.
- Persist inside a mounted volume.
- Be shared with other jobs on a host.
- Have tight quotas.
- Retain prior state on reusable self-hosted runners.

Never assume "container gone means temp files gone" if staging resides on a **persistent volume**. Conversely, resumable checkpoints become useless if placed on ephemeral storage wiped on restart.

### 13.6. Error Cleanup Without Losing Evidence

When an unreproducible failure occurs, you may need to keep selected files for debugging. Yet keeping entire workspaces forever leaks data and fills disks.

A balanced policy:

- Clean scratch immediately by default.
- Retain **selected artifacts** with expiry, size caps, and ACLs.
- Redact secrets in logs.
- Tag with job ID, failure class, and creation time.
- Purge automatically once retention expires.

## 14. Cleaning Up Child Processes, Sockets, and Non-File Resources

An automation script can launch background processes, open pipes, hold sockets, or hold file locks. Deleting a temp directory **before stopping processes using it** can leave children writing to unlinked paths, throwing errors, or recreating files.

### 14.1. Typical Cleanup Ordering

A sound sequence:

1. Stop accepting new work.
2. Record cancelling/failed state if persistent metadata exists.
3. Request child processes to stop gracefully via tool-supported mechanisms.
4. Wait for a grace period, then escalate if required and permitted.
5. Close pipes, sockets, streams, and lock handles.
6. Collect exit statuses and remaining outputs.
7. Remove job-owned scratch workspaces.
8. Retain checkpoints/artifacts/logs per retention policy.

Not every tool needs exactly eight steps, yet cleaning **processes → handles → files** avoids many locked-file errors.

### 14.2. Bash Background Jobs and `wait`

A Bash script might do:

```bash
long_running_tool &
child_pid=$!
wait "$child_pid"
child_status=$?
```

This is a **syntax pattern**; it will not work if `long_running_tool` does not exist. `$!` holds the PID/job ID of the latest background command in that shell; use it inside the right shell and immediately.

`kill "$child_pid"` does not guarantee the entire process tree stopped; the child may have spawned grandchildren. Never save an old PID to a file and reuse it later without verifying process ownership.

### 14.3. Graceful Shutdown Before Forced Termination

In Bash, `TERM` normally requests graceful stop; `KILL` prevents running handlers. Still, children can **ignore TERM** or OSes handle signals differently; shutdown scripts need deadlines/grace periods.

A supervisor can manage whole process groups/cgroups or Windows Job Objects to avoid orphans. Do not try to simulate full process-tree management with ad-hoc `kill` commands when jobs spawn multiple processes.

### 14.4. Readers of stdout/stderr Need Cleanup Too

When a parent launches external tools with redirected pipes, reader tasks/threads are also resources. On timeout:

- Do not close output sinks unsynchronized while readers still write.
- Do not wait forever for pipe EOF if grandchildren still hold the write end open.
- Bound output sizes and drain times.
- Collect reader exceptions separately.
- Distinguish **truncated** output from complete output.

A staging file is valid only once **the producer exited per contract and output passed validation**, never simply because bytes appeared.

### 14.5. Cancellation Is a Business State

A user clicking Cancel is not identical to an unexpected technical crash. A job API should distinguish:

```text
result.kind = cancelled
result.reason = user_requested
result.cleanup = complete | incomplete | deferred
```

Likewise, a timeout may occur mid-write; report **partial artifact** or recovery required as needed. Never assume `cancelled` implies "no side effects occurred".

## 15. A Verifiable Publish + Recovery Protocol

For a job producing a report file, a **simple state machine** explains keep/clean decisions:

| State | Temp Artifact | Official Artifact | Restart Rule |
| --- | --- | --- | --- |
| `NEW` | None | May hold old version | Create fresh workspace |
| `WRITING` | Possibly partial | Untouched | Never publish; verify ownership then clean/resume |
| `READY` | Validated | Uncommitted | May retry commit if safe/idempotent |
| `COMMITTED` | May have leftovers | New version published | Never re-publish; clean staging |
| `FAILED` | Optionally kept for debugging | Must not publish failed run | Clean or quarantine per policy |
| `UNKNOWN` | Uncertain | Requires reconciliation | Never delete/overwrite until verified |

### 15.1. Account for Crashes Between Operations

Suppose:

```text
write staged file
write state READY
rename staged -> report.json
write state COMMITTED
```

If the process dies **after rename yet before writing COMMITTED**, the manifest still reads READY even though the new report is live. On restart, you cannot blindly trust READY and re-rename a vanished staging file.

Reconcile **artifact version/ID/hash** against manifest state. Depending on guarantee requirements, use database transactions, write-ahead logs, or explicit commit-recovery protocols.

### 15.2. Commit Markers Also Need Durability

A `done` marker created after writing an artifact indicates completion, yet if neither artifact nor marker is durably synced, crashes/power loss can leave them out of sync.

**Atomic rename does not replace data and metadata syncing** when durability is required. Consult the real filesystem, OS API, and storage stack guarantees; some workloads tolerate losing recent writes while others do not.

### 15.3. Hashes and Sizes: Helpful Yet Insufficient Alone

If the manifest stores the artifact's checksum, recovery verifies bytes haven't drifted. However:

- Hashes must be computed at the right time and scope.
- Matching byte size does not prove valid JSON/schema.
- A checksum-valid file might not yet be **authorized to commit** by business rules.
- Data might already have been pushed to an external system before the crash.

Thus checking **integrity**, **schema**, **ownership**, and **commit status** are distinct steps.

### 15.4. `finally` Is Best-Effort; Recovery Is Durable Design

Responsibility model:

```mermaid
flowchart TD
    A["Job runs"] --> B{"Exits along handler-covered path?"}
    B -->|"Yes"| C["Direct cleanup via trap/finally"]
    B -->|"No"| D["Workspace/manifest stays on storage"]
    C --> E{"Cleanup succeeded?"}
    E -->|"No"| D
    E -->|"Yes"| F["No attempt scratch remains"]
    D --> G["Next-run recovery / janitor"]
    G --> H{"Valid ownership and no longer active?"}
    H -->|"No"| I["Quarantine / defer / investigate"]
    H -->|"Yes"| J["Inspect commit/checkpoint"]
    J --> K["Resume, commit, rollback, or clean"]
```

Never turn a janitor into a blind sweep deleting any filename matching a prefix. It must know ownership, commit state, and active status.

## 16. Testing Errors and Interruptions: Do Not Test Only the Happy Path

A job whose cleanup passes normal runs can still break in production. Build a **failure matrix** by interruption point rather than testing only "script exited 0".

### 16.1. Matrix of Interruption Points

| Failure Point | What to Verify | Reasonable Expectation |
| --- | --- | --- |
| Before creating temp | Directory/file creation fails | Clear error; **never delete an empty path** |
| After temp creation, before write | Workspace still empty | Handler cleans only that workspace if possible |
| Mid-write | Staging file truncated | Never publish; cleanup/recovery spots incomplete |
| After write, before validate | Data may be corrupt | Consumers cannot read it as final |
| After validate, before publish | Valid staged artifact | Safe to commit/resume if permitted |
| After publish, before COMMITTED marker | Artifact updated yet stale marker | Recovery reconciles version/hash without blind republish |
| After commit, before cleanup | Scratch left behind | Recovery cleans scratch, **never deletes committed artifact** |
| Inside cleanup | Delete denied or file locked | Log error; never claim clean completion |
| While child still running | Child holds files/pipes | Manage children, handles, and deadlines |
| On power loss | No trap/finally ran | Next-boot recovery relies on manifest |

### 16.2. Use Controlled Fault Injection

Instead of killing production jobs, test inside a **lab workspace**:

- Add a mock flag making the script deliberately `exit 5` after creating temp.
- Force validation to fail intentionally.
- Write fewer bytes than expected.
- Cap output size on demo data.
- Run two demo jobs to observe distinct temp names.
- Simulate a `READY` state lacking `COMMITTED` and run simulated recovery.

Never send `kill -9` to real system PIDs just to test cleanup. When testing signals, send them strictly to **isolated demo processes you created and control**.

### 16.3. Cleanup Tests Must Never Risk User Data

A cleanup test should:

1. Create a private test directory using a safe primitive.
2. Create a **sentinel file outside** the test directory with known content.
3. Let the script clean its own workspace.
4. Assert the sentinel is **untouched and still exists**.

Keep sentinels inside authorized test areas too; never use `/home/user/Documents` or `C:\Users\...\Desktop` as "safety check" targets.

### 16.4. Exit Codes and Cleanup Failures

Four combinations exist:

- Task succeeded, cleanup succeeded.
- Task failed, cleanup succeeded.
- Task succeeded, cleanup failed.
- Task failed, cleanup also failed.

In the last case, **preserve the original error** and record the cleanup failure alongside it. In the third case, you may return a cleanup error code if leftover temp violates success criteria. There is no universal rule; **publish it in the job contract**.

### 16.5. Verify Restart Outcomes

A recovery design passes when after restart:

- It knows which job was interrupted.
- It never mistakes an old workspace for an active job.
- It never publishes unvalidated artifacts.
- It never overwrites good artifacts with partial runs.
- It can retry/resume or flag for intervention without hanging forever.
- It cleans leftovers without touching other jobs' data.

Checking only "no temp files left after a happy run" is **insufficient testing**.

## 17. Common Anti-Patterns and Symptoms

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Every failed run leaves `.tmp` behind | Delete only on last line, no trap/finally | Lifecycle cleanup + post-crash recovery |
| Wrong files deleted | Path spliced from input or `$TMPDIR` unchecked | Isolated workspace, script-owned path, root/ownership checks |
| Two jobs overwrite each other's temp | Fixed/PID/timestamp temp names | Exclusive creation API, attempt IDs, locks/versions |
| `rm -rf` succeeds yet secrets stay in snapshots | Logical unlink is not physical erasure | Encryption/retention/storage policies |
| `trap EXIT` skipped on kill | `SIGKILL` or uncatchable crash | Recovery/janitor, never rely solely on traps |
| Ctrl+C feels delayed | Shell waiting on foreground child | Process supervisor, proper cancellation APIs |
| Script returns 0 despite failing step | Cleanup/echo overwrote `$?` or `$LASTEXITCODE` | Capture status early and return explicitly |
| PowerShell `Remove-Item` fails | Open handle, permissions, or ACL | Dispose/stop children, inspect ownership |
| CMD temp names collide | `%RANDOM%`/check-then-create insufficient | Use exclusive-create APIs |
| Half-written JSON output | Consumer reads while producer writes | Stage-validate-commit |
| Cross-drive `mv` is non-atomic | Falls back to copy+delete | Stage on target filesystem or use proper publish protocol |
| File appears after rename then vanishes on reboot | No durability guarantees | Sync data + metadata per filesystem/OS |
| Stale lock blocks all jobs | Marker file left after crash | Kernel locks/leases + ownership recovery |
| Janitor deletes active job's temp | TTL ignores live status | Reliable lease/heartbeat + fencing/ownership |
| Resuming checkpoint creates duplicates | Checkpoint out of sync with commit | Idempotency keys, transactions, input versions |
| CI cancels job yet child keeps writing | Killed parent only, ignored process tree | Runner/process-group/Job Object management |
| Disk fills despite cleanup | Many failures / missing quotas | Quotas, concurrency limits, reaper |
| Logger leaks tokens into temp files | Over-broad temp/log permissions | ACLs/umask, redaction, retention |
| Good report replaced by corrupt run | Published before validating | Validate staging, atomic version pointer/commit |
| Cleanup error hides main task failure | Unhandled exception in finally/trap | Save first error, log cleanup error separately |

### 17.1. Safe Investigation Procedure

When seeing "uncleaned temp files":

1. Identify which process created the path and which job/attempt it belongs to.
2. Check process state: running, exited, killed, or host rebooted.
3. Read **secret-sanitized** logs for exit codes, signals, timeouts, and cleanup errors.
4. Classify the path: scratch, checkpoint, staged artifact, or published file.
5. Check permissions/open handles/locks and filesystem state.
6. Test changes inside a demo workspace **before** editing real cleanup logic.
7. Delete only items with verified ownership/retention, keeping backups/rollbacks where appropriate.

Never "fix" by running `sudo rm -rf` or elevated PowerShell across unverified parent directories.

### 17.2. When to Move Beyond Shell Scripts?

Shell scripts excel at simple orchestration, yet when you need:

- Multi-file or database transactions.
- Strong process-tree termination guarantees.
- Durable queues/checkpoints and distributed retries.
- Leases/locks with fencing.
- Defenses against adversarial path traversal/symlinks.
- Tracking thousands of jobs and artifact lifecycles.

consider **a proper application runtime, database, workflow engine, or job supervisor**. Never try to build distributed transactions out of `trap` and a `.lock` file.

## 18. Safe Hands-On Labs

These labs operate solely on **demo files created by the scripts themselves**. They touch no system files, require no admin privileges, and send no signals to external PIDs.

### 18.1. Lab A — Bash Cleans Workspace Even When Main Step Fails

Save as a standalone demo script in your exercise directory and run in Bash with `mktemp -d`:

```bash
#!/usr/bin/env bash
set -u
umask 077
workspace=''

cleanup() {
    code=$?
    trap - EXIT
    if [[ -n "$workspace" && -d "$workspace" ]]; then
        rm -rf -- "$workspace" || {
            printf 'Cleanup failed\n' >&2
            if (( code == 0 )); then code=70; fi
        }
    fi
    exit "$code"
}
trap cleanup EXIT

workspace="$(mktemp -d)" || exit 2
printf 'Workspace: %s\n' "$workspace"
printf 'hello\n' > "$workspace/intermediate.txt" || exit 3

# Deliberate failure: no real data is harmed.
exit 7
```

Expected observation: the script prints the workspace path, exits with code **7**, and deletes its created workspace if cleanup succeeds. Never treat one demo pass as proof that `SIGKILL` or power loss would clean up.

### 18.2. Lab B — Bash Simulating JSON File Publish

**Strictly inside a clean exercise directory holding nothing worth keeping**, run:

```bash
#!/usr/bin/env bash
set -u
umask 077

dir="$(pwd -P)"
stage="$(mktemp "$dir/.demo.XXXXXX")" || exit 2

cleanup() {
    code=$?
    trap - EXIT
    if [[ -n "$stage" && -f "$stage" ]]; then
        rm -f -- "$stage" || true
    fi
    exit "$code"
}
trap cleanup EXIT

printf '{"ok":true,"count":2}\n' > "$stage" || exit 3
[[ -s "$stage" ]] || exit 4

# Replace validation with a real schema parser in production.
mv -f -- "$stage" "$dir/demo-result.json" || exit 5
stage=''
printf 'Published demo-result.json\n'
```

This **overwrites** `demo-result.json` if present: run only in a clean test folder. Real production code needs full JSON/schema parsing and durability considerations. Cleanup leaves the published file intact.

### 18.3. Lab C — PowerShell `finally` on Simulated Failure

```powershell
$temp = [IO.Path]::GetTempFileName()

try {
    Set-Content -LiteralPath $temp -Value 'demo' -ErrorAction Stop
    throw 'Simulated processing failure'
}
finally {
    if (Test-Path -LiteralPath $temp -PathType Leaf) {
        Remove-Item -LiteralPath $temp -Force -ErrorAction Stop
    }
}
```

Expected outcome: PowerShell displays the simulated error, while the demo temp file is removed if `finally` succeeds. Verify only the exact `$temp` path created by the API; never delete parent temp folders.

### 18.4. Lab D — Simulated Recovery State

No files needed; reason through:

```text
Job ID: 90
Manifest state: READY
Staging file: exists, checksum OK
Published file: version 89
Previous worker: not active, lease verified expired
```

**Question:** What can recovery do? Should it immediately delete staging?

**Guided answer:** depending on the protocol, it can **commit version 90** once ownership is verified, staging passes validation, and committing is idempotent/permitted. If ownership is uncertain or a newer writer exists, defer/quarantine. Deleting staging immediately risks losing a ready-to-publish artifact.

### 18.5. Lab E — Simulated Stale Lock

```text
lock marker: report.lock
stored pid: 1234
mtime: 2 days ago
process with pid 1234: currently exists
```

Can we conclude the old job is still running? **No.** PIDs get reused, and `mtime` does not prove an active lease. You need reliable lock ownership/handles/leases and pre-designed evidence.

### 18.6. Lab F — Designing an Anti-Accidental-Delete Test

On paper, lay out:

```text
test-root/
  sentinel.txt          <- must remain intact
  run-a/
    scratch.tmp         <- job a may delete
  run-b/
    scratch.tmp         <- job b active, must not delete
```

**Answer:** job A's cleanup may touch only `run-a`. It must touch neither `sentinel.txt` nor `run-b`. For recovery to clean `run-b`, it requires proof that job B is inactive and proper ownership authorization.

### 18.7. Lab G — Comparing Two Cleanup Error Scenarios

Case 1: processing step exits 5, cleanup succeeds. Case 2: processing step exits 0, cleanup fails with permission error.

**Answer:** Case 1 must preserve exit code **5** per script contract; Case 2 should **not silently claim clean success**, using a dedicated cleanup code or `cleanup=incomplete` metadata. Log both without secrets.

## 19. Self-Check Exercises With Answers

### Exercise A — Is the Last Line of a Script Guaranteed to Run?

A script creates `/tmp/job.tmp`, runs work, and places `rm /tmp/job.tmp` on the final line. If a user hits Ctrl+C mid-run, is cleanup guaranteed?

**Answer:** no. The final line may never execute when interrupted. Use `trap EXIT` plus catchable signal handlers in Bash, or `try/finally` in PowerShell, while still planning recovery for uncatchable kills/crashes.

### Exercise B — Is a PID-Based Temp Filename Safe?

An author writes `/tmp/report-$$.tmp` assuming every PID is unique forever.

**Answer:** false. PIDs get reused, names are predictable, and check-then-create races exist. Use exclusive creation primitives such as `mktemp` or `FileMode.CreateNew` inside properly permissioned directories.

### Exercise C — Why Never Run `rm -rf "$TMPDIR"`?

**Answer:** `TMPDIR` may be a shared or environment-provided temp root. Deleting it wipes other applications' and users' files. Delete **only per-run subdirectories created by the run itself**, after verifying path and ownership.

### Exercise D — What Does `umask 077` Do?

A Bash script handling sensitive data runs `umask 077` before creating new files. Does that guarantee nobody else can ever read those files?

**Answer:** not absolutely. It restricts newly created POSIX mode bits, without altering existing files, blocking root/ACL overrides, protecting snapshots/backups, or replacing encryption policies. Still, it is a vital defense for new files.

### Exercise E — How Do `mktemp -d` and `mktemp` Differ?

**Answer:** in common implementations, `mktemp -d` **creates a private directory**, whereas `mktemp` typically **creates a file** per template/implementation semantics. Check target platform flags; `mktemp` is not universally mandated by POSIX.

### Exercise F — Why Must Cleanup Save `$?` Immediately?

```bash
cleanup() {
    rm -f -- "$temp_file"
    exit $?
}
```

**Answer:** `$?` on the last line reflects `rm`'s status, not the earlier task failure. Save status **immediately upon entering cleanup**, then apply your policy to preserve the primary error or report cleanup failures explicitly.

### Exercise G — Does `trap EXIT` Run After `SIGKILL`?

**Answer:** no. `SIGKILL` cannot be caught or ignored under POSIX; the shell gets no chance to run cleanup handlers. Power loss likewise skips handlers. Next-run recovery must handle interrupted workspaces.

### Exercise H — Why Might `trap cleanup TERM` Not Stop a Script?

**Answer:** if the handler merely cleans up and **returns**, the shell can continue executing subsequent statements. Define an explicit exit policy such as `trap 'exit 143' TERM` paired with `trap cleanup EXIT` in Bash, remembering signal delays while waiting on children.

### Exercise I — Does PowerShell `finally` Survive Power Loss?

**Answer:** no. `finally` runs along exit paths the runtime can unwind; power loss, host crashes, and forced kills bypass it. Critical data needs staging, commit protocols, and recovery.

### Exercise J — Is `-LiteralPath` Enough to Protect `Remove-Item -Recurse`?

**Answer:** no. `-LiteralPath` disables PowerShell wildcard expansion, yet **does not verify the path belongs to the job** or avoid junctions/symlinks. Never feed unvalidated user paths to recursive deletion without root, permission, and ownership checks.

### Exercise K — If a File Exists, Is It Safe to Read?

A consumer sees `report.json` appear and reads it immediately while the producer is still writing.

**Answer:** no. The file can contain incomplete output. Write to isolated staging, validate, and **publish via commit** before consumers read it. Existence is not a completion guarantee.

### Exercise L — Is a Cross-Filesystem Rename Atomic?

You create `/tmp/report.tmp` and `mv` it onto a separate mount. Are consumers guaranteed to see all or nothing?

**Answer:** no. Standard atomic rename guarantees normally apply only **within the same filesystem**; moving across filesystems may copy+delete or fail. Place staging on the destination filesystem or use a dedicated publish protocol.

### Exercise M — Does Atomic Visibility Equal Crash Durability?

**Answer:** no. Rename can give live OS consumers an all-or-nothing view, yet power loss right afterward can still lose unsynced data/metadata depending on filesystem guarantees. Strong durability requires proper flush/sync APIs and storage semantics.

### Exercise N — Staging File Left Behind After `COMMITTED`: Should You Delete Final Output?

A job successfully published version 90 with a valid manifest; an old attempt's staging file remains.

**Answer:** never delete the committed artifact. Clean up **only attempt-owned staging** after verifying state and permissions. Handle checkpoints/logs requiring retention separately.

### Exercise O — Stale Locks Based on PID

A lock file stores PID 1234. Currently a process with PID 1234 exists. Is the old job definitely still running?

**Answer:** no. PIDs can be reused. Use reliable lock handles/leases and ownership metadata; distributed setups may also need fencing tokens.

### Exercise P — Is Deleting Locks "Older Than One Hour" Safe?

**Answer:** not by default. Legitimate jobs can run over an hour; deleting a live lock allows concurrent overlap. TTLs are valid only as part of a **lease protocol** with liveness/ownership checks.

### Exercise Q — Retrying an Email After Timeout

An app sends an email and times out waiting for the response. Should it immediately resend unconditionally?

**Answer:** no. The email may already have been sent. Check server status, use idempotency keys, or follow app deduplication rules. Timeout does not prove zero side effects.

### Exercise R — Does Deleting a Temp File Wipe Sensitive Data From Disk?

**Answer:** no. Bytes may remain in snapshots, backups, caches, journals, or unallocated blocks. Pair logical cleanup with encryption, key lifecycles, and storage retention policies.

### Exercise S — Child Keeps Writing After Parent Exits

A Bash script starts a background worker and deletes the workspace on exit; the worker stays running. What went wrong?

**Answer:** cleanup ran before properly managing **child process lifecycles**. Track valid handles/PIDs, stop/wait for children, and close streams/handles before deleting workspaces. For descendants, use supervisors/process groups/Job Objects.

### Exercise T — Planning Recovery After Crash Between Rename and Manifest

A task renames `stage.json` to `report.json` successfully and crashes before recording `COMMITTED` in the manifest. Next run sees `READY` in the manifest while `stage.json` is gone.

**Answer:** do not assume failure and **overwrite `report.json`** immediately. Recovery must verify `report.json`'s version/ID/checksum, ownership, and whether commit succeeded; if matching, reconcile the manifest to `COMMITTED` per protocol. If uncertain, transition to `UNKNOWN` or quarantine for investigation before mutating further.

### 19.1. Three Final Questions After These Exercises

1. **If the process is killed right now, how will the next run distinguish scratch from committed artifacts?**
2. **If two jobs run simultaneously, what prevents them from overwriting or deleting each other's workspace?**
3. **If cleanup also fails, will the caller learn both the primary failure and what leftovers remain?**

If you cannot answer all three, a script that works once in a test run is **not yet reliable enough for long-term automation**.

## 20. Safe Operations Checklist

### 20.1. Before Creating Temporary Files

- **Right scope:** is this file scratch, checkpoint, staging, published artifact, or diagnostic?
- **Right owner:** did the script create it and own its cleanup?
- **Right directory:** does the temp root fit OS/environment permissions and free space?
- **Exclusivity:** using safe exclusive-creation primitives rather than PID/timestamp or check-then-create?
- **Permissions:** do `umask`/ACLs protect content immediately at creation time?
- **Paths:** quoting paths, preventing unintended wildcards, never trusting user-supplied cleanup paths?
- **Symlinks/races:** addressing threat models for shared or privileged directories?
- **Portability:** verified `mktemp`, `rm --`, PowerShell/.NET, and filesystem APIs on the target platform?

### 20.2. While the Job Runs

- **Check write errors:** verifying status, disk-full, and flush/close on every write step?
- **Never write directly to final:** staging separately before validation?
- **Resource limits:** enforcing temp size quotas, retry caps, and concurrency limits?
- **Concurrency:** using locks/leases/versions or unique artifact IDs to prevent write collisions?
- **Process tree:** tracking child handles, managing pipes/stdout/stderr, and shutting down on deadline?
- **Checkpoints:** binding to input version/hash and accurate commit states?
- **Secrets:** avoiding putting credentials into temp files/logs unnecessarily?
- **Memory:** avoiding buffering unbounded stream/temp data into RAM?

### 20.3. On Normal or Error Exit

- **Cleanup hooks:** Bash `trap`, PowerShell `try/finally`, or equivalent registered in right scope?
- **Exit code:** task status saved before cleanup updates shell state?
- **Signals:** handling `INT`/`TERM` as required without pretending to catch `KILL`?
- **Idempotency:** if cleanup runs twice, does it avoid touching artifacts or other jobs?
- **Ordering:** children/streams/locks released before deleting workspaces where needed?
- **Delete scope:** recursive delete runs strictly on verified, job-owned paths?
- **Cleanup failure:** logged/reported separately without masking the primary failure?
- **Published data:** committed files left untouched and excluded from wildcard cleanup?

### 20.4. When Interrupted or Machine Restarts

- **Independent recovery:** orphan cleanup mechanism that does not depend on the dead process's handler?
- **Ownership:** janitor verifies attempt/job owner before deleting?
- **Active jobs:** reliable live/lease detection rather than trusting file age alone?
- **Stale locks:** liveness/lease/fencing rules instead of deleting by `mtime`?
- **Atomicity:** staging and target on the same filesystem or governed by an explicit publish protocol?
- **Durability:** if power loss matters, verified sync/transaction mechanisms?
- **Manifests:** handling crashes before/after publish when markers disagree with disk?
- **Idempotency:** retries avoid duplicate requests, DB writes, or duplicate artifact publishes?
- **Retention:** retained checkpoints/logs have expiry and access controls?
- **Auditing:** visibility into what was cleaned, what failed to clean, and why?

### 20.5. Technique Selection by Environment

| Environment | Practical Mechanism | What Not to Promise |
| --- | --- | --- |
| Bash on Unix | `mktemp`, `umask`, `trap EXIT/INT/TERM` | Cleanup after SIGKILL/power loss |
| Minimal POSIX sh | `trap 0` and platform-available tools | `mktemp` or Bash syntax everywhere |
| PowerShell 5.1/7 | `try/finally`, `-LiteralPath`, .NET temp APIs | `finally` running when host is killed |
| CMD/batch | `setlocal`, exit codes, cleanup on planned paths | Strong finally/trap like Bash/.NET |
| Linux/macOS filesystems | Rename/lock per specific API and FS | Cross-filesystem moves always atomic |
| Windows filesystems | Exclusive create, File.Replace/Move APIs | `Move-Item -Force` transactional everywhere |
| Containers/CI | Job IDs, temp workspaces, quotas, cleanup/recovery | All volumes vanishing on job stop |
| Distributed jobs | Leases, fencing, checkpoints, idempotency | One lock file + PID guaranteeing single writer |

## 21. Summary: Cleanup Is Part of Recovery Design

No single cleanup command works reliably across every OS, filesystem, and interruption mode. In Bash scripts, `mktemp` plus `trap` cleans most normal exit paths; in PowerShell, `try/finally` and API-created temp files manage file lifecycles; CMD/batch suits simple cases yet struggles under interruption. None of those **run after a forced process kill or power loss**.

Reliable automation requires a **two-layer design**: active cleanup inside the running session and independent recovery when an earlier session dies abnormally. Temporary files need **explicit ownership, scope, permissions, and safe creation**. Outputs belong in staging, get validated, and publish under appropriate atomicity/durability guarantees. Retries need idempotency; concurrency needs locks/leases/versions; sensitive data needs retention and dedicated protection.

**Practical rule:** *Delete only what you own, publish only what you validated, retain enough state to identify interrupted runs, and never confuse "exited" with "cleaned up".* That keeps Bash, PowerShell, CMD, and CI scripts **safe, testable, and recoverable under failure**.