# Path canonicalization: Context-aware path normalization to prevent traversal and unauthorized file access

## 1. Why is a path not just a string?

An application may receive a document name, image code, report path, uploaded filename, folder name, or an entry inside a ZIP file. This data is often converted into a filesystem path:

```text
/srv/app/documents/report.pdf
```

The problem is that `/`, `\`, `.`, `..`, drive letters, symbolic links, and filesystem rules carry **structural meaning**. If an application lets a user supply a path segment and concatenates it directly onto a root directory, the input can alter **which actual file is opened**, not just a display name.

Illustrative example:

```python
# UNSAFE when requested_name comes from HTTP.
from pathlib import Path

ROOT = Path("/srv/app/reports")
candidate = ROOT / requested_name
payload = candidate.read_bytes()
```

With input containing `../`, that join does not mean "read only inside `reports`." Once the path is resolved by the operating system, the `..` component can direct access outside the intended directory. Even when `..` is blocked as a string, a **symbolic link** inside root can still point elsewhere.

**Path canonicalization** is the process of bringing a path to a determined representation according to the **semantics of the path-resolution environment**. It typically includes handling `.`, `..`, separators, absolute/relative paths, and, when required, **resolving symbolic links or reparse points**.

However, one critical point:

> **Canonicalization does not automatically guarantee authorization or immunity to race conditions.** A precisely resolved path can still point to a file the caller is not permitted to view; and checking a path before opening later can still have the object swapped via a symlink or rename.

This lesson belongs to the **Files and paths** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module explores injection vulnerabilities when untrusted data is interpreted as commands, queries, or execution syntax in SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, while presenting parameterization, output encoding, testing, and context-aware defense. In this lesson, the **sink** is the **filesystem path resolver** and APIs performing read, write, delete, extract, move, or file download operations.

### Learning objectives

After this lesson, learners can:

1. Distinguish **lexical normalization**, **canonical path resolution**, URL decoding, and **path containment** checks.
2. Explain path traversal via `..`, absolute paths, symlinks/junctions, differing separators, and encoding forms.
3. Understand why string `startsWith`, standalone `normalize`, or banning two dots are not complete solutions.
4. Apply the **resource ID → metadata → authorized storage key** model instead of accepting arbitrary filesystem paths.
5. Use `Path.resolve`/`realpath` to inspect **existing files** and explicitly state **TOCTOU** limitations.
6. Understand how **directory file descriptors + descriptor-relative open** or root-confined APIs reduce symlink race risks.
7. Account for differences across POSIX/Linux, Windows, UNC, NTFS alternate data streams, and archive extraction operations.
8. Design safe upload/download/file-write flows with authorization, byte quotas, file type checks, and testing.
9. Combine path checks with least-privilege filesystem permissions, sandboxes, logging, and output rules at downstream sinks.

## 2. Core model: lexical path differs from actual file

A **path string** consists of characters that the application or filesystem API will interpret. Yet that string does not necessarily uniquely identify a single object on disk.

POSIX example:

```text
/srv/app/reports/2026/../2025/q4.pdf
```

Lexical normalization can collapse this to:

```text
/srv/app/reports/2025/q4.pdf
```

Whereas when `/srv/app/reports/current` is a symlink, the expression:

```text
/srv/app/reports/current/q4.pdf
```

can be routed by the filesystem resolver to another directory depending on **the symlink's target**. Meanwhile, two very similar-looking strings can point to different files due to **case sensitivity**, mount points, junctions, or differing Unicode rules.

### 2.1. Four concepts easily confused

| Concept | What does it do? | What does it not guarantee? |
| --- | --- | --- |
| **Lexical normalization** | Handles separators, `.`, some `..` on the path string | Does not necessarily query filesystem/symlinks |
| **Canonical path resolution** | Resolves against current filesystem, possibly following symlinks | Does not grant permission; subject to TOCTOU after check |
| **Containment validation** | Checks whether path/object belongs to intended root | Does not ensure user has permission on files inside root |
| **Authorization** | Checks subject/action/resource/tenant | Does not inherently prevent traversal or symlink swaps |
| **Descriptor-relative open** | Accesses relative to an already-opened directory handle | Still requires symlink, file type, mount, and permission policies |
| **URL canonicalization** | Parses/serializes URLs per URL rules | Not filesystem canonicalization |

For example, `path.normalize`, `os.path.normpath`, or `Path.normalize()` (depending on language) are usually **lexical operations**. `realpath` or `Path.resolve` can resolve symbolic links against the filesystem. One cannot substitute for the other merely because both are commonly called "path normalization."

### 2.2. There is no single universal canonical path

Results depend on:
- Operating system (POSIX, Windows, macOS).
- Filesystem (case-sensitive, case-insensitive, Unicode normalization).
- Mount points, symlinks, reparse points, and bind mounts.
- Current working directory or configured root.
- Process privileges, whether the file already exists or not.
- How URLs/routers/middleware decode before passing the path to the filesystem.
- Downstream operations: `open`, `rename`, `unlink`, `stat`, `extract`, `exec`.

Therefore, **never normalize a string using Windows rules and treat it as verified for Linux**, or vice versa.

## 3. Path traversal and `..` representations

Suppose a service may only read reports under:

```text
/srv/app/reports/
```

The client supplies a relative name:

```text
2026/january.pdf
```

The application joins:

```text
/srv/app/reports/2026/january.pdf
```

But if the user supplies:

```text
../private/example.txt
```

the final path may resolve to a location **no longer beneath reports**. This is **path traversal** (often called directory traversal).

Related forms:

- `../` and multiple `../` segments.
- `./` or repeated separators.
- Absolute paths overriding or replacing the root.
- `\` on Windows and in layers that accept both separators.
- URL-encoded forms such as `%2e%2e` or `%2f` after decoding.
- Inputs decoded multiple times by proxies/frameworks/applications.
- Symbolic links, junctions, or filesystem aliasing mechanisms.
- Archive entries pointing outside the extraction directory.

**A single dangerous character need not appear literally in the raw request.** What matters is **which object the final sink interprets the path as**.

### 3.1. Two attack patterns to separate

**Pattern A — Lexical traversal:** the client uses components like `..` or absolute paths to change the path.

**Pattern B — Filesystem indirection:** the client picks a path that appears inside root, while a symlink/junction/mount points elsewhere.

Blocking the characters `..` only partially mitigates Pattern A; it does nothing for Pattern B.

## 4. Why checking strings with `startsWith` is wrong

An anti-pattern:

```python
root = "/srv/app/reports"
target = "/srv/app/reports-private/secret.txt"

if target.startswith(root):
    # Wrong: this does not prove target is beneath root.
    allow()
```

The string `/srv/app/reports-private` shares a prefix with `/srv/app/reports` yet **is not a subdirectory**.

This is a **path segment** boundary problem, not a character prefix problem.

Similarly, appending a `/` after root and using string prefix matching can reduce some false positives, yet still fails to handle **symlinks, normalization, filesystem-specific paths, Windows case handling, or races**.

**Use path-aware APIs** such as `Path.relative_to` after policy-compliant resolution, `os.path.commonpath` on canonical paths, or properly checked `path.relative`. Even path-segment checks remain only a **snapshot** before opening the file.

### 4.1. `commonprefix` is not `commonpath`

Python:

```python
import os

a = "/srv/app/reports"
b = "/srv/app/reports-private/demo.txt"

print(os.path.commonprefix([a, b]))
# Can return "/srv/app/reports": character prefix.

