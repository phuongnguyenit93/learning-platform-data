# TOCTOU Races and Operating on Untrusted Resources

A program often needs to check a resource before using it: verifying that a file exists, the user has write permission, a path lies within an allowed directory, a process is still alive, a record remains in a valid state, or a network address belongs to a trusted list. Danger arises when the checked state can change before the program actually uses the resource.

This bug is called **TOCTOU (Time Of Check To Time Of Use)**: the state or identity of a resource at check time differs from the state or resource at use time. An attacker can replace a file with a symbolic link, swap a directory entry, alter a DNS record, claim a newly reused PID, or update a record between the two operations.

TOCTOU is a form of race condition. The bug does not necessarily require multiple threads inside the same program: another process, another user, a background job, a network client, or an administrative component can alter shared state right in the window between check and use.

The key lesson is that **checking a name or state and then reusing that name does not guarantee you are using the same resource you checked**. Secure design must bind the check to a stable handle or transaction, use atomic APIs where possible, and restrict the ability to modify the resource throughout processing.

## 1. What Is TOCTOU?

An operation can be split into two steps:

1. **Check:** verify a security condition or validity.
2. **Use:** perform an action based on the check result.

If state can be changed between the two steps, the check result may no longer hold when the use occurs.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant R as Shared resource
    participant X as Another process
    A->>R: Check: stat(path), verify permissions
    R-->>A: Valid file
    Note over A,R: TOCTOU window
    X->>R: Replace directory entry with symlink
    A->>R: Use: open(path) then write
    R-->>A: Opens wrong object
~~~

The window between check and use is sometimes only a few microseconds, yet another process can repeat the replacement continuously to increase its odds of winning the race. A small window does not eliminate the bug.

### Simple Example

A program checks whether a file is writable and then reopens it by path:

~~~c
if (access(path, W_OK) == 0) {
    int fd = open(path, O_WRONLY | O_TRUNC);
    if (fd >= 0) {
        write(fd, data, size);
        close(fd);
    }
}
~~~

Suppose at check time the path points to a valid temporary file. Immediately afterward, an attacker replaces that file with a symbolic link pointing to a sensitive file the process has permission to write. The open call re-resolves the path and can open the other file. The `O_TRUNC` flag also truncates the target file immediately upon opening.

The permission check result on the first object does not protect the operation on the second object.

### Conditions for TOCTOU

- There are at least two separate operations: check and use.
- Both operations rely on a mutable name, ID, or state.
- Another actor has the ability to alter that state in the interval between them.
- The program does not hold a stable reference or does not perform check and use atomically.

If the resource cannot change during that interval, or check and use are combined into a single atomic operation guaranteed by the system, this race does not form in that manner.

## 2. Why Checking a Path and Reopening It Is Dangerous

In a filesystem, a path is a sequence of names resolved through multiple directory entries. It is not an immutable identifier of a file.

Example path:

~~~text
/srv/app/uploads/report.txt
~~~

The kernel sequentially looks up each directory component and then the final entry. A process with write permission on a directory can swap the `report.txt` entry, replace a path component with a symbolic link, or rename a directory while the application is processing.

### Symbolic Link Race

A symbolic link contains another path. When a program opens a symlink normally, the kernel continues resolving the target path.

A typical scenario:

1. The application calls `lstat()` to confirm `report.txt` is a regular file.
2. The attacker deletes or renames that entry.
3. The attacker creates a symlink of the same name pointing to another file.
4. The application calls `open("report.txt", ...)`.
5. The kernel resolves the new symlink.

`lstat()` checked the right entry at check time, yet did not lock that entry for the subsequent open.

### Checking a Canonical Path Can Also Race

A common pattern calls `realpath()` to normalize a path, confirms the result lies within an allowed directory, and then reopens the path string. If an attacker can alter a directory entry or symlink after `realpath()`, the subsequent open can reach a different object.

Canonicalization helps catch certain path traversals, yet by itself does not preserve object identity. A normalized path string should not be treated as a handle guaranteeing safety.

### Checking Permissions with `access()`

`access()` checks permissions using the real identity (real UID/GID), whereas ordinary file opens generally use effective credentials. Aside from the identity difference, `access()` and `open()` are still two separate resolution/check steps. Thus, the `access()`-then-`open()` pattern both can check the wrong privilege context and creates a TOCTOU race.

