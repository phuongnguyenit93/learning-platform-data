# File Content and File Metadata

In Java, persistent file-based data storage begins with understanding two parts that commonly go together: **file content** and **file metadata**. Content is the sequence of bytes that an application reads, writes, and interprets according to a format. Metadata describes the file within the file system, such as size, modification time, object type, and access permissions. Applications can also define their own metadata to manage record versions, identifiers, or checksums.

Properly distinguishing these parts helps programs read data accurately, detect changes, handle errors, and organize storage safely. This forms the foundation for Java NIO.2 operations with `Path`, `Files`, record formats, and directories in module `DATA_PERSISTENCE_FILE_PERSISTENCE`.

The examples use APIs available in Java 11 and later, including `Path.of`, `Files.readString`, and `Files.writeString`.

## Objectives

After this lesson, you will be able to:

- Explain how file content is stored as bytes and why knowing the format and encoding is necessary when reading data.
- Distinguish file system metadata from information embedded inside the application's data format.
- Read basic file attributes using Java NIO.2.
- Recognize the limitations of file names, extensions, timestamps, and permissions when using them as the basis for application logic.
- Choose how to organize content and metadata to fit persistent storage requirements.

## 1. Files, Paths, and Content

A regular file can be viewed as a sequence of bytes managed by the file system. The application decides how to interpret that byte sequence. For instance, the same sequence of bytes might be read as UTF-8 text, a PNG image, compressed data, or a custom record format designed by the application.

In Java NIO.2, `Path` represents a **path** to an object in the file system; `Path` itself does not contain file contents. `Files` provides operations to read, write, copy, move, and query attributes of the referenced object. Relative paths also depend on the process's current working directory, so applications should explicitly configure their data directory rather than assuming every runtime environment shares the same working directory.

```java
import java.nio.file.Path;

Path dataDirectory = Path.of("data");
Path recordFile = dataDirectory.resolve("records.txt");
```

`recordFile` only describes the intended location of the file. To know whether that object exists, whether it is a regular file, or how many bytes it contains, the program must perform the corresponding I/O operation. Between checking the path and opening the file, the file system state can still change.

### Text Content and Binary Content

Bytes do not inherently carry text semantics. When converting bytes to characters, the program needs to know the character encoding. If a file is written in UTF-8 but read with a different charset, Vietnamese characters may be corrupted or fail to decode.

For text files, specify the charset explicitly:

```java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data", "records.txt");

try (BufferedReader reader = Files.newBufferedReader(
        path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        System.out.println(line);
    }
}
```

For small files, `Files.readString(path, StandardCharsets.UTF_8)` or `Files.readAllBytes(path)` can be convenient. Avoid loading an entire large file into memory: use `InputStream`, `BufferedInputStream`, `Reader`, or `BufferedReader` to process in chunks. Streaming also helps bound memory usage and detect I/O errors during processing.

Binary files need to be handled as bytes rather than arbitrarily converted to strings:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path image = Path.of("data", "photo.bin");
byte[] buffer = new byte[8192];

