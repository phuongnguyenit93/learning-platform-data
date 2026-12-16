# Creating Directories and Files with Explicit Existence Conditions

When storing data in files in Java, the creation operation must clearly express what the application expects if the path already exists. In some cases, the application needs to create a directory if it is missing and reuse an existing one; in other cases, it must create a new file and reject if the name is already taken; and in other cases, it needs to open an existing file to replace its entire content or append data.

Java NIO provides APIs in **Path**, **Files**, and **StandardOpenOption** to express each intent. Choosing the right API and options prevents accidental data overwrites, handles multiple concurrent processes, and distinguishes configuration errors from storage errors.

This lesson falls within the scope of **DATA_PERSISTENCE_FILE_PERSISTENCE**. In a file-based data store, creating directories and files is the first step of the record lifecycle. Choices made at this step affect directory organization, record format, durable writes, inter-process locking, and recovery when the application crashes.

## 1. Define Intent Before Calling the API

Before creating a path, answer the question: if the entry already exists, what does the application want to do?

| Intent | Suitable API or Options | Behavior When Already Exists |
|---|---|---|
| Create exactly one new directory | **Files.createDirectory** | Fails with error |
| Ensure the entire directory tree exists | **Files.createDirectories** | Reuses existing directory |
| Create a new empty file | **Files.createFile** | Fails with error |
| Open a file to create new, forbid overwrite | **CREATE_NEW** | Fails with error |
| Create if missing, keep old content if present | **CREATE** and **WRITE** | Opens existing file |
| Create if missing, replace entire content | **CREATE**, **TRUNCATE_EXISTING**, and **WRITE** | Clears old content on open |
| Append only to the end of the file | **CREATE**, **APPEND**, and **WRITE** | Keeps old content and writes sequentially at the end |

No single default choice fits every situation. For instance, creating a new user record usually must reject if the record ID is already in use. Meanwhile, creating a data directory should usually be idempotent: calling it multiple times yields the same directory.

## 2. Preparing Paths with Path

Use **Path** to represent paths and **resolve** to join components. Do not concatenate directory names using an operating-system-specific separator.

~~~java
import java.nio.file.Path;

Path dataRoot = Path.of("data").toAbsolutePath().normalize();
Path recordsDir = dataRoot.resolve("records");
Path userFile = recordsDir.resolve("user-1001.properties");
~~~

**toAbsolutePath()** converts a relative path to an absolute path based on the current working directory. **normalize()** removes syntactically redundant elements such as dots and certain double-dot pairs. These methods do not create directories, do not check access permissions, and do not automatically detect symbolic links pointing outside the root directory.

If a file name comes from external data, validate the identifier before using it as a path component. A simple approach is to accept only an allowed character set for record IDs:

~~~java
static String fileNameFor(String id) {
    if (id == null || !id.matches("[A-Za-z0-9_-]{1,64}")) {
        throw new IllegalArgumentException("Invalid record ID");
    }
    return "record-" + id + ".properties";
}
~~~

Validating names reduces the risk of paths escaping the data directory and avoids many cross-OS incompatible characters. If the data directory can be modified by others, path string validation alone is still insufficient to prevent symbolic link substitution between checking and opening the file.

## 3. Creating a Single New Directory with createDirectory

**Files.createDirectory(path)** creates exactly the directory at the specified path. The parent directory must already exist. If the target path already exists, the method fails instead of silently reusing it.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path recordsDir = Path.of("data", "records");

Files.createDirectories(recordsDir.getParent());
Files.createDirectory(recordsDir);
~~~

This is the right choice when prior existence is an abnormal condition that needs to be detected. For example, an installation step needs to create a session directory with a unique name; if the name already exists, the program can generate another ID or report a conflict.

If the parent directory does not exist, a single-level creation fails with **NoSuchFileException**. Create the parent levels first or use **createDirectories** when you want to create the whole directory tree.

**createDirectory** performs the existence check and directory creation as a single filesystem operation, avoiding a check-then-create pattern. Initial attributes can be passed via **FileAttribute** arguments if the provider supports them.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.FileAttribute;
import java.nio.file.attribute.PosixFilePermissions;

Path privateDir = Path.of("data", "private");
Files.createDirectories(privateDir.getParent());

FileAttribute<?> permissions = PosixFilePermissions.asFileAttribute(
    PosixFilePermissions.fromString("rwx------")
);

Files.createDirectory(privateDir, permissions);
~~~

The POSIX permissions example only works on filesystems supporting the POSIX attribute view. An unsupported provider may throw **UnsupportedOperationException**. On Windows, design ACLs according to service accounts and deployment groups instead of assuming POSIX permission strings have the same meaning.