Attempt the needed operation directly and handle errors from that operation. If attributes of the opened object need checking, use `fstat()` on the returned descriptor.

## 3. Security Impact

TOCTOU can affect multiple security properties:

| Property | Possible Impact |
|---|---|
| Integrity | Overwriting configurations, binaries, data, or another user's files. |
| Confidentiality | Reading sensitive files instead of the permitted file. |
| Availability | Truncating, deleting, replacing, or locking critical resources. |
| Authorization | Bypassing permission checks because the object at use time differs from the checked object. |
| Isolation | Crossing into another directory, tenant, container, or process. |

Severity depends on the process's privileges. A highly privileged service handling user-controlled paths can turn a small race into arbitrary file writes with the service's privileges.

## 4. Design Principles to Avoid TOCTOU

The following principles reduce the gap between check and use:

1. **Prefer atomic operations:** use a single syscall or conditional statement instead of check-then-act.
2. **Hold a stable handle:** open the resource first, then inspect and use via the same descriptor/handle.
3. **Anchor paths to a trusted directory:** use a directory file descriptor and relative APIs like `openat()`.
4. **Block symlinks and path escapes:** use appropriate flags such as `O_NOFOLLOW` or `openat2()` with resolve restrictions.
5. **Never use predictable temporary filenames:** create temp files via unique-creation APIs with private permissions.
6. **Reduce attacker write access:** place staging directories in private mode writable only by the authorized component.
7. **Keep contents stable:** if contents can be modified after opening, use coordinated locks, snapshots, or private copies so validation and processing read the exact same data.
8. **Re-verify at trust boundaries:** after opening or receiving a handle, verify object type, owner, mode, size, and required policy.
9. **Do not confuse atomicity with durability:** an atomic rename does not automatically guarantee data survives power loss.
10. **Fail intentionally:** when state changes or conditions cannot be maintained, abort safely rather than continuing with stale check results.

No single flag solves every form of TOCTOU. Select countermeasures based on resource type and adversary model.

## 5. Open the File First, Check on the Descriptor Afterward

A solid approach opens the object once and inspects the opened object itself:

1. Open the file using appropriate symlink-restricting APIs.
2. Receive the file descriptor.
3. Call `fstat(fd)` to verify file type; check owner, mode, and size if policy requires.
4. Read/write through that same `fd`; never reopen the path.

`fstat()` queries the object referenced by the descriptor, so renaming entries in a directory will not switch the descriptor to a different file.

### C Example with `openat()`

The following snippet assumes `dirfd` has already been opened to a trusted root directory, and `name` is a single entry name containing no `/` characters:

~~~c
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <sys/stat.h>
#include <unistd.h>

int open_regular_file_at(int dirfd, const char *name) {
    int fd = openat(
        dirfd,
        name,
        O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK
    );
    if (fd == -1) {
        return -1;
    }

    struct stat st;
    if (fstat(fd, &st) == -1) {
        int saved_errno = errno;
        close(fd);
        errno = saved_errno;
        return -1;
    }

    if (!S_ISREG(st.st_mode)) {
        close(fd);
        errno = EINVAL;
        return -1;
    }

    return fd; /* Caller owns fd and must close(). */
}
~~~

Here:

- `openat()` resolves the name relative to `dirfd`.
- `O_NOFOLLOW` rejects a symlink at the final component.
- `O_CLOEXEC` avoids accidentally leaking the descriptor to a new program across `execve()`.
- `O_NONBLOCK` avoids hanging when opening certain FIFOs before the file type is known; for regular files, this flag does not change normal reading behavior.
- `fstat()` inspects the exact object opened.

This example assumes `dirfd` points to a service-controlled directory where untrusted users cannot create device nodes or alter directory policy, and `name` is a single entry name. `O_NOFOLLOW` does not automatically block symlinks in intermediate directory components of a multi-level path. `O_NONBLOCK` avoids blocking indefinitely on FIFOs, yet does not eliminate all side effects of opening device nodes. If accepting multi-segment relative paths from untrusted sources, check each component or use `openat2()` with an appropriate resolve policy.

