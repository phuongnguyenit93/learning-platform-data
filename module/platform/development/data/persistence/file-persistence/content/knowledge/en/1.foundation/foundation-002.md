# Distinguishing In-Memory Data and Persisted Data

A Java application typically holds data in running objects while writing part of that data to files so it can be reused on the next run. These two storage locations serve different purposes. If you treat a variable in the JVM as safely saved data, the application can lose state when the process ends. Conversely, if you read a file and assume every successful write is safe even against a power loss, the application may overestimate the level of protection the filesystem provides.

In the **DATA_PERSISTENCE_FILE_PERSISTENCE** module, we build file-based persistence in Java using `Path`, `Files`, record formats, and directory organization. To understand techniques such as atomic writes, `fsync`, inter-process locking, integrity checks, crash recovery, backup, and testing, you must first clearly distinguish data living in memory from data written to durable storage.

## 1. What Is In-Memory Data?

In-memory data is state that a program keeps in RAM while the process is running. In Java, familiar examples include local variables, object fields, `List`, `Map`, caches, or objects allocated on the heap.

```java
Map<String, Integer> pageViews = new HashMap<>();
pageViews.put("home", 12);
pageViews.put("products", 7);

int homeViews = pageViews.get("home");
System.out.println(homeViews); // 12
```

These values can be accessed and updated directly while the program runs. However, `pageViews` is only an object in the process's memory space. When the process terminates, the JVM stops, or the machine loses power, this state is not automatically retained for recovery on the next run.

Key characteristics of in-memory data:

- **Lifecycle tied to the process:** data is normally lost when the process ends. An application can proactively copy data elsewhere before exiting, but Java objects themselves do not automatically survive into the next execution.
- **Fast access:** reading and updating objects in RAM is typically faster than storage operations, making memory well-suited for computation, transient state, and caches.
- **Easy to represent with program structures:** data can be objects, object graphs, collections, or composite types without immediately converting them to a file format.
- **Limited sharing scope:** objects on the heap belong to a single JVM process. Another process cannot directly access that same object as though two processes were sharing a single `Map`.
- **Not a recovery record:** after a restart, the application cannot rely on old objects to know its previous state.

Memory is therefore best suited for current working state. If data needs to survive across runs, the application must transfer it to another form of storage.

## 2. What Is Persisted Data?

Persisted data is data written to a storage medium that can be read back after the current process ends, such as a file on an SSD or disk drive. Within this module, files are where the application writes structured records and reloads them when needed.

For example, instead of holding configuration solely in an object:

```java
record UserSettings(String theme, int pageSize) {}

UserSettings settings = new UserSettings("dark", 30);
```

the application can convert the object's fields into text data and write them to a `settings.properties` file:

```properties
theme=dark
pageSize=30
```

When the program runs next time, the application reads the file, parses the fields, and constructs a new `UserSettings` object. The reconstructed object is not the old object kept alive in RAM; it is state restored from the saved record.

Data is truly useful for the next run only when the application can determine:

1. **Storage location:** which file, in which directory, belonging to which data environment.
2. **Format:** how fields are represented, how records are delimited, character encoding, and how format versions are handled.
3. **Read rules:** how the application validates data, parses data, and handles missing or invalid cases.
4. **Write rules:** whether the application overwrites, appends, or replaces records; and how it handles write failures.

A Java object does not automatically become persistent data just because it can be converted to a string. The application needs a storage format with explicit rules that can be read back consistently.

## 3. Comparing the Two Types of State

| Aspect | In-Memory Data | Data Persisted in Files |
|---|---|---|
| Where it lives | Process RAM, typically objects in the JVM | Filesystem on a storage device |
| Lifecycle | Usually ends with the process | Can be read back after process exit or reboot |
| Access method | Accessing fields, variables, and collections | Resolving `Path`, opening file, reading and parsing content |
| Speed | Typically fast for small, repeated operations | Typically slower; incurs I/O and format processing overhead |
| Data shape | Program objects and data structures | Bytes or characters in the chosen format |
| Cross-process sharing | Does not automatically share heap with another JVM | Multiple processes can access the same file; requires coordination rules |
| Primary risks | Loss of state when process stops | Partial writes, format corruption, write conflicts, device or filesystem failures |
| Recovery approach | Reinitialize or load from another source | Read records, verify, and recover according to application rules |

