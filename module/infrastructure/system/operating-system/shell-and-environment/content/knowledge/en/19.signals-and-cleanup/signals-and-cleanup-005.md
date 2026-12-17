# Cleaning Up Temporary Files, Locks, and Active Resources

## 1. Why Is Cleanup Part of Correctness?

A script creates temporary files, processes data, holds a lock against concurrent runs, and emits a report. If the task fails halfway through, leftover temp files can be read by mistake; a leftover lock blocks the next job; or a child process keeps running even though the parent exited. Worse still, a delete command using the wrong path can destroy data outside the task's scope.

Therefore, **cleanup is not just putting `rm` on the last line**. It is a contract covering ownership, timing of resource release, error status, and how to recover when a process dies abruptly.

This lesson sits in the **Signals and Cleanup** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. The module goal is mastering the command-line environment across shells, paths, quoting, environment variables, I/O streams, pipelines, and exit codes; practicing scripting, process control, PATH configuration, and distinguishing Bash from PowerShell for safe, testable automation.

After this lesson, you will be able to:

1. Design the **acquire → use → release** cycle for files, directories, locks, handles, and child processes.
2. Use `mktemp`, `umask`, and Bash `trap EXIT/INT/TERM` for scoped cleanup.
3. Preserve the **original task's exit code** during logging/cleanup while also handling cleanup failures.
4. Distinguish `flock` locks from `mkdir` directory locks, avoiding races, symlinks, and stale locks.
5. Use PowerShell `try/finally`, `Dispose()`, and `-LiteralPath` to clean up only created resources.
6. Safely handle jobs/processes and partial output files, even when a CI runner cancels the task.
7. Know which cases **cannot guarantee handler execution**, such as `SIGKILL`, crashes, or power loss.

## 2. Lifecycle Mindset: Every Resource Must Have One Owner

```mermaid
flowchart TD
    A["Start workflow"] --> B["Acquire resource"]
    B --> C{"Succeeded?"}
    C -->|"No"| D["Return error, do not assume ownership"]
    C -->|"Yes"| E["Record identifier and ownership"]
    E --> F["Execute work"]
    F --> G{"Success, error, or signal?"}
    G --> H["Release exact resource"]
    H --> I{"Cleanup error?"}
    I -->|"Yes"| J["Report cleanup error, keep original error context"]
    I -->|"No"| K["Result per contract"]
    J --> L["Choose final status"]
    K --> L
```

| Resource | Ownership Verification Condition | Release Action |
|---|---|---|
| Temp file | Successfully created within script-controlled scope | Close handle, delete exact file |
| Temp directory | Dedicated directory created with proper permissions | Clean created files, then `rmdir` |
| FD-based file lock | Lock granted by the OS | Close/unlock descriptor at end of critical section |
| Directory lock | `mkdir` won exclusive creation | Lock owner removes its metadata, then `rmdir` |
| Child process | Parent created it and saved ID/handle | Wait or request stop and collect status |
| PowerShell job | `Start-Job` returned a valid object | `Wait-Job`, `Receive-Job`, `Remove-Job` in time |
| Output staging | Not yet published, still a temp version | Clean up on failure; never delete published artifacts |

**Do not delete a resource merely because its name matches what your program uses.** Actual ownership must be verified. Another job may use the same name, or an old PID may have been reused by the OS.

## 3. What the OS Releases Automatically vs. What You Must Delete

When a process terminates, the OS typically closes file descriptors/handles and frees memory, yet **does not automatically delete temporary files on the filesystem**. Handle-bound locks may be released when all associated handles close; by contrast, a directory used as a lock can persist after a crash.

| Scenario | What the OS Usually Handles | What the Application Must Design |
|---|---|---|
| Normal process termination | Closes remaining handles | Check flush, return error code, delete temp data |
| Process receives `SIGKILL` | Reclaims process resources | Recover leftover temp files/lock directories |
| Process holds `flock` via descriptor | Released when related descriptors close | Do not unlink lockfile while contenders exist |
| PowerShell opens `FileStream` | Has handle cleanup when process dies | `Dispose` promptly; do not wait for GC |
| Script-created child | Not guaranteed to stop with parent | Track ownership, stop/wait per policy |
| Published report | Not auto-deleted | Preserve; exclude from cleanup list |

There is no single cleanup command that works for every resource. Pick the **right layer**: filesystem path, handle, job object, process, or scheduler.

## 4. Key Risks: Wrong Scope, Races, and Masking Errors

Three mistakes with the biggest consequences:

- **Wrong path:** empty variable, whitespace, wildcards, or overwritten by untrusted input.
- **Race condition:** another process swaps contents, symlinks, locks, or PIDs between check and use.
- **Masked failure:** processing fails yet a final `printf`, `rm`, or `Write-Output` succeeds, making the entrypoint return `0`.

```bash
# Dangerous examples, strictly do not run:
# rm -rf "$unknown_path"
# rm -rf /tmp/*
# kill -TERM "$(cat untrusted.pid)"
```

Quoting `"$path"` only keeps **one argument intact**; it does not grant ownership. In PowerShell, `-LiteralPath` avoids wildcard parsing, yet does not itself prove the file is safe to delete.

A safer approach is allocating a **private directory with tight permissions**, recording created files, and deleting only those exact paths. Avoid recursive deletion, especially inside shared directories.

## 5. Bash: Creating a Private Temp Directory with `mktemp -d`

```bash
(
  umask 077

  workdir="$(mktemp -d "${TMPDIR:-/tmp}/cleanup-lab.XXXXXXXX")" || exit 1
  printf 'Created temp directory: <%s>\n' "$workdir"

  # Delete only the newly created directory while it is still empty.
  rmdir -- "$workdir"
)
```

- `mktemp -d` creates a new directory with an unpredictable name.
- `XXXXXXXX` is the template portion replaced by random characters by the `mktemp` implementation.
- `${TMPDIR:-/tmp}` chooses the parent directory; privileged environments must **verify `TMPDIR`** before trusting it.
- `umask 077` restricts permissions granted to subsequently created files in the subshell.
- `rmdir` only deletes empty directories: if files of unknown origin remain, it refuses instead of deleting everything.

`mktemp` is common on GNU/Linux and BSD/macOS but is not a Bash builtin; options/templates can differ by implementation and are not guaranteed across minimal POSIX environments. When portability matters, inspect the actual OS and utilities.

**Do not construct temp paths solely from PIDs** like `/tmp/myapp-1234` and assume the name is safe. PIDs are predictable or reused, and do not guarantee create-exclusive semantics.

## 6. Single Temp File vs. Temp Directory with Named Children

Two strategies are available:

```bash
# Private temp file:
# temp_file="$(mktemp "${TMPDIR:-/tmp}/myapp.XXXXXXXX")" || exit 1

# Private temp directory:
# temp_dir="$(mktemp -d "${TMPDIR:-/tmp}/myapp.XXXXXXXX")" || exit 1
# output="$temp_dir/output.json"
# diagnostic="$temp_dir/diagnostic.txt"
```

