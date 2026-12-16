# Core Terminology and Learning Sequence for File Persistence

## Lesson Objective

File Persistence is how an application stores state in files so that data survives after the process terminates or the machine restarts. In Java, the common foundation is NIO.2 with `Path`, `Files`, `FileChannel`, and types describing file content.

Within this module, learners progress from basic read and write operations to data-protection mechanisms: record formats, directory layout, atomic writes, flushing data to storage devices, multi-process locking, integrity checks, crash recovery, backups, and testing.

A successful write at the API level does not automatically prove data is safe against every failure. To design correctly, you must understand each layer of the write path and explicitly identify what failure types the application is protecting against.

## 1. File Persistence and Foundational Terms

### File Persistence

**Persistence** is the survival of data beyond a process's lifetime. Variables in memory normally disappear when the process stops; data written to files can be read back on the next execution.

File Persistence suits moderately structured data, configuration, local state, logs, exports, or data an application chooses to manage via the filesystem. When there is heavy concurrent access, complex querying, multi-record transactions, or distributed requirements, evaluate whether a database is more appropriate.

### Common Java APIs

| Term | Meaning | Role |
|---|---|---|
| `Path` | Object representing a path to a file or directory | Join, normalize, and resolve storage locations |
| `Files` | Java NIO.2 utility class | Create directories, read, write, copy, move, and inspect files |
| `FileChannel` | Byte-oriented read/write channel | Buffer-based writes, file-region locking, and requesting data sync |
| `StandardOpenOption` | File open options | Specify create new, append, overwrite, or read-only |
| `StandardCopyOption` | Copy/move options | Select behaviors such as replace existing or atomic move |
| `FileLock` | Lock over a file region via `FileChannel` | Coordinate access between processes on supporting systems |

`Path` only describes a location; it holds no data. `Files` provides high-level operations, while `FileChannel` offers finer-grained control over byte streams and data synchronization.

### Bytes, Text, Encoding, and Records

Files are ultimately stored as bytes. If data is text, the application must agree on how characters map to bytes using a **charset** (character encoding). For new text data, UTF-8 is usually the right choice.

**Serialization** is the process of converting in-memory objects or data structures into a form suitable for storage or transmission. **Deserialization** is reading the stored form and reconstructing the data in the program.

A **Record** is an identifiable unit of data within a file, such as one JSON line representing a transaction. A **Record format** defines how record boundaries are delimited, field ordering, data types, encoding, and version-compatibility rules.

Do not rely on implicit field ordering or one application version's private representation without a format convention. When structure evolves, a version field such as `formatVersion` lets the program know how to read legacy data.

## 2. Properties to Distinguish When Protecting Data

The four concepts below often appear together yet solve different problems.

| Property | Question to Answer | Example |
|---|---|---|
| Atomicity | Can readers observe a half-written state? | After replacing a file, readers see either the complete old version or complete new version |
| Durability | After acknowledging a write, does data survive a crash? | Required content and metadata were synced per OS and device guarantees |
| Consistency | Does data after update satisfy business rules? | Balance is non-negative, identifiers are unique |
| Integrity | Can missing or unexpectedly modified data be detected? | Reject record if length and checksum mismatch |

An atomic file replacement does not automatically guarantee the content is business-valid. Conversely, data validated in memory can still end up half-written if the application overwrites an active file directly.

### Buffering, Flush, and Fsync

Operating systems typically use buffers to batch data before writing to the storage device. Therefore, distinguish:

- Writing data into library or channel buffers.
- Pushing data through OS buffer layers.
- Asking the OS to sync data and metadata down to the storage device.

In Java, `FileChannel.force(true)` requests flushing file content and file metadata to the storage device within system capabilities. This is the standard API when stronger guarantees than ordinary `write` are needed. However, actual results still depend on the OS, filesystem, drivers, and device caches.

The term **fsync** commonly refers to the equivalent OS-level sync operation on Unix platforms. Never assume calling `force(true)` automatically guarantees all parent directory metadata is also persisted durably. Syncing a directory entry after renaming a file has no single pure-Java, cross-platform implementation across all operating systems. When strict power-loss resilience is required, identify and test the deployment platform's guarantees.

## 3. Choosing a Record Format