The two kinds of data are not mutually exclusive. An application often reads data from files on startup, keeps a copy in memory for fast processing, and writes changes that need to be saved back to files.

```mermaid
flowchart TD
    A[Application starts] --> B[Read data file]
    B --> C[Parse and validate records]
    C --> D[Build in-memory state]
    D --> E[Process and update state]
    E --> F[Convert state to save into records]
    F --> G[Write records to file]
    G --> H[Application exits or continues running]
    H -->|Next run| A
```

The diagram illustrates a common cycle. At each step, the application must know which copy is the authoritative source of truth and what to do if reading or writing fails.

## 4. Writing Files with `Path` and `Files` in Java

`Path` represents a path to a location on the filesystem. `Files` provides operations to read, write, create directories, check, and move files. These are the foundational APIs for working with files in modern Java.

The following example saves configuration using `Properties`. This format suits simple key-value pairs; for more complex data, an application can choose JSON, CSV, or a custom record format with explicit rules.

```java
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Properties;

record UserSettings(String theme, int pageSize) {}

final class SettingsStore {
    private final Path file;

    SettingsStore(Path file) {
        this.file = file;
    }

    void save(UserSettings settings) throws IOException {
        Path parent = file.toAbsolutePath().getParent();
        Files.createDirectories(parent);

        Properties properties = new Properties();
        properties.setProperty("theme", settings.theme());
        properties.setProperty("pageSize", Integer.toString(settings.pageSize()));

        try (OutputStream output = Files.newOutputStream(
                file,
                StandardOpenOption.CREATE,
                StandardOpenOption.TRUNCATE_EXISTING,
                StandardOpenOption.WRITE)) {
            properties.store(output, "User settings");
        }
    }

    UserSettings load() throws IOException {
        if (Files.notExists(file)) {
            return new UserSettings("light", 20);
        }

        Properties properties = new Properties();
        try (InputStream input = Files.newInputStream(file)) {
            properties.load(input);
        }

        String theme = properties.getProperty("theme", "light");
        int pageSize = Integer.parseInt(properties.getProperty("pageSize", "20"));
        return new UserSettings(theme, pageSize);
    }
}
```

When `save` is called, the application converts the object's fields into properties and writes them to the file. When `load` is called, it reads the properties and constructs a new object. If the file does not exist yet, the example returns default settings. In a real application, you must clearly distinguish the case where a file has never been created from the case where the file exists but is corrupted or contains invalid values; never silently replace corrupted data with defaults if doing so could lose user data.

`try-with-resources` ensures the stream is closed when the block finishes, even if an exception occurs. Closing the stream completes the Java resource lifecycle and passes data through the operating system's I/O layers. However, closing a stream successfully **does not by itself prove** that the data has been safely pushed down to the storage device against all power-loss scenarios.

## 5. Distinguishing a Successful Write from Crash Durability

When an application calls a file-writing API, data may pass through multiple layers:

1. The Java object is converted into bytes or characters according to the chosen format.
2. The stream or channel transfers data to the operating system.
3. The operating system may hold data in buffers or the page cache before writing to the device.
4. The storage device and its controller perform the write according to their own mechanisms.

This creates an important distinction:

- **API-level write success:** the write operation completed according to the API contract; the application received no write error at that time.
- **Process-crash durability:** data has been moved out of process-only memory, so a new JVM launch can read the file back.
- **System-crash or power-loss durability:** the data and required filesystem changes have been requested to be synchronized down to the storage device within the guarantees provided by the storage platform.

These levels are not equivalent. Immediately reading the file back in the same process only confirms that the content is visible through the filesystem at read time. It does not simulate JVM termination, an OS reboot, or power interruption.

