# Creating Temporary Files Safely and Avoiding Name Collisions

## 1. Why Is "Just a Temporary File" Also a Security Issue?

A script needing to store intermediate results is often written naively:

```bash
# UNSAFE PATTERN — do not use in real programs:
# echo 'report data' > /tmp/report.txt
# converter --input /tmp/report.txt
# rm /tmp/report.txt
```

On a multi-user host, with concurrent CI jobs, or multiple processes running together, `/tmp/report.txt` is a predictable name. That name might **already exist**, belong to someone else, be a symbolic link, or hold stale data. Two concurrent runs can also overwrite each other's output. If the script runs with elevated privileges, the harm can go far beyond producing a wrong report.

The lesson **"Creating Temporary Files Safely and Avoiding Name Collisions"** belongs to the **Security** chapter of the **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** module. Within the scope of learning shells, quoting, paths, environment variables, I/O streams, pipelines, exit codes, and Bash–PowerShell automation, we will establish rules for creating, using, and cleaning up temporary resources **in a controlled way**, without relying on fixed names or luck.

Code snippets marked *unsafe* are for analysis only; do not execute them with real data. Later hands-on exercises use a private workspace and require no administrative privileges.

## 2. Learning Objectives

After this lesson, learners can:

1. Distinguish **choosing a name** from **creating an object on the filesystem**.
2. Explain collision, TOCTOU, symbolic link, hard link, and parent-directory write-permission risks.
3. Understand the requirement for **exclusive/atomic creation**, not merely random names.
4. Use `mktemp`/`mktemp -d` on appropriate systems and check permissions.
5. Write Bash cleanup with `trap`, preserving exit status and avoiding out-of-scope deletions.
6. Use .NET/PowerShell `GetTempFileName`, `FileMode.CreateNew`, and `try/finally` accurately.
7. Use Python `tempfile`/`mkstemp`/`TemporaryDirectory`, managing handles and cleanup timing.
8. Choose where to place temp data by lifecycle: filesystem, container, CI, service, shared volume.
9. Distinguish temporary staging, published output, and durability when persistent storage is needed.
10. Test inputs with spaces, concurrent jobs, mid-run failures, and cleanup failures.

## 3. What Kinds of Data Can Temporary Files Contain?

| Content | Example | Consequence if created or cleaned improperly |
|---|---|---|
| Intermediate processing data | CSV, JSON, converted images | Cross-job result mixing, data loss |
| Dynamically generated configuration | CLI options file | Swapped before tool opens it, spoofed config used |
| Sensitive data | Tokens, copies of customer documents | Exposure via permissions/logs/backups |
| Logs or diagnostics | stderr snapshot | Exposes paths, secrets, or gets overwritten |
| Lock/pid markers | Worker coordination file | Collisions, stale locks, or hijacked locks |
| Artifact staging | File to be renamed to final output | Publishing incomplete files |
| Named pipe/socket | Local IPC endpoint | Name hijacking/data interception by another process |

"Temporary" does not mean **unprotected**. A temporary file can hold more sensitive content than final output because it contains unfiltered raw data.

## 4. Three Distinct Properties: Uniqueness, Security, and Durability

- **Uniqueness (avoiding name collisions):** reduces the chance two jobs pick the same name.
- **Security (preventing object hijacking/tampering):** the caller holds appropriate permissions and actual creation happens **atomically/exclusively** on the target filesystem.
- **Durability (persistence):** data survives failures, reboots, container replacement, or crashes; appropriate commit/flush/fsync/backup rules apply.

An unpredictable name reduces collision probability, yet does not guarantee attackers cannot observe/intercept it. A safely created file may be wiped when a CI job ends. A file on a persistent volume may have been created unsafely. **Never substitute one property for all three goals.**

## 5. Threat Model: Who Can Cause Name Collisions?

Identify competing actors:

1. **Two runs of the same script** in a pipeline.
2. **Two users on the same machine** sharing a temp directory.
3. **Another child process or service** with write rights to that location.
4. **An untrusted process** actively pre-creating a path or symlink before the script runs.
5. **A killed/crashed job** leaving behind files from an earlier run.
6. **A new container/process** seeing a shared volume or different mount.
7. **Network filesystems** with semantics and visibility different from local filesystems.

Not every temp path lives in `/tmp`; a build tool may create temporary files inside a workspace or cache shared across workers. It is **parent-directory write permissions** and how new files are opened—not whether a folder name sounds "internal"—that determine risk.

## 6. Why `$$`, PID, Timestamps, and Counters Are Not Enough

Names like:

```text
/tmp/report.12345
/tmp/report.20261204
/tmp/report.$PID.$COUNTER
```

may **collide less often** than `/tmp/report.txt`, yet still suffer flaws:

- PIDs can be reused; uniqueness across time is not guaranteed.
- Timestamps have finite resolution, and multiple jobs can spawn simultaneously.
- Counters live per-process or reset across restarts.
- Names are predictable if others can observe PIDs or schedules.
- **The file-creation step** can still overwrite an existing path if opened unsafely.

Random names with sufficient entropy reduce collisions and guessing, yet **do not replace** exclusive creation and permission checks.

## 7. Time-of-Check to Time-of-Use (TOCTOU)

A flawed pattern:

```text
T1: if not exists("/tmp/my-job.tmp")
T2: other process creates "/tmp/my-job.tmp" or a symlink
T3: script opens "/tmp/my-job.tmp" for writing
```

Checking `exists` at T1 does not reserve the name for T3. Between checking and opening, the filesystem can change. In this race, an attacker with write access to the parent directory can redirect the script to write to another resource; two benign jobs can also accidentally choose the same path.

**Solution:** ask the OS/filesystem to **create the file if and only if the name does not yet exist** in one operation, or use an equivalent exclusive directory-creation API. Never loop `while [ -e "$file" ]` followed by `touch "$file"` as a locking mechanism.

## 8. What Is Atomic/Exclusive Creation?

With POSIX file APIs, the concept is usually opening a file with `O_CREAT | O_EXCL` flags (and an appropriate mode). When supported per the filesystem contract, creation **refuses to overwrite** any already-existing object with the same name.

On .NET/Windows, `FileMode.CreateNew` requires creating a new file and errors if the path already exists. In Python, `tempfile.mkstemp` uses a safe temporary-file creation API and returns an **already-open descriptor**.

```mermaid
flowchart TD
    A["Choose controlled parent directory"] --> B["Request exclusive file creation"]
    B --> C{"Did OS create successfully?"}
    C -->|"Name collision"| D["API picks another name / retries per policy"]
    D --> B
    C -->|"Permission/IO error"| E["Fail cleanly, do not overwrite"]
    C -->|"Yes"| F["Hold handle + ownership rights"]
    F --> G["Write/read via handle per protocol"]
    G --> H["Close and perform controlled cleanup"]
```

Note: **atomicity has OS and filesystem boundaries**; it does not automatically guard against network errors, quotas, power loss, or another process with equal permissions modifying the created file.

## 9. "Name Does Not Exist" Differs From "Handle Already Belongs to You"

A call that merely **returns a name string** without creating the file has not claimed ownership. By contrast, an API returning a **file descriptor/FileStream for the newly and exclusively created file** lets the process write directly without closing and reopening by a filename that could be swapped.

Ideal flow for short-lived data:

1. Call a temp-file creation API that guarantees collision safety.
2. Keep the file handle open during writes/reads if the workflow permits.
3. Close the handle afterward and handle operation results.
4. Only then remove files/dirs owned by the job, rather than inferring ownership from names.

If a child program **only accepts a filename**, you may need to close the handle before the child opens it; place the file inside a **private directory** and control who can swap files during that gap.

## 10. Symlinks and Hard Links Can Make Filenames Deceptive

A **symbolic link** (symlink) is a filesystem object pointing to another path. If another process can create a symlink at a predictable temp name, a script opening the file in overwrite mode can be redirected.

A **hard link** gives another name to the same file object on supported filesystems; hard-link creation is constrained by OS/permissions/policy. These hazards cannot be solved merely with a "normalize string" function.

- Avoid opening externally named files in shared directories in overwrite mode.
- When guarding against symlink traversal, use open/dir-handle APIs and appropriate OS flags; `lstat` followed by `open` does not eliminate races by itself.
- Do not run `chmod`/`chown` on a predictable temp path to "fix permissions" before verifying the object.
- On Windows, there are also **reparse points/junctions** and ACLs—not only POSIX symlinks.

In this lesson, we prioritize **proper library temp-creation APIs** and **private workspaces** to minimize writing custom race-prone logic.

## 11. The Parent Directory Matters Just as Much as the Filename

Even with a safely generated filename, data remains at risk if its containing directory:

- Is writable by an untrusted user/process.
- Is a symlink or has a path component that can be swapped unexpectedly.
- Resides on a network/share with unexpected rules.
- Has backup/snapshot/logging policies unsuitable for secrets.
- Is on a volume that gets wiped while the job needs durable output.

On Unix, a job's private workspace directory often uses mode `0700`; a file containing secrets may use mode `0600`, affected by `umask`. On Windows, directory/identity ACLs are required. Shared directories like `/tmp` commonly have the sticky bit on Unix to restrict unlinking by non-owners, yet **the sticky bit does not replace safe naming and exclusive creation**.

