# Preventing Paths from Escaping the Allowed Storage Directory

Applications often receive filenames or relative paths from requests, configuration, background jobs, or imported data. If user input is concatenated directly onto the storage directory as a string, callers can inject components like `../` to access files outside the region the application is permitted to use. This is a path traversal vulnerability. On Windows, absolute paths, drive-relative paths, UNC paths, and differing separators introduce additional cases that must be checked.

A simple string check such as testing whether a path starts with the root string is insufficient. The string `/srv/app/data-evil` also starts with `/srv/app/data` even though it is not inside that directory. Even when using `Path.normalize()` and `Path.startsWith()`, symbolic links can point outside the root. Another process can also swap a directory or symlink after the check but before opening the file, creating a TOCTOU race window.

A secure design requires multiple layers: accept only relative paths adhering to a clear convention; normalize and compare using `Path`; verify the real path after resolving symlinks; open files with options not to follow symlinks; and, when an adversary can modify directories concurrently, use relative operations on a directory handle such as `SecureDirectoryStream` when supported by the provider. Filesystem permissions and directory structure must also restrict untrusted users from modifying path components.

This lesson explains how to build safe file APIs using Java `Path`/`Files`, distinguish lexical checks from filesystem checks, handle symlinks and TOCTOU, apply the same principles to archive extraction, and test attack scenarios.

## 1. What Is Path Traversal?

Path traversal occurs when caller-controlled data causes an application to access a path outside the directory the caller is permitted to use.

For example, suppose an application intends to read:

~~~text
/var/lib/my-app/documents/report.txt
~~~

But the request sends:

~~~text
../../etc/passwd
~~~

If the application runs:

~~~java
Path file = Path.of("/var/lib/my-app/documents")
        .resolve(userInput);
return Files.readString(file);
~~~

the result can point outside `documents`. The reason is that `resolve()` simply joins path components; it does not enforce an application confinement policy on its own.

Common input sources:

- Filenames in HTTP requests or APIs.
- Command-line arguments or job queue parameters.
- Entry names in ZIP/TAR files or upload packages.
- User-imported metadata.
- Filenames fetched from a database or message broker.
- Configuration modifiable by an account with lower privileges than the process.

Do not assume only HTTP input is untrusted. Any data that can be altered outside the trust boundary requires validation.

## 2. Defining the Storage Root as the Trust Boundary

The storage root is the base directory that a feature is permitted to read from or write to. The root must come from trusted application configuration, never from a request.

Example:

~~~text
/srv/my-app/
  private/
  uploads/
  exports/
  temp/
~~~

An upload feature might only be permitted to write inside `uploads`. It must not choose `/srv/my-app` as its root on its own or accept a root from the request sender.

At initialization:

1. Read the root from controlled configuration.
2. Resolve the root to its real path via `toRealPath()`.
3. Verify the root is a directory.
4. Apply appropriate owner, permissions, and ACLs.
5. Store the verified root inside the storage component; never allow callers to swap the root arbitrarily.

If the configured root is a symlink, decide explicitly whether to permit it. Calling `toRealPath()` resolves symlinks and returns the real path. All subsequent comparisons must use this same canonical root.

## 3. Never Check Containment Using Strings

Do not do:

~~~java
String candidate = rootString + "/" + userInput;
if (candidate.startsWith(rootString)) {
    // assuming candidate is under root
}
~~~

Suppose `rootString` is `/srv/app/data` and `candidate` is `/srv/app/data-backup/secret.txt`. String `startsWith` still returns `true` even though `candidate` is in a sibling directory.

`Path.startsWith(Path)` compares by path components and filesystem provider:

~~~java
Path root = Path.of("/srv/app/data");
Path inside = Path.of("/srv/app/data/reports/a.txt");
Path sibling = Path.of("/srv/app/data-backup/a.txt");

boolean first = inside.startsWith(root);   // true
boolean second = sibling.startsWith(root); // false
~~~

Both `Path` instances must belong to compatible filesystems/providers. Do not convert them to `String` for comparison and manually handle separators, casing, or drive letters.

