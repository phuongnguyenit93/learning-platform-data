# Validating Input Paths and Restricting Permitted File Scope

A file-management CLI often provides commands such as `file read`, `file export`, `file delete`, or `backup restore`. If a command accepts a path directly from the user and opens the file immediately, a user can pass `../../...` to escape the intended directory, target sensitive configuration files, or overwrite out-of-scope data.

This vulnerability is commonly known as path traversal. A path that appears to stay inside a safe directory can still point outside via symbolic links (symlinks), absolute paths, or filesystem changes between validation time and file-open time. A Spring Shell application should centralize path validation in a shared service, applying the same policy across all read, write, rename, and delete commands.

## 1. Define the file scope the CLI is permitted to access

Before writing code, define the allowed root directory, which commands may read/write/delete, whether subdirectories or symlinks are permitted, allowed file types and maximum sizes, and the OS permissions of the running process.

For example, a report-export CLI should only be allowed to write inside `./workspace/reports`. Users may choose a filename within that area, but cannot write to `~/.ssh`, the application's config directory, or an arbitrary path.

Set the root in configuration:

```yaml
app:
  files:
    root: ./workspace
    max-read-bytes: 10485760
```

The root is trusted configuration managed by operators. Never take the root from a user-supplied command parameter and treat that same value as the security boundary.

## 2. What is path traversal?

Path traversal occurs when path input causes the application to access a location outside the allowed area.

| Input | Risk |
| --- | --- |
| `../../etc/passwd` | Uses `..` to climb into parent directories |
| `../config/application.yml` | Reads configuration outside the working area |
| `/home/user/.ssh/id_rsa` | Supplies an absolute path |
| `C:\Users\user\.ssh\id_rsa` | Uses an absolute path on Windows |
| `reports/current/../../secret.txt` | Looks relative at first, but escapes root once normalized |
| `reports/link/secret.txt` | The `link` component may be a symlink pointing outside |

Do not rely on simply filtering out `../`. String-based filtering easily misses OS-specific separators or already-normalized paths. Parse with Java NIO `Path` and validate each path component.

## 3. Distinguishing normalize and toRealPath

Java NIO provides two operations with different purposes:

- `Path.normalize()` removes syntactically redundant elements, such as turning `a/../b` into `b`. It does not touch the filesystem and does not detect symlinks.
- `Path.toRealPath()` requires the path to exist and returns the resolved real path; by default it follows symlinks and eliminates `.` and `..` elements.

Example:

```java
Path root = Path.of("/srv/cli-workspace").toRealPath();
Path candidate = root.resolve("reports/../private.txt").normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Path is outside the allowed area");
}

Path real = candidate.toRealPath();
if (!real.startsWith(root)) {
    throw new SecurityException("Real path is outside the allowed area");
}
```

`normalize()` checks the path syntactically. `toRealPath()` inspects the real filesystem and resolves symlinks. Use both where appropriate; never treat either one as a substitute for the other.

When checking boundaries, use `Path.startsWith(Path)` instead of `String.startsWith(...)`. String comparison can mistakenly treat `/srv/cli-workspace-evil/file.txt` as a child of `/srv/cli-workspace`, whereas `Path.startsWith` compares path segments.

## 4. Initializing a normalized root

The root must resolve to an existing absolute directory. Perform this step once when constructing the service:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

@Component
public class AllowedFileStore {

    private final Path root;
    private final long maxReadBytes;

