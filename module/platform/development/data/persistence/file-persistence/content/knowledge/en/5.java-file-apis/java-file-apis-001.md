# Roles of File, Path, Files, and FileSystem

Java has several APIs for working with files and directories. Four commonly used types are `File`, `Path`, `Files`, and `FileSystem`. They are related but address different responsibilities: `File` is the legacy API in `java.io`, `Path` represents a path, `Files` provides operations on paths, and `FileSystem` represents a file system along with the provider that performs those operations.

When designing persistent data storage, understanding this boundary properly helps you choose the right API, handle exceptions clearly, and avoid confusing a path with an open file. Most modern Java applications should use Java NIO.2 (`Path`, `Files`, `FileSystem`) for new code, while knowing how to convert to and from `File` when integrating with legacy libraries.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module. The examples use APIs available in Java 11 and later. Some code snippets are method bodies; declare `throws IOException` or handle the corresponding exceptions when placing them in a program.

Java NIO.2 was introduced in Java 7. This lesson also uses newer convenience methods such as `Path.of`, `Files.readString`, and `Files.writeString`, so the complete examples require Java 11 or later.

## Objectives

After this lesson, you will be able to:

- Distinguish the roles of `java.io.File`, `java.nio.file.Path`, `Files`, and `FileSystem`.
- Create, combine, normalize, and convert paths using `Path`.
- Perform read, write, copy, move, delete, and attribute query operations using `Files`.
- Understand the role of a filesystem provider and the ability to work with the default file system or other file systems.
- Properly manage the lifecycle of streams, channels, and `FileSystem`.
- Choose appropriate APIs and error handling strategies for persistent storage applications.

## 1. The Big Picture

You can visualize the relationship between the APIs as follows:

```text
Path  ----------------------> describes a location within a FileSystem
  |                                      |
  |                                      v
  +-------------------------------> Files
                                         |
                                         v
                              FileSystemProvider
                                         |
                                         v
                              OS / ZIP / other provider

File (java.io) --toPath()--> Path of the default FileSystem
```

| API | Primary Role | Holds file content? |
|---|---|---|
| `java.io.File` | Legacy API describing a path name and providing some basic operations | No. |
| `java.nio.file.Path` | Value representing a path within a specific `FileSystem` | No. |
| `java.nio.file.Files` | Static operations for reading/writing, creating/deleting, copying/moving, and querying attributes | Does not hold content after an operation completes; some methods return a stream/channel that must be closed. |
| `java.nio.file.FileSystem` | Represents a file system, providing paths, roots, file stores, and supported views | Not file content; manages filesystem context and provider. |

A `Path` does not prove that a file exists. `Files` is what performs I/O operations to check or change state. When opening a file, `Files.newInputStream`, `Files.newOutputStream`, or `FileChannel.open` returns a separate resource; this resource must be closed.

## 2. `java.io.File`: The Legacy Path API

`File` has existed since the earliest versions of Java. It represents a file or directory name and provides methods such as `exists()`, `isFile()`, `isDirectory()`, `mkdir()`, `delete()`, and `listFiles()`.

```java
import java.io.File;

File directory = new File("data");
File file = new File(directory, "records.txt");

if (directory.exists() && directory.isDirectory()) {
    System.out.println(file.getAbsolutePath());
}
```

`File` is not a file handle and does not open content. A `File` object only carries path name information; to read or write bytes, legacy code usually combines it with `FileInputStream`, `FileOutputStream`, `FileReader`, or `FileWriter`.

### Limitations to Know

- Many methods return a `boolean`. When `false` is returned, the application often cannot tell whether the cause was a missing file, insufficient permissions, or another I/O error.
- `list()` and `listFiles()` can return `null` when a directory cannot be listed. The caller must handle this case.
- `mkdir()` creates only a single directory; `mkdirs()` attempts to create missing parent directories as well. Both return `boolean`, so error information is quite limited.
- `renameTo()` has platform-dependent behavior and does not provide the full options or exceptions of NIO.2.
- `File` lacks a unified API for attribute views, symbolic links, atomic move operations, and advanced path operations.

