# Distinguishing Prior Existence Checks from Handling Actual Operation Results

When working with files in Java, a question frequently arises before reading, writing, creating, or deleting: does this path currently exist? Methods such as **Files.exists**, **Files.notExists**, **Files.isReadable**, and **Files.isWritable** help observe the state of a path, but their results only reflect what Java can determine at the moment of the check.

Between checking and acting, a file can be created, deleted, renamed, have its permissions changed, or be replaced with a symbolic link by another process. Thus, checking beforehand cannot guarantee the subsequent operation will succeed. For persistent data storage, applications should choose APIs that directly express business conditions, perform the operation, and handle the result or exception returned by that operation.

This lesson falls within **DATA_PERSISTENCE_FILE_PERSISTENCE**: storage design with **Path**, **Files**, record formats, and directory organization in Java. Distinguishing between observable state and actual operation outcomes helps prevent overwrites, properly identify storage errors, and protect data when multiple processes operate concurrently.

## 1. Two Different Kinds of Questions

When an application calls a check API, it asks about the state the provider can observe at that moment. When an application calls a read, write, create, or delete API, it asks the filesystem to perform an action.

| Question | Commonly Used API | Meaning of Result |
|---|---|---|
| Does the path exist under default resolution? | **Files.exists** | Can be determined to exist at the time of checking |
| Can the path be confirmed not to exist? | **Files.notExists** | Confirms non-existence only when returning true |
| Can the process read the path? | **Files.isReadable** | Result of read-permission check at call time |
| Can the process write the path? | **Files.isWritable** | Result of write-permission check at call time |
| Is the content actually readable? | **Files.readString**, **Files.newInputStream** | Content is read or operation fails |
| Can a new file be created without overwriting? | **Files.createFile**, **CREATE_NEW** | File is created or conflict/storage error received |
| Can the file be deleted if it exists? | **Files.deleteIfExists** | Returns true or false, or throws an exception |

For example: **Files.isWritable(file)** returning true does not guarantee the next write succeeds. Disk space can run out, permissions can change, or the device can disconnect right after the check. Conversely, if the method returns false, the application should not conclude the file definitely does not exist; the cause could be permissions or an indeterminate state.

Treat check methods as observation tools, while the actual operation is where the application determines whether the request can succeed.

## 2. Files.exists and Files.notExists Are Not Strict Opposites

**Files.exists(path)** returns true if the path is determined to exist. The method returns false when the path does not exist or when existence cannot be determined.

**Files.notExists(path)** returns true only when the method determines the path does not exist. The method returns false if the path exists or if existence cannot be determined.

Therefore, three cases must be distinguished:

| exists(path) | notExists(path) | Interpretation |
|---|---|---|
| true | false | The path is determined to exist |
| false | true | The path is determined not to exist |
| false | false | Status cannot be determined with certainty |

Do not write logic assuming that if **exists** returns false then **notExists** must return true. When both are false, the application faces an unknown state.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

static void inspectExistence(Path path) {
    boolean exists = Files.exists(path);
    boolean notExists = Files.notExists(path);

    if (exists) {
        System.out.println("Path is determined to exist");
    } else if (notExists) {
        System.out.println("Path is determined not to exist");
    } else {
        System.out.println("Path status could not be determined");
    }
}
~~~

This example is suitable for displaying diagnostics. Do not use that result as a precondition guaranteeing a subsequent write or create operation.

## 3. Symbolic Links Change the Meaning of Existence Checks

By default, many Java NIO operations follow symbolic links to inspect the target entry. This creates an easy point of confusion: the link itself may exist while the file it points to has disappeared.

Suppose the path **current-record.dat** is a symbolic link pointing to **records/user-1001.dat**, but the target file has been deleted:

- **Files.exists(link)** typically returns false because the target entry does not exist.
- **Files.exists(link, LinkOption.NOFOLLOW_LINKS)** can return true because the symbolic link itself still exists.
- **Files.isSymbolicLink(link)** indicates the path is a symbolic link.

~~~java
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static void inspectLink(Path path) {
    boolean targetExists = Files.exists(path);
    boolean linkEntryExists = Files.exists(
        path,
        LinkOption.NOFOLLOW_LINKS
    );
    boolean isLink = Files.isSymbolicLink(path);

    System.out.println("Target exists: " + targetExists);
    System.out.println("Link entry exists: " + linkEntryExists);
    System.out.println("Is symbolic link: " + isLink);
}
~~~

If an application stores data inside a tightly controlled directory, it can stipulate that records must not be symbolic links. When checking entry type, use **Files.readAttributes** with **NOFOLLOW_LINKS** to read attributes of the path entry itself:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void inspectEntry(Path path) throws IOException {
    BasicFileAttributes attrs = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );

    if (attrs.isSymbolicLink()) {
        throw new IOException("Symbolic links are not accepted");
    }
    if (!attrs.isRegularFile()) {
        throw new IOException("Path is not a regular file");
    }
}
~~~