    public AllowedFileStore(
            @Value("${app.files.root}") String rootDirectory,
            @Value("${app.files.max-read-bytes:10485760}") long maxReadBytes)
            throws IOException {
        Path configured = Path.of(rootDirectory).toAbsolutePath().normalize();
        this.root = configured.toRealPath();
        this.maxReadBytes = maxReadBytes;

        if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
            throw new IllegalStateException("Invalid root directory");
        }
    }
}
```

The example above allows the configured root itself to be a symlink, storing its resolved target via `toRealPath()`. If deployment policy requires that the root never be a symlink, check `Files.isSymbolicLink(configured)` before resolving.

Never automatically fall back to the current working directory if the configuration is invalid. Such a fallback can cause the CLI to read or write in the wrong data directory.

## 5. Parsing and rejecting dangerous input

Accept user-supplied paths as `String` so the service validates them before opening any file. Place the following helper inside `AllowedFileStore`:

```java
import java.nio.file.InvalidPathException;
import java.nio.file.Path;

private Path parseRelativePath(String input) {
    if (input == null || input.isBlank() || input.indexOf('\0') >= 0) {
        throw new IllegalArgumentException("Invalid path");
    }

    final Path relative;
    try {
        relative = Path.of(input);
    }
    catch (InvalidPathException ex) {
        throw new IllegalArgumentException("Invalid path", ex);
    }

    if (relative.isAbsolute()) {
        throw new SecurityException("Only relative paths are accepted");
    }

    for (Path part : relative) {
        if (part.toString().equals("..")) {
            throw new SecurityException("'..' segments are not allowed");
        }
    }

    if (relative.getNameCount() == 0) {
        throw new IllegalArgumentException("A file must be specified");
    }
    return relative;
}
```

Rejecting `..` even when the final path would remain inside the root keeps the policy easy to reason about. This strict policy fits CLIs that only need to accept filenames or subpaths.

`Path` follows the filesystem provider rules of the host operating system. On Windows, it recognizes drive letters and UNC paths; on Linux, `\` can be a valid character in a filename. If the CLI accepts paths from manifests generated on a different OS, explicitly define the manifest format and conversion rules.

## 6. Validating existing paths for reading

For files to be read, require that the entire path exist, contain no symlinks under a strict policy, and point to a regular file. Place the following methods inside `AllowedFileStore`:

```java
private Path resolveExistingFile(String input) throws IOException {
    Path relative = parseRelativePath(input);
    Path candidate = root.resolve(relative).normalize();

    if (!candidate.startsWith(root) || candidate.equals(root)) {
        throw new SecurityException("Path is outside the allowed area");
    }

    rejectSymbolicLinkComponents(relative);

    Path real = candidate.toRealPath();
    if (!real.startsWith(root)) {
        throw new SecurityException("Real path is outside the allowed area");
    }

    if (!Files.isRegularFile(real, LinkOption.NOFOLLOW_LINKS)) {
        throw new IllegalArgumentException("Path is not a regular file");
    }
    return real;
}

private void rejectSymbolicLinkComponents(Path relative) {
    Path current = root;
    for (Path part : relative) {
        current = current.resolve(part);
        if (Files.isSymbolicLink(current)) {
            throw new SecurityException("Symbolic links are not allowed");
        }
    }
}
```

Inspecting every component rejects symlinks in parent directories as well, not only on the leaf file. Afterward, `toRealPath()` and `startsWith(root)` confirm the real target still resides inside the root.

For example, if `workspace/reports` is a symlink pointing to `/etc`, then `workspace/reports/passwd` must be rejected even though the input string contains no `..`.

## 7. Validating new files before writing

Because the target file does not exist yet, `toRealPath()` cannot be called on the full path. Instead:

1. Parse the relative path and normalize it.
2. Confirm the candidate remains inside the root.
3. Require the parent directory to already exist.
4. Reject symlinks in all parent directory components.
5. Resolve the parent directory using `toRealPath()`.
6. Verify the real parent directory remains inside the root.
7. Create the file using `CREATE_NEW` and `NOFOLLOW_LINKS`.

Example method resolving a new file path:

```java
private Path resolveNewFile(String input) throws IOException {
    Path relative = parseRelativePath(input);
    Path candidate = root.resolve(relative).normalize();

    if (!candidate.startsWith(root) || candidate.equals(root)) {
        throw new SecurityException("Path is outside the allowed area");
    }

    Path parent = candidate.getParent();
    if (parent == null) {
        throw new IllegalArgumentException("Missing parent directory");
    }

    Path relativeParent = root.relativize(parent);
    rejectSymbolicLinkComponents(relativeParent);

    Path realParent = parent.toRealPath();
    if (!realParent.startsWith(root)) {
        throw new SecurityException("Parent directory is outside the allowed area");
    }

    Path target = realParent.resolve(candidate.getFileName());
    if (Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
        throw new IllegalArgumentException("Destination file already exists");
    }
    return target;
}
```

This method only allows creating files in an already-existing parent directory. If subdirectories need to be created, create one level at a time in a dedicated service method and apply the same checks at each level.

## 8. Writing files without following destination symlinks

Once the new path is resolved, use `CREATE_NEW` so existing files are not overwritten. Include `LinkOption.NOFOLLOW_LINKS` so a trailing symlink is not opened:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.StandardOpenOption;

public void writeNewTextFile(String input, String content) throws IOException {
    Path target = resolveNewFile(input);
    Files.writeString(
            target,
            content,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE,
            LinkOption.NOFOLLOW_LINKS);
}
```