For example, the following snippet makes it difficult to distinguish the reasons an operation failed:

```java
File target = new File("data/records.txt");
if (!target.delete()) {
    System.err.println("Could not delete file");
}
```

In new code, `Files.delete(target.toPath())` is usually better because it throws typed exceptions, such as `NoSuchFileException`, `AccessDeniedException`, or `DirectoryNotEmptyException`, enabling more accurate handling and logging.

### Converting Between `File` and `Path`

`File.toPath()` creates a corresponding `Path` in the default filesystem. `Path.toFile()` converts back, but is only supported for paths belonging to the default filesystem; for other filesystems, the method may throw `UnsupportedOperationException`.

```java
import java.io.File;
import java.nio.file.Path;

File legacyFile = new File("data/records.txt");
Path path = legacyFile.toPath();

File backToFile = path.toFile();
```

This conversion is useful when a legacy library requires `File` while the storage layer of the application uses `Path` and `Files`. Avoid converting back and forth repeatedly throughout the entire codebase; keep `Path` as the primary type in new layers and convert only at the integration boundary.

## 3. `Path`: Path Representation

`Path` belongs to `java.nio.file`. It represents a sequence of name elements according to the rules of the filesystem that owns it. `Path` is immutable: operations such as `resolve`, `normalize`, and `resolveSibling` return a new `Path` without modifying the original object.

### Creating Paths

```java
import java.nio.file.Path;

Path relative = Path.of("data", "records.txt");
Path absolute = Path.of("D:/app/data/records.txt");
Path fromString = Path.of("data/records.txt");
```

Path strings can use separators according to the provider's rules. When constructing a path from separate components, `Path.of("data", "records.txt")` helps avoid manually concatenating strings with `/` or `\\`.

Relative paths are interpreted based on the process's current working directory or the context defined by the provider. Because the working directory can differ across IDEs, services, containers, and production environments, applications should obtain the data directory from configuration and construct paths from an explicit root.

### Joining Paths with `resolve`

`resolve` appends a component or sub-path onto a base path:

```java
Path dataRoot = Path.of("var", "app-data");
Path customerFile = dataRoot.resolve("customers").resolve("customer-1001.dat");
```

If the argument passed to `resolve` is an absolute path, the result is that absolute path instead of being joined onto the root. Therefore, never pass user-supplied path names directly into `resolve` without validation.

### Normalizing and Converting to an Absolute Path

`normalize()` removes redundant elements according to path syntax, such as `.` and certain `name/..` pairs:

```java
Path input = Path.of("data", "customers", "..", "records.txt");
Path normalized = input.normalize();
Path absoluteNormalized = normalized.toAbsolutePath().normalize();
```

This is lexical normalization; it does not access the filesystem and does not verify symbolic links. For example, `data/link/../records.txt` may yield a different actual target if `link` is a symbolic link. Do not use `normalize()` alone as a directory boundary protection measure.

### `toRealPath()`

`toRealPath()` asks the provider to resolve the real path. Typically it requires the target to exist, removes redundant elements, follows symbolic links by default, and returns an absolute path. You can pass `LinkOption.NOFOLLOW_LINKS` if you want the provider not to follow symbolic links during resolution.

```java
Path real = Path.of("data", "records.txt").toRealPath();
```

This method can throw `IOException` if the path does not exist, lacks permissions, or cannot be resolved. It is useful for checking and recording the real location of an existing file, but it does not completely eliminate race conditions: the filesystem can still change after the call.

### Comparing and Inspecting Components

Some useful methods:

- `getFileName()` retrieves the final name element.
- `getParent()` retrieves the parent path, if any.
- `getRoot()` retrieves the root of an absolute path, if any.
- `getNameCount()` and `getName(index)` access individual name elements.
- `startsWith()` and `endsWith()` compare according to the provider's rules.
- `relativize()` constructs a relative path from one base path to another compatible path.