A format must allow the application to determine where data starts and ends, read back consistently, and detect invalid data.

| Format | Organization | When Appropriate | Points to Watch |
|---|---|---|---|
| JSON document | Single JSON document holding full state | Configuration or small datasets typically read/written as one unit | Updates usually rewrite the whole file |
| JSON Lines (NDJSON) | One JSON object per line | Logs or record sets that can be appended | Must handle partial trailing line and newline rules |
| CSV | One row per line, fields delimited | Simple tabular data requiring interchange with external tools | Needs rules for escaping commas, quotes, and newlines |
| Binary | Records encoded into bytes in a defined structure | Large datasets or compact, tightly controlled formats | Must define byte order, length, versioning, and compatibility |

For sequential record formats, define clear boundaries. For instance, JSON Lines uses newline characters as boundaries; a binary format can prepend a length field at the start of each record. If payload data can contain the delimiter character itself, the format must specify escaping rules.

A record can carry envelope fields like this:

```json
{
  "formatVersion": 1,
  "sequence": 42,
  "payload": {
    "accountId": "A-102",
    "balance": 125000
  },
  "checksum": "..."
}
```

This example only illustrates structure. The application must define the checksum algorithm, exact byte range covered, and how format version changes are handled.

## 4. Organizing Directories and Paths

Directory organization separates active data, temporary files, locks, and backups. An illustrative layout:

```text
data/
  records/       # active data used by the application
  journal/       # change log if the design requires replay
  locks/         # stable lock files across processes
  tmp/           # temporary files while preparing updates
  backups/       # backup generations
```

Not every application needs all of these directories. Create only the structure required by your chosen storage approach; avoid mixing temporary files, backups, and primary data in ways that make recovery unable to tell which version was published.

The example below uses Java 11+ APIs and receives a JSON string via `jsonText`. The code uses `Path` and `Files` to create directories and write text:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void saveUser(String jsonText) throws IOException {
    Path dataRoot = Path.of("data").toAbsolutePath().normalize();
    Path userFile = dataRoot.resolve("records").resolve("user-42.json");

    Files.createDirectories(userFile.getParent());

    Files.writeString(
        userFile,
        jsonText,
        StandardCharsets.UTF_8,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
    );
}
```

This snippet demonstrates basic writing. `TRUNCATE_EXISTING` empties the old file before writing, so do not use it directly on important data if the application must retain the old version when a process stops midway. When updating critical data, consider writing to a temporary file and publishing via an atomic move.

If a path contains user-supplied components, never concatenate that raw input into an arbitrary path. Restrict allowed characters or map identifiers to safe filenames. You can normalize the path and check that it remains inside the root directory:

```java
Path root = Path.of("data").toAbsolutePath().normalize();
Path candidate = root.resolve(userSuppliedName).normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Path is outside data directory");
}
```

Checking with `normalize()` handles paths only lexically. If the directory contains symbolic links or can be modified by other actors, add checks aligned with the real filesystem and access-control model.

## 5. Safe File Update Workflow

A typical update workflow consists of these steps:

1. Resolve the target path and create parent directories if needed.
2. Read the current version, parse the format, and validate data.
3. Build complete new content in memory or an output stream.
4. Write content to a temporary file on the same filesystem as the target file.
5. Call `force(true)` when higher durability guarantees are required.
6. Move the temporary file to the publication path with `ATOMIC_MOVE` if supported by the filesystem.
7. Clean up leftover temporary files according to the designed recovery rules.

The temporary file should reside in the same directory—or at least on the same filesystem—as the target, because moving across two filesystems usually cannot execute as an atomic rename.

The example below illustrates writing to a temporary file and then moving it. The method must be placed inside a Java class:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeAtomically(Path target, byte[] content) throws IOException {
    Path absoluteTarget = target.toAbsolutePath().normalize();
    Path parent = absoluteTarget.getParent();

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, "write-", ".tmp");
    boolean published = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temporary, StandardOpenOption.WRITE)) {
            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(
            temporary,
            absoluteTarget,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        published = true;
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
            "Filesystem does not support atomic move", e);
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }
}
```

