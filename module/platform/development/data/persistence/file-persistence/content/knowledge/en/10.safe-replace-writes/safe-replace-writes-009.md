# Coordinating Safe Replacement Writes with Readers Holding Open Files

In file-based storage applications, one process may need to replace the contents of a file while another process is reading it. For example, the application updates a configuration file, swaps a data snapshot, refreshes an index, or publishes a new state record. If the writer overwrites the file currently used by a reader directly, the reader may see only partially written data. On some operating systems, the replacement operation can even fail because the reader holds an open handle.

To replace safely, you must understand the relationship between a pathname, an open handle, and the actual file object. Then choose an appropriate coordination protocol: readers and writers share a lock, the writer performs atomic replacement via a temporary file, or data is stored as immutable versions and published through a small pointer.

## 1. Pathnames and open handles are two different things

A path such as **data/current.bin** is a name the filesystem uses to locate an object. When an application opens the file, the operating system returns a handle or file descriptor bound to the opened object. That handle is the resource used by streams or FileChannel to read and write.

A pathname can be changed to point to another object while a reader still holds the old handle. Exact behavior depends on the operating system and filesystem:

- On many POSIX-style filesystems, if an open file is renamed or replaced via rename, already-open handles generally continue referencing the old contents. Existing readers can continue reading the old object; a new open via the pathname receives the new object.
- On Windows, renaming or replacing an open file depends on the sharing mode the handle was opened with and the filesystem provider in use. The operation may succeed, or fail because the open handle does not allow deleting/renaming the object.
- Java NIO does not provide a uniform guarantee that every provider can replace an open target file. You must test on the actual deployment operating system, filesystem, and JDK.

Example of a reader holding an open handle:

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path file = Path.of("data", "settings.txt");

try (BufferedReader reader =
         Files.newBufferedReader(file, StandardCharsets.UTF_8)) {
    String firstLine = reader.readLine();

    // While the reader is still open, another process wants to replace the file.
    // Rename/replace behavior depends on the OS and provider.

    String secondLine = reader.readLine();
}
~~~

The reader reads through the already-open handle. If the path is replaced in the meantime, do not assume the reader will automatically switch to the new contents. The reader needs a consistent snapshot: read the entire version it opened, and only open the new version on the next read.

### Avoid overwriting an actively read file directly

The following approach can cause readers to observe changing contents:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

Path file = Path.of("data", "settings.txt");
String newContent = "theme=dark";

Files.writeString(
    file,
    newContent,
    StandardCharsets.UTF_8,
    StandardOpenOption.TRUNCATE_EXISTING,
    StandardOpenOption.WRITE
);
~~~

**TRUNCATE_EXISTING** erases the old contents before writing the new contents. If a reader is reading the same file object, it may hit premature EOF, see only partial new contents, or read a byte combination corresponding to no complete version.

Safe replacement requires creating the new contents in a separate object, completing and validating it, and only then publishing the name or pointer pointing to that object.

## 2. Three guarantees to distinguish

A replacement protocol typically requires three different kinds of guarantees:

| Guarantee | Question to answer | Common mechanism |
|---|---|---|
| Atomic visibility | Do readers see the entire old version or the entire new version? | Temporary file and atomic move; version pointer |
| Coordination | Can the writer replace while readers are using the file? | Shared locks, leases, or handle rules |
| Durability | After reporting success, does data survive a crash or power loss? | Flush, FileChannel.force, platform-specific directory entry sync |

These three guarantees do not substitute for each other. An atomic move can transition a pathname from the old version to the new version at one point in time, yet does not necessarily wait for old readers to close handles. FileLock can coordinate protocol-compliant processes, yet does not automatically synchronize data to the device. force can request synchronizing file contents, yet does not stop readers from seeing an in-place overwritten file.

Therefore, describe the application's requirements accurately before choosing APIs.

## 3. Strategy A: sibling temporary file then atomic move

A common pattern is:

1. Create a unique temporary file in the same directory as the target file.
2. Write all new contents to the temporary file.
3. Flush streams and call force if durability requires it.
4. Close the temporary file to release the writer handle.
5. Validate the written contents.
6. Replace the target path with the temporary file via atomic move if supported by the provider.
7. Retain or clean up old versions according to reader policy.

The temporary file should reside in the same directory as the target because that usually places source and target on the same filesystem. A rename within the same filesystem is much more likely to support atomicity than moving across volumes.