`CREATE_NEW` causes file creation to fail if the destination name already exists at open time. This prevents a pre-placed symlink at the destination name from being opened for writing through its target.

If your product needs overwriting, design a separate operation with an explicit policy: inspect the existing file, confirm replacement is permitted, write to a temporary file in the same directory, flush the data, and replace atomically where the filesystem supports it. Never use `CREATE` or `TRUNCATE_EXISTING` indiscriminately on an unverified path.

## 9. Reading files with size limits

A path inside the root can still point to a huge file. Path boundary checks alone are not enough; enforce a read size limit to avoid exhausting memory:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;

public String readTextFile(String input) throws IOException {
    Path file = resolveExistingFile(input);
    long size = Files.size(file);

    if (size > maxReadBytes) {
        throw new IllegalArgumentException("File exceeds the allowed size limit");
    }

    return Files.readString(file, StandardCharsets.UTF_8);
}
```

If the file can be modified concurrently, its size may change between check time and read time. For large files or environments where an adversary can modify the filesystem, read through a channel, cap the actual bytes read, and handle files changing mid-read.

## 10. Checking scope when deleting or renaming

Delete and rename commands carry higher risk than read commands. Use the same existing-file resolver, check the file type, and verify business rules before acting:

```java
public void deleteFile(String input) throws IOException {
    Path file = resolveExistingFile(input);
    Files.delete(file);
}
```

For renames, validate both source and destination:

- The source must be a regular file inside the root.
- The destination must be inside the root and follow overwrite policies.
- Never allow moving a file outside the root via the destination path.
- If an atomic move is required, source and destination should reside on the same filesystem; handle `AtomicMoveNotSupportedException`.

Never accept a pre-validated `Path` from the command layer and reuse it much later. The service executing the operation must validate right before accessing the file.

## 11. TOCTOU risks and concurrent filesystem changes

TOCTOU (time of check to time of use) happens when the application validates a path at time A, yet the file or directory is altered before the application opens it at time B.

Example:

1. The CLI verifies `workspace/reports/output.txt` lies inside the root.
2. Another process replaces `workspace/reports` with a symlink pointing outside.
3. The CLI calls `Files.writeString(...)`.
4. The file may be written to an unintended location.

`normalize()`, `toRealPath()`, and `NOFOLLOW_LINKS` reduce much of the risk, but do not create a filesystem transaction spanning every parent component. In environments where untrusted users can modify directories concurrently, use OS permissions to prevent them from modifying the root, or use `SecureDirectoryStream` when supported by the filesystem provider.

`SecureDirectoryStream` enables operations relative to an already-open directory handle and provides safer primitives when the filesystem mutates concurrently. Not all providers support it; check capability at runtime and define a safe fallback policy. <Link url="https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html" title="SecureDirectoryStream API — Java 17"/>.

## 12. Archive extraction and Zip Slip

When a command accepts a ZIP archive to extract, entry names inside the archive are untrusted data. An entry like `../../outside.txt` can cause a file to be written outside the target directory. This vulnerability is commonly called Zip Slip.

For every entry:

1. Parse the entry name as a `Path`.
2. Reject absolute paths and `..` segments.
3. Resolve the entry under the extraction root and normalize it.
4. Check `startsWith(extractionRoot)`.
5. Check symlinks and parent directories per policy.
6. Create new files using `CREATE_NEW` and `NOFOLLOW_LINKS`.
7. Cap entry count, total extracted size, and directory nesting depth.

Example entry path validation:

```java
Path extractionRoot = destination.toRealPath();
Path entryPath = Path.of(zipEntry.getName());

