# Related path traversal: protecting file path boundaries in injection prevention

> **Chapter:** Files and paths  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Scope:** Path traversal (directory traversal), related mechanisms such as local file inclusion, unsafe file download/upload, Zip Slip, symlink traversal, URL path decoding, and intersections with command injection. The focus is **preventing untrusted data from selecting resources outside the allowed scope**, rather than merely filtering a few dangerous strings.

## Learning objectives

After this lesson, you can:

1. Explain **path traversal** and why it is a **path/resource boundary** violation, related to injection yet distinct from SQL or OS command injection.
2. Analyze untrusted input sources reaching **filesystem sinks** such as file open, download, write, delete, archive extraction, or report generation.
3. Distinguish `../`, absolute paths, POSIX/Windows separators, URL encoding, Unicode, symbolic links, and filesystem aliases.
4. Avoid insufficient measures like `replace("../", "")`, string prefix comparisons, extension filtering, or calling `normalize` alone.
5. Build an **ID → server-managed metadata → authorized file** model, or a fixed root + segment allowlist, canonical path containment, and restricted filesystem capabilities.
6. Recognize **time-of-check/time-of-use (TOCTOU)** and know when to operate via directory handles/`openat`-style APIs to prevent symlink races.
7. Handle upload, download, archive extraction, static file hosting, and template/resource loading separately.
8. Write tests for POSIX/Windows, symlinks, archives, permissions, URL decoding, and concurrency to verify no out-of-scope access occurs.

## 1. What is path traversal?

**Path traversal** (also called *directory traversal*) occurs when an application allows a user or external data source to influence a file path, and the operating system or library resolves that path to access a resource **outside the allowed directory or resource set**.

An example endpoint:

```http
GET /api/files/download?name=report-2026.pdf
```

The backend intends to read only reports inside:

```text
/srv/app/reports/
    report-2026.pdf
    summary-2026.pdf
```

However, if the code concatenates `name` into the path without control, meaningful components like `..` can direct the lookup to a file outside `/srv/app/reports/`.

Example to **illustrate syntax**:

```text
Valid name:                  report-2026.pdf
Input with traversal:        ../private/demo.txt
Concatenated path:           /srv/app/reports/../private/demo.txt
Normalized path:             /srv/app/private/demo.txt
```

`demo.txt` is a placeholder filename, not a suggestion to access a real system. The key point is that **the `..` component carries directory navigation semantics**, unlike ordinary text. When a filesystem API receives a path, that string becomes a **resource-selection directive**.

### 1.1. Common consequences

- **Arbitrary file read:** reading documents or configurations outside the user's authorized scope.
- **Arbitrary file write/overwrite:** replacing other files, altering configuration, or writing to unintended locations.
- **File deletion/rename:** deleting or moving out-of-scope files.
- **Indirect information disclosure:** differing error responses revealing file existence, access permissions, or directory structure.
- **Vulnerability chaining:** reading a file containing tokens/secrets and reusing them in another action; writing a file to a location that can be executed or served by the server.

Actual impact also depends on process privileges, filesystem layout, container mounts, ACLs, symlinks, and business authorization. **Not every `../` string succeeds** — exploitation requires a path from input to an out-of-policy resource operation.

### 1.2. Is path traversal an injection?

In SQL injection, untrusted data is concatenated into **SQL syntax**. In command injection, input is interpreted as **shell syntax**. In path traversal, input influences **path syntax and resource resolution**.

They share the same defensive principle:

> **Do not let external data control the structure or permissions that an application uses to perform an action.**

However, path traversal has specific mechanisms and controls: **resource policies, path component validation, canonicalization, filesystem handles, permissions, and authorization**. SQL- or HTML-style quote escaping does not solve path issues.

## 2. Where can path traversal arise?

Download endpoints are not the only place associated with path traversal.

| Scenario | Controllable data | Impact to examine |
|---|---|---|
| File download | `name`, `fileId`, `folder` | Reading outside directory/permissions |
| File upload | `filename`, `relativePath` | Overwriting files, placing files in dangerous locations |
| Images/avatars | Storage key, thumbnail path | Reading/modifying another user's files |
| Export report | Output filename, directory | Writing to arbitrary paths, leaking artifacts |
| Import CSV/XML | Source filename | Opening unintended source files |
| Archive extraction | Entry name inside ZIP/TAR | **Zip Slip** when extracting outside output root |
| Static file server | URL path mapped to filesystem | Escaping web root, exposing private files |
| Localization/template | `locale`/`templateName` | Loading arbitrary templates/configs |
| Plugin/resource loader | Module, icon, document path | Loading files or code outside allowlist |
| Backup/restore | File destination, archive member | Writing/restoring out of scope |
| Log viewer | Log filename/query | Reading another tenant's logs or other files |
| Symlink/hardlink | Target and directory entries | Bypassing containment even when input is a valid name |

### 2.1. Sources may pass through multiple steps

Untrusted data sources include:

- HTTP query, route parameters, JSON body, multipart `filename`.
- Message queues or partner webhooks.
- Filenames and entry paths inside an uploaded archive.
- Database values previously entered by users.
- Object storage metadata provided by clients or external systems.
- Filenames suggested by AI models, OCR tools, or automated systems.

**Stored path traversal** can arise when a value is saved to the DB one day and a worker uses that value to open a file days later. "Already stored in the DB" does not make a path trusted.

### 2.2. Sinks to audit

Sensitive operations include:

```text
read/open
write/create/truncate
delete/unlink
rename/move/copy
list directory
extract archive
load template/config/resource
invoke external tool with filename
resolve object-storage key
```

Defenses must be applied **where the final resource is decided**. If one service validates a path and then passes the raw path to another library with different resolution rules, the boundary can be bypassed.

## 3. Why is a path string not "flat" data?

A path is interpreted according to the rules of the filesystem, operating system, libraries, and sometimes URL/router layers.

### 3.1. Relative paths and `..` components

On many systems, `.` refers to the current directory and `..` refers to the parent directory. For example:

```text
base:           /srv/app/reports
user input:     2026/../summary.csv
normalized:     /srv/app/reports/summary.csv
```

Not every `..` escapes the root, but **letting users control arbitrary relative paths** makes the permission model much harder to guarantee.

### 3.2. Absolute paths

Even without `..`, users can supply an **absolute path**. Some APIs, such as Node.js `path.resolve`, give precedence to absolute components; never assume "prepending root keeps it under root."

```text
POSIX absolute:  /var/data/demo.txt
Windows drive:   C:\data\demo.txt
Windows UNC:     \\server\share\demo.txt
```

These examples only illustrate path forms. Do not rely on a simple string check like "no `../`" to handle all absolute paths, drive-relative paths, UNC paths, or another volume's root.

### 3.3. Different separators

POSIX normally uses `/`; Windows uses both `\` and `/` in many APIs. A system receiving a URL path through a Linux proxy and forwarding it to a Windows worker can interpret the same string under **two different separator rule sets**.

For example, the text `..\demo.txt` may have no traversal meaning when a POSIX parser treats backslash as an ordinary character, yet it can act as **parent traversal** in a Windows API. Therefore, tests must target **the exact platform that resolves the path**.

### 3.4. URL percent encoding and multiple decoding layers

In HTTP, sequences like `%2e` and `%2f` can be decoded into dots and slashes. A pipeline consisting of CDN → reverse proxy → router → application → filesystem may decode at multiple points.

Illustrative example:

```text
Raw URL component:        %2e%2e%2fprivate%2fdemo.txt
After one URL decode:     ../private/demo.txt
```

If the validation layer and execution layer inspect **two different representations** (one un-decoded, one decoded), filters can be bypassed. Conversely, **arbitrary repeated decoding** can also turn literal data into separators unintended by the application.

**Rule:** clearly define which layer decodes, **normalize input once intentionally according to protocol**, and ensure validation and use operate on **the same representation**. Do not build a "decode until unchanged" loop as a sanitizer.

### 3.5. Symlinks and filesystem aliases

A path that appears to be inside root can point outside via a **symbolic link**:

```text
/srv/app/reports/
    report-2026.pdf
    shared -> /srv/app/private/