A private directory helps manage multiple files with stable names (e.g., `output.json`), **provided directory permissions and ownership are protected**. Even so, if a child is still writing to a file, or a child name is replaced by a symlink by another actor, cleanup/publishing can still be dangerous.

`mktemp` creates a real filesystem object rather than only generating a name. Avoid the "check file does not exist then create" pattern because of the race window. For sensitive data, use secure open APIs, restrict following symlinks, and do not trust an uncontrolled parent directory.

## 7. Bash: `trap EXIT` to Clean Up Files When the Shell Exits

`trap` registers a handler that runs when the shell meets a specific condition. In Bash, `EXIT` is a pseudo-condition used when the shell/script is exiting in a controlled way.

```bash
(
  umask 077
  workdir="$(mktemp -d "${TMPDIR:-/tmp}/exit-lab.XXXXXXXX")" || exit 1
  file="$workdir/result.txt"

  cleanup() {
    code=$?
    trap - EXIT
    rm -f -- "$file" || printf 'Failed to delete temp file\n' >&2
    rmdir -- "$workdir" || printf 'Failed to delete temp directory\n' >&2
    exit "$code"
  }

  trap cleanup EXIT

  printf 'demo\n' > "$file" || exit 2
  printf 'Processing step completed.\n'
)
```

`cleanup` captures `$?` **before** calling `rm` or logging, then clears the `EXIT` trap to prevent re-invocation and calls `exit` with the original status. Using a subshell avoids changing traps in the current terminal.

This is a **preserve-original-error-first pattern**: if cleanup fails after the main task succeeded, it logs diagnostics without changing the final status to failure. For workflows requiring a guarantee that no temp resources remain, define a stricter policy and pick a nonzero status when cleanup errors.

## 8. `SIGINT` and `SIGTERM`: Funneling Through EXIT Cleanup

On Unix, the terminal can send `SIGINT` (Ctrl-C) to the foreground process group; supervisors typically request stop via `SIGTERM`. A Bash script can route them through a controlled exit path:

```bash
(
  umask 077
  dir="$(mktemp -d "${TMPDIR:-/tmp}/signal-lab.XXXXXXXX")" || exit 1
  file="$dir/work.txt"

  cleanup() {
    code=$?
    trap - EXIT
    rm -f -- "$file" || :
    rmdir -- "$dir" || :
    exit "$code"
  }

  trap cleanup EXIT
  trap 'exit 130' INT
  trap 'exit 143' TERM

  printf 'work\n' > "$file" || exit 2
  sleep 1
)
```

`130` and `143` are common Unix shell convention codes for INT/TERM; they are not numeric contracts across all OSes/runtimes. Signal handlers can be delayed while Bash waits on a foreground command. The terminal can simultaneously signal multiple processes in the foreground group. Do not treat installing a trap as a guarantee of instantly interrupting every child task.

## 9. Situations Where `trap`/`finally` Cannot Run

| Event | Can Handler Run? | Supplementary Approach |
|---|---|---|
| Normal completion | Usually yes | EXIT trap or finally |
| Explicit `exit` | Usually yes | Preserve original error code |
| Handled `SIGINT`/`SIGTERM` | Possible, depends on shell/timing | Wait/stop properly owned children |
| Unix `SIGKILL` | **No** | Recovery job, supervisor |
| Unix `SIGSTOP` | **Not while stopped** | External process orchestration |
| Power loss/reboot | **No** | Manage stale files/locks |
| Runtime crash | Not guaranteed | Out-of-process cleanup |
| Windows forced termination | `finally` not guaranteed | OS task recovery |

**In-process cleanup** and **post-crash recovery** are two distinct responsibilities. A directory used as a lock may survive process death; a staging file may remain unpublished. Never handle this by scanning/deleting all of `/tmp` or shared folders; use namespaces, age, ownership, and careful validation rules.

## 10. Handlers Must Tolerate Uncreated or Already-Cleaned Resources

```bash
cleanup_owned_files() {
  local path

  for path in "$@"; do
    [[ -n $path ]] || continue

    if [[ -e $path || -L $path ]]; then
      rm -f -- "$path" || return 1
    fi
  done
}

# Case with no files: deletes nothing.
cleanup_owned_files
unset -f cleanup_owned_files
```

`-L` matches even broken symlinks. `rm` normally removes the symbolic link itself rather than following the target, yet a parent directory path can still be swapped for a symlink if another actor has write permission.

| State | Proper Cleanup |
|---|---|
| File not yet created | Do not delete |
| Script-owned temp file, closed | Delete recorded file |
| File still used by child | Wait/stop child properly first |
| Directory contains unexpected contents | `rmdir` fails and reports |
| Published artifact | Keep |
| Same-named file owned by another process | Do not touch |

**Idempotent** means cleanup can be called multiple times without breaking unowned state. It does not mean "any file with a similar name may be deleted."

## 11. Quote Variables, Use `--` and `-LiteralPath`, Yet Still Verify Ownership

In Bash:

```bash
path='./-draft report[1].txt'

# Way to pass path once ownership is certain:
# rm -- "$path"
# test -e "$path"
```

`"$path"` keeps spaces, wildcards, and LF inside one argument. `--` is a common option terminator, though **not every utility supports it**. `./` keeps names starting with `-` from being parsed as options.

In PowerShell:

```powershell
$path = '.\-draft report[1].txt'

if (Test-Path -LiteralPath $path) {
    Write-Output 'File found.'
}
```

`-LiteralPath` prevents PowerShell from interpreting `[1]` as a wildcard pattern. Yet a **literal path can still be wrong or not safe to delete**. Checking then using (TOCTOU) cannot stop another actor from swapping a file if the parent directory is unsafe; for sensitive data, prefer exclusive-create, permission controls, and appropriate handle APIs.

## 12. When Cleanup Also Fails, What Should the Final Status Be?

Two requirements often conflict: **do not mask the original error** and **do not declare success when critical cleanup failed**.

Bash example choosing a policy: prioritize the original code if it already failed; if the task succeeded yet cleanup failed, use a dedicated nonzero application code:

```bash
(
  umask 077
  dir="$(mktemp -d "${TMPDIR:-/tmp}/status-lab.XXXXXXXX")" || exit 1
  file="$dir/result.txt"

  finish() {
    original=$?
    trap - EXIT
    cleanup_failed=0

    rm -f -- "$file" || cleanup_failed=1
    rmdir -- "$dir" || cleanup_failed=1

    if (( cleanup_failed != 0 )); then
      printf 'Failed to finish cleaning up resources\n' >&2
      if (( original == 0 )); then original=3; fi
    fi
    exit "$original"
  }

  trap finish EXIT
  printf 'data\n' > "$file" || exit 2
)
```

In the example, `3` is an **application-chosen code**, not a standard OS error code. In practice, log both task errors and cleanup errors without leaking sensitive data.