~~~mermaid
flowchart TD
    A["Create temp file next to target file"] --> B["Write all contents"]
    B --> C["Flush and force as required"]
    C --> D["Close writer handle"]
    D --> E["Validate temp file"]
    E --> F["Atomic move to replace target path"]
    F --> G["New readers open new version"]
    F --> H["Old readers continue on old handle if OS allows"]
~~~

Example of writing a temporary file and requesting content synchronization:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

static Path writeTemporaryFile(Path target, String content)
        throws IOException {

    Path parent = target.toAbsolutePath().normalize().getParent();
    if (parent == null || target.getFileName() == null) {
        throw new IOException("Could not determine target directory");
    }

    Files.createDirectories(parent);

    Path temporary = parent.resolve(
        target.getFileName() + "." + UUID.randomUUID() + ".tmp"
    );

    byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

    try (FileChannel channel = FileChannel.open(
            temporary,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {

        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    } catch (IOException e) {
        try {
            Files.deleteIfExists(temporary);
        } catch (IOException cleanupError) {
            e.addSuppressed(cleanupError);
        }
        throw e;
    }

    return temporary;
}
~~~

The function returns the written and closed temporary file. The caller must validate the contents before publishing. If validation or publishing fails, the temporary file must be kept for controlled retry or deleted once confirmed no longer in use.

### Replacing with ATOMIC_MOVE

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void replaceAtomically(Path temporary, Path target)
        throws IOException {

    Files.move(
        temporary,
        target,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING
    );
}
~~~

**ATOMIC_MOVE** requests the provider to perform the move as an atomic operation. If unsupported, **AtomicMoveNotSupportedException** may occur. Never silently switch to copy-then-delete and still regard it as an atomic replacement.

One point requires separate testing: when using ATOMIC_MOVE and target already exists, whether the provider replaces target or rejects the operation may be implementation-dependent. REPLACE_EXISTING does not make every filesystem behave identically when combined with ATOMIC_MOVE. Test the existing-target case in the deployment environment.

If atomic replacement fails because target is open or the provider disallows replacement, keep the old target file. Do not delete target first and then move the temporary file, because between the two operations readers may see the path missing. Nor overwrite target directly as a fallback.

## 4. Which version will a reader holding an open file see?

The answer depends on when the reader opened the file and how the filesystem handles renames:

| Timing | What the reader may observe |
|---|---|
| Reader opens file before writer creates temp file | Reader holds handle to old version |
| Writer writes temp file | Existing reader continues reading old file; new reader via target path still opens old version |
| Writer successfully replaces path | New opens via target path select new version |
| Existing reader keeps reading after replacement | On POSIX typically continues reading old object; on other platforms depends on semantics and share mode |
| Reader opens after commit | Reader receives new version if commit completed |

Crucially, readers should not reopen the path mid-way to read different parts of the same snapshot. For example, reading the header from the old version and reopening the path to read the payload can combine two incompatible versions.

Open the file once, read the entire snapshot through the same stream/channel, and then close:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readSnapshot(Path file) throws IOException {
    try (FileChannel channel = FileChannel.open(
            file,
            StandardOpenOption.READ)) {

        long size = channel.size();
        if (size > Integer.MAX_VALUE) {
            throw new IOException("File too large for byte array");
        }

        ByteBuffer buffer = ByteBuffer.allocate((int) size);
        long totalRead = 0;
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count == -1) {
                break;
            }
            if (count == 0) {
                continue;
            }
            totalRead += count;
        }

        if (totalRead != size) {
            throw new IOException("File changed or was truncated while reading");
        }

        buffer.flip();
        byte[] result = new byte[buffer.remaining()];
        buffer.get(result);
        return result;
    }
}
~~~

This example fits moderately sized files and assumes contents are not modified in place during reading. For large files, read in blocks or stream directly; still hold the same handle until finished. If exact size checking is needed, verify actual bytes read and checksum instead of relying solely on pre-read size.

Closing readers promptly upon completion reduces handle hold time, especially on Windows and providers with restrictions on deleting/renaming open files. Always use **try-with-resources** to close streams or channels even when exceptions occur.

## 5. Strategy B: readers and writers both obey a lock

If business rules require that the writer only replace after all current readers have closed the file, a coordination protocol is needed. The simplest approach is using a shared exclusive lock:

- Readers acquire the lock before opening the file.
- Readers read and close the file while holding the lock.
- The writer creates and validates the temporary file outside the lock.
- The writer acquires the same lock, replaces the target file, then releases the lock.
- Every participating process must use the exact lock file and the same rules.

With this protocol, the writer cannot replace while a cooperating reader is reading. The drawback is that readers and writers are serialized; readers also cannot read concurrently if all take an exclusive lock.

### Using a stable lock file

Do not lock the data file itself that is going to be replaced. Use a separate lock file, such as **locks/store.lock**. The lock file must retain its filesystem identity throughout the application's lifecycle:

- Do not delete the lock file after each use.
- Do not replace or rename the lock file.
- All processes use the same lock file path.
- Only replace the data file after acquiring the lock.

If the lock file itself is replaced while a process holds the lock, another process may open a different file object with the same name and lock a different object. Processes then think they are coordinating while actually not sharing a lock.

### Example of exclusive lock within one JVM and across processes

FileLock coordinates across processes when supported by the provider and filesystem. Within the same JVM, overlapping locks on the same region can throw **OverlappingFileLockException** instead of waiting. A local Java lock serializes threads before requesting FileLock:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}

final class StoreLock {
    private static final ReentrantLock JVM_LOCK = new ReentrantLock();

    static void withExclusiveLock(Path lockPath, IOAction action)
            throws IOException {

        JVM_LOCK.lock();
        try {
            Path parent = lockPath.toAbsolutePath().normalize().getParent();
            if (parent != null) {
                Files.createDirectories(parent);
            }

            try (FileChannel channel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
                 FileLock lock = channel.lock()) {

                if (!lock.isValid()) {
                    throw new IOException("Lock is no longer valid");
                }

                action.run();
            }
        } finally {
            JVM_LOCK.unlock();
        }
    }
}
~~~

The example above uses a single JVM lock for a simple data store so all operations are serialized within that process. For multiple independent stores, manage a separate local lock for each normalized lock path. All readers and writers in the same application must go through the same mechanism.

Readers hold the lock throughout opening and reading the file:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

static String readUnderLock(Path lockFile, Path dataFile)
        throws IOException {

    final String[] content = new String[1];

    StoreLock.withExclusiveLock(lockFile, () -> {
        content[0] = Files.readString(dataFile, StandardCharsets.UTF_8);
    });

    return content[0];
}
~~~

The writer prepares the temporary file beforehand, and only holds the lock during the replacement step:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static void publishUnderLock(
        Path lockFile,
        Path temporary,
        Path target) throws IOException {

    StoreLock.withExclusiveLock(lockFile, () -> {
        replaceAtomically(temporary, target);
    });
}
~~~

A reader that acquired the lock first will finish reading and close the file before the writer can acquire the lock. If the writer acquires the lock first, the reader will wait until replacement completes before opening the file. This only holds when all accessing processes obey the protocol.

### Limits of FileLock

FileLock is not a mechanism that forces every program on the machine to close files:

- Locks are typically advisory; a process not participating in the protocol can still read or write.
- Lock support and behavior on network filesystems depend on the provider, OS, and server.
- Shared locks may not be supported or may be upgraded to exclusive locks.
- Within the same JVM, overlapping lock regions can cause OverlappingFileLockException.
- Locking a data file and then replacing that file itself is an error-prone design; lock a separate stable lock file instead.

The example above deliberately uses an exclusive lock for both readers and writers for easy verification. If multiple concurrent readers are needed, an application-level read/write lock protocol can be built and paired with shared inter-process FileLocks when supported by the provider. Lock sharing within the same JVM must be handled separately; you cannot simply have each reader call lock on the same region and expect all calls to wait cleanly for one another.

## 6. Handling readers holding handles on Windows

On Windows, a replacement operation may be rejected if the file is open via a handle that does not allow deletion or renaming. Java NIO does not provide an independent, portable share-mode option across all providers, so applications must be designed to close handles promptly and handle replacement errors.

Practical rules:

- Use try-with-resources and never keep readers open longer than necessary.
- Do not open a file solely to inspect metadata and keep the handle cached.
- Do not hold streams or channels in global fields if contents may be replaced.
- Avoid memory mapping for frequently replaced files unless mapping lifecycles can be managed.
- Use a lock file if readers and writers can follow the same protocol.
- If the provider reports a transient sharing-violation error, bounded retries can be attempted after the reader closes its handle.
- Distinguish transient sharing errors from true permission errors; do not retry every **AccessDeniedException** infinitely.