## 4. Ensuring a Directory Tree Exists with createDirectories

In data storage applications, the root directory and subdirectories often need to be ensured to exist before each write. **Files.createDirectories(path)** creates any missing parent directories and does not fail merely because the target directory already exists.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path recordsDir = Path.of("data", "records")
                      .toAbsolutePath()
                      .normalize();

Files.createDirectories(recordsDir);
~~~

This snippet can be called repeatedly. If the directory already exists, the method does not create a duplicate and proceeds normally. If a path component is a regular file rather than a directory, the operation fails.

A helper function can normalize the path, ensure the directory exists, and return the normalized path:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NotDirectoryException;
import java.nio.file.Path;
import java.nio.file.LinkOption;

static Path ensureDirectory(Path directory) throws IOException {
    Path absolute = directory.toAbsolutePath().normalize();
    Files.createDirectories(absolute);

    if (!Files.isDirectory(absolute, LinkOption.NOFOLLOW_LINKS)) {
        throw new NotDirectoryException(absolute.toString());
    }
    return absolute;
}
~~~

In the example, the final check does not follow symbolic links. Therefore, if the target path itself is a symbolic link pointing to a directory, the function rejects it. If application policy allows symbolic links to directories, use **Files.isDirectory(absolute)** without passing **NOFOLLOW_LINKS**. Choose a clear policy and apply it consistently.

Post-creation checks are useful to confirm the type of entry the application received, but they are not a defense against all races on untrusted directories. A process with permission to modify the directory can alter the path between operations. For critical data, only the service account should have permission to modify the data directory tree; when defense against concurrent external changes is required, consider **SecureDirectoryStream** when supported by the provider.

Note that **createDirectories** is not a multi-step transaction. If the method creates several parent directories and then encounters an error at a deeper level, the already-created directories may remain. The application must accept this partial state or have a separate cleanup procedure if business rules require it.

## 5. Creating a New Empty File with createFile

**Files.createFile(path)** creates a new empty file. If the file already exists, the method throws **FileAlreadyExistsException**. If the parent directory does not exist, the application must create the parent directory first.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path recordFile = Path.of("data", "records", "user-1001.properties");
Files.createDirectories(recordFile.getParent());

Files.createFile(recordFile);
~~~

This is suitable when you need to create an empty file for a subsequent step to write content later, or when reserving a file name is an independent operation.

Checking whether the name is taken and creating the new file are performed as an atomic operation per the API contract. Thus, if two processes simultaneously call **createFile** on the same path, only one process can succeed; the other receives a file-exists error.

However, **createFile** only creates an empty file. If the process stops after creating it but before writing content, the empty file remains. The application needs rules to identify incomplete records, such as using a temporary extension, a status field inside the record, or a workflow that writes a temporary file and then publishes the official name.

## 6. Creating and Writing Content with CREATE_NEW

When creating a new record, you often need to ensure that a record with the same ID is not overwritten. Use **CREATE_NEW** together with **WRITE** in **Files.newOutputStream** or **Files.newBufferedWriter**.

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

**CREATE_NEW** requires creating a new file and fails if the path already exists. The existence check and file creation are combined into an atomic operation, avoiding a window between two commands during which another process could claim the file name.

If the file already exists, **FileAlreadyExistsException** indicates the record ID is duplicated or another entry already occupies the path. The business layer can translate this error into a message such as "Record already exists" or ask to choose another ID.

This is the right choice for creation operations. Do not use **CREATE** if overwriting must be prohibited, because **CREATE** allows opening an existing file.

## 7. Distinguishing CREATE, TRUNCATE_EXISTING, and APPEND

Open options describe how the application wants to handle existing content. Pass them explicitly so code readers can see the intent clearly.

### 7.1. Create if Missing and Replace Entire Content

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void saveSnapshot(Path file, String content) throws IOException {
    Files.createDirectories(file.getParent());

    try (BufferedWriter writer = Files.newBufferedWriter(
            file,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.TRUNCATE_EXISTING,
            StandardOpenOption.WRITE)) {
        writer.write(content);
    }
}
~~~

If the file does not exist, **CREATE** creates it. If the file already exists, **TRUNCATE_EXISTING** empties its content before writing. Use this for data snapshots or regenerable configuration files.

Do not use this direct write approach for critical records if the application needs to keep the previous version when the process stops mid-write. In that case, write the new content to a temporary file, sync as required, and replace the main file according to a tested atomic policy.

### 7.2. Open an Existing File and Keep the Trailing Content

