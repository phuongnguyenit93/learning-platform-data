# Path Traversal and Path Canonicalization

Applications frequently accept a filename, relative path, or resource identifier from a request to read, write, download, extract, or delete a file. If that input is concatenated directly onto a base directory, users may find ways to navigate outside the permitted area using components such as double dots, encoded separators, absolute paths, or symbolic links. This is the path traversal vulnerability class.

Path canonicalization resolves a path to the representation actually used by the operating system or filesystem library. Validation must occur against the exact representation that will be opened, while accounting for differences across URL decoding, Unicode, separators, filesystems, and symbolic links. A simple string check is rarely sufficient.

This lesson falls within the scope of controlling untrusted path and filename data. The objective is to confine all file operations within an authorized area, handle canonicalization consistently, and prevent validating one path while ultimately opening a different resource.

## Expected Outcomes

After this lesson, developers will be able to:

- Explain path traversal and the ways paths can escape a base directory.
- Distinguish between logical paths, absolute paths, resolved paths, and canonical paths.
- Determine the proper order of decode, normalize, validate, and resolve steps.
- Use platform path APIs instead of manual string path concatenation.
- Check containment using path relationships rather than string prefixes.
- Identify risks from symlinks, reparse points, hard links, and TOCTOU.
- Protect upload, download, preview, archive extraction, and static file serving flows.
- Design tests across multiple operating systems, encodings, and filesystems.
- Prefer server-generated storage identifiers over client-controlled paths.

## 1. What Is Path Traversal?

Path traversal occurs when input causes an application to access a path outside the resource area permitted for the operation. Attackers typically alter a file or path parameter to escape the intended base directory.

For example, an application specifies reading files inside a reports directory:

~~~ts
const filePath = path.join(reportDirectory, request.query.file);
const data = await fs.readFile(filePath);
~~~

If the file parameter contains parent-directory navigation components, the result can point outside `reportDirectory`. The application might inadvertently read configuration files, secrets, other users' data, or system files accessible to the process.

### 1.1 Common Path Forms

| Input Form | Meaning | Risk |
|---|---|---|
| ../secret.txt | Traverse up to parent directory | Escapes base directory |
| ..\\secret.txt | Windows-style separator | Bypasses checks looking only for slashes |
| %2e%2e%2fsecret.txt | URL-encoded dots and slash | Bypasses if decoded in a later layer |
| %252e%252e%252fsecret.txt | Multi-layer encoded form | Bypasses under repeated decoding |
| /etc/passwd | POSIX-style absolute path | Ignores root during resolution |
| C:\\Windows\\... | Windows-style absolute path | Accesses another volume |
| \\\\server\\share\\file | UNC path | Accesses network share |
| C:relative.txt | Drive-relative path | May depend on the drive's current working directory |
| folder\\..\\secret.txt | Navigation component mixing separators | Cross-platform discrepancies |
| link/file.txt | Traverses through a symbolic link | Escapes root even though the string looks inside root |

These examples describe input classes to consider; exact behavior depends on the runtime, libraries, and operating system. Do not rely on a single payload to assess traversal resilience.

### 1.2 Which Operations Are Susceptible to Path Traversal?

- Reading files by name or path from a request.
- Downloading attachments or reports.
- Writing uploaded files to storage.
- Deleting or renaming files.
- Generating previews or thumbnails.
- Extracting ZIP/TAR archives.
- Loading templates, configurations, or plugins.
- Serving static files.
- Processing paths from message queues or external integrations.
- Invoking document conversion tools that take path arguments.

Any operation combining untrusted input with the filesystem requires boundary checks.

## 2. Logical Paths vs. Filesystem Paths

Not every path-like string is a filesystem path. An API might accept a logical identifier like `report/2026/summary`, whereas the storage backend uses an object key or internal ID.

Distinguish between:

- **Logical path:** A format exposed by the API, potentially consisting only of valid segments.
- **Relative path:** A path relative to a base directory.
- **Absolute path:** A path starting from a specific root or volume.
- **Resolved path:** The result after joining and processing path components.
- **Canonical/real path:** The path returned by the filesystem or `realpath` API after resolving symlinks and platform aliases.
- **Storage key:** An internal identifier that is not necessarily a path selectable by the client.

