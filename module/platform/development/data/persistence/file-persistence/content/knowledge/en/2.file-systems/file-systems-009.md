# Effects of Renaming or Deleting an Open File

A Java program may be reading or writing a file via `InputStream`, `OutputStream`, `FileChannel`, or `SeekableByteChannel` while another thread or another process renames, moves, or deletes that very file. The outcome depends on how the operating system and file system provider manage **file names** and **open handles**.

On POSIX-style systems, an open handle usually continues accessing the file object even if its name is renamed or removed from the directory. On Windows, renaming or deleting can be rejected if an open handle does not permit delete sharing. Java NIO.2 provides a unified API, yet it does not turn different file system rules into identical behavior across every platform.

This lesson belongs to module `DATA_PERSISTENCE_FILE_PERSISTENCE` and focuses on understanding handle lifecycles, predicting the impact of renames/deletes, coordinating multiple processes, and designing safe close, rename, and delete workflows.

Examples use APIs available in Java 11 and later. Code snippets illustrate method bodies; declare `throws IOException` or add appropriate exception handling when placing them into a program.

## Objectives

After this lesson, you will be able to:

- Distinguish a `Path` from an open handle such as `FileChannel`.
- Explain why renaming or deleting an open file can yield different results between POSIX and Windows.
- Predict what happens to old handles and subsequent file opens after a file name changes.
- Design workflows for closing resources, renaming, deleting, and rotating log files.
- Understand limitations of file locks and avoid assuming locks automatically prevent all renames or deletes.
- Test behavior on the application's actual operating system and file system.

## 1. Paths and Handles Are Two Different Concepts

`Path` is a Java object representing the name/location a program uses to find an object in the file system. It does not keep the file open, nor is it a fixed reference to previously opened content.

When calling `Files.newInputStream(path)` or `FileChannel.open(path, ...)`, the operating system/provider resolves the path at open time and returns an I/O resource. This resource is commonly called a handle or file descriptor at the OS level. While the resource remains open, read/write operations execute through that handle.

```java
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("data", "records.log");

try (InputStream input = Files.newInputStream(path)) {
    int firstByte = input.read();
    System.out.println(firstByte);
}
```

In the example above:

- `path` continues to represent the name `data/records.log`.
- `input` represents the resource that was successfully opened.
- Renaming or deleting the `data/records.log` entry after opening can affect name-lookup operations, yet does not necessarily invalidate the current handle immediately.
- When closing `input`, the program releases the resource per the provider's contract.

A key takeaway is that a later call to `Files.size(path)` or `Files.newInputStream(path)` resolves the path name at call time. It does not automatically reuse the object held by an older `InputStream`.

## 2. Renaming an Open File

Renaming typically changes an entry in a directory: an old name is replaced with a new name for the same file object. If the file system supports renaming within the same file system, this operation normally changes the namespace without copying the entire content.

### Typical Behavior on POSIX Systems

On POSIX-style systems, an open handle typically continues referencing the same file object after a rename. Suppose a program opens `current.log`, and another process renames it to `current.log.1`:

- The old handle continues reading/writing the already-opened object.
- The path `current.log.1` resolves to that object after the rename.
- The path `current.log` no longer points to the old object; if a new file is created with this name, new opens access the new file.

This mechanism is commonly used for log rotation on Unix/Linux. However, if the logging process keeps the same handle, it continues writing to the renamed file. It does not automatically switch to the newly created file at `current.log`.

### Behavior on Windows and Other Providers

On Windows, the ability to rename an open file depends on how the handle was opened, the sharing flags used by the provider, the file system, and other programs holding handles. If a handle does not allow delete/rename sharing, the operation can fail with `IOException` or a specific exception subclass such as `AccessDeniedException`.

Do not write logic assuming renaming an open file always succeeds or always fails. Java NIO.2 strives to offer a consistent API, but the final outcome still depends on the provider and operating system.

### Example of Old and New Paths

Suppose a program opens a file before renaming:

```java
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path current = Path.of("data", "current.log");

// Example assumes current.log already exists.
try (FileChannel channel = FileChannel.open(
        current, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
    // channel holds the resource for the file opened at this moment.
    // Another process might attempt to rename current.log here.
    // Outcome and ability to keep using channel depend on the platform.
}
```