Java provides `FileChannel.force(...)` to request that the operating system write file updates down to the storage device. For example:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void requestFileSync(Path file) throws IOException {
    try (FileChannel channel = FileChannel.open(file, StandardOpenOption.WRITE)) {
        channel.force(true);
    }
}
```

`force(true)` requests synchronizing both file content and file metadata. `force(false)` requests synchronizing content without necessarily synchronizing metadata. Actual guarantees still depend on the operating system, filesystem, device type, and whether the device honors flush requests properly. Hence, `force` is part of a durability design, not an absolute promise that no hardware can lose data.

An important file-update workflow must typically consider both file content and the filename entry in the directory. Writing to a temporary file, syncing that file, and then renaming via an atomic move can help readers see either the old version or the new version rather than a half-written target file. The temporary file is usually created in the same directory as the target file to avoid moving across two different filesystems. After renaming, some operating systems and filesystems also require syncing directory metadata to increase the durability of the rename. Java does not provide a portable way to sync directories across all platforms, so this part must be designed and tested for the deployment environment.

Therefore, when designing file persistence, clarify the requirement: does data only need to survive normal restarts, or must it also be protected against process crashes, OS crashes, and power loss? The higher the requirement, the stricter the write, sync, file-replacement, and testing procedures must be.

## 6. When Memory and Files Diverge

A common design bug occurs when an application updates state in RAM, but writing to the file fails.

Suppose an application increments a page-view count in a `Map`, then writes the new count to a file:

```java
pageViews.merge("home", 1, Integer::sum);
Files.writeString(counterFile, Integer.toString(pageViews.get("home")));
```

If `Files.writeString` throws an `IOException`, the value in `pageViews` has increased while the file may still hold the old value. The two copies of state are now inconsistent. If the application continues running without recording this condition, users may see the new value during the current session and lose the change after a restart.

The application needs a consistency policy, such as:

- Mark the in-memory data as **unsaved** (dirty) and retry saving later.
- Only publish the change after the save operation reaches the completion level required by the application.
- Keep the old version so it can be rolled back if writing the new version fails.
- Return an explicit error to the caller so the caller can decide whether to proceed.

No single policy fits every application. What matters is defining which copy is the source of truth, when a change is considered saved, and how the application reacts when the two copies differ.

A useful way to model this is to distinguish three states:

| State | Meaning |
|---|---|
| Loaded | In-memory data was read from the record on disk |
| Modified | In-memory data differs from the latest saved record |
| Saved | The record has been successfully updated according to the application's save criteria |

If an application performs many consecutive changes, it can batch them into a single write to reduce I/O. In return, the interval between the change in RAM and completion of the write is a window during which data is at risk of loss if the process crashes. This is a performance-versus-durability trade-off that must be explicitly stated in product requirements.

## 7. Multiple Processes Accessing the Same File

A `synchronized` block or `ReentrantLock` in Java only coordinates threads within its respective JVM. If two independent Java processes open the same file, a lock on the heap of the first process does not prevent the second process from writing to the file.

For example, two processes both read a counter with value `10`, each increments it to `11`, and writes it back. The final result can be `11`, even though two increments occurred. This is a lost update bug caused by two processes executing read-modify-write cycles without coordination.

For data shared across processes, the application needs a file-level locking mechanism, such as `FileLock` via `FileChannel`, together with a convention that every participating process obeys. File locking has platform-dependent behavior and is often advisory; it does not automatically turn multiple read-modify-write operations into a database transaction. The design must still define lock scope, lock duration, how to handle a dead process, and how to avoid overwriting newer data.

## 8. Record Formats Determine Recoverability

RAM stores objects in ways convenient for the program. Files need a more stable representation so the application can read them back in the future. When designing a record format, consider:

- **Record boundaries:** how to tell where one record ends; do not rely on ambiguous string splitting.
- **Encoding:** explicitly specify UTF-8 or another concrete encoding to avoid differences across environments.
- **Types and value ranges:** validate integers, timestamps, required fields, and allowed values before using them.
- **Versioning:** store a format version number so the application recognizes which program version created the file.
- **Integrity:** optionally add record length, checksums, or appropriate signatures to detect truncated or unexpectedly altered data.
- **Compatibility:** define how to handle new fields, old fields, and unrecognized data when the program is upgraded.

For example, a JSON record can contain `version`, `id`, `updatedAt`, and business payload. A line-based file can store one record per line, but needs escaping rules if field values can contain newline characters. CSV works well for simple tabular data, though it is not always suitable for nested structures. Format selection must follow the data structure and the application's evolution requirements.

Do not treat direct serialization of a Java object graph as a long-term storage contract if compatibility, security, and upgrade requirements are not clearly defined. An explicit record format gives the program better control over stored data.

## 9. Directory Organization and Data Ownership

A file is meaningful only when the application knows what data it belongs to and how it must be managed. Define an explicit data directory, separating runtime data from source code and packaged application resources. In Java, pass the `Path` into the component responsible for storage rather than scattering hard-coded relative paths throughout the codebase.

Example simple structure:

```text
application-data/
  settings/
    user.properties
  records/
    records.log
  backups/
    records-2026-12-01.log
  temporary/