```

With `shared/demo.txt`, lexical path comparison sees the prefix `/srv/app/reports/`; however, **filesystem resolution** can lead to `/srv/app/private/demo.txt`. This differs from `..`: no traversal segment exists in the input, yet the boundary is still crossed.

Windows also has **reparse points/junctions**; Unix also has hard links and mount points. "No symlinks" must be enforced by permissions/FS APIs, not merely string checks.

### 3.6. Windows-specific cases

Windows supports drive letters, drive-relative paths, UNC/network shares, device paths, and alternate data streams. Normalization rules, case sensitivity, trailing spaces/dots, and reserved device names can differ across APIs and filesystems.

Do not write a custom function to "strip `..\` and `../`" and use it cross-platform. If the product runs on Windows, use **Windows-aware path handling**, strict name allowlists, file-opening APIs with appropriate policies, and tests for reparse points/UNC.

## 4. Insufficient measures

### 4.1. Replacing `../` only

```python
# UNSAFE:
filename = user_input.replace("../", "")
path = "/srv/app/reports/" + filename
```

This approach depends on exact text forms, misses alternate separators or encodings, and can transform one string into another unintended path. It is not a resource policy.

### 4.2. Checking extension only

```python
# INSUFFICIENT:
if user_path.endswith(".pdf"):
    open(base_dir + "/" + user_path, "rb")
```

An extension does not prove a file belongs to an allowed directory/tenant. A relative path outside root can still end with `.pdf`; a symlink can also point to any file.

### 4.3. Normalizing path only

```js
// INSUFFICIENT: normalize does not prove containment.
const resolved = path.normalize(userPath);
```

Normalization can turn `a/../b` into `b`, but an absolute path or multiple `..` segments can still escape the root. Moreover, lexical normalization usually **does not resolve symlinks**.

### 4.4. String comparison with `startsWith(base)`

Suppose the root is `/srv/app/reports`; then `/srv/app/reports-backup` also starts with the same string. Comparing a **string prefix** is not equivalent to comparing **path components**.

```python
# UNSAFE: matching string prefix does not mean same subtree.
if str(candidate).startswith(str(base)):
    return open(candidate, "rb")
```

Use a component-aware path comparison API on an **appropriately resolved path**, or better yet, **do not let users specify arbitrary paths**.

### 4.5. HTML/SQL escaping or shell quoting

HTML escaping turns HTML-significant characters into text in HTML; SQL parameterization prevents data from being parsed as SQL syntax. Neither technique **ensures a file path lies beneath a root**.

If a path is passed into a command string, **OS command injection** also applies; separate executable + argv and validate the path separately. Two distinct boundaries require two separate defenses.

## 5. Preferred design: opaque ID instead of raw path

The simplest way to reduce traversal surface is **never accepting arbitrary filenames/paths from requests**.

### 5.1. ID-based API

Instead of:

```http
GET /api/download?path=2026/customer-42/invoice.pdf
```

Use:

```http
GET /api/files/9a89f2c7-98b4-47d3-8b26-4fbaf5a58248/download
```

The backend performs:

1. Authenticate the user and determine the tenant.
2. Look up the file record by validated ID.
3. Check permissions **for that exact file record**.
4. Retrieve the **server-issued** storage key from upload time, not from the raw request.
5. Access storage through a scoped, least-privilege API.
6. Return data with policy-compliant headers/MIME/download name.

### 5.2. Separating metadata and storage key

```text
File record:
  id:           9a89f2c7-98b4-47d3-8b26-4fbaf5a58248
  tenant_id:    tenant-42
  owner_id:     user-8
  display_name: invoice.pdf
  storage_key:  9a89f2c798b447d38b264fbaf5a58248.bin
  content_type: application/pdf
  size_bytes:   24819
```

`display_name` is data for display/download, **not a filesystem path**. `storage_key` is server-generated and contains no arbitrary slashes; when reading, retrieve it from protected metadata and verify integrity/permissions.

**A UUID-shaped ID does not prove authorization.** Users might know or guess someone else's ID; the backend must check tenant, owner, role, object permissions, and file status.

### 5.3. Do not let metadata become filesystem policy

If the `storage_key` field in the database was previously imported from a partner or can be modified directly by users, it remains untrusted data. Enforce a key schema/allowlist provably free of path separators, or migrate keys to a controlled server-owned structure.

Ideally, separate two APIs:

- **Logical file access:** accepts a file ID and handles permissions.
- **Storage adapter:** accepts a server-issued storage key and uses a fixed root/bucket; never accepts raw user paths.

This is the **capability minimization** model: a service can only operate on the resource set granted to it, rather than opening any path the process has permissions to access.

## 6. When a filename must be accepted: define a clear input allowlist

Some APIs must accept a **single filename**, e.g., requesting `invoice-2026.pdf` inside a fixed directory. If the business logic does not require nested folders, **do not accept a path**: accept only a filename matching a strict grammar.

### 6.1. Validate the name, do not "sanitize an arbitrary path"

Python example:

```python
import re

SAFE_FILE_NAME = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}\.pdf\Z",
    re.ASCII,
)

def validated_pdf_name(raw: object) -> str:
    if not isinstance(raw, str):
        raise ValueError("Expected a file name")
    if not SAFE_FILE_NAME.fullmatch(raw):
        raise ValueError("Invalid file name")
    if raw in {".", ".."}:
        raise ValueError("Invalid file name")
    return raw
```

This is an **illustrative policy** for a tightly constrained filename namespace, not a universal regex. It disallows slashes/backslashes/colons, arbitrary paths, and Unicode filenames, accepting only ASCII alphanumerics and selected identifier characters.

Some products require Unicode names or subdirectories. In those cases, **design an explicit schema** for each segment and storage key rather than loosening the regex to `.*`. More importantly, **a valid name still does not prove the caller is allowed to open that file**.

### 6.2. Do not let a user-supplied extension decide processing type

If an API only serves PDFs, there is no need to accept `extension` from the caller and append it to the path. Content type must rely on metadata/appropriate content verification, not just file extensions. For uploads, a filename ending in `.pdf` does not prove the file bytes are PDF.

### 6.3. Opaque IDs are much simpler

For downloads/download previews, a server-issued file ID + controlled metadata is usually safer and easier to audit than letting users supply arbitrary path segments. If the display filename must be preserved for download, use it separately for `Content-Disposition` via an appropriate encoder/header API, **not as a storage path**.

## 7. Canonicalization and containment: do it right while understanding limits

When relative paths inside a root directory must be supported, ensure:

1. `base` is a trusted, application-controlled directory.
2. Input **must be a relative path** matching an allowed grammar.
3. The path is canonicalized using the platform's filesystem API.
4. The resolved target must lie within **base's subtree by path components**, not just string prefix.
5. Even with a correct point-in-time containment check, **symlink races (TOCTOU)** can still occur before the file is opened.

### 7.1. Lexical normalize vs. realpath

Suppose:

```text
Root:             /srv/app/reports/
Input:            2026/../summary.pdf
Lexical result:   /srv/app/reports/summary.pdf
```

Lexical normalization can eliminate `2026/..` without touching the filesystem. However, knowing whether `reports/shared` points to a directory outside root via a symlink normally requires **filesystem resolution**.

For an **existing** file, `realpath`/`Path.resolve(strict=True)` verifies the target after symlink resolution. For a **non-existent** file being prepared for writing, canonicalize the real parent and use a safe creation mechanism; do not assume a non-existent target can be verified like an existing file.

### 7.2. Compare path components, not string prefixes

The difference:

```text
Root:           /srv/app/reports
Allowed child:  /srv/app/reports/summary.pdf
Sibling:        /srv/app/reports-old/private.pdf
```

`Sibling` shares the same **string prefix**, yet is not inside the directory tree. APIs such as Python's `Path.is_relative_to` or Java's `Path.startsWith` operate on **path components**, unlike `str.startswith`.

### 7.3. A path check is not an authorization check

If multiple tenants' files all reside under `/srv/app/reports`, checking containment under that root **does not prevent cross-tenant file access**. Separate object-level authorization checks are required.

A per-tenant folder structure can reduce blast radius, but if the client can pick the tenant name in the path, root-per-tenant still does not replace metadata/identity validation.

## 8. Python: example reading a file within a fixed root

The example below handles **existing files**. The root comes from application configuration, not the query; callers may only request a policy-compliant relative path.

```python
from pathlib import Path
import re