### Memory-mapped files require special attention

**FileChannel.map()** creates a memory region mapped to the file. Mapping lifecycles differ from regular stream lifecycles; Java has no portable API to proactively unmap a MappedByteBuffer immediately. In some environments, lingering mappings can delay or fail file replacement or deletion.

If a file is replaced frequently:

- Prefer regular streams or FileChannel reads.
- Or write each version as a separate immutable file, so old mappings never need to be replaced in place.
- Only delete old versions when certain no mappings or readers are still using them.
- Do not rely on garbage collection as a predictable unmap timing.

### Bounded retry

If an error is identified as a transient sharing conflict on the deployment platform, the application can wait briefly and retry a few times. Retries must be bounded and logged:

~~~java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

static void replaceWithBoundedRetry(
        Path temporary,
        Path target,
        int maxAttempts) throws IOException {

    if (maxAttempts < 1) {
        throw new IllegalArgumentException("maxAttempts must be greater than 0");
    }

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            replaceAtomically(temporary, target);
            return;
        } catch (AccessDeniedException e) {
            if (attempt == maxAttempts) {
                throw e;
            }

            try {
                TimeUnit.MILLISECONDS.sleep(50L * attempt);
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                throw new IOException(
                    "Interrupted while waiting to retry replacement", interrupted);
            }
        }
    }
}
~~~

The snippet illustrates a short retry policy; **AccessDeniedException** can also indicate missing permissions or security policy, not just sharing violations. In production, only retry when the cause is classified as transient per the provider or platform. Do not delete the target file, do not overwrite in place, and do not loop infinitely to mask configuration errors.

## 7. Strategy C: immutable versions and a current pointer

When readers may keep files open for a long time, or when the system must run across multiple operating systems, a more scalable approach is not replacing the data file currently being read. Each update creates a new version file with a unique name; a small pointer file indicates which version is active.

Example structure:

~~~text
store/
├── versions/
│   ├── config-6f20.json
│   └── config-8a31.json
├── control/
│   └── current.txt
└── locks/
    └── publish.lock
~~~

Readers open immutable version files. The writer creates a new version and only replaces the `current` file. Data files held by readers are never overwritten or renamed, so readers' ability to continue reading does not depend on being able to replace an open target.

### Writer workflow

1. Generate a unique new version name.
2. Write all contents to the version file using CREATE_NEW.
3. Call force per durability requirements and close the channel.
4. Validate contents and checksum.
5. Acquire a stable publish lock.
6. Write the new pointer to a temporary file in the control directory, force, and close.
7. Atomically move the temporary file to replace current.
8. Release the lock; retain old versions per retention.

The new version file does not need to be renamed after creation. If updating the pointer fails, the new version is simply an unpublished file; current still points to the old version. It can be retried or orphaned versions cleaned up after verification.

### Reader workflow

1. Acquire a short lock while reading current and validating the version ID.
2. Open a handle to the corresponding version file before releasing the lock.
3. Release the lock.
4. Read all data through the opened handle.
5. Close the handle when finished.

Opening the handle while holding the lock avoids a race between reading the pointer and opening the version file. Once the handle is open, the writer can publish a new version while the current reader still reads the old snapshot.

If a reader does not hold the lock while opening the version, cleanup could delete the old version after the reader reads the pointer but before it opens the file. The reader would then have selected the right version but have no file left to open.

### Example of writing an immutable version

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