## 12. Responsible Temporary Resource Creation Workflow

```text
Identify identity and data
  → choose temp root per OS/policy
  → validate root, permissions, free space, and lifecycle
  → atomically create a workspace/file with an unpredictable name
  → use the handle and/or private workspace
  → invoke tools/children with quoted paths and appropriate privileges
  → verify output/exit code
  → publish durable output if needed
  → clean up only objects owned by the job
```

Pre-checks only make failures clearer; **the filesystem can change** while running, so every I/O operation must still check return values/exceptions. Cleanup must handle mid-run failures and cases where a process is killed before running handlers.

## 13. Bash/Unix: How Does `mktemp` Differ From `touch`?

In common GNU/BSD/BusyBox implementations, `mktemp` creates a **new file** using a collision-resistant name and safer file creation than picking fixed names yourself:

```bash
# Illustration on a shell with mktemp; do not run inside automated steps here:
tmp_file="$(mktemp)" || exit 1
printf 'created=%s\n' "$tmp_file"
rm -f -- "$tmp_file" || exit 1
```

The core point is that **`mktemp` creates the real object**, not just a string. For scripts needing a dedicated directory, `mktemp -d` is often more convenient because child files created by the job sit inside a space with restricted permissions.

Check the `mktemp` on your **exact target system**: GNU, BSD, and BusyBox differ in options and template rules. `mktemp` is **not guaranteed available in every minimal POSIX sh environment**, so portable scripts must declare the dependency or use a runtime API instead.

## 14. Bash: Create One Temporary Workspace Instead of Many Predictable Filenames

On Unix environments supporting the template syntax:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