### Why Not Open, Close, and Reopen?

If a program does:

1. `open()` file.
2. `fstat()` to inspect file.
3. `close()`.
4. `open()` the same path again to process.

then step 4 can still open a different object. Keep the descriptor from check time all the way through the end of usage.

### Descriptors Also Have Lifetimes

Holding a stable descriptor helps only when descriptor ownership is properly managed. If another thread closes the descriptor while the current thread is using it, that FD number can be reused by the kernel for another socket or file. Synchronize descriptor ownership and never share a bare integer FD without a lifetime contract.

## 6. Directory File Descriptors and `openat()`

`openat(dirfd, path, ...)` resolves a path relative to a directory descriptor. This lets applications anchor operations to an opened directory instead of relying on the current working directory or resolving an absolute path from the filesystem root every time. If `path` is absolute, `dirfd` is ignored; `..` components can also ascend out of the anchored directory. Thus, `openat()` alone is not a sandbox for an arbitrary path.

Example opening a data directory:

~~~c
int dirfd = open(
    "/srv/app/uploads",
    O_RDONLY | O_DIRECTORY | O_CLOEXEC
);
if (dirfd == -1) {
    perror("open upload directory");
    return 1;
}

int filefd = openat(
    dirfd,
    "report.txt",
    O_RDONLY | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK
);
~~~

A directory descriptor continues referencing the opened directory object even if the directory's path name is renamed. However, entries inside the directory can still change if an attacker has write permission on that directory. Therefore, combine directory permissions, descriptor checks, and atomic operations.

### Walking Each Path Component

When `openat2()` is unavailable, each component can be opened using `openat()` with `O_DIRECTORY | O_NOFOLLOW`, using each subdirectory descriptor as `dirfd` for the next step. Each component is checked and opened before descending further.

Do not concatenate `dir + "/" + untrusted_path` and assume it stays inside the root directory. Strings with `..`, absolute paths, or symlinks can escape the intended directory.

## 7. `openat2()` and Resolve Restrictions on Linux

Linux provides `openat2()` to control how the kernel resolves paths. The application passes an `open_how` struct whose `resolve` field can constrain path traversal.

Important flags:

- `RESOLVE_BENEATH`: forbids escaping the directory descriptor via absolute paths or `..`; symlinks are not allowed to lead outside.
- `RESOLVE_IN_ROOT`: treats the directory descriptor as a temporary root for that resolution, with semantics similar to a private root directory.
- `RESOLVE_NO_SYMLINKS`: forbids traversing symlinks in any component.
- `RESOLVE_NO_MAGICLINKS`: blocks magic links such as certain entries in `/proc`.
- `RESOLVE_NO_XDEV`: forbids crossing mount points or bind mounts.

Flags can be combined per policy. Do not enable `RESOLVE_NO_XDEV` if legitimate usage must cross submounts; do not treat `RESOLVE_IN_ROOT` and `RESOLVE_BENEATH` as synonyms.

### Conceptual Example with `openat2()`

~~~c
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/openat2.h>
#include <sys/syscall.h>
#include <unistd.h>

int open_beneath(int dirfd, const char *relative_path) {
    struct open_how how = {
        .flags = O_RDONLY | O_CLOEXEC | O_NONBLOCK,
        .resolve = RESOLVE_BENEATH |
                   RESOLVE_NO_SYMLINKS |
                   RESOLVE_NO_MAGICLINKS
    };

    return syscall(
        SYS_openat2,
        dirfd,
        relative_path,
        &how,
        sizeof(how)
    );
}
~~~

`openat2()` is supported from Linux 5.6 onward. Programs must handle cases where the kernel lacks the syscall, headers or flags are absent, or filesystems/runtimes impose limits. Do not silently fall back to a weaker resolution method without re-evaluating security policy.

## 8. `O_NOFOLLOW`, `O_EXCL`, and Their Limitations

File open flags mitigate certain races, yet each has its own scope.