**Capture `$?` in the handler's first statement.** If you log or delete files first, you may read only the last cleanup command's status and mask the error that should be reported to CI.

## 13. Close Descriptors and Wait on Children Before Deleting Files

On Unix, a file can still be used by a process via an FD after its path is unlinked. On Windows, deletion can be blocked by a handle's sharing mode.

```bash
(
  umask 077
  dir="$(mktemp -d "${TMPDIR:-/tmp}/fd-lab.XXXXXXXX")" || exit 1
  file="$dir/data.txt"

  cleanup_fd() {
    code=$?
    trap - EXIT
    exec 3>&- || :
    rm -f -- "$file" || printf 'Failed to delete lab file\n' >&2
    rmdir -- "$dir" || printf 'Failed to clean lab directory\n' >&2
    exit "$code"
  }
  trap cleanup_fd EXIT

  exec 3>"$file" || exit 2
  printf 'record\n' >&3
  write_code=$?
  exec 3>&-

  printf 'Write status=%s\n' "$write_code"
)
```

`exec 3>...` binds FD 3 to the file; `exec 3>&-` closes this FD. In applications handling critical data, **write status does not guarantee durable storage**; handle flush/close errors and syncing according to the filesystem.

If a child is writing to the same file, wait for or stop the workflow-owned child **before** cleaning up the path. Never kill by process name, as multiple unrelated processes may share that name.

## 14. Clean Up Child Processes by Exact Created PID/Handle

```bash
(
  child=''

  cleanup_child() {
    code=$?
    trap - EXIT
    if [[ -n $child ]]; then
      kill -TERM "$child" 2>/dev/null || :
      wait "$child" 2>/dev/null || :
    fi
    exit "$code"
  }

  trap cleanup_child EXIT

  sleep 2 &
  child=$!

  wait "$child"
  result=$?
  child=''
  printf 'Child finished, status=%s\n' "$result"
)
```

`$!` records the PID associated with the newly launched background job; `wait` only waits for children/jobs the shell is permitted to wait on. Once `wait` completes, `child=''` avoids signaling the old PID when the EXIT handler runs. A process may spawn grandchildren; **stopping the parent does not guarantee all descendants stop**.

With real processes, you need timeout policies, graceful stops, process groups, and ownership tracking. PIDs can be reused; never use a PID read from an old file without verifying owner/start time/namespace.

## 15. Avoid Trap Overwrites by Libraries and Scope Differences

`source ./library.sh` runs the library file **inside the current shell**; therefore, if the library installs `trap cleanup EXIT`, it can overwrite the caller's handler. A well-behaved library should expose `acquire`/`release` functions or scope-bounded wrappers instead of altering traps/`set -e` for the entire session.

```bash
# DO NOT do this as a side effect when sourcing a library:
# trap 'rm -f -- "$shared_path"' EXIT
# cd /somewhere
# set -e
```

Mind other boundaries:

- Subshells `(...)` can have separate variables and traps; changes inside do not propagate back to the parent shell.
- `$(command)` creates a command-substitution environment with its own trap and return-status rules.
- Pipelines may execute components in subshells; a `count` variable incremented inside a pipeline will not necessarily hold that value in the caller.
- If a script already installed a handler for a signal, calling `trap` again **does not automatically append to the old handler**.

When multiple libraries must release resources, use **a single cleanup orchestrator** or clear scoping and a defined release order. For dependent resources, typically stop consumers before deleting producer outputs, then release locks.

## 16. Do Not Let Cleanup or Logging Mask Pipeline Errors

```bash
producer() {
  printf 'partial\n'
  return 7
}

producer | cat
parts=("${PIPESTATUS[@]}")
printf 'Producer=%s Consumer=%s\n' "${parts[0]}" "${parts[1]}"
unset -f producer
```

In default Bash, overall pipeline status is usually the last component's status; `cat` returning 0 can hide `producer` returning 7. `PIPESTATUS` provides each component's code when captured **immediately after the pipeline**. `pipefail` can change the overall status:

```bash
(
  set -o pipefail
  producer() { printf 'partial\n'; return 7; }

  producer | cat
  pipeline_code=$?
  printf 'Pipeline code=%s\n' "$pipeline_code"
)
```

If bytes were written to staging before the producer failed, **do not publish merely because the file exists or the consumer succeeded**. Capture errors early, validate output, and prevent cleanup from overwriting the status owed to the runner.

## 17. Locks Must Solve Mutual Exclusion, Not Just Create a File

A file ending in `.lock` **does not automatically become a lock**.

```bash
# WRONG PATTERN, has a race between check and create:
# if [[ ! -e "$lock_file" ]]; then
#   touch "$lock_file"
#   update_shared_report
# fi
```

Two processes can both check and see the file absent before either creates it. To prevent concurrent execution, you need an atomic operation or supported locking primitive:

| Mechanism | Idea | Limitations |
|---|---|---|
| `flock`/OS file lock | Acquire lock via FD/file handle | Advisory/cooperative; depends on OS/filesystem |
| `mkdir` on a shared path | Only one party creates non-existent directory | Crashes leave stale directories; recovery must be safe |
| Plain marker file | Merely indicates state | **Does not** prevent races |
| Database lock/lease | Synchronized storage protocol | Requires understanding transactions, leases, and fencing |
| Distributed lock service | Multi-host coordination | Must handle clocks, network partitions, fencing tokens |

Do not use a local locking mechanism to claim safety across multiple hosts unless backing storage supports the required semantics. When not all workers follow the same protocol, advisory locks do not stop non-cooperating writers from modifying data.

## 18. Bash: File-Descriptor-Bound `flock` Mechanism

Common Linux distributions ship the `flock` utility (util-linux); BSD or other environments may have different implementations, and macOS should not be assumed to have a `flock` CLI. The following template uses a private directory solely to **illustrate FD and lock lifecycle**, not a lock path shared across separate runs:

```bash
(
  umask 077
  dir="$(mktemp -d "${TMPDIR:-/tmp}/flock-lab.XXXXXXXX")" || exit 1
  lock_file="$dir/work.lock"

  cleanup_lock_lab() {
    code=$?
    trap - EXIT
    exec 9>&- || :
    rm -f -- "$lock_file" || :
    rmdir -- "$dir" || :
    exit "$code"
  }
  trap cleanup_lock_lab EXIT

  if ! command -v flock >/dev/null 2>&1; then
    printf 'Machine does not have flock utility\n' >&2
    exit 0
  fi

  exec 9>>"$lock_file" || exit 2

  if flock -n 9; then
    printf 'Acquired exclusive lock on FD 9\n'
    # Short critical section, no shared data modified.
    flock -u 9 || exit 3
  else
    printf 'Lock is already held\n' >&2
    exit 4
  fi
)
```