```java
Path file = Path.of("data", "customers", "customer-1001.dat");

System.out.println(file.getFileName()); // customer-1001.dat
System.out.println(file.getParent());   // data/customers
System.out.println(file.getNameCount());
```

Do not assume every filesystem is case-sensitive or handles Unicode identically. Name comparison and normalization behavior can depend on the provider and operating system.

### URIs and Paths

`Path.toUri()` creates a URI representing the path. `Paths.get(uri)` or `FileSystems.getFileSystem(uri)` can be used when a suitable provider is available. URIs are useful when integrating with other Java APIs, but URIs and path strings cannot be used interchangeably at will: URIs have their own escaping rules and structure.

## 4. `Files`: Operations on Files and Directories

`Files` is a utility class consisting of static methods. Most methods accept a `Path` and delegate the operation to that path's filesystem provider.

### Checking Status

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data", "records.txt");

boolean exists = Files.exists(path);
boolean regularFile = Files.isRegularFile(path);
boolean directory = Files.isDirectory(path);
boolean readable = Files.isReadable(path);
```

These check methods are convenient for display or preliminary decisions, but the result only reflects the state observed at the time of the call. `Files.exists` can return `false` if the state cannot be determined, for example due to an access permission error. The file can also be deleted or modified right after the check. When performing the primary operation, call the corresponding method directly and handle exceptions.

If you need to check for a symbolic link, use `Files.isSymbolicLink(path)`. Some attribute-checking methods accept `LinkOption.NOFOLLOW_LINKS` to request not following links.

### Creating Files and Directories

```java
Path directory = Path.of("data", "customers");
Files.createDirectories(directory);

Path file = directory.resolve("customer-1001.dat");
Files.createFile(file);
```

`createDirectories` creates any missing parent directories and does not fail merely because the directory already exists (if the existing entry is an appropriate directory). `createFile` creates a new file and fails if the name already exists; creation is performed as a filesystem operation to avoid a check-then-create pattern. Note: `createDirectory` creates only a single directory at the specified location and fails if the directory already exists.

When you need temporary files, use `Files.createTempFile` or `Files.createTempDirectory`. Place the temporary file or directory in the same filesystem as the target if you intend to use an atomic move afterward.

### Reading and Writing Text

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data", "message.txt");

Files.writeString(path, "Xin chào\n", StandardCharsets.UTF_8);
String content = Files.readString(path, StandardCharsets.UTF_8);
```

`readString` and `writeString` are suitable for small or medium text files. These convenience methods read/write the entire content as part of their contract; do not use them for very large files if you do not want to hold the entire content in memory. Always specify the charset explicitly to avoid depending on the environment's default charset.

### Streaming Reads and Writes

For large data or record-by-record processing, use streams/readers/writers and close resources with `try-with-resources`:

```java
import java.io.BufferedReader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data", "records.txt");

try (BufferedReader reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
```

`process` is a business method defined by the application. For binary data, use `Files.newInputStream` or `Files.newOutputStream`. Returned streams must be closed; otherwise, the application may leak handles, exhaust OS resources, or block rename/delete operations on some platforms.

### Copy, Move, and Delete

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

Path source = Path.of("data", "records.txt");
Path backup = Path.of("backup", "records.txt");
Files.createDirectories(backup.getParent());
Files.copy(source, backup, StandardCopyOption.REPLACE_EXISTING);