| Flag | Effect | Limitations |
|---|---|---|
| `O_NOFOLLOW` | Does not follow a symbolic link at the final path component. | Does not block symlinks in preceding components. |
| `O_CREAT` + `O_EXCL` | Creates a new file if the name does not exist; fails if entry exists. | Requires a safe parent directory; semantics can differ on some filesystems/network FSes. |
| `O_CLOEXEC` | Sets close-on-exec atomically upon FD creation. | Prevents inheritance across `exec`, does not prevent other processes from altering the file. |
| `O_DIRECTORY` | Requires the opened object to be a directory. | Does not protect preceding path components by itself. |
| `O_PATH` | Obtains a descriptor referencing a path object on Linux without ordinary content open. | Does not replace all access checks; subsequent operations have specific limits. |

### `O_NOFOLLOW` Does Not Block Hard Links

A hard link is another directory entry referencing the same inode; it is not a symbolic link. `O_NOFOLLOW` does not prevent opening a hard link. If an application must not accept files owned by other users, check `st_uid`, mode, file type, filesystem, or use a private directory with tight permissions.

Linux has mechanisms like `fs.protected_hardlinks` to restrict creating hard links to files the creator does not own or have suitable rights to, yet one should not rely solely on a single system setting.

### `O_CREAT` + `O_EXCL` for New File Creation

When needing a new filename without overwriting an existing entry, use exclusive creation:

~~~c
int fd = openat(
    dirfd,
    "upload-unique.bin",
    O_WRONLY | O_CREAT | O_EXCL | O_CLOEXEC | O_NOFOLLOW,
    0600
);
~~~

If the entry already exists, the call fails instead of opening an object pre-placed by someone else. The name should be created in a directory where attackers cannot arbitrarily alter directory entries.

## 9. Temporary Files and Safe Writes

Temporary files are commonly used when receiving uploads, generating reports, or updating configurations. Picking a predictable name and checking before opening is a dangerous pattern.

### Avoid Predictable Temp Filenames

Avoid patterns such as:

- `/tmp/report.tmp`
- `/tmp/report-<pid>.tmp`
- Names based on coarse timestamps or predictable counters.
- `tmpnam()` or manually generating a name and calling `open()`.

Attackers can pre-create a symlink or file with the same name to redirect the operation.

### Use Safe Temp-File Creation APIs

On POSIX, `mkstemp()` creates a unique file by replacing an `XXXXXX` template and opens it with appropriate exclusive flags. On Linux, `O_TMPFILE` can create an unnamed temporary file without a directory entry if the filesystem supports it.

Python example:

~~~python
import tempfile
from pathlib import Path

upload_dir = Path("/srv/app/private-uploads")

with tempfile.NamedTemporaryFile(
    mode="wb",
    dir=upload_dir,
    prefix="upload-",
    delete=True,
) as temporary:
    temporary.write(b"validated payload")
    temporary.flush()
    temporary.seek(0)
    data = temporary.read()
~~~

The target directory must have proper permissions, ideally writable only by the owning service. Do not place temporary files in shared directories where attackers can swap entries arbitrarily if the application later operates on paths.

### Safe File Update Workflow

When replacing a configuration file's contents:

1. Open the trusted parent directory via a directory descriptor.
2. Create a new temp file with a unique name on the same filesystem and minimal permissions.
3. Write the full contents to the descriptor.
4. Validate contents before publishing.
5. Call `fsync()` on the file if durability is needed.
6. Use `renameat()` or an appropriate replace call to publish the new name atomically. If overwriting an existing name is disallowed, use a no-replace mechanism such as `renameat2()` with `RENAME_NOREPLACE` on Linux or an equivalent exclusive creation workflow.
7. Call `fsync()` on the parent directory if the name update must survive power loss.

Atomic rename ensures readers opening the target name observe either the old version or the new version rather than a half-written file, provided source and destination are on the same filesystem and the filesystem supports the operation. It does not automatically guarantee durability across power loss; that is why file and directory syncing is needed when durability is required. The parent directory must be protected from entry tampering; otherwise a final publish step could still target an unexpected entry.

### Atomicity Does Not Freeze Contents After Open

A reader that opened the old file before rename can keep reading the old inode. A reader opening the name after rename sees the new version. This is useful behavior, yet if another writer still holds the old descriptor and continues writing, the old inode's contents can still change. Rename changes only the directory entry, not turning an inode immutable.

## 10. Validate Contents and Process the Exact Same Snapshot

