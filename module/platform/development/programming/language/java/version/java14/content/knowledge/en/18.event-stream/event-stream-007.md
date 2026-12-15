# EventStream: Requiring Existing, Right-Typed, and Accessible Files and Directories (Java 14+)

## 1. Why Must You Validate Sources Before Opening `EventStream`?

In Java Flight Recorder (JFR), `jdk.jfr.consumer.EventStream` provides methods to read events from a **recording file** or a **recording data repository (disk repository)**. When passing a `Path` to the API, a syntactically valid path string **does not mean** the filesystem object exists or the Java process has permission to read it.

Two key sources:

```java
EventStream.openFile(Path file);
EventStream.openRepository(Path directory);
```

These lines are **simplified API signatures**, not standalone code; they require importing `jdk.jfr.consumer.EventStream` and `java.nio.file.Path`. The first method needs an **openable, readable JFR recording file**. The second method needs an **accessible JFR disk repository directory**; an arbitrary existing directory is not necessarily a valid repository.

Examples of real-world issues:

- The path `recordings/trace.jfr` has not been created yet, or the file was moved/deleted.
- The path points **to a directory**, yet the application calls `openFile`.
- The path points **to a file**, yet the application calls `openRepository`.
- The process runs under a service account without read permissions on the directory or file.
- The directory exists yet is not an **actual JFR repository**, or a file named `.jfr` does not contain valid JFR data.
- The file or permissions changed between the time of checking and the time of opening.

**The goal of this lesson** is to understand existence, object-type, and read-permission requirements, how to handle `IOException`, and the difference between **preliminary checks** and **actually opening successfully in practice**. Path checks should improve diagnostics, not create an illusion that the filesystem stands still.

### Current Version

`EventStream` was introduced in **Java 14** (JEP 349: *JFR Event Streaming*), and the `openFile(Path)` / `openRepository(Path)` overloads remain supported APIs in modern Java. Examples in this lesson compile with **`javac --release 17`**, without preview features or deprecated APIs. JFR belongs to the **`jdk.jfr`** module, so your build and runtime must provide this module.

## 2. Three Ways to Obtain Event Sources – Do Not Confuse Files, Directories, and the Current JVM

| API | Source to Read | Default Starting Behavior |
| --- | --- | --- |
| `EventStream.openFile(Path file)` | **A single** recorded JFR file, usually ending in `.jfr` | Reads from the first event in the file |
| `EventStream.openRepository(Path directory)` | **A** JFR repository directory on disk | Starts by default with the next event flushed by JFR |
| `EventStream.openRepository()` | Repository of the **current JVM** | Starts by default with the next flushed JFR event |

**Important distinction:** `openFile` reads a complete recording file or suitable file source; `openRepository(directory)` reads event chunks inside a repository. A repository **is not simply any `.jfr` file stored inside a folder**.

If you want to open a stream with its own recording directly from your application's JVM, there is also `jdk.jfr.consumer.RecordingStream`. That API manages a recording for the current JVM, unlike the task of “opening an externally supplied path.”

### Invalid Assumptions

- **Having a `.jfr` extension** does not prove it is a readable JFR recording.
- **`Files.isDirectory(path)` returning `true`** does not prove it is a JFR disk repository.
- **`Files.exists(path)` returning `true`** does not prove the process has read permission.
- **`Files.isReadable(path)` returning `true`** does not guarantee the subsequent `openFile`/`openRepository` call will succeed.
- **Zero-argument `openRepository()`** is not a shortcut to read another JVM's repository over the network; by API contract it opens the current JVM's repository.

## 3. Checks with `java.nio.file.Files`

When receiving paths from configuration or CLI, applications commonly check **type**, **existence**, and **readability** before opening.