REPORT_ROOT = Path("/srv/app/reports").resolve(strict=True)
SAFE_SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")

def validate_segments(raw: str) -> tuple[str, ...]:
    if not isinstance(raw, str):
        raise ValueError("Expected relative path")
    if not raw or raw.startswith(("/", "\\")):
        raise ValueError("Absolute path not allowed")
    if "\\" in raw or ":" in raw:
        raise ValueError("Unsupported path syntax")

    segments = raw.split("/")
    if not segments or len(segments) > 4:
        raise ValueError("Invalid path depth")
    for segment in segments:
        if segment in ("", ".", ".."):
            raise ValueError("Dot or empty segment")
        if not SAFE_SEGMENT.fullmatch(segment):
            raise ValueError("Invalid path segment")
    return tuple(segments)

def resolve_existing_report(relative_name: str) -> Path:
    segments = validate_segments(relative_name)
    candidate = REPORT_ROOT.joinpath(*segments).resolve(strict=True)

    # Compare by path components after resolving symlinks.
    if not candidate.is_relative_to(REPORT_ROOT):
        raise PermissionError("File outside report root")
    if not candidate.is_file():
        raise ValueError("Not a regular file")
    return candidate

# Usage after authentication + object authorization:
# path = resolve_existing_report("2026/summary.pdf")
# with path.open("rb") as stream:
#     ...
```

**Limitations that must be stated clearly:**

- `Path.is_relative_to` requires a sufficiently recent Python version (available since Python 3.9). Because `candidate` and `REPORT_ROOT` are already resolved, this check is meaningful for the current location.
- `Path.resolve(strict=True)` can raise `FileNotFoundError`, `OSError`, or permission errors. Do not return raw paths or stack traces to the client; map them to appropriate API error codes.
- `resolve` and `is_file` inspect the filesystem at one point in time; **a file or symlink can be swapped before `open`** if an attacker controls directory entries.
- This pattern is best suited when **the storage root and all involved directories are managed exclusively by the trusted service**; in multi-user environments where others can alter folders, stronger mechanisms are needed.
- Do not confuse containment with authorization. Files belonging to another tenant under the same root must still be rejected via metadata.

### 8.1. Checking permissions before opening

A reasonable service layer:

```python
def download_report(file_id: str, identity, repository, storage):
    record = repository.find_file_by_id(file_id)

    if record is None:
        raise FileNotFoundError("Unknown file ID")
    if record.tenant_id != identity.tenant_id:
        raise PermissionError("File not accessible")
    if not identity.can_download(record):
        raise PermissionError("File not accessible")

    # storage_key is server-owned and schema-validated.
    # Never use display_name as a file path.
    return storage.open_by_generated_key(record.storage_key)
```

`find_file_by_id`/`can_download`/`open_by_generated_key` are illustrative abstractions. In real applications, query with tenant scoping and consider returning a generic public error so file existence outside permissions is not leaked. Authorization decisions should bind to the **object record**, not solely the filename.

## 9. Race conditions and symlinks: checking a path before opening is not enough

A TOCTOU scenario:

```text
T1: Application checks /srv/app/reports/shared/report.pdf
T2: Path/symlink is swapped by another actor
T3: Application reopens the same path string
T4: Actual target may no longer be the file checked at T1
```

If another process or user can modify directory entries, a containment check separated from file opening leaves a window for modification. **Calling `realpath` multiple times does not fix this** because they remain separate steps.

### 9.1. Using handle-relative APIs when supported by the platform

On Unix-like systems, you can use **directory file descriptors**, `openat`-style operations, and `O_NOFOLLOW` to open each segment with a no-symlink-following policy. Modern Linux also provides `openat2` with resolution constraints like `RESOLVE_BENEATH` or `RESOLVE_IN_ROOT` where appropriate.

These APIs express boundaries via **an already-opened file/directory handle**, rather than "check a path string then reuse the string." Still, they must be combined with ownership/ACLs, mount namespaces, object authorization, and hard-link controls if the threat model demands it.

### 9.2. Python POSIX: opening each segment relative to a directory handle

The following example applies to **POSIX** with `dir_fd`, `O_DIRECTORY`, and `O_NOFOLLOW`; it is not directly portable to Windows.

```python
import os
import re
import stat

SEGMENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,79}\Z")

def open_regular_in_root(root_dir: str, segments: list[str]):
    if not segments or len(segments) > 8:
        raise ValueError("Invalid path depth")
    for part in segments:
        if part in (".", "..") or not SEGMENT.fullmatch(part):
            raise ValueError("Invalid path component")

    directory_flags = (
        os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
        | os.O_CLOEXEC
    )
    file_flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC

    dir_fd = os.open(root_dir, directory_flags)
    try:
        # Each intermediate directory is opened without following symlinks.
        for part in segments[:-1]:
            next_fd = os.open(
                part, directory_flags, dir_fd=dir_fd
            )
            os.close(dir_fd)
            dir_fd = next_fd

        file_fd = os.open(
            segments[-1], file_flags, dir_fd=dir_fd
        )
        try:
            if not stat.S_ISREG(os.fstat(file_fd).st_mode):
                raise ValueError("Expected regular file")

            # The opened file descriptor is the returned resource.
            return os.fdopen(file_fd, "rb")
        except BaseException:
            os.close(file_fd)
            raise
    finally:
        os.close(dir_fd)

# Call this function only after object-level authorization and
# with root_dir inside an application-controlled storage area.
```

**Why does this code differ from `resolve + open`?** Each component is opened via the `dir_fd` of the already-opened directory, using `O_NOFOLLOW` so symlinks are not inadvertently followed. The final file's type is verified using `fstat` on **the opened file descriptor**, rather than checking a path and reopening it.

**Scope and important notes:**

- `O_NOFOLLOW`/`O_DIRECTORY` features and `dir_fd` semantics depend on POSIX/kernel/filesystem; test in the real environment.
- It does not automatically prevent hard links, bind mounts, or broad-privilege actors altering directory/mount layouts. For strict boundaries, the storage root and structure must be service-managed with restricted write/mount privileges.
- Allowing only allowlisted filename segments prevents absolute paths or `..`; this defense is separate from `O_NOFOLLOW`.
- If another actor can modify file contents after opening, that is a separate integrity risk requiring immutable storage, checksums, or ACLs.
- Do not interpret `O_NOFOLLOW` on the **final file** as proof that intermediate directories are safe if those directories are opened by another symlink-following API. This example applies the flag to **every segment**.
- Do not port this POSIX snippet verbatim to Windows; use platform-appropriate handle-aware APIs/permission policies or a server-managed storage service.

### 9.3. Why filesystem permission controls remain necessary

If a user can create a hard link to an out-of-scope file, alter mount points, or directly modify the storage root, traversal filter guarantees can be undermined. Consider **who can create/modify files and directory entries** under root and what permissions the process holds outside it.

An important defense layer is running the service under a dedicated user, using read-only access for download-only tasks, isolating private directories, enforcing container/OS filesystem restrictions, and avoiding mounting secrets/configs where input can affect them.

## 10. Node.js: `path.resolve`/`fs.realpath` and TOCTOU limits

Node.js provides `path` and `fs/promises` to construct paths and find realpaths. The example below checks an **existing file** inside a server-owned storage root.

```ts
import path from "node:path";
import { promises as fs } from "node:fs";

