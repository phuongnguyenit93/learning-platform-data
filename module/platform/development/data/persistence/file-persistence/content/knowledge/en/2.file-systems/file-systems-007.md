# Meaning of File Size and File Timestamps

When a Java application manages data using files, size and timestamps are often the first metadata inspected to decide whether a file needs to be reloaded, backed up, cleaned up, or recovered. However, these numbers are only meaningful when you understand what they measure, how the file system updates them, and in which situations they can diverge from expectations.

`Files.size(path)` returns the logical size of the file in bytes. `BasicFileAttributes` provides the size along with timestamps such as last modified time, last access time, and creation time if supported by the file system. This is useful information for observation and policy enforcement, yet it is not absolute proof of content, identity, or data durability.

In persistent storage, you must distinguish logical size from actual space occupied on the device; distinguish modification, access, and creation times from metadata change times; and understand that precision, update behavior, and interpretation of these attributes depend on the file system, operating system, and Java provider.

## 1. What Is File Metadata?

Metadata is information describing an object in a file system. Depending on the platform and file system, metadata may include:

- File size.
- Timestamps: modification, access, creation, or metadata change.
- Object type: regular file, directory, symbolic link, or other object.
- Access permissions, owner, group, and DOS/POSIX attributes.
- File identification key supplied by the file system/provider.

Java NIO provides the main classes and APIs:

| API | Role |
|---|---|
| `Path` | Represents the location of a file or directory. |
| `Files.size(Path)` | Reads the size in bytes. |
| `Files.getLastModifiedTime(Path)` | Reads the last modification time. |
| `Files.readAttributes(...)` | Reads a group of attributes in a single call. |
| `BasicFileAttributes` | Basic attributes interface, relatively platform-independent. |
| `BasicFileAttributeView` | Reads and updates certain basic attributes. |
| `FileTime` | Represents a file system timestamp. |

For example, a file `snapshot.dat` might have a size of 12,000 bytes, a last modified time of 09:30 UTC, and be a regular file. That information helps the application describe the file's state at the moment metadata was read. It does not indicate whether the payload matches the schema, whether the checksum is valid, or whether the record has been durably synced.

## 2. What Does File Size Measure?

### 2.1. Logical Size in Bytes

`Files.size(path)` returns a `long` value representing the file's size in bytes. For a regular file, this is the number of logical bytes represented by the file's content, not the number of characters and not necessarily the number of physical bytes occupied on the device.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public final class FileSizeExample {
    private FileSizeExample() {}

    public static long sizeInBytes(Path path) throws IOException {
        return Files.size(path);
    }
}
```

The return value has type `long` to support large files. Do not cast it to `int` without bounds checking, as casting can overflow or lose data. The API can also throw `IOException` if metadata cannot be read, the path is no longer valid, or the provider encounters an error.

### 2.2. Bytes Are Not Characters

The size of a text file depends on its encoding. One character can occupy one or more bytes in UTF-8. In Java, `String.length()` counts UTF-16 code units, not the number of bytes written and not always the number of Unicode code points.

Example:

```java
import java.nio.charset.StandardCharsets;

String value = "Aé中🙂";
int utf16Units = value.length();
int codePoints = value.codePointCount(0, value.length());
int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;