if (entryPath.isAbsolute()) {
    throw new SecurityException("Archive contains an absolute path");
}

for (Path part : entryPath) {
    if (part.toString().equals("..")) {
        throw new SecurityException("Archive contains path traversal");
    }
}

Path output = extractionRoot.resolve(entryPath).normalize();
if (!output.startsWith(extractionRoot)) {
    throw new SecurityException("Entry lies outside the extraction directory");
}
```

This is only the path check. Before creating files, still apply symlink validation and safe file creation as described above. Never trust entry names, metadata, declared sizes, or file counts inside an archive.

## 13. Integrating path validation into Spring Shell commands

The command should accept only a path string and delegate all filesystem policy to the service:

```java
import java.io.IOException;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class FileCommands {

    private final AllowedFileStore fileStore;

    public FileCommands(AllowedFileStore fileStore) {
        this.fileStore = fileStore;
    }

    @ShellMethod(key = "file read", value = "Read a file inside the workspace")
    public String read(
            @ShellOption(value = "--path") String path) throws IOException {
        try {
            return fileStore.readTextFile(path);
        }
        catch (SecurityException | IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "Unable to read file in workspace: " + ex.getMessage());
        }
    }
}
```

Do not use `@ShellOption` to auto-convert directly into `Path` and bypass service validation. Keeping the input as `String` lets the service enforce policy before acting. When multiple commands read/write/delete, all of them must call the same policy service instead of each building its own `root.resolve(...)`.

## 14. Do not let error messages expose the filesystem

User-facing messages should explain why the operation was rejected without leaking absolute paths or sensitive directory structures:

| Do not return | Return instead |
| --- | --- |
| `Access denied: /home/service/.ssh/id_rsa` | `Path lies outside the permitted workspace` |
| Full stack trace from `FileSystemException` | `Unable to read file; please verify permissions and path` |
| Absolute root path in every error | Operation name and sanitized relative filename |

Internal logs can record error codes, command names, operation IDs, and validated relative paths. Do not log file contents, tokens, or absolute paths of sensitive directories unnecessarily.

## 15. Operating system permissions and directory configuration

Checks in Java do not replace operating system access controls. The process running the CLI should hold minimal privileges:

- Grant read-only access for read-only commands.
- Grant write/create access only on data output directories.
- Never run the CLI under an administrative account unnecessarily.
- Never place the workspace inside directories containing secrets or system configuration files.
- Protect the root and parent directories so untrusted users cannot swap symlinks or alter permissions.
- When running in containers, mount only the required data directory and use a non-root user.

If the workspace lives on a network filesystem or a filesystem with special semantics, verify symlink, atomic move, permission, and file-locking behavior in that environment.

## 16. Testing paths and file boundaries

Use temporary directories to test the service without touching real user files:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class AllowedFileStoreTests {

    @TempDir
    Path workspace;

    @Test
    void rejectsParentTraversal() throws Exception {
        AllowedFileStore store =
                new AllowedFileStore(workspace.toString(), 1024);

        assertThrows(SecurityException.class,
                () -> store.readTextFile("../outside.txt"));
    }

    @Test
    void readsAFileInsideWorkspace() throws Exception {
        Files.writeString(workspace.resolve("report.txt"), "hello");
        AllowedFileStore store =
                new AllowedFileStore(workspace.toString(), 1024);

        assertTrue(store.readTextFile("report.txt").contains("hello"));
    }
}
```