The snippet only illustrates handle lifecycle; do not use it to claim renaming succeeds on every operating system. If an application needs portable behavior, coordinate to close handles before renaming.

## 3. Deleting an Open File

Deleting a file also requires distinguishing removing the **directory name** from reclaiming the data object referenced by open handles.

### On POSIX Systems

The `unlink` operation normally removes an entry from a directory. If an open handle to that object still exists, the process holding the handle can normally keep reading/writing. The file name no longer exists for other processes to open by the old path. The object's space is only reclaimed after no linked entries and no open handles reference it.

Therefore, the following scenario can occur:

1. Process A opens `data.bin`.
2. Process B deletes the name `data.bin`.
3. `Files.exists(Path.of("data.bin"))` may return `false`.
4. Process A's open handle may still read remaining data or continue writing, depending on open mode and error state.
5. Only after process A closes the last handle and no hard links remain can the system reclaim the data.

This also explains why a large file removed from a directory has not yet freed disk space: a process still holds an open handle.

### On Windows

On Windows, deleting an open file can be denied if the current handle or a handle from another process does not allow delete sharing. Java applications typically receive an I/O error rather than being able to rely on continued access after deletion as on POSIX.

Certain open modes and file systems may allow marking for deletion or deferring deletion until handles close. These details depend on the platform and provider. Treat the outcome of deleting an open file as behavior to test, not a portable contract.

### `Files.delete` Does Not Close Other Programs' Handles

`Files.delete(path)` and `Files.deleteIfExists(path)` operate on the path name. They do not locate all open `InputStream`, `OutputStream`, or `FileChannel` instances in the JVM or other processes to close them on your behalf.

```java
Path path = Path.of("data", "temporary.bin");

try {
    Files.deleteIfExists(path);
} catch (java.nio.file.AccessDeniedException e) {
    // Could be due to permissions, an open handle, or file system policy.
    // Log the error and handle according to application policy.
}
```

`AccessDeniedException` does not prove that the sole cause is an open file. Access permissions, ACLs, read-only status, network file systems, or provider errors can also cause this error. Log the path and underlying exception for diagnosis.

## 4. What Happens When Reopening the Path?

This is an error-prone area in applications handling logs, caches, or long-lived data files.

Suppose `current.log` is open. A process renames that file to `current.log.1`, then creates a new `current.log`. On POSIX systems:

| Operation | Old handle | New open by path |
|---|---|---|
| Before rename | Points to the original log file | Opens the original log file |
| After rename | Still points to the original log file | `current.log` no longer exists if not recreated yet |
| After creating new `current.log` | Still points to the original log file, now named `current.log.1` | Opens the new file at `current.log` |

As a result, a process continuously logging with the old `FileChannel` may write into the archived file, while another process reading the new `current.log` sees none of the newly written lines. This is a common cause of log rotation producing multiple files while data ends up in an unexpected file name.

On Windows, the rename step may fail while the old handle is open, halting the sequence at the first step. When designing a log rotation solution, choose an explicit coordination mechanism instead of assuming the same sequence works identically on every platform.

## 5. Portable Workflow: Close Before Renaming or Deleting

If the application controls the resource lifecycle, the most predictable approach is finishing I/O, closing the stream/channel, and only then renaming or deleting. Use `try-with-resources` to ensure `close()` is called even when exceptions occur.

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

Path current = Path.of("data", "current.log");
Path archived = Path.of("data", "current.log.1");

try (var writer = Files.newBufferedWriter(
        current, StandardCharsets.UTF_8)) {
    writer.write("application started");
    writer.newLine();
}

// Writer is closed before renaming.
Files.move(current, archived, StandardCopyOption.REPLACE_EXISTING);
```

Similarly, when deleting:

```java
Path temporary = Path.of("data", "temporary.bin");

try (var input = Files.newInputStream(temporary)) {
    // Finish reading and processing data.
}

