# Checking Path Existence, Permissions, and Type

A Spring Shell command that accepts a path typically needs to answer three questions before processing: does the specified target exist, can the process perform the required operation, and is the target of the type the command expects? For example, a data import command needs a readable regular file; a listing command needs an openable directory; a report export command needs a destination path the process can create or write.

Spring Shell receives the option and passes the value into the command target. Just because a string can be represented as a path only tells you the input syntax can be parsed; it does not prove the file exists, is accessible, or is a regular file. These checks belong to Java NIO, specifically the `Files` class and the application's actual I/O operations.

Spring Shell supports command declarations, argument handling, validation, help, and completion. This lesson focuses on checking paths before reading, listing, or writing data, while explaining how to report clear errors and handle changes that may occur between checking time and operation time.

After this lesson, you will be able to:

- Receive a path from a Spring Shell option and convert it into a `Path`.
- Distinguish invalid syntax, non-existent, inaccessible, and wrong-type paths.
- Use `Files.readAttributes`, `isRegularFile`, `isDirectory`, `isReadable`, and `isWritable`.
- Validate input and output paths according to command requirements.
- Handle `InvalidPathException`, `NoSuchFileException`, `AccessDeniedException`, and `IOException`.
- Understand the limitations of pre-operation permission checks and avoid TOCTOU bugs.
- Confine paths within an allowed directory when the application needs a safe data area.

> The command examples use the legacy annotation API `@ShellComponent`, `@ShellMethod`, and `@ShellOption` available in Spring Shell 3.x. The filesystem validation uses Java NIO (`Path`, `Files`) and applies independently of the command registration model.

## 1. Three Groups of Path Checks

A syntactically valid path may still be unusable for the command's purpose. Check three groups separately:

| Group | Question | Common APIs |
|---|---|---|
| Existence | Does the specified item exist? | `Files.exists`, `Files.notExists`, `Files.readAttributes` |
| Permissions | Can the process read, write, or execute? | `Files.isReadable`, `Files.isWritable`, `Files.isExecutable`; followed by actual I/O |
| Item type | Is it a regular file, directory, symbolic link, or something else? | `Files.isRegularFile`, `Files.isDirectory`, `Files.isSymbolicLink`, `BasicFileAttributes` |

Each command's requirements determine which types are accepted:

- `file import` typically requires an existing, readable regular file.
- `directory list` requires a directory that the process can open and list.
- `report export` may require the parent directory to exist with permission to create files; if the destination file already exists, it must be the right type and writable.
- `script run` may require a regular, readable file with an appropriate extension if the application enforces such a convention.

No single check like `exists()` can replace all of these conditions.

## 2. Receiving a String and Converting to `Path`

In a command, you can receive the path as a `String`, then convert it with `Path.of(...)`. This lets the application cleanly control syntax errors and relative path handling.

~~~java
import java.nio.file.InvalidPathException;
import java.nio.file.Path;

public Path parsePath(String rawPath) {
    if (rawPath == null || rawPath.isBlank()) {
        throw new IllegalArgumentException("You must provide a path.");
    }

    try {
        return Path.of(rawPath).toAbsolutePath().normalize();
    } catch (InvalidPathException ex) {
        throw new IllegalArgumentException(
                "Invalid path: " + rawPath, ex);
    }
}
~~~

`Path.of(...)` creates a path representation using the current filesystem provider. It does not access the filesystem to verify whether the item exists.

`toAbsolutePath()` converts a relative path into an absolute path based on the Java process's current working directory. `normalize()` strips syntactically redundant segments such as `.` and certain `..` pairs; it does not check the filesystem and does not resolve symbolic links.

For example, if the application runs with a working directory of `C:/apps/my-shell`, relative input `data/orders.csv` resolves against that directory. When a fixed root directory is needed, configure it explicitly in the application instead of relying on whichever directory the user happened to open the terminal in.

In the terminal, paths containing spaces should be wrapped in quotes:

~~~text
file inspect --path "data/import files/orders.csv"
~~~

Windows paths with backslashes and Unix paths with forward slashes are handled according to the active filesystem provider. Do not manually concatenate strings with hardcoded separators; use `Path.resolve(...)` to join path segments.

## 3. Checking Input File Existence and Type

Suppose a `file count-lines` command needs to read a text file. Minimum requirements:

1. The path can be parsed.
2. The target exists and its attributes can be read.
3. The target is a regular file, not a directory.
4. The process has read permission according to the current check.
5. When actually opening the file, the read operation succeeds.