If the product only needs users to pick an already-uploaded file, accept a file ID and look up metadata in the database. There is no need to let clients send physical paths.

Example:

~~~ts
const file = await fileRepository.findById(request.params.fileId);

if (!file || file.ownerId !== authenticatedUser.id) {
  throw new NotFoundError();
}

return storage.read(file.storageKey);
~~~

Here the client selects a resource by ID; the server resolves the storage key after authentication and authorization checks. The ID must still undergo access control checks, but it never directly controls filesystem structure.

## 3. What Is Canonicalization?

Canonicalization converts a value with multiple possible representations into a standard form according to deterministic rules. For paths, this process may handle separators, dot components, relative paths, encoded characters, and symbolic links.

For example, two paths may point to the same location once resolved:

~~~text
/reports/2026/../2026/summary.pdf
/reports/2026/summary.pdf
~~~

However, canonicalization does not mean that strings looking alike behave identically on every filesystem. Case sensitivity, Unicode normalization, symlinks, mount points, junctions, and reparse points can alter the outcome.

The goal is not to strip a few suspicious substrings. The goal is to determine the exact resource that will be accessed and prove that resource lies within the permitted boundary.

### 3.1 Steps to Distinguish

| Step | Responsibility | Example |
|---|---|---|
| Decode | Convert transport representation to application value | URL percent-encoding |
| Unicode normalization | Normalize code points per policy | NFC where appropriate |
| Separator policy | Define permitted separators | Accept only slash in logical paths |
| Segment validation | Validate each component | Reject empty, dot, or dot-dot segments |
| Path resolution | Join with root and process dot segments | path.resolve |
| Filesystem canonicalization | Determine target after symlinks/aliases | realpath or handle-based resolution |
| Containment check | Confirm target lies inside allowed root | path.relative or equivalent API |
| Secure open | Open the exact verified object | dirfd/openat, no-follow, or platform API |

Not every application needs to implement every step manually. However, you must know where the framework already decodes or resolves and avoid repeating the same step inconsistently.

## 4. Order of Decoding and Validation

A common mistake is validating a string before another layer decodes it. For instance, middleware checks that `../` is absent, but the router or storage adapter decodes percent-encoding afterward.

Rules:

1. Identify the protocol and the layer responsible for decoding.
2. Decode exactly once according to the protocol contract.
3. Reject malformed encodings or ambiguous representations.
4. Normalize Unicode and separators per the field's policy.
5. Validate each segment and path form.
6. Resolve using the platform's path API.
7. Check containment on the resolved/canonical result.
8. Open the resource using mechanisms that mitigate race conditions.

### 4.1 Avoid Repeated Decoding

For example, a string may contain encoded percent signs:

~~~text
%252e%252e%252fprivate.txt
~~~

After one decode pass, it can become:

~~~text
%2e%2e%2fprivate.txt
~~~

If the next layer decodes again, it becomes a form containing dot segments and slashes. If the validator only checked after the first decode, a downstream layer can produce a different path.

Do not call `decodeURIComponent` in a loop until no percent signs remain. Define a single decoding boundary. If data has already been decoded by the framework before reaching the handler, do not decode again unless the input contract explicitly specifies another encoding layer.

If percent-encoding is malformed, reject the request rather than attempting to repair the string differently across layers.

### 4.2 Encoded Separators and Backslashes

Different layers handle slashes and backslashes differently. A reverse proxy might preserve encoded slashes, a router might decode them, and the application might use Windows or POSIX path APIs.

Clearly specify:

- Does the logical path permit slashes?
- Are backslashes rejected on all platforms or treated as separators?
- Are encoded slashes/backslashes rejected at the edge?
- Are separators permitted inside a single segment?
- Does any layer normalize separators before the validator?

If an API only needs a single filename, disallow path separators. If an API needs a relative path, parse it into segments and validate each segment.

## 5. Use Path APIs Instead of String Concatenation

Do not construct paths via string concatenation:

~~~ts
const target = root + "/" + userInput;
~~~

This can fail when `root` already ends with a separator, `input` is an absolute path, or different separators are used. Use the runtime's path API to resolve according to the platform.

Example:

~~~ts
import path from "node:path";

const candidate = path.resolve(rootDirectory, relativePath);
~~~

`path.resolve` processes path components and returns an absolute path. However, it does not guarantee `candidate` lies inside `rootDirectory`. If `relativePath` is an absolute path, the result can ignore the root. Therefore, check containment after resolution.

### 5.1 Do Not Use `startsWith(root)` for Containment Checks

The following check is insufficient:

~~~ts
if (!candidate.startsWith(rootDirectory)) {
  throw new Error("Outside root");
}
~~~

Suppose `root` is `/srv/app/files` and `candidate` is `/srv/app/files-backup/secret.txt`. The candidate string still starts with `root`, yet it actually resides in a sibling directory.

Use `path.relative` to determine path relationships:

~~~ts
function isStrictlyInside(root: string, target: string): boolean {
  const relative = path.relative(root, target);

  return (
    relative !== "" &&
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative)
  );
}
~~~

This function verifies the lexical relationship between two paths resolved on the same platform. It does not handle symlinks and does not replace filesystem canonicalization.

If the root directory itself is permitted as a target, a dedicated policy is needed. For file reads, typically the target must be required to be a file strictly inside `root` rather than `root` itself.

### 5.2 Lexical Containment Check Example

~~~ts
import path from "node:path";

function resolveUnderRoot(rootInput: string, userPath: string): string {
  if (
    typeof userPath !== "string" ||
    userPath.length === 0 ||
    userPath.includes("\0")
  ) {
    throw new Error("Invalid path");
  }

  const root = path.resolve(rootInput);
  const candidate = path.resolve(root, userPath);
  const relative = path.relative(root, candidate);

  const inside =
    relative !== "" &&
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative);

  if (!inside) {
    throw new Error("Path is outside the permitted directory");
  }

  return candidate;
}
~~~

This is merely an example of lexical containment checking for a path received under a strict contract. It does not check symlinks, reparse points, race conditions, access permissions, or filesystem Unicode/case differences. Do not rely on this function alone as the final guarantee in environments where adversaries can modify the filesystem.

## 6. Validate Segments Before Resolution

If an API accepts a logical path as a list of segments, each segment can be constrained before joining:

~~~ts
function validatePathSegments(segments: unknown): string[] {
  if (
    !Array.isArray(segments) ||
    segments.length === 0 ||
    segments.length > 20
  ) {
    throw new Error("Invalid path segments");
  }

  return segments.map((segment) => {
    if (
      typeof segment !== "string" ||
      segment.length === 0 ||
      segment === "." ||
      segment === ".." ||
      segment.includes("/") ||
      segment.includes("\\") ||
      segment.includes("\0") ||
      segment.includes(":")
    ) {
      throw new Error("Invalid path segment");
    }

    if (/[\u0000-\u001F\u007F]/u.test(segment)) {
      throw new Error("Control characters are not allowed");
    }

    return segment.normalize("NFC");
  });
}
~~~

This example illustrates a logical segment policy: disallowing separators, dot segments, NUL, control characters, or colons within a segment. Real-world policies must consider valid names per product and target filesystem. Prohibiting colons is not always necessary on POSIX, but blocking them can make a shared logical path safer when running on Windows, where colons can relate to drives or alternate data streams.

After validating segments, you must still resolve against the root and verify containment. Segment validation is an additional layer of defense, not a replacement for final path checks.

## 7. Differences Between POSIX and Windows

An application may be developed on one operating system and deployed on another. Path rules are not identical across them.

| Characteristic | Typical POSIX | Typical Windows |
|---|---|---|
| Separator | Slash / | Backslash is standard; slash is also accepted by some APIs |
| Absolute path | Starts with / | Includes drive like C:\\ or UNC path |
| Case sensitivity | Typically case-sensitive | Typically case-insensitive on default filesystems, with exceptions |
| Drive-relative | No concept of drive letters | C:folder can be relative to the drive's current directory |
| UNC | Not a standard POSIX path form | \\\\server\\share\\... |
| Alternate data stream | No common equivalent mechanism | Colon can indicate an alternate stream |
| Reserved names | Rules vary by filesystem | Reserved device names such as CON, NUL, AUX |
| Trailing dot/space | Can be valid depending on filesystem | Win32 path handling may strip or specially interpret them |