System.out.println("UTF-16 units = " + utf16Units);
System.out.println("Code points = " + codePoints);
System.out.println("UTF-8 bytes = " + utf8Bytes);
```

The three numbers can differ. If the application writes strings using `Files.writeString`, `OutputStreamWriter`, or `BufferedWriter`, the final size depends on the chosen encoding and the actual bytes written. If you need to cap upload or log sizes, measure the byte count after encoding or count bytes while streaming, rather than using `String.length()`.

### 2.3. Logical Size vs. Physical Space

A file with a logical size of 1 GiB does not necessarily occupy 1 GiB on the device. Common cases include:

- **Sparse files:** some logical regions have not had physical blocks allocated. When read, those empty regions are usually returned as zero bytes. Logical size can be much larger than allocated block space.
- **Compression:** the file system or storage layer may compress content so physical bytes are fewer than logical size.
- **Block allocation:** file systems allocate in blocks or clusters. Even small files may occupy at least one allocation unit.
- **Deduplication:** identical content regions may share physical data depending on storage technology.
- **Hard links:** multiple paths can point to one file object. Summing sizes per path can double-count the same data.
- **Snapshots or copy-on-write:** multiple logical versions may share blocks until modified.

`BasicFileAttributes.size()` and `Files.size()` are not portable APIs for measuring physical block usage. If business logic requires knowing the number of allocated blocks, use platform-specific APIs or file system administration tools and document the limitations of the measurement.

### 2.4. Directory Size

Do not interpret `Files.size(directory)` as the total size of child files. On many systems, that value describes the metadata of the directory object itself and may depend on how the file system stores its entry list. It is not a recursive space sum.

To calculate the total logical size of a directory tree, the application must traverse the files and sum their sizes. The result may still only be an estimate if the directory tree changes during traversal. Decide how to handle symbolic links, hard links, unreadable files, and special objects. If following symbolic links, the tree may contain loops or escape the root directory; if not following links, the result only reflects entries directly visited.

### 2.5. File Size and Volume Capacity

A single file's size does not indicate how much free space remains on the volume. Java provides `FileStore` to query space information for the file system containing a path:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

public static void printStoreSpace(Path path) throws IOException {
    FileStore store = Files.getFileStore(path);
    System.out.println("Total bytes      = " + store.getTotalSpace());
    System.out.println("Usable bytes     = " + store.getUsableSpace());
    System.out.println("Unallocated bytes= " + store.getUnallocatedSpace());
}
```

`getTotalSpace()`, `getUsableSpace()`, and `getUnallocatedSpace()` describe the file system/volume, not an attribute of the individual file. They can be affected by quotas, process permissions, snapshots, reserved blocks, or storage provider behavior. Do not treat `usableSpace` as a guarantee that the next write will succeed: available space can change immediately after checking.

## 3. Basic Timestamps

`BasicFileAttributes` defines three common timestamps. Their names look similar, yet their meanings differ.

| Attribute | Typical meaning | Notes |
|---|---|---|
| `lastModifiedTime()` | Time when file content was last modified. | Can be reset via API; precision depends on the file system. |
| `lastAccessTime()` | Time when content was last accessed. | May be disabled, delayed, or updated per file system policy. |
| `creationTime()` | Time when the file object was created if supported. | May be unsupported by the file system or substituted with another value by the provider. |

### 3.1. Last Modified Time

`lastModifiedTime` typically changes when file content is written or truncated. This timestamp is commonly used to sort log files, find old files, or decide whether data needs to be synced elsewhere.

However, this timestamp is not a version counter. Applications or users can explicitly reset it; copy operations may preserve or alter it depending on options; file systems may round timestamps; and the system clock may be adjusted. Two different content versions can even share the exact same size and `lastModifiedTime`.

### 3.2. Last Access Time

`lastAccessTime` appears suitable for finding infrequently used data, but many file systems reduce update frequency to avoid writing metadata on every read. Some configurations disable access-time updates completely; others update only under policies such as `relatime`.

Therefore, do not use `lastAccessTime` as proof that a user has or has not read data. If the application needs accurate access statistics, log access events at the application layer with a dedicated retention policy.

### 3.3. Creation Time and `ctime` Are Not the Same

`creationTime()` is the creation time of the file object if supplied by the file system/provider. On POSIX systems, the term `ctime` usually means the time when inode metadata changed, such as when permissions, owner, or other metadata were updated. `ctime` is not synonymous with file creation time.

`BasicFileAttributes` does not define a portable attribute named `ctime`. Some providers may expose platform-specific attributes, but the application must check support and never misinterpret `ctime` as creation time.

