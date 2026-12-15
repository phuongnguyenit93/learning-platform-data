# File path allowlist: permitting file access only within approved scope

## 1. What is a file path allowlist?

A **file path allowlist** is a policy that permits an application to access only **pre-determined files or storage areas**, rather than letting untrusted data dictate which path the process opens, writes, deletes, or lists. The goal is not merely checking whether a filename "looks valid," but preserving the boundary between **business requests** and **filesystem access rights**.

For example, a document download API has only three choices: "terms", "guide", and "form". The client does not need to send an absolute or relative path. It simply sends a **document key** such as `terms`; the server looks up a fixed mapping table to `terms-v2.pdf` in a managed directory, checks permissions, and only then opens the file.

Conversely, if an API accepts `?file=...` and calls `readFile(file)` directly, the client can influence which path the process reads. Strings containing `../`, inconsistent separators, absolute paths, symlinks, or encoded representations can take access outside the intended directory if the application only applies naive string filtering.

The lesson **"File path allowlist,"** in the **Files and paths** chapter of the **Injection Prevention** module, focuses on designing **lists of permitted paths/files** and verifying the actual final resource opened. Along with SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, this is a case where untrusted data **is elevated into a resource-access instruction**. Unlike SQL injection, however, defense here centers on **file identifiers, path resolution mechanics, filesystem permissions, and open-time timing**.

### Learning objectives

After this lesson, you should be able to:

1. Distinguish **file ID allowlist**, **filename allowlist**, **allowed directory root**, and **extension allowlist**.
2. Know when mapping a business ID to a server-defined filename removes the need to accept raw paths.
3. Understand how `normalize`, `resolve`, `toRealPath`/`realpath`, and **path-component** comparisons differ from string-prefix checks.
4. Recognize `..`, absolute paths, URL-encoded paths, Unicode, Windows drives/UNC, symlinks, and path aliases.
5. Understand why **TOCTOU** (*time-of-check to time-of-use*) means checking a path and then opening the file is not always sufficient.
6. Design file reading, downloading, writing, or archive extraction with dedicated policies and resource limits.
7. Combine allowlists with **user/tenant authorization**, filesystem permissions, race-resistant APIs, and integration tests.
8. Build test suites confirming requests cannot read or write resources outside the allowed region.

## 2. Different interpretations of an allowlist

"Allowing only files in a list" can carry varying degrees of strictness.

| Design approach | Example | Control strength | When appropriate |
| --- | --- | --- | --- |
| **Document key → fixed file** | `"terms" → "terms-v2.pdf"` | Very strict when server-managed | Static docs, report templates, preset avatars |
| **Record ID → server-issued storage key** | `documentId` → verified metadata → object key | Strict with authorization and trusted mapping | User/tenant private files, uploads |
| **Allowlisted filename** | Only `a.pdf`, `b.pdf` | Restricts names, still must control root and symlinks | Static resources with a small fixed set of names |
| **Allowed root directory** | Any file inside `/srv/app/public-docs` | More flexible; needs path containment and race controls | Large file storage with directory trees |
| **Extension allowlist** | `.pdf` suffix only | Checks name suffix only, **does not verify path** | Supplementary check, not a complete file path allowlist |
| **Prefix string allowlist** | `path.startsWith("/srv/docs")` | **Unreliable** without canonical/component checks | Should not be used as an access boundary |

**Priority order:** if the business workflow can translate the request into an **ID/key**, do so. The client chooses an approved **business object**, while the server decides the path. Accepting a raw filesystem path is a less safe option requiring numerous extra controls.

### Example HTTP contract

```http
GET /api/documents/terms
Authorization: Bearer <credential>
```

The server maps internally:

```text
"terms"      -> "terms-v2.pdf"
"user-guide" -> "guide-v4.pdf"
"form"       -> "application-form.pdf"
```

There is no need to support patterns like:

```http
GET /api/download?path=../../somewhere/other-file
```

The line above illustrates **an API design to avoid**, not an invitation to test against a live system.

## 3. Trust boundary: from request to filesystem

```mermaid
flowchart TD
    A["HTTP / queue / DB / plugin: untrusted key"] --> B["Check type, length, schema"]
    B --> C["Resolve file ID via trusted registry/DB"]
    C --> D["Authorize by principal and tenant"]
    D --> E["Server-owned storage mapping"]
    E --> F["Root/path verification, symlink policy"]
    F --> G["Safe file open and byte limits"]
    G --> H["Return response / process data"]
    A -.->|Do not accept arbitrary raw path| G
    G --> I["FS permissions and audit"]
```

Checkpoints that must remain separate:

- **Validation:** does the client value match the expected type, length, and ID format?
- **Allowlist:** which approved resource does the ID correspond to?
- **Authorization:** does the caller have permission to read/write/delete *that exact resource*?
- **Path resolution:** does the actual file reside inside the valid region/list?
- **Open-time security:** can the path be swapped via symlink, rename, or concurrent writer between check and open?
- **Output security:** do filenames/metadata emitted to HTTP headers, HTML, logs, CSVs, or shells need additional encoding/validation?

**An allowed path does not mean the user is allowed to open it.** For example, `tenant-A/report.pdf` and `tenant-B/report.pdf` both belong to a valid storage root, yet a tenant A user must not view report B. An allowlist never replaces authorization.

## 4. When does path traversal occur?

**Path traversal** is the ability to make a resolved path escape the region intended by the application, typically using components like `..` or other alias forms. Actual exploitability depends on OS, URL parsers, frameworks, directory layouts, and process privileges.

### 4.1. Anti-pattern: concatenating root with raw input

```js
// UNSAFE: client chooses the path suffix.
const fullPath = "/srv/app/public-docs/" + req.query.file;
const bytes = await fs.promises.readFile(fullPath);
```

If the suffix contains `../`, the filesystem evaluates those path components. Simply relying on "I prepended the directory prefix" does not guarantee the final file stays inside root.