This test snippet illustrates the structure; the constructor and `maxReadBytes` setting should match the application's complete implementation. Add tests for absolute paths, missing files, symlinks on leaf files and parent directories, oversized files, already-existing destinations, ZIP entries containing `..`, and concurrent symlink swaps.

On operating systems that do not allow creating symlinks in tests (e.g., Windows without Developer Mode or appropriate privileges), gate symlink tests conditionally by environment and run them in a CI job with the required permissions.

## 17. Common mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Blocked `../` yet still reads files outside root | Symlink in a parent directory | Check every path component and `toRealPath()` |
| `startsWith` returns wrong result | Compared string paths instead of `Path` objects | Use `Path.startsWith(Path)` |
| New file fails `toRealPath()` | Destination file does not exist yet | Resolve existing parent and check filename |
| Writes through a symlink | Used `CREATE`/`TRUNCATE_EXISTING` without blocking symlinks | Use `CREATE_NEW` and `NOFOLLOW_LINKS` on creation |
| Path valid at check time yet escapes root on write | TOCTOU from concurrent filesystem mutation | Lock down directory permissions; use `SecureDirectoryStream` if supported |
| ZIP extraction writes outside destination | Entry names not validated | Validate every entry before creating files |
| File read exhausts memory | Missing size limit | Check and cap actual bytes read |
| One command is safe, another is not | Each command checks paths independently | Centralize policy in one shared file service |

## 18. Comprehensive hands-on exercise

Build a workspace management command group:

1. Configure `app.files.root` and `app.files.max-read-bytes`.
2. Create `AllowedFileStore` storing the root resolved via `toRealPath()`.
3. Write a parser accepting only relative paths and rejecting `..`.
4. Implement an existing-file resolver checking every symlink component and confirming the real path sits inside root.
5. Implement a new-file resolver validating the existing parent and creating files with `CREATE_NEW`/`NOFOLLOW_LINKS`.
6. Create `file read`, `file write`, and `file delete` commands sharing the service.
7. Cap read/write sizes and allowed file types.
8. Create an `archive extract` command validating every ZIP entry, symlinks, file count, and total extracted size.
9. Write tests for traversal, absolute paths, symlinks, oversized files, and existing destinations.
10. Verify OS permissions on the workspace and run the CLI with a least-privilege account.

## 19. Completion criteria

| Competency | Criterion |
| --- | --- |
| Path parsing | Rejects empty, absolute, invalid paths, and `..` |
| Canonicalization | Distinguishes `normalize()` and `toRealPath()` |
| Root boundary | Uses `Path.startsWith(Path)` to stay inside root |
| Symlinks | Checks symlinks on leaf files and all parent directories |
| New files | Validates parent and uses `CREATE_NEW`/`NOFOLLOW_LINKS` |
| File operations | Read, write, delete, and rename all use one policy service |
| Resource limits | Caps file sizes and archive extraction |
| TOCTOU | Understands check/use races and mitigations |
| Spring Shell | Commands accept path strings and delegate validation to the service |
| Testing | Covers traversal, absolute paths, symlinks, and boundaries |
| OS permissions | Runs with least privilege and protects the workspace |

## References

- [Java 17 — Path API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Path.html)
- [Java 17 — Files API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html)
- [Java 17 — SecureDirectoryStream API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/SecureDirectoryStream.html)
- [OWASP — Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal)
- [Snyk — Zip Slip Vulnerability](https://security.snyk.io/research/zip-slip-vulnerability)