### 3.4. Directory Timestamps

For directories, `lastModifiedTime` typically changes when a direct entry is added, deleted, or renamed. Modifying the content of a child file normally updates the child file's metadata, not necessarily the parent directory's modification time.

Consequently, checking a directory's timestamp is insufficient to detect all changes in a directory tree. To detect changes recursively, monitor individual objects, use an appropriate notification mechanism, or rescan the tree according to policy.

## 4. Reading Metadata with Java NIO

### 4.1. Reading an Attribute Group with BasicFileAttributes

`Files.readAttributes` allows reading multiple basic attributes in a single call:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public final class FileMetadataExample {
    private FileMetadataExample() {}

    public static void inspect(Path path) throws IOException {
        BasicFileAttributes attrs = Files.readAttributes(
                path,
                BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);

        System.out.println("Size: " + attrs.size() + " bytes");
        System.out.println("Regular file: " + attrs.isRegularFile());
        System.out.println("Directory: " + attrs.isDirectory());
        System.out.println("Symbolic link: " + attrs.isSymbolicLink());
        System.out.println("Other: " + attrs.isOther());
        System.out.println("Modified: " + attrs.lastModifiedTime());
        System.out.println("Accessed: " + attrs.lastAccessTime());
        System.out.println("Created: " + attrs.creationTime());
        System.out.println("File key: " + attrs.fileKey());
    }
}
```

`BasicFileAttributes` also provides `isRegularFile()`, `isDirectory()`, `isSymbolicLink()`, and `isOther()` to distinguish object types. Do not assume every path is a regular file.

`fileKey()` is an identification value supplied by the provider if available. This value can be `null`, is meaningful only within a given provider/file system scope, and should not be stored long-term as a global ID. After deleting and recreating a file with the same name, the new object can have a different file key.

### 4.2. Deciding Whether to Follow Symbolic Links

Many Java APIs follow symbolic links by default. For example, `Files.size(path)` and `Files.getLastModifiedTime(path)` read the target object the link points to by default. With `readAttributes`, you can pass `LinkOption.NOFOLLOW_LINKS` to read attributes of the trailing link itself.

This behavior matters when traversing user-supplied data. If the application needs to inspect the link object rather than the target object, use `NOFOLLOW_LINKS` and check `isSymbolicLink()`. However, this option only controls link handling at the final path component; parent directory components still need to be protected by the application's permission model and directory structure.

### 4.3. Formatting Timestamps

`FileTime` represents time independently of display time zone. You can convert it to `Instant` to format in UTC:

```java
import java.nio.file.attribute.FileTime;
import java.time.Instant;
import java.time.format.DateTimeFormatter;

public static String toUtc(FileTime fileTime) {
    Instant instant = fileTime.toInstant();
    return DateTimeFormatter.ISO_INSTANT.format(instant);
}
```

When logging or exchanging metadata across machines, UTC avoids ambiguity caused by time zones and daylight saving time. If a UI needs to display local time, convert `Instant` to `ZonedDateTime` with the chosen time zone. Do not turn a timestamp into a local-time string and use that string as a comparison key.

## 5. Timestamp Precision and Resolution

An API may represent time down to nanoseconds, yet a file system does not necessarily store that resolution. Some file systems round to seconds, two-second intervals, or other units. Some providers support higher precision, though observed accuracy also depends on how the operating system and device store timestamps.

Two writes a few milliseconds apart may produce the exact same `lastModifiedTime`. Conversely, the system clock may be resynchronized backward, making a later timestamp smaller than an earlier one. Therefore:

- Do not use file system timestamps as unique sequence numbers.
- Do not assume `FileTime.toMillis()` preserves all precision supplied by the provider.
- When comparing, use `FileTime.compareTo()` or `toInstant()` instead of manually parsing strings.
- If commit ordering is required, store a sequence/generation number inside record contents or a manifest.
- When testing, measure the actual resolution of the target file system instead of assuming based on Java data types.

`FileTime` can represent values with high precision, but actual resolution is a property of the file system and provider. Precision represented in Java does not automatically increase the precision of metadata stored on disk.

## 6. Metadata Can Change or Be Out of Sync with Content

### 6.1. Metadata Is a Snapshot at Read Time

When an application calls `Files.size(path)` and then opens a stream to read, another process can replace or modify the file between the two operations. The size just read may no longer match the content received from the stream. This is a form of time-of-check to time-of-use (TOCTOU) race condition.

`Files.readAttributes` lets you read multiple attributes in a single call, but it does not create a file-lock transaction and does not freeze contents. To process a stable version, the application must coordinate with writers via locking, use immutable generation-based file names, or open the file object under a controlled protocol.

### 6.2. Timestamps Can Be Reset

Java allows updating the last modified time:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileTime;
import java.time.Instant;

public static void setModifiedTime(Path path, Instant instant)
        throws IOException {
    Files.setLastModifiedTime(path, FileTime.from(instant));
}
```