try (InputStream input = Files.newInputStream(image)) {
    int count;
    while ((count = input.read(buffer)) != -1) {
        // Process buffer[0..count), e.g. write to another destination.
    }
}
```

### Data Formats Embedded in Content

The file system does not understand the application's business structure. If an application stores a list of transactions, the file content may consist of multiple JSON Lines records, CSV, delimited text, or a custom binary format. The program must define parsing rules, field order, encoding, format version, and how to handle malformed records.

A custom binary format might have a structure like this:

```text
+----------------+----------------+----------------+----------------+
| Magic number   | Format version | Payload length | Checksum       |
+----------------+----------------+----------------+----------------+
| Payload: encoded records                                        ... |
+---------------------------------------------------------------------+
```

The magic number helps identify the format; the version allows changing the structure over time; payload length supports checking data boundaries; and the checksum helps detect certain forms of content corruption. These fields are **part of the file content**, because they are written into the byte sequence and defined by the application. They are not attributes automatically provided by the file system.

When reading a structured format, validate the length and version before allocating memory or parsing the payload. Never trust a length read from a file without checking reasonable bounds. A file with a valid size at the file system level can still contain malformed data or data crafted intentionally to make the application consume excessive resources.

## 2. File System Metadata

Metadata describes an object managed by the file system. Depending on the operating system and `FileSystem` provider, metadata may include:

| Attribute | Meaning and notes |
|---|---|
| Name and path | Name location of the object in the directory tree; paths can change when moved or renamed. |
| Size | Byte count of the file; often useful for estimating capacity, but does not prove content correctness. |
| Creation time | Creation timestamp recorded by the file system if supported by the provider; if unsupported, the value may equal modification time. |
| Modification time | Content modification timestamp recorded by the file system; precision and update behavior depend on the system. |
| Access time | Most recent access time if supported and if system policy allows updates. |
| Object type | Regular file, directory, symbolic link, or other object type. |
| Permissions and owner | Specifies who can read, write, or execute; the permission model is platform-dependent. |
| Internal identifier | Some providers supply an object identification key; the value may not exist or may not be stable long-term. |

Java NIO.2 provides `BasicFileAttributes` to read the basic attribute group:

The following snippet is the body of a method declaring `throws IOException` or having corresponding exception handling.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

Path path = Path.of("data", "records.txt");

BasicFileAttributes attributes = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS);

System.out.println("Regular file: " + attributes.isRegularFile());
System.out.println("Directory: " + attributes.isDirectory());
System.out.println("Symbolic link: " + attributes.isSymbolicLink());
System.out.println("Size: " + attributes.size() + " bytes");
System.out.println("Created: " + attributes.creationTime());
System.out.println("Modified: " + attributes.lastModifiedTime());
System.out.println("Accessed: " + attributes.lastAccessTime());
System.out.println("File key: " + attributes.fileKey());
```

`Files.readAttributes` performs a real query and can throw `IOException` if the path does not exist, permissions are insufficient, or an I/O error occurs. In the example, `NOFOLLOW_LINKS` requests reading the attributes of the symbolic link itself if the path is a link. Omitting this option usually causes the operation to follow the link and read the attributes of the target. Which option to choose depends on whether the application wants to inspect the link or the object the link points to.

Several attributes have important limitations:

- `fileKey()` may return `null`. When present, it only has provider-specific meaning; do not treat it as a stable identifier across restarts, copy operations, or different file systems.
- `creationTime()` may be synthesized or carry a different meaning if the platform does not store creation time in the way the application expects.
- `lastAccessTime()` may not be updated frequently due to performance policies or file system configuration.
- `size()` returns the byte count, not the character count, record count, or actual allocated space on the storage device.

Therefore, metadata is suitable for diagnostics and limited operational decisions; it does not by itself prove the integrity or validity of business data.

## 3. Attribute Groups and Support Levels

Beyond the basic attribute group, Java has attribute views for accessing platform-specific attributes:

| Attribute view | Example information | Portability |
|---|---|---|
| `BasicFileAttributeView` | Size, object type, timestamps, file key | Broadest; suitable for general needs. |
| `PosixFileAttributeView` | Owner, group, POSIX read/write/execute permissions | Only on systems/providers supporting POSIX. |
| `DosFileAttributeView` | Read-only, hidden, system, archive flags | Depends on whether the provider supports DOS attributes. |
| `AclFileAttributeView` | Access control list entries | Depends on the system and provider. |
| `UserDefinedFileAttributeView` | Application- or user-defined attributes | Not supported by all file systems; name and size limits depend on the provider. |

You can check support before using a view:

The following snippet must also be placed inside a method that handles or declares `IOException`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.PosixFileAttributeView;
import java.nio.file.attribute.PosixFileAttributes;

Path path = Path.of("data", "records.txt");
PosixFileAttributeView view = Files.getFileAttributeView(
        path,
        PosixFileAttributeView.class,
        LinkOption.NOFOLLOW_LINKS);

