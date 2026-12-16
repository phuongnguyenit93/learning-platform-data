# Lifecycle from Creating, Reading, and Updating to Deleting File Data

An application only truly persists data when that data survives after the process terminates or the machine restarts. For file persistence in Java, the basic lifecycle comprises four operations: creating a file to write new data, reading and validating stored data, updating existing data, and deleting data when it is no longer needed.

Java provides two foundational APIs for this work:

- **Path** represents a path to a file or directory. It describes a location and does not perform read or write operations itself.
- **Files** provides operations to create directories, create files, read, write, copy, move, and delete.

Examples in this lesson use Java 11 or later for **Path.of**, **Files.readString**, and **Files.writeString**. The principles of paths, lifecycle, and error handling still apply when using equivalent APIs in older Java versions.

## 1. Lifecycle Model of a Data File

A data file typically progresses through the following sequence of states:

1. **Nonexistent:** the application has not saved the record yet.
2. **Created:** the path and file have been created; content may still be incomplete.
3. **Validly written:** content has been written in a format the application understands.
4. **In use:** the application reads or updates the record.
5. **Deleted:** the filename no longer exists in the directory.

Do not equate creating a file with successfully saving data. A process can be killed mid-write, leaving the file existing with only partial content. Therefore, the application needs to define a record format, validate data after reading, and have a safe update strategy.

For example, an application storing user profiles might organize data as follows:

~~~text
data/
└── records/
    ├── user-1001.properties
    ├── user-1002.properties
    └── user-1003.properties
~~~

Each file stores one record. This layout makes finding, backing up, and deleting individual records straightforward. If the application needs multi-criteria queries or multi-record updates in a single transaction, file storage can become complex; in that case, consider a more suitable storage mechanism.

A simple record format can use key-value pairs:

~~~properties
version=1
id=user-1001
name=Nguyen Van An
status=ACTIVE
~~~

The examples use **java.util.Properties** to illustrate reading and writing this format. For more complex data, you can use JSON, CSV, or a binary format with a dedicated library. Whichever format is chosen, the application should explicitly specify version, character encoding, required fields, and how invalid data is handled.

## 2. Preparing Paths and Directory Structure

Group data paths under a root directory managed by the application. Use **resolve** to join path components instead of concatenating strings with slashes; this style adapts to the operating system's path rules.

~~~java
import java.nio.file.Path;

Path dataRoot = Path.of("data").toAbsolutePath().normalize();
Path recordsDir = dataRoot.resolve("records");
Path recordFile = recordsDir.resolve("user-1001.properties");
~~~

**normalize()** removes syntactically redundant path elements, such as **.** and certain **..** pairs. It does not check whether the file exists, nor does it prevent traversing symbolic links by itself.

If a filename is constructed from user input, validate that value before placing it in a path. The example below only accepts record IDs consisting of ASCII letters, digits, underscores, and hyphens:

~~~java
import java.nio.file.Path;

static Path recordPath(Path dataRoot, String id) {
    if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Invalid record ID");
    }

    Path root = dataRoot.toAbsolutePath().normalize();
    Path file = root.resolve("records")
                    .resolve(id + ".properties")
                    .normalize();

    if (!file.startsWith(root)) {
        throw new IllegalArgumentException("Path is outside data directory");
    }
    return file;
}
~~~

Checking **startsWith** detects paths escaping the root directory via **..** components. This is a lexical path check; if the data directory can be modified by others or may contain untrusted symbolic links, the application must also enforce directory permissions and inspect links according to its security policy.

Before creating a child file, create its parent directory. **Files.createDirectories** creates missing directories as well and does not throw an error simply because the target directory already exists:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = recordPath(dataRoot, "user-1001");
Files.createDirectories(file.getParent());
~~~

Do not call **Files.exists** and then create the file assuming that check guarantees the file does not exist. Another process can create the file between the two calls. Use appropriate file-open options so the operating system handles race conditions atomically.

## 3. Creating Files and Saving New Records

Two tasks should be distinguished:

- Creating directories to hold data using **Files.createDirectories**.
- Creating a file and writing content using **Files.createFile**, **Files.write**, or **Files.writeString**.

If you need to create an empty file, use **Files.createFile**. This throws **FileAlreadyExistsException** if the file already exists. If you need to create and write content in one operation, use **CREATE_NEW** to avoid accidentally overwriting an existing record.

~~~java
import java.io.IOException;
import java.io.StringWriter;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Properties;

static void createRecord(Path file, String id, String name) throws IOException {
    Files.createDirectories(file.getParent());

    Properties record = new Properties();
    record.setProperty("version", "1");
    record.setProperty("id", id);
    record.setProperty("name", name);
    record.setProperty("status", "ACTIVE");

    StringWriter buffer = new StringWriter();
    record.store(buffer, "User record");

    Files.writeString(
        file,
        buffer.toString(),
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE
    );
}
~~~

**CREATE_NEW** requires creating a new file and fails if the filename is already in use. This is the right choice for record creation, because a duplicate create call must not silently replace existing data.