Do not parse Windows paths with POSIX libraries or vice versa. Use the path implementation matching the target operating system, while rejecting path forms outside the API contract.

### 7.1 Absolute and Drive-Relative Paths

The following forms require explicit consideration:

~~~text
/etc/secret
C:\private\secret.txt
C:private\secret.txt
\\server\share\secret.txt
\rooted-on-current-drive\file.txt
~~~

A check relying solely on `path.isAbsolute` on Linux may fail to recognize all Windows path forms. If the system accepts client input and runs cross-platform, define logical paths independently of physical paths, or reject all disallowed absolute/drive/UNC forms prior to conversion.

Do not rely on the current working directory to anchor data regions. The root must be a fixed, controlled configuration directory unaffected by requests.

## 8. Symlinks, Junctions, and Reparse Points

Lexical containment checks are insufficient if symbolic links inside the root point outside.

Example layout:

~~~text
/var/app/uploads/
  public/
  shared -> /etc/
~~~

The path `/var/app/uploads/shared/passwd` sits lexically under `uploads`, yet traversing the symlink can cause the filesystem to open `/etc/passwd`.

Similar mechanisms exist on Windows via junctions or reparse points. Never assume every filesystem contains only regular files and directories.

### 8.1 Use `realpath` and Re-Verify

For existing files, you can resolve both root and target via `realpath` and then verify containment on the result:

~~~ts
import path from "node:path";
import { realpath, stat } from "node:fs/promises";

function isInside(root: string, target: string): boolean {
  const relative = path.relative(root, target);

  return (
    relative !== "" &&
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative)
  );
}

async function resolveExistingFile(
  rootInput: string,
  userPath: string
): Promise<string> {
  const root = await realpath(rootInput);
  const candidate = path.resolve(root, userPath);

  if (!isInside(root, candidate)) {
    throw new Error("Path is outside root");
  }

  const actual = await realpath(candidate);

  if (!isInside(root, actual)) {
    throw new Error("Resolved file is outside root");
  }

  const info = await stat(actual);

  if (!info.isFile()) {
    throw new Error("Expected a regular file");
  }

  return actual;
}
~~~

This example demonstrates two checks: before `realpath` to block lexical traversal, and after `realpath` to check symlink resolution. It still has a TOCTOU limitation: the filesystem can change after `realpath`/`stat` completes but before the application opens the file. Do not treat this snippet as a complete solution where attackers can concurrently mutate directories.

### 8.2 Do Not Trust a Symlink Merely Because It Resides Inside Root

A symlink can be created by an uploading user, another process, or an extraction job. If storage allows symlinks, path validation must account for the actual target.

A generally safer policy for upload areas:

- Do not allow clients to create symlinks.
- Do not follow symlinks when processing uploaded files unless required by the use case.
- Separate upload areas from directories containing code, configs, and secrets.
- Use filesystem permissions so the process can only read/write necessary areas.
- Inspect file types and object kinds before use.
- Never serve symlinks pointing outside the public area.

On Windows systems, inspect reparse points and junctions using appropriate APIs; do not rely solely on path strings.

## 9. TOCTOU: Checking Once, Opening Later

TOCTOU stands for time-of-check to time-of-use. The flaw occurs when an application validates an object and later uses the path, while filesystem state changes in between.

Example:

1. The application calls `realpath` and confirms the file lies within root.
2. Another process swaps a symlink or directory entry.
3. The application calls `open` using the old path string.
4. The OS opens a different object from the one validated.

Consequently, `realpath` followed by `open` can still suffer a race condition if an attacker can modify directory structures.

### 9.1 Mitigate Races with Handle-Based Access

Where supported by the OS, a stronger design opens the base directory as a directory handle/file descriptor and opens each component relative to that handle, while refusing to follow symlinks/reparse points per policy.

On POSIX, APIs like `openat` and the `O_NOFOLLOW` flag help restrict resolution relative to a directory descriptor. For stricter guarantees on Linux, `openat2` with resolve flags can forbid root escapes, symlinks, or mount traversal per policy.

Notes:

- `O_NOFOLLOW` on a single `open` typically controls only the final component's symlink; it does not automatically protect all parent components.
- Process segment-by-segment or use kernel APIs with appropriate resolution policies.
- Verify file type via the opened file descriptor rather than re-opening by path string after validation.
- Use directory permissions to prevent untrusted processes from modifying parent directories.
- On Windows, use handles and appropriate reparse-point control flags/APIs.

If a high-level runtime lacks sufficiently strong primitives, isolate storage, drop process privileges, and delegate to a dedicated file-management service rather than attempting to build race-free path security via strings.

## 10. Paths When Creating New Files

For files that do not yet exist, `realpath` cannot be called on the target prior to creation. Validate the parent directory and create the file in a way that avoids overwrites or following symlinks.

Rules:

1. Root is a fixed configuration directory.
2. Validate every segment of the new name.
3. Resolve the parent path and verify containment.
4. Resolve/canonicalize the existing parent directory.
5. Open the file in exclusive creation mode where appropriate.
6. Do not follow symlinks at the final component if policy forbids it.
7. Verify the file descriptor/handle after opening.
8. Never let clients dictate overwriting arbitrary files.

A Node.js example for file creation can use the `wx` flag to avoid overwriting an existing file:

~~~ts
import { open } from "node:fs/promises";

const handle = await open(targetPath, "wx", 0o600);

try {
  await handle.writeFile(content);
} finally {
  await handle.close();
}
~~~

`wx` helps prevent overwriting an existing file under the API's semantics, though it does not by itself resolve all parent-path or symlink races. Where attackers can concurrently alter directories, handle-relative secure open or storage isolation is needed.

Do not use original upload filenames directly as storage names. Generate random storage keys or server-side IDs and store the display filename as separate metadata.

## 11. Archive Extraction and Zip Slip

Path traversal frequently surfaces during archive extraction. An entry in a ZIP/TAR file can contain a path with dot segments or an absolute path. If the extractor joins the entry name onto the target directory without validation, files can be written outside the extraction root. This vulnerability is commonly called Zip Slip.

Unsafe example:

~~~ts
for (const entry of archive.entries) {
  const target = path.join(extractionRoot, entry.name);
  await writeEntry(target, entry.data);
}
~~~

Never assume an entry name is safe simply because it comes from a structurally valid archive.

### 11.1 Safe Extraction Procedure

- Define a fixed extraction root and create the directory with minimal permissions.
- Parse entry paths according to the exact archive format.
- Reject absolute paths, drive prefixes, UNC paths, and dot segments.
- Normalize separators per policy.
- Resolve the target and verify containment.
- Reject symlinks/hardlinks or handle them under very strict policy.
- Do not follow links created by earlier entries when writing later entries.
- Limit entry count, individual file size, total extracted size, and compression ratio.
- Limit directory depth and name length.
- Handle duplicate names according to an explicit policy.
- Use maintained and up-to-date archive libraries.

### 11.2 Validate Every Entry Before Writing

An archive can contain many entries, so validating once at the archive level is insufficient. Every entry must be checked independently. Entry ordering also matters: one entry can create a symlink, and a subsequent entry can write through that symlink.

The simplest safe approach is disallowing symlinks/hardlinks in archives unless the product requires them. If support is mandatory, use an extractor with link protections and handle-based target controls rather than relying solely on path strings.

## 12. File Upload, Download, and Static Serving

### 12.1 Upload

- Never use the raw filename as a storage path.
- Generate random storage keys or internal IDs.
- Store the original name as bounded metadata.
- Check size, content type, and permissions.
- Store files outside the web root or in private object storage.
- Do not allow uploads to create symlinks or arbitrary paths.
- Never use filenames to determine ownership.

### 12.2 Download

- Clients send a file ID; the server looks up metadata and checks owner/tenant/permission.
- The storage key comes from the authenticated record.
- Physical paths are resolved inside a fixed storage area.
- Verify the file exists and check its object type.
- Do not return physical paths or internal storage keys.
- Every retry download and Range request must enforce authorization.

### 12.3 Static File Serving

If a web server serves a public directory, confine the document root to the designated folder. Prevent URL paths from escaping root or traversing symlinks outside. Review alias, rewrite, encoded slash, and symlink-following configurations on the web server/reverse proxy.