```

Directory names and file splits should reflect how the application reads, writes, backs up, and recovers data. Temporary files should be managed so they can be identified and cleaned up after a crash. Backup files need a retention policy and recoverability verification; merely creating copies without ever testing a read-back does not prove the copies are usable.

## 10. Verifying Whether the Application Truly Persists Data

A test that writes a file and immediately reads it back in the same method usually verifies only the basic API happy path. To verify true persistence behavior, you must test across process boundaries and simulate failure scenarios matching the requirements.

Scenarios that should be in the test strategy:

1. **Process restart:** process A writes data and exits; process B reads it back and verifies the values.
2. **File does not exist yet:** verify initial data initialization rules.
3. **Empty, truncated, or malformed file:** verify the application detects the error and acts according to the recovery policy.
4. **Permission errors or disk full:** verify write errors propagate and in-memory state is not mistakenly marked as saved.
5. **Concurrent writes:** run multiple threads or processes updating concurrently to detect lost updates and record corruption.
6. **Interruption mid-write:** inspect the target file after the application stops at stages such as while writing the temporary file or right after replacing the file.
7. **Restoring from backup:** verify that the backup can actually be loaded and validated.

Testing by killing a process can exercise some application-level failure modes. It does not replace power-loss testing or verifying hardware and filesystem guarantees. Testing depth should match the level of data risk the product accepts.

## 11. Choosing Where to Keep Data

| Need | Suitable Storage Approach |
|---|---|
| Temporary values within a single operation | Variables or objects in memory |
| Cache to reduce file reads | Keep a copy in memory and define refresh rules |
| Configuration to retain after the application closes | Write configuration to a file with a clear format |
| Logs or records that must be read back | Record file with clear delimiting and data validation rules |
| Data that must withstand partial writes or crashes | Atomic write workflow, appropriate syncing, integrity checks, and recovery |
| Data updated by multiple processes | Inter-process locking mechanism and write coordination rules |

When deciding, answer three questions: does the data need to survive after the process ends; what level of failure must it be protected against; and who can read or write that same data? The answers determine whether keeping data in RAM is enough, whether file records are needed, or whether a more strictly controlled storage workflow is required.

## 12. Self-Check

1. Why is being able to read a value immediately after `Files.writeString(...)` insufficient to conclude it is safe against power loss?
2. When an application loads configuration from a file into a `Map`, is that `Map` object itself the persisted data? Why or why not?
3. If an in-memory update succeeds but writing to the file fails, how should the application represent that state?
4. Why is a `synchronized` lock inside one JVM insufficient to coordinate two Java processes writing to the same file?
5. What risks does a test that writes and reads a file within the same process fail to verify?

Reliable file persistence design begins by distinguishing working state from recoverable records. Memory lets programs process data conveniently and quickly; files provide a representation that can be reloaded across runs. Atomic writes, data synchronization, inter-process locking, integrity checks, backup, and recovery determine what kinds of failures those records can withstand.
