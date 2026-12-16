# Controlling Symbolic Links and Unintended Path Changes

When an application stores data inside a base directory, developers often build paths by combining a storage root with a filename supplied by a request. This approach can accidentally open a file outside the storage region if the input contains an absolute path, `..` components, OS-specific separators, or a pre-existing symbolic link. Worse, a path can be valid at the time of check yet modified by another process before the application opens the file. This is a time-of-check to time-of-use (TOCTOU) vulnerability.

In Java, `Path.normalize()`, `Path.startsWith()`, `Files.isSymbolicLink()`, `LinkOption.NOFOLLOW_LINKS`, and `Path.toRealPath()` are useful tools, yet each addresses only part of the problem. Lexical normalization does not prove a file lies within a trusted boundary; checking symlinks before opening does not eliminate races; and `NOFOLLOW_LINKS` on the final file does not automatically protect parent directories. You must combine input validation, directory access permissions, relative operations on directory handles when supported by the provider, and testing on the target deployment OS.

## Protection Goals

Suppose the application is only allowed to read and write inside:

~~~text
/srv/app-data/
  customers/
  logs/
  uploads/
~~~

A request asks to read `customers/123.bin`. The application must ensure:

- The input path does not escape the storage root.
- No intermediate directory component redirects the operation outside the root.
- The final file does not follow an unintended symlink.
- The opened object is the validated object, not swapped between check and use.
- Creating, renaming, and deleting files do not inadvertently affect another target.
- Cleanup, backup, scrub, and recovery operations follow the same rules.

Protection scope must cover every path derived from requests, manifests, catalogs, tenant names, record IDs, archive entries, or legacy metadata. A safe API cannot rely on the assumption that only upload endpoints receive untrusted input.

## Symbolic Links and Path Traversal

A symbolic link is a filesystem entry pointing to another path. When an application opens a symlink using default behavior, the operating system may follow the link and access the target file. The link might point outside the storage root or to another file inside the root belonging to a different object than intended.

Path traversal occurs when input contains path components that cause the result to escape the root directory, typically `..` or an absolute path. For example:

~~~text
root = /srv/app-data
input = ../../etc/passwd
resolved = /etc/passwd
~~~

It is not just `../`. Forms to watch for include:

- Absolute paths like `/etc/passwd` or `C:\Windows\win.ini`.
- Windows UNC paths like `\\server\share\file`.
- Separators `/` and `\` depending on provider.
- `.` and `..` components, and multiple consecutive separators.
- Device names, drive prefixes, and alternate data streams on Windows.
- Unicode normalization differences or characters resembling separators.
- Filenames with trailing dots/spaces, which some Windows filesystems handle differently.
- Symbolic links, junctions, mount points, or reparse points in a parent component.

Do not attempt ad-hoc filtering by deleting `../` substrings or replacing slashes. String filtering easily misses alternative representations and can turn malicious input into an unexpected valid name. Parse using the target provider's `Path`, enforce domain allowlists, and check each condition explicitly.

## Distinguishing Path Normalization from Filesystem Verification

The following operations are not equivalent:

| API / Approach | What It Guarantees | What It Does Not Guarantee |
|---|---|---|
| `Path.normalize()` | Removes `.` and lexically collapses `name/..` pairs | Does not access the filesystem; does not detect symlinks |
| `Path.startsWith(root)` | Compares `Path` structure per provider | Does not prove the actual path avoids links |
| `Files.isSymbolicLink(path)` | Checks whether the final entry is a symlink | Does not check all parents and does not prevent races |
| `Files.readAttributes(..., NOFOLLOW_LINKS)` | Reads attributes of the final entry without following links | Does not lock the entry against subsequent replacement |
| `Path.toRealPath()` | Returns the resolved real path, following links by default | Does not pin the object after the method returns |
| `FileChannel.open(..., NOFOLLOW_LINKS)` | Can reject a symlink at the final file if supported by provider | Does not automatically protect all parent components |
| `SecureDirectoryStream` | Provides operations relative to a directory handle with no-follow option | Not available on all providers; still requires proper permissions and protocol |

`Path.normalize()` is helpful for removing lexical artifacts, yet it must not be used as the sole security mechanism. A path like `root/link/record.bin` can still lie outside the real root if `link` points externally.

`Path.toRealPath()` reveals where a path currently points. However, if the application calls `toRealPath()`, checks `startsWith(root)`, and later reopens by pathname, a process with directory write permissions can swap the symlink between the two operations. The check result is no longer bound to the opened object.

## Validating Input Before Resolving

If the application only needs a direct child filename, accept an allowlisted filename rather than an arbitrary path. For instance, a customer ID can be mapped to an application-generated filename:

~~~java
static String customerFileName(String customerId) {
    if (customerId == null
            || !customerId.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Invalid customer ID");
    }
    return "customer-" + customerId + ".dat";
}
~~~

This prevents the caller from choosing directories or extensions. If hierarchical directories are needed, construct components from validated IDs and maintain consistent naming rules.

When a relative path genuinely must be accepted, reject absolute paths, other roots, `..` components, and forms outside the application format. Check via `Path`, not merely strings:

~~~java
static Path resolveLexically(Path storageRoot, String supplied)
        throws IOException {
    Path root = storageRoot.toRealPath();
    if (supplied == null || supplied.isBlank()) {
        throw new IOException("Empty path");
    }
    Path input = Path.of(supplied);

    if (input.isAbsolute() || input.getRoot() != null) {
        throw new IOException("Absolute paths are not accepted");
    }

    for (Path component : input) {
        if (component.toString().equals(".")
                || component.toString().equals("..")) {
            throw new IOException(". or .. components are not accepted");
        }
    }

    Path normalized = input.normalize();
    if (normalized.toString().isEmpty()
            || normalized.getNameCount() == 0
            || normalized.startsWith("..")) {
        throw new IOException("Path escapes storage root");
    }

    Path candidate = root.resolve(normalized).normalize();
    if (!candidate.startsWith(root)) {
        throw new IOException("Path lies outside storage root");
    }
    return candidate;
}
~~~

This function verifies only the lexical relationship between `Path` objects. It does not check symbolic links in the filesystem and does not protect against TOCTOU. Use it solely as an input validation step; never treat the returned `candidate` as sufficient proof to open a file in a directory an attacker can modify.

## Checking Symbolic Links at Final Files and Parent Directories

A common mistake is calling only `Files.isSymbolicLink(target)`. That checks the final entry. If a parent directory is a link, such as:

~~~text
storage/
  customers -> /outside/private
~~~

then `customers/123.bin` can access an external file even though `123.bin` itself is not a symlink.

If performing pathname-based checks, inspect every component from root to leaf with `NOFOLLOW_LINKS` and reject symlinks at any component. You can use `readAttributes` with `LinkOption.NOFOLLOW_LINKS` to inspect each entry's attributes.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void rejectSymlinkComponents(Path trustedRoot, Path relative)
        throws IOException {
    if (relative.isAbsolute() || relative.toString().isEmpty()) {
        throw new IOException("Invalid relative path");
    }

    Path root = trustedRoot.toRealPath();
    Path current = root;
    for (Path component : relative) {
        if (component.toString().equals(".")
                || component.toString().equals("..")) {
            throw new IOException("Forbidden path component");
        }
        current = current.resolve(component);
        try {
            BasicFileAttributes attrs = Files.readAttributes(
                current,
                BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);
            if (attrs.isSymbolicLink()) {
                throw new IOException(
                    "Symbolic link detected: " + current);
            }
        } catch (NoSuchFileException missing) {
            // Component does not yet exist; creation steps must use a safe protocol.
        }
    }
}
~~~

This is a pathname-based diagnostic check, not a race barrier. An entry can be replaced after checking one component and before opening the next. If the application does not control write permissions on the directory, handle-based mechanisms or tighter access controls are needed.

## TOCTOU: Check-Then-Open Can Still Fail

A typical race:

~~~text
Application                       Other Process
-----------                       -------------
checks data/item.bin
sees regular file
                                  deletes item.bin
                                  creates symlink item.bin -> /secret
opens data/item.bin
reads contents of /secret
~~~

The gap between check and use is TOCTOU. Re-checking multiple times or adding sleeps does not solve the problem; it only alters the race probability.

Mitigations:

- Do not grant untrusted users/processes write permission on the storage root or parent directories.
- Open the root directory once and operate relative to the directory handle when supported by the provider.
- Use `NOFOLLOW_LINKS` on the final entry when opening.
- Use `CREATE_NEW` to create new files, avoiding following an existing file.
- Keep the file handle open throughout the entire operation instead of checking a pathname and reopening.
- For mutable files, enforce a lock/fencing protocol across all processes.
- Verify file identity when replacement detection is needed, without treating `fileKey` as a substitute for a directory handle.

Filesystem permissions are the most important defense layer: if an attacker can modify parent directories, any pathname check can be raced. The storage root and parents should belong to a trusted service account or administrator; untrusted processes should only send requests through APIs.

## SecureDirectoryStream: Relative Operations with Directory Handles

Java NIO includes `SecureDirectoryStream` on certain providers. It allows opening files, opening subdirectories, moving, or deleting relative to an already-open directory stream. Combined with `NOFOLLOW_LINKS`, applications can reduce reliance on re-resolving full absolute pathnames at every step.

A key benefit is that the directory handle represents the opened directory object itself. Even if the directory is renamed on the filesystem after opening the handle, relative operations remain bound to the opened directory object rather than re-traversing from the root path.

Not all providers support `SecureDirectoryStream`. If the provider lacks support and the threat model includes an adversary concurrently altering parent directories, fail closed or use a verified native/platform-specific mechanism. Never silently fall back to check-then-open while claiming TOCTOU resistance.

### Java Example: Opening a Child File Without Following Symlinks

~~~java
import java.io.ByteArrayOutputStream;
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
import java.util.Set;

final class SecureFileReader {
    private SecureFileReader() {}

    static byte[] readChild(
            Path trustedRoot,
            String fileName,
            int maxBytes) throws IOException {

        if (maxBytes < 0) {
            throw new IllegalArgumentException("maxBytes must be >= 0");
        }

        if (fileName == null
                || !fileName.matches("obj-[A-Za-z0-9_-]{1,64}\\.dat")) {
            throw new IOException("Filename not in allowlist");
        }
        Path relative = Path.of(fileName);
        if (relative.isAbsolute()
                || relative.getRoot() != null
                || relative.getNameCount() != 1
                || relative.normalize().getNameCount() != 1
                || relative.getFileName().toString().equals(".")
                || relative.getFileName().toString().equals("..")) {
            throw new IOException("Only a single child filename is accepted");
        }

        // Root and all of its parents must be managed by a trusted service/admin.
        Path root = trustedRoot.toRealPath();
        try (DirectoryStream<Path> stream =
                Files.newDirectoryStream(root)) {
            if (!(stream instanceof SecureDirectoryStream<?>)) {
                throw new IOException(
                    "FileSystem provider does not support SecureDirectoryStream");
            }

            @SuppressWarnings("unchecked")
            SecureDirectoryStream<Path> secure =
                (SecureDirectoryStream<Path>) stream;

            Set<OpenOption> options = Set.of(
                StandardOpenOption.READ,
                LinkOption.NOFOLLOW_LINKS);

            try (SeekableByteChannel channel =
                    secure.newByteChannel(relative, options);
                 ByteArrayOutputStream output = new ByteArrayOutputStream()) {

                ByteBuffer buffer = ByteBuffer.allocate(8192);
                int count;
                int total = 0;
                while ((count = channel.read(buffer)) != -1) {
                    if (count == 0) {
                        continue;
                    }
                    if (count > maxBytes - total) {
                        throw new IOException("File exceeds read limit");
                    }
                    output.write(buffer.array(), 0, count);
                    total += count;
                    buffer.clear();
                }
                return output.toByteArray();
            }
        }
    }
}
~~~

This example restricts the file to a direct child of the root and reads only files smaller than `maxBytes`. For large files, return a channel/stream to the caller or read in blocks rather than buffering the entire payload on the heap. `trustedRoot` must be a verified directory whose parents are not attacker-controlled; opening a directory stream does not turn an untrusted root into a trusted one.

`SecureDirectoryStream.newByteChannel` returns a `SeekableByteChannel`; this API does not guarantee the returned object provides a `force()` method. The snippet above illustrates safe opening/reading only. If durable writes and forcing via the same directory handle are needed, verify the specific provider's capabilities or use a native/platform-specific mechanism; do not assume every `SeekableByteChannel` can be cast to `FileChannel`.

`NOFOLLOW_LINKS` in `newByteChannel` protects the final entry according to provider capabilities. If traversing a multi-level path, open each subdirectory with `secure.newDirectoryStream(component, NOFOLLOW_LINKS)`, hold the child handle, and proceed relative to that handle. Do not pass a multi-level relative path through mutable directories without verifying each component.

## Opening Subdirectories Level by Level

With a `tenant/data/file` structure, you can descend level by level:

~~~java
try (DirectoryStream<Path> rootStream =
        Files.newDirectoryStream(trustedRoot.toRealPath())) {
    if (!(rootStream instanceof SecureDirectoryStream<?>)) {
        throw new IOException("Secure directory handle is unavailable");
    }

    @SuppressWarnings("unchecked")
    SecureDirectoryStream<Path> root =
        (SecureDirectoryStream<Path>) rootStream;

    try (SecureDirectoryStream<Path> tenant =
            root.newDirectoryStream(
                Path.of(validatedTenantId),
                LinkOption.NOFOLLOW_LINKS)) {
        try (SeekableByteChannel file = tenant.newByteChannel(
                Path.of(validatedFileName),
                Set.of(StandardOpenOption.READ, LinkOption.NOFOLLOW_LINKS))) {
            // Read from the file opened relative to the directory handle.
        }
    }
}
~~~

Each tenant and filename component still needs a domain allowlist. `NOFOLLOW_LINKS` prevents following symbolic links for the subdirectory being opened; filesystem permissions must prevent attackers from altering directory contents by other means. Directory handles bind operations to opened directories, yet they do not replace name validation and authorization.

## Safe File Creation

When creating new files, prefer application-generated names and `CREATE_NEW`:

~~~java
Set<OpenOption> options = Set.of(
    StandardOpenOption.CREATE_NEW,
    StandardOpenOption.WRITE,
    LinkOption.NOFOLLOW_LINKS);

try (SeekableByteChannel channel =
        secureDirectory.newByteChannel(
            Path.of(generatedFileName), options)) {
    // Write content into the new file.
}
~~~

`CREATE_NEW` requires creation to fail if the entry already exists, avoiding opening an existing file under that name. `NOFOLLOW_LINKS` adds a policy rejecting symbolic links if supported by the provider. If the name already exists, do not delete and recreate in a check-then-create sequence; generate a new name or handle the collision.

Create temporary files inside the same trusted directory so publish/rename does not cross `FileStore` boundaries. Using `Files.createTempFile(parent, prefix, suffix)` is safe only when `parent` is verified and cannot be swapped by an untrusted process. After writing, force the content, verify it, and publish via atomic move if supported by the provider.

## Renaming and Deleting Without Following Unintended Links

Rename/delete operations also need protection. If using absolute pathnames, parent directories could be swapped between check and operation.

With `SecureDirectoryStream`, you can:

- `move` an entry relative to two opened directory handles.
- `deleteFile` a relative entry without re-resolving the entire absolute path.
- `deleteDirectory` for a subdirectory after policy checks.

When cleaning up directory trees, do not enable `FOLLOW_LINKS` in `Files.walkFileTree` without a clear reason. By default, the visitor sees symbolic links as entries rather than traversing them. However, if the directory can be modified concurrently, pathname-based cleanup can still race; clean up only staging areas owned by the service where users have no direct write access.

Never recursively delete the target of a symlink. When the intent is to delete a link entry, delete the link itself; never open the link and delete contents at its target.

## Path Canonicalization and Limits of toRealPath

A common pattern:

~~~java
Path root = storageRoot.toRealPath();
Path real = candidate.toRealPath();
if (!real.startsWith(root)) {
    throw new IOException("Resolved path lies outside storage root");
}
~~~

This snippet is useful for detecting whether a path currently resolves outside the root. It is not a race-prevention mechanism if the application subsequently reopens `candidate` by pathname. Moreover, `toRealPath()` requires the path to exist; it is unsuitable directly for new filenames not yet created.

Never use `startsWith(String)` to compare path prefixes. For example, `/srv/data-evil` shares the same character prefix as `/srv/data` without being inside `/srv/data`. Use `Path.startsWith(Path)` on `Path` objects from the same provider. Also keep filesystem-dependent case sensitivity and normalization in mind.

If canonical paths must be compared, canonicalize the root once from trusted configuration. Do not cache a real path string long-term and assume the filesystem will not change. Directory handles and access permissions are a much stronger foundation when concurrent mutations are possible.

## Hard Links, Junctions, and Reparse Points

Symbolic links are not the only way a path can lead to different data:

- **Hard links:** two directory entries can reference the same file object. A process writing through one name can alter contents visible through the other.
- **Junctions / mount points:** on Windows or certain systems, a directory can redirect via a reparse point or mount.
- **Bind mounts:** another directory tree can be mounted inside the storage root.
- **Network filesystems:** servers/providers may have different link, caching, and locking semantics than local filesystems.

`Files.isSymbolicLink()` is not a universal detector for every kind of reparse point, mount, or hard link. Java NIO provides no portable API to detect and block every filesystem aliasing mechanism across all platforms.

Mitigate risk by keeping the storage root on a service-managed volume/mount, disallowing users from creating hard links or mount points, controlling ACLs/ownership, and restricting entry creation permissions. If the threat model includes an attacker with native privileges on the same host, use OS-specific mechanisms and appropriate privilege separation.

## Access Permissions and Trust Boundaries

A secure storage root requires:

- Parent directories owned by a trusted administrator or service account.
- Untrusted users lacking permission to create, delete, or rename entries in parent directories.
- Read/write permissions granted only to required processes.
- Appropriate ACLs on staging, journal, manifest, and backup directories.
- Filenames generated by the application or validated against an allowlist.
- Symlinks disallowed in data regions unless there is a specific use case.
- `FileStore`/mount point explicitly verified at startup.

On POSIX, verify owner and mode of the root/parents per policy. On Windows, use ACLs and check reparse points per platform requirements. Do not assume `chmod` carries identical semantics across all providers.

If the storage root is user-owned or users have write permission to parents, another process can swap directory entries regardless of careful application checks. The best practice is denying untrusted processes direct filesystem access and having them call an authenticated, authorized storage API.

## File Identity and fileKey

`BasicFileAttributes` can provide `fileKey()` to identify a file object per provider. You can read `fileKey` before and after an operation to detect entry replacement:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Objects;

BasicFileAttributes before = Files.readAttributes(
    path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);

// Open/read operation performed here.

BasicFileAttributes after = Files.readAttributes(
    path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);

if (!Objects.equals(before.fileKey(), after.fileKey())) {
    throw new IOException("File entry changed");
}
~~~

This is supplementary detection only. `fileKey` may be `null`, may be unstable across providers, or may be reused after file deletion. Reading attributes before opening a file still involves TOCTOU. When possible, obtain attributes through the handle/file descriptor or use `SecureDirectoryStream` and keep the handle open throughout the operation.

## Error Handling Without Unsafe Fallbacks

When a symlink, path traversal, or lack of provider support for safe operations is detected:

1. Reject the request and record a reason code.
2. Do not attempt to open the same pathname using a weaker API.
3. Do not automatically delete the link to "fix" it and proceed.
4. Preserve evidence and normalized path metadata without logging sensitive contents.
5. Alert if an unexpected entry is found in an area only the service should modify.
6. Put the data area into read-only/unavailable mode if integrity is suspected to have been compromised.

Example reason codes:

| Code | Meaning |
|---|---|
| `PATH_ABSOLUTE_REJECTED` | Input is an absolute path |
| `PATH_TRAVERSAL_REJECTED` | Input lexically escapes the root |
| `SYMLINK_COMPONENT_REJECTED` | Link detected at file or parent |
| `SECURE_STREAM_UNAVAILABLE` | Provider does not support `SecureDirectoryStream` |
| `FILE_IDENTITY_CHANGED` | Entry changed during operation |
| `ROOT_PERMISSION_INVALID` | Storage root/parent has unsafe permissions |
| `FILESTORE_CHANGED` | Path resolves to a `FileStore` outside policy |

Do not include raw untrusted paths in logs in a way that could cause log injection. Escape control characters and bound lengths.

## Testing Path Security

Tests should run on every OS and `FileSystem` provider supported by the application. At minimum:

1. Input is an absolute path; request is rejected.
2. Input contains `..` at the start, middle, and end of the path; request is rejected.
3. Test both `/` and `\` in input on Windows and Unix providers respectively.
4. Final file is a symlink pointing outside root; open does not follow link.
5. A parent directory component is a symlink; operation is rejected.
6. Symlink points to another file inside root; policy explicitly dictates whether allowed or rejected.
7. Junction/reparse point on Windows; checked per API/platform policy.
8. Continually swap symlink between check and open; secure handle path does not read external file.
9. `CREATE_NEW` when name exists; does not overwrite existing file.
10. Rename/delete inside pinned directory; does not affect outside root.
11. Symlink appears inside cleanup tree; cleanup deletes link per policy without following target.
12. Storage root permissions or mount changed; startup rejects.
13. Provider lacks `SecureDirectoryStream` support; system fails closed under threat models requiring TOCTOU resistance.
14. `fileKey` is `null` or changes; code does not rely solely on `fileKey`.
15. Hard links or filesystem aliases if allowed by platform/threat model.

Race tests should run repeatedly with two processes: one executing storage operations, the other mutating entries in a test directory. Never run destructive tests against a production storage root.

## Safe File Opening Workflow

1. **Authenticate & authorize:** verify the user/tenant has permission to access the logical object.
2. **Generate name:** prefer application-generated filenames from validated IDs.
3. **Syntax check:** reject absolute paths, traversal, and non-conforming components.
4. **Anchor root:** open a verified storage root with trusted ownership/ACLs.
5. **Traverse via directory handle:** when possible, open each subdirectory with `SecureDirectoryStream` and `NOFOLLOW_LINKS`.
6. **Open leaf:** use `NOFOLLOW_LINKS`; use `CREATE_NEW` for new files.
7. **Hold handle:** read/write through the opened handle; do not check a pathname and reopen.
8. **Limit resources:** enforce size, file count, and time limits.
9. **Safe publish:** write staging, force, verify, and atomic move within the same `FileStore` if supported.
10. **Audit:** record reason codes and necessary metadata for rejections or anomalies.

## Conclusion

Controlling symbolic links and unintended path changes requires defense in depth. `Path.normalize()` and `startsWith()` block lexical traversal; `readAttributes` and `NOFOLLOW_LINKS` detect or reject symlinks at the final entry; yet checking pathnames prior to opening still carries TOCTOU risks and does not automatically protect parent directories. When supported by the provider, `SecureDirectoryStream` enables operations relative to an open directory handle and reduces races; if unsupported under a threat model requiring race resistance, fail closed or use verified platform mechanisms. Combine name allowlists, storage roots with trusted ACLs/ownership, `CREATE_NEW`, handle-based I/O, and symlink/junction/race testing on target operating systems to avoid accidentally reading, writing, renaming, or deleting data outside the storage region.
