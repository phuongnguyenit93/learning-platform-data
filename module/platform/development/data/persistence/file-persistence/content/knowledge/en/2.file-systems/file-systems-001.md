# Files, Directories, Paths, and Directory Entries

When an application persists data to disk, that data does not sit in an unnamed void. The operating system provides a file system to name, organize, locate, and access stored objects. The application uses paths to specify the target location; directories form a hierarchical structure; directory entries associate names with their corresponding objects; and regular files hold the contents the application needs to preserve.

In Java, the `Path` and `Files` classes in NIO.2 are the primary interface for working with paths and the file system. Understanding these concepts properly helps programs choose stable storage locations, avoid operating-system dependencies, handle errors accurately, and build reliable data-writing operations.

After this lesson, learners will be able to:

- Distinguish between files, directories, directory entries, and paths.
- Explain absolute paths, relative paths, and the working directory.
- Create, resolve, normalize, and inspect paths using `Path`.
- Create directories, read attributes, and list contents using `Files`.
- Recognize differences across file systems and common access errors.
- Organize an appropriate directory tree for persistent data in a Java application.

## 1. How Does a File System Organize Data?

A file system is the mechanism through which the operating system and storage device coordinate to manage data. It provides a namespace for applications to reference objects, naming rules, descriptive metadata for objects, and operations to read, write, create, rename, or delete.

An application that stores data using files typically works across several layers:

1. **The application** decides what data to store, how to encode it, and how to organize records.
2. **The file system API** receives paths and operation requests. In Java, most common operations reside in `Path` and `Files`.
3. **The operating system and file system** check permissions, manage names and attributes, and forward requests to the corresponding storage device or storage layer.

For example, an application may store a JSON record at `data/records/2026/12/customer-001.json`. The path name describes how to locate the record in the directory tree. The JSON content is the application's data; the `data`, `records`, `2026`, and `12` directories form the structure to manage that data.

A successful return from a write call should not be equated with every level of durability guarantee. Data may still reside in buffers of the library, operating system, or device. Techniques such as writing to a temporary file, syncing data to the device, and atomic renaming are used when higher crash-recovery guarantees are required.

## 2. Files, Directories, and Directory Entries

### 2.1. Files

A file is an object that an application can access by name in the file system. For a regular file, its content is typically viewed as a sequence of bytes. The application defines how to interpret that byte sequence: UTF-8 text, JSON, CSV, images, binary data, or a custom record format.

A file typically has attributes such as:

- Content size, usually expressed in bytes.
- Last modified timestamp.
- Access permissions or owner information, depending on the system.
- Object type and other attributes provided by the file system.

File names and extensions such as `.json`, `.log`, or `.dat` are usually application conventions. An extension may help humans recognize a format, but on its own it does not prove the file content actually conforms to that format.

### 2.2. Directories

A directory is an object used to organize named entries. A directory can contain entries pointing to files, subdirectories, or links. Directories form a hierarchical structure starting from one or more root directories, depending on the operating system and how file systems are mounted.

Example:

    data/
      records/
        2026/
          12/
            customer-001.json
            customer-002.json
      temporary/
      backup/

In this example, `data` is the root directory chosen by the application; `records`, `2026`, and `12` are subdirectories; the two JSON files store the record contents. `temporary` can hold data being prepared, and `backup` can hold copies for recovery.

Directories help partition data by type, time, scope, or identifier group. A sensible structure makes searching, backing up, inspecting, and cleaning up easier to control.

### 2.3. Directory Entries

A directory entry associates a name within a directory with a file system object. When a user sees a name like `customer-001.json`, that is the name of an entry in the directory. This entry enables the system to resolve the name and access the corresponding object.

Distinguishing a directory entry from file content is important:

- Renaming a file typically changes the directory entry name; it does not mean the application changed the byte content inside.
- Deleting a directory entry removes that name from the directory. When the data is actually reclaimed also depends on whether the object is referenced by another entry or is still open.
- An object can have multiple names via hard links on systems that support them. A symbolic link is a separate link object containing target path information.

Therefore, a path is a way of locating an object through names, not always a unique, immutable identifier of the content. If you need to compare whether two paths point to the same file, Java provides `Files.isSameFile`, provided the system can determine that.

### 2.4. Some Common Object Types

| Type | Meaning | Notes when the application works with it |
| --- | --- | --- |
| Regular file | Contains a byte sequence of data | Can be read, written, and have its size queried |
| Directory | Contains named entries | Can be listed and have child entries created |
| Symbolic link | Points to another path | May point outside the expected directory tree |
| Special object | For example, a device or pipe on some systems | Should not be treated as a regular data file by default |