tmp_root="${TMPDIR:-/tmp}"
[[ "$tmp_root" = /* && -d "$tmp_root" ]] || {
    printf 'TMPDIR must be an existing absolute directory\n' >&2
    exit 2
}

workspace="$(mktemp -d "${tmp_root%/}/lesson.XXXXXXXX")" || exit 1
trap 'rmdir -- "$workspace"' EXIT
printf 'Created a private workspace: %s\n' "$workspace"

# Example creates only an empty directory; the EXIT trap attempts to remove that exact directory.
```

`mktemp -d` attempts to create **a new directory with a unique name** per the tool's contract. Child files inside can then use fixed names such as `input.json` or `output.txt` **inside the private workspace**, provided the directory truly cannot be modified arbitrarily by others.

`umask 077` lowers default POSIX mode bits on newly created files; `mktemp` implementations typically set restrictive permissions themselves, yet you should not assume that replaces policy/ACL checks on other filesystems. For cross-platform or shared/network filesystems, verify actual `mktemp` semantics.

## 15. Meaning of `umask`, Mode 0600, and Mode 0700

On Unix, `umask` modifies the mode requested at creation time. For example, `umask 077` typically turns a regular-file creation request of `0666` into `0600`, and a directory request of `0777` into `0700`.

| Common mode | Meaning | Notes |
|---|---|---|
| `0600` | Owner can read/write file | Does not prove the file is excluded from backups/snapshots |
| `0700` | Owner can enter/read/write directory | Still depends on ACLs, mounts, and OS |
| `0644` | File readable by others per POSIX bits | Usually unsuitable for storing secrets |
| `0777` | Broad permissions per POSIX bits | Never use to "fix" temp permission failures |

`umask` is not an environment variable; it is a process attribute typically inherited by children. Set `umask 077` inside the job scope or a subshell when handling sensitive data, rather than changing the user's global interactive environment unconditionally.

On Windows NTFS, permissions are governed primarily by **ACLs**, which cannot be modeled completely just by viewing mode bits from WSL or an emulated shell.

## 16. Bash: Complete Pattern for Creating, Using, and Cleaning Up a Workspace

Example for Bash using common `mktemp`, `rm`, and `rmdir`. All writes/deletions happen strictly inside the **randomly named directory just created by the script**:

```bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

tmp_root="${TMPDIR:-/tmp}"
if [[ "$tmp_root" != /* || ! -d "$tmp_root" ||
      ! -w "$tmp_root" || ! -x "$tmp_root" ]]; then
    printf 'Invalid/inaccessible absolute temp root\n' >&2
    exit 2
fi

workdir="$(mktemp -d "${tmp_root%/}/lesson.XXXXXXXX")" || exit 1

cleanup() {
    local code=$?
    trap - EXIT

    if ! rm -f -- "$workdir/data.txt"; then
        printf 'Unable to remove temporary file\n' >&2
        if (( code == 0 )); then code=1; fi
    fi
    if ! rmdir -- "$workdir"; then
        printf 'Unable to remove temporary workspace\n' >&2
        if (( code == 0 )); then code=1; fi
    fi
    exit "$code"
}
trap cleanup EXIT

printf 'test payload\n' > "$workdir/data.txt"
printf 'Read back: '
cat -- "$workdir/data.txt"
```

**Key points:**

- The workspace is created before registering cleanup; the trap is set right after creation succeeds to narrow the window.
- All paths are quoted, and child files are named **strictly inside the private directory**.
- `rm -f` takes explicit file paths only; `rmdir` removes the directory only if empty, **with no `rm -rf` on the temp root**.
- The handler preserves the original exit status. If main work succeeds but cleanup fails, the exit code becomes non-zero; if main work failed, cleanup does not overwrite it with success.
- `trap EXIT` is not guaranteed to run after `SIGKILL`/power loss and does not replace a garbage-collection policy for crashed jobs.
- Paths and permissions can still change at runtime; do not escalate privileges if `rmdir` fails.

The example requires no writes to system `/tmp` outside its own directory, no network, and no admin rights.

## 17. `trap EXIT` Does Not Replace a Full Signal-Handling Policy

In Bash, `trap '...' EXIT` handles cleanup along supported exit paths. However:

1. `SIGKILL` cannot be caught, blocked, or handled by traps.
2. Power loss, kernel crashes, or filesystem corruption also skip cleanup handlers.
3. `SIGTERM`/`SIGINT` may require explicit exit logic depending on the job.
4. While a blocking command/child runs, signal-trap execution can be delayed.
5. A script that is **sourced** rather than run standalone can overwrite the caller's traps and shell state.

If a workflow needs explicit TERM/INT handling, a Bash pattern is:

```bash
# Add only to a STANDALONE SCRIPT that already has trap cleanup EXIT:
# trap 'exit 130' INT
# trap 'exit 143' TERM
```

Codes 130/143 follow the common Unix `128 + signal number` convention; this is **not a universal exit-code contract** across every scheduler. With background workers/child processes, you must also manage children, sessions/process groups, and stop timing via APIs.

## 18. Preserve Exit Codes: Do Not Let "Cleanup Done" Mask the Original Error

Reliability anti-pattern:

```bash
# DO NOT apply this unconditional cleanup pattern:
# do_work
# rm -f "$tmp"
# echo "done"
```

When `do_work` fails, a trailing `echo` can make the script return 0 if errors are unhandled. A failing cleanup command can also accidentally overwrite the original status.

Principles:

- Capture status **immediately** after the tracked operation (`rc=$?`).
- Do not write `if ! do_work; then rc=$?` if you want the real status: `!` inverts success/failure.
- Give cleanup failures an explicit policy; if main work succeeded but cleanup failed, report clearly instead of claiming a clean run.
- In pipelines, account for `pipefail` and per-command statuses when needed.
- Never slap `exit 0` onto every exit path merely to make CI look green.

Print error messages to stderr, never mixing them into stdout when stdout is a data pipeline.

## 19. Avoid `rm -rf "$TMPDIR"` and Unchecked Path Variables

An extremely dangerous expression:

```bash
# DANGEROUS PATTERN — ABSOLUTELY DO NOT EXECUTE:
# rm -rf "$TMPDIR"
```

`TMPDIR` is usually the **shared temp root**, not a single-run workspace. If the variable is empty, wrong, or pointed at a sensitive location, recursive deletion can destroy multiple jobs' assets.

During cleanup, keep **the exact path returned by atomic creation** for that run, verify creation succeeded, track ownership scope, and remove only entries created by the job. You can avoid `rm -rf` by removing known files and calling `rmdir`; if a job creates a complex tree, use a cleanup policy with verified boundary and symlink checks rather than concatenating paths and deleting blindly.

Never run `chmod -R 777` to "make cleanup easier": that opens permissions and breaks ACLs/policy.

## 20. `mktemp -u` Is Not Safe for Reserving a Name

Many `mktemp` tools support `-u`/`--dry-run` ("print name only"). This **creates no file/directory and holds no exclusive reservation**:

```bash
# DO NOT use this race-prone pattern:
# tmp_name="$(mktemp -u)"
# printf '%s\n' "payload" > "$tmp_name"
```

Between the two commands, another process can create a file/symlink with that exact name. Even with an unpredictable name, **a race condition exists**.

Use `mktemp` (creates a file) or `mktemp -d` (creates a directory), and keep the allocated resource. In programming languages, use `mkstemp`/exclusive-create APIs instead of standalone `tempfile.mktemp` or `GetRandomFileName`.

## 21. Exclusive `mkdir` Can Act as a Lock, Do Not Confuse With `mkdir -p`

On many filesystems, creating a new directory with `mkdir path` fails if the directory **already exists**. This can serve as a name-reservation/lock operation under an appropriate contract:

```bash
# Illustrative example using a path inside a private workspace:
if mkdir -- "$workdir/reservation"; then
    printf 'This process created reservation\n'
else
    printf 'Name already exists or directory creation failed\n' >&2
fi
```

However, `mkdir -p` typically succeeds when the directory already exists and **does not prove this process exclusively created it**. On network filesystems, distributed locking may have different semantics/caching; `mkdir` alone provides neither robust ownership leases nor stale-lock recovery.

In this lesson, the goal is a **private temp workspace**, not turning every temp directory into an inter-process lock. If locking is needed, design stale-state handling, crash recovery, and fairness separately.

## 22. Fixed Names Inside a Private Directory Can Be Acceptable

Two contrasting patterns:

```text
Discouraged:
  shared /tmp/report.json
  shared /tmp/input.txt

Usually better:
  /tmp/job.A7f3Xz9Q/input.txt
  /tmp/job.A7f3Xz9Q/report.json
```

In the second pattern, `input.txt` and `report.json` remain fixed names, yet **each job's directory** is freshly created, permission-restricted, and never reused. This lets tools requiring fixed filenames work without juggling many random paths.

Still, if **multiple parallel tasks** share the same job workspace, they can collide on filenames. For task-level concurrency, use per-task subdirectories/files or an explicit locking/atomic-create protocol.

## 23. Never Copy a Temp Path From Logs and Reuse It as a Security Key

A random path is not a credential, token, or authentication secret. An attacker with directory-level access can observe open handles, directory entries, or process arguments; logs can also expose the path.

**Distinction:** random names reduce collision probability, directory permissions/ACLs control access, and handles from exclusive creation bind the process to the created resource. Never treat a filename as proof that "whoever knows the name is authorized."

Do not log sensitive temp contents or full temp paths unnecessarily. Passing temp paths via command-line arguments can also expose paths in process metadata; evaluate against your threat model.

## 24. Portability of `mktemp`: Do Not Assume All Implementations Match

GNU `mktemp`, BSD/macOS `mktemp`, and BusyBox utilities share the same goal yet differ in:

- How the temp root is chosen: `TMPDIR`, `-p`, `-t`, and absolute templates.
- Number/position of `X` characters in templates and suffix handling.
- Error messages, exit codes, and option availability.
- Behavior on unusual filesystems/mounts or unwritable directories.

`mktemp -d "/path/to/tmp/job.XXXXXXXX"` is common, yet use it only when the **target implementation** supports it. `mktemp` is not guaranteed available in every minimal POSIX sh environment. In CI, pin images/toolchains or check capabilities before touching data.

**Never ignore exit status:** if temp creation fails, the filename variable may be empty, making subsequent usage/cleanup of an empty path especially hazardous.

## 25. Bash `noclobber` Is Helpful, Does Not Replace `mktemp`

`set -C`/`set -o noclobber` in Bash and several shells stops many `>` redirections from overwriting existing regular files:

```bash
(
    set -C
    # Inside this subshell only, > applies noclobber semantics.
)
```

Yet `noclobber` does not generate high-entropy names, private directories, permission policies, resource ownership, or cleanup. It only governs shell redirections, **not every API used by child executables**.

When safe temp files are needed, prefer `mktemp` or OS/runtime exclusive-create APIs. Never build a "if it doesn't exist yet, touch it" loop and call it race-proof.

## 26. `>` Redirection Still Carries Truncation Risks

```bash
# DO NOT use a predictable name for sensitive files:
# printf 'secret\n' > /tmp/job-output.txt
```

A standard `>` redirection can create a file or **truncate an existing file** depending on shell options and permissions. `> "$path"` preserves a path argument containing spaces, yet **does not alter file open flags** or guarantee exclusive creation.

Use `mktemp`, a private workspace, or file descriptors/handles from an exclusive-creation API. Even a properly quoted filename inside an untrusted directory can be swapped before opening.

## 27. When a Child Program Accepts Only a Filename

Some tools require `--input-file PATH` or `--config PATH` rather than stdin. A sound workflow:

1. Create a **private workspace** with a safe API.
2. Create the new input file inside with restricted permissions.
3. Write/flush/close the file per the program's protocol.
4. Invoke the tool passing the filename as **a single argument**, without shell-command string concatenation.
5. Collect stdout/stderr and inspect exit status.
6. Clean up only after no process holds the file open.

```bash
# Illustration inside a script that created $workdir safely:
# printf '%s\n' 'validated-input' > "$workdir/input.txt"
# /trusted/bin/converter --input-file "$workdir/input.txt"
```

If multiple tasks run concurrently inside one workspace, give each task its own subdirectory/file; a **per-job** directory does not isolate individual workers on its own.

## 28. `TMPDIR`, `TEMP`, and Temp Roots Are Inputs That Require Validation

`TMPDIR`, `TMP`, `TEMP`, or runtime temp settings may be supplied by a user, launcher, CI system, or service. A privileged job should not blindly trust an environment-provided path merely because an API calls it "temporary."

Check:

- Path is absolute, directory exists, and does not point into out-of-policy data areas.
- Owner/ACLs and parent-directory permissions, symlinks/reparse points.
- Mounts, quotas, network filesystems, container namespaces, and backup policies.
- Current process identity.
- Who else can observe, modify, or delete entries in the temp workspace.

**Never run `chmod 777` on a temp root** to "fix" permission errors. For privileged services, select the temp root/private directory per deployment policy and use exclusive-create APIs.

## 29. PowerShell: `[IO.Path]::GetTempPath()` Selects a Location, Creates No File

```powershell
$root = [System.IO.Path]::GetTempPath()
Write-Output "Temp root selected by runtime: $root"
```

This method returns the OS/runtime temp root path, yet **creates no file**, does not verify caller write rights, and does not validate ACLs or protect against actors with access inside that directory.

Do not append a fixed `report.tmp` to `$root` and overwrite it. For sensitive data, check temp-root policy and use real/exclusive creation APIs with appropriate permissions.

## 30. PowerShell/.NET `GetTempFileName()` Creates an Actual File

`System.IO.Path.GetTempFileName()` returns the path of a **newly created file**, unlike `GetRandomFileName()` which only returns a string:

```powershell
$tempFile = [System.IO.Path]::GetTempFileName()
try {
    [System.IO.File]::WriteAllText($tempFile, 'lab data')
    Write-Output "Temporary file: $tempFile"
}
finally {
    if (Test-Path -LiteralPath $tempFile -PathType Leaf) {
        Remove-Item -LiteralPath $tempFile -Force -ErrorAction Stop
    }
}
```

This test only creates a runtime-chosen file and deletes that exact file, requiring no admin rights. However:

- On older .NET Framework/OS versions, naming schemes and temp-file count limits differ; verify your target runtime.
- `WriteAllText` **reopens by path** after creation closed the handle; in directories with untrusted actors, that gap must be guarded by ACLs/private workspaces.
- `Test-Path` is not an anti-TOCTOU ownership check; it is merely a convenience check inside a trusted directory demo.
- If cleanup fails, `finally` can throw a new exception; real applications need a policy preserving the original error and reporting cleanup failure separately.

## 31. PowerShell `New-TemporaryFile`: Check Version/Cmdlet Before Calling

Some PowerShell versions include `New-TemporaryFile` to create an actual file in the temporary directory:

```powershell
if (Get-Command New-TemporaryFile -ErrorAction SilentlyContinue) {
    Write-Output 'New-TemporaryFile is available'
}
else {
    Write-Output 'Use a supported .NET temp-file creation API'
}
```

Having the cmdlet in a session does not automatically ensure file permissions suitable for every secret. For automation targeting both Windows PowerShell 5.1 and PowerShell 7+, check feature availability/version/OS rather than assuming interactive profiles preloaded a cmdlet.

When using `New-TemporaryFile`, **the caller remains responsible for cleaning up the file** when done.

## 32. `GetRandomFileName()` Only Generates a Name, Reserves Nothing

```powershell
$name = [System.IO.Path]::GetRandomFileName()
Write-Output "Candidate name (not created): $name"
```

`GetRandomFileName()` generally produces a collision-resistant string, yet opens no file and creates no directory. This pattern:

```powershell
# RACE-PRONE PATTERN — DO NOT RUN FOR SECRETS:
# $path = Join-Path $env:TEMP ([IO.Path]::GetRandomFileName())
# if (-not (Test-Path $path)) { Set-Content $path 'secret' }
```

still suffers TOCTOU. **Picking a name** and **exclusively creating it** are two distinct steps; use `FileMode.CreateNew` or an appropriate temp-create API to combine non-existence checking and creation atomically.

## 33. PowerShell/.NET: `FileMode.CreateNew` Creates a File Exclusively

A safe pattern for **preventing name overwrites** on a short-lived file; run only inside an authorized temp root with controlled ACLs:

```powershell
$root = [System.IO.Path]::GetTempPath()
$name = 'lesson-' + [guid]::NewGuid().ToString('N') + '.tmp'
$path = [System.IO.Path]::Combine($root, $name)

$stream = $null
try {
    $stream = [System.IO.FileStream]::new(
        $path,
        [System.IO.FileMode]::CreateNew,
        [System.IO.FileAccess]::ReadWrite,
        [System.IO.FileShare]::None
    )

    $bytes = [System.Text.Encoding]::UTF8.GetBytes("hello`n")
    $stream.Write($bytes, 0, $bytes.Length)
}
finally {
    if ($null -ne $stream) { $stream.Dispose() }
    if ($null -ne $stream -and (Test-Path -LiteralPath $path)) {
        Remove-Item -LiteralPath $path -Force -ErrorAction Stop
    }
}
```

`FileMode.CreateNew` requires the name not to exist and **will not truncate an existing file**. GUIDs make collisions rare; **the primary guarantee rests on exclusive creation**, not on an attacker failing to guess a GUID. `FileShare.None` restricts concurrent opens under the OS/runtime sharing model while the stream stays open; it **is not an ACL or a distributed lock**.

This is a create/close/delete demo; in environments where attackers can alter paths inside the temp root, use a **private directory/secure handle-based cleanup** rather than checking `Test-Path` and deleting by name. For older .NET Framework hosts, verify constructor signatures and exact PowerShell compatibility.

## 34. PowerShell: `New-Item -ItemType Directory` Is Not a Universal Reservation

`New-Item -ItemType Directory` varies by provider/filesystem and `-Force`. Structural example inside a controlled private root:

```powershell
# $candidate = Join-Path $PrivateRoot ("job-" + [guid]::NewGuid().ToString('N'))
# New-Item -ItemType Directory -Path $candidate -ErrorAction Stop
```

Never call `New-Item -Force` or `[IO.Directory]::CreateDirectory()` and assume a run **exclusively claimed a directory name**. `CreateDirectory()` can return an already-existing directory.

If true reservation against active adversaries is required, verify filesystem API atomicity and handle collisions, ACLs, and symlinks. In many PowerShell workflows, creating a temp file via `FileMode.CreateNew` or an explicit exclusive-create API is clearer.

## 35. PowerShell `try/finally` Protects Cleanup, Does Not Replace Ownership

A typical workflow:

1. Obtain a **handle** to the created file; do not store only an unchecked path.
2. Put all data processing inside `try`.
3. Use `finally` to `Dispose` handles and delete files owned by this run.
4. With PowerShell cmdlets, choose `-LiteralPath` in case names contain wildcard characters.
5. Use `-ErrorAction Stop` when a non-terminating error should halt the workflow.
6. Distinguish main-operation exceptions from cleanup exceptions; avoid masking the original failure.
7. Accept that `finally` will not run on force-kill or OS crash.

```powershell
# Illustrative skeleton, not a built-in command:
# $stream = $null
# try { $stream = Open-ExclusiveTempFile; ... }
# finally {
#   if ($null -ne $stream) { $stream.Dispose() }
#   # Remove strictly $ownedPath per ownership policy
# }
```

While a child process holds a file open, deletion on Windows can fail due to file-sharing rules; on POSIX, unlink may remove the name while the handle remains alive. Design cleanup around **when the child finishes**, never deleting immediately after the parent hands off the path.

## 36. Windows ACLs and Temp Rights Differ From POSIX Mode Bits

On Windows, temp files sit inside directories governed by NTFS ACLs and potentially inherited permissions. `FileMode.CreateNew` prevents **collisions**, without automatically applying a custom ACL suitable for every data sensitivity level.

When storing sensitive data, assess:

- Read/write permissions of the running account and other accounts able to access the temp root.
- ACLs inherited from the parent directory.
- Volumes, user profiles, roaming/temp cleanup, and backup policies.
- Antivirus/indexing/telemetry or diagnostic tools in managed environments.
- Whether child processes/service accounts actually need read access.

Never apply `Everyone:FullControl` to "fix" temp-file errors. If a container or service runs as another user, grant minimal rights per policy and verify on the actual Windows/Linux runtime.

## 37. Python `tempfile` Is the Default Choice Over Hand-Rolled `/tmp` Paths

Python's standard `tempfile` library creates temporary resources more safely than manual name generation:

| API | Returns | Best suited for |
|---|---|---|
| `TemporaryFile()` | Temp file object; filesystem name not always exposed/usable | Processing needing no shared path |
| `NamedTemporaryFile()` | File object with `name` | Tools needing a named file (check reopening/Windows rules) |
| `TemporaryDirectory()` | Private directory path via context manager | Multiple child files/tools |
| `mkstemp()` | `(fd, path)` from atomic creation | Manual descriptor and cleanup control |
| `mkdtemp()` | Newly created directory path | Manual directory lifecycle management |
| `gettempdir()` | Root directory path | Selecting location only; **creates no file** |
| `mktemp()` | Candidate path only | **Never use** for sensitive data or atomic creation |

No API automatically provides encryption, backups, quotas, post-power-loss orphan cleanup, or custom child permissions. You must still manage **lifecycle/identity and temp root** per deployment.

## 38. Python: `TemporaryDirectory` for Multi-File Workflows

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="lesson-") as root:
    workspace = Path(root)
    data_file = workspace / "input.txt"
    data_file.write_text("temporary payload\n", encoding="utf-8")

    received = data_file.read_text(encoding="utf-8")
    assert received == "temporary payload\n"
    print("Input file created and read within private workspace")

# On context exit, Python attempts to clean up the directory and contents.
```

This is a self-contained demo touching no project files. `TemporaryDirectory` provides a private workspace and attempts cleanup when exiting the context. On Windows, a child still holding a handle can cause cleanup to fail depending on sharing rules; `TemporaryDirectory` also cannot run cleanup on an uncontrolled process kill.

**Never feed a workspace modifiable by untrusted users into a recursive deletion routine** and call it safe. If an untrusted process can create/reparse entries inside, establish a threat model for cleanup.

## 39. Python `mkstemp`: Descriptor Returned Immediately Upon Creation

If manual file-descriptor management is required:

```python
import os
import tempfile

fd, path = tempfile.mkstemp(prefix="lesson-", suffix=".txt")
try:
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        fd = -1  # fdopen now owns closing the descriptor
        handle.write("hello from mkstemp\n")
        handle.flush()

    with open(path, "r", encoding="utf-8") as handle:
        print(handle.read().strip())
finally:
    if fd >= 0:
        os.close(fd)
    os.unlink(path)
```

`mkstemp` returns **an fd and path of a freshly and atomically/exclusively created file**, avoiding overwriting an existing filename. Wrapping fd via `os.fdopen` allows writing without reopening by path first.

The example **reopens by path for reading**, acceptable for demos inside a controlled temp root; in adversarial environments, use a private directory and keep handles open, or use appropriate path-safe APIs. `os.unlink(path)` can error if the file vanished or is locked by a child on Windows; real implementations need explicit cleanup error policy preserving original errors.

## 40. Python `NamedTemporaryFile` and Windows Reopening Differences

`NamedTemporaryFile` returns a file object with a system-generated `name`:

```python
import tempfile

with tempfile.NamedTemporaryFile(
    mode="w+t",
    encoding="utf-8",
    prefix="lesson-",
) as handle:
    handle.write("temporary text\n")
    handle.flush()
    print("Temporary file has a name:", handle.name)
```

On Unix, an already-open file can generally be opened again by name if permissions allow; on Windows, reopening or deleting a file while a handle remains open can be blocked by **file-sharing/delete-sharing rules**. Python versions also differ in options such as `delete_on_close` in newer releases.

If a child accepts only a pathname, design open/close/reopen ordering for the target OS; never assume `NamedTemporaryFile` can automatically be reopened by every Windows executable. When the file must outlive the write handle during a child invocation, manage deletion timing and ownership explicitly.

## 41. Python `tempfile.mktemp` Returns Only a Name and Should Not Be Used

`tempfile.mktemp()` is a textbook example of check/generate-name **without reserving the object**. Between the API returning a path and the caller creating the real file, another actor can place a file or symlink there.

```python
# UNSAFE PATTERN — DO NOT RUN:
# import tempfile
# path = tempfile.mktemp()
# with open(path, "w") as f:
#     f.write("secret")
```

Replace with `tempfile.mkstemp`, `NamedTemporaryFile`, `TemporaryDirectory`, or `TemporaryFile`, depending on whether a path or handle is required. **Never cite the length of random characters in `mktemp` as making it safe.**

## 42. Python: `TemporaryFile` and `SpooledTemporaryFile` When No Path Is Needed

For short data, not every workflow needs a **filename on the filesystem**. You can use:

```python
from tempfile import SpooledTemporaryFile

with SpooledTemporaryFile(max_size=1024, mode="w+t", encoding="utf-8") as stream:
    stream.write("short intermediate result\n")
    stream.seek(0)
    print(stream.read().strip())
```

`SpooledTemporaryFile` keeps data in memory until exceeding a threshold or needing a file descriptor, at which point contents may spill to disk. It does not guarantee "sensitive bytes never touch disk," since runtime, swap, and crash dumps depend on the environment.

`TemporaryFile` also lets you work through a file object without a user-facing filename in many cases. When no pathname is needed, **eliminating name-based reopen/close steps** reduces the race surface.

## 43. Java `Files.createTempFile` and `Files.createTempDirectory`

Java NIO provides APIs to create real temp files/directories:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class TempExample {
    public static void main(String[] args) throws Exception {
        Path temp = Files.createTempFile("lesson-", ".txt");
        try {
            Files.writeString(temp, "hello\n", StandardCharsets.UTF_8);
            System.out.println(Files.readString(temp, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(temp);
        }
    }
}
```

`Files.writeString`/`Files.readString` are modern APIs (Java 11+); for Java 8, use `Files.write`/`Files.readAllBytes` or compatible streams. `Files.createTempFile` typically delegates to the filesystem provider's creation API and supports custom directories/attributes, without replacing temp-root/ACL policy.

`finally` attempts to delete the created file; if the temp root allows other actors to swap entries, base safety on proper ownership/handles. `deleteOnExit()` is no substitute for an auditable cleanup policy because it never runs after kills/crashes and accumulates registrations until process exit.

## 44. Go `os.CreateTemp` and `os.MkdirTemp`

In modern Go, use:

```go
package main

import (
    "fmt"
    "os"
)

func main() {
    f, err := os.CreateTemp("", "lesson-*.txt")
    if err != nil { panic(err) }
    path := f.Name()
    defer os.Remove(path)
    defer f.Close()

    if _, err := f.WriteString("hello\n"); err != nil {
        panic(err)
    }
    fmt.Println("Temporary file created:", path)
}
```

`os.CreateTemp` creates a real file per contract with a random name and OS-appropriate mode; `os.MkdirTemp` does the same for a private directory. Passing `""` in `CreateTemp("", ...)` requests the runtime's default temp root.

**Note LIFO `defer` order:** in the example, `f.Close()` is deferred after `os.Remove`, so it executes **before** `os.Remove`; this matters on Windows where an open file may fail deletion. Production code should check both close and remove errors rather than ignoring statuses in bare `defer` calls as in this minimal snippet.

Older Go codebases may still contain `ioutil.TempFile`/`ioutil.TempDir`; prefer APIs matching your supported Go runtime/version.

## 45. Node.js `fs.mkdtemp` to Create a Private Directory

Node.js provides `fs.mkdtemp`/`fs.promises.mkdtemp`:

```javascript
const fs = require("node:fs/promises");
const os = require("node:os");
const path = require("node:path");

async function main() {
  const root = await fs.mkdtemp(path.join(os.tmpdir(), "lesson-"));
  try {
    const file = path.join(root, "input.txt");
    await fs.writeFile(file, "temporary text\n", { encoding: "utf8" });
    console.log((await fs.readFile(file, "utf8")).trim());
  } finally {
    await fs.rm(root, { recursive: true, force: true });
  }
}

main().catch(err => {
  console.error(err.message);
  process.exitCode = 1;
});
```

This creates and deletes **strictly the private directory returned by `mkdtemp`**, never the temp root. `fs.rm(...recursive...)` requires **strict control over the path and who can modify entries inside**; never pass arbitrary user input as `root`.

If you only need a single file, Node's `fs.open(path, 'wx')` uses exclusive creation flags and fails if the file already exists. You still need high-entropy candidates plus root permission, ownership, handle, and cleanup management.

## 46. Rust: The `tempfile` Crate Is a Dependency, Not Part of `std`

In Rust, `std::env::temp_dir()` returns a directory path without creating a temp file. The popular `tempfile` crate offers abstractions for creating temp files/directories more safely than rolling your own names:

```rust
// Add tempfile dependency in Cargo.toml for your project.
// use tempfile::tempdir;
//
// fn main() -> std::io::Result<()> {
//     let dir = tempdir()?;
//     let file = dir.path().join("input.txt");
//     std::fs::write(&file, b"temporary bytes")?;
//     println!("bytes={}", std::fs::read(&file)?.len());
//     // TempDir attempts cleanup on drop.
//     Ok(())
// }
```

Do not claim the crate is in the standard library; pin and verify its version/API in your project. Destructors/`Drop` also never run after `SIGKILL`/power loss, and cleanup can fail due to file handles, ACLs, or other actors.

If you use `std::fs::OpenOptions` directly on a caller-selected path, `.create_new(true)` enforces create-if-absent per filesystem contract, but **does not generate names itself**.

## 47. Multi-Job Collisions: Avoid Unintended Shared Temp Workspaces

Multiple jobs sharing a common temp root is normal when **each job exclusively creates its own fresh workspace**. Trouble starts when both write to `/tmp/job/input.json` or when a `WORK_DIR` variable points to the same directory.

| Design | Behavior under parallel runs |
|---|---|
| One fixed path for every job | Collisions, potential overwrites or data mixing |
| PID/timestamp name created via `>` | Lower collision odds, still vulnerable to races |
| `mktemp -d` per job | Reduces collisions, creates isolated workspace per OS contract |
| `TemporaryDirectory()` per task | Context-managed lifecycle and ownership tracking |
| `FileMode.CreateNew` on unpredictable candidate | Fails instead of overwriting if name exists |
| Independent lock via `flock`/lock API | Coordinates critical sections; does not make temp filenames safe on its own |

If one job spawns multiple workers, a **per-job workspace** can still suffer filename collisions among workers. Structure hierarchies as `job → worker → file` or use exclusive per-worker file creation. Never share a hardcoded `output.tmp` across threads/processes without an explicit synchronization contract.

## 48. Atomic Creation and Atomic Publication Are Two Distinct Phases

**Atomic creation:** when creating a temp file, the OS refuses to silently hijack an existing name.

**Atomic publication:** once complete output is ready, the application promotes the file to the destination name in an operation where readers never see half-written contents, when filesystem/API semantics support it.

```text
Create private staging file securely
  → write bytes
  → close/flush
  → validate schema/checksum
  → publish or replace final destination under policy
  → report success only after required checks
```

On many local filesystems, `rename`/`os.replace` within **the same filesystem** provides atomic name visibility under OS conditions. However:

- Renaming **across two filesystems/volumes** is not necessarily atomic.
- Atomic visibility **does not mean data is fsync'd/durable** against power loss.
- `replace` can **overwrite** the destination file; an explicit authorization policy is required.
- Network/cloud storage has different semantics; use that storage system's native APIs.
- Symlinks/permissions/parent owner of the output target still require protection.

Never write straight to `report.final` from the start if downstream consumers might read a half-written file.

## 49. Stage on the Same Output Filesystem When Atomic Rename Is Needed

Conceptual example:

```text
Output directory: /srv/reports
Stage directory:  /srv/reports/.staging-unique-ID
Stage file:       /srv/reports/.staging-unique-ID/report.json
Target file:      /srv/reports/report.json
```

Staging on the same output volume enables atomic rename under the target API, yet `/srv/reports` must have controlled ownership/permissions. **Never use a shared writable directory** and assume staging files are safe just because their names start with a dot.

Procedure:

1. Exclusively create the staging directory/file inside a trusted root.
2. Write the file and validate schema/checksum/size.
3. Enforce collision policy: fail-if-exists, versioned filename, or authorized replacement.
4. Publish using an API matching the chosen semantics.
5. If persistence is required, fsync file data and directory metadata per OS/protocol rules.
6. Clean up staging leftovers owned by this job.

**Avoid testing `mv`/`Move-Item` against production targets in a lab**; overwriting and creating target entries require authorization and rollback plans.

## 50. Temporary Files Are Not Default Inter-Process Locks

Creating `/tmp/myjob.lock` with `touch` does not prove you hold a lock; that file may remain from an old job, be modified, or have been placed by another actor.

If real locking is required:

- On Unix, `flock` on a stable descriptor is one option where supported by the filesystem.
- Atomic `mkdir` with a lock name can follow a custom protocol, but requires handling stale directories/crashes.
- Windows provides file locking/`FileShare.None`/named mutexes, each with defined scope and semantics.
- Distributed jobs typically need transactional databases, lease/lock services, or orchestration primitives.

**Never delete a lock file held by another active process** just to "unstick a job." PIDs inside lock metadata can be reused, and hostnames/namespaces can differ. Since this lesson focuses on temp files, this merely marks the boundary; real locking needs dedicated ownership and recovery design.

## 51. Sensitive Temporary Files: Deleting the File Does Not Prove Every Copy Is Gone

When data includes tokens, private keys, PII, or unfiltered sensitive contents, evaluate:

1. Directory and file ACLs/POSIX permissions.
2. Which identity runs the process and which children can read the file.
3. Whether data enters logging/tracing/crash dumps/backups/snapshots.
4. Whether page cache, filesystem journals, swap, or storage snapshots retain bytes.
5. Whether encryption-at-rest and volume/service key management are needed.
6. Whether you can **avoid creating a file** by streaming over stdin/pipes/memory APIs.
7. That after unlinking the name, underlying storage blocks may retain data for some time.

`rm`/`unlink`/`Remove-Item` mainly remove a **directory entry**; they do not guarantee secure erasure on SSDs, copy-on-write storage, network storage, or snapshotted filesystems. Never promise "irrecoverably erased" from a bare `rm`.

## 52. Containers, WSL, and CI: Temp Roots Are Scoped by Namespace, Not Laptop

A Linux container may have its own `/tmp` in a writable layer; a CI runner wipes temp workspaces at job end; a WSL distro spans native Linux filesystems and Windows-mounted drives with differing permission models.

| Environment | What to verify |
|---|---|
| Bash on Linux | `TMPDIR`, POSIX permissions, sticky bit, `mktemp` implementation |
| Bash in WSL | Linux filesystem vs DrvFs/Windows ACLs, mount root, and interop |
| Git Bash/MSYS2 | Win32 path conversion, runtime temp root, NTFS ACLs |
| Windows PowerShell | `GetTempPath`, TEMP/TMP, user profile, directory ACLs |
| Docker/Kubernetes | Container user, writable `/tmp`, emptyDir/tmpfs/volume lifecycle |
| CI runners | Runner-permitted directories, cleanup, and artifact-upload policy |
| Services/cron | Non-interactive account, different cwd/env from developer terminals |
| Network/SMB/NFS | Atomicity/rename/permissions/visibility per server/protocol |

**Never assume `/tmp/report.txt` refers to the same place across host, container, WSL, and SSH remote.** Identify the exact process and namespace performing I/O.

## 53. Crash Recovery: Orphan Temp Files Need a Dedicated Policy

A job killed mid-write can leave behind `stage-abc123` or an old private directory. Avoid "quick cleanup" like:

```bash
# DANGEROUS — DO NOT RUN:
# rm -rf /tmp/job.*
```

That pattern can wipe a **currently running** job's workspace, someone else's files, or traverse unverified paths.

An orphan-cleanup policy should:

- Restrict scope to an **application-managed temp root** with trusted owner/ACLs.
- Record safe metadata such as job ID, creation time, and execution state without secrets.
- Enforce a retention/grace period so live jobs are not deleted.
- Verify ownership and paths before removal; guard against symlinks/path traversal.
- Include logging, quotas, and appropriate rollback/monitoring.
- Never treat a bare PID as proof a job died (PID reuse/different namespaces).
- Keep orphan cleanup as a separate operational task with authorized, verified permissions.

In demos/labs, rely on context managers/`finally` for immediate cleanup; production also requires a system-owner-approved **reaper policy**.

## 54. Enforce Limits on Size, File Count, and Lifetime

Even safely created temp files can cause **resource exhaustion** if a job spawns unbounded files or writes unlimited data:

- Set per-job or temp-root quotas/size caps.
- Cap file counts and open file descriptors.
- Enforce timeouts on file-producing processes and child tools.
- Track bytes written and remaining free space.
- For small payloads, consider memory/temp streams or backpressured pipes.
- Distinguish `ENOSPC`/disk-full errors from permission, collision, and format errors.
- Choose temp roots based on speed and lifecycle, not mere habit.

A script that uses `mktemp` yet ignores disk quotas, cleanup failures, and child process leaks **is not yet a complete safe workflow**.

## 55. Practice A — Python Creating and Self-Cleaning a Private Workspace

Run with Python 3; no admin rights needed:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="security-lab-") as root:
    work = Path(root)
    candidate = work / "Data with spaces.txt"
    candidate.write_text("a temporary line\n", encoding="utf-8")

    assert candidate.is_file()
    assert candidate.read_text(encoding="utf-8") == "a temporary line\n"
    print("created and validated inside private workspace")

print("context exited; Python attempted cleanup")
```

**Question:** why can the child file use a fixed name while avoiding collisions **across runs**? Because each run receives a fresh private directory created by the API. If multiple workers share **the same** directory, could this fixed name collide again? Yes.

Observation: `TemporaryDirectory` cleans up via its context manager, yet does not run if the process is abruptly killed; do not treat the final print line as a guarantee of secure erasure.

## 56. Practice B — Python `mkstemp` Creating Multiple Exclusive Names

```python
import os
import tempfile

with tempfile.TemporaryDirectory(prefix="collision-lab-") as root:
    created = []
    for index in range(12):
        fd, name = tempfile.mkstemp(
            dir=root, prefix="item-", suffix=".txt"
        )
        try:
            os.write(fd, f"item {index}\n".encode("utf-8"))
        finally:
            os.close(fd)
        created.append(name)

    assert len(created) == len(set(created))
    print("unique names:", len(created))
    # TemporaryDirectory cleanup removes files inside this workspace.
```

Expected output: `unique names: 12`. This exercise does not rely on random collisions to test atomicity; it simply demonstrates that the API creates new files with **real, distinct names**.

If `mkstemp` hits disk-full or permission-denied errors, that is an I/O failure—not a signal to "just pick more names." Never catch all `OSError`s and retry infinitely.

## 57. Practice C — Bash Creating a Private Directory Whose Name Contains Spaces

On Bash with a template-supporting `mktemp`:

```bash
(
  set -e
  umask 077
  workdir="$(mktemp -d "${TMPDIR:-/tmp}/My Lab.XXXXXXXX")"
  trap 'rmdir -- "$workdir"' EXIT

  printf 'Workspace safely quoted: <%s>\n' "$workdir"
  [[ -d "$workdir" ]]
)
```

This creates only an empty directory and `rmdir`s that exact directory. The `trap` lives inside a subshell so it does not alter the parent terminal's traps, and spaces in `My Lab...` are preserved by quoting.

**Question:** if `"$workdir"` were replaced with unquoted `$workdir`, where could Bash split the string at spaces? Why must a filename returned by an exclusive `mktemp` still be quoted when passed to `rm`?

If `TMPDIR` is not writable, the exercise fails with a non-zero status; do not broaden temp-root permissions.

## 58. Practice D — PowerShell Creating and Removing a File via API

When running PowerShell in an environment allowed to create temp files:

```powershell
$tempFile = [System.IO.Path]::GetTempFileName()
try {
    Write-Output "Created: $tempFile"
    Write-Output "Exists: $(Test-Path -LiteralPath $tempFile -PathType Leaf)"
}
finally {
    Remove-Item -LiteralPath $tempFile -Force -ErrorAction Stop
}
```

`GetTempFileName` has already created the file when it returns the path; `Test-Path` is solely for **observation**, not reserving the name. `finally` removes the exact path returned by the API.

In a shared temp root where others can swap names or the process runs with elevated privileges, this demo alone cannot defeat malicious races: use a private root, stream handles, and ownership-safe cleanup.

## 59. Practice E — Classifying Three Pseudocode Snippets

Given three snippets:

```text
A. name = random_string()
   if not exists(name): open(name, WRITE_TRUNCATE)

B. fd, name = create_file_exclusive(random_template)
   write_using_fd(fd)

C. private_dir = create_directory_exclusive(random_template)
   write(private_dir / "input.txt")
```

Evaluation:

1. Does A avoid TOCTOU? **No**: a race window exists between `exists` and `open`.
2. Does B guarantee the name was unclaimed at creation time? **Per the OS/filesystem exclusive-create contract, yes**; permissions and ownership still apply.
3. Can C still collide on the child file? **Yes**, if multiple tasks share one private directory and the same `input.txt` name.
4. Does C automatically guarantee cleanup after power loss? **No**.
5. Does B automatically guarantee data was durably published? **No**; temp creation and publication are two separate phases.

This exercise analyzes algorithms only and creates no files.

## 60. Practice F — Checking `umask` Effect Inside a Subshell

On a Unix shell supporting `umask`:

```bash
printf 'Parent umask: '
umask

(
  umask 077
  printf 'Scoped umask: '
  umask
)

printf 'Parent umask again: '
umask
```

This is a **read/subshell-attribute exercise only**, creating or changing no filesystem permissions. The parent value before and after stays unchanged despite changing `umask` in the child process.

Try explaining why `umask 077` is insufficient to protect an **already-existing** file opened via `>`: `umask` affects modes at new-file creation, not truncating an existing file or following a pre-planted symlink.

## 61. Practice G — Python `"x"` Mode Rejecting an Existing Name

In Python, mode `"x"` requests **exclusive creation** per the filesystem API:

```python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory(prefix="exclusive-lab-") as root:
    path = Path(root) / "already-exists.txt"

    with path.open("x", encoding="utf-8") as handle:
        handle.write("first version\n")

    try:
        with path.open("x", encoding="utf-8") as handle:
            handle.write("should never overwrite\n")
    except FileExistsError:
        print("PASS: refused to overwrite an existing file")

    assert path.read_text(encoding="utf-8") == "first version\n"
```

The same filename is intentionally attempted a second time **inside a private directory freshly created by the exercise**; the program verifies original contents remain intact.

This marks the critical difference between `open(path, "x")` and `open(path, "w")`. Where a filesystem lacks expected atomicity guarantees or untrusted actors can alter directory entries, stricter security policies are still required.

## 62. Practice H — Comparing a Temp File With an In-Memory Buffer

```python
from io import BytesIO

with BytesIO() as stream:
    stream.write(b"\x00\xff\n")
    stream.seek(0)
    assert stream.read() == b"\x00\xff\n"

print("No named temporary file was created by this example.")
```

For small payloads not needing a pathname for a child, an in-memory buffer avoids writing a temp file to disk. Process memory still carries its own threat model: swapping, core dumps, memory introspection, or error logging.

Question: if a CLI strictly requires `--input-file PATH`, can you pass `BytesIO` directly instead of a path? **No** unless the tool supports stdin/handles; pick the right input protocol.

## 63. Practice I — Mid-Run Kill Scenario

Given a job timeline:

```text
T1: private temp dir created securely
T2: job writes intermediate report
T3: operating system terminates process abruptly
T4: cleanup handler never runs
T5: next job starts
```

Answer:

1. Should the next job run `rm -rf /tmp/job.*`? **No**.
2. Should a PID file be trusted to declare every temp dir with an old PID stale? **No**, due to PID reuse and namespaces.
3. Who owns cleaning up orphans? **A managed policy defining owner/temp root/retention**, executed under appropriate privileges.
4. If the intermediate file held secrets, is calling `rm` sufficient proof of secure erasure? **No**.
5. What ensures the next run does not misread old files? Each run allocates a **separate workspace**, inputs/outputs verify freshness, and no fixed-filename fallback exists.

This is a simulation exercise creating or deleting no files.

## 64. Practice J — Staging and Publishing Have Distinct Contracts

A tool produces a JSON report through these steps:

```text
1) create private staging file
2) write JSON bytes
3) close/flush file
4) validate JSON schema and record count
5) publish to persistent output path with approved collision policy
6) clean temporary staging namespace
7) report success
```

Answer:

- Why not publish at step 2? **Downstream consumers could read an incomplete file**.
- Which step needs atomic temp-name creation? **Step 1**.
- Which step needs atomic rename/replace when policy permits? **Step 5**.
- If output sits on different storage than staging, can you assume atomic rename? **No**.
- If publish succeeds yet staging cleanup fails, what status should be reported? Follow **explicit policy**: record publish succeeded, raise a cleanup warning, and potentially mark the job partially cleaned; never blindly delete committed output to "roll back."
- If a job retries after a timeout, what prevents duplicate publishing? **Idempotency/generation IDs and an explicit collision policy**.

This exercise analyzes the event sequence only without overwriting real files.

## 65. Diagnostic Matrix for Temp-File Creation and Cleanup Failures

| Symptom | Common cause | Check/remediation |
|---|---|---|
| Two jobs overwrite `/tmp/report.txt` | Same fixed filename | Separate workspace/file per run |
| Temp filenames collide despite PID | PID reuse, counter reset | Atomic creation + entropy |
| Temp filenames collide on timestamp | Simultaneous creation/low resolution | API-generated names and exclusive create |
| `exists()` is false yet `open()` sees a file | TOCTOU between check/open | `CreateNew`/`mkstemp` |
| Temp path points to another file | Swapped symlink/reparse point | Private root, safe open APIs |
| Opening temp file truncates old data | `>` or `"w"` on existing name | Exclusive creation |
| `mktemp -u` returns name, then file is hijacked | Generated path only, created no file | Use `mktemp` without `-u` |
| `GetRandomFileName` treated as creating file | API returns candidate string only | `FileMode.CreateNew` |
| `mkdir -p` succeeds when directory already exists | Not an exclusive reservation | Atomic create with explicit contract |
| `Directory.CreateDirectory` succeeds on old name | API may reuse existing directory | Never use as an exclusive lock |
| `mktemp` missing on container image | Utility not installed/supported | Pin dependency or use runtime API |
| `mktemp -t` behaves differently on BSD/GNU | Option/template semantics differ | Test target utility implementation |
| `mktemp` errors, script continues anyway | Ignored exit status / empty variable | Fail fast, never clean empty paths |
| Cannot write to `TMPDIR` | Invalid identity/ACL/mount | Inspect temp root under process identity |
| Temp root is not absolute | Launcher supplied bad env var | Validate and enforce policy |
| File readable by other users | Improper mode/umask/ACLs | `0600`/private `0700` or ACLs |
| Only works after `chmod 777` | Broken permission policy | Fix actual identity/root; never open wide |
| Temp file leaks sensitive data in logs | Unchecked path/content/xtrace logging | Redact and adjust logging |
| Temp directory already holds stale files | Reused old workspace/wrong root | Create fresh directory; never overwrite |
| Bash cleanup errors despite task success | `rmdir` non-empty or permission denied | Record cleanup error per policy |
| Bash task fails yet script exits 0 | `echo`/`rm` overwrote exit status | Capture main exit code |
| `if ! command` gives status 0 in error branch | `!` negates exit status | Use `if command; then ... else rc=$?` |
| Trap does not run after kill | SIGKILL/power loss | Orphan cleanup/retention |
| Trap vanishes when script is sourced | Mutated caller shell state | Run standalone script or scope cleanly |
| `rm -rf "$TMPDIR"` wipes beyond scope | Confused temp root with job workspace | Clean strictly job-owned paths |
| Crashed jobs leave leftover temp files | Missing reaper/TTL | Audited cleanup task with clear owner |
| Reaper deletes active job files | Relied on broad globs/old PIDs | Track leases/age/ownership |
| Unlinked file still consumes disk space | Open POSIX handle remains | Close handles/children first |
| Windows cannot delete temp file | Sharing/open handle blocks delete | Dispose, await child, check ACLs |
| Python `NamedTemporaryFile` reopen fails | Windows sharing/delete semantics | Choose appropriate lifecycle/open mode |
| Python `tempfile.mktemp` hits race | Non-atomic creation | Use `mkstemp`/`NamedTemporaryFile` |
| Python tempdir cleanup fails | Locked file or permissions | Manage handles, surface errors |
| Node `fs.rm` deletes too broadly | Mutated/unchecked path | Pass strictly path returned by `mkdtemp` |
| Go `defer os.Remove` runs before close | Wrong `defer` order | LIFO: defer close after remove |
| Java temp file persists after crash | `finally`/`deleteOnExit` skipped | Orphan cleanup policy |
| Unfinished staging file read as output | Wrote directly to final path | Validate, then atomically publish |
| `rename` fails across volumes | Cross-filesystem rename | Stage on same volume or use transfer workflow |
| Published file lost after power failure | Atomic visibility is not durability | fsync file+directory per contract |
| Old output overwritten unexpectedly | Unauthorized replacement | Fail-if-exists/versioning policy |
| CI suddenly runs out of disk space | Missing quotas/cleanup | Size limits, metrics, alerts |
| Container reboot loses temp file | Ephemeral writable layer | Use persistent artifact store when needed |
| WSL temp modes differ from native Linux | DrvFs/NTFS ACL differences | Check actual filesystem/permissions |
| NFS temp operations differ from local | Network filesystem semantics | Verify atomicity/server policy |
| Filename with spaces breaks cleanup | Unquoted Bash path | Quote paths and use literal APIs |
| Filename starting with `-` parsed as option | Argument parsing ambiguity | Use `--` where supported |
| PowerShell path with `[`/`]` treated as wildcard | Used `-Path` instead of `-LiteralPath` | Use `-LiteralPath` |
| "Deleted" file still present in snapshots | Removing entry does not securely erase | Encryption/retention policy |
| Child reports success with wrong artifact | Missing output validation | Schema/freshness/checksum checks |
| Secret exposed via argv/process metadata | Passed secret as CLI argument | Secret store/stdin/controlled handle |

When diagnosing, ask in order: **who picks the name**, **who creates the object**, **is creation exclusive**, **who can modify the directory**, **who owns handles and files**, and **what are cleanup/publication contracts**. Never fix a permission error by turning the entire temp root world-writable without control.

## 66. Security Checklist Before Using Temporary Files in Automation

1. **Determine whether temp data is sensitive** and define retention policy.
2. **Identify target OS/runtime**: POSIX, Windows, WSL, container, CI, or remote.
3. **Establish real process identity**; never trust `USER`/`HOME` env vars over actual identity.
4. **Select temp root per policy**, never hardcoding an arbitrary production directory.
5. **Verify temp root exists and resides in the right namespace**.
6. **Inspect root/parent ACLs, owner, and write permissions**.
7. **Never grant `0777`/Everyone FullControl just to bypass errors**.
8. **Never use fixed names** inside shared world-writable directories across runs.
9. **Never treat PIDs, timestamps, or counters as exclusivity guarantees**.
10. **Never check `exists` and then call `open("w")`** as collision prevention.
11. **Never use `mktemp -u`/`tempfile.mktemp` to reserve names**.
12. **Never treat `GetRandomFileName` as having created a file**.
13. **Prefer OS/library atomic exclusive-creation APIs**.
14. **In Bash, use `mktemp` or `mktemp -d` per target implementation**.
15. **In Python, use the right `tempfile` API and handle lifecycle**.
16. **In PowerShell, distinguish `GetTempPath` from `GetTempFileName`**.
17. **In .NET, use `FileMode.CreateNew` to prevent overwrites**.
18. **In Go/Node/Java/Rust, pick supported temp/exclusive APIs**.
19. **Create a fresh workspace per run**, never reusing names from prior jobs.
20. **If multiple workers share one job, isolate workspaces per worker**.
21. **Keep the created file descriptor/stream open** when the workflow permits.
22. **If a child accepts only filenames, protect the close-to-reopen gap** with a private root.
23. **Confirm file/directory ownership** before registering cleanup.
24. **Preserve quoting in Bash** and use `-LiteralPath` in PowerShell where needed.
25. **For filenames starting with a hyphen, pass `--` if the tool supports it**.
26. **Set `umask`/file modes or ACLs matching data sensitivity**.
27. **Never run `chmod` on a predictable path to "fix" security**.
28. **Never treat symlink string normalization as TOCTOU-safe**.
29. **Never use a shared temp filename as a lock** without a locking protocol.
30. **Register cleanup immediately after creation succeeds**.
31. **Preserve the main operation's exit code** before running cleanup.
32. **Report cleanup failures separately where possible**, without hiding main failures.
33. **Never delete the entire `TMPDIR`/`TEMP`** or system-managed directories.
34. **Avoid `rm -rf` on user-supplied or unverified paths**.
35. **Wait for children to finish using files** before removing them per OS rules.
36. **Close/Dispose handles**, especially on Windows.
37. **Accept that cleanup cannot run after SIGKILL/power loss**.
38. **Design authorized orphan cleanup/TTL** for crashed jobs.
39. **Never clean orphans using blind PIDs/globs**.
40. **Enforce file-count/byte quotas and timeouts** to prevent storage exhaustion.
41. **Separate temporary staging from published outputs**.
42. **Validate files before publishing**: schema/checksum/freshness.
43. **Define overwrite/replace/idempotency policy** for the final path.
44. **Stage on the same volume when atomic rename is needed** per OS contract.
45. **Never confuse atomic rename with fsync/durability**.
46. **Never keep the sole copy of an artifact in temp/container writable layers**.
47. **Do not log secret contents or full temp paths unnecessarily**.
48. **Never promise unlink securely erases bytes**.
49. **Test concurrency, permissions, paths with spaces, and cleanup failures**.
50. **Monitor outputs and orphan growth post-deployment**; roll back if policy fails.

## 67. Self-Check Questions and Suggested Answers

1. Why is reusing `/tmp/report.txt` across every job risky?
2. Does putting a PID in the filename guarantee no duplicates after a restart?
3. Do timestamps prevent every collision under parallel execution?
4. Why is a random filename insufficient to prevent name hijacking?
5. What is TOCTOU in temporary file creation?
6. What class of issue do `O_EXCL`/`FileMode.CreateNew` solve?
7. Does `exists(path) == false` "reserve" the path?
8. Does "exclusively created" mean "no one else can read the file"?
9. Why do parent-directory permissions matter?
10. How can a symlink attack affect opening a temp file with `>`?
11. Are hard links and symlinks identical mechanisms?
12. Does the sticky bit on shared `/tmp` replace temporary-filename security?
13. How does `mktemp` fundamentally differ from `mktemp -u`?
14. When is `mktemp -d` better than multiple fixed temp names?
15. Can `mktemp` be assumed universally available as a POSIX utility?
16. Why should a script immediately check `mktemp`'s exit code?
17. What effect does `umask 077` usually have on newly created files?
18. Why cannot `umask` save an existing file opened in truncate mode?
19. Can a private workspace directory hold a child file named `input.txt`?
20. If 10 workers share one job's workspace, can `input.txt` still collide?
21. Does `trap EXIT` run on `SIGKILL`?
22. Why capture the original exit code prior to cleanup?
23. Why is `rm -rf "$TMPDIR"` dangerous behavior?
24. How does `rmdir` differ from `rm -rf` in deletion scope?
25. If a temp file is still open in a child, what error can Windows raise on deletion?
26. On POSIX, does unlinking a filename immediately free all disk space?
27. Does `[IO.Path]::GetTempPath()` create a new file?
28. How do `GetTempFileName()` and `GetRandomFileName()` differ?
29. Does `New-TemporaryFile` still require checking PowerShell version and temp ACLs?
30. How does `FileMode.CreateNew` differ from `FileMode.Create`?
31. Is `FileShare.None` an ACL control or a distributed lock?
32. Does `[IO.Directory]::CreateDirectory()` prove exclusive directory name reservation?
33. Why should PowerShell cleanup use `-LiteralPath` when filenames contain `[`?
34. What lifecycle does Python's `TemporaryDirectory()` manage?
35. What does Python's `mkstemp()` return?
36. Should Python's `tempfile.mktemp()` be used to create secret files?
37. How can Python `NamedTemporaryFile` differ between Unix and Windows?
38. Does Python `SpooledTemporaryFile` promise data never hits disk?
39. Does Java `Files.createTempFile` replace backup/ACL policies?
40. Do Go `os.CreateTemp`/`os.MkdirTemp` clean up automatically after crashes?
41. In what order do `defer` statements execute in Go, and how does that affect close/remove?
42. Does Node's `fs.mkdtemp` create an actual directory or only return a name?
43. Is Rust's `tempfile` crate part of the standard library?
44. Does a private temp dir make final outputs persist across container restarts?
45. How do atomic temp creation and atomic publication differ?
46. Can `rename` across two filesystems always be assumed atomic?
47. Does atomic visibility equate to durability after power failure?
48. Why does unlinking a file containing secrets not guarantee secure erasure?
49. How do you clean up orphan files from killed jobs without deleting live jobs?
50. Outline the safe workflow from selecting a temp root to publishing and cleanup.

**Brief answer key:**

1–5. Shared names easily collide or get hijacked; PIDs and timestamps can repeat; random strings reserve nothing; TOCTOU is the gap between check and open.
6–10. Exclusive create prevents overwriting existing names; `exists` makes no reservation; ACLs/ownership are separate; the parent directory controls entry modification; symlinks can redirect write targets.
11–15. Hard links and symlinks are different mechanisms; sticky bit does not replace exclusive creation; `mktemp` creates the object while `-u` prints only a name; `-d` isolates a private workspace; `mktemp` is not guaranteed in all minimal POSIX setups.
16–20. Creation failure must stop execution; `umask 077` usually yields 0600/0700 under matching creation modes; it does not stop truncating existing files; fixed child filenames work in private per-run workspaces; multiple workers in one workspace can still collide.
21–25. `SIGKILL` skips traps; capture the main failure code; the temp root is not job-owned; `rmdir` removes only empty directories; Windows sharing rules can block deletion.
26–30. Open handles keep data allocated; `GetTempPath` picks a directory only; `GetTempFileName` creates a file while `GetRandomFileName` returns only a candidate; check cmdlets/ACLs/versions; `CreateNew` fails if present whereas `Create` can overwrite.
31–35. `FileShare.None` is neither an ACL nor a distributed lock; `CreateDirectory` can reuse existing directories; `-LiteralPath` prevents wildcard expansion; `TemporaryDirectory` cleans up via context; `mkstemp` returns the descriptor and created path.
36–40. Avoid `tempfile.mktemp`; `NamedTemporaryFile` reopening/deletion varies by OS; `SpooledTemporaryFile` can spill to disk; Java temp APIs do not replace ACLs/backups; Go temp APIs do not clean up after power loss.
41–45. `defer` runs LIFO so close can run before remove; Node `mkdtemp` creates a real directory; Rust `tempfile` is an external crate; temp storage is not automatically durable; exclusive creation differs from destination commit/publication.
46–50. Cross-filesystem renames are not guaranteed atomic; atomic visibility differs from fsync/durability; unlinking does not securely erase snapshots/SSDs; orphan cleanup needs verified owner/root/TTL/lease checks; workflow: pick/validate root → create exclusively → use handle/private workspace → verify status and output → publish per contract → clean within scope and monitor orphans.

## 68. Conclusion

**Creating temporary files safely is not a problem of picking a random-looking name.** It requires an **exclusive/atomic creation operation per the filesystem contract**, an appropriately permissioned directory and identity, and explicit ownership/lifecycle rules. Checking "does not exist" and then opening for write does not defeat collisions or TOCTOU; PIDs, timestamps, or `mktemp -u` cannot replace real creation APIs.

In Bash, prefer `mktemp`/`mktemp -d`, quote paths, check exit statuses, and use `umask` and `trap EXIT` to clean up only your own workspace along catchable exit paths. In PowerShell/.NET, distinguish `GetTempPath`, `GetTempFileName`, `GetRandomFileName`, and `FileMode.CreateNew`; use `try/finally` with `Dispose` and proper ACLs. In Python, Go, Java, Node.js, or Rust, rely on standard temp-file/directory APIs, hold open handles where appropriate, and verify Windows reopening behavior.

**A safely created temporary file is not yet durable output.** For critical job data, separate staging from publication, validate schemas/checksums/exit codes, enforce collision/idempotency policies, and account for crash recovery, container lifecycles, filesystem durability, and the limits of erasing sensitive data.

That is how you apply **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT** fundamentals—shells, paths, quoting, streams, process lifecycles, and exit codes—to build automation that **avoids collisions, prevents unintended overwrites, never deletes the wrong assets, and remains straightforward to verify** across platforms.