| Check | Meaning | Limitations |
| --- | --- | --- |
| `Files.exists(path)` | Checks whether the path exists at check time | Does not freeze the filesystem and may be indeterminate due to missing permissions |
| `Files.isRegularFile(path)` | Checks whether the target is a regular file | Does not prove the contents are valid JFR |
| `Files.isDirectory(path)` | Checks whether the target is a directory | Does not prove the directory is a JFR repository |
| `Files.isReadable(path)` | Checks whether the current JVM appears to have read permission | Does not guarantee the subsequent open operation will succeed |
| `Files.isSymbolicLink(path)` | Detects a symbolic link path | Does not solve races or target permissions on its own |
| `Files.isRegularFile(path, NOFOLLOW_LINKS)` | Identifies a regular file **without following symlinks** at check time | Still a point-in-time check, not an object lock |
| `Files.isDirectory(path, NOFOLLOW_LINKS)` | Similarly identifies a real directory instead of a symlink | May be unsuitable if the app intentionally permits trusted symlinks |

**Choose checks based on source type:**

```java
// Illustrative snippet inside a method with Path file.
if (!java.nio.file.Files.isRegularFile(file)) {
    throw new java.io.IOException("Not a regular file");
}
if (!java.nio.file.Files.isReadable(file)) {
    throw new java.io.IOException("Cannot read file");
}
```

For repositories:

```java
// Illustrative snippet inside a method with Path directory.
if (!java.nio.file.Files.isDirectory(directory)) {
    throw new java.io.IOException("Not a directory");
}
if (!java.nio.file.Files.isReadable(directory)) {
    throw new java.io.IOException("Cannot read directory");
}
```

Neither snippet **runs standalone**: `file` / `directory` must be of type `Path`. These are **diagnostic helper checks**, not guarantees of access permissions, JFR repository validity, or absence of concurrent modifications between operations.

### Why Not Just Write `Files.exists`?

`Files.exists(file)` being true does not mean `file` is a regular file. A directory also “exists,” yet is not a valid file for `EventStream.openFile`. Therefore, `Files.isRegularFile` is a stronger check: it combines **correct object type** and **existence** in a single test. Likewise, `Files.isDirectory` prevents treating a file as a disk repository.

This **does not remove** the obligation to catch `IOException` from the JFR reading API. A precheck may return `false` when attributes cannot be determined due to I/O or missing permissions rather than throwing a detailed exception; when investigating specific causes, you can use `Files.readAttributes`, combine error handling, or let the actual open operation report the error.

## 4. Complete Java 17+ Example: Creating a Real `.jfr`, Validating Sources, and Reading with `EventStream`

This example uses **real JFR**, rather than creating a fake file named `.jfr`. The program records a custom event via `jdk.jfr.Recording`, dumps it to a file, validates the paths, and opens it with `EventStream.openFile`.

It also tests three common invalid inputs: a missing file, a directory passed where a file is expected, and a file passed where a directory is expected. It intentionally avoids mutating OS permissions, since permission behavior differs across Windows, Linux, containers, and process accounts.