Path archived = Path.of("data", "records-previous.txt");
Files.move(source, archived, StandardCopyOption.REPLACE_EXISTING);
```

`Files.copy` can accept options such as `REPLACE_EXISTING` and `COPY_ATTRIBUTES`. Copying attributes depends on the provider; do not assume every attribute is copied accurately.

`Files.move` supports renaming or moving. `ATOMIC_MOVE` requests an atomic operation if the provider supports it; otherwise, it may throw `AtomicMoveNotSupportedException`. When using an atomic move and the target already exists, replacement behavior is implementation-dependent; `REPLACE_EXISTING` does not create a portable guarantee that every provider will replace the old file. If atomicity is a hard requirement, treat an unsupported atomic move as an error to be handled rather than automatically falling back without evaluating the risks.

`Files.delete` fails if the path does not exist or cannot be deleted. `Files.deleteIfExists` returns `false` if there is no entry to delete and `true` if deletion succeeds. Both can still throw exceptions when permissions, entry type, or filesystem state do not allow deletion.

`Files.createDirectories` is suitable when preparing a storage root because it creates any missing parent directories. If the path already exists as a regular file, the operation fails; do not treat this call as a guarantee that every existing entry is a valid directory.

## 5. `FileSystem`: File Systems and Providers

`FileSystem` represents an open/accessible file system. It provides:

- `getPath(...)` to create a `Path` belonging to that filesystem.
- `getRootDirectories()` to list root directories.
- `getFileStores()` to inspect the file stores provided by the filesystem.
- `getPathMatcher(...)` to create a path matcher using glob or regex.
- `supportedFileAttributeViews()` to inspect supported attribute views.
- `provider()` to access the `FileSystemProvider` that created the filesystem.

### Default Filesystem

Most applications use the JVM's default filesystem:

```java
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Path;

FileSystem defaultFs = FileSystems.getDefault();
Path data = defaultFs.getPath("data", "records.txt");
```

`Path.of(...)` also creates paths from the default filesystem. `FileSystems.getDefault()` is useful when you need to inspect roots, file stores, or attribute views.

### FileSystemProvider

`FileSystemProvider` is the underlying abstraction that performs operations for a type of filesystem. The default provider typically works with the operating system's filesystem. Other providers may supply ZIP/JAR filesystems or custom filesystems.

This explains why `Files` does not implement separate operations itself for Windows, Linux, or ZIP: it takes a `Path`, obtains the path's provider, and delegates the operation. Consequently, certain capabilities, attributes, and limits depend on the provider.

### Working with the ZIP Filesystem

The JDK includes a ZIP filesystem provider in the `jdk.zipfs` module on distributions that support this module. You can open a ZIP file as a `FileSystem`, then use the same `Path` and `Files` APIs to access the contents inside:

```java
import java.net.URI;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Map;

Path zip = Path.of("data", "archive.zip").toAbsolutePath();
URI zipUri = URI.create("jar:" + zip.toUri());

try (FileSystem zipFs = FileSystems.newFileSystem(zipUri, Map.of())) {
    Path entry = zipFs.getPath("/reports/summary.txt");
    if (Files.exists(entry)) {
        String text = Files.readString(entry);
        System.out.println(text);
    }
}
```

The snippet assumes the ZIP already exists and the ZIP filesystem provider is available at runtime. The `FileSystem` is closed upon exiting the `try` block; after closing, do not continue using `Path` instances belonging to that filesystem. `Files.readString(entry)` here uses the default UTF-8 charset of the Java 11 overload; if the content has a specific charset, use the overload accepting `Charset`.

Not all `Path` instances belong to the same filesystem. Do not arbitrarily combine or compare a `Path` from the default filesystem with a `Path` from a ZIP filesystem. Create sub-paths from the `FileSystem` that owns them, such as `zipFs.getPath(...)`.

## 6. Attributes, File Stores, and Entry Types

`Files` provides methods to read basic attributes such as `size`, `getLastModifiedTime`, `isDirectory`, and `readAttributes`. `FileSystem` indicates which attribute views the provider supports; some specialized attributes exist only on certain operating systems or filesystems.

```java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

Path path = Path.of("data", "records.txt");
BasicFileAttributes attrs = Files.readAttributes(
        path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);