- `exec 9>>...` opens FD 9, with `>>` avoiding truncating the file if it already exists.
- `flock -n 9` attempts a non-blocking lock, returning failure if not immediately acquired.
- `flock -u 9` explicitly unlocks; closing the FD is also a key part of the lifecycle.
- `flock` requires all participating workers to adhere to the **same stable lockfile**.

**In production**, the lock path must be **one protected shared path** among processes seeking mutual exclusion, not a per-session random directory as in this demo. **Do not delete a stable lockfile immediately upon releasing flock if contenders might wait or hold FDs**: unlink and recreate can create two separate inodes/locks (*split lock*). The template above deletes the lockfile only because it lives in a private lab directory with no shared contenders.

A duplicated/inherited FD can keep the lock alive after the parent process thought it released it; exact semantics depend on the OS and lock type. Control FD inheritance by child processes rather than merely deleting the pathname.

## 19. Bash: Directory-Creation Lock Using `mkdir`

If the filesystem supports atomic directory creation in the usual way, `mkdir` on a **fixed lock path** can act as an acquisition operation:

```bash
# Application pseudocode in a user-managed runtime directory:
# lock_dir="$private_runtime_directory/report.lock"
#
# if mkdir -- "$lock_dir" 2>/dev/null; then
#     # Only the process that created the directory is owner.
#     # Save metadata and do brief work.
#     :
# else
#     # Lock exists or mkdir errored: MUST distinguish cause.
#     exit 4
# fi
```

Unlike `test ! -e` followed by `touch`, creating a directory happens in **one allocation step**. However, `mkdir` can still fail due to permissions, I/O errors, or a missing parent—not solely because the lock already exists.

### Full Sample in an Independent Directory

```bash
(
  umask 077
  root="$(mktemp -d "${TMPDIR:-/tmp}/mkdir-lock.XXXXXXXX")" || exit 1
  lock_dir="$root/report.lock"
  owned=0

  cleanup() {
    code=$?
    trap - EXIT
    if (( owned )); then
      rm -f -- "$lock_dir/owner.txt" || :
      rmdir -- "$lock_dir" || :
    fi
    rmdir -- "$root" || :
    exit "$code"
  }
  trap cleanup EXIT

  if mkdir -- "$lock_dir"; then
    owned=1
    printf 'pid=%s\n' "$BASHPID" > "$lock_dir/owner.txt" || exit 2
    printf 'Holding lab-created directory lock.\n'
  else
    printf 'Failed to acquire lock; inspect reason\n' >&2
    exit 4
  fi
)
```

In this exercise, `root` is a private temp directory so there is no contention with other jobs: the goal is checking **ownership and cleanup**. In production, place `lock_dir` in a stable runtime directory with tight permissions properly shared among contenders.

A directory lock can be left behind after a crash. Do not automatically delete the lock just because an `owner.txt` file shows a seemingly old PID: the PID may have been reused, or the previous owner may live in a different namespace/host or not actually be stopped.

## 20. Handling Stale Locks Must Prevent Races and "Split-Brain Ownership"

A **stale lock** is a lock resource that still exists even though its valid owner stopped or no longer holds authority per contract. From the outside, however, you usually cannot prove this using only **a PID and file age**.

Mandatory questions:

1. Which **host, namespace, and filesystem** does this lock belong to?
2. Does metadata contain owner, start time, instance/job ID, or token sufficient for verification?
3. Is the process currently holding that PID the exact process that created the lock?
4. Is another process waiting on/holding the lock under another protocol?
5. If the lock is deleted and the old owner resumes running, could two writers publish simultaneously?

**Do not use this automated snippet:**

```bash
# DO NOT RUN: flawed ownership check and racy:
# if ! kill -0 "$(cat "$lock_dir/pid")" 2>/dev/null; then
#   rm -rf "$lock_dir"
# fi
```

`kill -0` only checks visibility/permission for a PID at that moment; failure does not prove the process is dead (could lack permissions), and success does not prove the right owner (PID could be reused). Between check and deletion there is also a race.

For hard recovery cases, use **leases with fencing tokens**, a lock service, or transactional operations where an old writer cannot commit after losing authority. With only local directory locks, establish an investigation/reclamation procedure with clear ownership and avoid auto-cleaning while another task is active.

## 21. When Cleanup and Unlocking Need a Specific Order

Depending on the resources, release order can determine correctness. For example, a worker holding a lock while writing a report:

```text
1. Acquire supported lock.
2. Open private staging file.
3. Write and flush/close data.
4. Validate fully; publish via appropriate mechanism.
5. Delete unpublished staging and other temp files.
6. Release lock once no shared state still needs protection.
7. Return result code and diagnostics to caller.
```

If you release the lock **before** finishing publishing/cleaning shared state, another worker may start on inconsistent data. Holding the lock across an unnecessarily slow network call creates contention; keep the **critical section** tightly scoped.

A lock released when **an FD closes** does not automatically guarantee data has been durably written to storage. Mutexes/locks solve mutual exclusion; durability/atomic replace/checksums are separate contracts.

## 22. Publishing Artifacts: Staging and Official Files Have Different Ownership

Example of a JSON-generating workflow:

```text
private-workdir/
  ├── report.partial
  └── validate.log

published/
  └── report.json
```

`report.partial` is draft data that can be cleaned on failure; published `report.json` must **not** be cleaned up just because the script's final trap ran.

Workflow:

- Create staging in a private directory or on the same filesystem as the destination when atomic rename is needed.
- Write completely, close/flush, and validate schema.
- Perform the commit/replace step designed for the OS/filesystem.
- Mark the artifact successful **only after** the commit step reports success.
- Clean up resources **still under temporary ownership**; never delete the newly published artifact.

**Do not assume `mv`/`Move-Item` between any two paths is atomic.** On the same filesystem, rename may be atomic conditionally; across filesystems, the operation can fall back to copy+delete. Windows and Unix also differ when the destination exists or a file is currently open.

## 23. Difference Between "Deleted the Name" and "Released All Resources"

On Unix, when `rm` unlinks a path, processes still holding an open descriptor can keep reading/writing that inode, and disk space may not be reclaimed immediately. On Windows, sharing modes can prevent deleting a file that is still open.

Therefore, cleanup must check:

- Which children/processes are still using handles?
- How many FDs/streams remain open?
- Is the file awaiting flush or locked?
- Is another thread/job using the same shared state?
- Does the handler clean up **in reverse acquisition order** if resources depend on each other?

A file disappearing from a directory **does not prove** all processes stopped or storage was flushed. Use logging and layer-by-layer status checks.

## 24. PowerShell: `try/finally` Manages Scoped Cleanup

PowerShell provides `try/catch/finally`. `finally` normally executes when leaving the `try` block, including on success or handled terminating errors:

```powershell
$resourceOpened = $false

try {
    $resourceOpened = $true
    Write-Output 'Processing simulated resource.'
}
catch {
    Write-Warning "Operation error: $($_.Exception.Message)"
    throw
}
finally {
    if ($resourceOpened) {
        Write-Output 'Cleaning up simulated resource.'
    }
}
```