Create the file **`JfrSourcePreflightDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.util.concurrent.atomic.AtomicInteger;
import jdk.jfr.Event;
import jdk.jfr.EventType;
import jdk.jfr.Name;
import jdk.jfr.Recording;
import jdk.jfr.consumer.EventStream;

public class JfrSourcePreflightDemo {
    @Name("lesson.InputChecked")
    public static final class InputChecked extends Event {
        public String id;
    }

    static Path requireReadableJfrFile(Path file) throws IOException {
        if (file == null) {
            throw new IllegalArgumentException("file is null");
        }
        if (!Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Not an existing regular file: " + file);
        }
        if (!Files.isReadable(file)) {
            throw new IOException("File is not readable: " + file);
        }
        return file;
    }

    static Path requireReadableRepository(Path directory) throws IOException {
        if (directory == null) {
            throw new IllegalArgumentException("directory is null");
        }
        if (!Files.isDirectory(directory, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException(
                    "Not an existing directory: " + directory);
        }
        if (!Files.isReadable(directory)) {
            throw new IOException(
                    "Directory is not readable: " + directory);
        }
        return directory;
    }

    public static void main(String[] args) throws IOException {
        Path directory = Files.createTempDirectory("jfr-source-demo-");
        Path recordingFile = directory.resolve("capture.jfr");

        try {
            String name = EventType
                    .getEventType(InputChecked.class).getName();

            // Create a valid recording and emit a custom event.
            try (Recording recording = new Recording()) {
                recording.enable(InputChecked.class).withoutThreshold();
                recording.start();

                InputChecked custom = new InputChecked();
                custom.id = "REQ-42";
                custom.commit();

                recording.stop();
                recording.dump(recordingFile);
            }

            // Validate type and readability before opening.
            Path checkedFile = requireReadableJfrFile(recordingFile);
            Path checkedDir = requireReadableRepository(directory);

            System.out.println("fileValid="
                    + Files.isRegularFile(checkedFile));
            System.out.println("fileReadable="
                    + Files.isReadable(checkedFile));
            System.out.println("directoryValid="
                    + Files.isDirectory(checkedDir));
            System.out.println("directoryReadable="
                    + Files.isReadable(checkedDir));

            AtomicInteger observed = new AtomicInteger();

            try (EventStream stream = EventStream.openFile(checkedFile)) {
                stream.onEvent(name, event -> {
                    if ("REQ-42".equals(event.getString("id"))) {
                        observed.incrementAndGet();
                    }
                });
                stream.start();
            }

            if (observed.get() != 1) {
                throw new AssertionError(
                        "Expected exactly one matching event");
            }
            System.out.println("matchingEvents=" + observed.get());

            // Missing file.
            try {
                requireReadableJfrFile(
                        directory.resolve("missing.jfr"));
                throw new AssertionError(
                        "Missing file should be rejected");
            } catch (IOException expected) {
                System.out.println("missingFileRejected=true");
            }

            // Confusing a directory for a file.
            try {
                requireReadableJfrFile(directory);
                throw new AssertionError(
                        "A directory should not be a file");
            } catch (IOException expected) {
                System.out.println("directoryAsFileRejected=true");
            }

            // Confusing a file for a directory.
            try {
                requireReadableRepository(recordingFile);
                throw new AssertionError(
                        "A file should not be a directory");
            } catch (IOException expected) {
                System.out.println("fileAsDirectoryRejected=true");
            }
        } finally {
            Files.deleteIfExists(recordingFile);
            Files.deleteIfExists(directory);
        }
    }
}
```

**Compile and run** with JDK 17+ supporting `jdk.jfr`:

```bash
javac --release 17 -encoding UTF-8 JfrSourcePreflightDemo.java
java JfrSourcePreflightDemo
```

**Exact output in the verified test environment:**

```text
fileValid=true
fileReadable=true
directoryValid=true
directoryReadable=true
matchingEvents=1
missingFileRejected=true
directoryAsFileRejected=true
fileAsDirectoryRejected=true
```

### Why Doesn't This Test Need an External `.jfr` File?

The program creates **a temporary directory** with `Files.createTempDirectory` and generates `capture.jfr` itself via `Recording.dump`. `Recording` enables the `InputChecked` event, calls `commit()` once, and stops the recording before dumping.

The event name `lesson.InputChecked` is retrieved via `EventType.getEventType(...).getName()`, allowing the callback:

```java
stream.onEvent(name, event -> {
    if ("REQ-42".equals(event.getString("id"))) {
        observed.incrementAndGet();
    }
});
```

to read the exact type and ID. `stream.start()` synchronously processes the file stream to completion; then the code checks `observed.get() == 1`. The program **throws `AssertionError` if the observed event count differs from expected**, rather than unconditionally printing “PASS.”

### Why Does the Demo Check the Directory Without Calling `openRepository(directory)`?

The temporary directory here is simply **where a `.jfr` file is stored**, **not configured as a JFR disk repository**. The `requireReadableRepository(directory)` helper checks only that it exists, has the right type, and is readable; it **does not prove it is a repository**.