Validation logic can be placed in a shared service:

~~~java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

import org.springframework.stereotype.Service;

@Service
public class FilePathService {

    public Path requireReadableRegularFile(String rawPath) {
        Path path = parsePath(rawPath);

        try {
            BasicFileAttributes attributes =
                    Files.readAttributes(path, BasicFileAttributes.class);

            if (!attributes.isRegularFile()) {
                throw new IllegalArgumentException(
                        "Path must point to a regular file: " + path);
            }

            if (!Files.isReadable(path)) {
                throw new IllegalArgumentException(
                        "Current process does not have read permission for file: " + path);
            }

            return path;
        } catch (NoSuchFileException ex) {
            throw new IllegalArgumentException(
                    "File not found: " + path, ex);
        } catch (AccessDeniedException ex) {
            throw new IllegalArgumentException(
                    "Access denied for file: " + path, ex);
        } catch (IOException ex) {
            throw new IllegalArgumentException(
                    "Unable to inspect file: " + path, ex);
        }
    }

    private Path parsePath(String rawPath) {
        if (rawPath == null || rawPath.isBlank()) {
            throw new IllegalArgumentException("You must provide a path.");
        }
        try {
            return Path.of(rawPath).toAbsolutePath().normalize();
        } catch (InvalidPathException ex) {
            throw new IllegalArgumentException("Invalid path.", ex);
        }
    }
}
~~~

`Files.readAttributes(...)` reads filesystem attributes and distinguishes missing items from I/O errors or access denials. `BasicFileAttributes.isRegularFile()` verifies the item is a regular file. `Files.isReadable()` checks the effective read access the JVM can determine at the moment of the call.

### Using the Check in a Command

~~~java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;
import java.nio.file.Path;

@ShellComponent
public class FileCommands {

    private final FilePathService filePathService;

    public FileCommands(FilePathService filePathService) {
        this.filePathService = filePathService;
    }

    @ShellMethod(key = "file inspect", value = "Inspect input file.")
    public String inspect(@ShellOption("--path") String rawPath) {
        Path path = filePathService.requireReadableRegularFile(rawPath);
        return "File is valid for reading: " + path;
    }
}
~~~

The command method simply coordinates input and calls the service. When REST endpoints or batch jobs also need to read the same type of file, they can reuse `FilePathService` without duplicating filesystem checks.

## 4. Checking Directories

A directory-listing command must check that the directory exists and has the right type. Afterward, the actual listing operation confirms the process can truly open the directory:

~~~java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.NotDirectoryException;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

public List<String> listDirectory(Path directory) {
    if (!Files.isDirectory(directory)) {
        throw new IllegalArgumentException(
                "Path is not a directory: " + directory);
    }
    if (!Files.isReadable(directory)) {
        throw new IllegalArgumentException(
                "No read permission for directory: " + directory);
    }

    List<String> names = new ArrayList<>();
    try (DirectoryStream<Path> entries = Files.newDirectoryStream(directory)) {
        for (Path entry : entries) {
            names.add(entry.getFileName().toString());
        }
        return names;
    } catch (NotDirectoryException ex) {
        throw new IllegalArgumentException("Path is not a directory.", ex);
    } catch (AccessDeniedException ex) {
        throw new IllegalArgumentException("No permission to list directory.", ex);
    } catch (IOException ex) {
        throw new IllegalArgumentException("Unable to read directory.", ex);
    }
}
~~~

`DirectoryStream` is closed with try-with-resources to release resources after traversal.

On some filesystems, directory listing also depends on search/traverse permissions on the directory and its parent directories. Therefore, `isReadable()` is only a preliminary check; `Files.newDirectoryStream(...)` performs the actual directory open required by the command.

## 5. Checking Output Paths

Output paths differ from input paths. The destination file might not exist yet; in that case, check the parent directory and file-creation policy.

Suppose a command exports a report to `reports/monthly.csv`. You can apply these conditions:

- The parent directory must exist and be a directory.
- The process must have permission to create files in the parent directory.
- If the destination file already exists, it must be a regular file and writable.
- If existence cannot be determined due to metadata access errors, reject processing and report clearly.