Different file systems may support different sets of object types and attributes. A Java application should rely on the API and handle cases where the system does not support a specific attribute or operation.

## 3. What Is a Path?

A path is a sequence of name components used to locate an object in a file system. For example:

- `data/records/customer-001.json`
- `/var/lib/my-app/records/customer-001.json`
- `D:\my-app\data\records\customer-001.json`

Separator notation and root directory notation vary by operating system and file system provider. Therefore, in Java you should work with `Path` rather than manually concatenating strings with `/` or `\`.

### 3.1. Absolute Paths

An absolute path describes a location starting from the root of the file system or a root namespace defined by the provider. It does not need to rely on the process's current working directory to be interpreted.

For example, on Windows it might be `D:\my-app\data\records`; on Linux it might be `/var/lib/my-app/data/records`.

Absolute paths are useful when an application needs to use an explicit configured location. However, hardcoding absolute paths in source code reduces portability across machines. Data storage locations should usually be obtained from configuration, environment variables, or a data directory provided by the deployment environment.

### 3.2. Relative Paths

A relative path is interpreted relative to a reference base directory. When Java calls `Path.toAbsolutePath()` on a relative path, the process's current working directory is typically used as the starting point.

For example, if the working directory is `/opt/my-app`, the relative path `data/records` can be interpreted as `/opt/my-app/data/records`.

The working directory depends on how the application is launched. Running from an IDE, from a system service, from a container, or from another terminal can produce different results. Thus, you should not assume the working directory is always the directory containing the JAR file or the source code directory.

### 3.3. Components of a Path

A path typically consists of:

- A root component, if present.
- Intermediate directory names.
- The final entry name, usually the target file or directory name.

For the path `data/records/2026/customer-001.json`, the relative components are `data`, `records`, `2026`, and `customer-001.json`. Java lets you access the final name with `getFileName()`, the parent directory with `getParent()`, and individual components with `getName(int)`.

A `Path` can represent a path to an object that does not yet exist. Whether the object can be created is only determined when the appropriate file system operation is performed.

## 4. Working with Paths Using Java Path

`Path` belongs to the `java.nio.file` package. It represents a path according to the rules of a specific `FileSystem`. A `Path` does not itself hold file contents, and creating a `Path` does not mean the corresponding object already exists.

Since Java 11, paths can be created using `Path.of`. For older versions, `Paths.get` can be used.

    import java.nio.file.Path;

    Path relative = Path.of("data", "records", "customer-001.json");
    Path absolute = relative.toAbsolutePath();
    Path normalized = absolute.normalize();

    System.out.println("Relative: " + relative);
    System.out.println("Absolute: " + absolute);
    System.out.println("Normalized: " + normalized);

Separate arguments passed to `Path.of` are joined according to the rules of the current file system provider. This approach avoids manually handling separators.

### 4.1. resolve: Joining Paths

`resolve` appends a child path to a base path:

    Path dataRoot = Path.of("data");
    Path records = dataRoot.resolve("records");
    Path record = records.resolve("customer-001.json");

The result has a structure equivalent to `data/records/customer-001.json` on the corresponding file system. If the argument passed to `resolve` is an absolute path, the result of `resolve` is that absolute path. Therefore, `resolve` must not be treated as a way to automatically force all inputs to stay inside the root directory.

### 4.2. normalize: Lexical Normalization

`normalize()` removes redundant components such as `.` and resolves reducible name pairs containing `..` according to path rules. For example:

    Path path = Path.of("data", "records", ".", "2026", "..", "2025");
    Path normalized = path.normalize();

The normalized path can be represented as `data/records/2025`.

This is a transformation on name components. It does not access the file system to verify that the object exists, nor does it automatically resolve symbolic links. If a component is a symbolic link, syntactically collapsing `..` may not correspond to the actual traversal path through that link.

### 4.3. toAbsolutePath and toRealPath

The two methods serve different purposes:

| Method | Function | Does the object need to exist? |
| --- | --- | --- |
| `toAbsolutePath()` | Converts a relative path to an absolute one based on the working directory | No |
| `toRealPath()` | Obtains the actual path according to the file system, typically resolving symbolic links and checking the object | Yes |

`toRealPath()` can throw `IOException` if the object does not exist or cannot be accessed. When you need to preserve a trailing symbolic link, you can pass `LinkOption.NOFOLLOW_LINKS`; make sure you understand the file system provider's behavior before relying on this result for security logic.

### 4.4. Comparing and Extracting Components

Some useful methods:

- `getFileName()` retrieves the final name component.
- `getParent()` retrieves the parent path, which may return `null` if there is no parent.
- `getRoot()` retrieves the root component if the path has a root.
- `getNameCount()` returns the number of name components.
- `startsWith()` and `endsWith()` compare by path component.
- `relativize()` creates a relative path from one base path to another when the two paths are compatible.

You should not compare paths merely by string comparison and conclude that two paths point to the same object. Differences in letter case, symbolic links, mount points, or provider rules can make string comparison fail to reflect object identity. When you need to check whether two paths refer to the same file, use `Files.isSameFile` and handle any errors raised.

## 5. File System Operations with Files

`Files` is a static utility class in `java.nio.file` providing operations to create, inspect, read, write, copy, move, delete, and list objects. Most operations can fail due to an invalid path, a nonexistent object, insufficient permissions, or a changing file system state.

### 5.1. Creating Directories

`Files.createDirectory(path)` creates only the final single directory. The parent directory must already exist. `Files.createDirectories(path)` creates any missing parent directories as well.

    import java.io.IOException;
    import java.nio.file.Files;
    import java.nio.file.Path;

    Path recordsDirectory = Path.of("data", "records", "2026", "12");

    try {
        Files.createDirectories(recordsDirectory);
    } catch (IOException e) {
        System.err.println("Cannot create directory: " + e.getMessage());
        throw e;
    }

`createDirectories` is suitable when the application prepares its storage directory tree at startup. If the path already exists as a directory, the operation usually does not throw an error. If a component already exists but is not an appropriate directory, the operation fails.

### 5.2. Creating Files and Writing Content

For text data, you should explicitly specify the character encoding so results remain consistent across environments:

    import java.io.IOException;
    import java.nio.charset.StandardCharsets;
    import java.nio.file.Files;
    import java.nio.file.Path;
    import java.nio.file.StandardOpenOption;

    Path record = Path.of("data", "records", "customer-001.json");
    String json = "{\"id\":\"customer-001\",\"active\":true}";

    Files.writeString(
        record,
        json,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE
    );

`CREATE_NEW` requires creating a new file and fails if the name is already in use. This is useful when you want to avoid accidentally overwriting an existing record. If `CREATE` is used together with `TRUNCATE_EXISTING`, old content may be erased before new content is written. Choose open options matching your business semantics.

For binary data, you can use `Files.write` with a byte array or streams and channels such as `InputStream`, `OutputStream`, and `FileChannel`. When writing large data, consider streaming to avoid loading the entire content into memory.

### 5.3. Checking Objects

Commonly used methods include:

- `Files.exists(path)` checks whether the path may exist.
- `Files.notExists(path)` checks whether the path definitely does not exist.
- `Files.isRegularFile(path)` checks whether the object is a regular file.
- `Files.isDirectory(path)` checks whether the object is a directory.
- `Files.isReadable(path)` and `Files.isWritable(path)` check readability or writability at the time of inspection.

These checks are useful for displaying status or choosing a handling path, but they do not guarantee that a subsequent operation will succeed. The object can be deleted, replaced, or have its permissions changed immediately after the check. In particular, `Files.exists` can return `false` when the system cannot determine existence due to an access error; that result should not always be interpreted as "the file definitely does not exist."

For some operations, a safer approach is to perform the desired operation directly and handle the specific exception, rather than checking first and acting afterward.

### 5.4. Reading Content

For small text files, you can use `Files.readString` and specify the charset explicitly:

    String json = Files.readString(record, StandardCharsets.UTF_8);

For large files, use streams or `FileChannel` to read in chunks. Before reading, the application needs to define a reasonable size limit if the data may come from an untrusted source. Reading an entire very large file into memory can exhaust heap memory.

### 5.5. Copying, Moving, and Deleting

The corresponding operations are `Files.copy`, `Files.move`, and `Files.delete` or `Files.deleteIfExists`.

- Copying creates a new destination from the source content or object, depending on options and the file system.
- Moving typically changes the location or directory entry name. If the two locations belong to different file systems, the operation may require a different mechanism and is not necessarily atomic.
- Deleting fails if the object cannot be deleted, such as when a directory still contains child entries or permissions do not allow it.

Do not assume every operation behaves identically on all operating systems. Read the API contract, choose the appropriate options, and handle exceptions such as `NoSuchFileException`, `FileAlreadyExistsException`, `DirectoryNotEmptyException`, and `AccessDeniedException`.

## 6. Listing Directory Contents

Applications that store data across multiple files often need to list directories to find records, run maintenance tasks, or create backups.

### 6.1. Using Files.list

`Files.list(directory)` returns a `Stream<Path>` containing the direct entries in the directory. This stream does not recursively list subdirectories and must be closed after use.

    import java.io.IOException;
    import java.nio.file.Files;
    import java.nio.file.LinkOption;
    import java.nio.file.Path;
    import java.util.stream.Stream;

    Path directory = Path.of("data", "records");

    try (Stream<Path> entries = Files.list(directory)) {
        entries
            .filter(path ->
                Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS))
            .filter(path ->
                path.getFileName().toString().endsWith(".json"))
            .sorted()
            .forEach(System.out::println);
    } catch (IOException e) {
        System.err.println("Cannot list directory: " + e.getMessage());
    }

This example only retrieves regular files directly inside the directory and does not treat symbolic links as regular files. Sorting is added so the output order is stable; the raw order returned by the file system is not guaranteed.

### 6.2. Using Files.walk

`Files.walk(start)` traverses the directory tree from the starting location and returns a stream of paths. By default, the method does not follow symbolic links. If following symbolic links is enabled, the application must account for link loops and the possibility of escaping outside the expected directory tree.

    try (Stream<Path> paths = Files.walk(directory)) {
        paths
            .filter(Files::isRegularFile)
            .forEach(System.out::println);
    }

For large directory trees, consider limiting depth or using `FileVisitor` to control how each directory and file is handled. Always close the stream in a try-with-resources block to release system resources.

### 6.3. Using DirectoryStream

`DirectoryStream` allows iterating over entries in a directory and filtering by name pattern. This is a useful choice when you want to iterate entry by entry without building a stream pipeline:

    import java.nio.file.DirectoryStream;

    try (DirectoryStream<Path> entries =
             Files.newDirectoryStream(directory, "*.json")) {
        for (Path entry : entries) {
            System.out.println(entry);
        }
    }

Do not assume listing order is creation order, modification order, or name order. If the business logic requires ordering, sort explicitly by the desired criterion and handle the case where attributes change during traversal.

## 7. Reading Attributes and Identifying Files

`Files.readAttributes` can retrieve a group of attributes at once. For basic attributes, Java provides `BasicFileAttributes`:

    import java.nio.file.Files;
    import java.nio.file.Path;
    import java.nio.file.attribute.BasicFileAttributes;

    Path record = Path.of("data", "records", "customer-001.json");
    BasicFileAttributes attributes =
        Files.readAttributes(record, BasicFileAttributes.class);

    System.out.println("Is regular file: " + attributes.isRegularFile());
    System.out.println("Is directory: " + attributes.isDirectory());
    System.out.println("Size: " + attributes.size());
    System.out.println("Modified: " + attributes.lastModifiedTime());

Common attributes include object type, size, access time, modification time, creation time, and provider-supported identifier information. Not every system provides all attributes or updates them in the same way.

Attributes are read at a point in time. Another process may change the file immediately afterward. Therefore, size or modification time should not be used as the sole proof that content has been completely written or is uncorrupted. To enforce data integrity, the application may need checksums, version numbers, a validated record format, or its own verification mechanism.

When you need to compare whether two paths point to the same object, you can call:

    boolean same = Files.isSameFile(pathA, pathB);

This call may require file system access and can throw `IOException`. It also does not replace a stable business identifier. In a storage application, an application-managed record ID is usually more suitable for identifying data across renames or moves.

## 8. Organizing a Directory Tree for Persistent Data

A good directory tree should reflect how the application creates, retrieves, backs up, and recovers data. The structure should be clear enough for operations, while avoiding excessive nesting or relying on user-supplied names.

Example of a simple structure:

    application-data/
      records/
        2026/
          12/
            customer-001.json
            customer-002.json
      indexes/
      temporary/
      backups/

Purpose of the areas:

- `records` holds the application's primary data.
- Year and month directories partition the record set by time, helping bound search scope and simplify retention policies.
- `indexes` holds lookup-supporting data if the application needs it.
- `temporary` holds intermediate files while preparing a change.
- `backups` holds copies for recovery, if the deployment policy chooses to store them here.

This is only an example. For a small dataset, a single directory may suffice. For a large number of files, directories can be partitioned by ID group, date, or shard. The decision should be based on data scale, file system characteristics, access patterns, and actual operational workflows.

### 8.1. Separating Storage Location from Source Code

Do not scatter absolute paths throughout source code. Consolidate the root location into configuration, then build child paths from a normalized `Path`:

    Path storageRoot = configuredStoragePath
        .toAbsolutePath()
        .normalize();

    Path recordsDirectory = storageRoot.resolve("records");
    Path temporaryDirectory = storageRoot.resolve("temporary");

    Files.createDirectories(recordsDirectory);
    Files.createDirectories(temporaryDirectory);

This allows development, testing, and deployment environments to choose different storage directories without modifying business logic.

### 8.2. Using Stable Names

File names should be based on stable, application-managed identifiers, such as a record ID or a validated code. Avoid using display names, free-form input, or personal data directly as file names. Those values may contain special characters, separators, OS-reserved names, or information that should not be exposed in directory listings.

If you need to partition directories by ID, you can use part of a normalized ID for sharding. Ensure the path-generation rule is deterministic, reversible for lookup, and does not allow input data to dictate arbitrary paths.

### 8.3. Placing Temporary Files Near the Target File

When updating an important file, applications typically write the new content to a temporary file and then rename the temporary file to the target file. The temporary file should usually reside in the same directory as the target file to reduce the risk of the move crossing two different file systems.

Atomic renaming, when supported by the file system and provider, helps readers observe the target name in either its old state or its new state rather than a partially written target file. However, atomicity of the rename operation and durability across power loss are two separate issues. To ensure data survives crashes, the application must also consider syncing file contents, directory metadata, and platform limitations.

## 9. Errors, Concurrent Access, and Path Safety

### 9.1. Do Not Rely on a Pre-Check to Guarantee a Subsequent Operation

An error-prone pattern is:

    if (!Files.exists(record)) {
        Files.writeString(record, json);
    }

Between the check and the write, another process could create the file. This is a check-then-act (time-of-check to time-of-use) situation. If the requirement is to create only when it does not exist, use `CREATE_NEW` so the file system performs the check and creation in the same file-open operation.

Similarly, `Files.isWritable(path)` returning `true` does not guarantee that a subsequent write will succeed. Permissions, disk space, mount state, and object existence can all change.

### 9.2. Handling Exceptions by Cause

Common errors:

| Exception | Common situation |
| --- | --- |
| `NoSuchFileException` | A path component does not exist |
| `FileAlreadyExistsException` | Creating a new entry when the name is already in use |
| `AccessDeniedException` | The process lacks the necessary permissions |
| `DirectoryNotEmptyException` | Deleting a directory that still contains child entries |
| `NotDirectoryException` | An intermediate component must be a directory but is not |
| `FileSystemException` | A specific file system error, possibly including path and reason |

Many APIs declare `IOException`. The application should decide which errors can be retried, which need to be reported to operators, and which must fail the business transaction. Never catch all exceptions and ignore them, because the application might then report success even though the data was not saved.

### 9.3. Preventing Paths from Escaping the Root Directory

If part of a path comes from external input, prevent callers from using `..` or an absolute path to access outside the permitted storage area. You can start by resolving and normalizing:

    Path root = configuredStoragePath
        .toAbsolutePath()
        .normalize();

    Path candidate = root.resolve(userSuppliedName).normalize();

    if (!candidate.startsWith(root)) {
        throw new SecurityException("Path is outside the storage area");
    }

`startsWith(Path)` compares by path component, which is more appropriate than string prefix comparison. For example, the directory `/data/app` should not be considered the parent of `/data/application-secret` merely because the second string starts with the same characters.

The check above is still insufficient in all security scenarios. A component inside the directory tree could be a symbolic link pointing outside the root area; moreover, another process could alter a link after the check. For existing paths, `toRealPath()` can be used and the actual location re-checked. For new paths, verify the actual parent directory and apply platform-appropriate access restrictions, especially when untrusted actors can also write into the directory tree.

Do not accept an arbitrary path from users and use it directly for read, write, or delete operations. Instead, accept a business ID, validate the ID format, and construct the path yourself from the configured root directory.

### 9.4. Permissions and Deployment Environment

A syntactically valid path may still be inaccessible. The account running the application needs traversal permissions on parent directories and appropriate permissions on the target file or directory. In a container environment, a directory might not be mounted yet or might be mounted read-only. On a server, a partition might run out of space or switch to read-only state.

At startup, the application should verify usability of the storage directory with an appropriate real operation, log the configured path and error cause clearly, and stop or transition to a non-writable state if data persistence cannot be guaranteed.

## 10. Relationship Between Paths and Data Durability

A path indicates where to place data; it does not by itself guarantee that content is written completely, not improperly replaced, or recoverable after a crash. When designing file-based persistent storage, path management must be combined with write and recovery workflows.

A file update workflow typically involves these steps:

1. Determine the root directory and target path from configuration together with a validated record ID.
2. Create parent directories if needed.
3. Create a unique temporary file in the same directory as the target file.
4. Write the full content to the temporary file and check for write errors.
5. When high durability is required, request the operating system to sync file contents to the device via an appropriate mechanism, such as `FileChannel.force`.
6. Move the temporary file to the target name, requesting `ATOMIC_MOVE` if the platform supports it and handling the unsupported case.
7. When crash recovery across power loss is required, also evaluate syncing directory changes and the specific limitations of the operating system, file system, and device.

Not all providers support `ATOMIC_MOVE`. Atomicity may be unavailable when source and target lie on different file systems. Even when an atomic rename succeeds, that alone does not prove the data has been durably written to the device. Distinguish among:

- **Content integrity:** whether the data read back matches the expected data.
- **Update atomicity:** whether readers can observe a half-written state.
- **Crash durability:** whether the data and file name survive after the process, operating system, or device crashes.
- **Recoverability:** whether the application can detect an incomplete state and recover from a copy or log.

Backups must also be designed at both the application and operational levels. A `backups` directory on the same device can help handle some operational errors, but does not fully protect against device failure or an incident affecting the entire partition. Backups need policies for location, schedule, integrity verification, and periodic restore testing.

## 11. Comprehensive Example: Preparing Directories and Listing Records

The following example combines basic operations into a short program. The program takes a root directory from configuration, creates a directory to store records, writes a new file in UTF-8, and lists JSON files directly inside the directory.

    import java.io.IOException;
    import java.nio.charset.StandardCharsets;
    import java.nio.file.Files;
    import java.nio.file.LinkOption;
    import java.nio.file.Path;
    import java.nio.file.StandardOpenOption;
    import java.util.stream.Stream;

    public class FileCatalogExample {
        public static void main(String[] args) throws IOException {
            Path storageRoot = Path.of("application-data")
                .toAbsolutePath()
                .normalize();

            Path recordsDirectory = storageRoot.resolve("records");
            Files.createDirectories(recordsDirectory);

            String recordId = "customer-001";
            Path recordPath = recordsDirectory.resolve(recordId + ".json");
            String json = "{\"id\":\"customer-001\",\"active\":true}";

            Files.writeString(
                recordPath,
                json,
                StandardCharsets.UTF_8,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE
            );

            try (Stream<Path> entries = Files.list(recordsDirectory)) {
                entries
                    .filter(path ->
                        Files.isRegularFile(path, LinkOption.NOFOLLOW_LINKS))
                    .filter(path ->
                        path.getFileName().toString().endsWith(".json"))
                    .sorted()
                    .forEach(System.out::println);
            }
        }
    }

This code illustrates foundational operations and is not a complete storage engine. In a real application, IDs must be validated before constructing file names; duplicate-name errors must be handled according to business rules; update operations need a strategy to prevent partial writes; and critical data needs corresponding integrity checks, synchronization, backups, and recovery.

## 12. Key Principles to Remember

- Use `Path` to represent and combine paths; avoid manually concatenating strings with a specific operating system's separator.
- Distinguish relative paths from absolute paths. The working directory can change depending on how the application is launched.
- `normalize()` only normalizes name components; it does not verify that the object exists and does not automatically resolve symbolic links.
- Use `Files.createDirectories()` when you need to create the entire parent directory tree.
- Choose file-open options intentionally. `CREATE_NEW` helps avoid overwriting when creating new files; `TRUNCATE_EXISTING` can erase old content.
- Close streams and system resources using try-with-resources.
- Do not rely on the default directory listing order.
- Treat file attributes as point-in-time information; state can change immediately after reading.
- Perform the operation and handle errors rather than relying on a pre-check as a guarantee.
- Validate path inputs, symbolic links, and root directory boundaries when untrusted data is present.
- Distinguish between write success, atomicity, crash durability, and recoverability.

By mastering files, directories, directory entries, and paths, learners gain the foundation to build Java storage structures that are easy to deploy and maintain. This is also the first step toward designing atomic writes, data synchronization, cross-process locking, integrity control, and crash recovery.