Calling `EventStream.openRepository(directory)` and expecting events from `capture.jfr` would confuse **an ordinary folder holding a dump file** with a **JFR repository**. To read that dump file, `openFile(recordingFile)` is the right API.

### Why Must `try-with-resources` and `finally` Be Used?

`Recording` and `EventStream` have resource lifecycles. `try-with-resources` ensures they are closed on block exit, even if exceptions occur. `finally` cleans up the temporary file and directory in the proper order: **file first, directory second**.

The sample code assumes the temporary file is not locked by another program. In other environments, cleanup I/O can also throw `IOException`; you need a strategy to preserve logs/causes and clean up safely, especially when investigating original file-open errors.

## 5. Using `EventStream.openFile(Path)` in Applications

With a path provided by application parameters:

```java
// Snippet: sourceFile is a Path validated at the configuration layer.
Path checked = requireReadableJfrFile(sourceFile);

try (EventStream stream = EventStream.openFile(checked)) {
    stream.onEvent(event -> {
        System.out.println(event.getEventType().getName());
    });
    stream.start();
}
```

This is a **snippet** inside a class that defines `requireReadableJfrFile` above; it needs corresponding imports and `IOException` handling. It prints **the names of events present in the file**, without creating new events.

For `openFile`:

- The path is a **`Path` pointing to a file**; `Path.of("/var/logs/recording.jfr")` is how such a path is constructed on that OS.
- The API may throw **`IOException`** if the file cannot be opened or encounters a read error.
- A file may exist and be readable yet **not contain valid JFR recording data**. Therefore, do not rely solely on the `.jfr` extension for validity.
- By default, a file stream starts from the **first event** in the file.
- Per API guidance, **open recording files only from trusted sources**, especially when the application processes data from users or external systems.
- If the file is large, tune callbacks, memory usage, and processing flow; avoid storing all `RecordedEvent` objects in an unbounded list when only statistics are needed.
- If only certain event types are needed, use `onEvent("event.name", action)` to filter callbacks rather than filtering a massive set yourself.

### Do Not Create an Empty File “So EventStream Stops Reporting Missing File”

Calling:

```java
Files.createFile(path);
```

creates an **empty file**, not **JFR recording data**. Similarly, `Files.writeString(path, "hello")` creates a text file, not a recording. Those steps are not fixes for `openFile` missing-file errors.

If you need to create a recording, use `jdk.jfr.Recording` or valid JFR mechanisms to **record and dump** data; if you need to read, supply a path to an actual recording.

## 6. Using `EventStream.openRepository(Path)`: Requiring an Actual Directory

`openRepository(Path directory)` opens a **disk repository** holding JFR data. Structural example:

```java
// Snippet: repositoryDir is a Path to a trusted JFR repository
// actively used by JFR / containing valid repository contents.
Path checkedRepository = requireReadableRepository(repositoryDir);

try (EventStream stream =
             EventStream.openRepository(checkedRepository)) {
    stream.onEvent("jdk.CPULoad", event -> {
        System.out.println(event.getEndTime());
    });
    stream.start();
}
```

This is an **illustrative snippet, not a standalone runnable program**; it requires a **real JFR disk repository** providing events, at a path known to the application. `start()` may wait indefinitely for the next flushed event, because a repository stream does not end like reading a fixed file. For long-running programs, provide a stop strategy using `close()` and proper thread management.

**Minimum requirements at the filesystem level:**

- `repositoryDir` is a non-`null` path pointing to an **actually existing directory**.
- The process can read/access the directory and the **JFR data files** inside it.
- The path is a **trusted repository**, not an arbitrary folder chosen merely because `Files.isDirectory` returned `true`.
- If the repository belongs to another process/JVM, verify that the operational model actually supports accessing that repository's data with appropriate permissions and consistency; `EventStream` does not bypass OS permission boundaries.
- If the repository has not been created by JFR or was deleted/moved, checks and open calls will fail or fail to supply expected events.