Reading attributes directly can throw **NoSuchFileException** or **AccessDeniedException**. That helps the caller distinguish specific errors better than simply receiving true/false from **exists**.

However, reading attributes and then opening the file are still two separate operations. If another process has permission to modify the directory, it can swap the path entry between the two operations. For critical data, restrict directory-tree modification permissions to the service account and consider **SecureDirectoryStream** when supported by the provider.

## 4. Access Permission Checks Do Not Guarantee the Next Operation Succeeds

Methods **Files.isReadable**, **Files.isWritable**, and **Files.isExecutable** check accessibility based on permissions observable by the system at call time. They return false if the corresponding permission is not confirmed or cannot be determined.

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

static void inspectAccess(Path path) {
    System.out.println("Readable: " + Files.isReadable(path));
    System.out.println("Writable: " + Files.isWritable(path));
    System.out.println("Executable: " + Files.isExecutable(path));
}
~~~

Do not use these results to conclude that the subsequent operation is guaranteed to succeed. Many factors can cause outcomes to differ:

- File or parent directory permissions were modified.
- The file was deleted or replaced after the check.
- The filesystem switched to read-only or disconnected.
- Storage space or quota was exhausted.
- The provider or operating system cannot accurately determine access rights.
- The file resides on a network drive and connectivity changed between the two operations.

For instance, a file may be reported as writable yet the write fails because the device is full. Conversely, an application may be unable to read a file due to missing permissions, which does not mean the path does not exist.

If the goal is to read data, open and read the file. If the goal is to create a new file, request new creation. If the goal is to write to an existing file, open it in a mode that does not auto-create. Handle the exceptions of the actual action.

## 5. TOCTOU: The Window Between Check and Use

TOCTOU stands for **time-of-check to time-of-use**. This bug occurs when a program checks a condition and later relies on the stale result to perform an operation.

File creation example:

~~~java
if (!Files.exists(file)) {
    Files.createFile(file);
}
~~~

The following sequence can occur:

~~~text
Process A                    Process B
-------------                -------------
Check file: missing
                             Create file successfully
Create file
Receive FileAlreadyExistsException
~~~

Process A's check does not reserve the file name. Process B can alter the path's state before A executes the create operation.

A more dangerous situation occurs when the application checks that a path lies within the data directory, and another process replaces a subdirectory with a symbolic link pointing outside. The subsequent open command may access an unintended location.

How to handle depends on the goal:

- Create a new file and forbid collisions: use **CREATE_NEW** or **Files.createFile**.
- Ensure a directory tree exists: use **Files.createDirectories**.
- Read an existing file: open directly and handle missing-file errors.
- Delete a file if present: use **Files.deleteIfExists**.
- Read or modify data in a multi-writer environment: use locking or a unified coordination mechanism spanning the entire read-modify-write sequence.

Not every operation can be collapsed into a single call. When multiple steps must be coordinated, control directory permissions, use appropriate locks, and minimize reliance on previously checked state.

## 6. Reading Files and Handling Actual Outcomes

If the application wants to read content, invoke the read operation directly. **Files.readString** suits moderately sized text files:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

static String readRecord(Path file) throws IOException {
    try {
        return Files.readString(file, StandardCharsets.UTF_8);
    } catch (NoSuchFileException ex) {
        throw new IOException("Record not found: " + file, ex);
    }
}
~~~

The example converts a missing-file error into an application-layer message while preserving the original exception as the cause. If the file is unreadable due to permissions, that error continues propagating as the corresponding exception.

If business rules treat a non-existent file as a normal result, you can return **Optional**. Ensure the parent directory has been created and verified beforehand so losing the entire storage directory is not confused with missing an individual record:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.Optional;

static Optional<String> readIfPresent(Path file) throws IOException {
    try {
        return Optional.of(Files.readString(file, StandardCharsets.UTF_8));
    } catch (NoSuchFileException ex) {
        // Treat as absent record only when the parent directory has been
        // initialized and guaranteed to exist per application configuration.
        return Optional.empty();
    }
}
~~~

**NoSuchFileException** can reflect a missing final file or a missing parent directory component. Therefore, convert this exception into **Optional.empty()** only when the application's contract guarantees the parent directory exists and a missing final file is a normal scenario. Otherwise, report a data-store structure error.

For large files, use **Files.newBufferedReader** or **Files.newInputStream** to process line by line or in chunks. Use try-with-resources to close resources on both success and failure.

## 7. Creating New Files and Handling Conflicts