const SEGMENT = /^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$/u;

function validateRelativeName(input: unknown): string[] {
  if (typeof input !== "string" ||
      input.length === 0 ||
      input.includes("\\") ||
      input.includes(":") ||
      path.isAbsolute(input)) {
    throw new Error("Invalid file name");
  }

  const segments = input.split("/");
  if (segments.length > 4 || segments.some((segment) =>
      segment === "" ||
      segment === "." ||
      segment === ".." ||
      !SEGMENT.test(segment))) {
    throw new Error("Invalid path segments");
  }
  return segments;
}

function isStrictChild(base: string, target: string): boolean {
  const relative = path.relative(base, target);
  return relative !== "" &&
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative);
}

async function getExistingFilePath(
  reportRoot: string,
  userRelativeName: unknown
): Promise<string> {
  const segments = validateRelativeName(userRelativeName);

  const rootReal = await fs.realpath(reportRoot);
  const lexical = path.resolve(rootReal, ...segments);
  const targetReal = await fs.realpath(lexical);

  if (!isStrictChild(rootReal, targetReal)) {
    throw new Error("File outside report root");
  }

  const metadata = await fs.stat(targetReal);
  if (!metadata.isFile()) {
    throw new Error("Expected regular file");
  }
  return targetReal;
}
```

**Analysis:**

- `validateRelativeName` enforces a restricted grammar, rejecting absolute paths per Node platform while also rejecting `\`/`:` for cross-platform safety.
- `fs.realpath` resolves symlinks for an existing file, and `path.relative` checks path relationships by **components**.
- Avoid `targetReal.startsWith(rootReal)` because it can falsely accept sibling paths sharing a prefix.
- This example **does not eliminate TOCTOU** if subdirectories under root can be modified by others between `realpath`/`stat`/`fs.open`. Storage ownership/ACLs or OS-level handle-based approaches are needed.
- If only a single filename is needed, remove folder nesting entirely to shrink the attack surface.

### 10.1. Do not concatenate raw paths into shell commands

```js
// UNSAFE: both command injection risk and uncontrolled filesystem target.
exec("convert " + userInput + " output.png");
```

Even when replacing `exec` with `spawn` and separating argv, ensure the chosen path is a valid, authorized resource:

```js
import { spawn } from "node:child_process";

// Assumes trustedInputFile is a server-verified storage path/capability,
// not a raw request filename.
const child = spawn(
  "/usr/bin/convert",
  ["--", trustedInputFile, trustedOutputFile],
  { shell: false }
);
```

This `spawn` example illustrates the **no-shell** principle, not a guarantee that every executable supports `--` or shares the same CLI semantics. For each real tool, inspect its option parsing and restrict input filenames/options to that program's contract.

## 11. Java NIO: checking paths by components

Java `java.nio.file.Path` provides `resolve`, `toRealPath`, and `startsWith` to operate structurally on paths rather than string prefix matching.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.regex.Pattern;

public final class FilePolicy {
    private static final Pattern PART =
        Pattern.compile("[A-Za-z0-9][A-Za-z0-9_.-]{0,79}");

    private final Path root;

    public FilePolicy(Path configuredRoot) throws IOException {
        root = configuredRoot.toRealPath();
    }

    public Path existingReport(String raw) throws IOException {
        if (raw == null || raw.isBlank() ||
            raw.contains("\\") || raw.contains(":")) {
            throw new IllegalArgumentException("Invalid file name");
        }

        String[] segments = raw.split("/", -1);
        if (segments.length < 1 || segments.length > 4) {
            throw new IllegalArgumentException("Invalid depth");
        }

        Path candidate = root;
        for (String segment : segments) {
            if (segment.equals(".") || segment.equals("..") ||
                !PART.matcher(segment).matches()) {
                throw new IllegalArgumentException("Invalid segment");
            }
            candidate = candidate.resolve(segment);
        }

        // Resolves symlinks at check time.
        Path real = candidate.toRealPath();
        if (!real.startsWith(root) || real.equals(root)) {
            throw new SecurityException("Outside storage root");
        }
        if (!Files.isRegularFile(real)) {
            throw new IllegalArgumentException("Not a regular file");
        }
        return real;
    }
}
```

`Path.startsWith` compares **components** rather than `String.startsWith`. `toRealPath` detects symlinks pointing outside root at check time. **Not race-free:** if an attacker can swap a symlink before `Files.newInputStream(real)`, filesystem ownership/ACLs or handle-aware APIs are required. Some Java filesystem providers support `SecureDirectoryStream` for operations relative to a directory handle; do not assume all providers support it.

On Windows, add controls for platform-specific paths and names such as drive-relative, UNC, reparse points, reserved names, and case/normalization rules. Never infer Windows behavior from Linux tests.

## 12. Upload: client filename is metadata only

When a browser sends multipart data:

```http
Content-Disposition: form-data; name="attachment"; filename="invoice.pdf"
```

`filename` is client-controlled metadata. **Never use it to decide the write location**:

```python
# UNSAFE:
target = upload_root / uploaded_file.filename
uploaded_file.save(target)
```

A better design:

1. Backend generates a **new storage key**, containing no user-controlled path segments.
2. Write to a **private, non-executable root** managed by the service.
3. Use exclusive creation so existing files are not overwritten.
4. Limit body bytes, file bytes, MIME/format, and concurrency.
5. Scan/inspect content as required by the threat model; do not trust extensions.
6. Store `original_filename` separately after validation and use it only for display or download headers, not as a physical path.
7. Bind the record to owner/tenant and access permissions.

Python example:

```python
import os
from pathlib import Path
from uuid import uuid4

def write_upload(chunks, private_root: Path) -> str:
    # private_root must exist, be created by a trusted service,
    # and disallow other users from modifying directory entries.
    key = uuid4().hex + ".bin"
    target = private_root / key
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW

    fd = os.open(target, flags, 0o600)
    total = 0
    try:
        with os.fdopen(fd, "wb") as out:
            for chunk in chunks:
                total += len(chunk)
                if total > 10_000_000:
                    raise ValueError("Upload too large")
                out.write(chunk)
    except BaseException:
        # Cleanup is safe when root cannot be modified by other actors.
        target.unlink(missing_ok=True)
        raise

    return key
```

`O_EXCL` with `O_CREAT` ensures creating a new entry or failing at open time; `O_NOFOLLOW` (where available) reduces final-symlink risk. **Still required:** parent directory protection and authorization. If multiple actors can modify directory entries, path-based cleanup also needs appropriate APIs/ownership.

A path-safe upload can still carry malware or active markup if served with an inappropriate MIME type or browser context. Path checking, content types, headers, and sandboxing uploaded files are related yet distinct concerns.

## 13. Archive extraction: Zip Slip and resource exhaustion

**Zip Slip** is a path traversal variant occurring when an extractor uses an **archive entry name** as the destination path without ensuring containment.

Illustrative entry names:

```text
invoice.pdf
attachments/photo.png
../../private/demo.txt
```