Do not serve private upload directories directly as a static root merely for download speed. If a CDN is required, generate appropriately scoped and time-limited URLs or use an authorizing storage gateway.

## 13. Unicode and Filesystem Canonicalization

Filenames can have multiple Unicode representations. Some filesystems or synchronization systems normalize or compare names differently. Two names that look identical in the UI may not share the same bytes or code points.

Determine:

- Are filenames NFC-normalized or preserved as-is?
- Is the filesystem case-sensitive?
- Are invisible characters or bidi controls forbidden?
- How are trailing dots/spaces handled on Windows?
- Are there reserved device names to reject?
- Can two distinct application-level names map to the same filesystem name?

Do not apply NFKC or blanket ASCII conversion if it corrupts valid names. For storage keys, prefer safe server-generated IDs; Unicode names remain display metadata. If user-chosen path segments are necessary, apply a consistent policy and check for collisions after canonicalizing for the target filesystem.

## 14. Access Control and Path Traversal Are Separate Layers

Containment checks only verify that a file lies within a permitted physical region. They do not verify that a user is authorized to read that specific file.

For example, two users may have files inside the same storage directory. Both paths reside under root, yet user A must not read user B's file.

Correct flow:

1. Authenticate the caller.
2. Look up the resource by ID.
3. Verify tenant, owner, and permissions.
4. Retrieve the storage key from trusted metadata.
5. Resolve and verify containment.
6. Open the file securely.
7. Return the content with an appropriate response policy.

Do not use path containment as a substitute for authorization. Do not use authorization as a substitute for path containment. They enforce two distinct boundaries.

## 15. Logs and Error Messages

Paths often contain sensitive information such as OS usernames, deployment directories, project names, or storage layouts.

Do not return to clients:

- Server absolute paths.
- Stack traces containing internal paths.
- Volume names or network shares.
- Mount point details.
- Unhandled filesystem exception details.

Internal logs can record request IDs, resource IDs, operations, policy outcomes, and error codes. If logging paths for investigation is necessary, bound length, escape control characters, redact sensitive segments, and enforce access/retention controls.

Never log raw paths containing CR/LF or control characters in a way that permits log forging. Structured logging separates data fields from log formatting.

## 16. Path Validation Pipeline Example

A generalized pipeline for logical paths might look like:

~~~mermaid
flowchart TD
    A["Request path / file ID"] --> B["Bound size and type"]
    B --> C["Decode exactly once at boundary"]
    C --> D["Validate segments and Unicode policy"]
    D --> E["Resolve under fixed root"]
    E --> F["Check lexical containment"]
    F --> G["Canonicalize filesystem / check links"]
    G --> H["Re-check containment"]
    H --> I["Resource authorization"]
    I --> J["Secure open via appropriate handle"]
    J --> K["Verify file type and return response"]
~~~

Authorization ordering may occur before or after certain lookup steps depending on architecture, but path validation must never substitute for access control. With resource IDs, authentication and metadata permission checks should generally precede retrieving the storage key.

In systems where adversaries can concurrently alter the filesystem, secure open must be coupled with handle-based resolution to mitigate TOCTOU. `realpath` and containment checks alone are insufficient.

## 17. Common Implementation Mistakes

- **String concatenation of paths:** Misses separators, absolute paths, and platform rules.
- **Searching only for `../`:** Misses backslashes, encodings, dot segments, and aliases.
- **Multiple decoding passes:** Introduces traversal after the validator has already run.
- **Validating before decoding:** Downstream layers can turn the string into a different path.
- **Using `startsWith(root)`:** Confuses sibling directories sharing the same prefix as root.
- **Using `path.resolve` alone:** Resolution does not prove the result stays inside root.
- **Checking lexical paths only:** Misses symlinks/junctions pointing outside.
- **`realpath` then `open` via path string:** Remains vulnerable to TOCTOU.
- **Using the wrong platform's path module:** Parsing Windows paths as POSIX or vice versa.
- **Trusting uploaded filenames:** Original names may contain path components or control characters.
- **Extracting archives without checking entries:** Creates Zip Slip vulnerabilities.
- **Allowing symlinks in archives:** Later entries can write outside the extraction root.
- **Substituting path containment for authorization:** A file inside root can still belong to another user.
- **Returning absolute paths in errors:** Leaks system layout.
- **Serving uploads from the web root:** Turns untrusted files into same-origin content.
- **Unbounded archive entry count/size:** Can cause resource exhaustion.

