# Path Normalization and Cross-OS Separators

Within `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, path canonicalization is the step of converting a path into a predefined representation so that validation and consumption refer to the exact same resource. This is critical when an application receives filenames, relative paths, URL paths, or archive entries from untrusted sources. A string that appears to sit inside a permitted directory can still be interpreted by the operating system as a different path due to separators, `.`/`..` components, drive prefixes, UNC paths, encoding, or symbolic links.

Differences between operating systems complicate the problem. POSIX typically uses `/` as a separator and allows `\` as a filename character; Windows generally accepts both `/` and `\` in many path APIs, has drive letters, UNC paths, device namespaces, and special rules for device names. If one layer validates using one OS's rules while a subsequent layer opens the file using another OS's rules, checks can be bypassed.

The goal of this lesson is to establish a safe path-handling workflow: define input semantics, parse per the appropriate platform/contract, normalize consistently, verify the path resides inside the allowed root, and open the resource in a way that mitigates symbolic link and TOCTOU risks. Path normalization must not be treated as a substitute for authorization, file permission controls, or content-type restrictions.

## 1. A Path Is a Structure, Not Just a String

A path typically consists of components with distinct meanings:

- **Root:** the starting point of a path namespace, such as `/`, `C:\`, or a UNC share.
- **Volume/drive:** the device or volume to which the path belongs, such as `C:` on Windows.
- **Separator:** the character separating components, typically `/` on POSIX and `\` on Windows.
- **Path components:** directory/file names, which may contain special components `.` and `..`.
- **Filesystem metadata:** symbolic links, junctions, reparse points, case sensitivity, Unicode handling, and access permissions.

Therefore, do not protect paths simply by searching for the substring `../`, replacing `\` with `/` globally, or comparing raw strings. Use the platform's path parsers and APIs to manipulate components properly.

## 2. Separator and Semantics Differences Between POSIX and Windows

| Characteristic | POSIX (e.g., Linux) | Windows |
|---|---|---|
| Common separator | `/` | `\`; many APIs also accept `/` |
| Backslash in filenames | Usually a valid character in a name | Used as a separator in standard paths |
| Absolute path | Starts with `/` | Can be `C:\folder\file`, UNC, or a special namespace |
| Drive/volume | No Windows-style drive letters | Has drive letters such as `C:`; `C:folder` is a path relative to the current directory of drive C: |
| UNC/network path | No universal UNC syntax at the filesystem layer | Uses `\\server\share\...` format |
| Case sensitivity | Typically case-sensitive, though dependent on filesystem/mount | Typically case-insensitive on standard volumes, though configurable per directory |
| Special names | Primarily `/` and NUL forbidden in components | Has reserved device names, `:` has special meaning, trailing dot/space rules, and special namespaces |

Examples of representations to recognize when an application processes Windows paths:

```text
C:\data\reports\annual.pdf       absolute path on drive C:
C:reports\annual.pdf              relative path to current directory of drive C:
\reports\annual.pdf               rooted path on the current drive
\\fileserver\share\report.pdf   UNC network path
\\?\C:\data\report.pdf           extended-length/device namespace
```

These forms are not equivalent. In particular, `C:folder\file` is not the same as `C:\folder\file`: the former depends on the current working directory of drive C. An application expecting a relative path should reject drive-relative, absolute, UNC, and device paths unless the feature has a clear reason to support them.

On POSIX, `\` is generally not a filesystem separator. A check that only strips `../` may fail to catch strings containing backslashes when data is subsequently passed to Windows. If an application needs a portable path format across operating systems, define an explicit logical syntax—such as allowing only `/`—and parse against that contract. You can reject `\` right at the boundary to avoid one layer treating it as a filename character while another treats it as a separator.

## 3. Representations Requiring Scrutiny

### `.` and `..` Components

`.` represents the current directory; `..` represents the parent directory in many path systems. If input is concatenated directly onto a root directory, `..` components can make the path escape the permitted area. Substring checks are insufficient because components can be encoded, contain repeated separators, or be normalized at another layer.

You must parse into path components, normalize components using platform APIs, and then verify the result remains inside the permitted root directory. Do not use string checks like `candidate.startsWith(rootString)` because `/srv/app-data-evil/file` also starts with `/srv/app-data` even though it is a sibling directory rather than a child of the root.

### Slashes, Backslashes, and Repeated Separators

Some Windows APIs accept both `/` and `\`; some application components or libraries normalize only one separator type. Repeated separators, leading separators, and trailing separators can alter meaning. The application needs an explicit policy: which relative path formats are accepted, whether repeated separators are permitted, and whether they are normalized before checking or rejected outright.

If a request is parsed on Linux while the file is processed by a Windows worker, unify the path syntax in the protocol. The safer approach is usually to send a server-generated object ID or logical key instead of sending an OS-native path.

### Absolute Paths, Drive Prefixes, and UNC

When a feature only needs to select files inside a root directory, input should be a relative path. Reject absolute paths, drive prefixes, drive-relative paths, UNC paths, and device namespaces. Do not prepend a root onto an absolute path and assume the result stays inside the root; several APIs discard the prepended root when the appended component is absolute.

### Device Names, Alternate Data Streams, and Special Windows Names

Windows reserves device names such as `CON`, `PRN`, `AUX`, `NUL`, `COM1`, and `LPT1` (along with certain variants). The `:` character can denote an alternate data stream; names ending in dots or spaces may be normalized differently depending on the API. If the application needs portable names or stores user-provided files, use server-generated names instead of trying to safely accept the entire Windows filename namespace.

An extension allowlist does not address these semantics. Filenames must be treated as untrusted metadata; actual file formats must be verified with appropriate parsers/signatures, and files must be stored in non-executable locations.

### Case Sensitivity and Unicode

Do not assume that `Report.txt` and `report.txt` are always the same file or always two distinct files. POSIX is usually case-sensitive and Windows is usually case-insensitive on common volumes, though configurations can vary. Unicode can also represent a character using precomposed or combining-character forms; filesystems and libraries may handle them differently.

Do not arbitrarily lowercase or Unicode-normalize every path. Doing so can cause two valid names to collide or create inconsistencies between validation and access. If an application requires portable names, define explicit case and Unicode policies at the logical naming layer, reject collisions after canonicalization, and use server-managed keys for storage resources.

## 4. URL Encoding and Path Separators

URL paths and filesystem paths are two distinct contexts. URLs use percent-encoding; filesystems have their own separators and naming rules. One layer might decode `%2F` or `%5C`, while another treats that string literally. If an application validates before decoding yet uses the value after decoding, the data can change structure after the check.

Practical rules:

1. Parse URLs with a URL/framework library; never split strings manually with `split('/')` prior to handling encoding.
2. Identify exactly which layer decodes percent-encoding and decode only once per protocol.
3. If encoded separators could cause routers, proxies, and applications to interpret paths differently, reject them or configure consistent layer handling.
4. Once the path value is obtained per contract, parse it into path components; never append raw URL paths to filesystem paths.
5. Use internal IDs/keys to map resources rather than turning user-controlled URL paths into physical paths.

For example, an endpoint `/download/{fileId}` should accept a `fileId` with a strict format and look up server-managed metadata to obtain the object key. This design avoids letting users directly control directories and filenames on the server.

## 5. Path Normalization and Verification Workflow

For features that genuinely need to accept relative paths, apply the following workflow:

1. **Define the contract:** accept only relative paths matching a published syntax; specify separators, encoding, Unicode, and case rules.
2. **Parse in the right context:** use the platform's path parser or a parser for the chosen logical format; do not guess semantics.
3. **Reject unsupported roots and namespaces:** absolute paths, drive-relative paths, UNC, device namespaces, special prefixes, and anomalous empty components.
4. **Canonicalize:** resolve `.`/`..`, separators, and components via path APIs; decode exactly once at the protocol layer before inspection.
5. **Resolve beneath a trusted root:** combine with a fixed server-configured root, normalize to an absolute path, and check the relationship by component.
6. **Handle symbolic links/reparse points:** verify the actual target of the file and parent directories remains within the permitted area; consider operating through safe directory handles to prevent modifications between check and open.
7. **Check authorization and content type:** verify the caller's permissions on the resource, enforce file type/size limits, and use safe parsers if content must be processed.
8. **Open and use:** use safe filesystem APIs with least privilege; never revert to opening via raw input after checking a different path.

The crucial rule is to inspect the exact object the application will open. Checking a normalized string and then opening a different path renders all controls ineffective.

## 6. Do Not Use String Prefixes to Verify Containment

Suppose the root directory is `/srv/app/data`. A string check `candidate.startsWith("/srv/app/data")` would accept `/srv/app/data-backup/secret.txt`. Similarly on Windows, string comparison can miss drive letters, case semantics, or component boundaries.

Use path APIs that perform component-aware comparison. Java example illustrating a lexical containment check for a relative path:

```java
Path root = configuredRoot.toRealPath();
Path supplied = Paths.get(userRelativePath);