**Do not automatically call `Files.createDirectories(repositoryDir)` to “fix” every missing-directory error.** A newly created directory is just an empty folder; it does not automatically become an active JVM repository. Only create and configure directories in accordance with the JFR producer's lifecycle when the application actually owns setting up the output location.

### When You Want to Read the Current JVM's Repository

```java
try (EventStream stream = EventStream.openRepository()) {
    stream.onEvent("jdk.GarbageCollection",
            event -> System.out.println(
                    event.getEventType().getName()));
    stream.start();
}
```

No `Path` argument is needed, because the API accesses the **current JVM's** repository. Where it writes depends on JFR/runtime settings. This **does not remove** the requirement that JFR be active and able to access its repository.

**Do not use `openRepository()` as a way to “open all files in an arbitrary folder”**: that is a different use case.

## 7. Access Permissions: `Files.isReadable` Is Not a Guarantee

### 7.1. “Readable” Means Readable by the Java Process

Access depends on the **JVM's** service account and runtime environment, not simply the developer sitting at the keyboard:

- A local developer may be able to read a file while a service running under another account cannot.
- In containers, mounts may be read-only or restricted by security policies.
- On Linux/Unix, directories generally need **traversal/search** permission (`+x`) to access entries inside; “read” permission on a directory may not cover all needed access.
- On Windows, ACLs can affect permissions on folders, files, and parent paths; checks do not map one-to-one with POSIX permission bits.
- Network filesystems may change connectivity, permissions, and file state between two operations.

Thus, **`Files.isReadable(path) == true` is only a point-in-time estimate**. It may inspect ACLs or attributes, not open a file handle holding fixed rights.

### 7.2. TOCTOU Scenario: Checked Fine, Changed by Open Time

*Time-of-check to time-of-use* (TOCTOU) is the window between checking and using:

```java
if (Files.isReadable(path)) {
    // Before reaching the line below, path could be replaced,
    // deleted, have permissions changed, or have contents altered.
    try (EventStream stream = EventStream.openFile(path)) {
        stream.onEvent(event -> { /* ... */ });
        stream.start();
    }
}
```

This is an **illustrative snippet**. What can happen:

1. `Files.isReadable(path)` returns `true`.
2. Another process moves, deletes, or replaces the file.
3. `EventStream.openFile(path)` fails to open, or reads a **different file** at that path.

Therefore, **always handle errors on the actual operation**. Prechecks are valuable for clearer error messages (such as “points to a directory”), **not as a lock or access guarantee**.

### 7.3. `NOFOLLOW_LINKS` and Symlinks

In the main program:

```java
Files.isRegularFile(file, LinkOption.NOFOLLOW_LINKS)
Files.isDirectory(directory, LinkOption.NOFOLLOW_LINKS)
```

These two checks **do not follow symbolic links** during evaluation. In the example, the policy is to **reject symlinks** to avoid object confusion at the configured path. If an application is designed to permit trusted symlinks, it can pick a different policy and verify targets/paths as required.

**Do not extrapolate:** `NOFOLLOW_LINKS` in a check call **does not mean** `EventStream.openFile` opens a file “with locked identity.” `openFile` only takes a `Path`, and the path can still change between calls. When data comes from untrusted sources or symlink races are a risk, protection must live in **permissions architecture and source ingestion pipelines**, not just adding a flag to a precheck.

### 7.4. Why Not Check `Files.isWritable` Before Reading EventStream?

When **reading an existing recording file**, the application generally needs **read** access, not write access to that file. Thus, `Files.isWritable` is not a prerequisite for `EventStream.openFile`. Requiring writability on every input would unreasonably reject valid read-only JFR files.

However, permissions for an active JVM writing to a repository have separate operational requirements for the producer and filesystem. Distinguish **consumer read permissions** from **producer repository create/write/modify permissions**.

## 8. Error Handling: Catch `IOException` on Open, Do Not Fabricate Misleading Messages