**Properties.store(Writer, ...)** writes data through a **Writer**; when reading, use **Properties.load(Reader)** to apply matching character decoding. In the example, **Files.writeString** encodes content in UTF-8. Always specify an explicit charset so Vietnamese text does not depend on the host's default configuration.

This snippet works for basic examples. If data is critical and must survive crashes even during creation, write to a temporary file, ask the operating system to sync content down to the storage device, and then move the temporary file to the official name. Creating the official name concurrently across multiple processes still requires locking or a unified write-authorization rule.

## 4. Reading and Validating Data

For small files, **Files.readString** reads the entire content into a string. For structured files like the example, **Files.newBufferedReader** and **Properties.load** can be used:

~~~java
import java.io.IOException;
import java.io.Reader;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Properties;

static Properties readRecord(Path file, String expectedId) throws IOException {
    Properties record = new Properties();

    try (Reader reader =
             Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
        record.load(reader);
    }

    String version = record.getProperty("version");
    String id = record.getProperty("id");
    String name = record.getProperty("name");

    if (!"1".equals(version)) {
        throw new IOException("Unsupported record version");
    }
    if (!expectedId.equals(id)) {
        throw new IOException("Record ID does not match path");
    }
    if (name == null || name.isBlank()) {
        throw new IOException("Record is missing name");
    }

    return record;
}
~~~

The **try** block closes **Reader** automatically, even if parsing throws an error. After reading, the application checks version, identifier, and required fields before using the record. A file may exist yet be malformed, truncated, or contain data from an older version.

For large files, avoid loading the entire content into memory. Use **BufferedReader** to process line by line or **InputStream** to process data in chunks. If using **Files.lines**, close the **Stream** with try-with-resources:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

try (Stream<String> lines = Files.lines(file, StandardCharsets.UTF_8)) {
    lines.forEach(line -> {
        // Parse and process each line
    });
}
~~~

Do not rely on a prior **Files.exists** call to conclude that a subsequent read will succeed. The file can be deleted, renamed, or have its permissions changed right after the check. Perform the read operation and handle the exceptions it throws.

## 5. Updating Records Safely

A simple way to update is opening the existing file and overwriting it with new content. However, if the application stops mid-write, the file may hold only part of the new content. For data that needs protection, write the full new version to a temporary file in the same directory, then rename the temporary file to the primary file.

The update workflow typically includes:

1. Read the current record.
2. Validate format and business preconditions.
3. Modify data in memory.
4. Write the new version to a temporary file.
5. Call **FileChannel.force(true)** to request syncing file content and metadata.
6. Move the temporary file to the primary name using **ATOMIC_MOVE** if supported by the filesystem.
7. Clean up the temporary file if the update fails.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeAtomically(Path target, String content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(
        parent,
        absoluteTarget.getFileName().toString() + ".",
        ".tmp"
    );

    boolean moved = false;
    try {
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        try {
            Files.move(
                temp,
                absoluteTarget,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException ex) {
            // This fallback does not guarantee atomicity.
            Files.move(
                temp,
                absoluteTarget,
                StandardCopyOption.REPLACE_EXISTING
            );
        }

        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

The temporary file is created in the same directory as the target file to increase the likelihood that both live on the same filesystem, which is usually required for an atomic rename. **force(true)** requests syncing the temporary file's data and metadata before replacing the main file.

**ATOMIC_MOVE** only works when the filesystem provider supports it. The fallback branch using **REPLACE_EXISTING** lets the application continue running, but no longer guarantees that readers observe either the complete old version or the complete new version. If atomicity is a strict requirement, stop and fail when unsupported instead of using a fallback. Replacement behavior when combining **ATOMIC_MOVE** also depends on the filesystem provider; test on the real deployment environment.

You can combine the helper above with **Properties** to update the name field:

~~~java
import java.io.IOException;
import java.io.StringWriter;
import java.nio.file.Path;
import java.util.Properties;

static void updateName(Path file, String expectedId, String newName)
        throws IOException {
    Properties record = readRecord(file, expectedId);
    record.setProperty("name", newName);

    StringWriter buffer = new StringWriter();
    record.store(buffer, "User record");
    writeAtomically(file, buffer.toString());
}
~~~

This method illustrates a read, modify, and rewrite operation. If multiple processes update concurrently, two processes may both read the old version and the later write will lose the earlier write's changes. In that case, an inter-process lock must cover the entire read, validate, modify, and write sequence.

## 6. Synchronizing Concurrent Multi-Process Access

Java's **FileLock** can coordinate processes that follow a shared locking convention. A common approach is using a dedicated lock file next to the data file:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path lockPath = file.resolveSibling(
    file.getFileName().toString() + ".lock"
);

try (FileChannel channel = FileChannel.open(
         lockPath,
         StandardOpenOption.CREATE,
         StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    // Read record, validate, update, and write file
    // within the same lock scope.
}
~~~

All processes writing to the same record must obey the same convention and use the same lock file. **FileLock** is usually advisory: a process that does not acquire the lock can still write if it ignores the convention. File locks also do not replace thread synchronization within the same JVM; overlapping locks inside a single JVM can throw **OverlappingFileLockException**.

Do not delete the lock file after each use. If one process holds a lock on a file and another process deletes that filename and creates a new lock file, the processes can inadvertently lock two different underlying file objects. Keep the lock filename stable for as long as processes may access the data.

## 7. Deleting Files and Cleaning Up Data

To delete a record, use **Files.deleteIfExists**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean deleteRecord(Path file) throws IOException {
    return Files.deleteIfExists(file);
}
~~~

Returning **true** indicates the file was deleted; **false** means the file did not exist at the time of the operation. To distinguish error conditions, let exceptions propagate to the caller:

- **NoSuchFileException:** the path did not exist at the time of the operation.
- **AccessDeniedException:** the process lacks required permissions or the operating system denied the operation.
- **DirectoryNotEmptyException:** the directory still contains child entries and cannot be deleted with a normal directory delete.
- **IOException:** other I/O failures; log and decide whether to retry.

To delete an entire directory tree, child files must be deleted before parent directories. You can traverse with **Files.walk** and sort paths in reverse order:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Comparator;
import java.util.stream.Stream;

static void deleteTree(Path directory) throws IOException {
    if (!Files.exists(directory)) {
        return;
    }

    try (Stream<Path> paths = Files.walk(directory)) {
        for (Path path : paths.sorted(Comparator.reverseOrder()).toList()) {
            Files.deleteIfExists(path);
        }
    }
}
~~~

This example uses **Stream.toList**, available since Java 16. On Java 11, use **collect(Collectors.toList())** instead. Only call tree deletion on directories where the application explicitly owns the scope; verify the root path before deleting to avoid wiping out-of-scope data.

Deleting a file typically only removes its name from the filesystem. It does not guarantee the data has been physically overwritten or rendered unrecoverable, especially on SSDs, journaling filesystems, or storage devices with wear-leveling. If regulatory secure deletion is required, apply policies appropriate for the storage hardware and filesystem.

## 8. Durability, Recovery, and Backups

Atomicity and durability solve two distinct problems:

- **Atomicity:** readers do not observe partial new content during file replacement, provided atomic operations are supported and all accessors follow the convention.
- **Durability:** data acknowledged as written survives power loss or sudden OS crashes.

**FileChannel.force(true)** requests syncing file content and metadata. However, the ultimate guarantee depends on the operating system, filesystem, controller, and storage device. For strict power-loss resilience, consider syncing directory metadata after renames; Java NIO does not provide a uniform cross-platform directory-sync API.

A recovery policy should answer the following questions:

- If a **.tmp** file remains after a restart, will the application ignore, inspect, or recover it?
- If the primary file cannot be read, is there a valid backup to restore from?
- How are truncated or malformed records detected?
- When upgrading formats, can the application read legacy versions or migrate them safely?

You can store a format version in each record, validate required fields, and use checksums to detect unexpected content alterations. Backups should be taken from a consistent state; if multiple processes write, coordinate with locking or use a dedicated snapshot workflow. Simply copying a file while another process is writing does not automatically yield a consistent backup.

## 9. Testing the Full Lifecycle

Test in a temporary directory so real data is never affected. A minimal lifecycle test suite should verify:

1. Creating a new record succeeds.
2. Re-creating the same record ID fails with a duplicate-file error and does not lose old data.
3. Reading back returns the exact written values, including Vietnamese characters.
4. Files with an invalid version or missing required fields are rejected.
5. After an update, subsequent reads return the new value.
6. Deleting a record succeeds; deleting again reports that the file no longer exists.
7. Two processes updating concurrently do not silently lose data when both follow the same locking mechanism.

For atomic updates, also test failures before moving the temporary file and cases where the filesystem does not support **ATOMIC_MOVE**. If the application requires high durability, test recovery workflows from temporary files, backups, and invalid records. These tests uncover real filesystem behavior bugs that memory-string-only tests cannot detect.

## 10. Principles to Maintain in Code

- Use **Path** and **resolve** to manage paths; never concatenate paths with arbitrary strings.
- Explicitly specify a charset, usually UTF-8, for text data.
- Use **CREATE_NEW** when creating records to avoid accidental overwrites.
- Read and validate format before using data.
- For important records, write to a temporary file and replace the primary file; understand the limits of **ATOMIC_MOVE** and **force**.
- Lock across processes if multiple processes can run read-modify-write cycles concurrently.
- Close streams, readers, writers, and channels with try-with-resources.
- Handle exceptions with business meaning; log sufficient path and operation context while avoiding sensitive data in logs.
- Back up from consistent states and maintain verified copy-validation and restore procedures.
- Test both happy paths and missing files, corrupted files, denied permissions, and mid-update failures.

When designing a file lifecycle, treat every write as a state transition that must be validated and recoverable. This mindset keeps Java file persistence orderly, avoids accidental overwrites, and reduces the risk of data loss when failures occur.
