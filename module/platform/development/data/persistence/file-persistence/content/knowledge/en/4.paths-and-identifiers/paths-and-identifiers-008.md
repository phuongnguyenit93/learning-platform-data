# Handling Symbolic Links When Accessing Data

A path like `data/users/42.json` looks like a fixed address in a directory tree. Yet a component of that path could be a symbolic link pointing elsewhere. Consequently, the path the application sees and the file actually opened may not reside in the same location.

In a Java application with persistent data storage, this affects access permissions, data directory boundaries, backups, atomic rename operations, and safety when accepting externally supplied file names. Handling this properly requires understanding how the operating system resolves links, choosing explicit policies per data category, and checking paths at the right point of access.

## 1. What Is a Symbolic Link?

A **symbolic link (or symlink)** is an entry in a file system that stores a target path. When a program accesses a symlink in the normal way, the operating system continues resolving the link's target path.

Example on Linux:

```text
/srv/app/
  data/
    current -> /srv/app/releases/data-2026/
  releases/
    data-2026/
      users/
        42.json
```

When the application opens `/srv/app/data/current/users/42.json`, the operating system traverses the `current` link and accesses the file inside `releases/data-2026`. The path starts with `/srv/app/data`, yet the opened object resides in the `releases` branch.

A symlink's target can be an absolute or relative path. If the target is `../releases/data-2026`, the relative path is interpreted from the directory containing the symlink itself, not from the application's current working directory.

### How Do Symlinks Differ from Hard Links?

| Characteristic | Symbolic link | Hard link |
|---|---|---|
| Link entry content | Stores a path to the target | Another name pointing directly to the same file object |
| Can point across different file systems | Yes, because the target is a path | Typically no |
| Can point to directories | Yes, depending on OS and permissions | Typically regular users are not allowed to create hard links to directories |
| Target deleted | Link becomes a dangling link | Data remains as long as another hard link exists |
| When target is renamed | Symlink may no longer point to the right place | Remaining hard links still reference the same data object |

Hard links do not perform path redirection the way symlinks do. A hard link is an additional name for the same file object; deleting one name does not necessarily delete the contents while other names remain. Java NIO does not provide a portable API to discover all hard-link relationships across every file system.

Windows also has junctions and other forms of reparse points. They can alter path resolution even though they are not always represented as ordinary symlinks. When an application runs across multiple platforms, test with the actual link types and providers in use.

## 2. Link States to Recognize

Not every link points to an accessible target:

- **Valid link:** the target exists and the process has access permission.
- **Dangling link:** the symlink entry exists, but the target does not exist or cannot be resolved.
- **Link loop:** a chain of links eventually loops back to itself, directly or indirectly.
- **Link escaping the data directory:** the target lies outside the area the application intends to manage.
- **Link crossing mounts or volumes:** the target resides on a different file store, even if the path string looks like part of the same directory tree.

Example:

```text
data/
  active -> records/current.json       # potentially valid link
  missing -> records/not-created.json  # dangling if target does not exist yet
  loop-a -> loop-b
  loop-b -> loop-a                      # loop
  external -> /var/private              # points outside data/
```

When encountering a loop, operations following the link may fail with `FileSystemLoopException` or another I/O error depending on the operation and provider. For a dangling link, `Files.exists(path)` returns `false` by default because it checks the target after following the link. To check the link entry itself, use `LinkOption.NOFOLLOW_LINKS`.

## 3. How Does Java NIO Handle Symlinks?

APIs in `java.nio.file` typically follow symlinks when operating on paths unless the API or options specify not following links. Key APIs include:

| API | Symlink-related behavior |
|---|---|
| `Files.isSymbolicLink(path)` | Checks whether the final entry of the path is a symlink |
| `Files.readSymbolicLink(path)` | Reads the target path stored in the symlink without opening the target's contents |
| `Files.exists(path)` | Checks the target after following symlinks by default |
| `Files.exists(path, NOFOLLOW_LINKS)` | Checks the path entry without following the final symlink |
| `Files.readAttributes(path, ..., NOFOLLOW_LINKS)` | Reads metadata of the final symlink itself rather than the target's metadata |
| `path.toRealPath()` | Returns the real path and resolves symlinks by default |
| `path.toRealPath(NOFOLLOW_LINKS)` | Does not follow symlinks when resolving the path |