Files.deleteIfExists(temporary);
```

Closing the application's own resource does not guarantee no other process has the file open. If multiple processes share a file, add an application-level coordination protocol such as locking, job state, or a single process responsible for managing file lifecycles.

## 6. Rotating Log Files

A log rotation workflow typically involves stopping writes, closing the current handle, renaming the old log, creating a new log, and reopening the new log. These steps must be coordinated so records are not lost and two processes do not unexpectedly write to different files.

A Java process can implement a writer lifecycle like this:

```java
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

private final Path log = Path.of("data", "current.log");

void appendRecord(String record) throws IOException {
    try (BufferedWriter writer = Files.newBufferedWriter(
            log,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND)) {
        writer.write(record);
        writer.newLine();
    }
}
```

This example is a method inside a log manager class; it opens and closes the file on each write to illustrate not holding handles open long. Under high write load, opening and closing per record can incur significant overhead; real applications typically use a long-lived writer with a rotation mechanism using locks or control messages. In that case, the process must close the writer before renaming and reopen it afterward.

If multiple threads inside the same JVM call `appendRecord`, synchronization is needed to prevent interleaved records or rotation races. If multiple processes write concurrently, in-JVM synchronization is insufficient; a cross-process coordination mechanism is required along with explicit rules on which process is allowed to rotate.

## 7. Do File Locks Prevent Renaming or Deleting?

Java NIO.2 provides `FileLock` via `FileChannel.lock()` and `tryLock()`. File locks can help multiple processes follow a coordination protocol when reading/writing shared data.

```java
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path lockPath = Path.of("data", "records.lock");

try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    // Critical section requiring coordination across processes.
}
```

Do not interpret `FileLock` as a system-wide prohibition against all renames or deletes:

- File locks may be advisory or mandatory depending on the operating system and file system. With advisory locks, a process ignoring the protocol can still read/write or modify the file.
- Locks protect the locked byte range according to the provider's mechanism; they do not automatically turn multi-file operations into transactions.
- Locks are held on behalf of the JVM and have limitations when synchronizing multiple threads within the same JVM. Overlapping locks in the same JVM can throw `OverlappingFileLockException`.
- Closing the associated channel releases locks held by that channel. Therefore, manage channel and lock lifecycles consistently.
- Renaming or deleting a locked file may be allowed or denied depending on the platform. Do not rely on `FileLock` as a portable anti-deletion guarantee.

A common design pattern is using a dedicated lock file, such as `records.lock`, as a coordination point for all processes. Every process must acquire the same lock before reading/writing/renaming/deleting the associated data and release it afterward. Define how to handle crashed processes, released locks, timeouts, and access permissions. If one process fails to follow the protocol, consistency can still be broken.

The lock file should maintain a stable name and location for as long as processes coordinate. Never delete and recreate `records.lock` while another process may be locking it: on POSIX-style file systems, a new process may open a new file object under the same name, causing two groups of processes to unintentionally lock two different objects.

## 8. `DELETE_ON_CLOSE` and Temporary File Lifecycles

`StandardOpenOption.DELETE_ON_CLOSE` asks the provider to attempt deleting the file when the channel/stream is closed. This option is useful for temporary files that only need to exist during processing:

```java
import java.nio.channels.SeekableByteChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path temporary = Files.createTempFile("work-", ".tmp");