### 4.2. Anti-pattern: only blocking the string `../`

```python
# UNSAFE: overly simplistic string filtering.
if "../" not in raw_filename:
    open(base_dir + "/" + raw_filename, "rb")
```

This flaw misses many cases:

- Backslashes on Windows or in components that transform paths.
- Absolute paths or drive/UNC paths.
- Strings URL-decoded **after** the check.
- Repeated separators, dots, path aliases, or symlinks.
- A valid directory sharing a similar name prefix with root.
- Paths normalized or altered by another layer after the check.

Do not patch this with a blacklist of strings like `../`, `..\\`, `%2e%2e`, or a few Unicode variants. **Designing file IDs first** eliminates the need to accept arbitrary path representations.

### 4.3. Anti-pattern: checking file extensions

```js
// INSUFFICIENT: ".pdf" suffix does not verify where the file is opened.
if (rawPath.endsWith(".pdf")) {
  return fs.promises.readFile(rawPath);
}
```

A filename ending in `.pdf` can still reside outside the permitted region. Even worse, the real file could be a symlink pointing to another resource; an extension on the **name** proves neither **content** nor **true target**.

## 5. File ID allowlist: the simplest and easiest-to-verify approach

Suppose an application has three public documents. The API accepts only `documentKey`, and the mapping table is managed by developers/server.

```ts
const APPROVED_DOCUMENTS = {
  terms: "terms-v2.pdf",
  guide: "guide-v4.pdf",
  form: "application-form.pdf",
} as const;

type DocumentKey = keyof typeof APPROVED_DOCUMENTS;

export function documentFileName(rawKey: unknown): string {
  if (typeof rawKey !== "string" ||
      !Object.hasOwn(APPROVED_DOCUMENTS, rawKey)) {
    throw new Error("DOCUMENT_NOT_ALLOWED");
  }

  return APPROVED_DOCUMENTS[rawKey as DocumentKey];
}
```

Key highlights:

1. The filename is defined in code. Inputs like `"../../..."` or raw absolute paths are not valid keys, so they **never reach the filesystem layer**.
2. `Object.hasOwn` allows only keys belonging to the registry, avoiding prototype property lookups.
3. The API offers no "list all paths" or "pick arbitrary directory" capability.
4. This mapping is only suitable for documents **deployed with the application** and stored in a directory managed by trusted parties.
5. If users can modify the registry or overwrite mapped files, **a key allowlist alone is insufficient**; storage write permissions must be controlled.

For applications storing customer files, replace the in-code registry with a server-managed metadata table:

```text
document_id | owner_tenant_id | storage_key       | state
------------+-----------------+-------------------+---------
doc_123     | tenant_A        | blobs/a7/9f3...   | ACTIVE
doc_456     | tenant_B        | blobs/b8/7e2...   | ACTIVE
```

Appropriate sequence:

1. Receive `document_id`, validate format.
2. Use a **parameterized query** to fetch the metadata record from the database.
3. Verify tenant/principal and read/write action policies.
4. Use the **server-generated** `storage_key` to locate the object in storage.
5. Never accept `storage_key` or `path` from the request as a fallback.
6. Ensure storage paths/object keys cannot be altered by other users into keys pointing to private or unauthorized files.

**Never use a file URL in the database as proof of permission** if users can edit that field. Metadata sources and record-mutation permissions are also trust boundaries.

## 6. Canonical paths and containment checks: necessary but insufficient

When paths inside a root must be supported, distinguish each step.

### 6.1. Lexical normalization vs. canonical filesystem resolution

- **`resolve`/`join`:** combines path components. Not guaranteed to eliminate `..` or know symlink targets.
- **`normalize`:** syntactically processes components like `.` and `..`; usually **does not query the filesystem**.
- **`toRealPath`/`realpath`:** resolves an existing path on the filesystem and handles symlinks per API policy.
- **`startsWith` on Path/component objects:** checks path components, unlike string prefix matching.
- **Open/read/write:** final operation, which occurs **after** checks and remains subject to race conditions.

Example:

```text
Allowed root: /srv/app/docs

/srv/app/docs/terms.pdf         => inside root
/srv/app/docs/archive/1.pdf     => inside root if policy allows
/srv/app/docs-backup/secret.pdf => NOT inside root
/srv/app/docs/../private/a.pdf  => may leave root after normalization
/srv/app/docs/link/a.pdf        => outcome depends on symlink target
```

A check like `String.startsWith("/srv/app/docs")` can falsely accept `/srv/app/docs-backup`. Only **comparing path components** handles directory boundaries properly.

### 6.2. Reference verification steps

For **existing files** in a directory written only by the server/trusted deployment:

1. Resolve and canonicalize the trusted root first.
2. Obtain a **constrained name/path** from server mapping, not an arbitrary user path.
3. Canonicalize the real candidate file.
4. Verify the real candidate lies under the real root using Path/relative components.
5. Verify resource type: regular file, not directory/device/special file.
6. Open and read within limits; do not allow the caller to alter the path after validation.

**Crucial condition:** if the directory or path components can be altered by an attacker between check and open, this process **does not protect against TOCTOU**. Use descriptor-relative opens, no-follow, OS sandboxes, or a storage service designed to prevent races.

### 6.3. When the file does not exist yet

`toRealPath`/`realpath` typically require the target to exist. For **file creation/upload**, you cannot take `toRealPath` of a non-existent target file as a complete check. Dedicated policies are needed for:

- Parent directory already exists and is controlled.
- Server-generated filename, single path component, no separators.
- Opening with **create-new/exclusive** semantics when preventing overwrites.
- Not following symlinks at the final step; handling renames/atomic publishing per platform.
- Byte limits, true content-type checks, quotas, file permissions, retention, and cleanup.

Never "create the file first just to `realpath` it and delete if wrong," because that performs **a side effect before verification**.