if (supplied.isAbsolute() || supplied.getRoot() != null) {
    throw new InvalidPathException(userRelativePath, "Absolute path is not allowed");
}

Path candidate = root.resolve(supplied).normalize();
if (candidate.equals(root) || !candidate.startsWith(root)) {
    throw new SecurityException("Path escapes the allowed directory");
}
```

`Path.startsWith(Path)` compares path components rather than character prefixes. The example above only illustrates containment after normalization; it does not solve symbolic links, junctions/reparse points, non-existent files, or race conditions. Do not use this snippet as a complete guarantee when opening files inside directories modifiable by others.

If a file already exists, you can obtain its real path with `toRealPath()` and verify it still resides under the real root. However, between the check and the file open, a path component could be altered. For directories writable by untrusted actors, use mechanisms that open relative to a safe directory handle, refuse to follow unintended symbolic links/reparse points, or isolate storage so no other actor can mutate the directory structure in the interim. Exact mechanisms depend on the operating system and runtime.

## 7. Symbolic Links, Junctions, and TOCTOU

Normalization handles lexical structures such as `.` and `..`; it does not traverse the filesystem to resolve symbolic links. A path that appears to sit under the root can point via a symbolic link to an outside directory. On Windows, junctions and other reparse points can likewise redirect paths.

Example risk:

1. The application verifies that `root/uploads/report.pdf` lies within `root`.
2. An actor with directory write access swaps a symbolic link or reparse point along the path.
3. The application later opens the same path name and the OS resolves to a different target.

This is TOCTOU (time-of-check to time-of-use): the object checked is no longer the object used. Mitigations include:

- Prevent untrusted users or processes from creating/modifying parent directories in sensitive storage areas.
- Use dedicated directories, least privilege, and server-managed ownership.
- Check real paths and symbolic link/reparse point types per policy.
- Prefer APIs that open files relative to a safely opened directory handle, with no-follow-symlink options where supported by the platform.
- Retain a handle to the opened object and operate via that handle instead of checking a name and reopening by string.
- When creating new files, use exclusive/no-overwrite creation modes and random server-generated names.

Do not rely on a single `exists()` or `isSymbolicLink()` call before opening to guarantee safety in a concurrently modifiable environment. Account for directory modification permissions, reparse points, and race conditions on the actual filesystem.

## 8. Archive Extraction and Zip Slip

Archive entries typically contain path names controlled by the archive creator. If an extractor concatenates entry names onto a destination directory without verification, entries can escape the extraction directory. This bug class is commonly called Zip Slip; the same principle applies to other archive formats.

Safe extraction workflow:

- Parse archives using maintained libraries and limit entry counts, per-entry sizes, total decompressed bytes, compression ratios, and archive nesting depth.
- Explicitly identify the archive format and separators used by the library; reject absolute paths, drive prefixes, UNC/device prefixes, and `..` components.
- Normalize entries into paths beneath a fixed extraction root; verify component-based containment after normalization.
- Disallow entries from creating symbolic links, hard links, or reparse points unless functionally required; if supported, verify link targets remain inside the root and control creation order.
- Create directories and files with least privilege, without overwriting existing files outside policy.
- Write to an isolated staging area; publish results only after the entire archive has been processed and verified.
- Clean up temporary data on failure and log error codes rather than full file contents.

Logical check pattern (pseudocode):

```text
for each entry in archive:
    reject if entry name is absolute, drive-qualified, UNC or device path
    reject if entry contains unsupported separator or invalid component

    relative = parse_and_normalize_archive_path(entry.name)
    reject if relative contains a parent traversal component

    target = extraction_root.resolve(relative).normalize()
    reject unless target is a descendant of extraction_root

    create parent directories under controlled extraction root
    create output file without following unexpected links or overwriting
    stream entry bytes while enforcing per-entry and total extraction limits