`finally` is **not a guarantee after SIGKILL, crashes, power loss, or forced process termination**. It is tied to PowerShell control flow still being able to execute.

A PowerShell cmdlet can emit a **non-terminating error** and continue; `catch` does not automatically intercept those. For steps that must succeed, use `-ErrorAction Stop` where supported:

```powershell
try {
    Get-Item -LiteralPath './non-existent-file-005.txt' -ErrorAction Stop |
        Out-Null
}
catch {
    Write-Output "Could not read item: $($_.Exception.Message)"
}
finally {
    Write-Output 'finally runs when leaving the block.'
}
```

`-ErrorAction Stop` is a common parameter on many cmdlets, **not an option for arbitrary native executables**. When invoking native binaries, capture `$LASTEXITCODE` at the right time.

## 25. Creating and Cleaning Up Temp Directories in PowerShell

This example uses a GUID-named temp directory, creates a single file, and cleans up non-recursively:

```powershell
$root = Join-Path ([IO.Path]::GetTempPath()) (
    'cleanup-lab-' + [guid]::NewGuid().ToString('N')
)
$file = Join-Path $root 'report[demo].txt'
$created = $false

try {
    [void][IO.Directory]::CreateDirectory($root)
    $created = $true

    $encoding = [System.Text.UTF8Encoding]::new($false)
    [IO.File]::WriteAllText($file, 'example', $encoding)

    Get-Item -LiteralPath $file -ErrorAction Stop |
        Select-Object Name, Length
}
finally {
    if ($created) {
        try {
            if (Test-Path -LiteralPath $file -PathType Leaf) {
                Remove-Item -LiteralPath $file -Force -ErrorAction Stop
            }
            Remove-Item -LiteralPath $root -ErrorAction Stop
        }
        catch {
            Write-Warning "Cleanup incomplete: $($_.Exception.Message)"
        }
    }
}
```

- `[IO.Path]::GetTempPath()` picks the temp path per .NET/OS; privileged scripts must protect the parent path and permissions.
- A GUID name has tiny collision probability, yet `CreateDirectory` is not exclusive-create fail-if-exists; **do not treat it as a lock**.
- `-LiteralPath` preserves `[demo]` characters instead of interpreting wildcards.
- Omit `-Recurse`: if unexpected data remains in the directory, cleanup should report it for investigation.
- `[System.Text.UTF8Encoding]::new($false)` creates UTF-8 without BOM, avoiding default differences between Windows PowerShell 5.1 and PowerShell 7+.

In environments where another actor controls the temp root, GUIDs and quoting alone cannot prevent symlink/path races. Secure-open/exclusive-create and proper ACLs are required.

## 26. `Dispose()` Closes .NET Resources Promptly

`FileStream`, `StreamWriter`, and many .NET connections implement `Dispose()`. Do not wait for the garbage collector to clean up file handles:

```powershell
$dir = Join-Path ([IO.Path]::GetTempPath()) (
    'stream-lab-' + [guid]::NewGuid().ToString('N')
)
$stream = $null
$file = Join-Path $dir 'bytes.bin'

try {
    [void][IO.Directory]::CreateDirectory($dir)
    $stream = [IO.File]::Open(
        $file,
        [IO.FileMode]::CreateNew,
        [IO.FileAccess]::Write,
        [IO.FileShare]::None
    )

    $bytes = [byte[]](65, 66, 67)
    $stream.Write($bytes, 0, $bytes.Length)
    $stream.Flush()
}
finally {
    if ($null -ne $stream) {
        $stream.Dispose()
    }
    if ([IO.File]::Exists($file)) {
        [IO.File]::Delete($file)
    }
    if ([IO.Directory]::Exists($dir)) {
        [IO.Directory]::Delete($dir, $false)
    }
}
```

`FileMode.CreateNew` requires the file not to exist yet; `FileShare.None` restricts handle sharing per .NET/OS. `Dispose` closes the stream so the file is not held open when cleaning up its path.

**Warning:** if `Dispose()` throws an exception, subsequent deletion steps may not run. Production code should wrap each release step in its own `try/catch`, record cleanup errors, and decide which error returns to the caller. If the original processing step already failed, a new exception inside `finally` can even mask that error.

In PowerShell, `using` is a scoping/namespace directive; do **not** assume it auto-calls `Dispose` like C#'s `using` statement. Use `try/finally` explicitly.

## 27. Do Not Let Cleanup Errors Mask the Initial Exception

```powershell
$handle = $null

try {
    throw 'Processing step failed.'
}
catch {
    Write-Warning "Primary failure: $($_.Exception.Message)"
    throw
}
finally {
    if ($null -ne $handle) {
        try {
            $handle.Dispose()
        }
        catch {
            Write-Warning "Cleanup failure: $($_.Exception.Message)"
        }
    }
}
```

Here the original `throw` propagates to the caller. Cleanup handles its warning itself so it does not replace the original exception. The example only simulates an error without opening or deleting real files.

If cleanup is a **mandatory success condition**, do not always turn cleanup errors into warnings; an entrypoint error contract must reflect the final status. Conversely, if the task already failed, keep the primary cause and attach cleanup state for diagnostics.

## 28. PowerShell: `FileShare.None` and Handle-Based Locking

`FileStream` with `FileShare.None` can form part of an **exclusive-file-open protocol** among processes agreeing to use the same lock path. Safe lab example:

```powershell
$dir = Join-Path ([IO.Path]::GetTempPath()) (
    'lock-lab-' + [guid]::NewGuid().ToString('N')
)
[void][IO.Directory]::CreateDirectory($dir)
$lockFile = Join-Path $dir 'lock.bin'
$handle = $null

try {
    $handle = [IO.File]::Open(
        $lockFile,
        [IO.FileMode]::OpenOrCreate,
        [IO.FileAccess]::ReadWrite,
        [IO.FileShare]::None
    )

    Write-Output 'Holding exclusive file handle.'
}
finally {
    if ($null -ne $handle) {
        $handle.Dispose()
    }
    if ([IO.File]::Exists($lockFile)) {
        [IO.File]::Delete($lockFile)
    }
    [IO.Directory]::Delete($dir, $false)
}
```

The exercise uses a private directory, so it **does not demonstrate real contention**. For applications needing cross-session locking, the lockfile must sit at a **protected stable path** used by all processes. Do not auto-delete a stable lockfile after releasing the handle if contenders remain: unlink/recreate can make processes lock different filesystem objects.

`FileShare.None` is not equivalent to `flock` across every OS/runtime, especially over NFS, SMB, specialized filesystems, or processes not honoring the locking protocol. Test semantics in the actual environment before relying on it to protect shared data.

## 29. `FileShare.None`, `flock`, and Mutexes Are Not Uniform

