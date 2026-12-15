# Safe temporary paths: creating and using temporary paths securely

## 1. Why can a temporary path become a security vulnerability?

Applications frequently need temporary storage to handle uploaded files, render reports, extract archives, convert images/videos, create intermediate copies, or communicate with external tools. Developers may assume a temporary filename is merely an **implementation detail** requiring no security design.

In reality, a **temporary path** names a filesystem object; it is governed by **access permissions, parent paths, symbolic links, name collisions, creation timing, lifecycles, and process privileges**. If a path is predictable or created inside a directory writable by other actors, the application can inadvertently read, overwrite, delete, or process **an object it did not create**.

Problematic example:

~~~python
# UNSAFE: temporary file has a predictable name.
from pathlib import Path

def save_preview_unsafe(request_id: str, content: bytes):
    path = Path("/tmp") / ("preview-" + request_id + ".bin")
    path.write_bytes(content)
    return path
~~~

This snippet has multiple independent flaws:

- The name is built from `request_id`, which may be client-chosen or predictable.
- `/tmp` is typically shared on POSIX; **not everyone can read each other's files**, yet other actors can create entries in that directory.
- `write_bytes` opens the file in a way that can **overwrite an existing file**, depending on OS/permissions.
- If the path exists as a **symlink**, opening it can follow the link to another target.
- No deletion policy or ownership enforcement across processing.
- No size caps, per-tenant isolation, or post-write data inspection.

A **safe temporary path** is not merely picking an unguessable string. It is the practice of **creating temporary objects atomically**, maintaining **permissions and directory boundaries**, using **file handles** properly, validating data, and ensuring lifecycle **cleanup**.