if (view != null) {
    PosixFileAttributes posix = view.readAttributes();
    System.out.println("Owner: " + posix.owner().getName());
    System.out.println("Permissions: " + posix.permissions());
} else {
    System.out.println("POSIX attributes are not supported here.");
}
```

Do not assume a program running on Windows, Linux, macOS, a network drive, or a virtual file system has the same set of attributes. Check available views and handle `IOException` or `UnsupportedOperationException` when a specific operation is unsupported.

## 4. Distinguishing System Metadata from Application Metadata

In a storage system, the term metadata is commonly used for three distinct groups of information:

1. **File system metadata:** size, modification time, access permissions, object type. The operating system or provider manages this group.
2. **File format metadata:** magic number, schema version, record count, checksum, or index encoded inside the file. The application reads and writes this group as content.
3. **Application business metadata:** data owner ID, processing status, logical version, data source, or business timestamp. This information may be stored in a header, in individual records, in a sidecar file, or in a database.

For example, `lastModifiedTime` indicates the modification time recorded by the file system, whereas `updatedAt` in a JSON record may represent the business time an order was updated. The two values can differ: an application may copy a file, restore a backup, or adjust metadata without changing the business timestamp inside the content.

If application metadata is stored in a sidecar file, such as `records.dat` and `records.dat.meta`, define how the two files are kept consistent. Atomically replacing each file individually does not automatically form an atomic transaction for the pair. If content and metadata must always match, consider placing them in the same container format, using a versioned manifest, or using an appropriate transactional mechanism.

## 5. File Types and Extensions Do Not Verify Content

Names such as `records.json` are helpful conventions for humans and tools, but an extension does not prove the bytes inside are valid JSON. Similarly, a MIME type is not absolute proof of a file's origin or safety.

Java provides `Files.probeContentType(path)` to query the provider or content-type detection mechanism:

The example assumes `path` has been initialized and the enclosing method declares `throws IOException`.

```java
String contentType = Files.probeContentType(path);
if (contentType == null) {
    System.out.println("Unable to determine content type");
} else {
    System.out.println("Content type: " + contentType);
}
```

The result may be `null`, and detection depends on the platform, configuration, or extension. The application must still parse content according to the expected format, enforce size limits, and handle malformed data. Do not use a sender-supplied file name or MIME type as the sole validation mechanism.

## 6. Timestamps, Size, and Integrity

Size and timestamps are convenient for listing files, displaying information, or deciding whether a copy needs to be reloaded. However, two files with the same size and modification time can still contain different bytes. Timestamps can be altered, rounded to the file system's resolution, or preserved during copying.

When you need to verify that content has not changed, compute a hash over the actual bytes, such as SHA-256, and compare it with a trusted value stored in an appropriate place. A hash only detects discrepancies when the reference value is protected; if an attacker can replace both the file and its accompanying checksum, a checksum alone does not prove data authenticity. For origin authentication requirements, a signature or MAC mechanism and proper key management are needed.

When updating an important file, a common workflow is to write the new content to a temporary file in the same directory, verify the written data, and then move the temporary file to the target name. Java supports requesting an atomic move:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

Path target = Path.of("data", "records.txt").toAbsolutePath();
Path parent = target.getParent();
Path temporary = Files.createTempFile(parent, ".records-", ".tmp");

try {
    Files.writeString(
            temporary,
            "id=1001\nstatus=READY\n",
            StandardCharsets.UTF_8,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE);

    try {
        Files.move(temporary, target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
    } catch (AtomicMoveNotSupportedException ex) {
        // Use fallback only when application policy accepts
        // replacement without an atomicity guarantee.
        Files.move(temporary, target,
                StandardCopyOption.REPLACE_EXISTING);
    }
} finally {
    Files.deleteIfExists(temporary);
}
```

`ATOMIC_MOVE` depends on the capabilities of the file system and provider. If atomicity is strictly required, the application must treat `AtomicMoveNotSupportedException` as an error to handle according to policy rather than automatically accepting a fallback. The temporary file should reside on the same file system as the target file to increase the likelihood of supporting an atomic rename.