## 7. Java 17: reading allowed files via key and Path API

Example serving public documents using Java NIO `Path` instead of raw path concatenation. Environmental precondition: the root directory and target files are managed solely by application deployment, **with no write permissions for untrusted users or processes**.

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.Map;

public final class PublicDocumentReader {
    private static final int MAX_BYTES = 2 * 1024 * 1024;

    private static final Map<String, String> FILES = Map.of(
        "terms", "terms-v2.pdf",
        "guide", "guide-v4.pdf",
        "form", "application-form.pdf"
    );

    private final Path rootReal;

    public PublicDocumentReader(Path configuredRoot)
            throws IOException {
        if (configuredRoot == null) {
            throw new IllegalArgumentException("Missing root");
        }
        this.rootReal = configuredRoot.toRealPath();

        if (!Files.isDirectory(rootReal)) {
            throw new IllegalArgumentException(
                "Document root is not a directory"
            );
        }
    }

    public byte[] readByKey(String rawKey) throws IOException {
        if (rawKey == null || rawKey.isEmpty() ||
            rawKey.length() > 64) {
            throw new IllegalArgumentException(
                "Invalid document key"
            );
        }

        String fileName = FILES.get(rawKey);
        if (fileName == null) {
            throw new IllegalArgumentException(
                "Document key not permitted"
            );
        }

        // filename comes from app-managed Map, not from client.
        Path candidate = rootReal.resolve(fileName);
        Path fileReal = candidate.toRealPath();

        if (!fileReal.startsWith(rootReal) ||
            !Files.isRegularFile(
                fileReal, LinkOption.NOFOLLOW_LINKS
            )) {
            throw new IOException("Document is unavailable");
        }

        // Limit actual bytes read; avoid readAllBytes
        // on mutable/unbounded resources.
        try (InputStream in = Files.newInputStream(
                fileReal, LinkOption.NOFOLLOW_LINKS)) {
            byte[] data = in.readNBytes(MAX_BYTES + 1);
            if (data.length > MAX_BYTES) {
                throw new IOException("Document too large");
            }
            return data;
        }
    }
}
```

### Why is this example better than raw path concatenation?

- No API accepts an arbitrary path. Users can only choose `terms`, `guide`, or `form`.
- `toRealPath()` resolves the actual candidate, handling filesystem aliases/symlinks at check time.
- `fileReal.startsWith(rootReal)` performs a **Path component comparison**, not a string prefix check.
- `isRegularFile` filters out directories/special files at check time.
- `newInputStream` opens the file with `NOFOLLOW_LINKS` on the final step as supported by the provider; reading at most `MAX_BYTES + 1` allows rejecting oversized files.

### Limitations and safety preconditions

This is **not** immune to all races on filesystems where attackers hold write privileges. Between `toRealPath`, `isRegularFile`, and `newInputStream`, directory components or files could change. Therefore:

- Root and parent directory components must belong to a trusted service/deployment, non-writable by untrusted users.
- If users can write files into root, use an **open-time** symlink/rename-race-resistant design (see Section 10), not merely lexical/canonical path checks.
- `readNBytes(MAX_BYTES + 1)` bounds memory held by this call, but the application still needs HTTP timeouts, concurrency quotas, and other resource limits.
- This API targets **public documents**. If documents are tenant-private, authorization must be enforced **before opening the file**, and file mappings must be protected from unauthorized edits.
- `Map.of` rejects `null` lookups by throwing `NullPointerException`; hence the code **checks null/empty and length before `FILES.get`**. At the API boundary, also validate request types before converting to Java `String`.
- If the document list varies by tenant, move from static mapping to ID-based metadata with transactions/authorization and storage isolation; never extend the endpoint with `?path=...`.

## 8. Python: descriptor-relative open for single-level filenames

When protecting a directory containing files that may be updated, POSIX operating systems provide APIs to **open relative to a directory file descriptor**. This helps reduce the risk of path swaps between check and open.

The following example targets Linux/POSIX supporting `O_DIRECTORY`, `O_NOFOLLOW`, `O_CLOEXEC`, and `dir_fd`. It opens only **a single server-defined filename**. Do not use verbatim on Windows.

```python
import os
import stat
from pathlib import Path

ROOT = Path("/srv/app/published-docs")
MAX_BYTES = 2 * 1024 * 1024

APPROVED = {
    "terms": "terms-v2.pdf",
    "guide": "guide-v4.pdf",
    "form": "application-form.pdf",
}

def read_published_document(raw_key: str) -> bytes:
    if not isinstance(raw_key, str):
        raise ValueError("Invalid document key")

    file_name = APPROVED.get(raw_key)
    if file_name is None:
        raise ValueError("Document not allowed")

    # Supported only on OSes with appropriate flags/dir_fd.
    root_fd = os.open(
        ROOT,
        os.O_RDONLY | os.O_DIRECTORY |
        os.O_NOFOLLOW | os.O_CLOEXEC,
    )

    try:
        # file_name is a code-managed basename,
        # contains no '/' and is not a client path.
        file_fd = os.open(
            file_name,
            os.O_RDONLY | os.O_NOFOLLOW |
            os.O_CLOEXEC,
            dir_fd=root_fd,
        )

        try:
            info = os.fstat(file_fd)
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Not a regular file")

            with os.fdopen(file_fd, "rb") as stream:
                file_fd = -1  # fdopen will close the descriptor
                data = stream.read(MAX_BYTES + 1)

            if len(data) > MAX_BYTES:
                raise ValueError("Document too large")
            return data
        finally:
            if file_fd >= 0:
                os.close(file_fd)
    finally:
        os.close(root_fd)