The lesson **"Safe temporary path"** belongs to the **"Files and paths"** chapter of `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module studies injection vulnerabilities where untrusted data is interpreted as execution syntax or commands/queries: SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection. Here the boundary to defend is **path data → filesystem namespace → read/write/execute/delete operations**; untrusted filenames must never turn into authority to select filesystem objects outside allowed scope.

### Learning objectives

After this lesson, you can:

1. Distinguish **temporary filename**, **temporary file**, **temporary directory**, and **file descriptor/handle**.
2. Explain **predictable temporary name** flaws, symlink/hard-link attacks, TOCTOU, and path traversal.
3. Understand why **checking existence before creating a file** is unsafe.
4. Use dedicated APIs like Python `tempfile`, Node.js `fs.mkdtemp`, Go `os.CreateTemp`/`os.MkdirTemp`, and Java NIO.
5. Understand POSIX `0700`/`0600` modes, Windows ACLs, shared temp directories, containers, and network filesystems.
6. Control user-supplied paths, filenames, and contents **per context**.
7. Design temporary file lifecycles: creation, writing, processing, result publishing, and cleanup on errors and crashes.
8. Write tests for path collisions, symlinks, cleanup, permissions, and concurrency without touching real data.

## 2. How do temporary paths differ from temporary files?

Four concepts are often conflated:

| Concept | Meaning | Risk if misunderstood |
| --- | --- | --- |
| **Path string** | A name like `/tmp/job-123/output.csv` | May not exist yet or may point to another object by use time |
| **Temporary file** | A file already **created** by the filesystem | Permissions, contents, and handles still require control |
| **Temporary directory** | A directory holding intermediate files | When private, reduces interference from other processes |
| **File descriptor/handle** | An OS-issued open object | Bound to the opened file; avoids re-resolving names in certain operations |
| **File ID/inode** | Platform filesystem identifier | Distinct from path names; useful when verifying object identity |
| **Temporary object lifecycle** | Lifetime and ownership | Data leaks, leftover files, accidental deletions |

A **"generate temporary filename"** method returns only a string for which a file **may not yet exist**. If code subsequently calls `open(path, "w")`, a **window exists between choosing the name and actually creating it** for another process to claim that name.

By contrast, proper **"create temporary file"** APIs **pick a unique name and create the file in the same collision-protected operation**, returning the handle/path.

**Prefer an already-created file handle over a path string with no backing object yet.**

## 3. Trust boundary model

~~~mermaid
flowchart TD
    A["Request / upload / user filename"] --> B["Schema + size + authorization"]
    B --> C{"Actually need a temp file?"}
    C -->|No| D["In-memory/streaming, bounded buffers"]
    C -->|Yes| E["Private trusted temp root"]
    E --> F["Secure create: tempfile,<br/>mkdtemp, CreateTemp, CREATE_NEW"]
    F --> G["OS file handle + permissions"]
    G --> H["Process data by file type"]
    H --> I{"Persist result long-term?"}
    I -->|No| J["Close handle + cleanup"]
    I -->|Yes| K["Validate output + authorization<br/>appropriate atomic publish"]
    K --> J
    L["User path / predictable name"] -. "Never concatenate into temp destination" .-> F
    M["Quotas + TTL + job isolation + audit"] -.-> E
    M -.-> H
~~~

In this diagram, **users may supply content** and, if business logic allows, **pick an ID/preset**. However, **users must never choose arbitrary temporary paths that a privileged process will write or delete**.

## 4. Requirements for a safe temporary path

A sound temp file/dir mechanism typically includes:

1. **Trusted base directory:** parent path has clear ownership/permission policies.
2. **Unique name generation:** prevents name collisions across requests, processes, and tenants.
3. **Atomic creation:** name selection **and file creation** happen via collision-safe APIs; never `exists()` then `open()`.
4. **Restrictive initial permissions:** on POSIX typically `0600` for files and `0700` for private directories; never rely on `chmod` after opening publicly.
5. **No unintended symlink following:** especially if operating inside directories writable by other actors.
6. **File handle lifecycle:** close handles promptly and avoid reopening by untrusted names unnecessarily.
7. **Name/path policies:** uploaded user filenames never directly decide filesystem locations.
8. **Resource bounds:** file counts, total bytes, lifetimes, and task CPU.
9. **Reliable cleanup:** handles errors, timeouts, cancellations, and crashes.
10. **Privilege separation:** processes handling untrusted data run with minimal identities and storage scopes.

Not every app needs to hand-build all of this: **standard language temp-file APIs** and private job directories solve most mechanics better than custom code.

## 5. Predictable names: a classic mistake

Examples:

~~~text
/tmp/report.csv
/tmp/upload-1234.bin
/tmp/convert-20261130.pdf
/tmp/app-process-4321.log
~~~

Filenames derived from timestamps, PIDs, sequential request IDs, or fixed strings **are predictable**. Inside a shared writable directory, another account can pre-create an entry with that name before the application uses it.

### 5.1. Why PIDs and timestamps are insufficient

- PIDs have a small numeric range and can be guessed.
- Timestamps have limited resolution and high predictability.
- Counters can reset or collide across processes.
- User-supplied filenames can collide across requests.
- Custom weak randomness can collide.
- Even with random names, **check-then-create** remains vulnerable to races.

**Never turn unpredictability into an access control.** Temporary files benefit from hard-to-guess names, yet real security rests on **atomic creation, permissions, and ownership**.

### 5.2. Appropriate APIs

- Python: `tempfile.TemporaryFile`, `NamedTemporaryFile`, `mkstemp`, `TemporaryDirectory`.
- Node.js: `fs.mkdtemp` combined with exclusive `wx` file open when needing fixed internal names.
- Go: `os.CreateTemp`, `os.MkdirTemp`.
- Java: `Files.createTempFile`, `Files.createTempDirectory`.
- POSIX C: `mkstemp`, `mkdtemp`.

Avoid Python's `tempfile.mktemp()` because it only generates a **name** without creating the file; Python docs explicitly warn of race conditions. Legacy C `tmpnam`/`tempnam` are likewise unsuitable for modern secure temp file creation.

## 6. TOCTOU: check-then-use is unsafe

**Time-of-check to time-of-use (TOCTOU)** is the gap between when a program **checks** a path's state and when it **uses** that path.

~~~python
# ANTI-PATTERN: check first, create/write later.
if not temp_path.exists():
    temp_path.write_bytes(payload)
~~~

In filesystems where other actors can touch the directory, a path can be created, renamed, or swapped to point to another object **between those two statements**.

### 6.1. Atomic exclusive creation

In several APIs, exclusive creation flags **fail if the name already exists** instead of overwriting:

~~~python
# Example for an internal filename inside a private directory.
with open(private_work_dir / "payload.bin", "xb") as output:
    output.write(payload)
~~~

Python's `xb` mode requests new-file creation under runtime/filesystem exclusive-create semantics. If the file already exists, it raises `FileExistsError` without overwriting.

**Precondition:** `private_work_dir` must be created/managed by the application with no write/modify permissions on path components for untrusted users or processes. Exclusive creation **does not by itself protect** against parent directories being swapped along an untrusted path.

### 6.2. Never write `exists()` then `open("wb")`

Switching to a **create-new, no-overwrite** API eliminates the race **between check and create** for the filename. Still, apply proper permissions, authorization, and parent-path protections.

## 7. Symlinks and hard links: a name is not the object

A **symbolic link** is an entry pointing to another path. Where permitted by the system, opening by path can **follow the symlink** and operate on the target.

Conceptual example:

~~~text
App intends to write:
  /shared/tmp/report.csv

Another entry claims report.csv:
  report.csv -> /path/outside/allowed/workspace

App opens by name and writes:
  data may go to an unintended target
~~~

This is **symlink following**. Actual behavior depends on OS permissions, mount options, sticky-bit protections, service identity, and open flags.

### 7.1. Using private directories reduces interference

If an app creates a private directory with mode `0700` on POSIX so other actors cannot create entries inside it, others cannot easily plant symlinks or claim filenames inside that workspace.

Still be cautious when:

- The root of the private dir is managed by someone else.
- Untrusted processes share the same identity and can write.
- Untrusted converters/parsers run under the same privileges.
- Parent path components can be altered.
- Bind mounts, network shares, or unexpected ACLs exist.

### 7.2. Hard links and filesystem permissions

Hard links let multiple names point to the same underlying file object within a supporting filesystem. Simply **checking `is_symlink()`** cannot mitigate everything. OS hard-link policies and entry-creation permissions also matter.

**Never hand-roll a filter blocking all links using `lstat` then `open`**: in writable directories, a race still exists between those two calls. In adversarial shared directories, use directory-handle/file-descriptor APIs with appropriate flags.

## 8. Roles of `O_EXCL`, `O_NOFOLLOW`, and directory handles

On POSIX, low-level APIs expose useful flags:

| Mechanism | Meaning | Limitations |
| --- | --- | --- |
| `O_CREAT \| O_EXCL` | Create new file, fail if name exists | Does not protect all parent components |
| `O_NOFOLLOW` | Do not follow symlink at final component per OS semantics | Parent components must still be controlled |
| Directory file descriptor + `openat` | Operate relative to opened dirfd | Must manage dirfd and link/path factors |
| Linux `openat2` resolution flags | Constrain path traversal beneath a directory | Linux-specific; flags must be configured properly |
| Linux `O_TMPFILE` | Create unnamed temp file in directory where supported | Not cross-platform; publishing requires dedicated steps |
| `mkstemp` | Create unique temp file atomically | Still needs trusted root and lifecycle cleanup |

**You do not need low-level flags manually** when a standard temp-file API meets the need. This table highlights that **symlink/path security is a filesystem resolution problem**, not merely regex filtering on filename characters.

### 8.1. Path normalization does not eliminate races

Code can call `realpath`/`resolve` to confirm a path lies inside an allowed directory. That check is useful in many cases, yet if an attacker can mutate filesystem entries afterward, the checked path can **differ from the actual opened object**.

When opening paths influenced by user input inside a contested directory tree, use path-traversal/link-resistant APIs and directory permissions, not merely `startswith` on path strings.

## 9. Shared temporary directories: `/tmp` does not mean "every file is public"

On many POSIX systems, `/tmp` is **world-writable** with the **sticky bit**. The sticky bit restricts who can delete or rename another user's entries under corresponding rules; it does not make all file operations safe.

False inferences to avoid:

- **False:** every user can read every file in `/tmp`. File/directory permissions still apply.
- **False:** the sticky bit prevents all symlink attacks. It does not replace atomic creation and path policies.
- **False:** a random filename prevents anyone from reading contents. Permissions must still be enforced.
- **False:** every container has an isolated `/tmp`. Mounts/namespaces/configs can vary.
- **False:** unlinking a path guarantees all data bytes are wiped from storage.

### 9.1. Choosing a private temp root

You can configure a dedicated directory, e.g.:

~~~text
/var/lib/myapp/private-tmp/
  job-a1...
  job-b8...
~~~

The application or deployment must ensure:

- Parent belongs to a trusted service account.
- Permissions/ACLs grant access only to needed actors, preventing other tenants/users from creating entries.
- No unexpected symlinks exist along the root path.
- Disk quotas or capacity limits exist.
- Backup/monitoring/cleanup policies do not expose data.
- The directory is never exposed through web server static routing.
- Never share temp regions with file uploads where external actors can create entries.

**Absolute paths in examples are illustrative**, not mandatory defaults across systems.

## 10. File permissions: create with right permissions from the start

On POSIX, two modes are commonly recommended for sensitive temp data:

- `0600`: owner read/write, no access for group/others.
- `0700`: owner read/write/traverse directory, no access for group/others.

Standard temp-file APIs typically apply restrictive modes at creation. Verify on your actual runtime and filesystem.

### 10.1. Why `chmod` after creation is insufficient

~~~python
# ANTI-PATTERN: create with default permissions then fix afterward.
path.write_bytes(secret_data)
path.chmod(0o600)
~~~

A **timing window** exists between creation and `chmod`, or the path may already exist pointing to another object. File creation should specify restrictive modes **at creation time**, e.g., via dedicated temp APIs or create flags/modes.

### 10.2. `umask` is not a per-user/tenant access control

`umask` can restrict default permissions on newly created POSIX files. However, never rely on `umask` as the sole protection when high confidentiality is needed. Shared process state across threads/libraries and filesystem policies can yield unexpected effective modes.

### 10.3. Windows uses ACLs, not just POSIX mode bits

On Windows, effective access depends on **Access Control Lists (ACLs)**, process identities, inheritance, and storage settings. Values like `0o600` in Node/Python examples **do not map identically** to POSIX permissions on Windows.

For sensitive data, configure a **private directory with proper ACLs**, test access from lower-privileged accounts, and never blindly trust `os.tmpdir()` or temp environment variables.

## 11. Python `tempfile`: safer default than hand-building names

Python's `tempfile` provides APIs for different lifecycles:

| API | Purpose | Notes |
| --- | --- | --- |
| `TemporaryFile()` | Temp file normally auto-cleaned on close | May lack a usable name on some systems |
| `NamedTemporaryFile()` | Temp file with a filesystem name | Reopen/delete rules differ by platform |
| `mkstemp()` | Creates temp file, returns descriptor and path | Caller responsible for closing/deleting |
| `TemporaryDirectory()` | Creates private workdir with context cleanup | Child files must still be created with proper permissions |
| `mkdtemp()` | Creates unique directory, returns path | Caller cleans up manually |
| `mktemp()` | Generates temp name only, creates no file | **Do not use** for workflows creating files safely |

**Never treat `NamedTemporaryFile().name` as license to hand that path to users or overly privileged tools.** Keep created files within the task's trust boundary.

### 11.1. Simple pattern: create, write, read, and auto-delete

~~~python
import tempfile

def transform_bytes(data: bytes) -> bytes:
    if type(data) is not bytes or len(data) > 4 * 1024 * 1024:
        raise ValueError("Invalid payload")

    with tempfile.TemporaryFile(mode="w+b") as temp:
        temp.write(data)
        temp.seek(0)
        return temp.read()
~~~

This snippet illustrates lifecycle only; reading bytes back is not a real transformer. Highlights:

- No filename built from input.
- File created via `tempfile` API.
- Context manager closes file even on exceptions.
- No path exposed to any subprocess.

When **streaming or in-memory processing** works without temp files, filesystem surface shrinks even further—though in-memory buffers still require size limits.

### 11.2. `NamedTemporaryFile` and Windows

Some external tools accept only a **path**, not a file descriptor. Python's `NamedTemporaryFile` covers cases needing a path, yet:

- On Windows, reopening an already-open file and deleting it are affected by **sharing/delete flags**.
- `delete`/`delete_on_close` semantics depend on Python version and platform.
- Never copy code assuming "another process can always reopen an open temp file" across all OSes.
- Close handles properly and clean up in `finally` when using non-auto-deleting APIs.

When tools need multiple files in a single workspace, a **private `TemporaryDirectory`** is usually easier to manage.

## 12. Python: dedicated workspace for one request/job

Example writing a temp file with a **fixed internal name** inside a unique directory without letting clients choose paths:

~~~python
import os
import tempfile
from pathlib import Path

MAX_UPLOAD_BYTES = 8 * 1024 * 1024

def process_upload_bytes(
    content: bytes,
    private_temp_root: str,
) -> bytes:
    if type(content) is not bytes or len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("Invalid upload content")

    # private_temp_root must come from trusted deployment config
    # and exist with proper permissions/ACLs, never from request.
    with tempfile.TemporaryDirectory(
        prefix="upload-job-",
        dir=private_temp_root,
    ) as workspace:
        input_path = Path(workspace) / "input.bin"

        # "xb" creates exclusively; filename is code-defined only.
        with input_path.open("xb") as output:
            output.write(content)

        # Illustrates operating inside a private directory only.
        # Real parsers/decoders require sandboxing and resource limits.
        data = input_path.read_bytes()
        return data
~~~

Preconditions for this example:

1. `private_temp_root` is **authoritative** deployment config, never taken from HTTP requests.
2. The root directory already exists with proper permissions so untrusted processes cannot swap entries.
3. `TemporaryDirectory` creates a unique workspace, typically with private POSIX permissions.
4. `input_path` includes no user-chosen name, eliminating filename-based path traversal.
5. `xb` refuses to overwrite an existing entry.
6. The file is read while the workspace exists, then the context manager cleans up.
7. Real processors need byte caps, file counts, timeouts, resource quotas, and content-type validation.

**Never return workspace paths to clients as download URLs**: internal filesystem paths are neither public routes nor authorization tokens.

### 12.1. Using `mkstemp` when both descriptor and path are needed

~~~python
import os
import tempfile

def write_temp_file(data: bytes, private_root: str) -> str:
    fd, path = tempfile.mkstemp(
        prefix="artifact-",
        suffix=".bin",
        dir=private_root,
    )

    try:
        with os.fdopen(fd, "wb") as out:
            fd = -1  # Context manager now owns the descriptor.
            out.write(data)

        # Returning path shifts cleanup responsibility to caller;
        # caller MUST enforce a cleanup contract and never expose the path.
        return path
    except BaseException:
        # Close fd if fdopen failed before taking ownership.
        if fd >= 0:
            try:
                os.close(fd)
            except OSError:
                pass
        try:
            os.unlink(path)
        except FileNotFoundError:
            pass
        raise
~~~

This shows `mkstemp` creating a file and returning its descriptor, yet **returning the path transfers cleanup responsibility to the caller**. Production code must handle early errors before `fdopen`, file ownership, timeouts/crashes, and cleanup paths cleanly. Unless returning a path out of the function is required, prefer a context manager keeping ownership and deleting the file in the same scope.

### 12.2. `mktemp` is dangerous

~~~python
# ANTI-PATTERN: tempfile.mktemp only generates a name.
name = tempfile.mktemp(prefix="report-")
with open(name, "wb") as out:
    out.write(data)
~~~

A race exists between name generation and file open. Replace with `mkstemp` or `NamedTemporaryFile`; never "fix" it by adding random timestamps.

## 13. Node.js: `mkdtemp` + exclusive file creation

In Node.js, `fs.promises.mkdtemp` creates a unique directory. Pair it with `fs.promises.open` and the `"wx"` flag to create new files without overwriting.

~~~javascript
import fs from "node:fs/promises";
import path from "node:path";

export async function processInTempWorkspace(
  payload,
  trustedTempRoot
) {
  if (!Buffer.isBuffer(payload) ||
      payload.length > 8 * 1024 * 1024) {
    throw new Error("Invalid payload");
  }

  // trustedTempRoot must be an absolute private directory
  // managed by deployment; never taken from requests.
  if (typeof trustedTempRoot !== "string" ||
      !path.isAbsolute(trustedTempRoot)) {
    throw new Error("Invalid temp root");
  }

  const workdir = await fs.mkdtemp(
    path.join(trustedTempRoot, "job-")
  );

  try {
    const inputPath = path.join(workdir, "input.bin");
    const handle = await fs.open(inputPath, "wx", 0o600);

    try {
      await handle.writeFile(payload);
      await handle.sync(); // If workflow needs flush before next step.
    } finally {
      await handle.close();
    }

    // Example only reads back, invoking no external parser.
    return await fs.readFile(inputPath);
  } finally {
    // Delete only the directory just created by mkdtemp.
    await fs.rm(workdir, { recursive: true, force: true });
  }
}
~~~

### 13.1. Why is this better than `Date.now()`?

`mkdtemp` picks a unique suffix and creates the directory via OS APIs. There is no gap between **picking a workspace name** and **creating the workspace**, unlike hand-written `Date.now() + mkdir()`.

`fs.open(..., "wx")` enforces **exclusive creation** inside the directory; if `input.bin` already exists, the call fails instead of overwriting.

### 13.2. Security conditions not fully visible in the code snippet

- `trustedTempRoot` must be configured by deployment and **have verified ownership/ACLs**; `path.isAbsolute` checks syntax only, not permissions.
- Mode `0o600` helps on POSIX, whereas Windows needs ACL verification.
- `mkdtemp` does not replace quotas/rate limits.
- If the process invokes an external tool with broader rights, prevent it from modifying other jobs' workspaces.
- If results must be persisted, publish them per dedicated policy before `finally` deletes `workdir`.
- `fs.rm(..., recursive)` is highly sensitive: run it solely on **paths returned by `mkdtemp`, never client-supplied paths**.

### 13.3. Never take temp root from query parameters

~~~javascript
// ANTI-PATTERN.
const workdir = await fs.mkdtemp(
  path.join(req.query.tempRoot, "job-")
);
~~~

Such a path lets clients decide where the server creates directories, risking unintended filesystem areas. **Roots must be service/deployment-controlled**; users only choose content or business IDs.

## 14. Go: `os.CreateTemp` and `os.MkdirTemp`

Go's standard library provides dedicated APIs for temporary files:

~~~go
package safeupload

import (
    "errors"
    "os"
)

func StoreAndProcess(data []byte, trustedRoot string) error {
    if len(data) > 8*1024*1024 {
        return errors.New("payload too large")
    }

    // trustedRoot: private directory configured by deployment.
    workdir, err := os.MkdirTemp(trustedRoot, "job-")
    if err != nil {
        return err
    }
    defer os.RemoveAll(workdir)

    file, err := os.CreateTemp(workdir, "input-*.bin")
    if err != nil {
        return err
    }
    // CreateTemp creates a new file with restrictive permissions on POSIX.
    defer file.Close()

    if _, err := file.Write(data); err != nil {
        return err
    }

    // Real parsers must use file handle/filename per contract.
    return nil
}
~~~

Strengths:

- `os.MkdirTemp` creates a unique workspace.
- `os.CreateTemp` picks a name and creates a new file.
- No user paths concatenated into temp filenames.
- Allows using the `file` handle directly instead of reopening by name.

**Limitations to address:**

- `defer os.RemoveAll(workdir)` is safe only when `workdir` is the exact path just created inside a trusted root, free of external tampering.
- In this snippet, `defer file.Close()` executes **before** `defer os.RemoveAll(workdir)`? Note: in LIFO order, `defer file.Close()` (registered second) runs **before** `defer os.RemoveAll(workdir)` (registered first), so the file closes before workspace removal; in real code, check `Close`/`RemoveAll` errors when handling sensitive data.
- On Windows, removing open files behaves differently from POSIX.
- Passing an empty string instead of a trusted root lets Go pick a default temp directory from environment variables; evaluate that boundary.
- Lacks limits on job count, file count, CPU/I/O, and crash handling.

### 14.1. When only a single temp file is needed

~~~go
f, err := os.CreateTemp(trustedRoot, "report-*.csv")
if err != nil {
    return err
}
defer func() {
    name := f.Name()
    _ = f.Close()
    _ = os.Remove(name)
}()
~~~

Here `trustedRoot` must still be private/trusted. Never pass client-chosen paths into the name pattern; use the returned path only within the task and delete it once unneeded.

## 15. Java NIO: `Files.createTempFile`/`createTempDirectory`

Java provides `Files.createTempFile` and `Files.createTempDirectory` to create fresh temp objects without building predictable names.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class TempWorkspaceExample {

    public static byte[] process(
        Path trustedRoot,
        byte[] content
    ) throws IOException {
        if (content == null || content.length > 8 * 1024 * 1024) {
            throw new IllegalArgumentException("Invalid content");
        }

        // trustedRoot must be deployed/verified with proper permissions.
        Path workspace = Files.createTempDirectory(
            trustedRoot, "job-"
        );

        Path input = null;

        try {
            input = Files.createTempFile(
                workspace, "input-", ".bin"
            );

            Files.write(
                input,
                content,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING
            );

            return Files.readAllBytes(input);
        } finally {
            try {
                if (input != null) {
                    Files.deleteIfExists(input);
                }
            } finally {
                Files.deleteIfExists(workspace);
            }
        }
    }
}
~~~

This example creates a single file, so cleanup uses `deleteIfExists`. When creating multiple files/subdirectories, track and clean up the **list of application-created paths** rather than blindly recursively deleting a user-modifiable directory.

### 15.1. POSIX and Windows permissions

On filesystems supporting POSIX attributes, Java accepts `FileAttribute` parameters in `createTempDirectory`/`createTempFile` to set modes at creation. On Windows, evaluate ACLs and use provider-specific APIs if needed.

**Never assume private directories in every Java `FileSystem` provider get identical default permissions.** Deploy `trustedRoot` with restricted permissions and verify file/directory permissions on every supported OS.

### 15.2. Do not use client names as prefixes

Prefixes/suffixes only shape generated names; if accepting raw user input, constrain characters and forbid path separators. In most applications, prefixes should be **literals like `"job-"`**, with suffixes chosen by code per artifact type.

## 16. POSIX C: `mkstemp` instead of predictable filenames

In POSIX C, `mkstemp` takes a template ending in `XXXXXX`, creates a new file, and returns a **file descriptor**.

~~~c
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int main(void) {
    char pattern[] = "/trusted/private/tmp/data-XXXXXX";
    int fd = mkstemp(pattern);

    if (fd == -1) {
        perror("mkstemp");
        return 1;
    }

    const char payload[] = "demo";
    ssize_t written = write(fd, payload, strlen(payload));
    if (written < 0) {
        perror("write");
    }

    if (close(fd) != 0) {
        perror("close");
    }
    if (unlink(pattern) != 0) {
        perror("unlink");
    }

    return written == (ssize_t)strlen(payload) ? 0 : 1;
}
~~~

This snippet is illustrative, assuming the root exists with safe permissions. Production code must handle **partial writes**, `EINTR`, close/unlink errors, filesystem permissions, and every cleanup path. Crucially, `mkstemp` **creates the file more safely** than calling `tmpnam` to obtain a name and opening it afterward.

### 16.1. `O_TMPFILE` where appropriate

On supported Linux systems and filesystems, `O_TMPFILE` creates an **unnamed file in a directory**, avoiding certain name-based races. However, it is not portable across all OSes/filesystems, and publishing the file later requires specific APIs/semantics. Use only when the team understands support and lifecycle requirements.

## 17. Windows: `TEMP`, ACLs, and share/delete semantics

On Windows, temporary files typically involve `TEMP`/`TMP` or OS APIs. Key differences to understand:

- Paths include drive letters, UNC shares, and special forms.
- Backslash `\` is standard; runtime path APIs handle several variants.
- Effective permissions rely on **ACLs**, accounts, and inheritance.
- Open files may resist deletion or renaming if handles lack appropriate sharing flags.
- Filenames are case-insensitive in many configurations, depending on the filesystem.
- Reserved names and alternate data streams apply in certain contexts.
- Path length limits and filesystem policies depend on configuration.
- `TemporaryDirectory`/`NamedTemporaryFile` can exhibit **reopen/delete behavior** different from POSIX.

### 17.1. Do not hardcode `/tmp` when cross-platform support is needed

Python or Node apps should use runtime temp APIs and a **deployment-chosen private root**. Never assume `/tmp` exists on Windows.

### 17.2. Temp environment variables are not absolute trust sources

In privileged processes, never let callers alter temp roots via HTTP input or environment injection. Even with `os.tmpdir()`, `tempfile.gettempdir()`, or equivalents, audit **who can configure the environment and the permissions of the chosen directory**.

### 17.3. Test actual access permissions

Do not merely assert numeric POSIX mode bits on Windows. Run integration tests under a lower-privileged account to confirm workspace files cannot be read or modified by unauthorized identities.

## 18. Path traversal: never use uploaded filenames as temporary paths

Another common bug:

~~~python
# UNSAFE: name comes from multipart upload.
dest = Path(private_work_dir) / uploaded_filename
dest.write_bytes(content)
~~~

`uploaded_filename` can contain relative paths, separators, absolute paths, or colliding names. `Path(...) / uploaded_filename` does not turn it into a **safe basename**.

### 18.1. Client filenames are metadata only

Good design:

~~~text
User upload:
    original_filename = "report.xlsx"

Backend:
    upload_id = server-generated identifier
    temp workspace = securely created
    temp filename = fixed "input.bin" or randomly generated name
    original_filename = separately validated metadata
~~~

When displaying the original filename:

- Use it strictly for UI metadata after validation/encoding.
- Never use it as a directory, executable, or arbitrary URL.
- Enforce length, control-character, and path-separator limits per policy.
- Define Unicode normalization and name-equivalence rules.
- Never trust extensions as proof of content type.
- Use contextual escaping when rendering in HTML.

### 18.2. Basename extraction is not a complete solution

`os.path.basename` or `path.basename` extracts the final component under the running platform's semantics, yet is not a **complete filesystem access control**. If inputs arrive from another OS or carry separators unrecognized on the running platform, an explicit path contract is needed.

Best practice is **never using uploaded filenames to create real filenames**. Keep the original name as metadata and generate independent storage IDs/temporary names.

## 19. Canonicalization and checking containment under a root directory

A common technique is normalizing/resolving paths and comparing against root. This helps when **business logic genuinely requires relative paths**, yet its limits must be understood.

~~~python
# Illustrates resolved-path check only:
from pathlib import Path

root = Path("/trusted/workspace").resolve()
candidate = (root / "subdir" / "file.bin").resolve()

if root not in candidate.parents and candidate != root:
    raise ValueError("Outside allowed root")
~~~

This prevents some path traversal forms against the **filesystem state at resolution time**. However, it **does not create an immutable binding** between the checked path and the opened file: if directories can be swapped by another actor afterward, TOCTOU remains.

### 19.1. Never use string `startswith` for path containment

~~~python
# ANTI-PATTERN:
if str(candidate).startswith(str(root)):
    open(candidate)
~~~

For example, `/trusted/workspace-other` also starts with the string `/trusted/workspace` yet does not lie inside the target directory. Use path-aware APIs, and where attackers can mutate namespaces, use directory-handle-based opens and ownership policies.

### 19.2. Over-normalizing manually can create mismatches

Symlink resolution, Unicode normalization, case folding, URL percent-decoding, and filesystem paths each have **different rules**. Never reuse one generic `sanitizePath` function across URLs, Windows paths, POSIX paths, and HTML.

## 20. Temporary filenames are not capability tokens

A randomly named path may be hard to guess, yet:

- Users with directory listing rights can observe the name.
- Process logs might accidentally record the path.
- Paths can leak in error stack traces.
- Broad-privilege OS users can still access it.
- A download endpoint accepting client paths can cause path traversal/IDOR.

**Never use a temp path as an authorization mechanism.** When users must download results, issue **asset IDs or opaque job IDs** backed by permission checks rather than accepting arbitrary temp paths from clients.

### 20.1. Proper mapping between jobs and temp objects

~~~text
Authenticated actor -> job_id
                         |
                         v
              Backend authorization
                         |
                         v
             Internal temp workspace
                         |
                         v
            Result artifact / storage ID
~~~

Across layers, `job_id` is the business identifier, while the filesystem path remains a server-controlled internal detail.

## 21. Temp files and OS command injection: two separate boundaries

Tools such as image converters or PDF renderers accept file paths via command-line arguments. **Two simultaneous bugs** can happen:

1. Unsafe temp path creation: symlinks/collisions/permissions.
2. Temp path concatenated into a shell string: command injection or argument injection.

Anti-pattern:

~~~python
# UNSAFE: raw filename becomes shell source.
command = "converter " + user_filename + " " + output_path
os.system(command)
~~~

Better, when the tool is permitted:

~~~python
import subprocess

def convert_file(input_path: str, output_path: str):
    subprocess.run(
        [
            "/usr/local/bin/converter",
            "--input", input_path,
            "--output", output_path,
        ],
        check=True,
        shell=False,
        timeout=30,
    )
~~~

This illustrates **argv-based invocation**, not a claim that a hypothetical `converter` binary exists or supports `--input`/`--output`. Verify the real tool's documentation, constrain arguments, set clean environment/`cwd`, and prevent argument injection with appropriate options.

**`shell=False` does not make a temp path automatically safe.** A tool can still read/write unintended files if paths or directories are attacker-controlled.

### 21.1. Constraining external content-processing tools

When converters/parsers handle untrusted files, enforce:

- Low-privilege runtime/sandbox.
- Fixed input/output directories.
- CPU/memory/time/file-count quotas.
- No network access unless functionally required.
- No writing into another tenant's workspace.
- Disallow opening paths outside directories or using arbitrary resource loaders.
- Validate outputs per contract rather than blindly trusting exit codes/output files.

## 22. "Safe temp path" does not mean "safe content"

A file created with random naming and proper permissions **can still hold malicious data**:

- Archives with path traversal in entry names.
- Spoofed formats or polyglots.
- SVG/HTML carrying active content when rendered.
- Oversized files or decompression bombs.
- Symlink entries during archive extraction.
- Uploaded executables mistakenly invoked as scripts.
- Documents with macros/scripts/formulas.
- Videos/images exploiting parser bugs.

**Path safety** and **content parsing safety** are two distinct defense layers.

### 22.1. Extracting archives into temporary directories

When extracting, never assume a private workspace root alone suffices. **Archive entry names** can carry `../` or absolute paths; archive formats can also include symbolic links and file metadata.

Defenses required:

1. Use extraction libraries with **safe extraction** controls or manually enforce entry paths and types.
2. Prevent entries from escaping root when creating files.
3. Never arbitrarily follow symlinks from archives.
4. Bound entry count, total uncompressed bytes, nesting depth, and processing time.
5. Prevent overwriting sensitive internal paths.
6. Run parsers/extractors with low privileges on untrusted data.
7. Verify outputs before publishing.

**A `0700` temporary directory does not by itself block Zip Slip/path traversal during archive extraction.**

## 23. File handles: reducing name re-resolution

When APIs support **file descriptors/handles** directly, reopening paths can be avoided, shrinking the chance an entry gets swapped mid-step.

Example:

~~~python
import tempfile

with tempfile.TemporaryFile("w+b") as f:
    f.write(b"preview")
    f.seek(0)
    data = f.read()
~~~

The application works on the opened handle without needing an input path. This is especially effective when **no external tool demands a path**.

### 23.1. Handles are not unlimited capabilities

If an untrusted process can access descriptors or shares the service's identity, risk remains. Never pass file descriptors or paths arbitrarily to higher-privilege processes. Scope read/write rights on handles, IPC-transferred handles, and receiving process lifetimes.

### 23.2. Reopening paths when required: protect the namespace

If an external API accepts only file paths, use a private workspace where other actors cannot swap entries in the meantime. When handling shared/untrusted directories, use directory-handle open APIs and no-follow policies as supported by the OS and libraries.

## 24. Atomic publishing: from temp file to official artifact

Tasks often write a **temporary copy** before replacing the official file so clients never observe partially written output.

~~~text
Create temp file
  -> Write all data
  -> Flush/fsync when required
  -> Validate output
  -> Publish/rename into destination
~~~

However, **atomic rename** and **no-overwrite semantics** are distinct requirements.

- Some rename/replace APIs **overwrite destinations** if they already exist.
- Renames may not be atomic **across different filesystems**.
- Directory permissions, symlinks, and path resolution still require protection.
- For crash durability, `fsync` on both file and parent directory plays OS/filesystem-specific roles.
- If the destination belongs to another tenant, an atomic rename is still an **unauthorized write**.
- Object storage has different semantics from filesystem renames.

### 24.1. Never call `os.replace` on a user-chosen destination

~~~python
# ANTI-PATTERN if user controls destination_path:
os.replace(temp_path, user_supplied_destination)
~~~

`os.replace` can overwrite an existing file under platform semantics. It does not check whether the actor is permitted to overwrite the target.

### 24.2. Better publishing design

1. Server determines the **authorized destination** from object ID and actor/tenant.
2. Create temp files inside storage/workspaces meeting atomicity requirements.
3. Write and validate output within resource limits.
4. Choose atomic replace or **atomic create-if-absent** per policy.
5. Handle filesystem errors, quotas, disk-full conditions, and cross-device renames.
6. Update metadata/index transactions consistently.
7. Remove temp artifacts after publish or rollback.
8. Run cleanup jobs for orphaned artifacts after crashes.

**Atomicity protects consistency**, not authorization, and does not inherently protect against attacker-controlled namespaces.

## 25. Cleanup: `finally` is necessary but insufficient

Temporary files often hold short-lived sensitive data. Failing to delete them can:

- Expose reports/private uploads if root permissions later change.
- Exhaust disk space or inodes.
- Retain data beyond retention policies.
- Confuse jobs after restarts.
- Cause subsequent batches to read stale data.
- Let attackers create many files to exhaust resources.

### 25.1. Cleanup on success and exceptions

Use context managers in Python, `try/finally` in Node/Java, and error-aware `defer` in Go. Never clean up only on the happy path.

### 25.2. When processes are killed or hosts crash

`finally` **may not run** if a process is forcefully killed, a node loses power, or containers stop abruptly. Production systems need:

- Workspace names/metadata tracking owner and creation timestamp.
- A job manager/periodic janitor removing orphaned workspaces by **TTL**.
- Policies confirming jobs are no longer running before deletion.
- Never letting janitors delete user-supplied raw paths.
- Filesystem quotas, disk monitoring, and alerting.
- Race controls between cleanup and active jobs.
- Retention and audit policies for sensitive data.

### 25.3. Never recursively delete untrusted paths

~~~javascript
// NEVER pass req.query.path into recursive delete.
await fs.rm(req.query.path, { recursive: true, force: true });
~~~

Cleanup operations run with server privileges, making **path traversal/symlink/authorization** bugs catastrophic. Delete only **application-created workspaces** with verified metadata/identities; when cleaning up by ID, resolve paths from a trusted job registry.

### 25.4. File deletion does not guarantee wiping every physical byte

Filesystem snapshots, backups, journaling, SSD wear leveling, and storage replication can retain copies. For high-sensitivity data, apply **encryption at rest, key lifecycle, retention/storage controls**, and environment-specific "secure deletion" assessments; `unlink` does not guarantee erasing every physical copy.

## 26. Multi-tenant isolation: one job, one workspace

Suppose a platform allows multiple customers to upload concurrently. Avoid:

~~~text
/shared/tmp/current-upload.bin
/shared/tmp/result.csv
~~~

If concurrent requests share one name, **cross-request overwrites** and data leaks can occur. Even when names aren't attacker-chosen, concurrency still causes bugs.

### 26.1. Recommended model

~~~text
Trusted private root
  |
  +-- tenant-independent random job workspace A
  |     +-- input.bin
  |     +-- output.bin
  |
  +-- tenant-independent random job workspace B
        +-- input.bin
        +-- output.bin
~~~

Workspace names are created via secure creation APIs and **not derived from predictable tenant IDs**. The job registry records actor/tenant/job ID, keeping filesystem paths internal.

### 26.2. Tenant permissions vs. service identity

If multiple tenants run under a single service account, POSIX `0700` separates the service from other OS users yet **does not isolate tenants inside the same process/identity**. Application-layer authorization, workspace ownership tracking, job isolation, and scoped task permissions are still required.

For high-risk workloads, consider **separate container/process identities**, mount namespaces, and per-tenant storage policies.

### 26.3. Output naming

Outputs can use literal `"result.pdf"` inside a unique workspace; every file inside the workdir need not have a random name. What matters is that the **workspace is private**, code owns that name, and no external actor can claim it.

## 27. Resource exhaustion and temporary files

An attacker can send numerous requests, each creating safely named temp files that trigger **disk exhaustion**.

Limits to apply:

| Resource | Control |
| --- | --- |
| Total upload bytes | Request size limits, streaming caps |
| Worker disk bytes | Filesystem quotas, free-space monitoring |
| Inodes / file count | Max files per job, directory quotas |
| Concurrent jobs | Bounded queues, admission control |
| Job lifetime | Deadlines + cancellation |
| Converter CPU/memory | Sandbox/container quotas |
| Compression/extraction results | Max expanded bytes/ratio/entries |
| Temp root capacity | Dedicated volume/quota, separated from sensitive system areas |
| Logs | Never log raw file data or secrets |
| Orphaned workspaces | TTL cleanup with ownership verification |

**Secure filename generation does not replace rate limiting or quotas.** Upload features require resource budgets from ingestion through cleanup.

## 28. Logging, error messages, and sensitive paths

Temporary paths can reveal deployment layout or link to users if named after personal data.

Never log:

~~~text
Full temp path + raw filename + token + private file contents
~~~

Prefer structured metadata:

~~~json
{
  "event": "temp_job_failed",
  "job_id": "job_123",
  "operation": "document_conversion",
  "stage": "parse",
  "error_code": "INVALID_DOCUMENT",
  "cleanup_attempted": true
}
~~~

**This log is illustrative**, not real data. `job_id` must be server-managed and does not by itself authorize reading files.

### 28.1. Log injection and path injection are separate sinks

User filenames can contain newlines, control chars, or HTML-like text. Logging raw filenames can break log structure; showing raw errors in dashboards via `innerHTML` can cause HTML injection. Always:

- Log only necessary metadata.
- Use structured logging with field encoding.
- Mask secrets and bound lengths.
- Render text in UIs via safe text binding.
- Never expose internal absolute paths in public errors.

## 29. Unit testing: required and forbidden behaviors

A test suite for safe temporary paths should verify:

| Scenario | Expectation |
| --- | --- |
| Creating two consecutive temp files | Distinct paths/handles, both already exist upon return |
| Two concurrent jobs | Separate workspaces |
| Duplicate filename | Exclusive create errors, no overwrite |
| User filename with `../` | Never influences internal temp path |
| User filename as absolute path | Cannot override trusted root |
| Symlink at target name | Not followed during exclusive create on supporting filesystems |
| File with sensitive content | Accessible only to authorized identities |
| POSIX private directory | Permissions match contract |
| Windows ACLs | Out-of-scope accounts cannot read/write |
| Write exception | Handle closed and file/workspace cleaned up |
| Job timeout/cancel | Workdir released or marked orphaned for cleanup |
| Process crash | Janitor cleans expired workspaces after ownership verification |
| Shared volume | Other tenants cannot interfere |
| Output publishing | Never overwrites unauthorized destinations |
| Cross-device rename | Handled via appropriate error/fallback |
| Full disk/quota | Controlled error and cleanup |
| Malicious archive entry | Extraction never escapes root |
| Logs/errors | Leak no raw paths/secrets |
| High concurrency | Resource/job limits hold |
| Container restart | Stale artifacts never mistaken for new job's files |

### 29.1. Never test by touching real sensitive files

When testing symlinks or path traversal, create a **sandbox test directory** and harmless dummy target files inside it. Never target critical system paths or overwrite real files to demonstrate a bug.

## 30. Python pytest: verifying workspace creation and cleanup

Example using pytest's `tmp_path` as an isolated test root:

~~~python
from pathlib import Path
import tempfile
import pytest

def create_job_workspace(trusted_root: Path):
    return tempfile.TemporaryDirectory(
        prefix="job-",
        dir=str(trusted_root),
    )

def test_two_jobs_have_distinct_directories(tmp_path):
    with create_job_workspace(tmp_path) as work1:
        with create_job_workspace(tmp_path) as work2:
            assert work1 != work2
            assert Path(work1).is_dir()
            assert Path(work2).is_dir()

    assert not Path(work1).exists()
    assert not Path(work2).exists()

def test_exclusive_create_does_not_overwrite(tmp_path):
    with create_job_workspace(tmp_path) as work:
        file_path = Path(work) / "input.bin"
        with file_path.open("xb") as handle:
            handle.write(b"first")

        with pytest.raises(FileExistsError):
            with file_path.open("xb"):
                pass

        assert file_path.read_bytes() == b"first"

def test_user_filename_does_not_choose_path(tmp_path):
    original_filename = "../other-tenant/report.csv"

    with create_job_workspace(tmp_path) as work:
        # original_filename is metadata only and never enters path.
        path = Path(work) / "input.bin"
        path.write_bytes(b"demo")

        assert path.parent == Path(work)
        assert "other-tenant" not in str(path)
        assert original_filename != path.name

def test_cleanup_runs_after_exception(tmp_path):
    holder = {}

    with pytest.raises(RuntimeError):
        with create_job_workspace(tmp_path) as work:
            holder["path"] = Path(work)
            (Path(work) / "input.bin").write_bytes(b"data")
            raise RuntimeError("converter failed")

    assert not holder["path"].exists()
~~~

**These tests verify only tempdir workflow behavior in a sandbox**; they do not replace checking deployment OS permissions/ACLs, post-crash cleanup, or protections against same-privilege filesystem tampering.

### 30.1. Testing existence differs from testing access permissions

`Path(work).exists()` checks directory existence, not privacy. On POSIX, you can assert permission bits where supported, yet full boundary verification requires **testing access from another account** or auditing ACLs/mount policies.

### 30.2. Race tests

Avoid infinite flaky race loops in CI. Test exclusive creation and API semantics first; if simulating concurrency, run bounded tasks in a controlled workspace asserting zero overwrites. OS-specific symlink/hardlink tests must run in authorized environments without touching real system paths.

## 31. Integration testing when using external tools

When tasks invoke image converters, PDF renderers, or archive extractors, testing `TemporaryDirectory` alone is insufficient.

Assert:

1. Input files are written inside a dedicated workdir.
2. Commands use fixed executables and argv; never concatenate user filenames into shells.
3. Input paths cannot inject user flags/options.
4. Tools cannot write outside the output directory per policy.
5. Invalid input types fail cleanly without publishing partial files.
6. Outputs match required MIME/content/size rules.
7. Process timeouts terminate children and clean up descendants.
8. Workspaces clean up when converters fail.
9. Concurrent tenants never share filenames/dirs.
10. Published artifacts are accessible only to authorized actors/tenants.
11. Temp areas are never served through public static web roots.
12. Logs/stack traces never leak internal temp paths or sensitive data.

## 32. Case study: multi-tenant PDF report rendering pipeline

Suppose a management system lets Tenant A and Tenant B concurrently export reports. The feature creates a temporary CSV, runs a converter, and publishes a PDF.

### 32.1. Initial flawed design

~~~python
# ANTI-PATTERN: client-chosen name, shared directory.
temp_csv = "/tmp/" + request_data["filename"] + ".csv"
temp_pdf = "/tmp/" + request_data["filename"] + ".pdf"

with open(temp_csv, "wb") as out:
    out.write(csv_bytes)

subprocess.run("csv-to-pdf " + temp_csv + " " + temp_pdf,
               shell=True)

return send_file(temp_pdf)
~~~

Issues:

- Path traversal if `filename` carries separators/path components.
- Predictable names or collisions across jobs.
- File writes can overwrite or follow symlinks.
- Shell command injection or argument injection.
- No auth/tenant ownership on artifacts.
- No timeout/CPU/disk limits.
- No cleanup on errors.
- Result file can be altered by another task prior to download.
- Temp path handed to web/download layer without clear boundaries.

### 32.2. Safer design

API accepts only:

~~~json
{
  "report_id": "rpt_123",
  "format": "pdf"
}
~~~

Backend:

1. Authenticate actor; verify `report_id` belongs to tenant and role.
2. Create **server-side job ID** and task quotas.
3. Create a **private temporary directory** via an atomic API.
4. Write `input.csv` with a code-defined filename and exclusive create.
5. Invoke the trusted converter via an argv array with code-managed working directory and output path.
6. Run converter inside a low-privilege sandbox; enforce CPU/memory/time/file-size caps.
7. Validate output PDF before publishing.
8. Store artifact in official storage keyed by **object ID/owner**, never exposing temp paths as URLs.
9. Download endpoint checks permissions on every retrieval.
10. Clean up workspace in `finally` and via an orphan janitor if the worker crashes.

### 32.3. Data flow

~~~mermaid
flowchart TD
    A["Tenant request: report_id"] --> B["Authenticate + ACL"]
    B --> C["Job registry + quota"]
    C --> D["Secure TemporaryDirectory<br/>under private root"]
    D --> E["input.csv with exclusive create"]
    E --> F["Converter argv + sandbox"]
    F --> G["Validate PDF + size"]
    G --> H["Authorized permanent artifact ID"]
    H --> I["Download endpoint checks permissions"]
    D --> J["Cleanup finally / orphan janitor"]
    F --> J
    G --> J
~~~

### 32.4. Acceptance criteria

- Tenant A cannot access Tenant B's content.
- Concurrent jobs never experience filename collisions.
- Inputs containing `../...` cannot alter temp paths.
- No shell injection via filenames.
- Symlinks/collisions in untrusted directories cannot redirect outputs.
- Temp files have restrictive permissions and are never served by static web servers.
- Converter timeouts or crashes leave no unbounded data behind.
- Outputs are published only after validation.
- Download authorization never relies on temp name secrecy.
- Job states are audited without logging secrets.

## 33. Common misconceptions

**"Just adding a random suffix is enough."** No. You still need atomic creation, permissions, trusted parent directories, and cleanup.

**"Using timestamps/PIDs rarely collides."** Does not guarantee uniqueness or prevent pre-creation; also predictable.

**"`/tmp` has the sticky bit so all operations are safe."** No. Sticky bits do not replace file permissions, symlink policies, or atomic creation.

**"Checked `not exists`, so opening for write is safe."** No. TOCTOU exists between check and open.

**"`realpath` definitely stops symlink attacks."** Not if attackers can still swap entries after the check.

**"`O_NOFOLLOW` blocks every symlink in the path."** Normally it applies only to the final component per OS semantics; parent components require separate control.

**"`chmod 0600` after writing is enough."** No. Permissions should be restrictive at creation, and the opened path must already refer to the right object.

**"Python's `tempfile.mktemp` is a standard temp API so it's safe."** It creates only a name, not a file, leaving a race; use `mkstemp`/`TemporaryFile`.

**"`NamedTemporaryFile` reopens and deletes identically on POSIX and Windows."** No. Consider share/delete semantics and API/version differences.

**"With a private directory, `../` in uploaded names doesn't matter."** No. Passing user path components into open/extract still causes path traversal.

**"Windows mode `0o600` equals POSIX `0600`."** No. Windows ACLs govern effective permissions.

**"Symlinks are the only link type to worry about."** No. Hard links, mounts, directory swaps, and privileges also matter.

**"A randomly named temp file grants download rights."** No. Authorization per actor/tenant/resource is still required.

**"`TemporaryDirectory` cleans up everything after a crash."** No. Context managers/`finally` may not run if the process is killed or power fails.

**"`fs.rm(recursive)` works fine on any user-supplied path."** No. That primitive is dangerous; delete only app-created/verified workspaces.

**"Atomic rename means no other file is overwritten."** No. Many rename/replace APIs overwrite by default; explicit no-overwrite semantics are required.

**"A safe temp path means uploaded content is safe."** No. Parser bugs, Zip Slip, content types, and resource exhaustion are separate risks.

**"`shell=False` solves all path risks."** No. It separates argv from shells, yet tools still take paths/options and can access unintended files.

**"Container temp filesystems isolate every tenant automatically."** No. Shared volumes, service identities, and mounts can expose shared areas.

**"Deleting files with unlink wipes every physical copy."** No. Snapshots, backups, and SSD/storage semantics can retain data.

## 34. Code review checklist for Safe temporary paths

1. Why is a filesystem temp file needed? Can bounded streaming/in-memory processing work instead?
2. Is the temp root chosen from **trusted deployment config**, never requests/CMS?
3. Are root ownership/ACLs/permissions verified on the actual target OS?
4. Are **secure temp-creation APIs** used instead of predictable names?
5. Are `mktemp`/`tmpnam` or timestamps/PIDs used anywhere to build filenames?
6. Is there any check-then-create using `exists` then `open("w")`?
7. Does file creation use exclusive creation when needed with no overwrite?
8. Are initial permissions `0600`/`0700` or equivalent ACLs?
9. Is there an isolated temporary directory per job/tenant operation?
10. Do user/upload names enter absolute paths, prefixes, output paths, or extractors?
11. Are original filenames stored **strictly as metadata**, never filesystem locations?
12. Are symlinks/hardlinks/TOCTOU risks addressed if root or parents are writable by others?
13. Is string `startswith` misused instead of path-aware containment?
14. If untrusted paths must be handled, are directory handles/no-follow semantics used?
15. Are file descriptors/handles retained instead of unnecessarily reopening paths?
16. Do external converters run via argv without shell interpolation?
17. Can temp files be read/modified by less-trusted processes while converters run?
18. Do uploads/extracted archives enforce safe extraction and type/size/entry limits?
19. Are disk, inode, CPU/memory, file count, timeout, and concurrency quotas enforced?
20. Is cleanup executed on success, validation errors, process errors, and timeouts?
21. Is there post-crash orphan cleanup verifying job ownership and TTL?
22. Is recursive deletion ever called on user-supplied or unverified paths?
23. During publishing, do atomicity/durability/no-overwrite semantics match requirements?
24. Are destinations decided via actor/tenant authorization?
25. Are cross-filesystem renames, disk-full conditions, and partial writes handled?
26. Could the temp root be exposed by a static web server or backup pipeline?
27. Do logs/errors avoid leaking absolute paths, secrets, or raw user filenames?
28. Are POSIX permissions and Windows ACLs tested if cross-platform?
29. Are concurrency, path collisions, sandboxed symlinks, and cleanup tested?
30. After OS/storage/container runtime updates, are boundary regression tests re-run?

## 35. Practice exercises

### Exercise 1 — Temp name by request ID

A service writes `/tmp/upload-{request_id}.bin` and opens it with `open("wb")`.

**Task:** Identify risks regarding predictable names, collisions, symlinks, permissions, and TOCTOU. Rewrite using `tempfile.TemporaryDirectory` or `mkstemp` with a trusted root.

### Exercise 2 — Exclusive create

A developer writes `if not exists: open(path, "wb")`.

**Task:** Explain the race window; replace with atomic exclusive creation and test that an existing file is not overwritten.

### Exercise 3 — Uploaded filename

A user submits original filename `../../other-tenant/result.pdf`.

**Task:** Explain why `Path(workdir)/filename` is unsafe. Design separate metadata and a server-generated internal temp filename.

### Exercise 4 — Windows and POSIX

A system runs on Linux and Windows, using temp files to hold secret tokens for a few seconds.

**Task:** Describe POSIX `0600`/`0700` vs. Windows ACLs, differing `NamedTemporaryFile` reopen/delete behavior, and integration tests using a low-privilege account.

### Exercise 5 — Archive extraction

The backend extracts an archive into a private `TemporaryDirectory`.

**Task:** Explain why a private directory does not automatically prevent archive entry path traversal, symlink entries, or decompression bombs; propose safe extraction and quotas.

### Exercise 6 — Cleanup after crash

A worker is killed so `finally` does not run, leaving thousands of temporary directories behind.

**Task:** Design a janitor using a job registry, TTL, ownership, active-job verification, log metrics, and quotas; explain why recursive deletion must never take a request-supplied path.

### Exercise 7 — Atomic publish

A job renders a PDF to temp and calls `os.replace(temp, destination)` where `destination` is client-chosen.

**Task:** Separate atomicity from authorization; design object IDs/approved destinations and create-if-absent or authorized-overwrite rules.

### Exercise 8 — Multi-tenant converter

Tenants A and B run the same converter under one service account.

**Task:** Design private per-job workspaces, fixed argv, sandboxes, file read permissions, output checks, no cross-tenant access, and concurrency testing.

## 36. Summary

**Safe temporary paths** are a vital part of injection prevention and filesystem defense: an externally chosen filename string can inadvertently turn into a **directive selecting objects to read, write, replace, execute, or delete**. Common flaws include predictable names, check-then-create races, symlink following, path traversal, broken permissions, and uncontrolled cleanup.

The primary defensive pattern is **creating temp files/directories via dedicated atomic-creation APIs**, using a **private trusted root**, **restrictive permissions from creation**, and preferring **file handles** over repeatedly re-resolving names. When original filenames come from users, treat them strictly as **metadata**, not filesystem paths. When multiple files are needed, use a **dedicated workspace per job** with code-controlled internal filenames.

Safe temporary paths must still pair with **content validation, parser sandboxes, quotas, tenant authorization, command/argument safety, atomic publishing, and crash-resilient cleanup**. A temp path is not a capability token; unlinking a file does not always wipe every physical copy. The module-wide principle holds: **never grant untrusted data authority to decide syntax, boundaries, or objects acted upon by privileged systems**.