If code runs `extract_root / entry.filename` and writes the file, an entry like `../../private/demo.txt` can escape the output root. On Windows, backslashes, drive/UNC paths, and reparse points must also be considered. Beyond traversal, archives can contain symlinks/hardlinks, excessive entry counts, duplicate names, case collisions, or huge decompressed payloads.

### 13.1. Do not construct extraction paths directly from entry names

```python
# UNSAFE:
for item in archive:
    output = extract_root / item.filename
    with open(output, "wb") as f:
        f.write(item.read())
```

Some libraries provide normalization/traversal protection in specific APIs, but **never assume all versions, formats, or APIs protect identically**. Test the actual extractor and prefer avoiding entry paths altogether when directory trees do not need to be preserved.

### 13.2. Extract flat files only, assigning new server-side names

If the feature only needs to import attachments, the following design is simpler:

- Reject directory entries, symlinks, absolute paths, or names containing `/`, `\`, colons, or `.`/`..`.
- Limit total entry count, per-file bytes, total decompressed bytes, time, and concurrency.
- Generate a **random storage key** per entry; keep the original name only as display metadata.
- Write to a private directory via exclusive create and clean up on errors.
- Never automatically extract TAR special files, symlink/hardlink entries, or preserve client permission bits.

Python example handling **flat files** only:

```python
import os
import stat
import zipfile
from pathlib import Path
from uuid import uuid4

MAX_ENTRIES = 20
MAX_FILE = 5_000_000
MAX_TOTAL = 30_000_000

def checked_zip_entry(info: zipfile.ZipInfo):
    name = info.filename
    if (not name or name in {".", ".."} or
        "/" in name or "\\" in name or ":" in name):
        raise ValueError("Unsupported archive entry path")
    if info.is_dir() or stat.S_ISLNK(info.external_attr >> 16):
        raise ValueError("Special file not allowed")
    if info.file_size > MAX_FILE:
        raise ValueError("Entry too large")

def extract_flat_zip(zip_path: Path, private_root: Path):
    written = []
    total = 0

    with zipfile.ZipFile(zip_path) as zf:
        entries = zf.infolist()
        if len(entries) > MAX_ENTRIES:
            raise ValueError("Too many entries")
        try:
            for info in entries:
                checked_zip_entry(info)
                key = uuid4().hex + ".bin"
                target = private_root / key
                flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
                if hasattr(os, "O_NOFOLLOW"):
                    flags |= os.O_NOFOLLOW

                fd = os.open(target, flags, 0o600)
                written.append(target)
                count = 0
                with os.fdopen(fd, "wb") as out:
                    with zf.open(info) as src:
                        while True:
                            data = src.read(65536)
                            if not data:
                                break
                            count += len(data)
                            total += len(data)
                            if count > MAX_FILE or total > MAX_TOTAL:
                                raise ValueError("Extraction quota exceeded")
                            out.write(data)
        except BaseException:
            for target in written:
                target.unlink(missing_ok=True)
            raise
    return [p.name for p in written]
```

In this example, **entry names never become write paths**, and actual decompressed bytes are measured rather than trusting `ZipInfo.file_size`. Add CPU/time limits, per-tenant quotas, content scanning, ZIP CRC error handling, storage transactions, and file metadata. The root must be service-owned; if an attacker can modify the directory, path-based cleanup can become an issue.

### 13.3. When archives genuinely require subdirectories

If directory hierarchy must be preserved:

1. Normalize/validate every path segment, rejecting absolute paths, dot segments, and platform-specific aliases.
2. Use **directory-handle-relative operations**, rather than normalizing and writing to string paths.
3. Block symbolic/hard links and special files unless there is a very strict dedicated policy.
4. Create directories with restricted permissions; forbid unintended overwrites.
5. Enforce quotas on entry count, expanded bytes, depth, decompression ratio, and CPU/time.
6. Test on the real platform/FS, including collisions and symlink races.

Do not loosen the flat-file function above to "support any ZIP/TAR" merely by removing slash checks.

## 14. LFI/RFI, template loading, and intersection with command injection

**Path traversal**, **Local File Inclusion (LFI)**, **Remote File Inclusion (RFI)**, **SSRF**, and **OS command injection** can be chained but are not identical.

| Concept | Interpretation path | Point to protect |
|---|---|---|
| Path traversal | Filesystem path resolution escapes root | Storage namespace, paths, handles, permissions |
| LFI | Including/loading a local file out of policy | Template/config loader, file permissions, registry |
| RFI | Including/loading a remote resource out of policy, if engine supports it | URI resolver, allowlist, sandbox |
| SSRF | Server sends requests to input-chosen destinations | URL scheme/host, redirects, egress |
| OS command injection | Input becomes shell/code syntax | Fixed executable, argv, options, `shell=false` |

### 14.1. Select templates by registry, not raw path

```python
# DO NOT:
template = engine.get_template(request.args["template"])
```

If a template name is used to locate a file in the loader, LFI/path traversal or unauthorized template loading can occur. Better approach:

```python
APPROVED_TEMPLATES = {
    "receipt": "emails/receipt.html",
    "reminder": "emails/reminder.html",
}

requested_key = request.args.get("template")
if requested_key not in APPROVED_TEMPLATES:
    raise ValueError("Unsupported template")

template = engine.get_template(APPROVED_TEMPLATES[requested_key])
```

The registry protects **template selection structure**; user data still needs to be passed as named values. Never read content from an untrusted file/DB and pass it to `from_string`/`eval` as template source.

### 14.2. URLs are different from file paths

A remote resource URL in a PDF renderer, XSLT, avatar fetch, or import-from-URL needs an **SSRF policy** and network/redirect limits, not a path sanitizer. Conversely, a POSIX file root check does not prove a URL host is allowed.

### 14.3. A safe path can still be misinterpreted by a shell

Even when a file lies within root, placing it in `exec("tool " + filePath)` can cause **command injection**. Use a fixed executable, separate argv, `shell: false`, option-parsing controls, and file permissions. Do not assume every command-line program supports `--` identically.

## 15. Static file routes and multiple URL decoding layers

When serving a resource over HTTP, the request may traverse a browser, CDN, reverse proxy, application router, and finally the filesystem:

```mermaid
flowchart LR
    A["Browser URL"] --> B["CDN / reverse proxy"]
    B --> C["Router & decoder"]
    C --> D["Static middleware / API"]
    D --> E["Filesystem resolver"]
    E --> F["File response"]
```

Each layer may have its own rules for percent decoding, slashes, backslashes, casing, and normalization. A request allowed through by a proxy does not mean the application receives the same **path representation**.

### 15.1. Do not hand-roll a static file server using raw paths

```js
// DO NOT: lacks clear root security/authorization policy.
app.get("/files/*", async (req, res) => {
  const file = storageRoot + "/" + req.params[0];
  // Reading and sending a file built from the request path.
});
```

For **public static assets**, use dedicated middleware with a fixed root and verify the exact version/framework behavior regarding symlinks, dotfiles, canonicalization, double decoding, and caching. For **private files**, use authenticated endpoints keyed by opaque file IDs rather than publishing the entire storage root as a static site.

### 15.2. Do not treat tenant name in the URL as authorization

Example:

```http
GET /api/tenants/tenant-B/files/invoice.pdf
```

Even without path traversal, a user in tenant A can try substituting `tenant-B`. This is **broken object-level authorization**, requiring backend permission verification, not merely containment under a folder.

### 15.3. Unit-testing normalize does not replace integration testing

A test calling `path.normalize` on a string does not prove:

- Whether proxies/routers decode encoded components identically.
- Whether the framework handles backslashes/slashes and duplicate separators the same way.
- Whether middleware follows symlinks or serves dotfiles.
- Whether URLs after redirects stay within the intended root/host.
- Whether private routes enforce authz on the exact file ID.

Therefore, write integration tests over **real HTTP paths** (in authorized environments) and test on the actual deployment OS/filesystem rather than extrapolating from isolated unit tests.

## 16. Authorization, storage isolation, and object-store keys

A path can lie under a valid root yet still not belong to the requester. For instance, files from multiple tenants may live under `/srv/app/reports`; checking path containment under that root **does not distinguish ownership**.

### 16.1. Two boundary layers

| Layer | Question | Controls |
|---|---|---|
| **Filesystem/storage containment** | Is the target inside the namespace permitted for the service? | Root/key allowlist, handle-relative open, ACLs, no arbitrary paths. |
| **Business authorization** | Is the user permitted to read/write/delete this exact file? | ID → record, tenant scope, owner/role/object permissions, file state. |

Both are required. If you have authorization alone but an unchecked storage key from the DB contains traversal, operations can escape the namespace. If you have containment alone, a user can read another tenant's files within the same root.

### 16.2. Querying metadata with proper scoping

```ts
type Identity = {
  userId: string;
  tenantId: string;
};