Both `EventStream.openFile` and `EventStream.openRepository` declare **`IOException`** when they cannot open or read the source. Do not turn every failure into a generic “file does not exist” message.

Contextual handling example:

```java
// Snippet inside a method throwing IOException, with Path recordingPath.
try (EventStream stream = EventStream.openFile(recordingPath)) {
    stream.onEvent(event ->
            System.out.println(event.getEventType().getName()));
    stream.start();
} catch (IOException e) {
    // Specific logger depends on the app; external messages
    // must avoid leaking sensitive paths when unauthorized.
    throw new IOException(
            "Unable to open or read configured JFR file", e);
}
```

Preserve the `cause` via the `(message, e)` constructor so log observability layers can trace the underlying I/O error. In applications using a logger, prefer overloads taking a `Throwable` rather than logging only `getMessage()`, and avoid logging the same exception repeatedly across layers.

**Note on classification:** Specific filesystem exceptions such as `NoSuchFileException` and `AccessDeniedException` may occur when the system can distinguish the cause, but **do not assume those exact subclasses are always thrown** across all providers, versions, and failure points. The public `EventStream` contract guarantees `IOException`.

| Error Condition | What to Check | Resolution |
| --- | --- | --- |
| Path does not exist | Path config, parent directory, mounts | Fix configuration or data-generation workflow |
| `Path` is a directory when a file is needed | `Files.isRegularFile` | Point to an actual JFR recording |
| `Path` is a file when a repository is needed | `Files.isDirectory` | Point to an actual JFR disk repository |
| Insufficient read/traversal permissions | Process account, ACL/POSIX, container mounts | Grant least-privilege access; avoid default admin rights |
| `.jfr` file with invalid content | Recording producer, dump/write status | Generate/dump a valid recording; do not patch raw bytes |
| Repository directory exists but is not a JFR repo | How JVM/JFR configured the repository | Locate the real repository; do not turn a plain folder into a repo by creating an empty one |
| Replaced/deleted after precheck | Race condition or system retention | Handle errors during open; consider data lifecycle controls |
| Stream opens yet callbacks are never invoked | Event type, source time range, callbacks, `start()` call | Verify the source actually contains matching events |

### Not Seeing Events Does Not Mean Unreadable

A stream may **open successfully**, yet a name-filtered callback receives nothing. The reason may simply be that the file does not contain the searched event type, or a repository stream is waiting for flushed events. Separate two categories:

1. **Open/read failure:** filesystem/format/I/O errors – typically exceptions.
2. **No matching event:** the stream ran yet had no matching data during the observed window.

Do not turn the second category into an “access denied” error without evidence.

## 9. Relative Paths, Absolute Paths, and Trusted Sources

If a user passes:

```java
Path path = Path.of("recordings", "capture.jfr");
```

that is a **relative path** resolved against the Java process's working directory. Working directories can differ across IDEs, test runners, CI/CD pipelines, and Windows services.

For diagnostics, you can inspect:

```java
Path displayPath = path.toAbsolutePath().normalize();
System.out.println(displayPath);
```

This reveals where a relative path resolves. However, `toAbsolutePath().normalize()` is primarily **lexical path normalization**; it **does not verify file existence or safety**.

For trusted files when resolving the true path, `toRealPath()` can inspect filesystem state and handle symbolic links per options. Still, even resolving the real path carries the **risk of changes after the check**. Do not treat it as a permanent access guarantee.

### Open JFR Data Only from Trusted Sources

The Javadoc for both `openFile(Path)` and `openRepository(Path)` advises **opening recordings/repositories only from trusted sources**. This is especially critical if the application accepts JFR file uploads or directory selections on disk.

Design measures to include:

- Use an allowlist of **permitted paths/root directories** in configuration rather than concatenating arbitrary user paths.
- Avoid running with higher filesystem privileges than necessary.
- Bound file sizes, lifecycles, and input sources before analyzing external data.
- Do not let an untrusted path point to another process's repository without authorization.
- Consider running file processing outside sensitive production zones, with least privilege, when data provenance is unverified.
- Avoid printing sensitive paths or event contents containing confidential data to public logs.