Example inspecting an entry:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void inspectEntry(Path entry) throws IOException {
    if (Files.isSymbolicLink(entry)) {
        Path target = Files.readSymbolicLink(entry);
        System.out.println("Symbolic link: " + entry);
        System.out.println("Stored target: " + target);
    }

    boolean entryExists = Files.exists(entry, LinkOption.NOFOLLOW_LINKS);
    boolean targetExists = Files.exists(entry);
    System.out.println("Entry exists: " + entryExists);
    System.out.println("Target exists: " + targetExists);

    if (entryExists) {
        BasicFileAttributes attrs = Files.readAttributes(
            entry,
            BasicFileAttributes.class,
            LinkOption.NOFOLLOW_LINKS
        );
        System.out.println("Is link: " + attrs.isSymbolicLink());
        System.out.println("Is regular file: " + attrs.isRegularFile());
        System.out.println("Is directory: " + attrs.isDirectory());
    }
}
```

When `entry` is a dangling link, `entryExists` can be `true` while `targetExists` is `false`. This is an important distinction when cleaning up temporary files or inspecting data directories: the link entry still exists and must be handled per policy even though its target does not exist.

### `normalize`, `toAbsolutePath`, and `toRealPath`

These three operations solve different problems:

- `normalize()` removes redundant path components like `.` and processes `..` syntactically. It does not access the file system and does not detect symlinks.
- `toAbsolutePath()` constructs an absolute path using the current working directory if the original path is relative. It does not automatically resolve symlinks.
- `toRealPath()` requires a resolvable path and follows symlinks by default to return the real path at the time of invocation.

For example, if `data/current` is a symlink pointing to `/srv/releases/r7`, then:

```java
Path p = Path.of("data", "current", "users", "42.json");
System.out.println(p.normalize());
System.out.println(p.toAbsolutePath());
System.out.println(p.toRealPath());
```

The three outputs can differ: syntactic path, absolute path, and post-link-resolution path. `toRealPath()` can throw `NoSuchFileException`, `AccessDeniedException`, or `FileSystemLoopException` if the path cannot be resolved.

## 4. Choosing a Link-Handling Policy

There is no single symlink policy suited to every application. Decide based on the role of the directory and the trustworthiness of those who can modify it.

| Policy | Behavior | Potential use cases |
|---|---|---|
| Follow all links | Allows paths to resolve to symlink targets | Admin tools or directory browsers needing to display linked contents |
| Reject final symlink | Opens the final entry only if it is not a symlink | Application-created data files inside controlled directories |
| Allow targets only within trusted root | Follows links but verifies the real path remains within the data area | Multi-user file stores needing to prevent access outside dedicated directories |
| Do not follow links when traversing | Treats symlink entries as distinct items without entering targets | Cleanup, inventory, or backups needing to avoid unexpected branches |
| Allow only a specific list of targets | Verifies targets against an allowlist or validated configuration | Systems with a few explicitly administered data aliases |

Apply the policy consistently across reading, writing, deleting, moving, and backing up. For example, if reads reject symlinks while deletes follow symlinks, the application could accidentally delete data outside the managed area.

## 5. Preventing Paths from Escaping the Data Directory

When users or external requests supply file names, defend against both path traversal via `..` and redirection through symlinks.

Suppose the trusted data directory is `/srv/app/data`. A user requests to read `users/42.json`. If the input is `../../etc/passwd`, the joined path can escape the root. If `data/users` is a symlink pointing to `/var/private`, even input without `..` can lead outside.

### Verifying an Existing Path

One path-level verification approach is:

```java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveExistingInsideRoot(Path configuredRoot, Path supplied)
        throws IOException {
    if (supplied.isAbsolute()) {
        throw new SecurityException("Absolute paths are not allowed");
    }

    Path root = configuredRoot.toRealPath();
    Path lexicalCandidate = root.resolve(supplied).normalize();

    // Block escaping root via .. components in path syntax.
    if (!lexicalCandidate.startsWith(root)) {
        throw new SecurityException("Path escapes the data directory");
    }

    // Follow symlinks and verify the object's real location.
    Path realCandidate = lexicalCandidate.toRealPath();
    if (!realCandidate.startsWith(root)) {
        throw new SecurityException("Resolved path escapes the data directory");
    }

    return realCandidate;
}
```

`Path.startsWith` compares by path components rather than string prefix matching. Hence, root `/srv/app/data` is not confused with `/srv/app/data-old`. The first check blocks syntactic traversal; the second detects symlinks leading outside at the moment `toRealPath()` is called.

This snippet illustrates validating an existing path. It does not by itself guarantee protection against concurrent changes between check time and file open time. If an untrusted party can swap symlinks or directories while the application runs, the path can be redirected after the check.

### Creating a New File in a Trusted Directory

When creating a new file, the destination does not exist yet so `toRealPath()` cannot be called on the file itself. You can verify the parent directory first, then create the file with `CREATE_NEW` so checking and creating the final entry happen as a single provider operation:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static Path createNewInsideRoot(Path configuredRoot, Path supplied)
        throws IOException {
    if (supplied.isAbsolute() || supplied.getFileName() == null) {
        throw new SecurityException("A relative file path is required");
    }

    Path root = configuredRoot.toRealPath();
    Path candidate = root.resolve(supplied).normalize();
    if (!candidate.startsWith(root)) {
        throw new SecurityException("Path escapes the data directory");
    }

    Path parent = candidate.getParent();
    if (parent == null) {
        throw new SecurityException("A parent directory is required");
    }

    Path realParent = parent.toRealPath();
    if (!realParent.startsWith(root)) {
        throw new SecurityException("Parent directory escapes the data directory");
    }

    Path destination = realParent.resolve(candidate.getFileName());
    // CREATE_NEW fails if the final entry already exists, even if it is a symlink.
    try (var channel = Files.newByteChannel(
            destination,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE,
            LinkOption.NOFOLLOW_LINKS)) {
        // Write contents through the channel after successful creation.
    }
    return destination;
}
```