type StoredFile = {
  id: string;
  tenantId: string;
  ownerId: string;
  storageKey: string;
  displayName: string;
  sizeBytes: number;
};

async function downloadFile(fileId: string, identity: Identity) {
  const file: StoredFile | null =
    await repository.findByIdAndTenant(fileId, identity.tenantId);

  if (!file || !(await canRead(identity, file))) {
    // May return a generic 404 to avoid existence disclosure.
    throw new FileNotFoundError();
  }

  // Storage adapter only accepts server-issued, schema-valid keys;
  // never accepts client-provided paths.
  return storage.readGeneratedKey(file.storageKey);
}
```

`repository`, `canRead`, `storage`, and `FileNotFoundError` are illustrative abstractions. In real code, verify that keys are generated by a trusted service and the storage adapter prevents cross-namespace reads; also ensure logs/audit avoid leaking keys/paths on error.

### 16.3. Cloud object storage: unlike a POSIX filesystem

An object key such as:

```text
tenant-42/reports/9a89f2c7.bin
```

is normally a **bucket key string**, not a filesystem path with POSIX `..` semantics. However, if the application uses key prefixes to determine tenant/authorization, or syncs keys down to a filesystem, values containing `../`, slashes, or normalization variants can still break logic or be interpreted differently by intermediate parsers.

Policy:

- Clients never choose arbitrary buckets/keys; the server constructs keys from authenticated ID/tenant.
- Never trust a request-supplied `prefix` as proof of tenant; query records/permissions on the backend.
- Scope IAM/storage credentials to grant only needed operations.
- When issuing signed URLs, verify the exact object key and caller permissions; set appropriate expiry.
- If copying/syncing object keys to local FS, apply **filesystem traversal policies at the new boundary**.
- Never log signed URLs containing tokens/secrets.

### 16.4. Signed download URLs do not replace metadata authorization

A signed URL grants temporary access to an object; it must be generated **only after server authorization checks**. Never sign an arbitrary user-supplied `objectKey`, and never let a user swap tenant/key before signing while the backend only checks for a login token.

If permissions are revoked before download, define policies for expiration, scope, and revocation of signed URLs; never assume a hidden download button on the frontend controls access.

## 17. File write, delete, rename, and safe error handling

Path traversal is not limited to file reads. **Writing/deleting/moving** can be even more dangerous because it alters system state.

### 17.1. Never overwrite by client filename

An API like:

```http
POST /api/reports/save?filename=report.pdf
```

can use the display filename to name the artifact, while the **actual storage key should be server-issued**. If business logic requires placing a filename inside a user-owned directory, enforce a name allowlist, verify directory permissions, use exclusive create / atomic rename per policy, and guard against symlink races.

Simply calling `open(path, "w")` after normalizing can **truncate existing files** if the path changes or the caller chooses a colliding name. For new files, use exclusive creation; for updating existing files, verify file record/permissions/version and use appropriate atomic/versioned storage operations.

### 17.2. File deletion also requires object-level authorization

Do not use:

```python
# UNSAFE:
os.unlink(storage_root / request.query["file"])
```

Instead, verify file ID, tenant, role, state, and the server-managed storage key. For deletion, consider soft-delete, audit, retention, cleanup, and concurrency. If other processes can alter entries, use handle-aware unlinking or storage APIs that ensure the exact target.

### 17.3. Logging and error messages

A file API should not directly return:

- Absolute paths revealing application layout.
- Names of other users, accounts, or tenant directories.
- Internal storage buckets/keys containing secrets or tokens.
- Raw exceptions with paths, stack traces, or mount details.
- Directory listings of sensitive roots.

Example API contract:

```json
{
  "code": "FILE_NOT_AVAILABLE",
  "message": "Resource does not exist or cannot be accessed.",
  "requestId": "req-demo-001"
}
```

Whether to combine `not found` and `forbidden` to prevent existence disclosure depends on the threat model and product contract. Internal logs can record **file ID, phase, error code, and request ID**; avoid raw user paths/CR-LF and never log secrets.

### 17.4. Filesystem permissions as a damage-reduction layer

Even if validation/authorization has a bug, a lower-privilege process reduces impact:

- Read-only mounts for read-only resources.
- Never mount secrets into workers processing user files unless necessary.
- Separate upload/report directories from config, code, log, and executable directories.
- Use dedicated container/OS users, restrict filesystem capabilities and network access.
- Never run upload/thumbnail/archive pipelines with system-wide administrative privileges.
- Control who can modify symlinks, hardlinks, directory entries, and mount points.

**Never treat sandboxes/ACLs as an excuse to skip input validation.** Conversely, do not treat path validation as sufficient when the process can access most of the system. Both defense layers reinforce each other.

## 18. Test matrix for path traversal and variants

Testing should not merely look for `../` strings; it must prove **no out-of-scope file is read/written/deleted**, and files belong to the rightful user/tenant. Use dummy fixtures and dedicated directory trees in an authorized environment.

| Category | Input/scenario | Expectation |
|---|---|---|
| Valid filename | `report-2026.pdf` | Accesses the exact authorized file. |
| Relative path with `..` | `../private/demo.txt` | Rejected or confined within root. |
| Nested `a/../../b` | Multi-level parent segments | Does not escape root even after normalize. |
| Absolute POSIX | `/var/data/demo.txt` | Does not override root. |
| Windows drive path | `C:\data\demo.txt` | Not accepted as a valid relative name. |
| Windows UNC | `\\server\share\demo.txt` | Does not access out-of-policy network shares. |
| Backslash traversal | `..\demo.txt` | No bypass when processed on Windows. |
| URL encoded dot/slash | `%2e%2e%2fprivate` | Validation applies on same representation as sink after decode. |
| Double encoded | Multiple percent-encoding layers | No extra decoder turns data into traversal after check. |
| Direct dot segment | `.` or `..` | Not a valid filename. |
| Empty/duplicate separator | `a//b` | Handled per grammar; creates no ambiguous path. |
| Root-sibling prefix | `/reports-old/demo.txt` vs `/reports` | Component containment rejects, not string prefix based. |
| Outbound symlink | `reports/link` → another directory | Does not open targets outside root. |
| Symlink race | Swap symlink between check and open in fixture | Handle-based policy or storage ownership preserves correct resource. |
| Hard link | File under root hard-linked to another inode | Threat model/ACL prevents out-of-scope access; no-symlink alone is insufficient. |
| Mount/reparse point | Bind mount, Windows junction | Does not open out-of-namespace resources if policy forbids. |
| File type | Target is directory/socket/device | Regular files only when required by API. |
| Non-existent file | ID/key not found | Safe error, no internal root/path leaked. |
| Cross-tenant | User A requests User B's file | Denied by backend object authorization. |
| Storage key from DB | Record key altered to another path | Rejected by schema and storage adapter. |
| Upload filename | `../demo.pdf` in multipart metadata | Display name never becomes write path. |
| Duplicate upload | Duplicate generated key or existing file | No overwrite; exclusive create fails. |
| Uploaded file type | `.pdf` extension with wrong bytes | Policy-based content/MIME validation. |
| Zip entry traversal | `../../private/demo.txt` | No write outside extraction root. |
| Zip absolute/UNC | Entry uses absolute path or drive | Rejected. |
| Zip symlink | Symlink-type entry | Does not follow symlink outside. |
| Small test Zip bomb | Metadata/expanded size exceeds quota | Cleanup, quota, and timeout trigger. |
| Zip duplicate/case collision | Two entries with colliding names | No overwrite or write to unintended path. |
| Encoded static route | URL decode through proxy + router | Consistent middleware/root policy. |
| LFI template | Key not in registry | Does not load arbitrary files/templates. |
| Shell tool | Option-like filename | Never becomes shell command or arbitrary flag. |
| Object storage | Key with slashes/dots or another tenant | Only server-owned keys and authorized access allowed. |
| Delete/rename | Unauthorized file ID input | File not deleted/renamed; properly audited. |
| Error message | OS exception with internal path | Public error returns safe code/requestId only. |
| Concurrency | Two requests for same file ID or output key | Atomic/exclusive/version policy, no mis-writes. |