**Existence/readability prechecks do not mean a source is trusted.** Those are two separate layers of requirements.

## 10. Practical Scenarios and How to Choose Actions

### A. A Completed Dumped `.jfr` File

Problem: a process produced `capture.jfr` and you need to read all relevant events.

Approach: configure `Path`, check that it is a regular file and readable, then open with **`EventStream.openFile(file)`**. Register callbacks and call `start()`. Ensure the producer finished creating/dumping the file and read permissions exist.

**Do not choose** `openRepository(file.getParent())` merely because the file sits inside a folder.

### B. Wanting to Monitor a JFR Repository Actively Receiving Events

Problem: a specific JFR disk repository has data being written/flushed.

Approach: obtain the **exact repository directory** from an authorized management system, verify it is a directory with read access to inner files, open via **`EventStream.openRepository(directory)`**, and manage the stream for the monitoring duration.

**Do not create** an arbitrary empty directory and assume it is a valid repository.

### C. Wanting to Monitor the Current Running JVM Itself

Problem: the application needs events from its own JVM.

Approach: consider **`EventStream.openRepository()`** (without a Path) or **`RecordingStream`** if you want to configure the recording inside the application at the same time. In this case, users do not supply a disk repository path.

### D. Files May Be Rotated/Deleted by Retention Policies

Problem: another process periodically cleans up old recording files.

Approach: accept that `Files.isRegularFile` may return `true` beforehand while `openFile` still throws `IOException`. Coordinate producer and consumer, open only finished dumps, and do not assume a single check guarantees permanent file existence.

### E. Container Permissions Differ from Developer Machines

Problem: runs locally yet fails when deployed.

Approach: check **paths inside the container**, mount paths, the process user account, modes/ACLs, and parent directory permissions. Do not just compare `Path.of` on a developer laptop with paths inside a container.

## 11. Test Checklist for EventStream Source Accessibility

| Test Case | Setup | Expected Outcome |
| --- | --- | --- |
| Valid JFR file | Create `Recording`, `commit()` event, `dump()` | `openFile` receives event in callback |
| Nonexistent file | Path to `missing.jfr` | Validation rejects; real open operation must also handle I/O failure |
| Directory instead of file | Pass directory to `requireReadableJfrFile` | Reports wrong type instead of assuming existence suffices |
| File instead of directory | Pass file to `requireReadableRepository` | Reports wrong type |
| Readable directory that is not a repository | Create plain directory | Precheck may pass; **do not conclude** it is a repository |
| Empty file or text content | Create fake file ending in `.jfr` | Do not treat suffix/existence as proof of valid JFR |
| Symlink | Path is a symbolic link | Under demo policy, `NOFOLLOW_LINKS` rejects in precheck |
| Insufficient permissions | Run under an account lacking real permissions | Detects open/read failure; do not depend on exact exception subclass across all OSes |
| Path changes after precheck | Move/delete/chmod file | Handle `IOException` at actual open, not relying solely on old boolean |
| No matching events | Valid file, named callback type absent | Do not falsely conclude I/O or permission error |
| Cleanup | Close stream then delete temporary files | Leave no leftover files or resources after test finishes |

### Notes on Testing Permissions

Do not write portable tests by running `chmod 000` on one OS and expecting every Java runtime to behave identically. Root accounts, Windows ACLs, mounts, filesystem providers, and containers can all cause `Files.isReadable` to return unexpected results. A more reliable approach is **integration testing under a real service account** or a test environment with explicitly controlled permissions, checking actual I/O outcomes and proper error messages.

## 12. Common Developer Mistakes