Holding the same file descriptor protects object identity, yet does not freeze contents automatically. Another process may write, truncate, or modify data regions of the same file via another descriptor.

Example:

1. Service opens an uploaded file and checks magic bytes.
2. Service returns later to parse the file.
3. Another writer alters file contents between the two reads.
4. Parser processes unvalidated contents.

This is a content race even though the descriptor still points to the same inode.

### Ways to Keep a Stable Snapshot

- Move the completed file into a private staging area attackers cannot modify, and process only the handed-off copy.
- If copying from a source that could be modified, use locking or a handoff protocol ensuring the writer does not mutate the source mid-copy; otherwise the copy may mix data from different times.
- During copying, enforce size limits and validate format; afterward, process only the stabilized staging copy.
- Use immutable files or snapshot mechanisms provided by the filesystem/storage where suitable.
- Use `memfd_create()` and file seals on Linux for workflows needing a buffer/file-like object immutable after sealing.
- Use locks or cooperative protocols if all writers are trusted and forced to follow the same protocol.

Ordinary file locks on Unix are typically advisory. A writer that ignores the lock can still modify the file. Therefore, locks are not a barrier against attackers with direct write access who do not participate in the protocol.

### Does Hashing Solve This?

Hashing identifies contents at the moment the hash was computed, yet if the application computes a hash and then re-reads from a mutable source, TOCTOU remains. Hash a stabilized copy and parse that exact copy, or use a storage protocol guaranteeing immutable versioned/content-addressed objects.

## 11. Path Traversal and Archive Extraction

Path traversal happens when input contains path components causing the application to access outside the intended directory. Strings like `../secret.txt`, absolute paths, or platform-specific separators can bypass naive checks.

TOCTOU can combine with path traversal:

- Application normalizes archive entry names.
- Attacker swaps a symlink inside the destination directory.
- Application opens the checked path via path string.

### Archive Extraction Risks

Untrusted archives can contain:

- Absolute filenames.
- `..` components.
- Symbolic links pointing outside the extraction directory.
- Hard links to other files.
- Device nodes or disallowed entry types.
- Huge numbers of small files or compressed files with extreme decompression ratios.
- Colliding names differing only by letter case or Unicode normalization.

### Safe Archive Extraction Workflow

1. Create a private staging directory accessible only by the service.
2. Normalize and validate each entry according to platform rules.
3. Reject absolute paths, `..`, drive prefixes, UNC paths, and invalid names.
4. Allow only needed entry types, usually regular files and directories.
5. Reject symlinks, hard links, and device entries unless an evaluated need exists.
6. Create new files via exclusive APIs relative to a directory descriptor.
7. Enforce limits on entry count, total extracted size, individual file size, and directory depth.
8. Publish results only after all contents pass checks.

Do not simply concatenate `destination + entry_name` and check a string prefix. String prefixes do not accurately represent path boundaries across platforms and do not defend against symlink races.

## 12. TOCTOU Outside the Filesystem

The check-use principle applies to any resource with mutable state.

### PID Reuse

A program might read `/proc/<pid>/status`, verify the process has the expected name, and call `kill(pid, signal)`. If the process exits and the PID is reused between the two steps, the signal can be sent to an unrelated process.

On Linux, `pidfd_open()` creates a file descriptor referencing a specific process; `pidfd_send_signal()` sends a signal via that descriptor. Once a `pidfd` is acquired, it keeps referencing the same process even if the integer PID is reused. However, if an application inspects a PID and only afterward calls `pidfd_open()`, a PID-reuse race can still occur before acquiring the handle. When spawning a new process, prefer obtaining a `pidfd` atomically at creation time via mechanisms like `clone3()` with `CLONE_PIDFD` or obtaining it from a trusted supervisor. Check kernel versions and handle errors when the API is unavailable.

### DNS Rebinding and Network Addresses

A service checks that a hostname resolves to an allowed IP, then calls an HTTP client with that hostname. If the client re-resolves DNS when connecting, the result can differ. An attacker can change DNS responses between check and connect.

Countermeasures:

- Resolve and check all returned addresses against policy.
- Connect to the checked address directly instead of letting the client re-resolve arbitrarily; preserve the original hostname for TLS SNI, certificate validation, and HTTP `Host` header.
- After connecting, inspect the peer address via appropriate socket APIs before sending sensitive data.
- Keep TLS hostname verification against the expected hostname; never disable certificate validation just because the IP was checked.
- Re-check destinations after every HTTP redirect.
- Apply egress firewall/network policies to constrain reachable addresses.

A single hostname can return multiple IPv4/IPv6 addresses. Policy must evaluate all results rather than checking one address while the client picks another.

### Database Check-Then-Update

An application reads a record showing `status = pending`, then in a separate statement updates it to `approved`. Another worker can alter the status between the two operations.

Instead of:

~~~sql
SELECT status FROM jobs WHERE id = 42;
-- Application checks status here.
UPDATE jobs SET status = 'approved' WHERE id = 42;
~~~

embed the condition into the update statement itself:

~~~sql
UPDATE jobs
SET status = 'approved',
    version = version + 1
WHERE id = 42
  AND status = 'pending'
  AND version = 7;
~~~

Then check the number of updated rows. If zero rows changed, the state moved or the condition no longer held. For multiple dependent operations, use transactions and appropriate isolation/locking levels; still understand transaction limits when external side effects exist.

### Checking Permissions Then Using an Object

A service verifies a user has access to an object ID, then acts after the object has been moved across tenants or changed owners. Solve this using transactions, row-level locking, version checks, or embedding the authorization predicate into the final mutating statement.

Do not merely validate an ID and reuse it in a context where ownership can change.

## 13. Atomic Operations, Locks, and Transactions

A good approach turns condition and action into a single atomic operation or a clearly bounded transaction.

### Atomic Creation

Create new files with `O_CREAT | O_EXCL` instead of checking `exists()` and then creating. Create directories with `mkdir()` instead of checking beforehand whether the directory exists. If the call returns `EEXIST`, handle the conflict state.

### Compare-and-Swap

In shared memory, atomic compare-and-swap changes a value only if it still equals the expected value. This combines check and update in a single atomic primitive. However, consider the ABA problem: a value may change A -> B -> A, causing the comparison to match A without noticing intermediate changes. Version counters or tagged pointers help detect this.

### Mutexes and Locks

Locks protect a critical section if every actor capable of mutating state follows the same protocol. In-process locks do not protect files or databases if another process does not use those locks.

On filesystems, advisory locks help only when all writers cooperate. On databases, database-managed transactions and row locks are normally better suited for concurrent record updates.

### Transactions and External Side Effects

Transactions turn multiple database operations into a single commit/rollback unit. Yet if a transaction triggers emails, HTTP APIs, or external file writes, those side effects do not automatically roll back with the database. Use idempotency keys, the outbox pattern, sagas, or suitable compensation workflows.

## 14. Untrusted Resources in File Uploads and Processing

File upload is a critical trust boundary. Client-sent filenames, extensions, MIME types, and metadata can all be spoofed.

### Do Not Trust Client Filenames

Do not use client-supplied names directly as filesystem paths. Generate random IDs or server-assigned identifiers, storing the original name as encoded/escaped metadata. Display names must not dictate file storage locations.

### Multi-Layer Validation

- Limit request size and post-extraction file sizes.
- Inspect actual content with an appropriate parser, not just extensions.
- Place files in a staging directory that cannot be executed or served publicly.
- Scan for malware if the deployment model requires it.
- Move validated data to primary storage via a controlled publish step.
- Do not allow in-progress uploads to be picked up by workers before completion.

### Upload States

A workflow can use explicit states:

~~~mermaid
stateDiagram-v2
    [*] --> Receiving
    Receiving --> Staged: upload complete
    Staged --> Validating: parser / scanner
    Validating --> Accepted: checks pass
    Validating --> Rejected: checks fail
    Accepted --> Published: atomic publish
    Rejected --> Quarantined
    Published --> [*]
    Quarantined --> [*]
~~~

Workers must process files only in the `Accepted` state, and only after contents are stabilized in staging. State transitions must use atomic updates or transactions so two workers do not unintentionally claim the same job.

## 15. Windows and Handle-Based Resources

Windows also exhibits races when checking a path and reopening it. File paths can contain reparse points such as symbolic links, junctions, or mount points.

### Handle-Based Workflow