When `target` already exists, the contract of `Files.move` with `ATOMIC_MOVE` leaves replacement behavior up to the implementation: the provider may replace the old file or throw `IOException`. In this case, `REPLACE_EXISTING` does not create a portable guarantee that every provider will replace the existing file. Test the behavior on the deployment file system and define a clear policy if atomic replacement is not possible.

An atomic move primarily protects how the target name transitions from the old version to the new version when supported by the provider. It does not by itself guarantee that the data has been durably written across a power loss. For high durability requirements, consider `FileChannel.force(true)` to request flushing the file's content and metadata to the device; syncing the directory entry and post-crash guarantees still depend on the platform. Backups, restore testing, and testing on the actual deployment file system remain necessary.

## 7. Common Pitfalls When Working with Metadata

### Treating `exists` as a Guarantee That the Next Open Will Succeed

`Files.exists(path)` is useful for displaying status at the time of inspection, but the result can be `false` when status cannot be determined due to missing permissions or another error. The file can also be deleted, renamed, or replaced with a symbolic link immediately after the check. Therefore, perform the required operation directly and handle exceptions from that operation itself.

```java
try (var input = Files.newInputStream(path)) {
    // Read data.
} catch (IOException e) {
    // Handle missing file, insufficient permissions, or I/O error.
}
```

### Using `lastModifiedTime` as a Data Version

Two writes can share the same timestamp due to file system resolution. Another program can also explicitly reset the modification time. If you need to detect versions or content changes, use an application-managed version number or a content hash, depending on requirements.

### Assuming All Platforms Have Identical Permissions and Attributes

POSIX permissions, ACLs, DOS flags, and user-defined attributes are not uniformly supported. Check the capabilities of the attribute view and design explicit fallbacks. Furthermore, `Files.isReadable` or `Files.isWritable` only reflects status observed at call time; the actual operation can still fail.

### Trusting User-Supplied Paths

If the application constructs file names from input data, normalize and validate the path to prevent access outside the intended data directory. Decide clearly how to handle symbolic links, because a path that appears to be inside the root directory can still lead to another location through a link. Do not rely solely on path string comparison to make security decisions.

## 8. File Inspection Workflow in a Java Application

When accepting or recovering a data file, inspection can be structured in the following order:

1. **Determine the path** from the configured data directory and a valid file name.
2. **Check the object type** using basic attributes; decide whether symbolic links are accepted or only regular files.
3. **Check the size** before reading, applying limits appropriate to business rules and resources.
4. **Open the file with the appropriate reader:** specify the charset for text, use streams for large or binary data.
5. **Validate the internal format:** magic number, version, field lengths, record structure, and business rules.
6. **Verify integrity** with a checksum or hash if supported by the format and storage workflow.
7. **Record errors and results** with enough detail for diagnostics; do not treat observed metadata as the sole proof of validity.

These steps should be tested with empty files, large files, truncated files, invalid encodings, wrong versions, missing permissions, symbolic links, and device errors. If the application needs crash recovery, also test process termination mid-write and verify that the backup workflow can restore readable data.

## 9. Design Principles to Remember

- File content is bytes; interpreting it correctly requires knowing the encoding and format.
- `Path` specifies location, while `Files` performs operations and queries state.
- Use `BasicFileAttributes` for basic information; only use specialized attribute views after checking support.
- Extensions and MIME types are hints, not substitutes for validating the actual format.
- File system metadata, format metadata, and business metadata have different origins, lifecycles, and levels of trustworthiness.
- Do not use size or timestamps as proof of integrity; use a hash or an appropriate authentication mechanism when needed.
- For critical data, combine safe writes, concurrency handling, backups, and recovery testing according to system requirements.

## Practice Exercise

Create a Java program that takes a file path from configuration and prints its object type, size, modification time, and content type. Then open the file in UTF-8, read it line by line, and count the records. Try running it with a directory, a symbolic link, an empty file, a nonexistent file, and a file whose content is not valid UTF-8.

Next, add a `formatVersion` field to the header or to each record. Create two versions of the data file, write logic to reject unsupported versions, and verify a checksum before accepting the payload. Finally, simulate the process stopping before and after the temporary-file move step to evaluate how the application recovers state.