| Primitive | Model | What to Verify |
|---|---|---|
| Bash `flock` | Descriptor-linked file lock | Same inode/filesystem, cooperating writers |
| Bash `mkdir` | Exclusive directory creation | Atomicity and stale-lock detection |
| PowerShell `FileShare.None` | File sharing mode via .NET/OS | Windows/Unix semantics, filesystem |
| Named mutex | Thread/process synchronization | Namespace, owner, permissions, abandoned state |
| Distributed lease | Service-backed coordination | Expiry, fencing, network partitions |

Do not assume a Bash writer using `flock` will automatically be blocked by a PowerShell writer using `FileShare.None` on every OS. To coordinate across languages, pick **one tested shared protocol**, or use a database/queue with transactions and proper permissions.

A process that ignores advisory locking can still edit the file. Locks do not replace ACLs or writer authorization.

## 30. Cleaning Up PowerShell Jobs Differs from Cleaning Up OS Processes

`Start-Job` returns a **job object**, not a PID. A job is typically managed with `Wait-Job`, `Receive-Job`, and `Remove-Job`:

```powershell
$job = Start-Job -ScriptBlock {
    Start-Sleep -Milliseconds 200
    [pscustomobject]@{ Result = 'OK' }
}

try {
    $null = Wait-Job -Job $job
    $output = Receive-Job -Job $job -ErrorAction Stop
    Write-Output "Result=$($output.Result)"
    Write-Output "State=$($job.State)"
}
finally {
    if ($null -ne $job) {
        if ($job.State -eq 'Running') {
            Stop-Job -Job $job -ErrorAction SilentlyContinue
            $null = Wait-Job -Job $job
        }
        Remove-Job -Job $job -ErrorAction SilentlyContinue
    }
}
```

- `Wait-Job` waits for the job; it **does not guarantee valid business output**.
- `Receive-Job` collects output and errors emitted by the job; a `Completed` job does not equal native exit 0.
- `Remove-Job` deletes the session's job record, not files on disk.
- `Stop-Job` stops the managed job, yet does not automatically guarantee all native grandchildren have died.

**Do not use a job Id as a process PID.** Mistakenly stopping via `Stop-Process -Id $job.Id` can target an unrelated OS process.

## 31. PowerShell Child Processes Must Be Managed via Process Objects

`Start-Process` creates an OS process; `-PassThru` returns a Process object when appropriate. With `-Wait -PassThru`, you can read `ExitCode` after completion:

```powershell
# Pattern for trusted executables and validated arguments:
# $process = Start-Process -FilePath $trustedExe -ArgumentList $trustedArgs -Wait -PassThru
# $code = $process.ExitCode
```

`Start-Process -ArgumentList` has specific quoting/joining rules. Passing an array does not guarantee argv boundaries remain intact across every OS/PowerShell version.

If you need to stop a child, save the Process object/PID **immediately upon creation** and verify ownership. `Stop-Process` can terminate a real app without letting code run graceful cleanup. **Do not try `Stop-Process -Id $PID`** because that is the active PowerShell process itself. Stopping a parent also does not automatically stop all children/grandchildren on every OS.

## 32. PowerShell `trap` Is Not Bash `trap SIGTERM`

On Unix, Bash has `trap INT TERM` and foreground process groups; on Windows, console events, cancellation, process termination, and the task scheduler follow a different model.

- `try/finally` is a good choice for cleanup while **control flow remains active**.
- The `trap` keyword in PowerShell handles **language errors**, not a copy of Bash signal traps.
- `Register-EngineEvent PowerShell.Exiting` has its own lifecycle and is not guaranteed to run after a force-kill.
- Hosts may provide cancel hooks or .NET `CancelKeyPress`, though semantics differ across consoles/runners.
- CI may graceful-stop first and then force terminate on timeout; at that point `finally` may not run.

Thus, **out-of-process recovery** is needed for staging files, stale locks, or incomplete artifacts after crashes. Never rely on a single PowerShell handler to claim resilience against all host-kill scenarios.

## 33. In CI, Cancellation and Retries Raise Cleanup Requirements

```text
Acquire lock
   ↓
Create private staging
   ↓
Generate → Validate
   ↓
Publish only when all mandatory steps succeeded
   ↓
Release handles → Delete staging → Release lock
   ↓
Return explicit exit status to CI
```

Failure paths must stay separate from success paths:

- **Cancellation:** runners may graceful-stop then force kill after timeout, so handlers may not finish running.
- **Retry:** new runs must never read unvalidated staging left behind by a previous run.
- **Concurrency:** two jobs updating the same output need properly scoped locks/transactions.
- **Identity:** each attempt should have a run/attempt ID; a PID is not a durable business ID.
- **Ownership:** delete only files and children belonging to the attempt being cleaned up.
- **Durability:** locks do not ensure flushed data; a moved filename does not prove data validity.
- **Secrets:** never write passwords, tokens, or the entire environment into diagnostics.
- **Exit status:** never let a final log statement return 0 and mask an error that occurred.

For periodic jobs, a **dedicated recovery task** may be needed to clean old staging by namespace, owner, and retention policy. Never run `rm -rf` on a shared temp directory just because a file looks unchanged for a while.

## 34. Choosing the Right Cleanup Mechanism by Resource Type

| Need | Bash/Unix | PowerShell/.NET |
|---|---|---|
| Create temp directory | `mktemp -d`, `umask` | TempPath + GUID/secure create |
| Clean on scope exit | `trap ... EXIT` | `try/finally` |
| Handle signals/cancellation | `trap INT TERM` per shell/TTY | Host-specific cancellation, finally if still running |
| Preserve errors | Capture `$?` before cleanup | ErrorRecord, timely `$LASTEXITCODE` |
| Close handles | `exec N>&-` or close API | `Dispose()` |
| Locks | `flock` or directory lock | FileStream/mutex or unified protocol |
| Child OS process | `$!` and `wait`, properly scoped signals | Process object and `WaitForExit` |
| Jobs | Bash `jobs`/`wait` | `Start-Job`, `Wait-Job`, `Receive-Job` |
| Delete paths with wildcards | Quoting, `--` where supported | `-LiteralPath` |
| Long-running across reboots | Service manager/scheduler | Task Scheduler/service/orchestrator |
| Post-crash recovery | Out-of-process, with owner/retention | Out-of-process, with owner/retention |

This is not a cell-by-cell syntax translation. Atomicity, lock ownership, error status, and handler execution capabilities vary by OS, filesystem, and runtime.

## 35. Exercise A: Bash Creating, Using, and Cleaning Up Temp Files

This exercise operates strictly inside a new `mktemp`-created directory without recursive deletion:

```bash
(
  umask 077
  dir="$(mktemp -d "${TMPDIR:-/tmp}/lesson-cleanup.XXXXXXXX")" || exit 1
  file="$dir/report.txt"

  cleanup() {
    code=$?
    trap - EXIT
    rm -f -- "$file" || :
    rmdir -- "$dir" || :
    exit "$code"
  }

  trap cleanup EXIT

  printf 'one\ntwo\n' > "$file" || exit 2
  printf 'Temp file contents:\n'
  cat "$file" || exit 3

  printf 'Processing complete.\n'
)
```