print(os.path.commonpath([a, b]))
# Returns common ancestor path, e.g. "/srv/app".
```

`os.path.commonprefix` operates character-by-character. `os.path.commonpath` operates on path components.

However, `commonpath` does not automatically **resolve symlinks**. To check an existing filesystem object, decide the symlink policy and resolve beforehand with an appropriate API. When root and candidate lie on different drives on Windows, `commonpath` can raise an error; never treat that error as "permitted."

## 5. Defense order: parse → canonicalize → containment → access

Conceptual model:

```mermaid
flowchart TD
    A["HTTP/upload/archive/DB path input"] --> B["Decode per exact input format"]
    B --> C["Validate path schema or resource ID"]
    C --> D{"Does app need arbitrary filesystem paths?"}
    D -->|"No"| E["Resource ID -> lookup authorized metadata"]
    D -->|"Yes, relative and bounded"| F["OS-appropriate path normalization/resolution"]
    E --> G["Trusted root or directory handle"]
    F --> G
    G --> H["Containment and symlink policy"]
    H --> I["Open/operate via handle or root-confined API"]
    I --> J["fstat/type/size/quota + authorization"]
    J --> K["Read/write/return output safely"]
    L["Least privilege / mount policy / quotas"] --> I
```

**Key invariants:**

1. Users must not pick across the **entire filesystem namespace** when the business logic only needs a file ID.
2. Root directories and storage keys are determined by the server.
3. If a path is accepted as input, there must be a clear **syntax and symlink-behavior contract**.
4. Checks run on the **exact data representation the filesystem API receives**.
5. File access occurs through APIs that enforce root boundaries under attacker concurrency.
6. The server must check **resource permissions** independently of containment.
7. If a file can change during processing, hold an **opened file handle** rather than validating a name and reopening by name.
8. Archive extraction, file write, and delete operations need dedicated policies rather than reusing file-read helpers.

## 6. Lexical normalization: necessary but insufficient

Common lexical operations:
- Collapsing multiple `/` characters in some environments.
- Removing `.` segments.
- Reducing `dir/../` at the string level.
- Converting relative paths to absolute paths against a base directory.
- Normalizing separators per platform.

Node.js example:

```javascript
import path from "node:path";

const root = "/srv/app/reports";
const candidate = path.resolve(root, "2026", "..", "2025", "q4.pdf");

// path.resolve only computes a path from strings/OS path grammar.
// It does not check permissions, existence, or symlink targets.
```

Python example:

```python
import os

print(os.path.normpath("/srv/app/reports/2026/../2025/q4.pdf"))
# /srv/app/reports/2025/q4.pdf
```

**Why not stop here?** A path after `normalize` can still contain segments pointing through a **symlink** outside root, or be opened after an attacker swaps filesystem objects.

### 6.1. Non-existent paths

In upload/write flows, the target file may not exist yet. `realpath`/`resolve(strict=True)` normally require existing path components; `strict=False` or lexical normalize can yield an intended name, yet **cannot prove the future file will reside inside root at write time**.

For newly created files, **open the parent directory safely and create the file relative to the directory handle**, or use an equivalent root-confined API. Never "canonicalize a non-existent file" and assume race safety.

## 7. URL decoding is not filesystem canonicalization

A document download endpoint may receive a URL:

```text
GET /download?name=2026%2Fjanuary.pdf
```

The framework might percent-decode the query parameter to:

```text
2026/january.pdf
```

If the input has `%2e%2e`, `%2f`, or `%5c`, decoding can produce characters significant to a downstream path parser. Yet decoding behavior depends on **query, URL path, proxies, and frameworks**.

### 7.1. The "check first, decode later" mistake

```text
Raw HTTP parameter
    -> check absence of "../"
    -> URL decode
    -> filesystem open
```

If validation runs on raw bytes while the filesystem receives the decoded path, two layers interpret **two different strings**.

Correct approach:
1. Use the framework's request parser under a clear contract.
2. Decide whether the server accepts a **resource ID or a relative path**.
3. Validate the final parsed value before mapping it to a file.
4. Never arbitrarily decode again after validation.
5. Perform file operations through an access path enforcing root/symlink policies.

### 7.2. There is no "decode until no percent signs remain" rule

Example:

```text
Raw input:  %252e%252e%252f
Decode 1:   %2e%2e%2f
Decode 2:   ../
```

This illustrates **multi-layer decoding**, not a recommendation for the application to decode twice. In practice, enforce **one decoding contract** per format and prevent consumers from re-decoding. Across multiple proxies/adapters, test actual behavior and reject ambiguous input where appropriate.

### 7.3. URL paths and file paths are two different grammars

A URL uses slashes, schemes, queries, and fragments. Filesystems follow OS, root, and symlink rules. `new URL(...)` can normalize URL dot-segments, yet **does not prove a file lies inside a storage root**.

Do not use `encodeURIComponent` or HTML escaping as a filesystem path safety check. URL encoding preserves **URL structure**, not file-reading boundaries.

## 8. Unix/POSIX: symlinks and mount points

On POSIX, `/` separates path components; `.` is the current directory and `..` typically points to the parent. A symbolic link is a filesystem object holding a target path; when followed, path resolution can go elsewhere.

Example:

```text
/srv/app/reports/
    q4.pdf
    latest -> /srv/app/private/financial.pdf
```

A request for `latest` looks like a valid filename inside root. Yet if the file-open API **follows symlinks**, the final object can reside in `/srv/app/private`.

### 8.1. Symlinks in intermediate segments

It is not only the leaf file that can be risky:

```text
/srv/app/reports/current -> /srv/app/private
/srv/app/reports/current/report.pdf
```

If only the **final component** rejects symlinks, a symlink in a **parent component** can still redirect the path. For multi-level operations, policies must cover the entire resolution chain.

### 8.2. Hard links and mount points

- **Hard links** are multiple names pointing to the same inode; they require no symlink resolution. If an attacker can create a hard link to a file outside intended policy, lexical containment **cannot express content ownership**.
- **Mount points/bind mounts** can map a directory beneath root to another filesystem. A root boundary meaning "do not escape path" and a policy meaning "do not cross mounts" are **two different requirements**.
- Filesystem permissions, namespace/mount configuration, and hard-link creation privileges determine the impact.

A **root-confined path resolution** policy does not automatically guarantee all data beneath root belongs to the right tenant. Protecting private content requires **authorization bound to resource IDs/ACLs**.

## 9. TOCTOU: canonicalize then open can still race

**TOCTOU (Time of Check to Time of Use)** is the window between:
1. Checking that a path looks valid.
2. Using the path to open/write/delete the file.

In that window, an actor with directory write permissions can **swap symlinks, rename files, or alter directory entries**.

```text
t0: candidate.resolve() -> /srv/app/reports/allowed.txt
t1: verify candidate is within root
t2: attacker replaces allowed.txt or a parent with a symlink
t3: open(candidate) follows the new object
```

If reopened by path string at t3, the opened file can **differ from the object checked** at t0.

**Conclusion:** in directories subject to concurrent modification, checking `realpath` and then calling `open(original_path)` **is insufficient to eliminate symlink races**.

### 9.1. Holding the file descriptor of the opened object

Instead of validating a path and reopening that path, the system can:
- Open a **trusted root directory handle**.
- Traverse path components relative to that handle.
- Reject symlinks per policy, or use root-confined primitives that safely handle symlinks.
- Open the final file and inspect type/metadata on the **opened handle** (`fstat`).
- Read/write through the **same handle**, without re-looking up the filename.

This reduces object drift between check and use. It requires platform-specific APIs; `O_NOFOLLOW` on the **final component** does not protect parent symlinks if parents are resolved via path strings.

## 10. Python: `Path.resolve()` and point-in-time containment checks

For an application with a **trusted storage directory**, where no external actor modifies names/symlinks between check and open, `pathlib` can be used:

```python
from pathlib import Path

ROOT = Path("/srv/app/reports").resolve(strict=True)