If business rules require creating a new record and rejecting overwrites, use **CREATE_NEW**. This expresses the existence condition right within the file-open operation:

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void createRecord(Path file, String content) throws IOException {
    Files.createDirectories(file.getParent());

    try (BufferedWriter writer = Files.newBufferedWriter(
            file,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        writer.write(content);
    }
}
~~~

If the name is already taken, the provider throws **FileAlreadyExistsException**. You can handle this conflict separately:

~~~java
import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean createEmptyRecord(Path file) throws IOException {
    try {
        Files.createFile(file);
        return true;
    } catch (FileAlreadyExistsException ex) {
        return false;
    }
}
~~~

The function converts only duplicate-name errors into false. Other errors such as insufficient permissions, missing parent directory, or device failures are still thrown. Do not catch broad **IOException** and return false, as that erases the distinction between business conflicts and storage failures.

If you want to create a root directory and proceed if it already exists, call **Files.createDirectories** directly. There is no need to check **Files.exists** first. If a component along the path is a regular file instead of a directory, the operation will fail and the application must correct the data structure.

## 8. Writing to Existing Files and Distinguishing Open Modes

When the application intends to update an existing file, do not use auto-create options if a missing file must be an error. Open with **WRITE** without **CREATE** to require that the file already exists:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.SeekableByteChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void overwriteExisting(Path file, String content) throws IOException {
    byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

    try (SeekableByteChannel channel = Files.newByteChannel(
            file,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
    }
}
~~~

If the file does not exist, opening fails. If it exists, the old content is truncated before writing. This is a direct write, which can leave incomplete content if the process stops mid-way. For critical records, write a temporary file and replace according to a tested atomic policy.

If the application wants to append, use **APPEND** with **CREATE** and **WRITE**. However, opening successfully does not guarantee each logical record will not interleave with another writer. Use locking or a centralized writer process when the format requires per-record integrity.

## 9. Deleting Files and Using Boolean Results

When the goal is to delete a path if it currently exists, use **Files.deleteIfExists**:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean deleteRecord(Path file) throws IOException {
    return Files.deleteIfExists(file);
}
~~~

Outcomes:

- **true**: the operation deleted the path entry.
- **false**: the path entry did not exist at the time of the operation.
- Exception: the operation could not complete, e.g., due to missing permissions, non-empty directory, or filesystem error.

There is no need to check **Files.exists** before calling **deleteIfExists**. Pre-checking does not guarantee the path remains present when deleting and introduces an extra race window.

If a directory needs to be deleted, **deleteIfExists** only deletes empty directories. To delete an entire directory tree, traverse and delete child entries first. Never ignore deletion errors because doing so can leave partial data behind when the application believes cleanup succeeded.

## 10. Reading Attributes Directly When Entry Type Is Needed

Sometimes an application needs to know not only whether a path exists, but also whether it is a regular file, directory, or symbolic link. Use **Files.readAttributes** to fetch a set of attributes in a single operation:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static String describeEntry(Path path) throws IOException {
    BasicFileAttributes attrs = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );

    if (attrs.isSymbolicLink()) {
        return "Symbolic link";
    }
    if (attrs.isDirectory()) {
        return "Directory";
    }
    if (attrs.isRegularFile()) {
        return "Regular file";
    }
    return "Other file-system entry";
}
~~~

If the path does not exist, the method throws **NoSuchFileException**. If permissions are insufficient or the provider cannot read attributes, the operation may fail with a corresponding exception. This gives the application concrete diagnostic information.

If you want attributes of the target object after following a symbolic link, omit **NOFOLLOW_LINKS**. Clearly determine whether the application cares about the link itself or the object the link points to.

## 11. Handling Exceptions by Operation Meaning

Java NIO exceptions usually provide more useful information than a boolean result. Some common types:

| Exception | Possible Causes | Appropriate Response |
|---|---|---|
| **NoSuchFileException** | File or path component did not exist at operation time | Determine whether this is an absent record or a directory structure error |
| **FileAlreadyExistsException** | Path already had an entry when operation required new creation | Return ID conflict or choose another name |
| **AccessDeniedException** | Application service account lacks required permissions | Check file permissions, parent directory, and ACLs |
| **NotDirectoryException** | A path component expected to be a directory was actually not | Report data-store structure error |
| **DirectoryNotEmptyException** | Attempted to delete a directory with child entries | Clean per policy or reject deletion |
| **AtomicMoveNotSupportedException** | Provider does not support requested atomic move | Apply defined compatibility policy |
| **FileSystemException** | Filesystem error possibly with paths and reason | Log technical details and preserve original cause |
| **IOException** | Other input/output error | Mark operation failed and perform recovery if needed |

Not every provider maps every OS error to the exact same detailed exception class. Therefore, callers should preserve the original cause, path, and operation in progress for diagnostics. Avoid logging sensitive record contents.

A contextual handling pattern:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

static void readAndHandle(Path file) {
    try {
        String content = Files.readString(file, StandardCharsets.UTF_8);
        // Pass read content to the business processing layer.
    } catch (NoSuchFileException ex) {
        // Handle missing record according to business rules.
    } catch (AccessDeniedException ex) {
        // Report data-store access permission error.
    } catch (java.io.IOException ex) {
        // Log and mark operation state as failed.
    }
}
~~~

In real applications, avoid letting a missing-file branch swallow a missing-parent-directory error if the two situations carry different business meanings.

## 12. When Should Check Methods Still Be Used?

Check methods remain useful when the genuine goal is observation or status display:

- Displaying an icon or notice if the path is currently observed to be present.
- Diagnosing permissions and attributes in an admin page.
- Listing entries before displaying them to users.
- Picking an optimization branch whose outcome does not determine the correctness of subsequent operations.
- Recording filesystem information to investigate incidents.

Even in these cases, the UI should tolerate state changing after the check. For instance, a file displayed as existing may be deleted before the user clicks open. The open operation must still handle **NoSuchFileException**.

Never use the results of **exists**, **isReadable**, or **isWritable** as proof that data has been saved, has been read completely, or will write successfully. Only the result of the operation combined with data validation allows the application to confirm business state.

## 13. Testing Unknown States and Contention

Test using temporary directories so real data is not modified. Test suites should focus on operation outcomes rather than solely asserting boolean return values of check methods.

| Scenario | How to Reproduce | Result to Verify |
|---|---|---|
| Path exists | Create file before checking | exists returns true under normal conditions |
| Path absent | Use an uncreated name | notExists can confirm non-existence |
| Cannot be determined | Use a directory without access permissions or a restricted provider | Do not interpret false as definitely absent |
| Broken symbolic link | Create a link pointing to a non-existent entry if platform supports | Distinguish target checks from checking the link itself |
| File disappears after check | Another process deletes the file between check and read | Read operation handles NoSuchFileException |
| Two processes create same name | Both call CREATE_NEW | Only one create operation succeeds |
| Permissions change | Revoke permissions before reading or writing | Actual operation reports appropriate error |
| Device or share disconnects | Disconnect during operation | Application does not report success when incomplete |
| Entry type swapped | Replace file with directory or symbolic link | Attribute validation and open operation detect mismatch |

Do not rely on sleep to trigger race conditions randomly. Use two threads or processes coordinated by latches, barriers, or synchronization signals to force them to execute in the desired order. For network filesystem tests, run against the actual share type supported by the application.

## 14. Decision Workflow When Working with a Path

You can apply this short workflow:

1. Identify the business requirement: read, create new, update, append, or delete.
2. Choose an API with matching conditions: **readString**, **newInputStream**, **CREATE_NEW**, **CREATE**, **TRUNCATE_EXISTING**, **APPEND**, **createDirectories**, or **deleteIfExists**.
3. Execute the operation directly and close resources with try-with-resources.
4. Handle specific exceptions such as name conflicts, missing files, missing permissions, or filesystem errors.
5. Validate read content or written data against the record format.
6. If multiple processes access concurrently, coordinate via locking and a consistent write convention.
7. Confirm success only after the operation and required verification steps finish.

For critical data, writing directly and receiving a single successful write still does not automatically prove durability across power loss. Combine temporary-file writing, data synchronization, atomic replacement when supported, checksums or versions, and appropriate backup mechanisms.

## 15. Principles to Maintain in Source Code

- Treat **Files.exists** and **Files.notExists** as observations, not locks or guarantees for subsequent operations.
- Remember that both returning false means the state is unknown.
- Understand symbolic link traversal and use **NOFOLLOW_LINKS** when you need to inspect the link entry itself.
- Do not treat **isReadable**, **isWritable**, or **isExecutable** as promises that the subsequent operation will succeed.
- Use direct operations to create, read, write, and delete; handle the result or exceptions of that operation itself.
- Use **CREATE_NEW** to create without overwriting and **createDirectories** to ensure a directory tree exists.
- Convert **NoSuchFileException** into a "no record" result only when the parent directory is guaranteed to exist and that case is normal.
- Preserve exception causes for diagnostics; do not conflate permission errors, device errors, and business conflicts.
- Control write permissions on the data directory to reduce TOCTOU and symbolic link replacement risks.
- With multiple writers, use locking or a unified coordination mechanism spanning the update sequence.
- Confirm a successful save only after writing and required verification steps have completed.

When observable state and operation results are clearly separated, Java code accurately reflects what the filesystem actually executed. This is the foundation for clear error handling, avoiding accidental overwrites, and protecting persistent data throughout the record lifecycle.