## 4. Separating Lexical Checks from Filesystem Checks

There are different questions to answer:

| Check | Question | API / Approach |
|---|---|---|
| Lexical containment | After normalizing `.` and `..` components, is the path under the root? | `Path.normalize()`, `Path.startsWith()` |
| Filesystem containment | After resolving symlinks and actual entries, is the target under the root? | `Path.toRealPath()`, `readAttributes()` |
| Race-resistant access | Is the file still inside the checked directory at the exact moment of open? | `SecureDirectoryStream` or equivalent OS/provider mechanism |

`normalize()` only processes path syntax. It does not touch the filesystem and does not know where symlinks point.

`toRealPath()` accesses the filesystem, resolves symbolic links by default, and returns the real path. It requires the target to exist. For a new file that has not yet been created, you cannot call `toRealPath()` directly on the target; you typically must resolve and verify the parent directory first.

No single path check replaces all three layers.

## 5. Rejecting Absolute Paths and Other Roots

If an API only allows callers to select files inside the root, input should be a relative path. Reject:

- Absolute paths such as `/etc/hosts`.
- Windows drive paths such as `C:\Windows\win.ini`.
- UNC paths such as `\\server\share\secret`.
- Drive-relative paths such as `C:temp\file.txt`.
- Paths with a root component different from the storage root.

In Java, check both `isAbsolute()` and `getRoot() != null`. On Windows, drive-relative paths may not be considered absolute yet still contain root/drive information.

Do not automatically strip the drive or root component and continue. Reject inputs that violate the contract.

## 6. Checking Paths Component by Component

An API may accept a multi-component relative path, but needs clear rules:

- Disallow `.` and `..` components.
- Disallow empty components.
- Disallow rooted or absolute paths.
- Disallow embedded separators within a component if the API only expects a single filename.
- Enforce limits on length and component count.
- Enforce an allowlist on file types or extensions if business logic requires.

The example below applies a strict portable policy: rejecting colons and backslashes in component names. Colons can create alternate data streams on Windows; backslashes are separators on Windows yet can be ordinary characters on Unix. If a system requires different names, specify rules per provider and test on the target filesystem.

If a caller only needs a filename, prefer accepting a single basename rather than a relative path. Reducing input expressiveness reduces the attack surface.

Do not "sanitize" by stripping `../` sequences and continuing. Replacement can produce a name different from what the caller intended, cause collisions, or miss alternative encodings. Validating and rejecting invalid input is much clearer.

## 7. Lexical Containment Check Example

The following function takes a configured root and a relative path string. It rejects absolute/rooted paths and `.` or `..` components, then normalizes and checks containment using `Path.startsWith()`.

~~~java
import java.io.IOException;
import java.nio.file.InvalidPathException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static Path resolveLexicallyUnderRoot(Path configuredRoot, String input)
        throws IOException {
    if (input == null || input.isBlank()) {
        throw new IllegalArgumentException("Path is required");
    }

    Path root = configuredRoot.toRealPath();
    BasicFileAttributes rootAttributes = Files.readAttributes(
            root, BasicFileAttributes.class, java.nio.file.LinkOption.NOFOLLOW_LINKS);
    if (!rootAttributes.isDirectory()) {
        throw new IOException("Storage root is not a directory");
    }

    final Path relative;
    try {
        relative = root.getFileSystem().getPath(input);
    } catch (InvalidPathException invalid) {
        throw new IllegalArgumentException("Invalid path syntax", invalid);
    }

    if (relative.isAbsolute() || relative.getRoot() != null) {
        throw new SecurityException("Absolute or rooted paths are forbidden");
    }

    if (relative.getNameCount() == 0) {
        throw new IllegalArgumentException("Empty relative path");
    }

    for (Path component : relative) {
        String name = component.toString();
        if (name.isEmpty() || name.equals(".") || name.equals("..")
                || name.indexOf(':') >= 0 || name.indexOf('\\') >= 0) {
            throw new SecurityException("Forbidden path component");
        }
    }

    Path candidate = root.resolve(relative).normalize();
    if (!candidate.startsWith(root) || candidate.equals(root)) {
        throw new SecurityException("Path escapes the storage root");
    }

    return candidate;
}
~~~