`CREATE_NEW` requires creating a new entry and fails if the final entry already exists; this avoids opening an existing final symlink and writing to its target. `NOFOLLOW_LINKS` asks the provider not to follow a final symlink when opening. Support for this option depends on the provider; if unsupported, `UnsupportedOperationException` may be thrown.

The example still has an important limitation: a parent directory can be replaced or redirected after `toRealPath()` checks it and before opening the file. Thus, it is not a complete solution for environments where an attacker can concurrently modify the directory tree. The next section covers reducing race condition risks.

## 6. Understanding TOCTOU Limitations

**TOCTOU (time-of-check to time-of-use)** is a vulnerability occurring when a resource's state changes between the time the program checks it and the time it uses the resource.

Example:

1. The application verifies `data/users` is a directory inside the trusted root.
2. Another process deletes that directory and creates a symlink `data/users -> /var/private`.
3. The application opens `data/users/42.json` via the old path.
4. The operating system resolves the new symlink and opens a file outside the root.

Therefore, the sequence `normalize()`, checking `startsWith()`, `toRealPath()`, and calling `Files.newInputStream()` does not form an atomic transaction. Path validation steps are very helpful for blocking malformed input and misconfiguration, yet are insufficient if directories can be modified concurrently by an untrusted actor.

### What Does `NOFOLLOW_LINKS` Protect?

`LinkOption.NOFOLLOW_LINKS` instructs certain APIs not to follow a symlink at the final component of a path. It is useful for checking the final entry, reading attributes of the link itself, or opening a new file without following a final symlink.

However, this option does not mean all parent directory components along the path are opened without following links. For example, in `root/a/b/file.txt`, if `a` is a symlink, merely using `NOFOLLOW_LINKS` on `file.txt` does not prevent the operating system from traversing `a`.

### `SecureDirectoryStream`

Java NIO offers `SecureDirectoryStream`, allowing operations relative to an already-open directory. When supported by the provider, the application can open a directory, continue opening subdirectories with `NOFOLLOW_LINKS`, and then operate on relative names inside that handle. This reduces the risk of paths changing between check and use because operations are anchored to the open directory instead of re-resolving the entire path from root.

Not every provider supplies `SecureDirectoryStream`. Applications can check the runtime type of the `DirectoryStream` returned by `Files.newDirectoryStream`. If unsupported, select measures fitting the threat model: restrict directory modification permissions, run the process with least privilege, keep data in directories owned by the application account, or use platform-specific APIs when high security is required. Never claim TOCTOU immunity based solely on string-level path checks.

## 7. Directory Traversal, Backups, and Data Deletion

Recursive operations need explicit link policies. `Files.walk(root)` does not follow directory symlinks by default. Adding `FileVisitOption.FOLLOW_LINKS` allows traversal to enter other trees or encounter loops.