def checked_existing_file(relative_name: str) -> Path:
    if type(relative_name) is not str or not relative_name:
        raise ValueError("Invalid path")

    candidate = (ROOT / relative_name).resolve(strict=True)

    # Path.is_relative_to checks by path components.
    if not candidate.is_relative_to(ROOT):
        raise PermissionError("Path outside allowed root")

    if not candidate.is_file():
        raise ValueError("Not a regular file")

    return candidate
```

What is right here:
- `resolve(strict=True)` resolves the path for an **existing** object, including symlinks per platform.
- `is_relative_to(ROOT)` checks **path components**, not character prefix matching.
- Files outside root after symlink resolution are rejected at check time.
- If the file does not exist, an error is raised; reject or handle via a separate file-creation policy.

**Essential limitation:** this function returns a **path string**, not an object lock. If an attacker can swap entries before `candidate.open()`, **TOCTOU still exists**. For system-managed stores writable only by the service account, risk is lower; for shared/upload/temp untrusted directories, stronger handle-based approaches are needed.

### 10.1. `Path.is_relative_to` does not resolve symlinks itself

`Path.is_relative_to` checks path relationships based on the lexical representation of two `Path` objects. Thus:

```python
# Do not use this alone to protect filesystem paths.
if (ROOT / user_path).is_relative_to(ROOT):
    allow()
```

A path containing a symlink inside root can still follow outside. If using `resolve` + `is_relative_to`, understand symlink policies and race limits.

### 10.2. Do not use `resolve(strict=False)` to validate future files

`strict=False` normalizes existing components while keeping non-existent ones. It is useful for computing expected paths, not as proof that a file created there **will not be redirected on open**.

For uploads, create files using APIs on a **held parent directory handle** with server-generated names.

## 11. Python on POSIX: traversing from a directory file descriptor

A stronger approach when the application only needs to **read regular files** and **forbids symlinks in every path component** is opening each segment relative to a directory handle.

Illustrative POSIX example supporting `dir_fd`, `O_DIRECTORY`, and `O_NOFOLLOW`:

```python
import os
import re
import stat

MAX_FILE_BYTES = 4 * 1024 * 1024
SEGMENT = re.compile(r"[A-Za-z0-9._-]{1,100}\Z")

def parse_relative_segments(value: object) -> list[str]:
    if type(value) is not str or not value or len(value) > 512:
        raise ValueError("Invalid relative file name")

    # API accepts POSIX-style relative names only; rejects Windows slashes,
    # absolute paths, or colon syntax. This rule is an application contract.
    if value.startswith("/") or "\\" in value or ":" in value:
        raise ValueError("Unsupported path syntax")

    parts = value.split("/")
    if (
        not parts or
        any(p in ("", ".", "..") or SEGMENT.fullmatch(p) is None
            for p in parts)
    ):
        raise ValueError("Invalid path segments")

    return parts