This is only a lexical check. It does not prove the parent or target is not a symlink leading outside the root. The function also assumes `input` is interpreted by `root`'s filesystem provider. If receiving paths from archives or cross-platform formats, normalize separator conventions explicitly before constructing a `Path`.

## 8. Why normalize() Does Not Block Symlinks

Suppose:

~~~text
/srv/app/uploads/
  public/
  outside -> /etc
~~~

The input is `outside/passwd`. After `normalize()`, `candidate` is still `/srv/app/uploads/outside/passwd` and `startsWith(root)` returns `true`. Yet when the filesystem resolves the symlink `outside`, the real target is `/etc/passwd`.

Therefore, lexical containment only blocks traversal via `..` components; it does not block symlink escapes.

A symlink could be created beforehand by another user, or swapped in after the application performs its check. You need to verify the real path and choose a race-resistant open mechanism.

## 9. Checking Real Paths When Reading Existing Files

For existing files, you can resolve the candidate via `toRealPath()` and compare against the real root:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static Path resolveExistingRegularFile(Path configuredRoot, String input)
        throws IOException {
    Path root = configuredRoot.toRealPath();
    Path candidate = resolveLexicallyUnderRoot(root, input);
    Path realTarget = candidate.toRealPath();

    if (!realTarget.startsWith(root)) {
        throw new SecurityException("Resolved target is outside storage root");
    }

    BasicFileAttributes attrs = Files.readAttributes(
            realTarget, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
    if (!attrs.isRegularFile()) {
        throw new IOException("Target is not a regular file");
    }

    return realTarget;
}
~~~

This function permits symlinks if the final target still lies inside the root. If policy forbids all symlinks, check each component with `NOFOLLOW_LINKS` and reject any symbolic link entry.

Note: calling `resolveLexicallyUnderRoot(root, input)` in the example still invokes `toRealPath()` on `root` again. In production code, you can factor out a helper accepting an already canonicalized root to avoid redundant work, while preserving the invariant that the root is a real, verified path.

`toRealPath()` can throw `NoSuchFileException`, `AccessDeniedException`, or other `IOException`s. Do not turn every error into "file not found." Permission errors and filesystem errors must be reported distinctly.

## 10. Checking the Parent When Creating a New File

A new file does not yet exist, so `toRealPath()` cannot be called on the target. Instead:

1. Check lexical containment.
2. Get the parent directory.
3. Call `parent.toRealPath()` to resolve symlinks in parent components.
4. Verify the real parent still lies under the real root.
5. Create the file with `CREATE_NEW` and `NOFOLLOW_LINKS` if creating a new entry.

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveNewFileParent(Path configuredRoot, String input)
        throws IOException {
    Path root = configuredRoot.toRealPath();
    Path candidate = resolveLexicallyUnderRoot(root, input);
    Path parent = candidate.getParent();

    if (parent == null) {
        throw new SecurityException("Target has no parent directory");
    }

    Path realParent = parent.toRealPath();
    if (!realParent.startsWith(root)) {
        throw new SecurityException("Parent directory escapes storage root");
    }

    Path fileName = candidate.getFileName();
    if (fileName == null) {
        throw new SecurityException("Target file name is missing");
    }

    return realParent.resolve(fileName);
}
~~~

This example illustrates validation and returning a target for creating a new file. There is no need to call `exists()` beforehand; the final create operation must use `CREATE_NEW` so the filesystem checks the "does not exist" condition atomically as part of opening.

This example also does not prevent the parent directory from being replaced with a symlink between `toRealPath()` and creation. That is TOCTOU; the next sections cover how to mitigate this risk.

## 11. Using CREATE_NEW and NOFOLLOW_LINKS

When creating a new file, use `CREATE_NEW` rather than checking `exists()` and then opening with `CREATE` or `TRUNCATE_EXISTING`:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.LinkOption;
import java.nio.file.OpenOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.HashSet;
import java.util.Set;

static void createNewFile(Path checkedTarget, byte[] content)
        throws IOException {
    Set<OpenOption> options = new HashSet<>();
    options.add(StandardOpenOption.CREATE_NEW);
    options.add(StandardOpenOption.WRITE);
    options.add(LinkOption.NOFOLLOW_LINKS);

    try (SeekableByteChannel channel =
                 java.nio.file.Files.newByteChannel(checkedTarget, options)) {
        ByteBuffer buffer = ByteBuffer.wrap(content);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }
}
~~~

`CREATE_NEW` requires creating a new entry and fails if the target already exists. `NOFOLLOW_LINKS` requests not following a symbolic link at the final entry. This avoids accidentally opening a pre-existing final symlink.

However, these options do not lock parent components. If an adversary can swap a parent directory, the absolute path `checkedTarget` can still resolve through the new parent. Keep directory write permissions inside the trust boundary or use relative operations on a directory handle.

For existing files, do not open with `TRUNCATE_EXISTING` before verifying the target and policy. If safe replacement is needed, write a temp file in a controlled directory, verify it, and publish via an appropriate rename/move operation.

## 12. Symbolic Links and Storage Policies

There are two common policies:

| Policy | Behavior | Suitable When |
|---|---|---|
| Forbid all symlinks in storage tree | Reject symlinks at any component | Application-managed directories requiring strict confinement |
| Allow symlinks if target remains under root | Resolve real path then check containment | Managed aliases or administered link layouts are required |

Forbidding symlinks is simpler to audit. If permitted, you must handle link chains, broken links, link loops, and races. Do not check only the final symlink; a parent component can also be a symlink.

To inspect an entry without following links:

~~~java
BasicFileAttributes attrs = Files.readAttributes(
        path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);

if (attrs.isSymbolicLink()) {
    throw new SecurityException("Symbolic links are not allowed");
}
~~~

Reading attributes without following links identifies the final entry. For nested paths, iterate through each component starting from the root without following symlinks at any step; checking only the leaf will not detect a symlink in a parent.

## 13. TOCTOU: The Race Window Between Check and Use

TOCTOU stands for time-of-check to time-of-use. The application checks a path at time `T1`, but the filesystem entry changes before it is opened at `T2`.

~~~text
Thread A                         Thread B
--------                         --------
check parent is directory
                                 rename parent
                                 create symlink to /etc
open root/parent/secret.txt
                                 
=> open may follow the new symlink
~~~

Even this sequence has a race:

1. `candidate.normalize()`.
2. `candidate.toRealPath()`.
3. Verify `startsWith(root)`.
4. `Files.newByteChannel(candidate)`.

At step 4, `candidate` may be re-resolved from scratch and encounter a different entry. Java does not guarantee these four operations form an atomic filesystem transaction.

Mitigate TOCTOU by:

- Ensuring only the trusted service account has permission to create, delete, or rename entries in the storage root and all parents.
- Never allowing untrusted users to write to directories the process traverses during path resolution.
- Opening the directory first and performing relative operations via a directory handle.
- Using `SecureDirectoryStream` when supported by the provider.
- Using dedicated staging directories with restricted permissions for uploads/imports.
- Avoiding operating on a path by checking a name and later reconstructing a new path from raw input.

## 14. SecureDirectoryStream

`SecureDirectoryStream` is a NIO API enabling operations relative to an already-open directory stream. When supported by the provider, operations such as opening files, opening subdirectories, deleting, or moving can be executed relative to the directory handle, reducing the chance of a path component being swapped between check and use.

This API is not supported by all filesystem providers. Check with `instanceof SecureDirectoryStream`; if unsupported, do not pretend calling `toRealPath()` eliminated the race. Under a threat model with an adversary writing concurrently, fail closed or use an alternative deployment design already protected by filesystem permissions.

Example creating a new single-name file directly inside an already-open directory:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.OpenOption;
import java.nio.file.Path;
import java.nio.file.SecureDirectoryStream;
import java.nio.file.StandardOpenOption;
import java.util.HashSet;
import java.util.Set;

static void createChildSecurely(Path trustedDirectory, String fileName,
                                byte[] content) throws IOException {
    if (fileName == null || fileName.isBlank()) {
        throw new IllegalArgumentException("File name is required");
    }
    Path directory = trustedDirectory.toRealPath();
    Path name = directory.getFileSystem().getPath(fileName);

    if (name.isAbsolute() || name.getRoot() != null
            || name.getNameCount() != 1
            || fileName.equals(".") || fileName.equals("..")
            || fileName.indexOf(':') >= 0 || fileName.indexOf('\\') >= 0) {
        throw new SecurityException("A single safe file name is required");
    }

    try (DirectoryStream<Path> stream = Files.newDirectoryStream(directory)) {
        if (!(stream instanceof SecureDirectoryStream<?>)) {
            throw new IOException("SecureDirectoryStream is not supported");
        }

        @SuppressWarnings("unchecked")
        SecureDirectoryStream<Path> secure =
                (SecureDirectoryStream<Path>) stream;

        Set<OpenOption> options = new HashSet<>();
        options.add(StandardOpenOption.CREATE_NEW);
        options.add(StandardOpenOption.WRITE);
        options.add(LinkOption.NOFOLLOW_LINKS);

        try (SeekableByteChannel channel =
                     secure.newByteChannel(name, options)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
        }
    }
}
~~~

This example accepts only a single `fileName` component and creates a new file directly inside the open directory. It does not accept nested paths. For multi-level paths, open each subdirectory with `newDirectoryStream(component, NOFOLLOW_LINKS)`, keep the directory streams open, and open the final file relative to its parent's stream. Every component must be a single name; never pass `..` or an absolute path.

The root directory stream itself must also be opened from a trusted root. If an adversary can replace the storage root itself before opening the root stream, the root must be protected by OS permissions and deployment procedures. `SecureDirectoryStream` does not replace permission administration.

This illustrative function opens a directory stream per call and assumes `trustedDirectory`'s entry and its parents cannot be altered by an adversary while opening the stream. Under a strict threat model, open the root stream during trusted initialization, retain that handle inside the service, and perform all traversal relative to the open handle.

## 15. When SecureDirectoryStream Is Unavailable

Not every provider returns a `SecureDirectoryStream`. When unavailable, options depend on the threat model:

- If defending only against request input traversal and attackers cannot write to directories, lexical + real-path checks, `CREATE_NEW`/`NOFOLLOW_LINKS`, and strict permissions may suffice.
- If an attacker can concurrently alter directories/symlinks, portable path checks are not enough to eliminate TOCTOU.
- Sensitive operations can be delegated to a service/native helper using OS directory-relative APIs.
- The storage root can be designed so only the service account has write access, with incoming uploads placed in a separate staging area.
- If required guarantees cannot be met, reject the operation instead of silently downgrading protection.

Document the target provider, OS, and filesystem in deployment documentation. Symlink, rename, file locking, and secure directory handle semantics are not identical across all platforms.

## 16. Safely Creating Subdirectories

`Files.createDirectories()` creates missing parents, but it is not a race-resistant confinement operation. If callers are allowed to specify multiple directory levels, each component must be verified and creation must occur inside an open directory handle or inside a directory tree modifiable only by the service account.

Never allow users to create arbitrary directory names in a location later accessed by a privileged service. In multi-tenant setups, isolate roots per tenant and derive the tenant directory from an authenticated internal ID rather than accepting a root path from the request.

For an existing directory:

1. Read attributes with `NOFOLLOW_LINKS`.
2. Reject symbolic links if forbidden by policy.
3. Verify the entry is a directory.
4. Resolve the real path and verify it lies inside the root.
5. Maintain control over directory permissions during the operation.

If the directory does not exist, create it level by level per protocol, verifying entry type after each step. In environments with concurrent adversarial writers, use `SecureDirectoryStream` to descend level by level without re-resolving paths from the root.

## 17. Filenames and Allowlist Rules

If business requirements only need a narrow set of file types, allowlists reduce attack surface. For example:

- Allow only IDs made of ASCII letters, digits, and hyphens.
- Derive extensions from verified content types.
- Never use the original uploaded filename as the storage key.
- Enforce limits on name length and component count.
- Reject empty names, `.`, and `..`.

A storage key can be generated from a UUID or internal ID:

~~~java
String storageName = authenticatedObjectId + ".blob";
~~~

Do not concatenate user-supplied names directly into paths. If the original name must be preserved for display, store it as escaped/validated metadata and use a separate storage key to access the file.

On Windows, account for reserved device names, colons creating alternate data streams, trailing dots/spaces, and invalid characters. If the same data moves between Windows and Unix, define a portable rule and reject ambiguous names.

## 18. URL Decoding and Double Decoding

Path inputs sometimes pass through URL encoding. `%2e%2e` can become `..` after decoding. If multiple middleware layers decode multiple times, an input can pass validation at the first layer and turn into a traversal sequence at a later layer.

Rules:

- Identify exactly which layer performs URL decoding.
- Decode strictly once per protocol specification.
- Validate the final value that the filesystem provider will receive.
- Never decode again after validation.
- Never manually replace separators or percent sequences with other strings.

If the storage API accepts a logical object ID instead of a path, callers do not need to pass separators or directory components at all. This is usually a simpler and safer design.

## 19. ZIP Slip During Archive Extraction

ZIP Slip is a form of path traversal in which archive entry names escape the extraction directory.

An archive might contain:

~~~text
docs/readme.txt
../../startup.sh
/etc/cron.d/task
..\..\outside.txt
~~~

Do not do:

~~~java
Path target = destination.resolve(entry.getName());
Files.copy(zipInputStream, target);
~~~

Safe procedure for each entry:

1. Read the entry name and check the archive's separator convention.
2. Reject absolute/rooted paths.
3. Reject `.` and `..` components.
4. Resolve under the extraction root and normalize.
5. Check `Path.startsWith(root)`.
6. Handle directories and files separately.
7. Create files with `CREATE_NEW` and `NOFOLLOW_LINKS` inside a protected staging tree.
8. Limit entry count, total expanded bytes, per-entry size, and directory depth.
9. Reject duplicates/collisions after normalization for the target filesystem.
10. Publish results only after validating the entire archive.

Example entry name check:

~~~java
static Path resolveArchiveEntry(Path extractionRoot, String entryName)
        throws IOException {
    if (entryName == null || entryName.isBlank()
            || entryName.indexOf('\\') >= 0) {
        throw new SecurityException("Invalid archive entry name");
    }

    Path root = extractionRoot.toRealPath();
    Path relative = root.getFileSystem().getPath(entryName);
    if (relative.isAbsolute() || relative.getRoot() != null) {
        throw new SecurityException("Absolute archive entry is forbidden");
    }

    for (Path component : relative) {
        String part = component.toString();
        if (part.isEmpty() || part.equals(".") || part.equals("..")
                || part.indexOf(':') >= 0) {
            throw new SecurityException("Unsafe archive path component");
        }
    }

    Path target = root.resolve(relative).normalize();
    if (!target.startsWith(root) || target.equals(root)) {
        throw new SecurityException("Archive entry escapes extraction root");
    }
    return target;
}
~~~

This example treats backslashes as invalid because ZIP entries use `/` as a portable separator convention. After this step, symlinks and TOCTOU must still be handled when creating files; lexical checks are insufficient if the staging directory can be modified by others.

Do not extract archives directly into an active serving directory. Use a dedicated staging directory, enforce resource limits, verify the results, and publish by generation or atomic replacement.

## 20. Symlink Entries Inside Archives

Some archive formats or extended libraries can represent symbolic links. If an extractor creates a symlink and then continues writing subsequent entries, later entries can traverse through that symlink to escape the root.

Safe policy:

- Reject symlink entries unless there is an explicit business requirement.
- Never create hard links or device entries from untrusted archives.
- Never follow symlinks when opening directories/files in staging.
- If symlinks must be supported, allow only relative targets staying inside the root and create them after all regular files are verified; still test for races and link chains.
- Never use archive metadata to grant arbitrary execute bits or special permissions.

The standard `ZipEntry` API does not expose full Unix metadata for every entry type; if using another library, study its semantics carefully. Never infer that an entry is a regular file merely from its name or size.

## 21. Hard Links, Mount Points, and Limits of Containment

Path containment does not guarantee all bytes reside on the same physical device or share no inodes with external paths.

- **Hard links:** an entry inside the root can reference the same file object as another entry elsewhere. If an attacker can create hard links, writing a file can alter content accessed via another name.
- **Mount points / bind mounts:** a subdirectory inside the root may be a different filesystem or a mount of another directory tree.
- **Case sensitivity:** two names differing only in letter case may collide on a case-insensitive filesystem.
- **Unicode normalization:** two visually identical names may have different code-point sequences or be normalized differently by the provider.

If policy requires not crossing mount points, `Path.startsWith()` is insufficient. Control mount namespaces/volumes at the operational layer or compare `FileStore`s per policy, while understanding that `FileStore` checks do not eliminate all races or bind mounts. If policy forbids hard links, control who can create links and restrict directory permissions; portable Java offers no single check guaranteeing safety against every hard link scenario.

## 22. Permissions and Ownership

Confinement must be reinforced at the filesystem level:

- The storage root belongs to the service account.
- Untrusted users have no permission to rename or delete parent directories.
- Temporary and staging files do not reside in publicly writable directories.
- Read/write permissions are least-privilege per function.
- Storage processes do not run as administrator/root unless necessary.
- Separate directories for uploads, verified data, exports, and secrets.
- Use ACLs appropriate to the operating system.

If an attacker holds administrative privileges or the same account as the process, they can modify files, directories, or configurations. When the threat model includes such adversaries, stronger trust boundaries are required, such as separate processes/services, separate accounts, container/volume isolation, or a storage service.

## 23. Never Let Filenames Decide Access Permissions

A valid path inside the root can still point to data the caller is not permitted to read. Path confinement only answers "which region is the file in," not "does the caller have permission for this object."

The sequence should be:

1. Authenticate the caller's identity.
2. Check authorization against the logical object ID and tenant.
3. Retrieve the storage key from trusted metadata.
4. Resolve the key under the configured root.
5. Open the file according to safe policy.
6. Record an audit event for sensitive operations.

Never let callers select a tenant directory by path and treat being under the shared root as sufficient authorization.

## 24. Safely Storing Uploaded Files

An upload flow is generally safer when display names are separated from storage names:

~~~text
HTTP upload
    |
    v
authenticate + authorize
    |
    v
generate opaque storage ID
    |
    v
write to private staging directory with CREATE_NEW
    |
    v
validate size, type, checksum and content
    |
    v
publish under trusted storage key
    |
    v
store metadata: owner, tenant, display name, storage ID
~~~

Do not use the browser-supplied filename to determine storage location. Nor does a MIME type prove actual content; validate content against format specifications and parser limits.

If an upload is interrupted, incomplete staging files must not be considered published objects. Use upload state or a manifest to expose files only after writing and verification complete.

## 25. Deletion and Rename Also Require Confinement

Path traversal does not affect only reads and writes. An escaping path can delete or rename critical files.

For delete:

- Resolve under the root and verify the real path.
- Reject symlinks if forbidden by policy.
- Never recursively delete an unverified path.
- Use directory-relative deletion when `SecureDirectoryStream` is available.
- Never follow symlinks when walking trees for cleanup.

For rename/move:

- Verify both source and destination.
- Ensure both reside under permitted roots.
- Use the same filesystem if atomic move is required.
- Prevent the destination parent from being swapped during publication.
- Check for collisions and symlinks at the destination.

A move operation can cross boundaries if only the source is checked while the destination is left unchecked.

## 26. Logging and Error Responses

Log:

- Logical object ID and tenant ID.
- Root/storage namespace used.
- Validation outcome: absolute path, traversal component, symlink, unsupported provider.
- Filesystem exception type.
- Operation: read, create, replace, delete, or extract.
- Correlation/request ID.

Do not expose sensitive system paths or full stack traces to external callers. API responses can be generic access denied or invalid object path messages; internal logs retain the underlying reason for investigation.

Do not log raw secrets or file contents. Avoid logging untrusted input verbatim if log viewers interpret control characters; encode or escape before logging.

## 27. Testing Path Traversal

Create tests for these cases:

| Input / Scenario | Expected Outcome |
|---|---|
| `reports/a.txt` | Allowed if parent and file are valid |
| `../secret.txt` | Rejected |
| `a/../../secret.txt` | Rejected |
| `/etc/passwd` | Rejected as absolute path |
| `C:\Windows\win.ini` | Rejected on Windows |
| `C:temp\file.txt` | Rejected as drive-relative path |
| `\\server\share\file` | Rejected as UNC/rooted path |
| `.` or empty path | Rejected |
| Sibling root with matching string prefix | `Path.startsWith` must return `false` |
| Parent is a symlink pointing outside | Rejected |
| Final component is a symlink pointing outside | Rejected |
| Symlink pointing elsewhere inside root | Allowed or rejected per policy |
| Broken symlink | Handled explicitly, not treated as a regular file |
| Inaccessible parent | Reports permission error, does not create elsewhere |
| Entry swapped after real-path check | Secure operation or permission policy prevents race |
| Target already exists with `CREATE_NEW` | `FileAlreadyExistsException` |
| Archive entry contains `../` or absolute path | Rejected before writing |
| Archive contains backslash path | Rejected per portable convention |
| Two entries collide after normalization/case folding | Rejected as collision |
| Archive exceeds byte/entry limit | Stops extraction and deletes staging per policy |

Symlink and race tests must run on filesystems/providers that support them. Do not rely solely on mocked `Path` objects, as the goal is verifying actual filesystem behavior.

## 28. Testing TOCTOU

A test can run two threads:

1. Thread A resolves and checks the parent directory.
2. Thread B renames the parent and creates a symlink of the same name pointing outside the root.
3. Thread A performs the open.
4. Verify the operation neither reads nor writes the external file.

With `SecureDirectoryStream`, open the root stream first and perform relative operations through the stream. With unsupported fallbacks, tests must reflect the real permission model and confirm adversaries cannot modify parents. If that cannot be demonstrated, do not advertise the implementation as race-resistant.

Never run race tests against production data directories. Use a dedicated temporary directory and clean up after the test finishes.

## 29. Implementation Checklist

- Storage root comes from trusted configuration and is canonicalized.
- APIs prefer logical IDs or basenames over arbitrary paths.
- Inputs are strictly relative paths per contract.
- Reject absolute, rooted, drive-relative, and UNC paths.
- Check each component; do not strip `../` to "sanitize."
- Use `Path.normalize()` and `Path.startsWith()`, never `String.startsWith()`.
- Resolve real paths to detect symlink escapes.
- Define an explicit symlink policy for all components.
- For new files, verify the parent and use `CREATE_NEW`/`NOFOLLOW_LINKS`.
- Never treat `exists()` followed by open as an atomic operation.
- Analyze TOCTOU and protect permissions on parent directories.
- Use `SecureDirectoryStream` when supported by the provider and required by the threat model.
- Fail closed if race resistance is required but unsupported by the provider.
- Enforce permissions/ownership and separate staging from published storage.
- Handle archive entries, duplicates, and resource limits.
- Verify both source and destination on move/delete.
- Keep path confinement separate from tenant/object authorization.
- Include integration tests with symlinks, races, and target filesystems.

Preventing paths from escaping the storage directory requires more than a single `normalize` call. Path component checks block lexical traversal; real-path checks detect symlink escapes; `SecureDirectoryStream` or directory-relative APIs reduce TOCTOU; and permissions and ownership keep the root from being altered unexpectedly. Restrict inputs to logical IDs or the minimal relative path possible, authorize object permissions before opening files, and use non-overwriting creation operations. For archives, uploads, deletes, and renames, apply the same containment principles across all data paths. When a provider cannot guarantee race-resistant operations under the threat model, restrict directory write permissions or reject sensitive operations rather than relying on stale path checks.