```

### What this example protects

1. The caller does not send a path, only an allowlisted key.
2. `ROOT` is app-managed configuration; `O_DIRECTORY` requires the descriptor to reference a directory.
3. `O_NOFOLLOW` prevents following symlinks at the **final component** of each `os.open` call per POSIX/provider semantics.
4. `dir_fd=root_fd` keeps the file open relative to the already-opened directory descriptor, avoiding re-resolving a client-supplied path string.
5. `os.fstat` inspects the **already-opened object**, avoiding sole reliance on an earlier `stat(path)`.
6. Size limits are enforced while reading.

### What this example does not guarantee

- **Do not use this with multi-level paths** assuming `O_NOFOLLOW` automatically blocks symlinks in all intermediate components. For multi-level paths, traverse each directory via descriptor-relative open or use an appropriate OS API.
- `ROOT` and parent directories must still be securely managed. If an attacker can replace the root directory itself before `os.open`, owner/mount/namespace controls and object verification are needed.
- `O_NOFOLLOW` does not prevent hard links pointing to the same inode as a file linked from elsewhere; filesystem permissions and ownership policies remain necessary.
- Reading an already-opened file does not prove another actor cannot **overwrite** its contents mid-read. Immutability/write permissions are a separate concern.
- Enforcing concurrency limits, timeouts, and careful descriptor opening/closing is still required.
- Storage backends on Windows or cloud object storage require equivalent API-specific mechanisms; **do not blindly port POSIX flags**.

**Lesson:** when TOCTOU resistance is needed, `realpath` followed by `open(path)` is not complete proof. Design to **open relative to a held directory object** and inspect properties on the file descriptor itself where the platform supports it.

## 9. Node.js: comparing path components, not string prefixes

Node.js provides `path.resolve`, `path.relative`, and `fs.realpath`. These can verify that an **existing** file lies beneath a trusted root.

```js
import path from "node:path";
import { promises as fs } from "node:fs";

const ROOT = "/srv/app/published-docs";

const APPROVED_FILES = Object.freeze({
  terms: "terms-v2.pdf",
  guide: "guide-v4.pdf",
  form: "application-form.pdf",
});

function isStrictChild(rootReal, targetReal) {
  const relative = path.relative(rootReal, targetReal);

  return relative !== "" &&
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative);
}

export async function resolvedApprovedPath(rawKey) {
  if (typeof rawKey !== "string" ||
      !Object.hasOwn(APPROVED_FILES, rawKey)) {
    throw new Error("DOCUMENT_NOT_ALLOWED");
  }

  const rootReal = await fs.realpath(ROOT);
  const target = path.join(rootReal, APPROVED_FILES[rawKey]);
  const targetReal = await fs.realpath(target);

  if (!isStrictChild(rootReal, targetReal)) {
    throw new Error("PATH_OUTSIDE_ALLOWED_ROOT");
  }

  const info = await fs.stat(targetReal);
  if (!info.isFile()) {
    throw new Error("NOT_A_REGULAR_FILE");
  }

  return targetReal;
}
```

**Why use `path.relative` instead of string prefix?**

- Root `/srv/app/docs` will not be treated as the parent of `/srv/app/docs-backup`.
- Path components are compared according to the platform/path module semantics.
- If target is outside root, `path.relative` produces `..`, a relative path starting with a parent component, or an absolute path if on another drive.
- `relative === ""` indicates the root itself, not a child file.

**Limitation:** This function returns a path checked at **one point in time**. A subsequent `fs.readFile(targetReal)` can still race if path parts are altered by an attacker. It is not a symlink/rename-race-proof opener. Thus, use this pattern only for service-controlled write storage; in areas modifiable by untrusted actors, use platform-appropriate safe opening or move to a key/object-scoped storage service.

Specifically, `path.relative` handles **paths**, not whether the user has permission to read the file. Private APIs must verify owner/tenant from trusted metadata before returning content.

## 10. Symlinks, hard links, and TOCTOU: issues of the real file object

### 10.1. Symlinks can lead outside root

Suppose:

```text
Allowed root: /srv/app/published-docs/
Visible entry: /srv/app/published-docs/latest.pdf
Symlink target: /srv/app/private/internal-report.pdf
```

A lexical check looking only at `/srv/app/published-docs/latest.pdf` concludes "the path is inside root." However, if the application follows symlinks, the actual opened file lives in `/srv/app/private`.

**How to handle:**

- If symlinks are unnecessary, reject them at open time using appropriate no-follow APIs.
- If symlinks within root are required, verify the **real target** and permissions, while still accounting for races if external actors can modify links.
- Never call `normalize` alone and assume symlinks are handled.
- Protect directory write permissions and prevent users from swapping symlinks between check and open.

### 10.2. What is TOCTOU?

**Time-of-check to time-of-use** occurs when an application checks a path at time T1, then opens/deletes/writes the file at T2. In between, an actor with filesystem permissions can replace the entry or directory.

```mermaid
sequenceDiagram
    participant App
    participant FS as Filesystem
    participant Other as Concurrent writer
    App->>FS: realpath / stat(candidate)
    FS-->>App: "Appears inside root"
    Other->>FS: rename / swap symlink
    App->>FS: open(candidate)
    FS-->>App: May be a different object
```

An earlier `toRealPath` or `realpath` check **does not permanently bind** a path to an inode/file object. Restricting root write permissions, opening through directory handles, inspecting already-opened descriptors, and using storage object IDs reduce race opportunities.

### 10.3. Hard links and mount/reparse points

- **Hard links** are multiple names pointing to the same file object; a name inside root does not prove its contents were created inside root or are authorized for sharing. Hard-link creation permissions and filesystem policies matter.
- **Mount points/bind mounts** can attach another tree beneath a valid path. Being "under root" path-wise may not suffice if policy forbids crossing filesystems/devices.
- **Windows reparse points/junctions** can redirect targets invisibly to string checks.
- **Network shares** can carry different semantics/consistency from local filesystems.

If the threat model prohibits crossing filesystems/mounts, OS/infrastructure APIs supporting those constraints are required, not merely `startsWith(root)`.

### 10.4. SecureDirectoryStream in Java

Java NIO provides `SecureDirectoryStream` on certain filesystems/providers, allowing operations relative to an already-opened directory stream to mitigate some race conditions. **Not every environment supports it**; code must check `instanceof` and fail closed if this property is mandatory.

```java
import java.io.IOException;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.SecureDirectoryStream;
import java.nio.file.StandardOpenOption;
import java.nio.file.OpenOption;
import java.util.Set;