def read_regular_file_beneath(root_dir: str, user_relative: str) -> bytes:
    parts = parse_relative_segments(user_relative)

    root_flags = (
        os.O_RDONLY |
        os.O_DIRECTORY |
        os.O_CLOEXEC |
        os.O_NOFOLLOW
    )
    current_fd = os.open(root_dir, root_flags)

    try:
        for segment in parts[:-1]:
            next_fd = os.open(
                segment,
                root_flags,
                dir_fd=current_fd,
            )
            os.close(current_fd)
            current_fd = next_fd

        file_flags = (
            os.O_RDONLY |
            os.O_CLOEXEC |
            os.O_NOFOLLOW |
            os.O_NONBLOCK
        )
        file_fd = os.open(
            parts[-1],
            file_flags,
            dir_fd=current_fd,
        )

        with os.fdopen(file_fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Expected a regular file")
            if info.st_size > MAX_FILE_BYTES:
                raise ValueError("File too large")

            data = stream.read(MAX_FILE_BYTES + 1)
            if len(data) > MAX_FILE_BYTES:
                raise ValueError("File too large")
            return data
    finally:
        os.close(current_fd)
```

### 11.1. Why does this design differ from `resolve` then `open`?

- `parse_relative_segments` **disallows** `.`, `..`, empty segments, or out-of-contract separators.
- `os.open(root_dir, ...)` opens an anchor directory descriptor.
- Every parent segment is opened **relative to the previous descriptor** using `O_DIRECTORY | O_NOFOLLOW`.
- The final component is opened with `O_NOFOLLOW`, preventing **leaf symlink** following.
- `os.fstat` confirms the **already-opened object** is a regular file.
- `read(MAX_FILE_BYTES + 1)` also guards against the file growing after metadata was read.
- `O_NONBLOCK` prevents blocking if an entry is a FIFO before `fstat` rejects it. It **does not replace device file controls or sandboxing**.

Because parent directories are also held via descriptors, an external rename cannot easily inject a new path chain into the next open step like **validate then re-resolve by original name**.

### 11.2. Limitations to state explicitly

- This is illustrative **POSIX/Linux** code and does not run as-is on Windows; `dir_fd` and flags may be unsupported on other platforms.
- It intentionally **forbids all symlinks**, even valid symlinks staying within root. If internal symlinks must be allowed, use appropriate root-confined primitives.
- Root/ancestor paths when `os.open(root_dir)` is called must still be reliably managed; attackers must not be able to swap the root directory itself.
- **Filesystem permissions** are still needed to prevent other users from modifying the document store directly if policy forbids it.
- A regular file can still be a hard link or reside on a mount point; if policy forbids crossing mounts/hardlinks, add extra protections.
- A process granted read access across the whole system can still have other out-of-root paths elsewhere; **least privilege** is an essential defense.
- File size limits are not absolute read-time limits; timeouts and request/job quotas are needed.
- If the workflow parses text/encodings, apply appropriate validation after reading bytes.
- If root is swapped **before open time**, e.g., via OS attacker privileges, the root-trust problem remains unsolved.

**Important:** This API protects one kind of file read. Upload/write/delete/archive extraction need dedicated handle-based operations and are not automatically safe simply because this read function exists.

## 12. Linux `openat2`: enforcing path resolution constraints in the kernel

On Linux supporting `openat2(2)` (introduced in Linux 5.6), applications can instruct the kernel to enforce path resolution constraints relative to a directory file descriptor.

Commonly relevant flags:

| `openat2` flag | Conceptual meaning | When useful |
| --- | --- | --- |
| `RESOLVE_BENEATH` | Disallow path resolution escaping directory fd | Root-confined relative access |
| `RESOLVE_IN_ROOT` | Treat directory fd as temporary root for lookup | Alternative resolution-confinement mode |
| `RESOLVE_NO_SYMLINKS` | Forbid symlinks in resolved components | Policy forbids symlinks |
| `RESOLVE_NO_MAGICLINKS` | Forbid magic links such as certain `/proc` links | Defense in depth |
| `RESOLVE_NO_XDEV` | Do not cross mount points during path resolution | When policy forbids mount crossing |

**Linux-specific illustrative** example, omitting full error handling, permissions, and resource limits:

```c
#define _GNU_SOURCE
#include <fcntl.h>
#include <linux/openat2.h>
#include <sys/syscall.h>
#include <unistd.h>

int open_beneath_root(int root_fd, const char *relative_name) {
    struct open_how how = {
        .flags = O_RDONLY | O_CLOEXEC,
        .resolve =
            RESOLVE_BENEATH |
            RESOLVE_NO_SYMLINKS |
            RESOLVE_NO_MAGICLINKS
    };

    return (int)syscall(
        SYS_openat2,
        root_fd,
        relative_name,
        &how,
        sizeof(how)
    );
}
```

`root_fd` must point to an **already-opened trusted directory**. Calling code must verify:
- `relative_name` conforms to contract, never accepting arbitrary paths.
- Return codes and `errno`; **fail closed** if syscall/flags are unsupported.
- Type/size/permissions on the opened file descriptor.
- Authorization by resource ID, not just path checks.
- CPU/IO quotas and network/filesystem namespaces where needed.

**Do not treat `RESOLVE_BENEATH` and `RESOLVE_IN_ROOT` as flags to enable together by default.** They express two distinct policy modes with kernel-dependent combination rules and support; use the proper Linux API and test thoroughly.

### 12.1. If the application requires internal symlinks

Sometimes a symlink inside root points to another file **also inside root**. A root-confined policy can permit this using `RESOLVE_BENEATH` or `RESOLVE_IN_ROOT` when configured properly, instead of banning all symlinks.

However, decide explicitly:
- Are absolute symlinks permitted?
- Are magic links permitted?
- Is mount crossing permitted?
- Which resource/tenant owns the target file?
- Are kernel/platform support and negative tests adequate?

If symlinks are not needed, **forbidding symlinks** is simpler to review and less ambiguous.

## 13. Go: `filepath.Clean` vs. root-confined open mechanisms

In Go, `filepath.Clean` processes paths lexically. It does not verify symlinks or permissions.

```go
package example

import "path/filepath"

func CleanName(userInput string) string {
    return filepath.Clean(userInput)
}
```

This is **not** an anti-path-traversal function: `Clean("a/../../b")` can yield a name outside the intended structure, and symlinks can point to other objects.

### 13.1. Go `os.OpenRoot` (Go 1.24+)

Recent Go releases provide `os.OpenRoot` and the `Root` type to perform filesystem operations confined within a root directory.

```go
package storage

import (
    "errors"
    "io"
    "os"
    "regexp"
)

var safeName = regexp.MustCompile("^[A-Za-z0-9._-]{1,80}$")

func ReadReport(rootPath string, filename string) ([]byte, error) {
    if !safeName.MatchString(filename) ||
        filename == "." || filename == ".." {
        return nil, errors.New("invalid filename")
    }

    root, err := os.OpenRoot(rootPath)
    if err != nil {
        return nil, err
    }
    defer root.Close()

    file, err := root.Open(filename)
    if err != nil {
        return nil, err
    }
    defer file.Close()

    // Bound data read and check object type.
    st, err := file.Stat()
    if err != nil || !st.Mode().IsRegular() {
        return nil, errors.New("not a regular file")
    }

    const limit = 4 * 1024 * 1024
    if st.Size() > limit {
        return nil, errors.New("file too large")
    }

    data, err := io.ReadAll(io.LimitReader(file, limit+1))
    if err != nil || len(data) > limit {
        return nil, errors.New("file outside size policy")
    }
    return data, nil
}
```

**Scope:** this example uses a single filename segment and the Go version's root-confined API. Verify symlink behavior, mount points, and OS specifics, since "not escaping root" does not automatically mean "forbidding all symlinks." On older Go versions, `os.OpenRoot` is unavailable; use a verified equivalent mechanism or a root-confined library.

Root-confined open controls the filesystem namespace, yet **does not know which user owns the file**. Authorization and permissions remain separate.

## 14. Node.js: `path.resolve`, `fs.realpath`, and pre-open check limits

In Node.js:

- `path.resolve` and `path.normalize` operate primarily at the lexical path level.
- `fs.realpath`/`fs.promises.realpath` can resolve symlinks for existing files.
- `path.relative` helps verify path relationships by segments on the running platform.
- `fs.open` opens files, without inherently providing the same "root confined" model as a dedicated kernel API when given only a raw path string.

**Snapshot check** example, suited for directories writable only by trusted services:

```javascript
import fs from "node:fs/promises";
import path from "node:path";

async function checkedExistingPath(rootDir, userRelative) {
  if (
    typeof userRelative !== "string" ||
    userRelative.length === 0 ||
    userRelative.length > 512 ||
    path.isAbsolute(userRelative)
  ) {
    throw new Error("Invalid relative path");
  }

  const realRoot = await fs.realpath(rootDir);
  const realCandidate = await fs.realpath(
    path.resolve(realRoot, userRelative)
  );

  const rel = path.relative(realRoot, realCandidate);
  const outside =
    rel === ".." ||
    rel.startsWith(".." + path.sep) ||
    path.isAbsolute(rel);

  if (outside || rel === "") {
    throw new Error("Path outside allowed root");
  }

  return realCandidate;
}
```

**Proper interpretation:** this checks the file's location **at the time `realpath` returns**. Do not use this function as race protection if files/directories can be modified before calling `fs.open`. It also does not automatically reject Windows alternate streams or reparse point behaviors unless the contract explicitly handles them.

### 14.1. `O_NOFOLLOW` on the final component is insufficient for the whole path

Node.js can pass OS file-open flags, yet rejecting symlinks at the **leaf** does not automatically reject symlinks in **parent path components** if parents are still resolved from a path string.

When root confinement must hold under concurrent attacker changes:
- Use a service/worker where attackers cannot directly modify the directory tree.
- Or use **native root-confined filesystem APIs** supported by the platform/Node runtime.
- Or delegate operations to a backend supporting directory descriptors/`openat2`.
- Never infer that `realpath` + `open` eliminates TOCTOU.

## 15. Java `Path.normalize`, `toRealPath`, and `SecureDirectoryStream`

In Java NIO:

```java
import java.nio.file.Path;
import java.nio.file.Paths;

Path root = Paths.get("/srv/app/reports");
Path lexical = root.resolve("../private/example.txt").normalize();
```

`normalize` is lexical. For existing files, `toRealPath` can resolve filesystem paths and symlinks:

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path rootReal = root.toRealPath();
Path candidateReal = rootReal
    .resolve(userRelativeName)
    .toRealPath();

if (!candidateReal.startsWith(rootReal)) {
    throw new SecurityException("Outside root");
}

if (!Files.isRegularFile(candidateReal)) {
    throw new IllegalArgumentException("Not a regular file");
}
```

`Path.startsWith(Path)` checks components per provider semantics, unlike `String.startsWith`. However:
- `toRealPath` must handle missing-file errors.
- Symlink targets can change between `toRealPath` and file operations.
- `Files.isRegularFile` is a separate check, also subject to races.
- User/tenant authorization is still required.
- Windows and POSIX have different provider semantics.

### 15.1. `SecureDirectoryStream`

Java NIO offers `SecureDirectoryStream` on certain filesystem providers, enabling operations relative to a directory stream to mitigate races. Not every provider returns this type, and operations must be carefully designed for **every component**.

Where strict security is required:
1. Verify the provider supports `SecureDirectoryStream`.
2. Perform relative operations on the directory stream.
3. Explicitly enforce symlink policies with `LinkOption.NOFOLLOW_LINKS` where appropriate.
4. Check file types and operate via open handles/channels.
5. **Fail closed** if the provider lacks the mandatory capability.
6. Test symlink swaps and moves/renames in a sandbox.

One cannot simply prepend `normalize` or `toRealPath` to a method and claim Java code is safe against TOCTOU.

## 16. Windows: drives, UNC, reparse points, and special filenames

Windows has its own path grammar and aliasing. Examples:

```text
C:\App\Data\Reports\report.pdf
C:relative-to-drive-current-directory.txt
\rooted-on-current-drive\file.txt
\\server\share\folder\file.txt
\\?\C:\App\Data\file.txt
```

These forms carry different semantics:
- `C:\...` is a standard drive-qualified absolute path.
- `C:foo` is a **drive-relative path**, distinct from `C:\foo`.
- `\foo` is a rooted path on the current drive context.
- `\\server\share\...` is a UNC network path.
- `\\?\...` involves Windows extended-length/device namespace semantics.

Also note:
- **Junctions and reparse points** can redirect resolution much like symlinks in many scenarios.
- **Alternate Data Streams (ADS)** on NTFS use `name:stream` syntax; reject colons in filenames when unnecessary.
- **Trailing spaces/dots** can be normalized differently depending on Windows APIs/namespaces.
- Certain **reserved device names** like `CON`, `NUL`, `PRN`, `AUX`, `COM1`, and `LPT1` require dedicated policies.
- Case-insensitive comparison applies across many filesystem/directory setups, though not uniformly across all of Windows.
- Network shares, mapped drives, and filesystem ACLs can affect access rights.

**Do not hand-roll a "Windows canonicalizer" using backslash replacement and lowercasing.** Use APIs with explicit Windows semantics, deny out-of-contract path forms, and when race resistance is required, use handle-based operations with an explicit reparse-point policy.

### 16.1. A single filename regex on Windows is insufficient

For instance, `^[A-Za-z0-9._-]+$` blocks slashes and colons, yet still permits:
- `.` and `..` unless checked separately.
- `CON` or `NUL`, which are Windows-sensitive names.
- Names ending with dots that APIs may handle unexpectedly.
- Overly long names or names violating product policy.

If an application needs cross-platform filenames, a **server-generated opaque name** like a UUID/asset ID is far less ambiguous than accepting arbitrary filenames across all OSes.

## 17. Case sensitivity, Unicode, and canonical identity

Some filesystems are case-sensitive, others case-insensitive or configurable. Unicode also allows multiple encodings for visually identical characters.

For instance, two filenames can look identical yet differ in:
- Unicode code point composition (NFC/NFD).
- Character case folding.
- Non-breaking spaces.
- Dot characters or dot-like homoglyphs.
- Slash-like characters that are not separators to the parser.

**There is no universal Unicode normalization that maps every filename to a single unique object across all filesystems.** Applications must:
1. Choose a canonical text policy for **identifiers** if needed, without arbitrarily altering stored names.
2. Rely on the **actual filesystem API** when operating on files.
3. Use **opaque storage keys** to prevent display-name collisions.
4. Enforce uniqueness/ACLs at the database/metadata layer.
5. Never use lowercased string prefixes to verify containment on mixed systems.

### 17.1. Display names differ from on-disk storage names

For uploads:
- `original_filename` is untrusted metadata for display.
- `storage_key` is a server-generated value used for storage.
- `asset_id` is the database resource key bound to owner/tenant.
- `download_name` is the name formatted for `Content-Disposition`.
- `storage_path` is an internal location managed by the service.

Conflating these increases risk: a filename with path-control characters becomes a storage path; an internal storage path leaks in responses; or a download name is used to read files the client may not access.

## 18. Preferred defense: avoid arbitrary paths when only a resource ID is needed

A typically better design:

```text
GET /files/FILE-42/download
    -> authenticate principal
    -> DB lookup FILE-42
    -> check owner/tenant/action
    -> server-generated storage key
    -> open resource via trusted storage API
    -> stream file with separate Content-Disposition
```

Business code can look like:

```python
def download_file(user, file_id):
    record = repository.get_file(file_id)

    if record is None:
        raise NotFound()

    authorize(
        subject=user,
        action="download",
        resource=record,
    )

    # record.storage_key is service-generated and controlled.
    stream = storage.open_by_key(record.storage_key)
    return stream
```

`NotFound`, `authorize`, and `storage.open_by_key` are illustrative abstractions. Core points:
- Clients send an **ID**, not `/srv/app/secret`.
- Metadata links the ID to owner and a trusted storage key.
- The storage backend never takes raw input as a path.
- Authorization runs before streaming data.
- Local disk can be swapped for object storage without changing client protocols.

### 18.1. Resource IDs must still undergo permission checks

Even a `FILE-42` matching a regex perfectly can belong to someone else. **Path validation, canonicalization, and ID syntax do not replace BOLA/IDOR protection.**

An app with predictable document IDs in URLs must always verify owner/ACL on the server. Never treat a request-supplied `tenant-42` folder as proof the user belongs to that tenant.

## 19. Safe file upload: never store by original filename

Wrong pattern:

```python
# DO NOT.
destination = upload_root / uploaded_file.filename
with destination.open("wb") as stream:
    stream.write(uploaded_file.read())
```

Risks:
- Filename contains path separators or `..`.
- Absolute path or Windows-specific path.
- Filename collides with another file, causing overwrite.
- Symlink/rename inside the upload folder.
- Oversized file or extreme compression ratio.
- File content does not match declared type.
- User can write files into locations that are unintentionally served or executed.

### 19.1. Recommended upload pipeline

```mermaid
flowchart TD
    A["User upload: bytes + display filename"] --> B["Authentication + upload permission"]
    B --> C["Request/body size quota"]
    C --> D["Validate actual content/media type"]
    D --> E["Generate random storage key"]
    E --> F["Create file via directory handle / private storage API"]
    F --> G["O_EXCL/no overwrite + least-privilege permissions"]
    G --> H["Write bounded bytes + fsync as required"]
    H --> I["Persist owner/tenant/ACL metadata"]
    I --> J["Return asset ID, never return raw storage path"]
    K["Filename as display metadata only"] --> I
```

The original filename can be stored separately after applying limits, normalizing per display contract, and stripping control characters. **Never use it to construct storage paths.**

### 19.2. Create new rather than overwrite

For uploaded files, `O_CREAT | O_EXCL` (or "create only" primitives) rejects an existing name rather than silently overwriting a file or following an unintended entry. Still required:
- Safe directory handle/root.
- Server-generated filename.
- Appropriate permissions (e.g., private files).
- Controls against symlinks/hardlinks and untrusted directory mutations.
- Ensuring no subsequent rename/move escapes root.

Do not merely add `"x"` to file open mode and assume the entire upload flow is safe; parent directories and process privileges still matter.

## 20. Safe file writes and atomic replacement

Writing files differs from reading files. A flawed path check can cause the system to:
- Overwrite another document.
- Modify application configs/assets.
- Write outside the intended directory.
- Swap the file after validation, or create a link instead of a file.
- Corrupt data concurrently when multiple workers update.

### 20.1. Directory-handle write pattern

On POSIX, a design might:
1. Open the trusted root directory and hold the file descriptor.
2. Pick a **server-generated** filename with no separators.
3. Use `openat`-equivalent with `O_CREAT | O_EXCL | O_NOFOLLOW` and a strict permission mode.
4. Write only bounded, policy-compliant bytes.
5. `fsync` when durability requires it.
6. Use `renameat`/`renameat2` or equivalent with source/destination directory handles if atomic publishing is needed.
7. Ensure clear name-collision and overwrite policies.
8. Close descriptors properly and clean up temporary artifacts on error.

**Atomic rename guarantees only specific consistency properties; it does not guarantee permissions, root containment, or confidentiality** if names and directories are uncontrolled.

### 20.2. Avoid `check exists → open for write`

```python
# DO NOT if another actor can modify entries in the folder.
if not target.exists():
    with target.open("wb") as f:
        f.write(data)
```

Between `exists` and `open`, another file can appear. For file creation, use **atomic create** (`O_EXCL` or equivalent) and handle "already exists" errors rather than check-then-act.

## 21. Archive extraction and Zip Slip

An archive contains multiple entry names. If each entry is joined onto the extraction root without validation, an entry with `../` or an absolute path can direct writes outside the destination directory. This is commonly called **Zip Slip**.

Wrong logic example:

```python
# DO NOT: pseudocode.
for member in archive:
    target = extract_root / member.name
    write_bytes(target, member.data)
```

Real inputs can come from ZIP, TAR, or other backup/attachment formats; **each format has its own semantics and special entries**.

### 21.1. Issues to check

- Is the entry path absolute or relative?
- Are there `..` or out-of-policy separators?
- Can Windows-style `\` be interpreted as a separator by the importer/OS?
- Are there symlinks, hardlinks, directory links, device files, or special types?
- Can an earlier entry create a symlink that a later entry follows outside root?
- Are there colliding filenames after normalization/case folding?
- Is there a zip/tar bomb with tiny compressed size and huge expanded size?
- Are there excessive entry counts or nesting depth?
- Should permission/owner/timestamp metadata be stripped?
- Do extracted files have extensions/types the system might execute later?

### 21.2. Controlled extraction workflow

1. Parse the archive with an appropriate library; never use raw member names directly as filesystem paths.
2. Cap **entry count, total expanded bytes, bytes per file, depth, and time**.
3. Define an entry path contract, e.g., POSIX-style relative segments without `..`.
4. Reject absolute/drive-relative/UNC/device paths and out-of-contract separators.
5. Accept only regular files and directories unless links are strictly required.
6. Create directories/files **relative to the root directory handle** with safe primitives.
7. Never let archive entries create symlinks/hardlinks exploitable by subsequent entries.
8. Set server-defined permissions and ownership.
9. Never overwrite out-of-policy files/metadata.
10. Run post-extraction scans/file-type checks when required.
11. Use an isolated extraction directory, never a root holding configs/secrets.
12. Publish data only through an authorization/verification step.

**Never assume calling a library's `extractall` enforces every product policy.** Some libraries apply certain normalization/traversal checks, yet symlink/hardlink handling, limits, overwrites, and behavior vary by version. Test the actual implementation.

## 22. File paths in HTML, URL, SQL, and shell: chained sinks

A filename can pass through:
1. HTTP request parameter.
2. URL decoder.
3. Filesystem path builder.
4. Database metadata.
5. Download response header `Content-Disposition`.
6. HTML/JavaScript links.
7. Log collectors or emails.

Distinct boundaries:

| Sink | Possible vulnerability | Defense |
| --- | --- | --- |
| Filesystem path | Traversal, symlinks, TOCTOU | Root confinement + directory handles |
| Database query | SQL injection | Parameterized queries/ORM |
| HTML text/attribute | XSS/HTML injection | Context-specific output encoding |
| URL path/query | URL structure injection | URL builder + component encoding |
| HTTP download header | Header/CRLF injection | `Content-Disposition` builder |
| Shell command | Option/command injection | Avoid shell; argument list/option policy |
| Log record | Log forging | Structured logging, control-char handling |
| Object storage key | Cross-tenant access | Key mapping + ACL + storage policy |
| Archive extraction | Zip Slip, special entries | Safe entry parsing + handle-based extraction |

**A single `Path.resolve` does not make data safe for downstream parsers.** Even a safely read file can cause HTML injection if its name/contents flow into `innerHTML`; metadata used as a command argument can cause argument injection without `--`/option policies.

## 23. Authorize by resource, not by "path lies under root"

Two users can store files under the same root directory:

```text
/srv/app/tenant-files/
    tenant-A/
    tenant-B/
```

If the application only verifies the candidate is beneath `/srv/app/tenant-files`, User A can request B's file if allowed to specify `tenant-B`. **Shared-root containment does not prove tenant authorization.**

Requirements:
- Authenticated subject, with role/tenant from a trusted source.
- Metadata record identifying the file and owner/ACL.
- Specific action checks for read/download/write/delete/share.
- Server mapping file ID → storage key never arbitrarily constructed by clients.
- Never trust client-supplied tenant IDs, directories, or URLs as proof of membership.
- For shared files, verify capabilities/signed URLs and TTL/scope.
- Never leak filesystem paths/secrets in errors/logs.

**Path canonicalization protects namespace boundaries. Authorization protects permission boundaries.**

## 24. Filesystem least privilege and isolation

A canonicalization bug becomes far more severe if the process can read/write many directories. Therefore:

- Service accounts hold permissions only on required directories.
- Upload/extraction directories are separated from source code, executables, configs, and secrets.
- Temporary directories have proper ownership/permissions without predictable cross-tenant names.
- Disallow arbitrary user symlink/hardlink creation inside sensitive roots.
- Mount read-only whenever possible.
- Use container/mount namespaces, chroot, or sandboxes with proper tested policies where appropriate.
- Enforce resource limits on bytes, file count, open descriptors, and I/O.
- Clean up stale temporary files and enforce retention limits.

**Chroot/containers do not replace path validation or authorization**: if a process holds overly broad internal privileges, it can still read unauthorized files within its visible tree.

### 24.1. Do not run parsers or converters with unnecessary privileges

Uploaded files may be handed to image converters, PDF renderers, archive extractors, or document parsers. These components may access external resources or write temporary files. Isolate them with restricted file/network rights and never pass raw filenames as shell commands.

## 25. Common anti-patterns

| Anti-pattern | Why is it wrong? | Appropriate defense |
| --- | --- | --- |
| Concatenating `root + "/" + userPath` | User can alter path structure | Resource ID or strict relative path |
| Blocking only `../` string | Misses absolutes, symlinks, encodings, platforms | Sink-specific parser/path policy |
| Using `String.startsWith(root)` | Confuses character prefixes with directory boundaries | Path-component-aware comparison |
| Using `normalize` for containment | Lexical only; does not handle symlinks | Root-confined operations |
| Using `realpath` then reopening original name | TOCTOU | Handle-based open |
| `O_NOFOLLOW` on leaf only | Parents can still be symlinks | Control every component or `openat2` |
| Assuming `Path.is_relative_to` resolves | Lexical check does not follow symlinks | Resolve per policy, understand races |
| Letting users choose absolute paths | Opens entire filesystem namespace | Server-generated storage keys |
| Saving under original filename | Traversal/overwrite/collision | Opaque storage names |
| `exists` then `open("wb")` | Check/use race | Atomic create and `dirfd` |
| Extracting all archive entries blindly | Zip Slip, symlinks, bombs | Safe extraction pipeline |
| Sharing one root across tenants, checking root only | Missing authz | Owner/tenant/action ACLs |
| Trusting `encodeURIComponent` for file paths | URL encoder differs from FS resolver | Proper parser, rooted access |
| Treating filename regex as complete defense | Does not cover symlinks/TOCTOU | Schema + handle policy |
| Using path strings as ACLs | Rename/alias/case issues | Metadata identity + handles |
| Logging raw paths with secrets | Leaks paths and data | Safe structured logs |
| Ignoring canonicalization errors | Fail-open | Reject, audit configuration |
| Treating Windows and POSIX identically | Drive/UNC/reparse/ADS differ | Platform-specific policy |

## 26. Testing: path semantics must be verified against a real filesystem

Unit tests on path strings are helpful but insufficient. Integration tests on the **production filesystem/platform** are needed to verify symlinks, renames, and file operations.

### 26.1. Python unit tests for relative path schemas

For `parse_relative_segments` from Section 11:

```python
import pytest

@pytest.mark.parametrize("value, expected", [
    ("report.pdf", ["report.pdf"]),
    ("2026/report.pdf", ["2026", "report.pdf"]),
    ("team_a/Q4-2026.txt", ["team_a", "Q4-2026.txt"]),
])
def test_valid_relative_segments(value, expected):
    assert parse_relative_segments(value) == expected

@pytest.mark.parametrize("value", [
    "",
    "/etc/example",
    "../private.txt",
    "2026/../private.txt",
    "./report.pdf",
    "2026//report.pdf",
    "C:\\temp\\a.txt",
    "\\\\server\\share\\a.txt",
    "file.txt:stream",
    "a/b/../../c",
    "a\x00b",
    None,
    17,
])
def test_reject_invalid_relative_segments(value):
    with pytest.raises(ValueError):
        parse_relative_segments(value)
```

This suite tests the **application's path contract**; it does not by itself prove an underlying file is authorized to be read. It is the first step before root-confined open and authorization.

### 26.2. Prefix confusion unit test

```python
from pathlib import Path

def test_path_prefix_is_not_containment():
    root = Path("/srv/app/reports")
    sibling = Path("/srv/app/reports-private/file.txt")

    assert str(sibling).startswith(str(root))
    assert not sibling.is_relative_to(root)
```

This illustrates the difference between string prefixes and path components; it does not touch a real filesystem.

### 26.3. Integration test for symlink pointing outside root

On POSIX, inside an authorized test directory:

1. Create an isolated temporary root.
2. Create a canary file outside root containing dummy content.
3. Create a symlink inside root pointing to the canary.
4. Invoke the file reader using root-confined open.
5. Confirm **the symlink is rejected** and the canary is not read.
6. Clean up created files/symlinks afterward.

```python
import os
import pytest

def test_reject_symlink_to_outside(tmp_path):
    root = tmp_path / "root"
    root.mkdir()

    outside = tmp_path / "outside.txt"
    outside.write_text("CANARY_ONLY")

    (root / "link.txt").symlink_to(outside)

    with pytest.raises(OSError):
        read_regular_file_beneath(str(root), "link.txt")
```

This test requires POSIX flags and symlink-creation privileges; **it does not run as-is on Windows**. If production code wraps errors into a domain exception, assert that specific exception type.

### 26.4. Integration test for parent symlinks

```python
import pytest

def test_reject_symlink_parent(tmp_path):
    root = tmp_path / "root"
    root.mkdir()

    outside_dir = tmp_path / "private"
    outside_dir.mkdir()
    (outside_dir / "secret.txt").write_text("CANARY_ONLY")

    (root / "alias").symlink_to(outside_dir, target_is_directory=True)

    with pytest.raises(OSError):
        read_regular_file_beneath(str(root), "alias/secret.txt")
```

This tests a **symlink in a parent component**, where setting `O_NOFOLLOW` on the leaf alone is insufficient.

### 26.5. Positive test for regular files

```python
def test_read_regular_file(tmp_path):
    root = tmp_path / "root"
    root.mkdir()
    (root / "note.txt").write_bytes(b"hello")

    assert read_regular_file_beneath(
        str(root),
        "note.txt",
    ) == b"hello"
```

**Positive tests are essential**: if misconfigured permissions cause every input to fail, passing negative tests does not prove the security mechanism works properly.

### 26.6. Race tests

An integration harness can swap/rename a directory entry while the service opens a file. Verify:
- No read exposes out-of-root contents.
- If an entry changes during open, the operation is rejected or accesses the valid descriptor-held object.
- No hangs, crashes, or leaked file descriptors.
- Never rely on "hard-to-hit timing" as proof of safety.

Race tests may not reproduce every interleaving. **Use OS-guaranteed primitives and static review**, rather than relying solely on a stress test showing no errors.

## 27. Comprehensive test matrix

| Input/scenario | Boundary | Expectation |
| --- | --- | --- |
| `report.pdf` | Relative segment | Accepted if authorized for resource |
| `2026/q4.pdf` | Nested path | Permitted when supported by policy |
| `../private.txt` | Traversal | Rejected |
| `a/../../b` | Traversal | Rejected |
| Absolute POSIX path | Path schema | Rejected |
| Windows drive-absolute `C:\...` | Cross-platform path policy | Rejected if Windows paths disallowed |
| Windows drive-relative `C:foo` | Path policy | Rejected if disallowed |
| UNC `\\server\share` | Path policy | Rejected if disallowed |
| Mixed slashes and backslashes | Separator policy | Does not alter meaning out of contract |
| URL `%2e%2e%2f` | URL decode → path | Rejected after decoding |
| Double-encoded path | Multi-stage decode | Not decoded again out of contract |
| Path with `.`/`..` components | Lexical policy | Rejected by schema |
| Sibling path sharing prefix with root | Containment | Rejected |
| Leaf symlink pointing outside | FS resolution | Rejected per symlink policy |
| Parent symlink pointing outside | FS resolution | Rejected |
| Internal symlink | FS policy | Rejected if policy forbids symlinks |
| Hard link to another file | Filesystem identity | Path name not treated as ownership |
| Bind mount beneath root | Mount policy | Controlled if mount crossing disallowed |
| File renamed while request runs | TOCTOU | Operate on handle or reject |
| Target does not exist yet | File creation | Atomic create inside root |
| Upload filename with separators | Storage naming | Never used as storage key |
| Duplicate upload name | Overwrite | No out-of-policy overwrite |
| Non-regular file | Type validation | Rejected |
| Unusually large file | Resource limit | Rejected/streamed within budget |
| ZIP entry with `../` | Archive extraction | Rejected |
| Archive creates symlink before file | Extraction ordering | Cannot escape |
| TAR hardlink or special entry | Archive policy | Rejected if unnecessary |
| Archive decompression bomb | Quota | Rejected |
| User A downloads User B's file | Authorization | Rejected |
| Valid ID, file lacks ACL | Authorization | Rejected |
| Filename with CRLF | Download header | Serializer prevents header injection |
| File contents placed in HTML | Output sink | Separate HTML encoding |
| Path written to logs | Logging | Leaks no secrets/PII/raw controls |
| Windows reserved name/ADS | Win32/NTFS | Rejected per contract |
| Case/Unicode collision | File identity | No out-of-policy overwrite |
| Process lacks OS permission | Defense in depth | OS denies out-of-scope operations |
| OS/FS/runtime upgrade | Regression | Re-run platform tests |

**Do not test only `../` strings.** The most consequential real-world cases often involve **filesystem indirection, races, OS differences, and access permissions**.

## 28. Applied scenario: multi-tenant document storage and download service

A document management platform provides:
- Employees uploading files to a workspace.
- Managers downloading PDFs and spreadsheets.
- Background generation of thumbnails and reports.
- Time-limited document sharing.

### 28.1. Risky initial design

```python
from pathlib import Path

BASE = Path("/srv/app/files")

def save_uploaded_file(tenant_id, uploaded):
    target = BASE / tenant_id / uploaded.filename
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(uploaded.read())

def download_file(tenant_id, name):
    return (BASE / tenant_id / name).read_bytes()
```

Issues:
1. `tenant_id` might be client-selectable.
2. `uploaded.filename` can contain path syntax and overwrite files.
3. `mkdir`/`write_bytes`/`read_bytes` lack root-confined policies.
4. Symlinks/renames can point to unintended objects.
5. No content type or byte/pixel/page limits.
6. No subject/action/resource authorization.
7. No audit/retention/signed-link policies.
8. All files share one process credential with overly broad access.
9. A converter or ZIP extractor can create other paths in the same folder.
10. Download name might be used raw in HTTP headers.

### 28.2. Recommended design

**Upload flow:**

```text
POST /workspaces/{workspaceId}/files
    -> Authenticate
    -> Authorize upload into workspaceId
    -> Limit bytes + validate file type
    -> Generate opaque storage key (server-owned)
    -> Root-confined create-only write
    -> Persist file_id, owner, tenant, metadata
    -> Return file_id
```

**Download flow:**

```text
GET /files/{fileId}/download
    -> Authenticate
    -> Lookup fileId in metadata
    -> Authorize read for subject/tenant/action
    -> Open storage key through protected storage API
    -> Check file type/size
    -> Stream via framework response API
    -> Set safe Content-Disposition name
```

**Background processing:**

```text
file_id
    -> worker obtains authorized job metadata
    -> opens source through storage API
    -> converter runs with minimal OS/network permissions
    -> writes derivative under server-generated name
    -> records ownership and limits
    -> no raw path/filename from user in command shell
```

### 28.3. Why not use "name was canonicalized" as proof of safety?

The display name `report.pdf` can be completely valid yet still belong to another tenant. A file inside the right root can be a symlink swapped before open. An object created inside the right root can be an executable unintentionally loaded by another service. You must combine **resource authorization, root-confined operations, content validation, and deployment isolation**.

### 28.4. Minimum test suite for the scenario

- Normal upload/download succeeds with valid file IDs.
- Path traversal in filenames, upload paths, or archive entries is rejected.
- Absolute paths, Windows paths, UNC, and mixed separators cannot break the contract.
- Leaf and parent symlinks cannot expose a canary outside root.
- Files with identical names across two tenants do not overwrite each other.
- User A cannot download User B's file by guessing IDs.
- Oversized/special files cannot pass through the normal download flow.
- Concurrent rename/symlink tests do not leak files outside root.
- Downloaded files carry proper `Content-Disposition`; filenames never inject CRLF headers.
- Converter/thumbnail jobs have no permission to alter code/configs/secrets.
- Logging operations reveal no raw filesystem paths or private contents.
- Integration tests are re-run whenever OS/FS/storage provider changes.

## 29. Common misconceptions

**"Calling `normalize` blocks traversal."** False: lexical normalization does not necessarily address symlinks, filesystem permissions, or TOCTOU.

**"Just block `../`."** Insufficient when inputs carry absolute paths, multi-layer encodings, Windows separators, symlinks, or archive entries.

**"String `startsWith(root)` checks directory containment."** False; sibling paths sharing a similar prefix still match.

**"Using `resolve()` then `open()` cannot race."** False if directory entries can be altered by an attacker between check and use.

**"`O_NOFOLLOW` on the final file blocks all symlinks."** False if parent paths are still followed outside policy.

**"Any user may download files inside root."** False: owner/tenant/action permissions must be checked independently.

**"A valid upload filename makes a good storage key."** Not necessarily: collisions, overwrites, Unicode/case rules, and user-controlled data still pose issues.

**"A percent-encoded URL is a safe filesystem path."** False: URL encoding and filesystem resolution are two distinct grammars.

**"If the ZIP library extracted it, there is no Zip Slip."** False: entry names, symlinks/hardlinks, overwrites, and specific quotas must be evaluated.

**"A filesystem sandbox is enough without data permission checks."** False: tenant isolation and authorization remain business boundaries.

**"A file ID matching a regex proves the file belongs to the user."** False: ID syntax is not authorization.

## 30. Code review checklist: Path canonicalization

When reviewing an API or job handling files/paths:

1. **Source:** HTTP query, JSON, upload filename, DB, queue, archive member, or config?
2. **Contract:** does the user supply a file ID, a single filename segment, or a multi-level relative path?
3. **Root:** server-managed and OS-locked, or mutable by users?
4. **Decoding:** query/URL/JSON decoding handled per contract with no double-decoding?
5. **Path grammar:** POSIX or Windows; how are absolute, drive-relative, UNC, and mixed separators handled?
6. **Schema:** are empty segments, `.`, `..`, and unneeded characters rejected?
7. **Normalize:** is lexical normalization confused with `realpath`?
8. **Containment:** using path components rather than string prefixes?
9. **Symlink policy:** allowed or forbidden on leaf and parents? What about Windows junctions/reparse points?
10. **TOCTOU:** do validation and open operate on the same directory/file handles?
11. **Root confinement:** using `openat2`, directory fd walks, or verified root-confined APIs?
12. **Hard links/mounts:** does policy forbid crossing filesystems or using hardlinks?
13. **File creation:** server-generated name, exclusive create, permission mode, and overwrite policy?
14. **File delete/move:** handle-based operations and action-specific authz?
15. **Upload:** is original filename metadata-only rather than a storage key?
16. **Archive:** are entry names, symlinks/hardlinks/special files, expanded bytes, and concurrency checked?
17. **Authorization:** principal/tenant/owner/action/resource verified against trusted metadata?
18. **File type:** regular file vs. device/FIFO/socket? Appropriate checks in place?
19. **Quotas:** bytes, file count, read/write timeouts, descriptor count, and job queues?
20. **Content validation:** do file parsers/converters enforce media-type policies and isolation?
21. **Output:** do HTTP download headers, URLs, HTML, SQL, shell, and logs use sink-appropriate encoding/builders?
22. **Permissions:** least-privilege service account and upload folders separated from secrets/code?
23. **Errors:** are path resolution failures kept from falling back to unsafe opens?
24. **Tests:** unit schemas, parent/leaf symlinks, race harnesses, and integration on real OS/FS?
25. **Deployment:** re-tested when runtime/Windows/Linux/mount/storage changes?

**A good code review answer is not just "it calls `realpath`."** You must know **which object is opened, which root is protected, who can modify directory entries, and which user is permitted to act on that object**.

## 31. Self-assessment questions

1. How does lexical normalization differ from canonical path resolution?
2. Why can `/srv/app/reports-private` bypass a string check `startsWith("/srv/app/reports")`?
3. How does `os.path.commonpath` differ from `commonprefix`?
4. Why does `Path.is_relative_to` alone fail to resolve symlinks?
5. Why can `realpath` followed by `open` suffer from TOCTOU if an attacker modifies directories?
6. Does banning `..` protect against leaf or parent symlinks?
7. Is setting `O_NOFOLLOW` on the leaf alone sufficient against parent symlinks?
8. Why do directory file descriptors reduce lookup races?
9. Which distinct policies do `RESOLVE_BENEATH`, `RESOLVE_NO_SYMLINKS`, and `RESOLVE_NO_XDEV` enforce?
10. Why do hardlinks and bind mounts mean "path under root" does not tell the whole story about data?
11. Is `Path.resolve(strict=False)` sufficient protection for files that do not exist yet?
12. How does `C:foo` on Windows differ from `C:\foo`?
13. How do UNC, reparse points, and NTFS ADS relate to path policies?
14. Why must URL percent-decoding be kept distinct from filesystem canonicalization?
15. Why should percent sequences not be decoded infinitely?
16. Should original upload filenames be used as storage paths or metadata?
17. Why is atomic create more valuable than `exists` followed by `open("wb")`?
18. At which step during archive extraction can Zip Slip occur?
19. Why can a symlink entry in an archive affect entries extracted after it?
20. Does a file inside the right root automatically belong to User A?
21. In multi-tenant applications, why is resource ID → metadata/ACL → storage key better than accepting raw paths?
22. How can a filesystem-accepted filename still become dangerous when entering `Content-Disposition`?
23. Why do file uploads need byte/expanded-size quotas and isolated parsers?
24. Why does passing `../` unit tests not prove immunity to TOCTOU?
25. When changing filesystem/provider, which behaviors require regression tests?

## 32. Summary

**Path canonicalization** helps an application determine **what a path means after resolution**, yet does not turn user data into filesystem access rights. You must distinguish **lexical normalization**, **filesystem resolution**, **containment**, and **authorization**.

To prevent path traversal, prefer **server-controlled resource IDs and storage keys** rather than letting clients pick paths. If relative paths must be supported, enforce strict schemas, decode at the right boundary, check path components instead of string prefixes, and apply OS-specific symlink/reparse-point policies. When actors can modify directory entries concurrently, **canonicalize-then-open-by-name risks TOCTOU**; use **directory-handle/root-confined operations** and keep opened file handles. Pair this with **least privilege, upload/download authorization, archive limits, content validation, and safe logging**.

One `normalize` algorithm cannot be copied across POSIX, Windows, URLs, and archive formats. Testing must run against the **actual filesystem and APIs**, covering parent/leaf symlinks, races, absolute paths, encoded paths, cross-tenant access, and upload/extraction.

Core review question: **"Does the path we checked actually lead to the *same object* when acted upon, does that object remain inside an OS-enforced *root scope*, and is the caller *authorized* for it?"**