System.out.println("Regular file: " + attrs.isRegularFile());
System.out.println("Directory: " + attrs.isDirectory());
System.out.println("Symbolic link: " + attrs.isSymbolicLink());
System.out.println("Bytes: " + attrs.size());
System.out.println("Modified: " + attrs.lastModifiedTime());
```

`NOFOLLOW_LINKS` requests reading the attributes of the symbolic link itself rather than the target object if the path is a link. If this option is omitted, the provider typically follows the link. Explicitly choose the behavior that fits your application's logic and security model.

`Files.getFileStore(path)` returns the `FileStore` containing the path. You can query its name, type, usable space, and supported attributes:

```java
var store = Files.getFileStore(path);
System.out.println("Store: " + store.name());
System.out.println("Type: " + store.type());
System.out.println("Usable bytes: " + store.getUsableSpace());
```

Usable space is only a snapshot at the time of the query; other processes can consume space immediately afterward. Do not use a space check as a guarantee that the next write will definitely succeed.

## 7. Traversing Directories with `Files`

`Files.list`, `Files.walk`, and `Files.find` return a `Stream` that must be closed. Use `try-with-resources` to release directory traversal resources:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path root = Path.of("data");

try (var paths = Files.list(root)) {
    paths.forEach(System.out::println);
}

try (var paths = Files.walk(root)) {
    paths.filter(Files::isRegularFile)
         .forEach(System.out::println);
}
```

`Files.list` traverses only one level of children; `Files.walk` traverses the directory tree to the default depth. Traversal methods do not follow symbolic links by default; if you enable the option to follow links, be careful of cycles and paths leading outside the root.

For large directory trees, avoid collecting all paths into a list if unnecessary. Processing each element in the stream reduces memory usage. If you need per-file error handling, `FileVisitor` and `Files.walkFileTree` let you decide whether to continue, skip, or stop upon encountering an error.

## 8. Exception Handling and Storage API Design

NIO.2 uses typed exceptions to describe many I/O conditions. Some common exceptions:

| Exception | Common Scenario |
|---|---|
| `NoSuchFileException` | The path or a required component does not exist. |
| `FileAlreadyExistsException` | Creating or moving to a target that already exists when replacement is not allowed. |
| `AccessDeniedException` | Insufficient permissions or the operation is denied by the system/provider. |
| `DirectoryNotEmptyException` | Deleting a directory that still contains entries. |
| `AtomicMoveNotSupportedException` | The provider does not support the requested atomic move. |
| `FileSystemException` | Filesystem error carrying path information, other file, or specific reason. |
| `IOException` | Parent class for many I/O errors. |

Do not catch all exceptions and ignore them. The storage layer should provide enough information for the caller to decide whether to retry, report a business error, restore from backup, or abort the operation. If translating an exception into a data-domain exception, preserve the original cause using a constructor that takes `cause`.

Example of a method reading data configuration:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