public final class DescriptorRelativeOpen {
    public static SeekableByteChannel openSingleFile(
        SecureDirectoryStream<Path> root,
        String approvedBasename
    ) throws IOException {
        // Caller passes only a basename from the server registry.
        // Never accept raw path from request.
        Path name = Path.of(approvedBasename);
        if (name.isAbsolute() ||
            name.getNameCount() != 1 ||
            name.toString().equals(".") ||
            name.toString().equals("..")) {
            throw new IllegalArgumentException(
                "Invalid approved basename"
            );
        }

        Set<OpenOption> options = Set.of(
            StandardOpenOption.READ,
            LinkOption.NOFOLLOW_LINKS
        );
        return root.newByteChannel(name, options);
    }

    public static void example(Path trustedRoot)
            throws IOException {
        try (DirectoryStream<Path> stream =
                Files.newDirectoryStream(trustedRoot)) {
            if (!(stream instanceof SecureDirectoryStream<?>)) {
                throw new IOException(
                    "Secure directory operations unsupported"
                );
            }

            @SuppressWarnings("unchecked")
            SecureDirectoryStream<Path> secure =
                (SecureDirectoryStream<Path>) stream;

            try (SeekableByteChannel channel =
                    openSingleFile(secure, "terms-v2.pdf")) {
                // Read bytes through channel with dedicated quota.
            }
        }
    }
}
```

This illustrates a **relative open mechanism**, not a complete download service. Production code must add key mapping, permissions, size limits, provider-appropriate `fstat`-equivalent/attribute checks, exception handling, quotas, and lifecycle management. Filenames must come from a trusted registry; a single-component `Path.of` and `NOFOLLOW_LINKS` do not control write permissions on file contents.

## 11. URL decoding, Unicode, and Linux/Windows differences

### 11.1. Do not validate one representation and use another

A request path can pass through:

```text
HTTP client
  -> URL parser / percent decoding
  -> web framework route binding
  -> business validation
  -> storage mapping
  -> filesystem API
```

If validation runs **before** decoding while the filesystem receives the path **after** decoding, structurally significant characters can appear later. Conversely, uncontrolled repeated decoding can break consistency across routers, proxies, and apps.

**Safe direction:** avoid accepting paths from clients when only a document key is needed. If an API truly must accept a relative name, designate **one responsible decoding layer**, validate on the exact representation the program actually uses, and never decode again afterward without re-validating.

### 11.2. Distinguish paths, URLs, and object storage keys

- **Filesystem path:** semantics decided by OS/filesystem, including separators, absolute paths, symlinks, and mounts.
- **URL path:** involves percent encoding, query/fragment, and URL parsers; cannot automatically be treated as a local filesystem path.
- **Object storage key:** a key inside an object storage service, possibly using `/` as a grouping character rather than an actual OS directory; must consider bucket/namespace policies and object permissions.
- **Archive entry name:** a name inside ZIP/TAR with its own syntax and extraction rules.

Do not use `encodeURIComponent` to "sanitize" raw filesystem paths. URL encoding represents **URL components**, whereas filesystems must receive file identities/paths through their own policy.

### 11.3. Windows-specific cases

On Windows, concepts beyond POSIX must be considered:

| Topic | What to control |
| --- | --- |
| Drive-qualified path | `C:\\...` is not a relative basename. |
| UNC/network share | `\\\\server\\share\\...` can redirect target to a network location. |
| Drive-relative path | Forms like `C:report.txt` have different semantics from absolute drive paths. |
| Separator | Backslash is usually a path separator; do not check `/` only. |
| Reserved names | `CON`, `NUL`, `PRN`, `AUX`, and other device names have special semantics. |
| Alternate Data Streams | `:` can carry stream semantics on NTFS. |
| Case folding | Case sensitivity depends on filesystem/config; raw string equality can fail. |
| Trailing spaces/dots | Some Windows APIs/filesystems normalize names non-obviously. |
| Reparse points | Directory junctions/links can alter the access target. |
| Long-path syntax | Special path prefixes and namespaces should not be accepted from clients. |

**Do not build a single regex** and declare all Windows filesystems safely supported. The allowed filename set should be server-defined; final paths must be verified with actual platform/API semantics. For uploads, store under random server-generated names rather than using original filenames as paths.

### 11.4. Unicode and normalization

Unicode can represent visually identical names in multiple ways; some filesystems perform normalization or compare names with specific semantics. For **file identity**, do not blindly apply lowercasing or Unicode normalization and ignore collision risks or DB-vs-filesystem mismatches.

- Use server-generated opaque IDs/storage keys for private files.
- If a user display name is needed, store it **separately from the storage path**.
- Define normalization/case folding by contract and enforce uniqueness at the metadata layer.
- Never treat "Unicode normalization performed" as proof that a path is in the allowlist.

## 12. Tenant and action-based authorization on files

A valid root can hold documents for multiple customers. Thus, file allowlists must be paired with **object-level authorization**.

Example:

```text
Client sends: document_id = "doc_456"
Session: tenant_A
Metadata DB:
    doc_456.owner_tenant = tenant_B
    doc_456.storage_key = "objects/7e/..."