Updatability and precision depend on the file system. Because timestamps can be reset, they are not tamper-evident or audit-grade proof. If auditing is required, log events to an application-controlled journal with sequence numbers and appropriate protection mechanisms.

### 6.3. Metadata Caching and Network File Systems

Network file systems, external drives, virtualized volumes, and storage services may cache metadata. One client might not immediately see updates made by another client. Network errors can also cause metadata queries to fail or return stale data according to the provider's semantics.

Do not assume `Files.size` or `lastModifiedTime` is always a direct read from the physical device. If multiple machines operate concurrently, determine the storage provider's consistency model and use an appropriate synchronization protocol.

## 7. Size, Timestamps, and Data Durability

Size and timestamps are generally updated alongside writes, but when metadata is durably persisted depends on the API, operating system, and device.

With `FileChannel`, `force(false)` requests syncing updates to file content; `force(true)` requests syncing both file content and file metadata under Java's contract. If recovery depends on the new file size or metadata, consider `force(true)` rather than syncing content alone. Calling `force` does not sync parent directory metadata after a rename operation; directory metadata may require platform-specific mechanisms.

For example, an application appending records to a journal might rely on file size to find the end position. If content was requested to be synced but length metadata was not synced to the required degree, recovery assumptions based solely on size may not hold across all platforms. Designs should validate record framing and checksums instead of trusting size alone.

Similarly, a new `lastModifiedTime` does not prove data is durable. A file may show a new timestamp in the operating system's cache before all changes are written down to non-volatile storage. To publish a durable commit, design data and metadata synchronization, publish names/manifests in proper order, and test on the target environment.

## 8. Using Size and Timestamps in Common Tasks

### 8.1. Skipping Unchanged Files

A synchronization tool might store the size and `lastModifiedTime` from the previous scan to select files that need re-checking. This is a performance optimization, not a guaranteed verification. If a file's content changes while keeping the same size and timestamp due to low resolution or manual resetting, the tool can miss it.

When more reliable change detection is needed, compute a content hash or use application-managed generation/version numbers. Size and timestamp can be combined as a fast pre-filter before hashing.

### 8.2. Deleting Old Files by Expiration Policy

Retention policies often rely on `lastModifiedTime` or application-stored timestamps. Before deleting, define what "age" means: time since last content modification, creation, or last business activity. `lastAccessTime` is generally unsuitable as a primary criterion because it may not be updated.

A safe cleanup workflow should:

1. Scan only within the configured data directory.
2. Explicitly decide whether to follow symbolic links.
3. Skip files that are active or locked under the application's protocol.
4. Re-read metadata immediately before deleting to reduce the risk of acting on stale data.
5. Handle `IOException` and log errors instead of treating every error as an already-deleted file.
6. If recoverability is needed, move files to a quarantine or backup area before permanent deletion.