**Expected:** `one` and `two` are printed, and no temp directory remains after the subshell completes. Cleanup targets only the exact file and directory just created.

**Safe variation:** add `exit 7` **inside the subshell** right after the `cat` line; once the subshell ends, capture `$?` in the parent shell. The result must reflect `7` even though the handler successfully deleted the resources. Do not place `exit 7` directly in the parent terminal.

## 36. Exercise B: Bash Cleanup When an Error Occurs Mid-Way

```bash
(
  umask 077
  dir="$(mktemp -d "${TMPDIR:-/tmp}/failure-lab.XXXXXXXX")" || exit 1
  file="$dir/work.txt"

  finish() {
    original=$?
    trap - EXIT
    rm -f -- "$file" || :
    rmdir -- "$dir" || :
    printf 'Cleanup ran, original code=%s\n' "$original" >&2
    exit "$original"
  }
  trap finish EXIT

  printf 'partial\n' > "$file" || exit 2
  printf 'Simulating mandatory step failure\n' >&2
  exit 7
)
simulation_status=$?

printf 'Preserved final status: %s\n' "$simulation_status"
```

The exercise intentionally returns code `7` from the **subshell**; learners verify the cleanup message and `simulation_status`. A partial output file was created yet must never be used as a successful artifact.

**Question:** if `exit "$original"` in the handler is replaced with `exit 0`, what will CI understand? If file cleanup also fails, should policy keep code 7 or produce a different code, and why?

## 37. Exercise C: Directory Lock Lifecycle

Use a private lab directory to practice **acquiring, marking owner, and releasing**:

```bash
(
  umask 077
  root="$(mktemp -d "${TMPDIR:-/tmp}/lock-lesson.XXXXXXXX")" || exit 1
  lock_dir="$root/report.lock"
  owned=0

  cleanup() {
    code=$?
    trap - EXIT

    if (( owned )); then
      rm -f -- "$lock_dir/owner.txt" || :
      rmdir -- "$lock_dir" || :
    fi
    rmdir -- "$root" || :
    exit "$code"
  }
  trap cleanup EXIT

  if mkdir -- "$lock_dir"; then
    owned=1
    printf 'pid=%s\n' "$BASHPID" > "$lock_dir/owner.txt" || exit 2
    printf 'Acquired directory lock.\n'
  else
    printf 'Failed to acquire lock.\n' >&2
    exit 4
  fi
)
```

This exercise uses a private root so it does not test contention across multiple processes. For real locking, every contender must use the **same protected lock path**. If a process crashes, the lock directory remains; never auto-delete by age or PID without owner identification and race protection rules.

## 38. Exercise D: PowerShell `try/finally` on Error

Runs on Windows PowerShell 5.1 and PowerShell 7+ under normal filesystem conditions:

```powershell
$folder = Join-Path ([IO.Path]::GetTempPath()) (
    'finally-lesson-' + [guid]::NewGuid().ToString('N')
)
$file = Join-Path $folder 'draft.txt'
$created = $false

try {
    [void][IO.Directory]::CreateDirectory($folder)
    $created = $true

    [IO.File]::WriteAllText($file, 'temporary')
    Write-Output "Created temp file."

    # Intentionally simulate an error inside the try scope.
    throw 'Simulated business error.'
}
catch {
    Write-Output "Caught error: $($_.Exception.Message)"
}
finally {
    if ($created) {
        if ([IO.File]::Exists($file)) {
            [IO.File]::Delete($file)
        }
        if ([IO.Directory]::Exists($folder)) {
            [IO.Directory]::Delete($folder, $false)
        }
        Write-Output 'Cleaned up lab files.'
    }
}
```

**Expected:** the error message is handled by `catch` and `finally` deletes the exact file/folder. This snippet **only illustrates catching an error**, so because the exception was caught and not rethrown, callers/CI may treat the script as succeeding. In a real entrypoint, if the error must fail the job, **`throw` again or return a nonzero exit code intentionally**.

If a cleanup command throws an exception, subsequent cleanup steps may not run. Strict applications should catch errors per cleanup step, preserve the original error, and log diagnostics separately.

## 39. Exercise E: PowerShell Closing `FileStream` Before Deletion

```powershell
$folder = Join-Path ([IO.Path]::GetTempPath()) (
    'dispose-lesson-' + [guid]::NewGuid().ToString('N')
)
$stream = $null
$file = Join-Path $folder 'owned.bin'

try {
    [void][IO.Directory]::CreateDirectory($folder)
    $stream = [IO.File]::Open(
        $file,
        [IO.FileMode]::CreateNew,
        [IO.FileAccess]::Write,
        [IO.FileShare]::None
    )
    $bytes = [byte[]](0, 1, 2, 3)
    $stream.Write($bytes, 0, $bytes.Length)
}
finally {
    if ($null -ne $stream) {
        $stream.Dispose()
    }
    if ([IO.File]::Exists($file)) {
        [IO.File]::Delete($file)
    }
    if ([IO.Directory]::Exists($folder)) {
        [IO.Directory]::Delete($folder, $false)
    }
}
```

**Observation:** the file is created with `FileMode.CreateNew`, the process holds a handle during processing, and closes it with `Dispose` before deleting. On Windows, keeping an open handle with an incompatible sharing mode can cause deletion to fail. On Unix, file-unlink behavior differs, so **do not conclude from successfully deleting a filename that the handle was closed**.

The exercise uses a single random directory, targets no system files, and does not run `Stop-Process`.

## 40. Pre-Production Test Matrix

Test at least the following cases rather than only the happy path:

| Scenario | Verification Question | Expected Outcome |
|---|---|---|
| Normal completion | Any staging files left? | Cleaned up; official artifact kept |
| Failure before acquire | Did handler delete wrongly? | Untouched unowned resources |
| Failure right after directory creation | Is empty directory cleaned? | Yes, or clear diagnostic |
| Failure after partial write | Is partial published? | No |
| Handled Ctrl-C/TERM | Does handler attempt cleanup? | Yes, within runtime limits |
| SIGKILL/forced termination | Is there a recovery workflow? | Yes, out-of-process |
| Cleanup also errors | Is original error still recorded? | Yes; status per contract |
| Two processes contend for lock | Only one owner at a time? | Yes, per tested protocol |
| Process dies holding directory lock | Is there a stale-lock policy? | Yes, no blind deletion |
| Path has spaces/`[`/`]` | Which file is targeted? | Exact literal path |
| File still held by child | Is child awaited/stopped properly? | Yes, no misdirected kills |
| Run in CI/container | Do namespaces/permissions/TTY differ? | Evaluated and tested in actual environment |

Only record tests as **actually executed** when you have the environment and verification evidence. A syntax example in documentation does not mean it has been tested across every OS version.