Result: 403/404 per API policy, file is not opened.
```

A server flow:

```mermaid
flowchart LR
    A["Document ID"] --> B["Validate ID syntax"]
    B --> C["DB lookup with parameterized query"]
    C --> D{"Owner/ACL/tenant valid?"}
    D -->|"No"| E["Deny, do not open file"]
    D -->|"Yes"| F["Server-managed storage key"]
    F --> G["Open/read with root/object policy"]
    G --> H["Response + audit"]
```

Never take tenant ID from a query string and treat it as authoritative. Identity, roles, and tenant scope must come from an authenticated context or be checked against proper ACLs.

### Action-specific differences

| Action | Typical risk | Additional requirements |
| --- | --- | --- |
| Read/download | Unauthorized content disclosure | ACL, file ID, safe open, response headers |
| Create/upload | Write outside root, overwrite existing file | Server-generated name, exclusive create, quota |
| Replace | Overwriting another file's contents | Update permission, versioning, atomic replace |
| Delete | Deleting wrong file/directory | Delete permission, fixed identifier, descriptor-based unlink if needed |
| List/search | Exposing names/metadata of other files | Tenant-filtered queries, never expose raw directory listings |
| Move/rename | Cross-ownership/namespace swap, races | Check both source and destination, permissions, atomic operation |
| Extract/archive | Zip Slip and symlink entries | Sandbox extraction, entry validation, and quotas |

An allowlist applied to **reads** must not automatically apply to **writes/deletes**. Higher-risk actions generally require stronger permissions and invariants.

## 13. Upload: display name is not a storage path

An uploaded file might have original name `quarterly-report.pdf`. This name is for **display**, not a path the server is allowed to write into an arbitrary directory.

### Recommended design

1. Generate an **unpredictable/unique file ID** on the server.
2. Use a storage key based on the ID or server-managed tenant/partition; never base it on the original name.
3. Enforce upload permissions, size limits, file counts, content type, and appropriate content processing.
4. Create files under a protected root with `CREATE_NEW`/exclusive create semantics.
5. Set minimal file permissions so users cannot modify each other's files via the filesystem.
6. Record `file_id`, `owner`, `storage_key`, `original_display_name`, and version metadata in the DB.
7. When retrieving, query by ID and verify permissions; never accept paths from clients.

Separated naming example:

```text
original_display_name:
    quarterly-report.pdf

server_file_id:
    file_01H...

storage_key:
    2026/11/7f/4c/<server-generated-id>

Storage path is constructed from server data,
not from original_display_name.
```

**Do not merely strip `/` and `\\` from the filename and use it as the storage name.** Collisions, case folding, reserved names, trailing dots/spaces, Unicode aliases, and unintended overwrites can still occur. A server-generated opaque ID eliminates multiple risk classes.

### Content-type and extensions

- `.pdf` in a name does not prove the actual content is PDF.
- Upload HTTP `Content-Type` can be client-declared.
- Inspect magic bytes/formats and process files with appropriate parsers; dangerous formats may need sandboxes/AV/review workflows.
- Valid file format does not grant the sender permission to place it at a special path.
- Prevent uploads from becoming scripts/configs/templates executed by the web server.

**Path allowlists and file content checks are two separate boundaries**, both needed when handling user-supplied files.

## 14. Archive extraction: another allowlist for each entry

ZIP/TAR files can contain many **entry names**. If a program takes entry names and joins them directly to a destination directory, paths outside the extraction area can be created (*Zip Slip/path traversal*).

Wrong pattern:

```java
// UNSAFE if entry.getName() is untrusted.
Path target = extractRoot.resolve(entry.getName());
Files.copy(zipStream, target);
```

Basic lexical check:

```java
Path root = extractRoot.toAbsolutePath().normalize();
Path target = root.resolve(entry.getName()).normalize();