String readRecord(Path dataRoot, String recordName) throws IOException {
    Path fileName = Path.of(recordName);
    if (recordName.isBlank() || fileName.isAbsolute() || fileName.getRoot() != null
            || fileName.getNameCount() != 1
            || recordName.equals(".") || recordName.equals("..")) {
        throw new IllegalArgumentException("Invalid record name");
    }

    Path record = dataRoot.resolve(fileName);
    return Files.readString(record, StandardCharsets.UTF_8);
}
```

The example above restricts the input name to a single path element, appropriate when the convention is that `recordName` is just a file name. In real systems, clearly define rules for special characters, symbolic links, and access permissions. If you must protect a root directory against untrusted actors, string checks or `normalize()` alone are insufficient; you must handle symbolic links and race conditions according to the deployment model.

## 9. Which API to Choose in Which Scenario?

| Need | Recommended API | Reason |
|---|---|---|
| Integrating legacy libraries taking `File` | `File` at the integration boundary, convert via `toPath()` | Maintain compatibility with legacy APIs. |
| Building paths from configuration | `Path.of`, `resolve`, `normalize` | Decouple path manipulation from I/O. |
| Reading/writing small text | `Files.readString`, `Files.writeString` | Concise, explicit charset. |
| Reading/writing large data | `Files.newInputStream`, `newOutputStream`, reader/writer, or `FileChannel` | Streaming processing, resource control. |
| Creating data directories | `Files.createDirectories` | Creates missing parent directories as well. |
| Copy, move, delete | `Files.copy`, `Files.move`, `Files.deleteIfExists` | Clear exceptions and options. |
| Reading metadata | `Files.readAttributes`, `getFileStore` | Typed attribute queries and provider capabilities. |
| Traversing directory trees | `Files.walk` or `walkFileTree` | Supports recursion and traversal error handling. |
| Working with ZIP or custom filesystems | `FileSystem`, `FileSystems`, corresponding provider | Share the `Path`/`Files` model over other filesystems. |

A persistent data access layer typically accepts a root `Path` from configuration, constructs sub-paths using `resolve`, performs I/O through `Files` or `FileChannel`, and does not let the business layer manually concatenate path strings. This organization makes testing with temporary directories and changing storage locations possible without modifying business logic.

## 10. Common Misconceptions

### Assuming `File` Is an Open File

`File` only represents a path name. Open resources are managed by streams or channels. You must close streams/channels to release handles.

### Assuming a `Path` Already Exists

Creating a `Path` does not access the filesystem. Only operations like `Files.exists`, `readAttributes`, `newInputStream`, or `createFile` inspect or change actual state.

### Using `normalize()` to Verify Path Safety

`normalize()` only processes syntax. It does not resolve symbolic links or concurrent modifications. You must check filesystem boundaries according to an appropriate security model.

### Using `exists()` Before Opening a File as a Guarantee

State can change between the two calls. Perform the actual operation and handle that operation's exceptions.

### Forgetting to Close Streams Returned by `Files`

Methods such as `Files.list` and `Files.walk` return streams holding traversal resources. Always use `try-with-resources`; read/write streams must be closed similarly.

### Assuming All `Path` Instances Are Compatible

A `Path` belongs to a specific filesystem. Do not arbitrarily mix a default filesystem path with a ZIP filesystem path or another provider's path in a resolve/move operation.

### Treating Atomic Move as Guaranteed Everywhere

`ATOMIC_MOVE` depends on the provider and filesystem. If atomicity is critical, verify support and define behavior when it is unsupported.

## 11. Recommended Practice Workflow

When building a new file storage layer, you can proceed in this order:

1. Determine the `FileSystem` to use; typically the default filesystem.
2. Read the root directory from configuration and construct an absolute `Path` according to application conventions.
3. Construct sub-paths with `resolve`, constraining input names according to business rules.
4. Use `Files.createDirectories` to prepare directories if needed.
5. Choose the I/O API based on data type: text, binary, large data, or random access.
6. Use `try-with-resources` for streams, channels, and filesystems that have their own lifecycle.
7. Handle typed exceptions and log relative paths along with the cause.
8. Verify metadata, format, and integrity according to storage requirements.
9. Test with missing files, directories, symbolic links, missing permissions, large data, and I/O errors.

## Practice Exercise

Write a `FileRecordStore` class that takes `Path dataRoot` in its constructor. The class has methods to create directories, write a UTF-8 record, read a record, list record names, and delete a record. Use `Path.resolve` to construct paths and `Files` for I/O operations. Restrict input so each record is only a simple file name.

Next, write a small adapter for a legacy library that takes `java.io.File`; the adapter converts from `Path` to `File` at the integration boundary. Try replacing `dataRoot` with a temporary directory in tests to verify the storage layer does not depend on the process's working directory.

Finally, open a ZIP filesystem, read an entry using `Path` and `Files`, and then close the filesystem. Try reusing the `Path` after closing to observe the resource lifecycle. Note the differences between `File`, `Path`, `Files`, and `FileSystem` in each operation.