Example walking without following symlinks:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static void listEntries(Path root) throws IOException {
    try (var paths = Files.walk(root)) {
        paths.forEach(path -> {
            if (Files.isSymbolicLink(path)) {
                System.out.println("LINK: " + path);
            } else if (Files.isDirectory(path, LinkOption.NOFOLLOW_LINKS)) {
                System.out.println("DIR:  " + path);
            } else {
                System.out.println("FILE: " + path);
            }
        });
    }
}
```

When backing up, decide whether to copy the link as a link entry or copy the contents at the target. The two choices have different implications:

- Copying the symlink itself preserves the stored target path. When restoring to another environment, the target may not exist or may point to an unintended location.
- Following symlinks to copy contents can pull data from outside the backup directory into the backup, inflating size or crossing access boundaries.

When deleting a directory tree, avoid following symlinks if the goal is to delete contents inside the root. Following links can cause recursive deletion to step outside the area being cleaned. Verify the behavior of APIs and visitors, especially when dealing with junctions or reparse points on Windows.

If using `Files.walk` with `FOLLOW_LINKS`, handle `FileSystemLoopException` in `FileVisitor.visitFileFailed` or the corresponding pipeline. Also bound entry counts and depth when data is user-controlled to prevent oversized directory trees or loops from exhausting resources.

## 8. Symbolic Links in Persistent Storage Design

A file persistence module should define policies per area:

| Area | Recommended policy | Rationale |
|---|---|---|
| Data root directory | Fixed configuration, verified at startup | Avoids accidentally writing elsewhere due to altered mounts or links |
| Application-created record files | Reject final symlinks, use app-controlled names | Avoids writing to arbitrary targets through links |
| Application-owned subdirectories | Do not allow untrusted users to modify entries; verify on create and open | Reduces TOCTOU risk |
| Externally imported directories | Treat as untrusted data; check links and path traversal | Imported files may contain links leading outside the import area |
| Backup and restore | Explicitly specify storing links vs. following targets | Avoids incomplete backups or pulling in unexpected external data |
| Temporary file cleanup | Inspect final entry without following links | Avoids accidentally deleting symlink target contents |

Practical guidelines:

1. Keep the data root directory owned by the service account; restrict other users' permissions to create or replace subdirectories.
2. Do not use request-supplied file names directly as absolute paths. Accept only relative paths matching a defined format.
3. Use `Path.resolve()` and `normalize()` to process path structure, then verify the real location when required by policy.
4. For existing data, distinguish inspecting the symlink entry from inspecting the symlink target.
5. When creating new files, consider `CREATE_NEW` and `NOFOLLOW_LINKS` to reject existing entries or links at the final position.
6. Create temporary files adjacent to the target file for atomic updates, while still verifying parent directories and access permissions.
7. Traverse, back up, and delete directory trees under the same published symlink policy.
8. If directories can be modified by untrusted actors during access, consider `SecureDirectoryStream` or OS-level permission isolation.

## 9. Errors and Edge Cases to Handle

| Scenario | Possible symptom or exception | Handling approach |
|---|---|---|
| Symlink target does not exist | `Files.exists(path)` returns `false`; link-following operations may throw `NoSuchFileException` | Check the link entry with `NOFOLLOW_LINKS`; decide whether to keep, repair, or delete the link |
| Symlink loop | `FileSystemLoopException` or I/O error | Stop traversing the branch, log, and handle per policy |
| Target lies outside root | Real path does not start with the trusted root | Deny access and log a security event |
| Symlink swapped after check | Accessed object differs from verified location | Reduce directory modification permissions; use directory-handle-anchored operations where supported |
| Provider does not support `NOFOLLOW_LINKS` on open | `UnsupportedOperationException` | Do not silently drop the protection requirement; use an alternative or abort the operation |
| Insufficient permission to read target | `AccessDeniedException` or `IOException` | Check service account permissions and ACL policies |
| Link crosses to another volume | `toRealPath()` resolves to a different branch; different file store | Enforce policy on allowing/disallowing cross-volume targets and check backup and atomic move behavior |

Do not catch every `IOException` and return "not found". Permission errors, loops, broken targets, and device errors should be distinguished in logs and business outcomes. This helps operations detect misconfiguration or anomalous access patterns.

## 10. Testing Symlink Policies

A test suite should create a separate temporary directory tree and cover these cases:

1. Regular file directly inside the root.
2. Relative symlink pointing to a file inside the root.
3. Absolute symlink pointing to a file outside the root.
4. Directory symlink leading outside the root.
5. Dangling links and link loops.
6. Paths containing `..` and user-supplied absolute paths.
7. Final entry being a symlink when opened with `NOFOLLOW_LINKS`.
8. Parent directory modified between check and open, if the deployment model supports race testing.
9. Backup and restore when encountering symlinks, junctions, or reparse points on the target OS.
10. Providers that do not support required options or operations.

Tests must verify both allowed outcomes and unwanted side effects: no reading or writing outside the root, no deleting targets outside the root, no infinite loops during traversal, and no silent policy relaxation when a provider lacks a feature.

## Conclusion

Symbolic links can make a visible path point to an object in a different location. Java NIO provides `isSymbolicLink`, `readSymbolicLink`, `NOFOLLOW_LINKS`, and `toRealPath` to observe or partially control this behavior. However, path checks do not inherently stop TOCTOU concurrent modifications, and `NOFOLLOW_LINKS` on the final component does not prevent symlinks in parent directories. A secure storage design requires a consistent symlink policy, restricted directory-tree modification permissions, root verification, proper backup and deletion handling, and `SecureDirectoryStream` or OS-level measures when stronger race-condition protection is required.