Re-reading metadata immediately before deletion still does not completely eliminate race conditions. For critical data, locking or a deletion-marking workflow coordinated with writers is required.

### 8.3. Enforcing Input Size Limits

Metadata can help reject files larger than a limit early, but it should not be the only protection layer. Size can change after the check, and the file can be a symbolic link pointing to another object. When reading a stream, count actual bytes and stop if the limit is exceeded:

```java
import java.io.IOException;
import java.io.InputStream;

public static long copyWithLimit(
        InputStream input,
        java.io.OutputStream output,
        long maxBytes) throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be non-negative");
    }

    byte[] buffer = new byte[8192];
    long total = 0;
    int count;
    while ((count = input.read(buffer)) != -1) {
        if (count > maxBytes - total) {
            throw new IOException("Input exceeds configured size limit");
        }
        output.write(buffer, 0, count);
        total += count;
    }
    return total;
}
```

This code counts actual bytes read and avoids overflowing past the limit. The caller must still manage closing streams, temporary files, rollback on error, and syncing data before publishing the target file.

## 9. Common Mistakes

| Wrong assumption | Why it is wrong | How to handle it |
|---|---|---|
| `Files.size` is disk space used. | It represents logical size; sparse files/compression/block allocation make physical usage differ. | Use file system-specific tools if allocated block counts are needed. |
| Directory size is the total size of child files. | Directory size describes directory metadata per provider. | Traverse the tree and sum individual files under explicit rules. |
| `String.length()` equals text file size. | Java strings and encoded bytes use different units. | Measure bytes after encoding or count while streaming. |
| `lastModifiedTime` is the commit time. | Timestamps can be reset, rounded, or not yet durable. | Store generation/sequence numbers and use sync protocols. |
| `creationTime` is always available and accurate. | File system/provider may not support it or may return a fallback value. | Check the environment and treat it as best-effort metadata. |
| `lastAccessTime` always changes after every read. | File system may disable or delay updates. | Log access events at the application layer if accuracy is needed. |
| Same size and timestamp mean same content. | Content changes can occur without changing those two attributes. | Use checksum/hash or generation numbers. |
| Reading metadata then reading the file always yields the same version. | Another writer may replace the file between the two operations. | Use locking, immutable names, or a snapshot protocol. |
| A new timestamp means data has reached the device. | Metadata may still sit in cache. | Sync according to the durability contract and test the platform. |

## 10. Checklist When Designing File Storage Applications

- [ ] Clarified whether size is measured in logical bytes or physical space.
- [ ] Avoided using `int` to hold potentially large file sizes.
- [ ] Specified encoding before calculating text data size.
- [ ] Avoided treating `Files.size(directory)` as total directory tree size.
- [ ] Explicitly defined how symbolic links and hard links are handled when traversing data.
- [ ] Distinguished `lastModifiedTime`, `lastAccessTime`, `creationTime`, and `ctime`.
- [ ] Avoided using file system timestamps as sequence numbers or integrity proof.
- [ ] Accounted for timestamp resolution, metadata caching, and clock skew.
- [ ] Handled race conditions between reading metadata and reading/writing/deleting files.
- [ ] Determined appropriate sync steps if recovery depends on metadata.
- [ ] Tested on the actual file system and storage provider.

## Conclusion

File size indicates the number of logical bytes of content, while timestamps describe milestones of object activity according to the file system's capabilities. They are useful for observation, sync scheduling, data filtering, and file lifecycle management. However, size does not represent physical space; timestamps are not transaction clocks; and readable metadata does not prove content is durable.

In Java, `Files`, `Path`, `BasicFileAttributes`, `BasicFileAttributeView`, and `FileTime` provide relatively portable metadata access. Sound designs verify object types, handle symbolic links, understand file system precision, guard against concurrent updates, and combine metadata with sequence numbers, checksums, locking, and sync workflows when data guarantees are required. Only when these limitations are factored into design and testing can an application use sizes and timestamps properly across the persistent storage lifecycle.