This is an illustrative skeleton, not a promise that every filesystem behaves identically. Java specifies that when `ATOMIC_MOVE` is used, replacing an existing target may be implementation-dependent; test behavior on the deployment OS and filesystem. If atomic execution is mandatory, never silently fall back to ordinary overwriting when `ATOMIC_MOVE` is unsupported.

Move atomicity prevents readers from observing a partially written target file during publication. It does not by itself guarantee the new data is durable after power loss. Therefore, atomicity and durability must be designed and tested separately.

## 6. Synchronizing Access Across Multiple Threads and Processes

If two actors simultaneously read, modify, and write a file, one update can overwrite the other. This is a **race condition**. For example, two processes both read value 10; each increments it to 11 and writes back. The final result is 11 instead of 12.

A **Lock** helps actors coordinate access to shared data. Java provides `FileChannel.lock()` and `tryLock()` to request locking a file or a region of a file:

Required imports are `FileChannel`, `FileLock`, `Files`, `Path`, and `StandardOpenOption`. Place the snippet inside a method:

```java
Path lockFile = Path.of("data", "locks", "records.lock");
Files.createDirectories(lockFile.getParent());

try (FileChannel channel = FileChannel.open(
         lockFile,
         StandardOpenOption.CREATE,
         StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    // Perform the read - validate - modify - write cycle while holding the lock.
}
```

Key points to remember:

- File locks vary by OS and filesystem; on many platforms they are advisory locks, meaning every writing process must voluntarily follow the locking protocol.
- Overlapping locks within the same JVM can trigger `OverlappingFileLockException`; multithreaded applications usually also need an in-JVM lock, such as `ReentrantLock`.
- Use a separate lock file with a stable path. If an application replaces the data file via rename while locking the data file itself, another process can open the new file object and lock a different target. Do not delete and recreate the lock file while processes are still using it.
- Locks help only when all participants follow the same protocol. Explicitly define lock scope: one file, one record, or the entire store.

For read-modify-write operations, the lock must span the entire cycle so one process cannot read stale data and overwrite another process's result.

## 7. Integrity Controls

A file can be truncated, partially corrupted, decoded under the wrong version, or unexpectedly altered. An **Integrity check** is the validation step that detects those conditions before data is used.

A record design can verify:

- Is the format version supported?
- Does the content length match the actual byte count?
- Are required fields present and of the right type?
- Do values satisfy business constraints?
- Does the checksum match the stored content?

Checksums such as CRC32 or SHA-256 can help detect accidental changes. A checksum is not a sender authentication mechanism: if you must defend against an actor intentionally modifying content and recomputing the checksum, you need a keyed mechanism such as a MAC or digital signature.

Never deserialize and immediately trust every value. Bound record sizes, validate structure, check versions, and enforce business rules before bringing data into active state.

## 8. Crash Recovery

**Crash recovery** is the process of returning an application to a valid state after an abrupt process stop or system failure.

When using temporary files and publishing via rename, consider these scenarios:

| Crash Timing | Possible State | Handling Approach |
|---|---|---|
| Before temp file write completes | Temp file missing data | Do not treat temp file as published version |
| After temp file write, before move | Old target remains; temp file may exist | Inspect and clean up temp file per rules |
| After move | Target file may hold new version | Read, validate, and verify checksum before use |
| While appending records | Last record may be incomplete | Ignore or recover to last verified record boundary |

A recovery strategy must clearly define the **commit point** (the point at which an update is considered published), how complete data is recognized, and how leftover temporary files are handled. Never blindly pick the file with the newest modification timestamp without validating its content.

With an append-only log, each record can store sequence number, length, and checksum. At startup, the application reads sequentially, validates each record, and stops at the first incomplete or invalid record. If replay is used, replay operations should be **idempotent**: re-executing the same change must not produce wrong results or double-apply effects.

When retaining multiple data generations, you can keep immutable generation files and an index or manifest pointing to the active generation. This preserves prior versions for recovery, though updating the manifest itself must follow a safe publication and verification workflow.

## 9. Backup and Restore

A **Backup** is a copy kept to restore state when primary data is lost, corrupted, or wrongly overwritten. A copy sitting next to the primary file on the same disk does not protect against all failure types.

A reliable backup process must define:

- When data is captured and how a consistent snapshot is taken while the application may still be writing.
- Where copies are stored, preferring copies on an independent device or system.
- Naming rules by timestamp or generation, retention period, and pruning rules for old copies.
- How copies are verified by size, checksum, or read-back validation.
- Restore steps and how to confirm the application works with restored data.

Copying files while they are changing without locking or snapshotting can produce an inconsistent backup. You can combine locking, briefly pause writes, or use immutable-generation designs to create stable copies.

Backups count as useful only after restore has been tested. A procedure must document where copies live, how the right copy is selected, how it is validated, and how operations resume after restore.

## 10. Reliability Testing

File Persistence tests must cover both valid data and failure points across the write lifecycle.

| Test Group | Scenarios to Exercise | What to Verify |
|---|---|---|
| Basic read/write | Nonexistent file, empty, Unicode, large payloads | Exact bytes or values read back |
| Paths | Missing parent dirs, invalid paths, unusual input names | No accidental writes outside root directory |
| Format | Missing fields, wrong types, unsupported version | Rejected or migrated per explicit policy |
| Atomic writes | Failures before finishing write, before move, and after move | Partial records never published; old version preserved per contract |
| Concurrency | Multiple threads or processes updating simultaneously | No unexpected lost updates |
| Integrity | Truncated file or checksum mismatch | Detected and routed to error/recovery path |
| Recovery | Restart with leftover temp files or partial logs | Right committed data is selected |
| Backup | Create copy, corrupt primary, then restore | Restored data is readable and consistent |

Place read/write tests in isolated temporary directories so real data is untouched. To test failure points, break the write workflow into steps or use a storage wrapper that injects faults at each step. Mocked fault testing does not completely replace testing on the real deployment OS and filesystem.

Claims around atomic rename, inter-process locking, and durability must be verified on the target environment. A test passing on a developer workstation does not prove identical behavior on every platform.

## 11. File Persistence Learning Sequence

Follow the order below because each step builds the foundation for the next. At each step, write a small runnable example and read the data back after the program terminates.

| Step | Topic | Practice Task and Target Outcome |
|---|---|---|
| 1. Paths and APIs | `Path`, `Files`, creating dirs, reading and writing files | Save a UTF-8 config, restart the program, and read it back |
| 2. Bytes and formats | Charset, serialization, record, JSON/CSV/JSON Lines/binary | Pick a format, write multiple records, and parse boundaries accurately |
| 3. Storage structure | Naming conventions, directories, format versions, safe paths | Organize data by ID and reject paths escaping the root directory |
| 4. Atomic updates | Temp files, `ATOMIC_MOVE`, publication error handling | Update files so readers never observe half-written content |
| 5. Durability | Buffers, `FileChannel.force(true)`, sync limits | Identify commit points and guarantees provided by the platform |
| 6. Concurrency | Race conditions, `FileLock`, in-JVM locks | Allow multiple actors to update shared data without losing changes |
| 7. Integrity | Schema validation, length, checksums, and versions | Detect truncated or malformed files before using them |
| 8. Recovery | Temp files, journals, sequence numbers, idempotency | Restart from simulated crash states and select the right committed version |
| 9. Backups | Snapshots, generations, retention, restore | Create copies, verify them, and restore successfully |
| 10. Integration testing | Write errors, concurrent access, platform differences | Have a test suite covering the storage lifecycle with documented verified limits |

Do not jump straight to locking, checksums, or recovery before mastering how data is represented and read back. Conversely, a basic read/write example is only a starting point; applications storing important data must add protections matching real-world risks.

## 12. Design Checklist for a File-Based Data Store

Before putting a storage design into production, answer these questions:

- What data must survive after the process stops?
- Is one unit of update the entire file or a single record?
- Does the format specify charset, record boundaries, and version?
- If the process stops mid-write, which version is considered valid?
- Where is the commit point, and to what level must data be synchronized?
- Can multiple threads or processes read/write concurrently? What is the locking protocol?
- How are missing, malformed, or altered data detected?
- On restart, how does the application identify and handle leftover temporary files or incomplete journals?
- Are backups consistent, and has restore been tested?
- Which guarantees have been verified on the target operating system and filesystem?

When these questions can be answered clearly, learners can explain not only how to call Java APIs to write a file, but also how data is published, protected, validated, and recovered throughout the application's lifecycle.