Instead of validating a path string and reopening, open a handle with appropriate flags and sharing modes, then query metadata via the handle such as file ID, file type, and attributes. APIs like `GetFileInformationByHandle()` and `GetFinalPathNameByHandle()` help verify the referenced object.

`FILE_FLAG_OPEN_REPARSE_POINT` opens the final reparse point rather than automatically following it in certain cases. It does not resolve reparse points in earlier path components automatically; control the entire resolution path.

### Share Modes

`CreateFile()` accepts read/write/delete share flags. Disallowing certain sharing rights can prevent other processes from opening the file to modify or delete it while the handle stays open, depending on how other handles are opened. This is part of concurrency policy, not a replacement for identity and authorization checks.

### File Replacement

APIs like `ReplaceFile()` or `MoveFileEx()` support certain file replacement workflows, though exact semantics, filesystem behavior, and durability requirements must be understood. Never assume every rename/replace call across platforms provides identical guarantees.

## 16. Testing and Reproducing TOCTOU

TOCTOU is often hard to reproduce because races depend on timing. Running a test once may fail to uncover the bug.

### Coordinated Testing

Create two processes:

- Process A performs the check, then waits at a barrier before use.
- Process B swaps the directory entry or resource state after the barrier.
- Process A proceeds to use.

A barrier reliably reproduces the check-use window without relying on random timing.

### Stress Testing

After coordinated tests, repeat operations under concurrent load:

- Repeatedly swap symlinks and rename files inside a test directory.
- Create/delete entries racing against an upload-processing worker.
- Run multiple workers concurrently updating a versioned record.
- Vary DNS responses inside a controlled mock environment.

Run experiments only in test directories and test environments. Never use real system files or production data to trigger races.

### What to Verify

- No file outside the root directory is read or written.
- No symlink or reparse point escapes the allowed region.
- The processed file is the exact same object or snapshot that was validated.
- Exclusive creation never overwrites existing entries.
- Only one worker transitions a job when single-owner semantics are required.
- Errors and cancellations leave no stray staging files or unexpected locks.
- Logs capture enough information to know which operation was denied and why.

## 17. Observability and Incident Handling

When suspecting TOCTOU, look at the sequence of operations rather than a single isolated error.

### Warning Signs

- Target file or inode changes between check logs and use logs.
- A high-privilege service writes into a directory writable by untrusted users.
- Unexpected symlinks, hard links, or reparse points appear.
- Another process can rename or unlink files during processing.
- A hostname resolves to different addresses between validation and connection.
- Database updates lack version/state conditions in the final statement.
- Workers process the same job or file multiple times.

### Useful Logging

Record:

- Request/job ID and acting principal.
- Opened directory or object ID.
- File type, owner, device/inode, or file ID if appropriate.
- Record version and compare-and-swap outcome.
- Actual peer address after connecting.
- Atomic operation outcomes and system errors.

Do not log secrets, tokens, personal data, or paths that may reveal sensitive details unnecessarily. Logs should aid investigation without creating a new leak channel.

## 18. Common Anti-Patterns

- **`stat()` then `open()` on the same path:** the entry can change between the two resolutions.
- **`access()` then `fopen()`:** mixes real/effective credential differences with a check-use race.
- **`realpath()` then reopening the string:** normalizing a name does not keep the object stable.
- **Relying solely on `O_NOFOLLOW`:** protects mainly the final component; does not block earlier symlinks or hard links.
- **Checking string prefixes:** insufficient against path traversal, cross-platform separators, and symlinks.
- **Predictable temp filenames:** attackers can pre-place entries.
- **Open, inspect, close, reopen:** the second open can target a different object.
- **Hash a file then re-read by path:** contents can change after hashing.
- **Treating advisory locks as a barrier against attackers:** uncooperative actors can ignore locks.
- **Trusting DNS resolved once:** HTTP clients may re-resolve or redirect to another host.
- **Checking a PID then signaling the PID:** the PID may have been reused.
- **Using a DB transaction and assuming emails/files roll back too:** external side effects sit outside the transaction.

## 19. Workflow for Handling Untrusted Resources

A general workflow:

1. **Identify input sources:** who controls paths, hostnames, IDs, files, archives, or metadata?
2. **Identify process privileges:** if exploited, which resources can the process read or write?
3. **Acquire a safe handle:** use directory FDs, file handles, sockets, or transactions with clear lifetimes.
4. **Constrain scope:** block path escapes, symlinks, reparse points, mount crossings, or disallowed network addresses.
5. **Inspect the actual object:** use `fstat()`, file IDs, `getpeername()`, or transaction predicates on the held object itself.
6. **Stabilize state:** snapshots, private staging, coordinated locks, or version checks.
7. **Perform use through the same handle/transaction:** avoid re-resolving untrusted names.
8. **Publish results atomically:** use rename, exclusive create, conditional update, or commit.
9. **Cleanup:** close handles, remove staging, roll back transactions, and release locks under proper ownership.
10. **Log and test:** observe outcomes under concurrency and failure branches.

## 20. Security Review Checklist

- [ ] No check-then-open pattern on the same untrusted path.
- [ ] Resources are opened before checking sensitive attributes.
- [ ] Metadata is inspected via the active descriptor/handle.
- [ ] Root directories are opened and held via trusted directory FDs/handles.
- [ ] Path traversal, absolute paths, and `..` components are handled per policy.
- [ ] Symlinks, magic links, hard links, and mount crossings are evaluated separately.
- [ ] Temp files are created via safe APIs inside private directories.
- [ ] New creations use exclusive operations rather than exists-then-create.
- [ ] Contents are validated and processed from the exact same snapshot.
- [ ] Every descriptor/handle has clear ownership and lifetime.
- [ ] Database updates use transactions, versions, or atomic conditions.
- [ ] PIDs and network peers are verified via stable references.
- [ ] Redirects and DNS resolution are checked for each actual destination.
- [ ] Advisory locks are not treated as security barriers against uncooperative actors.
- [ ] Rename/replace calls are evaluated separately for atomicity and durability.
- [ ] Concurrency tests, barrier tests, and stress tests run in isolated environments.
- [ ] Logging aids investigation without leaking secrets.

## 21. Self-Check Questions

1. What is TOCTOU? Why is it a form of race condition?
2. Why can `stat()` followed by `open()` on the same path operate on two different files?
3. How can `access()` differ from `open()` in the identity used for permission checks?
4. What problem does `fstat(fd)` solve compared to `stat(path)`?
5. Why does holding the same file descriptor still not guarantee file contents are immutable?
6. Which path component does `O_NOFOLLOW` protect?
7. What race does `O_CREAT | O_EXCL` prevent?
8. How does a directory FD anchor paths into a trusted directory?
9. What roles do `RESOLVE_BENEATH` and `RESOLVE_NO_SYMLINKS` in `openat2()` play?
10. Why are canonical paths or string prefixes insufficient to prevent path traversal?
11. How does a hard link differ from a symbolic link?
12. Why do temp files need random names and private directories?
13. How does atomic rename differ from durability?
14. Why can hashing and then reopening a path still suffer from TOCTOU?
15. How can DNS rebinding invalidate address validation results?
16. How does `pidfd` help avoid PID reuse?
17. How does a database conditional update differ from `SELECT` followed by `UPDATE`?
18. Why are advisory locks insufficient if an attacker ignores locks?
19. How do you design an archive extraction flow resistant to path traversal and symlinks?
20. Which tests are needed to reproduce and detect TOCTOU?

If you can explain why a resource name can change between check and use, hold a stable handle, constrain path resolution, handle mutable contents, and use atomic operations for state updates, you have the foundation to design programs resilient against TOCTOU.

## Conclusion

TOCTOU arises when a program relies on a stale check result to operate on a resource that may have changed. In filesystems, paths are re-resolved names rather than immutable identifiers; symlinks, renames, hard links, and path traversal can redirect the final operation to a different object. Even while holding the same descriptor, file contents can still be altered by another writer without snapshots or synchronization protocols.

Secure design prioritizes atomic operations, opening resources via trusted directory descriptors, checking via `fstat()` or corresponding handles, and using that same handle for the entire lifecycle. For untrusted data, use private staging, path and size limits, and validate contents on the exact same snapshot before publishing. The same principle applies to PIDs, DNS, databases, and other concurrent resources: keep identities stable, bind conditions to the final operation, and test under concurrency.