## 18. Testing Path Traversal and Canonicalization

Test suites should run on every supported operating system and filesystem, as behaviors differ.

| Category | Input or Scenario | Expected Result |
|---|---|---|
| Dot segment | ../secret | Rejected or unable to escape root |
| Backslash | ..\\secret | Does not bypass policy |
| URL encoding | %2e%2e%2f | Decoded exactly once then rejected |
| Double encoding | %252e%252e%252f | No secondary decoding in downstream layers |
| Absolute POSIX | /etc/secret | Rejected |
| Absolute Windows | C:\\private\\file | Rejected on all platforms accepting shared input |
| UNC | \\\\server\\share\\file | Rejected if no use case exists |
| Drive-relative | C:private\\file | Rejected |
| Null byte | Name containing NUL | Rejected |
| Mixed separators | folder/..\\secret | Cannot escape root |
| Prefix sibling | /data/files-evil | Not treated as inside /data/files |
| Symlink escape | Link inside root pointing outside | Rejected |
| Reparse/junction | Junction pointing outside root | Rejected |
| TOCTOU | Swap link between check and open | Secure open never accesses outside root |
| Archive traversal | Entry with dot segments | Never writes outside extraction root |
| Archive link | Symlink entry followed by subsequent write entry | Rejected or handled safely |
| Unicode | NFC/NFD and invisible characters | Per policy, no unintended collisions |
| Case sensitivity | Two names differing only in case | Consistent behavior per filesystem |
| Reserved names | CON, NUL, or trailing dots/spaces | Rejected or renamed per policy |
| Authorization | User A requests User B's file | Rejected even though path is inside root |

Beyond validator unit tests, run integration tests against real filesystems, archive extractors, web servers, and storage backends. Confirm no file outside root can be read, written, deleted, or returned. Also inspect logs and error responses to ensure internal paths are never exposed.

## 19. Pre-Release Checklist

- [ ] API uses resource IDs or logical paths with an explicit contract.
- [ ] Root directory is a fixed configuration, not taken from requests.
- [ ] Raw filenames separate storage keys from display names.
- [ ] Decoding happens exactly once at a defined boundary.
- [ ] No duplicate decoding occurs in middleware, services, or storage adapters.
- [ ] Separators and path segments are validated per policy.
- [ ] Absolute paths, drive paths, UNC, and drive-relative paths are rejected unless needed.
- [ ] Platform-appropriate path APIs are used; no manual string path concatenation.
- [ ] Containment uses `path.relative` or equivalent APIs, never `startsWith`.
- [ ] `realpath`/canonical target is verified when files already exist.
- [ ] Symlinks, junctions, and reparse points are handled per policy.
- [ ] TOCTOU is mitigated via handle-based secure open or appropriate storage isolation.
- [ ] New files are created exclusively when needed without arbitrary overwrites.
- [ ] Archive entries are validated individually; symlinks/hardlinks and Zip Slip are handled.
- [ ] Uploads reside outside the web root or in private object storage.
- [ ] Authorization is enforced independently of path containment.
- [ ] Range requests and download requests enforce permissions.
- [ ] File types and sizes are verified before processing.
- [ ] Error responses do not disclose absolute paths or stack traces.
- [ ] Logs use structured fields and sanitize control characters.
- [ ] Tests cover supported OSes/filesystems, including symlinks and race conditions.

## Conclusion

Path traversal occurs when path data causes an application to access resources outside its authorized scope. Establish clear decoding boundaries, validate segments, resolve using platform path APIs, and verify containment via path relationships. For existing files, account for `realpath`, symlinks, and filesystem differences; in environments subject to concurrent modification, use handle-based secure open to mitigate TOCTOU. Prefer server-managed file IDs and storage keys, enforce authorization independently, and protect archive extraction flows separately. Canonicalization is only effective when the validated value represents the exact object ultimately opened.