## 41. Cleanup Troubleshooting Table

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Temp file remains after `exit` | Trap unregistered, registered too late, or cleanup errored | Register after acquire, log diagnostics |
| EXIT trap runs in wrong scope | Mixed scripts/sourcing/subshells or overwritten handler | Scope clearly and manage traps centrally |
| CI reports success despite error | Final `rm`/`printf` masked status | Capture `$?` at top of handler, return right code |
| `rm` deleted wrong file | Path variable altered, missing ownership | Delete only created and verified resources |
| `rmdir` reports directory not empty | Foreign files or child still writing | Do not blindly replace with recursive delete |
| `mktemp` fails to run | Utility/options differ by OS | Verify implementation and parent temp dir |
| Lock fails to block two processes | Only marker file or non-shared lockfile used | Use atomic-create/lock protocol |
| `flock` lock vanishes or releases late | FD closed or inherited by child | Control FD lifetime and children |
| Two processes both hold "lock" | Lockfile unlinked/recreated | Never delete stable lockfile with contenders |
| Directory lock persists forever after crash | Directory not auto-deleted by OS | Authenticated stale-lock recovery |
| PID in lockfile is gone | Process died/different namespace/lacks perms | Do not automatically assume safe to delete lock |
| PowerShell cannot delete file | FileStream not Disposed or lacks perms | Close handle, check errors |
| PowerShell catch does not run | Cmdlet emitted non-terminating error | `-ErrorAction Stop` where appropriate |
| `finally` did not run after kill | Process forcefully terminated | Out-of-process recovery |
| `Remove-Job` did not resolve child | Job record differs from native process tree | Manage children separately |
| Native failure ignored | `$LASTEXITCODE` not read | Capture right after native call |
| JSON output corrupted | Cleanup logs written to stdout | Separate stderr/Error/Information streams |
| Partial artifact published | Check relied only on file existence | Validate status/schema and controlled commit |
| Fails only on Windows/macOS | Different lock/path/encoding semantics | Test on real OS, version, filesystem |

Useful diagnostic flow: **which resource → who created/holds it → did handler run → deleted/released in right order → any races/OS differences → how were original and cleanup statuses reported?**

## 42. Temporary File, Lock, and Resource Cleanup Checklist

1. **Identify the owner** before deleting files, closing handles, or stopping processes.
2. **Create a private temporary directory** with an appropriate primitive; avoid predictable names in shared areas.
3. **Restrict permissions/ACLs** and verify parent directories, especially in high-privilege scripts.
4. **Register cleanup right after acquire**, never wait until the end of the task.
5. **Capture error status before cleanup**, preserving the primary cause even when cleanup steps also error.
6. **Make cleanup handle unallocated resources safely**, already-released items, or unexpected contents.
7. **Quote Bash paths and use `-LiteralPath` in PowerShell** when needed.
8. **Never use `rm -rf` with unverified paths**, and never wipe an entire shared temp directory.
9. **Never treat marker files as locks**, and never use check-then-create instead of atomic lock acquisition.
10. **Never unlink a stable flock file while contenders remain**, and never delete stale locks by PID alone.
11. **Control FD/handle lifecycles**, closing/Disposing before cleaning up and publishing.
12. **Stop/wait on self-created children**, never kill by generic process name.
13. **Separate staging from published artifacts**, never letting cleanup delete committed data.
14. **Remember the limits of SIGKILL/crashes/power loss**; out-of-process recovery is required.
15. **In PowerShell, handle non-terminating errors intentionally**, never assuming `catch` always runs.
16. **In CI, reflect failure via an explicit exit contract**; never rely on error messages in place of status.
17. **Test concurrency, cancellation, cleanup failure, and unusual paths** on the real OS/filesystem.
18. **Avoid leaking secrets in argv, logs, and lock metadata**; apply retention policies to sensitive staging.

## 43. Self-Check Questions

1. Why is cleanup part of correctness, not merely space optimization?
2. What is the difference between "a temp file belonging to me" and "a file with a name like mine"?
3. When a process terminates, does the OS automatically delete temp files?
4. How does `umask 077` help in Bash examples?
5. Why prefer `mktemp -d` over a fixed directory name?
6. Does `trap ... EXIT` run after `SIGKILL`?
7. With Ctrl-C/TERM, why might the handler not run immediately?
8. When cleanup runs, when must `$?` be read so the original error code is not masked?
9. Why might a cleanup failure need to change the final exit code when the main task succeeded?
10. By what condition is cleanup idempotence bounded?
11. Does quoting `"$path"` itself prove the file is permitted to be deleted?
12. Which class of PowerShell bugs does `-LiteralPath` prevent?
13. Why does checking that a `.lock` file does not exist and then calling `touch` fail to guarantee mutual exclusion?
14. Which resource is `flock` bound to and when is the lock normally released?
15. Why should a stable flock file not be deleted while contenders remain?
16. What advantage does a `mkdir` lock offer and what problem does it leave after a crash?
17. Why does `kill -0 PID` not prove a lock is stale?
18. How do `SIGTERM` and `SIGKILL` differ regarding cleanup capability?
19. Why close file handles before deleting files, especially on Windows?
20. How does `try/finally` differ from Bash `trap EXIT` in scope?
21. When does PowerShell `catch` miss an error from a cmdlet?
22. What resources does `Dispose()` release?
23. Is `FileShare.None` an exact counterpart to `flock` on every platform?
24. Do `Remove-Job` and `Stop-Process` share the same scope?
25. Why must a report not be published solely because the staging file exists?
26. If a CI runner is forcefully terminated, what mechanism handles leftover temp files?
27. Describe a test scenario where two writers contend for the same lock.
28. To audit a failed cleanup, what should be logged without exposing secrets?

**Hints:** (1) also involves locks, partial data, and permissions; (2) ownership cannot be inferred from name; (3) no; (4) restricts permissions; (5) reduces name collisions/races; (6) no; (7) timing and foreground children; (8) top of handler; (9) cleanup is a mandatory condition; (10) only over owned resources; (11) no; (12) wildcard parsing; (13) check-then-create race; (14) FD/file lock, released when all related descriptors close; (15) can create multiple independent lock inodes; (16) atomic create yet stale directory; (17) PID reuse/permissions/namespace; (18) TERM is handleable, KILL is not; (19) avoids holding resources and sharing violations; (20) shell exit vs block scope; (21) non-terminating error; (22) handles/streams; (23) no; (24) no; (25) insufficient status/validation; (26) out-of-process recovery; (27) same path, only one enters critical section; (28) run ID, resource type, owner, status, and sanitized error.

**Remember:** Reliable cleanup requires **clear ownership, safe acquisition, ordered release, error-status preservation, and post-crash recovery**. In Bash, coordinate `mktemp`, `umask`, `trap`, `wait`, and locking protocols; in PowerShell, use `try/finally`, `Dispose()`, `-LiteralPath`, and properly layered job/process management. Never substitute a broad delete command, an old PID, or a plain `.lock` file for proper resource lifecycle design.