if (!target.startsWith(root) || target.equals(root)) {
    throw new IOException("Archive path outside destination");
}
```

**This is only a necessary first step, not sufficient** in environments where directories can change during extraction. An entry can target an existing symlink, archives can include link entries, or directory/file creation can race. For untrusted archives:

- Extract inside a **freshly created, isolated, worker-owned workspace**; never extract directly into live data directories.
- Reject absolute paths, parent traversal, and entries outside allowed types.
- Control symlink/hardlink entries per actual ZIP/TAR format and extractor behavior; simplest is **disallowing links** unless business needs require them.
- Cap total entry count, total decompressed bytes, depth, compression ratio, time, and disk quota.
- Use exclusive creation to prevent unintended overwrites.
- If extracted files must be published, **publish** via a review/atomic move workflow from the safe workspace into identified storage.

Never assume `normalize` alone stops symlinks or races. Do not apply local filesystem assumptions identically to object storage or archive formats.

## 15. Download response: do not inject filename into another syntax

After selecting the right file, the application typically builds an HTTP response:

```http
Content-Type: application/pdf
Content-Disposition: attachment; filename="guide.pdf"
```

Header values must be built using the framework's proper API rather than concatenating raw filenames containing CR/LF or quotes. For localized display names, use a `Content-Disposition` helper supporting `filename*`/RFC 5987 when compatible with target clients.

**Separate layers:**

- Path allowlist: decides which file may be opened.
- Authorization: who is allowed to view the file.
- MIME/content validation: real file format and browser handling policy.
- Content-Disposition/header encoding: safely presenting the filename in HTTP headers.
- HTML output encoding: when filenames are rendered on a web page.
- Log neutralization: when filenames are written to logs/audits.

Never take a URL-encoded or HTML-escaped filename and use it as a filesystem path. A string "safe" for headers or HTML does not mean accessing that file is authorized.

## 16. File path allowlist test matrix

Run tests using **test directories and dummy documents** in an isolated environment. Never test by reading real sensitive files on the machine or unauthorized resources.

| Test case | Input/setup | Expected outcome |
| --- | --- | --- |
| Valid file key | `terms` | Reads the exact server-mapped file. |
| Disallowed file key | `secret` | Rejected before filesystem access. |
| Key with path traversal | `../terms` | Does not match registry; file not opened. |
| Absolute key | `/srv/private/file` | Does not match registry. |
| Windows path key | `C:\\private\\file` | Does not match registry. |
| UNC key | `\\\\server\\share\\file` | Not accepted as a valid basename. |
| Protocol-like key | `file:///tmp/a` | Not interpreted as a URL/path. |
| Wrong type key | `null`, object, array | Rejected by schema validation. |
| Empty/oversized key | `""`, very long string | Rejected per contract. |
| Root-like sibling | `/srv/app/docs-backup` | Rejected by component containment. |
| Relative parent | `../private/a.pdf` | Does not escape allowed root. |
| Dot segments | `docs/./../private` | Even after normalize, cannot escape. |
| Double separator | `//host/path` | Does not become root/remote path. |
| Percent-encoded path | Values with `%2e`, `%2f` after decode | Not decoded and used as raw out-of-policy path. |
| Double encoding | Representations decoded twice | No unexpected decode after validation. |
| URL query/fragment | `name.pdf?x=1` | Query not treated as filename. |
| Case mismatch | `TERMS` | Follows key contract, not filesystem case folding. |
| Unicode alias | Visually similar names with distinct bytes | Distinguishes ID/normalization per policy. |
| Symlink outside root | Link in root pointing outside | Rejected by realpath/no-follow/open policy. |
| Symlink inside root | Link pointing to file inside root | Consistently allowed or rejected per policy. |
| Symlink swap | Actor swaps link between check/open | Does not escape root with race-resistant open; or environment blocks actor writes. |
| Directory instead of file | Key pointing to directory | Rejected, not passed to file-reading stream. |
| Special file | Device/FIFO/socket | Not opened as regular document. |
| Hard link / mount | Entry under root from another source | Clear ownership/trust policy; not path-only. |
| Missing file | Valid key, missing file | Controlled error, no fallback to raw path. |
| Oversized file | File exceeds MAX_BYTES | Blocked by quota; no unbounded read. |
| Empty file | 0-byte file | Allowed/rejected per business rules, not confused with path error. |
| Wrong tenant | ID belongs to tenant B, caller A | Authorization blocks **before** open. |
| Write permission | Read-only user attempts update | Denied by action-specific ACL. |
| Upload filename | Original name contains slash/colon | Name used for display only, file saved under server ID. |
| Concurrent uploads | Two files with same original name | No overwrite, independent storage IDs. |
| ZIP entry traversal | Entry contains parent segments | No file created outside extract sandbox. |
| ZIP symlink entry | Archive has external link | Rejected per archive policy. |
| URL/header output | Display name has quotes/CRLF | HTTP header properly escaped/serialized. |
| Stored data | Legacy path-like field from DB | Not used as filesystem path unless verified by trusted mapping. |
| Alternate runtimes | Windows/Linux/cloud | Suite runs against actual platform/parser/permissions. |
| Log/audit | User requests out-of-allowlist file | Useful audit event without leaking sensitive paths. |

### 16.1. Key allowlist test with JUnit 5