static Path writeVersion(Path versionsDirectory, String content)
        throws IOException {

    Files.createDirectories(versionsDirectory);

    Path version = versionsDirectory.resolve(
        "config-" + UUID.randomUUID() + ".json"
    );

    byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

    try (FileChannel channel = FileChannel.open(
            version,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {

        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    }

    return version;
}
~~~

A unique version name keeps the writer from having to open an active data file in truncate mode. Once the function returns, the channel is closed and the version is ready for validation or publication.

### Example of reading pointer and opening version

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.regex.Pattern;

static FileChannel openVersionFromPointer(
        Path controlDirectory,
        Path versionsDirectory) throws IOException {

    Path pointer = controlDirectory.resolve("current.txt");
    String versionName = Files.readString(
        pointer,
        StandardCharsets.UTF_8
    ).trim();

    if (!Pattern.matches("config-[A-Za-z0-9-]+[.]json", versionName)) {
        throw new IOException("Invalid version pointer");
    }

    Path normalizedRoot = versionsDirectory.toAbsolutePath().normalize();
    Path version = normalizedRoot.resolve(versionName).normalize();

    if (!version.startsWith(normalizedRoot)) {
        throw new IOException("Version is outside allowed directory");
    }

    Path realRoot = normalizedRoot.toRealPath();
    Path realVersion = version.toRealPath();
    if (!realVersion.startsWith(realRoot)) {
        throw new IOException("Real version path is outside allowed directory");
    }

    // Caller must invoke this inside a region coordinated with publisher/cleanup.
    // Handle is opened before releasing the lock; caller owns and must close channel.
    return FileChannel.open(realVersion, StandardOpenOption.READ);
}
~~~

The example focuses on opening the handle after validating the version name. In real applications, reading the pointer and opening the channel must reside inside the same lock region as described above. If a manifest contains complex paths, validate real paths and symbolic links just like any path coming from metadata.

The caller can hold the lock while reading the pointer and opening the version by storing the opened handle and returning it after the lock is released:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;

static FileChannel openCurrentVersion(
        Path lockFile,
        Path controlDirectory,
        Path versionsDirectory) throws IOException {

    final FileChannel[] opened = new FileChannel[1];

    StoreLock.withExclusiveLock(lockFile, () -> {
        opened[0] = openVersionFromPointer(
            controlDirectory,
            versionsDirectory
        );
    });

    return opened[0];
}
~~~

The caller is responsible for closing the returned FileChannel. The reader can read the channel after the lock is released because the handle is bound to a specific version; cleanup must respect retention or leases before deleting old versions.

### Updating the pointer

The pointer holds only a short version name. The writer writes a temporary file and replaces current using atomic move:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;
import java.util.regex.Pattern;

static void updatePointer(Path controlDirectory, String versionName)
        throws IOException {

    if (!Pattern.matches("config-[A-Za-z0-9-]+[.]json", versionName)) {
        throw new IllegalArgumentException("Invalid version name");
    }

    Files.createDirectories(controlDirectory);

    Path pointer = controlDirectory.resolve("current.txt");
    Path temporary = controlDirectory.resolve(
        "current-" + UUID.randomUUID() + ".tmp"
    );

    try {
        Files.writeString(
            temporary,
            versionName,
            StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE
        );

        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE)) {
            channel.force(true);
        }

        Files.move(
            temporary,
            pointer,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
    } catch (IOException e) {
        try {
            Files.deleteIfExists(temporary);
        } catch (IOException cleanupError) {
            e.addSuppressed(cleanupError);
        }
        throw e;
    }
}
~~~

Call this function while holding the publish lock. On Windows, readers might hold the current pointer open very briefly; replacing the pointer may still require a coordination lock or bounded retries for classified sharing errors. Version data files are not replaced, so readers holding handles to versions do not block the publisher from publishing new versions.

## 8. Retaining old versions for readers and cleanup

Do not delete the old version immediately after current changes. Readers may have already read the old pointer and be actively using that version file. There are two ways to manage lifecycle:

### Time-based retention

Keep old versions longer than the maximum read duration allowed by the system. This approach is simple when readers have clear processing time bounds.

- Keep a certain number of recent versions.
- Keep old versions at least longer than the maximum time a reader can run.
- Cleanup only deletes versions that are no longer current and have exceeded the retention window.
- If an open file causes delete to fail on Windows, record it and retry later; do not treat delete failure as a reason for forced deletion.

### Per-version leases or locks

If readers can run indefinitely, use a separate lease or lock per version. Readers hold a lease for the duration of use; cleanup only deletes a version when no valid leases remain.

Leases need expiration and renewal mechanisms to handle readers dying abruptly. If using only file locks, cleanup can attempt acquiring an exclusive lock on the lease file before deleting. Respect the limits of FileLock within the same JVM and on network filesystems.

Do not deduce that a version no longer pointed to by current is definitely unused by any reader. Current only indicates the new version chosen for new readers; it does not describe readers that already opened the old version.

## 9. Choosing the right protocol

| Scenario | Suitable protocol | Reason |
|---|---|---|
| Small file, fast readers, and all processes cooperate | Shared lock around read/replace operations | Simple, writer waits for readers to close |
| Long-lived reader handles, many concurrent readers needed | Immutable versions and current pointer | Never replaces data files readers hold open |
| Single target file needing atomic replacement and provider supports it | Temp sibling + atomic move | New readers see old or new version |
| Windows may hold target open | Lock protocol or immutable versions; retry transient sharing errors | Avoids relying on replacing an open target |
| Memory-mapped files | Immutable versions and retention/leases | Mappings have lifecycles hard to close proactively |
| Network filesystems or multiple machines writing | Coordination mechanism tested on that environment | FileLock and atomic move may vary across providers |

Strategies can be combined. For example, use immutable generations for large data, atomic move for a small pointer, and FileLock for updating the pointer. Readers only hold the lock while reading the pointer and opening the version; afterward, they read the version outside the lock.

## 10. Recovering from interrupted replacement

The writer can stop at any step. The protocol must ensure the old target file remains valid until the commit point completes.

| Failure point | Possible remaining state | Handling |
|---|---|---|
| Before creating temp file | Old target file intact | Can restart |
| While writing temp file | Temp file missing or incomplete | Do not publish; delete or quarantine after verification |
| After force, before validation | Temp file written but unconfirmed | Re-run validation |
| After validation, before move | Temp file valid; target still old version | Can retry commit |
| Atomic move fails | Old target should remain in use; temp file may remain | Classify error, retry, or report error |
| After successful move | Target path points to new version | Verify new version and continue serving |
| After commit, before directory sync | New name may not be durable across power loss on some filesystems | Recover per platform durability guarantees |

Do not use the mere existence of a temporary file as proof it is ready. On restart, only publish a temporary file if metadata authenticates the transaction, checksum matches, and recovery policy permits it. If state cannot be determined, quarantine for investigation.

### Temporary files need controlled cleanup

Temporary files may be left behind after a crash. A cleanup task should:

- Scan only temporary filename patterns created by the application.
- Skip files that are recent or owned by a transaction.
- Use locks or leases to avoid deleting files a writer is creating.
- Verify the file is neither the current target nor a version in use by readers.
- Log transaction ID, file age, and deletion reason.
- Have age thresholds and size limits so pending files do not grow unbounded.

Do not blindly clean up every file with a **.tmp** suffix if the directory may contain temporary files from other components.

## 11. Atomic visibility does not equal durability

An atomic move allows readers opening the path at different times to select one complete version per provider semantics. That does not by itself guarantee the new version is durable after power loss.

To increase durability:

1. Write the entire temporary file.
2. Call **FileChannel.force(true)** if synchronizing file contents and metadata is needed.
3. Close the temporary file.
4. Perform atomic move.
5. If ensuring the post-rename directory entry is durable is needed, use a directory synchronization mechanism supported on the specific platform.

Java NIO does not provide a uniform portable API to force a directory across all filesystems. Some providers allow opening a directory with FileChannel, while some providers do not support it or have different semantics. Therefore, do not claim power-loss guarantees based solely on forcing the temporary file.

Also distinguish **flush()** from **force()**:

- **flush()** pushes data out of Java-layer buffers down to the underlying stream.
- **force(true)** requests synchronizing updates to the file's contents and metadata per the provider.
- Neither replaces transaction design, atomic commit, backups, and recovery testing.

If high durability is required, explicitly identify the filesystem, device, operating system, mount options, and recovery workflow. Test by stopping processes or simulating power failures in a controllable environment.

## 12. Testing coordinated readers and writers

Tests must verify both sides: readers opened before commit continue reading their snapshot, while readers opened after commit receive the new version. At the same time, verify the writer does not expose temporary files or partially written files.

Scenarios to include:

| Scenario | Expected outcome |
|---|---|
| Reader opens before temp creation | Reader reads old version |
| Temp is being written | New readers still read old target |
| Validation fails | Old target unchanged |
| Atomic move succeeds | New readers opening target receive new version |
| Reader holds target open on Windows | Replace may fail per share mode; old target remains intact |
| Readers and writers share a lock | Writer waits for reader to release lock |
| Writer fails to acquire lock | Target is not replaced |
| Retries exhausted | Reports error and keeps old target |
| Version pointer changes | New readers select new version; old readers continue using opened version |
| Cleanup runs while reader uses old version | Old version is not deleted yet |
| Crash before commit | Old version still selected |
| Crash after commit | Recovery verifies pointer and new version |

### JUnit: old reader and new reader using two generations

The example below tests the immutable-version strategy. A reader opens the old version before the pointer changes; after commit, that reader still reads old contents, while a new reader reads the new version:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assumptions.assumeTrue;

import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class VersionedReadTest {
    @TempDir
    Path temporaryDirectory;

    @Test
    void existingReaderKeepsOldVersionAfterPointerChanges() throws IOException {
        Path versions = Files.createDirectory(
            temporaryDirectory.resolve("versions")
        );
        Path control = Files.createDirectory(
            temporaryDirectory.resolve("control")
        );

        Path oldVersion = versions.resolve("config-old.json");
        Path newVersion = versions.resolve("config-new.json");
        Files.writeString(oldVersion, "old", StandardCharsets.UTF_8);

        Path pointer = control.resolve("current.txt");
        Files.writeString(pointer, oldVersion.getFileName().toString());

        try (InputStream oldReader = Files.newInputStream(oldVersion)) {
            Files.writeString(newVersion, "new", StandardCharsets.UTF_8);

            Path temporaryPointer = control.resolve("current.tmp");
            Files.writeString(
                temporaryPointer,
                newVersion.getFileName().toString(),
                StandardCharsets.UTF_8
            );

            try {
                Files.move(
                    temporaryPointer,
                    pointer,
                    java.nio.file.StandardCopyOption.ATOMIC_MOVE,
                    java.nio.file.StandardCopyOption.REPLACE_EXISTING
                );
            } catch (java.nio.file.AtomicMoveNotSupportedException
                     | java.nio.file.FileAlreadyExistsException e) {
                assumeTrue(false,
                    "Provider does not support atomic replacement of pointer");
            }

            String oldContent = new String(
                oldReader.readAllBytes(),
                StandardCharsets.UTF_8
            );
            String newName = Files.readString(
                pointer,
                StandardCharsets.UTF_8
            );
            String newContent = Files.readString(
                versions.resolve(newName),
                StandardCharsets.UTF_8
            );

            assertEquals("old", oldContent);
            assertEquals("config-new.json", newName);
            assertEquals("new", newContent);
        }
    }
}
~~~

The test uses two different version files so it does not depend on whether the filesystem allows replacing an open file. It proves the old and new snapshots are isolated; it does not yet test inter-process locking or durability across power loss.

### Testing replacing the same path on each operating system

For the temp sibling + atomic move strategy, add integration tests running on the target filesystem:

- Open target with InputStream or FileChannel and hold the handle.
- Create sibling temp, write, and force completely.
- Attempt atomic move replacing target while the reader handle remains open.
- Record whether the move succeeds or fails per the provider.
- If the move fails, verify target still holds full old contents and temp can still be handled.
- If the move succeeds, verify the old reader and new opens have semantics matching the operating system.
- Close the reader and retry if the error is classified as a transient sharing violation.

Do not write a portable test assuming every OS must allow or must reject replacement while a reader is open. This behavior is part of the deployment contract that must be verified in the real environment.

## 13. Integration workflow for a configuration file

The following example combines the main steps: creating a temporary file, validating contents, acquiring a stable lock, and replacing the target path. The content validation function belongs to the application's business layer:

~~~java
import java.io.IOException;
import java.nio.file.Path;

@FunctionalInterface
interface ContentValidator {
    void validate(Path file) throws IOException;
}

static void safelyReplace(
        Path lockFile,
        Path target,
        String newContent,
        ContentValidator validator) throws IOException {

    Path temporary = writeTemporaryFile(target, newContent);
    boolean published = false;

    try {
        validator.validate(temporary);

        StoreLock.withExclusiveLock(lockFile, () -> {
            replaceAtomically(temporary, target);
        });

        published = true;
    } finally {
        if (!published) {
            // Keep old target; only clean up the temporary file of this transaction.
            java.nio.file.Files.deleteIfExists(temporary);
        }
    }
}
~~~

In real deployments, decide whether to keep the temporary file on failure for retry or delete immediately. If keeping for retry, record transaction metadata and apply retention. If deleting, only delete the exact temporary file created by this invocation.

The code illustrates coordination in a simple data store. It assumes readers also acquire the same lock file for the duration of reading and the provider supports atomic replacement for the current target. If the target is currently held open by a reader that does not follow the lock or the provider disallows replacement, the operation may fail; the old target must remain intact.

## 14. Common mistakes

| Wrong approach | Risk | Remedy |
|---|---|---|
| Direct write with TRUNCATE_EXISTING | Readers may see an empty file or partially written contents | Write to a separate temporary file then commit |
| Deleting target before moving temp | A window exists where the path does not exist | Use atomic replacement or a version pointer |
| Assuming ATOMIC_MOVE always replaces an existing target | Behavior is provider-dependent | Test and handle errors explicitly |
| Copying then deleting while calling it atomic | Readers may see an incomplete copy | Only use fallback if a dedicated publication protocol exists |
| Locking the data file itself and replacing that file | Lock handle may remain bound to old object | Use a separate stable lock file |
| Deleting the lock file after each open | Processes may lock two different objects | Keep the lock file stable |
| Only the writer uses the lock | Readers are not coordinated with the writer | All readers and writers must follow the same protocol |
| Treating FileLock as a mandatory lock for all programs | Non-cooperating processes can still access | Control filesystem permissions and application conventions |
| Retrying AccessDeniedException infinitely | Masks permission or configuration errors | Classify errors, retry with bounds |
| Deleting old versions immediately after commit | Old readers may not have finished reading | Use retention or leases |
| Keeping MappedByteBuffer long on frequently replaced files | Mappings may block deletion/replacement | Use immutable versions and manage mapping lifecycles |
| Calling force while ignoring directory entries | New name may not be guaranteed durable after power loss | Define durability per platform |

Several mistakes stem from confusing three concepts:

- **Open handle** represents the object the reader opened.
- **Path** is the name resolved at open time.
- **Lock** is a coordination protocol among compliant processes.

Changing a path does not automatically close old handles; opening a handle does not automatically acquire a lock; acquiring a lock does not automatically make writes atomic.

## 15. Choosing a policy for the application

Before implementing, answer the following questions:

1. How long can readers keep the file open?
2. Must readers immediately see the new version on the very next read?
3. Do readers and writers share code control to obey locks?
4. Does the application run on Windows, Linux, macOS, or a network filesystem?
5. Are memory mapping or long-lived stream/channel caches used?
6. If atomic move is unsupported or target is open, should the application wait, retry, reject the update, or switch to a version pointer?
7. How long must old versions be kept for readers to finish and for rollback?
8. What durability level is needed: surviving process failures, OS failures, or power loss?
9. Are checksums or signatures required before publishing?
10. Who is responsible for cleaning up temporary files and old versions?

A simple setup with a single reader having short read durations can use an exclusive lock. A system with many long-lived readers is usually better suited to immutable versions. If replacing the same path is necessary, treat open-handle behavior as a property of the deployment environment and test it.

## 16. Principles to remember

- Do not overwrite a file currently used by readers directly.
- Separate the path name from the open handle; already-open readers usually continue using the object they opened.
- Write to a temporary file in the same directory, complete, force as required, close, and validate before publishing.
- Use ATOMIC_MOVE when supported by the provider; check behavior when target already exists.
- Do not delete target before moving and do not fall back to copy-delete while calling it atomic.
- Use a separate stable lock file if readers and writers must coordinate; all processes must comply.
- On Windows, close handles promptly and handle sharing errors with bounds.
- Avoid long-lived memory mappings for files needing frequent replacement.
- Use immutable versions and a current pointer when readers hold snapshots for long periods.
- Keep old versions per retention or leases; current changing does not mean old readers have finished.
- Distinguish atomic visibility, coordination, and durability.
- Test actual behavior on every supported operating system and filesystem.

## Self-check exercises

1. Why can a reader that already opened a file continue reading the old version after the writer replaces the path?
2. On POSIX and Windows, how can renaming an open file differ?
3. Why should TRUNCATE_EXISTING not be used to update a file currently used by readers?
4. Where should the temporary file reside to increase the likelihood of atomic move?
5. Does ATOMIC_MOVE guarantee an existing target is always replaced on every provider?
6. Why must readers and writers use a stable lock file instead of locking the data file itself?
7. Does FileLock stop a program not participating in the protocol from opening or writing the file?
8. Why is retrying every AccessDeniedException infinitely dangerous?
9. How do immutable versions and a current pointer solve the open-file reader problem?
10. Why must cleanup not delete the old version immediately when the current pointer changes?
11. What different things do force(true) and atomic move guarantee?
12. Which scenarios must be tested on Windows and Linux before release?

When writers and readers share a clear protocol, the application can publish new versions without corrupting snapshots currently in use. Choose among locks, atomic replacement, and immutable versions according to handle hold times, consumer coordination capability, and real filesystem guarantees.