~~~java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.InvalidPathException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public Path requireWritableTarget(String rawPath) {
    if (rawPath == null || rawPath.isBlank()) {
        throw new IllegalArgumentException("You must provide an output path.");
    }

    final Path target;
    try {
        target = Path.of(rawPath).toAbsolutePath().normalize();
    } catch (InvalidPathException ex) {
        throw new IllegalArgumentException("Invalid output path.", ex);
    }

    Path parent = target.getParent();
    if (parent == null || !Files.isDirectory(parent)) {
        throw new IllegalArgumentException(
                "Parent directory does not exist, is not a directory, or cannot be determined: " + parent);
    }
    if (!Files.isWritable(parent)) {
        throw new IllegalArgumentException(
                "No permission to create files in directory: " + parent);
    }

    if (Files.notExists(target)) {
        return target;
    }
    if (!Files.exists(target)) {
        throw new IllegalArgumentException(
                "Unable to determine status of output path: " + target);
    }

    try {
        BasicFileAttributes attributes =
                Files.readAttributes(target, BasicFileAttributes.class);
        if (!attributes.isRegularFile()) {
            throw new IllegalArgumentException(
                    "Output path already exists and is not a regular file: " + target);
        }
        if (!Files.isWritable(target)) {
            throw new IllegalArgumentException(
                    "No write permission for existing file: " + target);
        }
        return target;
    } catch (AccessDeniedException ex) {
        throw new IllegalArgumentException(
                "No permission to inspect output file: " + target, ex);
    } catch (IOException ex) {
        throw new IllegalArgumentException(
                "Unable to inspect output file: " + target, ex);
    }
}
~~~

`Files.exists()` and `Files.notExists()` are not strict logical opposites. When the filesystem cannot determine status, both may return `false`. Hence, the code above only treats a path as definitely absent when `notExists()` returns `true`; if both return `false`, the command stops rather than assuming it can create the file.

### Performing the Actual Write

After validation, the application must still open or create the file and handle `IOException`:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public void writeReport(Path target, String content) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            target,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        writer.write(content);
    }
}
~~~

Combining `CREATE` and `TRUNCATE_EXISTING` creates the file if absent, or erases existing content before writing if the file already exists. This is an overwrite policy; if the command must not overwrite, use `CREATE_NEW` so the operation fails when the target already exists. Document this policy in command help and only write after user confirmation if the operation can cause data loss.

## 6. Understanding Filesystem Permissions

`Files.isReadable`, `Files.isWritable`, and `Files.isExecutable` check effective permissions the JVM can determine for the current process:

| API | Meaning | Usage Example |
|---|---|---|
| `Files.isReadable(path)` | Target can be opened for reading according to current check | Source file to import; directory to list |
| `Files.isWritable(path)` | Target can be opened for writing according to current check | Existing destination file; parent directory for file creation |
| `Files.isExecutable(path)` | Target can be executed or accessed per filesystem execute permission | Script or program to execute |

These checks do not inspect POSIX permission bits alone. Depending on the filesystem and operating system, results may depend on ACLs, the privileges of the account running the JVM, mount options, containers, and other access-control mechanisms.

Do not read permission bits manually and conclude the user can perform an operation. On Unix systems, read access might be granted via groups or ACLs; on Windows, access can be governed by ACLs rather than POSIX bit sets.

### File Permissions vs. Directory Permissions

To read a file, a process needs access to the file and traverse permissions on parent directories. To create a new file, a process typically needs write and traverse permissions on the parent directory. To list a directory, a process needs permission to open the directory and read its entry list. Consequently, inspecting only the leaf file without considering parent directories may be insufficient to explain errors.

If deeper diagnostics on a POSIX filesystem are needed, you can read permissions with `Files.getPosixFilePermissions(path)`. That API is not supported on every filesystem, so do not use it as a cross-platform accessibility check. For cross-platform CLI applications, prefer `Files` APIs and handle actual I/O errors.

## 7. Distinguishing Regular Files, Directories, and Symbolic Links

A path can point to different kinds of items. Common type-checking methods:

| API | Result |
|---|---|
| `Files.isRegularFile(path)` | Item is considered a regular file |
| `Files.isDirectory(path)` | Item is considered a directory |
| `Files.isSymbolicLink(path)` | The target item itself is a symbolic link |
| `Files.readAttributes(path, BasicFileAttributes.class)` | Reads attributes such as regular file, directory, symbolic link, and modification times |

By default, many attribute checks follow symbolic links to inspect the link's final target. For example, a symbolic link pointing to a regular file causes `Files.isRegularFile(link)` to return `true`, while `Files.isSymbolicLink(link)` also returns `true`.

If the application needs to inspect the link itself rather than its target, use `LinkOption.NOFOLLOW_LINKS`:

~~~java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

BasicFileAttributes attributes = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);

if (attributes.isSymbolicLink()) {
    throw new IllegalArgumentException("Symbolic links are not accepted.");
}
~~~

Whether to accept symbolic links depends on the use case. A CLI managing personal files might allow links; a tool operating inside a restricted data folder or performing sensitive actions may need to reject links or verify the true destination.

## 8. Confining Paths Within an Allowed Directory

If a command may only read or write inside a root directory, never concatenate strings like `root + userInput`. A user could pass `../` to escape the directory, or use a symbolic link pointing elsewhere.

For relative paths, you can normalize and verify the result remains under root:

~~~java
Path root = configuredRoot.toRealPath();
Path candidate = root.resolve(userInput).normalize();

if (!candidate.startsWith(root)) {
    throw new IllegalArgumentException(
            "Path must remain inside the allowed data directory.");
}
~~~

`normalize()` eliminates `.` and `..` components in the path representation, while `startsWith(root)` checks path-component hierarchy rather than raw string prefix matching. For example, `/data/app-backup` is not treated as being inside `/data/app` merely because the string prefix matches.

This check alone does not address all symbolic link cases. For existing files, call `toRealPath()` and verify the real path lies under the real root. For output files that do not yet exist, verify the parent directory with `toRealPath()` under root; then still execute the file creation step and handle errors.

Do not rely solely on `normalize()` to prevent traversal in security-sensitive applications. Verify the real path, symbolic link policy, and permissions at file-open time. When race-resistant operations are needed on supported filesystems, consider APIs such as `SecureDirectoryStream`.

## 9. Organizing Validation in Spring Shell

Spring Shell integrates Bean Validation to check constraints on command parameters before invoking the target. You can use standard constraints to reject blank input:

~~~java
import jakarta.validation.constraints.NotBlank;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellMethod(key = "file inspect", value = "Inspect input file.")
public String inspect(
        @ShellOption("--path") @NotBlank String rawPath) {
    Path path = filePathService.requireReadableRegularFile(rawPath);
    return "Valid file: " + path;
}
~~~

A Spring Boot application needs a Bean Validation implementation, usually added via `spring-boot-starter-validation`. Spring Shell validates constraints before running the command target.

Example Maven dependency declaration:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
~~~

`@NotBlank` only confirms the string has content. It does not check whether the file exists, is readable, or points to a directory. Filesystem-dependent conditions should be checked in a service or a dedicated custom constraint. Even with a custom constraint, you must still handle I/O errors during the actual operation because filesystem state can change after validation.

### Assigning Responsibilities by Layer

| Layer | Responsibility |
|---|---|
| Spring Shell command | Receive options, perform basic input checks, call services, and translate errors into readable CLI messages |
| Path validation service | Parse paths, check item types, attributes, and expected permissions |
| I/O operation layer | Open, read, list, create, or write files; handle actual filesystem errors |
| Domain/application service | Enforce business rules such as allowed import file types, allowed export directories, and data limits |

Do not have a command validate once and let another service assume the file is guaranteed to exist. The layer performing I/O must always handle exceptions from the operation itself.

## 10. Filesystem Errors and Appropriate Messages

Common exceptions:

| Exception | Typical Situation | Suggested Message |
|---|---|---|
| `InvalidPathException` | String cannot be parsed as a path on the current provider | “Invalid path.” |
| `NoSuchFileException` | File or directory not found when reading attributes or opening | “Specified path was not found.” |
| `AccessDeniedException` | OS or filesystem denies the operation | “Process does not have permission to access path.” |
| `NotDirectoryException` | Command requires a directory but path is a file or other item | “Path must be a directory.” |
| `FileAlreadyExistsException` | Using `CREATE_NEW` when destination file already exists | “Destination file already exists; please choose another name.” |
| `IOException` | Other I/O, device, network, filesystem, or interrupted operation errors | “Unable to complete file operation.” |

Do not catch every exception and simply print “invalid path”. A path may be valid while the file does not exist; a file may exist while the process lacks read access; or a directory may be passed to a command that only accepts regular files. Messages that distinguish root causes help users fix input faster.

Do not expose stack traces, sensitive information, or internal server details in default output. Log full exceptions appropriately while showing actionable messages on the CLI.

## 11. Pre-Operation Checks Do Not Replace the Actual Operation