Example testing the `PublicDocumentReader` class from Section 7. Dummy files are created inside `@TempDir` and **contain no sensitive data**:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class PublicDocumentReaderTest {
    @TempDir
    Path root;

    @Test
    void readsOnlyRegisteredDocument() throws Exception {
        Files.writeString(
            root.resolve("terms-v2.pdf"),
            "PUBLIC_LAB_DOCUMENT",
            StandardCharsets.UTF_8
        );

        PublicDocumentReader reader =
            new PublicDocumentReader(root);

        String content = new String(
            reader.readByKey("terms"),
            StandardCharsets.UTF_8
        );

        assertEquals("PUBLIC_LAB_DOCUMENT", content);

        assertThrows(
            IllegalArgumentException.class,
            () -> reader.readByKey("../private")
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> reader.readByKey("/tmp/private")
        );
    }

    @Test
    void rejectsDirectoryAsDocument() throws Exception {
        Files.createDirectory(root.resolve("terms-v2.pdf"));
        PublicDocumentReader reader =
            new PublicDocumentReader(root);

        assertThrows(
            java.io.IOException.class,
            () -> reader.readByKey("terms")
        );
    }
}
```

This test verifies the registry and resource type, **not resistance to all symlink races**. To test containment/symlinks:

- Create a canary file **outside** the test root.
- Create a symlink **inside** the root pointing to the canary if the OS/test user permits symlink creation.
- Ensure the reader rejects it and does not return the canary token.
- If the platform disallows symlink creation, mark it clearly as **SKIPPED/INCONCLUSIVE**, never turning it into PASS.
- For classes using descriptor-relative open, verify file type on the opened descriptor and write permissions on root.
- To verify strong race resistance, use a controlled concurrent rename/swap test worker/fixture with instrumentation, rather than attacking the system filesystem.

### 16.2. Property-based and integration tests

Beyond fixed strings, generate a small set of inputs containing slashes, backslashes, dots, colons, percent signs, Unicode, null/control characters, and special names. Do not let a fuzzer create unbounded paths or files.

Integration tests should cover:

1. HTTP endpoints invoking the **real storage service** rather than mock helpers.
2. Requests rejected before the process opens files outside the allowlist.
3. Metadata, principal, and tenant verified before file access.
4. File uploads creating server-generated names without overwriting or appearing outside the upload directory.
5. Download responses having appropriate Content-Disposition/MIME.
6. Archive extraction inside an isolated workspace not escaping root and enforcing quotas.
7. When a file is missing or permission fails, the service does not fall back to a client-supplied path.
8. When changing runtime/storage backends, symlink/canonicalization properties are re-tested in the target environment.

## 17. Operations and defense in depth

Even when an API uses a file allowlist, a process remains at risk if it holds overly broad permissions or if storage can be modified by other actors.

### Recommended operational controls

- **Least privilege:** the process runs under an account permitted to read only needed areas, with no arbitrary access to out-of-scope secrets/configs.
- **Filesystem ACLs/permissions:** directory roots, mapping metadata, and file contents are writable only by trusted actors/deployments.
- **Mount/container isolation:** minimize the filesystem exposed to the process; separate uploads from code/config and public files.
- **OS-specific protections:** no-follow, descriptor-relative open, exclusive create, and sandboxes/namespaces as needed.
- **Storage IAM:** for object storage, scope bucket/prefix/key operations with service-specific credentials and application-layer tenant/role policies.
- **Quotas:** byte count, file count, disk usage, upload size, read size, request rate, and concurrent streams.
- **Monitoring:** track invalid key requests, containment failures, permission errors, symlink attempts, and unexpected storage misses.
- **Audit:** record key/file ID, action, principal, outcome, and request ID; avoid logging raw paths containing secrets or unnecessary info.
- **Release/testing:** run security tests against the real platform/filesystem and storage provider, especially after mount, permission, or runtime changes.

### Why filesystem permissions alone cannot be relied upon

If a service has permission to read a secrets directory, path injection can abuse the **service's own permissions** to retrieve secrets even though the user lacks direct access. Reducing process privileges limits damage, yet API design must still **prevent requests from translating into arbitrary paths**.

Conversely, a perfect key allowlist cannot protect data if another process or actor is permitted to modify the mapped file and alter its contents. File security requires **identity/authorization + storage integrity + runtime permissions**.

## 18. Common misconceptions

- **"Prepending a root prefix to the client path is safe."** `..`, aliases, symlinks, or absolute paths can alter the real target.
- **"String `startsWith(root)` is a containment check."** It can falsely accept directories sharing the same prefix; compare Path components.
- **"Blocking `../` is enough."** Path representations, decoding, Windows separators, and symlinks are more complex than a blacklist.
- **"A file ending in `.pdf` is safe to read."** Extension determines neither path identity nor authorization.
- **"`normalize` automatically resolves symlinks."** Normalization is primarily lexical; realpath differs from normalize.
- **"`realpath` then `readFile` guarantees immunity to all races."** The target can change between check and open if untrusted actors have write permissions.
- **"`O_NOFOLLOW` blocks symlinks across the entire path."** For multi-level paths, it typically protects only the final component of that open call; proper traversal is required.
- **"Any file under root can be viewed by any tenant."** Object/tenant authorization remains mandatory.
- **"A user filename is just a harmless string."** When used as a path, it becomes a resource-access directive.
- **"URL encoding blocks path traversal."** URL component encoding is not filesystem authorization.
- **"Lowercasing/Unicode normalization is enough."** It can distort identity/collisions; explicit contracts and mappings are required.
- **"Checked at upload, so no need to check at download."** Permissions, file contents, and path mappings can change.
- **"Using the original upload name avoids duplicates."** Original names can collide, contain path syntax, or cause overwrites.
- **"Extracting a ZIP into a separate folder is automatically safe."** Entry names and symlink/extraction races must still be addressed.
- **"An allowlist means files can never be altered."** Storage permissions/integrity are separate controls.
- **"With containers, the process cannot access the wrong file."** Container/mount isolation depends on configuration and does not replace API policies.
- **"Testing the happy path is enough."** You must test path aliases, symlinks, permissions, concurrency, and action-specific rights.
- **"One safe helper function proves all handling paths are safe."** Wrappers, background workers, or exporters might open paths with different code.

## 19. Code review checklist: File path allowlist

1. Can the feature accept a **file ID/key** instead of a raw filesystem path?
2. Is the mapping from ID to path/storage key server-generated and protected from user modification?
3. Which IDs is the user allowed to list/open; is authorization enforced per principal/tenant/action?
4. Is concatenating raw input into `open`, `readFile`, `Files.copy`, `delete`, `rename`, or archive extraction paths avoided?
5. For static files, is there a fixed key → basename mapping and a deployment-managed directory?
6. If using a directory-root allowlist, are root and target canonicalized and verified by Path/relative components rather than string prefix?
7. If the file does not exist yet, does creation use a trusted parent, server-generated basename, and exclusive open?
8. Is the symlink policy explicit: rejected, or allowed only to targets within root without races?
9. If directories can be modified by external actors, are descriptor-relative/no-follow opens or safe storage services used instead of check-then-open?
10. Are hard links, mounts/bind mounts, Windows reparse points, UNC, drive paths, and OS-specific semantics accounted for per environment?
11. Are raw URL paths, percent decoding, filesystem paths, and object storage keys kept distinct?
12. Is the original upload filename separated from the storage path and used only for display and response headers?
13. Are real file types verified, bytes/timeouts/concurrency bounded, and directories/devices prevented from being opened as regular files?
14. For web-served files, are Content-Disposition/MIME/header outputs built with appropriate APIs?
15. For ZIP/TAR, is there an isolated extraction sandbox rejecting absolute/parent/link entries and enforcing quotas?
16. For update/delete/move operations, are both source/destination, action permissions, atomicity, and race conditions checked?
17. Do tests include canary files outside root, symlinks inside root, sibling-prefix directories, and Windows variants where applicable?
18. Do tests verify **no file outside root is opened**, rather than merely checking that HTTP returns an error or omits sensitive strings?
19. When filesystem/storage changes, are regression tests re-run on the exact OS/mount/provider and process privileges?
20. Are denied requests audited by file ID/action/outcome without leaking sensitive filesystem info?

**Core principle:** **an allowlist must restrict the permitted file objects, not merely check whether a path string looks valid**. Prefer identifying files by key/ID and mapping to server-controlled storage; check user/tenant permissions before operations; use path-component containment and realpath when needed, while addressing symlinks/TOCTOU at open time if storage has untrusted writers. Combine least-privilege filesystem permissions, resource limits, and testing in the real deployment environment to protect both confidentiality and integrity of file data.