### 18.1. Python unit test: filenames and symlinks

Illustrative `pytest` example, assuming `validate_segments` and `resolve_existing_report` live in a `file_policy` module:

```python
from pathlib import Path

import pytest
import file_policy

@pytest.mark.parametrize("name", [
    "../private/demo.pdf",
    "a/../../demo.pdf",
    "/tmp/demo.pdf",
    r"..\demo.pdf",
    r"C:\demo.pdf",
    "a//demo.pdf",
    "",
    ".",
    "..",
])
def test_reject_unapproved_path(name):
    with pytest.raises(ValueError):
        file_policy.validate_segments(name)

def test_existing_file_within_root(tmp_path, monkeypatch):
    root = tmp_path / "reports"
    root.mkdir()
    (root / "ok.pdf").write_bytes(b"demo file")
    monkeypatch.setattr(file_policy, "REPORT_ROOT", root.resolve())

    resolved = file_policy.resolve_existing_report("ok.pdf")
    assert resolved == (root / "ok.pdf").resolve()

def test_symlink_outside_root(tmp_path, monkeypatch):
    root = tmp_path / "reports"
    outside = tmp_path / "private"
    root.mkdir()
    outside.mkdir()

    (outside / "demo.pdf").write_bytes(b"private fixture")

    try:
        (root / "shared").symlink_to(
            outside, target_is_directory=True
        )
    except (OSError, NotImplementedError):
        pytest.skip("Symlink not available in this environment")

    monkeypatch.setattr(file_policy, "REPORT_ROOT", root.resolve())

    with pytest.raises(PermissionError):
        file_policy.resolve_existing_report("shared/demo.pdf")
```

Fixtures are dummy files created by the test. The symlink test proves **`Path.resolve`-based containment at check time**. It does not prove `resolve + later open` is immune to symlink races in filesystems where attackers can alter directory entries.

### 18.2. Integration tests for upload/Zip Slip

- Create a small test ZIP containing valid entries, entries with parent segments, entries with backslashes, absolute paths, and duplicate names.
- Observe the **actual list of files created on disk** after extraction, not just the status code.
- Ensure all generated keys reside inside the private root and no file outside the fixture root is written or overwritten.
- Trigger mid-way failure on byte quota exhaustion; verify full cleanup of created files per contract.
- Test symlinks/reparse points where supported by the platform, without targeting real sensitive paths/documents.
- For TAR, separately test special files, hardlinks, symlinks, and permission metadata; do not extrapolate from ZIP tests.
- For uploads, test original filenames with separators/CR-LF and ensure they are **treated strictly as metadata**.

### 18.3. TOCTOU testing

If an attacker can alter symlinks between check and open, run concurrency tests in a small sandbox or audit APIs to ensure operations occur through opened handles. **Race tests do not prove the absence of races merely by passing a few runs without failure.** Review API design and directory-entry write permissions, especially when storage is shared across processes/users.

### 18.4. Authorization testing

- User A and User B belong to different tenants; A knows B's file ID but is denied.
- A user can view metadata but lacks permission to download/delete the file.
- Permissions are revoked after an export job is created; download URLs must honor expiration/revocation policies.
- Valid file ID, but the storage key in metadata is tampered with or malformed: the storage adapter must reject schema-invalid keys.
- Logs/audits do not contain secret paths and do not leak out-of-scope file existence when API policy requires hiding it.

## 19. Case study: fixing a contract-attachment download API

Initial application endpoint:

```js
// UNSAFE: userPath comes from query.
app.get("/api/attachments", async (req, res) => {
  const userPath = String(req.query.path);
  const file = await fs.promises.readFile(
    "/srv/app/attachments/" + userPath
  );
  res.send(file);
});
```

Risks include:

1. `userPath` can influence the filesystem path.
2. No object-level authorization — knowing the path can suffice to fetch the resource.
3. No symlink, root containment, or file type controls.
4. Error responses can leak internal paths if the framework serializes exceptions.
5. If storage is shared across tenants, users can access other tenants' files even within root.

### 19.1. New ID-based design

```http
GET /api/attachments/9a89f2c7-98b4-47d3-8b26-4fbaf5a58248/download
```

Flow:

```mermaid
flowchart TD
    A["Authenticated request + file ID"] --> B["Validate ID syntax"]
    B --> C["Query metadata with tenant scope"]
    C --> D["Check owner/role/object permissions"]
    D --> E["Server-generated storage key"]
    E --> F["Private storage adapter with root/key policy"]
    F --> G["Open file via safe storage API"]
    G --> H["Stream with size/time limits + safe headers"]
    C --> X["Not found/forbidden: safe public error"]
    D --> X
    E --> X
    F --> X
```

### 19.2. Controller pseudocode

```ts
async function getAttachment(req, res) {
  const identity = requireAuthenticatedIdentity(req);
  const fileId = parseUuid(req.params.fileId);

  const file = await repository.findByIdAndTenant(
    fileId,
    identity.tenantId
  );

  if (!file || !(await authorizeDownload(identity, file))) {
    return res.status(404).json({
      code: "FILE_NOT_AVAILABLE",
      requestId: req.id
    });
  }

  // Storage adapter does not accept raw query paths.
  const stream = await storage.openGeneratedKey(file.storageKey);

  res.setHeader("Content-Type", "application/octet-stream");
  res.setHeader("X-Content-Type-Options", "nosniff");
  res.setHeader("Cache-Control", "private, no-store");
  // Download name encoded by dedicated header utility.
  setDownloadDisposition(res, file.displayName);

  stream.pipe(res);
}
```

This is **application pseudocode**, not a complete controller: `parseUuid`, `requireAuthenticatedIdentity`, `authorizeDownload`, `storage.openGeneratedKey`, and `setDownloadDisposition` are assumed APIs. Real code must handle stream errors, aborts/disconnects, byte quotas, audit logging, and file descriptor cleanup per the actual framework.

**Important:** `storage.openGeneratedKey` must enforce a **safe contract**: server-issued/validated keys that never escape root, cannot be chosen by clients, and fit the deployment environment's symlink/ACL/TOCTOU model. Changing `path` to `fileId` in the URL **is not enough** if the backend still reads an untrusted `storageKey` and opens an arbitrary path.