~~~java
try (var channel = Files.newByteChannel(
        file,
        StandardOpenOption.WRITE)) {
    // Write via channel at the current position.
}
~~~

When passing only **WRITE**, the file must exist; content is not automatically truncated. The initial write position is typically at the start of the file. If you write content shorter than the old content, old trailing bytes at the end of the file may remain. This is a source of format corruption if the application assumes the operation replaced the entire file.

Therefore, if the intent is to replace all content, pass **TRUNCATE_EXISTING** explicitly or use a temporary file replacement workflow. If the intent is to modify only a region of data, manage position and file size deliberately.

### 7.3. Create if Missing and Append to the End

~~~java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void appendLog(Path file, String line) throws IOException {
    Files.createDirectories(file.getParent());

    try (BufferedWriter writer = Files.newBufferedWriter(
            file,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.APPEND,
            StandardOpenOption.WRITE)) {
        writer.write(line);
        writer.newLine();
    }
}
~~~

**APPEND** requests that data be written at the end of the file. If multiple processes append concurrently, do not assume every write call or every line is an intact logical record on all filesystems. If the log must preserve per-record structure, use locking, a centralized writer process, or a logging mechanism designed for multiple writers.

Do not arbitrarily combine **APPEND** with **TRUNCATE_EXISTING** or **CREATE_NEW**. Some option combinations are invalid or have semantics incompatible with the intent. Choose one clear open policy per operation.

## 8. Why You Should Not Check exists Before Creating

A common anti-pattern is:

~~~java
if (!Files.exists(file)) {
    Files.createFile(file);
}
~~~

This snippet has a race condition. After process A checks that the file does not exist, but before A creates the file, process B may create the same path. When A calls **createFile**, the operation fails because the file already exists.

The window between checking and acting is called a race condition or TOCTOU (time-of-check to time-of-use). Checking beforehand neither locks the path nor reserves the file name.

Call the operation with the desired condition directly:

~~~java
try {
    Files.createFile(file);
} catch (java.nio.file.FileAlreadyExistsException ex) {
    // Handle the case where an entry already occupies the path.
}
~~~

Similarly, use **CREATE_NEW** when opening a write stream if you need to create a new file and reject duplicates. For directories, use **createDirectories** when the goal is to ensure the directory exists; use **createDirectory** when prior existence must be treated as a conflict.

### 8.1. Files.exists Cannot Answer Every Case

**Files.exists(path)** returns **false** when the file does not exist, but it can also return **false** when existence cannot be determined, such as due to missing access permissions or filesystem errors. **Files.notExists(path)** can likewise return **false** when existence cannot be determined.

Therefore, if both **exists** and **notExists** return **false**, the status is unknown. Never interpret that result as "definitely does not exist."

These methods are suitable for status display or non-decisive optimizations. When deciding to create, write, read, or delete, perform the operation and handle that operation's own exceptions.

## 9. API Selection Table by Business Requirement

| Requirement | Implementation Approach | Reason |
|---|---|---|
| Application startup, ensure data directory is present | **createDirectories** | Can be called multiple times and automatically creates missing parent levels |
| Create a unique session directory | **createDirectory** or **createTempDirectory** | Detects name collisions or issues a unique name |
| Create a new record, forbid duplicate ID | **createFile** or **CREATE_NEW** | New creation with atomic duplicate-name check |
| Write a regenerable configuration snapshot | **CREATE**, **TRUNCATE_EXISTING**, **WRITE** | Creates if missing and replaces all content |
| Append events to a log file | **CREATE**, **APPEND**, **WRITE** | Keeps old content and writes at the end |
| Modify only an existing file | **WRITE** with controlled update operations | Prevents accidentally creating a new file when the path is wrong |
| Update a critical record | Temporary file, force, and move per tested policy | Reduces risk of leaving incomplete content in the main file |

Existence conditions should be treated as part of the business contract. For example, "create a new record" means a duplicate ID must fail; "ensure the data directory" means continue if the directory already exists; "save snapshot" means replace all content; "write log" means append.

## 10. Handling Exceptions When Creating Directories and Files

Common exceptions help identify the cause and choose a response:

| Exception | Common Scenario | Handling Approach |
|---|---|---|
| **FileAlreadyExistsException** | Target path already has an entry when using a create-only operation | Report duplicate ID, pick another name, or check status per business rules |
| **NoSuchFileException** | Missing parent directory during single-level creation or path disappeared | Create parent directories properly or verify path configuration |
| **NotDirectoryException** | A component expected to be a directory is actually a file | Report directory structure error and require fixing deployment data |
| **AccessDeniedException** | Process lacks permission to create or write | Check application service account and directory permissions |
| **DirectoryNotEmptyException** | Deleting a directory while it still has contents | Clean child entries per policy before deleting |
| **UnsupportedOperationException** | Provider does not support requested attribute or option | Choose a compatible branch or identify unsupported environment |
| **IOException** | I/O error, device full, quota, mount error, or other failure | Log, preserve error state, and apply recovery procedure |