try (SeekableByteChannel channel = Files.newByteChannel(
        temporary,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE,
        StandardOpenOption.DELETE_ON_CLOSE)) {
    // Read/write temporary data via channel.
}
```

`DELETE_ON_CLOSE` is a request to the provider and may not be supported uniformly. Java documentation describes it as a best-effort deletion on close; behavior and the timing of when the name disappears can vary across systems. Do not use this option as a substitute for a controlled deletion workflow on critical data. If the application must guarantee cleanup, handle exceptions on close and include a startup cleanup pass for leftover temporary files.

## 9. Race Conditions When Renaming or Deleting

### Checking Existence Before Acting

The following code has a race window:

```java
if (Files.exists(path)) {
    Files.delete(path);
}
```

Another process can delete, rename, or replace the file between the two calls. `Files.exists` only reflects status observed at check time and can also return `false` when status cannot be determined. If the goal is to delete if present, call `Files.deleteIfExists(path)` directly and handle exceptions.

Even `deleteIfExists` does not form a transaction with other operations. If multiple processes can modify the namespace concurrently, use a coordination protocol or design file names/manifests to identify data versions.

### Renaming and Then Reopening by the Old Name

After `Files.move(oldPath, newPath)` succeeds, opening `oldPath` can fail because that name no longer exists. If the application wants to continue writing, it must open `newPath` or create a new file per the defined workflow. Do not hold an old `Path` in configuration and assume it updates itself after a rename.

### Replacing an Open Target File

When moving another file onto an existing target name, the provider may reject the operation if the target file is open or has incompatible sharing rules. On systems that permit replacing the entry, old handles may keep pointing to the old object while new opens by the target name access the new content. Test this scenario if the application uses `REPLACE_EXISTING`.

If the requirement is for the target name to switch from the old version to the new version in one namespace operation, consider `Files.move` with `StandardCopyOption.ATOMIC_MOVE` when supported by the provider. This option can throw `AtomicMoveNotSupportedException`; it does not provide an atomic transaction across multiple files, nor does it guarantee data has been durably synced to the device. When the target already exists, replacement behavior in atomic mode also depends on the implementation. Define an error policy and test on the deployment file system.

### Deleting While a Writer Is Still Active

On POSIX systems, a writer holding a handle may continue writing to an unlinked object. Those bytes will no longer appear in a new open by the old path. On other platforms, deletion may be blocked. Either case can lead to inability to recover data if the application lacks proper close and state-verification workflows.

## 10. Design and Testing Guidelines

When designing a file lifecycle, answer these questions explicitly:

1. Which component owns the handle and is responsible for closing it?
2. Which threads or processes are permitted to rename, replace, or delete the file?
3. During log rotation, must an open writer be closed and reopened?
4. If renaming or deleting fails because another handle is open, will the application retry, report an error, or defer the operation?
5. If the process stops between steps, what state distinguishes the current file, archive files, and temporary files?
6. Where is the cross-process lock placed, and do all processes follow the exact same protocol?

Test at least the following scenarios:

- Renaming a file currently open by the same JVM.
- Deleting a file currently open by the same JVM.
- Renaming and deleting while another Java process holds an open handle.
- Reopening the old name after renaming and opening the new name after creating a new file.
- Replacing an open target file using `REPLACE_EXISTING`.
- Rotating logs while a writer is writing and verifying every record appears in the right file.
- Normal channel closing, exception-triggered closing, and temporary file cleanup.
- Running the test cases on Windows and Linux/macOS if the product supports those platforms.

When testing, record the operating system, Java version, file system, path type (local drive, network share, container, or virtual file system), open options, and full exceptions. Never generalize results from a single development machine to all deployment environments.

## 11. Practical Principles

- `Path` is a name/location resolved upon operation; `FileChannel` or a stream holds the opened resource.
- Renaming generally changes the namespace. Old handles may keep accessing the old object, while new opens by name may access a different object.
- On POSIX, unlinking typically removes the name without reclaiming contents while open handles remain. On Windows, deleting/renaming may be blocked depending on how handles were opened.
- Java NIO.2 does not guarantee identical behavior for renaming/deleting open files across all providers.
- When you control the lifecycle, close streams/channels before renaming or deleting.
- Use `try-with-resources`, handle exceptions, and log sufficient context.
- Use `FileLock` as part of a coordination protocol; do not treat it as an absolute guarantee against renaming/deleting.
- For log rotation or multi-process data, specify file ownership, operation ordering, locking, and error recovery clearly.

## Practice Exercise

Write a Java program that opens `sample.log` with `FileChannel`, writes a line, and holds the channel open while another task attempts to rename the file to `sample.log.1`. Record the result on your operating system. Then create a new `sample.log` and compare the content written via the old channel with the content seen when reopening `sample.log`.

Next, repeat the experiment with deleting an open file. Check whether the old handle can still read/write, whether the path still exists, and when disk space changes. Run the same program on at least two operating systems if possible.

Finally, modify the program to close the channel before renaming/deleting, add cross-process locking for the rotation operation, and simulate the process stopping midway. Verify that after restarting, the program accurately identifies the current log, archived logs, and any leftover temporary files.