1. **Calling only `Files.exists(path)`** and passing straight to `openFile`, forgetting the path might be a folder.
2. **Confusing a directory containing `.jfr` files with a JFR repository**, then calling `openRepository(directory)` expecting the dump file to replay.
3. **Calling `Files.createDirectories` whenever a repository is missing**, creating an empty folder with no JFR producer writing to it.
4. **Treating the `.jfr` extension as proof of validity**, when empty files or text files can be named the same way.
5. **Assuming `isReadable == true` means `IOException` is impossible**, skipping error handling on `EventStream.openFile`.
6. **Requiring `isWritable == true` to open a read-only file**, needlessly rejecting valid inputs.
7. **Ignoring the process account**, confusing IDE user permissions with service permissions.
8. **Treating `NOFOLLOW_LINKS` in a precheck as absolute protection**, even though files can still change before opening.
9. **Logging every `IOException` as “file not found,”** masking access, format, mount, or race errors.
10. **Failing to close `EventStream`**, leaving processing threads and resources dangling beyond the job lifecycle.
11. **Expecting immediate events from a repository**, when the repository API starts by default with the next flush and may have to wait.
12. **Reading JFR files from untrusted sources without a policy**, contrary to Javadoc recommendations.

## 13. Self-Check Questions

**1. Why is `Files.exists(path)` insufficient before calling `EventStream.openFile(path)`?**

Because a directory also exists, and a file may lack read permissions or valid JFR content. Check the exact type with `Files.isRegularFile`, check readability, and **still handle `IOException` at open time**.

**2. Does `Files.isReadable(path)` returning `true` guarantee `openFile(path)` will succeed?**

No. Permissions or the path can change right after the check (TOCTOU). Even if the file is readable, its JFR data may be invalid. Actually opening and reading is decisive.

**3. Does a `recordings/` directory containing `capture.jfr` automatically become a JFR disk repository?**

No. A folder storing `.jfr` dump files differs from a repository managed by JFR. Use `openFile(capture.jfr)` for dump files; use `openRepository(directory)` only for real repositories.

**4. In the example, why does `requireReadableRepository(directory)` pass without calling `EventStream.openRepository(directory)`?**

Because the helper checks only **directory type and readability**, not whether the contents are a JFR repository. A folder created by `Files.createTempDirectory` is just an ordinary directory.

**5. Why should you not use `Files.isWritable` to reject read-only JFR files?**

`EventStream.openFile` opens a source for reading. Write permission is not a requirement for reading an existing file; requiring writability wrongly rejects valid files.

**6. Why does `EventStream.openRepository()` not take a `Path` parameter?**

It opens the repository of the **current JVM**, not an arbitrary user-provided file path.

**7. If an application must work with user-supplied paths, is checking `NOFOLLOW_LINKS` enough for security?**

No. It only affects link resolution during that specific check. You need trusted-source policies, least privilege, path restrictions, and race protections at the architecture/system level.

## 14. Applicable Official Documentation

- [Oracle Java 25 API — `jdk.jfr.consumer.EventStream`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/consumer/EventStream.html): `openFile(Path)`, `openRepository(Path)`, `openRepository()`, checked `IOException`, and trusted-source recommendations.
- [Oracle Java 25 API — `java.nio.file.Files`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html): `exists`, `isRegularFile`, `isDirectory`, `isReadable`, and limitations of permission checks.
- [Oracle Java 25 API — `java.nio.file.LinkOption`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/LinkOption.html): `NOFOLLOW_LINKS` in path checks.
- [Oracle Java 25 API — `jdk.jfr.Recording`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.jfr/jdk/jfr/Recording.html): configuring and recording JFR recordings, `dump(Path)`.
- [OpenJDK JEP 349 — JFR Event Streaming](https://openjdk.org/jeps/349): foundation of event streaming since Java 14.

**Key takeaway:** `EventStream.openFile` requires an **openable JFR recording file**; `EventStream.openRepository(Path)` requires an **actual JFR disk repository directory**. `Files.isRegularFile`, `Files.isDirectory`, and `Files.isReadable` help validate inputs and produce clear errors, but **do not replace `IOException` handling, do not prove a source is valid JFR, and do not eliminate permission/path changes after checking**.