```

This pseudocode must be implemented using archive and filesystem APIs capable of mitigating races appropriate for the runtime. Checking `..` by substring or checking names only after string concatenation is insufficient. Account for differing separators and link entries inside archives.

## 9. Filename and Storage Key Design

If a product only needs to store and re-download files, the safer and simpler approach is not to use user filenames as physical paths at all. Generate a random server-managed object ID or storage key; store the original name as bounded metadata and encode it when displayed.

Example model:

```text
User upload
    |
    v
Validate metadata and inspect file content
    |
    v
Generate server-owned object ID
    |
    v
Store bytes under private storage root / object ID
    |
    v
Database maps object ID -> owner, tenant, original display name, media type
    |
    v
Download endpoint authorizes object ID and streams stored object
```

Original names may contain separators, control characters, device names, or misleading content in logs/UI. When displaying them, treat them as untrusted text: limit length, strip control characters per policy, context-encode, and never use them as paths. Storage filenames should be server-generated.

## 10. Common Implementation Mistakes

- Using `replace("../", "")` or simple regexes to filter path traversal.
- Recognizing only `/` while ignoring `\` in Windows environments or in flows forwarded to Windows workers.
- Validating a path on one OS and opening it on another without a shared separator contract.
- Joining roots and raw inputs via string concatenation; failing to parse absolute paths, drive-relative paths, UNC, or device namespaces.
- Using `startsWith` on strings instead of path-aware component comparisons.
- Checking lexical normalization while ignoring symbolic links, junctions, reparse points, and TOCTOU.
- Decoding URLs multiple times or checking before decoding while consuming after decoding.
- Trusting archive entry names, file extensions, or sender-provided MIME headers.
- Saving uploaded files by their original names inside a web root or executable directory.
- Checking one path and then reopening via raw input, creating a discrepancy between the inspected object and the used object.

## 11. Cross-Platform Path Normalization Testing

Tests should run on the exact operating systems and filesystems supported by the application. A test running solely on Linux does not prove paths will be interpreted identically on Windows.

Required test categories:

1. **Separators:** `/`, `\`, repeated separators, trailing separators, leading separators, and names containing separators unsupported by the contract.
2. **Traversal:** `.`/`..` components, multiple parent levels, percent-decoded components, and protocol-specific encoding variants.
3. **Root/volume:** POSIX absolute paths, Windows drive-absolute, drive-relative, rooted paths, UNC, and device namespaces.
4. **Windows names:** reserved device names, colons/alternate data streams, trailing dots/spaces, and case variants.
5. **Unicode:** NFC/NFD, visually confusable characters, control characters, and invalid encodings.
6. **Containment:** directories sharing a root-like prefix without being descendants; path equal to root; valid descendant paths.
7. **Filesystem links:** symbolic links, junctions, reparse points, hard links where supported, and concurrent directory changes.
8. **Archives:** absolute entries, traversal, cross-OS separators, link entries, duplicate entry names, and extraction limit breaches.
9. **Races and permissions:** path mutations between check and open, pre-existing files, exclusive creation, directory permissions, and error cleanup.
10. **Portability:** run the same test suite on every supported OS and compare results against the defined logical path contract.

Tests must verify both accepted and rejected outcomes, as well as the actual path opened. For security bugs, merely checking that a normalize function returns an expected string is insufficient; run filesystem integration tests in a sandbox to verify containment and link behavior.

## 12. Design Checklist

- [ ] Input path type is classified as URL path, logical path, native path, or archive entry.
- [ ] Contract explicitly specifies separators, encoding, Unicode, case sensitivity, and whitespace handling.
- [ ] Only relative paths are accepted unless absolute paths are required; drive-relative, UNC, and device namespaces are rejected.
- [ ] Parsed using appropriate path APIs; `../` is never filtered via substrings or regexes.
- [ ] Decoded once at the protocol layer; checked on the exact representation to be used.
- [ ] Normalized and verified for component-based containment beneath a fixed server-managed root.
- [ ] String prefixes are never used to check descendants.
- [ ] Explicit policies exist for symbolic links, junctions, reparse points, hard links, and TOCTOU.
- [ ] File uploads use server-generated storage keys; original names remain display metadata only.
- [ ] Archive extraction enforces resource limits, containment checks, and clear link/overwrite policies.
- [ ] Resource authorization is verified independently of path validation.
- [ ] Tests cover all supported OS/filesystems, including separators, volumes, Unicode, links, archives, and races.

Safe path normalization requires the application to understand the exact semantics of the operating system where the resource is opened. Define an explicit path contract, parse into components using appropriate APIs, normalize before checking, verify descendants by path structure, and handle symbolic links/TOCTOU according to filesystem capabilities. For file uploads and downloads, server-managed object IDs and storage keys significantly reduce risk compared to letting users control physical paths.