A time gap exists between calling `Files.exists`, `Files.isReadable`, or `Files.isWritable` and opening the file. During that window, the file may be deleted, replaced, have its permissions changed, or have a symbolic link altered. This race condition is known as TOCTOU (time of check to time of use).

Example:

1. Command checks `Files.isReadable(path)` and gets `true`.
2. Another process replaces the file or alters its permissions.
3. Command calls `Files.newBufferedReader(path)` and receives `AccessDeniedException` or another I/O error.

Therefore:

- Use attribute checks to provide early, understandable feedback.
- Open or create files with real I/O APIs and catch `IOException`.
- Keep the file handle/stream open during processing rather than checking and reopening unnecessarily.
- For sensitive operations, restrict symbolic links and control the parent directory.
- Never treat `Files.isReadable()` or `Files.isWritable()` as a guarantee that the subsequent operation will succeed.

## 12. Complete Command Processing Flow Example

A file import command can coordinate input validation and reading as follows:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ImportCommands {

    private final FilePathService filePathService;

    public ImportCommands(FilePathService filePathService) {
        this.filePathService = filePathService;
    }

    @ShellMethod(key = "data import", value = "Read input data file.")
    public String importData(@ShellOption("--source") String rawPath) {
        Path source = filePathService.requireReadableRegularFile(rawPath);

        try (BufferedReader reader =
                     Files.newBufferedReader(source, StandardCharsets.UTF_8)) {
            long lineCount = 0;
            while (reader.readLine() != null) {
                lineCount++;
            }
            return "Read " + lineCount + " lines from " + source;
        } catch (NoSuchFileException ex) {
            return "File no longer exists: " + source;
        } catch (AccessDeniedException ex) {
            return "No permission to read file: " + source;
        } catch (IOException ex) {
            return "Unable to read file: " + source;
        }
    }
}
~~~

This example illustrates the processing flow; in a production application, the service can throw domain errors or custom exceptions for uniform handling by commands. When importing large files, stream or process line by line instead of loading the entire file into memory.

Test scenarios:

~~~text
data import --source "data/orders.csv"
data import --source "data/missing.csv"
data import --source "data"
data import --source "data/restricted.csv"
~~~

Results depend on the filesystem, operating system, privileges of the account running the app, and test directory contents. The goal is classifying every case clearly and preventing the command from attempting to read an item of the wrong type.

## 13. Path Validation Checklist

- Check for blank strings before conversion.
- Use `Path.of(...)` and handle `InvalidPathException`.
- Clarify which working directory relative paths resolve against.
- Check existence and read filesystem attributes.
- Verify the exact type: regular file or directory.
- Check permissions appropriate to the operation: read, write, list, or execute.
- Check the parent directory when creating output files.
- Decide explicitly whether to accept symbolic links.
- If confined to a root directory, verify real paths and prevent traversal.
- Perform actual I/O and handle `IOException`, without relying solely on pre-checks.
- Use error messages that distinguish causes and suggest fixes.
- Test on the operating systems and filesystems the application will support.

## 14. Practice Exercise

Build a `data` command group for importing and exporting data:

1. `data inspect --path <path>` displays the absolute path, item type, and readable status.
2. `data import --source <path>` accepts only an existing, readable regular file.
3. `data list --directory <path>` accepts only a listable directory.
4. `data export --output <path>` accepts a non-existent destination file if the parent directory is writable; if the file already exists, allow overwriting only when the user passes `--overwrite`.
5. Distinguish syntax errors, non-existent targets, access denials, wrong types, and I/O errors during execution.
6. Test a symbolic link pointing to a regular file, a symbolic link pointing to a directory, and a broken symbolic link.
7. Test relative paths, absolute paths, and paths containing spaces.
8. If the command is confined to a root directory, test inputs containing `../` and symbolic links pointing outside that directory.

Once complete, explain why pre-operation permission checks are only advisory and why commands must still catch errors when opening or writing files.

## References

- [Spring Shell 3.3 – Validation](https://docs.spring.io/spring-shell/reference/3.3/options/validation.html): Bean Validation on command parameters and validation timing before invoking the target.
- [Spring Shell 3.3 – Types](https://docs.spring.io/spring-shell/reference/3.3/options/types.html): how Spring Shell handles supported option data types.
- [Java SE 21 – Files API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): checking existence, file types, permissions, and performing I/O operations.
- [Java SE 21 – Path API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Path.html): creating, normalizing, resolving, and comparing paths.
- [Java SE 21 – BasicFileAttributes API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): basic attributes of files and directories.