Do not catch all exceptions and ignore them. If record creation fails yet the program still returns success, the caller may continue processing a record that was never saved. Translate errors into clear business results while preserving the root cause for diagnostics.

Example of handling duplicate names separately:

~~~java
import java.io.IOException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean tryCreateEmptyFile(Path file) throws IOException {
    try {
        Files.createFile(file);
        return true;
    } catch (FileAlreadyExistsException ex) {
        return false;
    }
}
~~~

The function returns **true** when creation succeeds and **false** when the name is already taken. Other errors are still thrown for the caller to handle. Do not convert every **IOException** into **false**, as doing so conflates duplicate names with permission, device, or path errors.

## 11. Creating Temporary Files and Directories

Java provides **Files.createTempFile** and **Files.createTempDirectory** to create unique temporary names. These methods are useful when staging data before publishing an official record or creating an isolated workspace for a task.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path dataRoot = Path.of("data").toAbsolutePath().normalize();
Files.createDirectories(dataRoot);
Path tempDir = Files.createTempDirectory(dataRoot, "import-");
Path tempFile = Files.createTempFile(tempDir, "record-", ".tmp");
~~~

If you need the temporary file to reside in the same directory as the target file to prepare for atomic replacement, pass the target file's parent directory to **createTempFile**. Do not assume the system temporary directory is on the same volume as the data store.

Temporary files also need a cleanup policy. If the application stops abruptly, temporary files may be left behind. At startup, only clean files belonging to the naming convention and directories managed by the application; do not delete a file solely because its name ends in **.tmp** without confirming ownership.

## 12. Testing Existence Conditions

Tests should use temporary directories so they do not affect real data. **Files.createTempDirectory** can create an isolated test area for each run.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static void verifyCreateSemantics() throws IOException {
    Path sandbox = Files.createTempDirectory("file-api-test-");
    Path nested = sandbox.resolve("data").resolve("records");
    Path record = nested.resolve("user-1001.dat");

    Files.createDirectories(nested);
    if (!Files.isDirectory(nested)) {
        throw new AssertionError("Directory was not created");
    }

    Files.createFile(record);

    boolean duplicateRejected = false;
    try {
        Files.createFile(record);
    } catch (java.nio.file.FileAlreadyExistsException ex) {
        duplicateRejected = true;
    }

    if (!duplicateRejected) {
        throw new AssertionError("Creating duplicate file must be rejected");
    }
}
~~~

The example focuses on directory and file creation semantics. In a full test suite, add a cleanup step for the test directory by deleting child entries before parent directories. JUnit can be used to turn these checks into automated assertions.

Scenarios to test:

1. Create a directory tree when it does not yet exist.
2. Call **createDirectories** a second time and verify it still succeeds.
3. Use **createDirectory** on an existing path and verify an error is received.
4. Use **createFile** on an existing path and verify an error is received.
5. Have two processes concurrently use **CREATE_NEW** for the same name and verify only one succeeds.
6. Write with **TRUNCATE_EXISTING** and verify old content is completely replaced.
7. Write with **APPEND** and verify old content remains.
8. Test missing permissions, missing parent directory, path with a non-directory component, and out-of-space device.
9. Verify behavior across the operating systems and filesystems within the supported scope.

## 13. Principles to Maintain in Source Code

- Define the condition when a path already exists before choosing the API.
- Use **createDirectories** to ensure a directory tree; use **createDirectory** when you need to create exactly one new directory.
- Use **createFile** or **CREATE_NEW** to forbid duplicate creation.
- Pass **CREATE**, **TRUNCATE_EXISTING**, **APPEND**, and **WRITE** explicitly according to intent.
- Avoid the pattern of checking with **Files.exists** before performing a decisive creation operation.
- Distinguish duplicate-name errors from permission, path, and device errors.
- Use an explicit charset, typically UTF-8, for text data.
- Restrict write permissions on the data directory to avoid unexpected path modifications.
- For critical data, do not treat creating an empty file as a successful save; confirm content has been written and can be read back.
- Test existence conditions, overwriting, appending, and inter-process contention on the deployment environment.

When the API accurately reflects the application's intent, directory and file creation behavior becomes predictable. That lays the foundation for writing records, verifying integrity, updating safely, and recovering data in file-based storage systems.