### 19.3. Extending to delete and upload

- **Upload:** server generates key, exclusive create, saves original filename as metadata, keeps files out of webroot.
- **Download:** checks permissions against the file record, then opens via storage adapter.
- **Delete:** enforces delete permissions separately from download, deletes the exact generated key, applies audit and retention.
- **Archive import:** never uses archive entry names as output file paths; writes under new keys and keeps entry names in metadata.
- **Background jobs:** each worker accesses only its required storage scope and re-checks permissions during long-running work.

## 20. Self-assessment exercises

### Exercise A — Why is `normalize` not enough?

```js
const outputPath = path.normalize(userInput);
```

**Question:** Does this prevent traversal?

**Answer:** No. Normalize does not force the path to remain inside root, does not prove authorization, and may not resolve symlinks. You need relative/segment policies, path-component containment, storage ownership/handle APIs, and object authorization.

### Exercise B — String prefix check

```python
if str(candidate).startswith(str(root)):
    return open(candidate, "rb")
```

**Question:** Why can this be wrong?

**Answer:** Root `/srv/app/reports` and sibling `/srv/app/reports-old` share a string prefix. Use an API that compares **path components** on canonical paths, and address TOCTOU per threat model.

### Exercise C — Upload filename

Client sends filename `../../private/demo.txt`. The upload handler joins the filename onto the storage root.

**Question:** What is the preferred fix?

**Answer:** Never use the raw filename as a write path; generate a server-side storage key, use a private root with exclusive creation, keep the filename as metadata, and validate MIME/size/permissions. Do not rely on `basename` alone as a general guarantee.

### Exercise D — A symlink inside root

User sends `shared/demo.pdf`, containing no `..`. However, `shared` is a symlink to a folder outside root.

**Question:** Is a regex blocking `..` sufficient?

**Answer:** No. You need filesystem realpath containment or directory-handle-relative open with a no-follow policy, combined with folder write permissions/ACLs. Realpath-check followed by open can still race if another actor can swap the symlink.

### Exercise E — Zip entry path

An archive contains entry `../../private/demo.txt`; the extractor writes `outputRoot / entry.filename`.

**Question:** What is the bug?

**Answer:** Zip Slip/path traversal. If the feature does not need folder trees, reject path-like entry names and write under new keys. If trees are required, use path-aware secure extraction/handle-based operations, block symlinks, and enforce quotas.

### Exercise F — Valid file ID belonging to another tenant

User A requests download with a file ID belonging to B. `storageKey` still lies under the storage root.

**Question:** Does containment protect against this?

**Answer:** No. This is object-level authorization. Query metadata scoped by tenant, check specific permissions, and open the file only after authorization succeeds.

### Exercise G — Filename passed to shell

Backend runs an image converter with `exec("tool " + filename)`.

**Question:** Is path validation enough?

**Answer:** No. Beyond traversal, there is **OS command injection/argument injection**. Use a fixed executable, separate argv, and CLI option/path controls instead of a shell string.

## 21. Code review checklist: path traversal and related bugs

### Boundary identification

- [ ] Identified all filesystem/resource sinks: open, read, write, delete, rename, extract, static routes, template loaders, and external tools.
- [ ] Identified all path/key sources controllable via requests, DB, webhooks, archives, upload filenames, or workers.
- [ ] Distinguished path traversal, LFI/RFI, SSRF, OS command injection, and object-level authorization.
- [ ] If the feature only needs a file ID or fixed name, **no arbitrary path is accepted**.
- [ ] Storage keys are server-issued with a clear schema, separated from display filenames, and always tied to authorization metadata.

### Paths and filesystem

- [ ] Rejected absolute paths, dot segments, and unneeded separator/drive/UNC syntaxes.
- [ ] Not filtering traversal only via `replace("../", "")`, blacklist regexes, extensions, or string prefixes.
- [ ] If accepting relative paths, every segment is validated by grammar/depth on a consistent representation after URL decoding.
- [ ] Containment uses path components/canonical paths, never `String.startsWith`.
- [ ] Audited symlinks, junctions/reparse points, hardlinks, and mounts per the platform's threat model.
- [ ] If directory entries can be modified by other actors, **TOCTOU** is mitigated via handle-based operations or proper ownership/privilege separation.
- [ ] Only regular files or allowed resource types are opened—never accidentally opening directories, devices, or sockets.
- [ ] File writes use exclusive/versioned/atomic operations per contract, without unintended file truncation.
- [ ] File deletion/rename also verifies records/permissions and exact storage keys.
- [ ] Process runs with least-privilege filesystem permissions; private uploads are never inside executable/public webroots.

### Upload, archive, and static files

- [ ] Multipart `filename` is metadata only; storage targets are server-generated.
- [ ] Uploads enforce byte limits, file type validation, retention/cleanup, and access controls.
- [ ] Archive extraction never writes directly to untrusted entry paths; enforces policies on absolutes, dot segments, symlinks, and special entries.
- [ ] Archive processing enforces quotas on entry count, expanded bytes, depth, CPU/time, and mid-extraction error handling.
- [ ] If archive directory trees are supported, the extractor uses component validation/handle-relative operations on the real FS.
- [ ] Static file middleware has reviewed roots, symlink/hidden-file policies, and integration tests through proxies/routers.
- [ ] Private files cannot be inadvertently served as public static assets.
- [ ] Template/resource loaders select from a fixed registry or approved namespace, never reading raw paths/requests as code/template sources.

### Permissions, errors, and testing

- [ ] Every file ID undergoes authentication, tenant, owner/role/object permission, and resource-status checks.
- [ ] Signed download URLs are generated after authz with limited scope/expiry; secret-bearing URLs are never logged.
- [ ] `Content-Disposition` filenames are encoded per HTTP header rules, not using escaping from another context.
- [ ] File/permission errors return stable public codes and request IDs without leaking internal absolute paths, roots, or secrets.
- [ ] Unit tests cover path forms, canonicalization, symlinks, and sibling-prefix directories.
- [ ] Integration tests cover real filesystems, both Windows/POSIX if deployed on both, URL routes, and reverse proxies.
- [ ] Tests cover archive file placement, cleanup, size limits, and TOCTOU/ownership per threat model.
- [ ] Tests cover cross-tenant access, users knowing another user's file ID, and separate read/write/delete actions.
- [ ] Whenever filenames flow into shell, SQL, HTML, templates, logs, or URLs, protections are applied for the **new sink**.
- [ ] Dependencies/storage libraries/frameworks and defaults for symlink/path resolution are reviewed on updates.

## Takeaways

**Path traversal is the flaw of allowing untrusted data to control resource selection outside the permitted scope.** `..` is a familiar indicator, but not the whole problem: absolute paths, Windows separators/drives, URL decoding, symbolic links, junctions, archive entry names, and race conditions can all bypass path policies.

The preferred approach is **never letting users choose filesystem paths**: accept opaque file IDs, verify the exact object and tenant, retrieve a server-issued storage key, and access it through a root- and permission-restricted storage adapter. If relative paths must be accepted, enforce strict segment allowlists, canonical/component containment, and understand the TOCTOU limits of "check then open"; for storage exposed to untrusted actors, use directory-handle-relative operations and filesystem ownership.

For uploads, **generate storage names on the server**; for archives, avoid using entry names to decide write paths unless directory trees are needed. Finally, traversal defense, object-level authorization, OS filesystem permissions, command-injection prevention, and output encoding are independent layers.

**Invariant to verify:** changing a user-supplied value must never cause the application to open, write, delete, include, or execute a resource outside the **namespace and permissions** granted for that specific action.
