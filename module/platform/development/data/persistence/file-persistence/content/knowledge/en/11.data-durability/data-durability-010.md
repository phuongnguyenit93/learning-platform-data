# Evaluating Guarantees on Real File Systems and Hardware

A Java program can call `FileChannel.force(true)`, open a file with `StandardOpenOption.SYNC` or `DSYNC`, and receive a normal return. However, the degree to which data actually survives power loss depends on the entire path from Java through the file system, operating system, drivers, storage controller, and storage device. An API name expresses the request an application sends down; it does not substitute for verifying that the deployment environment honors that request according to contract.

Evaluating durability must therefore answer two distinct questions: **what did the application request** and **what does the actual storage platform guarantee under each failure class**. Killing a process tests only a single failure layer. It is not equivalent to a kernel crash, machine reset, power loss, or device failure.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable storage in Java using `Path`, `Files`, record formats, atomic writes, data synchronization, inter-process locking, integrity control, backups, and recovery. Examples use Java 11 or later. Conclusions about file systems and devices must be verified on the exact operating system, file system, volume type, and hardware configuration where the application will run.

## Objectives

After this lesson, you will be able to:

- Distinguish atomicity, visibility, consistency, and durability.
- Describe the path of a write through the JVM, kernel, file system, drivers, and storage device.
- Distinguish process crashes, kernel crashes, resets, power loss, and device failures.
- Evaluate the role as well as limits of `force`, `SYNC`, `DSYNC`, atomic moves, and file system journaling.
- Identify the impact of local disks, network shares, container volumes, virtual machines, and cloud storage.
- Design safe, repeatable crash/fault-injection tests with clear acceptance criteria.
- Gather evidence on the storage platform and build a durability contract for the application.

## 1. Durability Is a Whole-System Property

A data write does not travel directly from a Java instruction onto memory chips. The path typically involves many layers:

```text
Java application
    |
    v
ByteBuffer / BufferedStream / FileChannel
    |
    v
Java NIO provider
    |
    v
System calls and kernel
    |
    v
File system / page cache / writeback
    |
    v
Block layer / driver / controller
    |
    v
Device cache
    |
    v
SSD / HDD / persistent storage
```

Each layer may buffer, reorder, or defer operations. A normal write API can return once data is accepted at a layer above the physical device. `force` and synchronous write modes instruct lower layers to complete synchronization per Java/provider contracts. For data to survive power loss, drivers, controllers, and devices must also execute flush/barrier commands faithfully and never report completion before data is truly safe.

Consequently, durability cannot be deduced solely from a file system name, SSD model, or a test that immediately reads data back successfully. You must identify the exact stack and test against the failure classes your product commits to survive.

## 2. Distinguishing Frequently Confused Properties

| Property | Question | Typically Involved Mechanisms |
|---|---|---|
| Atomicity | Can a replacement operation be observed half-completed? | Atomic rename/move within supporting provider scope; record commit protocols. |
| Visibility | When do new readers observe the new version by name? | Publication point, reopening paths, cache and handle rules. |
| Consistency | Does post-operation data satisfy structural and business invariants? | Record framing, checksums, schema validation, transaction/recovery protocols. |
| Durability | Once commit is reported, does data survive defined failures? | `force`, `SYNC`/`DSYNC`, file system, drivers, devices, backups. |

Atomic move helps readers see the target name pointing to either the old or new version, without automatically ensuring the new version's bytes are durable across power loss. Conversely, `force(true)` can sync file content and metadata without publishing the new filename or creating multi-file atomic transactions.

A record with a valid checksum can still be lost if it was never synchronized. A synchronized record can still be business-invalid if the application wrote bad values. These properties must work together rather than relying on one API as a cure-all.

## 3. Identifying Which Failure Types Must Be Survived

The word "crash" is often loosely used for scenarios with vastly different blast radii:

| Failure Type | What Stops or Is Lost? | What May Keep Running? | Questions to Check |
|---|---|---|---|
| Application exception | One operation or request fails | JVM, kernel, and hardware keep running | Does cleanup preserve the primary error? Are temp files cleaned? |
| Process crash / `kill -9` | Java process halts abruptly | Kernel and page cache can still continue writing | Does kernel write back unforced data? How does recovery detect incomplete records? |
| JVM crash | JVM stops due to runtime or native error | Kernel usually keeps running | How are file descriptors closed? How much data was written? |
| Kernel panic / OS crash | Kernel stops normal execution | Devices may retain stably written data | Does file system journal replay leave the volume mountable? |
| Hard reset | Machine resets without clean shutdown | Volatile controller/device caches may be lost | Were completed flush commands honored by the device? |
| Power loss | Electrical power vanishes | Only data in non-volatile storage survives | Does SSD/HDD have power-loss protection? Which caches are volatile? |
| Device failure | Sector, controller, cable, or volume fails | Part or all of the data may become unreachable | Are checksums, replicas, backups, and restore procedures in place? |
| Network storage disconnect | Client cannot reach server or loses response | Server may still be processing writes | Can commit outcome be ambiguous? Could retries cause duplicates? |

A test that kills a Java process simulates only a process crash. It neither wipes the kernel page cache nor cuts power to the device. Never use such results to claim power-loss resilience.

## 4. What Does `FileChannel.force` Guarantee?

`FileChannel.force(boolean metaData)` requests writing updates performed on the channel to the storage device. With `force(false)`, the application requests syncing file content; with `force(true)`, it requests syncing both file content and file metadata.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void writeDurableFile(Path path, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }
        channel.force(true);
    }
}
```

This example requests forcing file content and metadata before closing the channel. It writes directly to the target path with `TRUNCATE_EXISTING`, making it unsuitable for replacing critical data where the old version must remain intact on write failure. In practice, write to a temporary file, force, validate, and publish via atomic move under a safe-replace workflow.

### Limits per Java Documentation

The `FileChannel.force` contract specifies that its strongest guarantee applies to files residing on local storage devices. For files not on local devices, Java provides no equivalent guarantee. Network file systems or custom providers can carry different semantics.

Even on local devices, Java can only ask lower layers to synchronize per contract. If firmware or controllers lie about flush completion, or hold unprotected volatile caches, the application cannot overcome that merely by calling `force(true)`.

`force(true)` also does not sync everything in the parent directory. File content, file metadata, and directory entries are related yet distinct objects. Java NIO.2 provides no universal portable API to force directories after create/rename.

## 5. `SYNC` and `DSYNC` in Real Environments

`StandardOpenOption.SYNC` requests that file content and metadata updates be written synchronously. `StandardOpenOption.DSYNC` requests syncing file content, while other metadata may not need the same strictness.

| Mechanism | When Sync Is Requested | Scope |
|---|---|---|
| Normal write | No sync requested per write | Provider/kernel may defer writes. |
| `DSYNC` | Every update via channel | File content. |
| `SYNC` | Every update via channel | File content and file metadata. |
| `force(false)` | When explicitly invoked | Modified file content. |
| `force(true)` | When explicitly invoked | Modified file content and metadata. |

Synchronous modes do not turn a sequence of multiple `write()` calls into an atomic transaction. If a record is split across multiple writes and the process halts mid-way, the file can still end with an incomplete record. Length prefixes, sequence numbers, checksums, or commit markers are needed for recovery to distinguish valid records.

### When to Use Batched `force`?

If an application tolerates a small loss window, it can write multiple records over a normal channel and call `force(false)` or `force(true)` per batch. This can raise throughput compared to forcing after every record. However, only records in a batch that has already been forced count as committed under the application contract.

If every record must be confirmed durable before returning success, `DSYNC` or per-commit forcing may fit better. Define clear commit points and RPO before optimizing.

## 6. File System Journaling Is Not an Application Transaction

Many file systems use journals or copy-on-write mechanisms to keep file system structures consistent after a crash. These mechanisms recover file system metadata—such as directory trees, allocation bitmaps, or inodes—yet have no awareness of business structures inside application files.

For instance, a file system might cleanly recover a `journal.bin` file after a crash while its contents still stop mid-record. The file system does not know whether the application's `length`, `sequenceNumber`, or checksum is valid.

Key concepts to distinguish:

- **Metadata journaling:** journals file system metadata changes; file data protection depends on mode and implementation.
- **Ordered mode:** can order data writes prior to committing associated metadata, yet is not a business transaction.
- **Data journaling:** can journal both data and metadata per file system configuration, usually at higher I/O cost.
- **Copy-on-write file systems:** create new block/metadata versions and then switch references; file system snapshots/transactions still do not replace application checksums, record commits, and backups.

Exact mode names and behaviors vary across file systems and kernel versions. Never infer from "the file system has a journal" that every write is forced or every record is atomic.

## 7. Device Caches and Power-Loss Protection

An SSD or HDD may contain an internal write cache. Caching speeds up writes, yet if the cache is volatile memory, data inside it can vanish when power is cut. A device with power-loss protection (PLP) is designed to hold or drain pending writes during certain power-loss events; protection levels vary by hardware and configuration.

Factors to verify:

- Whether the device has a volatile write cache.
- How flush/FUA commands are supported and executed by drivers and firmware.
- Whether PLP is present, and which caches PLP actually covers.
- Whether firmware ever acknowledges writes/flushes before data is safe.
- Whether RAID/controllers have their own caches, and whether those caches have batteries or backup power.
- Whether hypervisors or storage controllers acknowledge guest flushes before data reaches underlying storage.

You cannot determine these properties merely by invoking Java APIs. Hardware documentation, controller/hypervisor configurations, and proper test evidence are required. On production hardware, never alter cache modes or pull power cords without an approved test environment.

## 8. Evaluating by Storage Environment Type

| Environment | Points of Concern | How to Verify |
|---|---|---|
| Local SSD/HDD | Device cache, flush commands, PLP, firmware, and file system | Device/controller docs, OS config, controlled crash tests. |
| RAID controller | Write-back cache, battery/flash backup, flush policy | Controller config, battery/cache health, vendor documentation. |
| Virtual machine | Does the hypervisor forward guest flushes properly? | Virtual disk settings, cache mode, hypervisor and storage backend docs. |
| Container volume | Which host file system backs the volume, and are overlays involved? | Host mount info, volume type, storage driver, and orchestrator config. |
| NFS/SMB | Does server ACK stable writes or only cache? Client/server semantics? | Protocol version, mount/share options, server implementation, failover tests. |
| Cloud block storage | Flush semantics, durability domain, replication, and snapshot behavior | Service docs, volume tier, policies, and restore tests. |
| Cloud/object storage mounts | Do file APIs translate into object requests? | Adapter/provider docs; never assume `force` equals object commit. |

### Network File Systems

With NFS, SMB, or other network file systems, `force()` may only ask the provider to transmit data to the server. Durability depends on where data sits when the server replies, how the server caches writes, and how its storage backend protects data. A success response on the client does not prove a copy rests on non-volatile media.

Networks also introduce ambiguous outcomes: a client can disconnect after the server commits but before receiving the reply. Retrying an append operation can create duplicate records. Use operation IDs, sequence numbers, or idempotency keys so recovery recognizes writes already applied.

### Virtual Machines and Containers

An application may see a path like `/data/app` without knowing whether it maps to a local disk, virtual disk, network file system, or volume plugin. Inspect from both container and host perspectives. Hypervisor or storage driver cache modes can alter flush semantics.

Do not treat `FileStore.name()` or `FileStore.type()` as complete proof of physical storage hardware. They help log provider metadata, yet must be paired with mount tables, infrastructure specs, and platform documentation.

## 9. Atomic Rename and Filename Durability

Atomic rename/move updates the namespace so new readers never observe a partially copied target file, when supported by the provider and confined within the same file system. However, rename atomicity and directory entry durability are separate concerns.

A typical safe-replace workflow is:

1. Create temporary file on the same file system as the target.
2. Write all bytes and handle partial writes.
3. Call `force(true)` or use an appropriate synchronous mode.
4. Close the channel and verify payload.
5. Move temporary file to target name with `ATOMIC_MOVE` if supported.
6. Retain previous generations/backups per retention rules.

After step 3, temporary file content has been requested to sync. After step 5, the target name is published in the namespace. Yet if power fails immediately after the rename, durable survival of the directory entry depends on the file system and platform directory synchronization mechanisms. Java NIO.2 provides no portable way to force the parent directory.

For strict requirements, pick a platform with a documented durability contract, use native APIs where architecture permits, and perform suitable power-loss tests. Always maintain independent backups; atomic rename never protects against hardware failure or accidental deletion afterward.

## 10. Designing Repeatable Durability Tests

Tests must use identifiable data, clear commit points, and mechanisms to detect lost or corrupted records. A test that simply writes a few bytes and reads them back right away is insufficient.

### Preparing Test Workloads

Every record should include at minimum:

- Monotonically increasing `sequenceNumber`.
- Unique `operationId` to detect retries.
- `payloadLength` or deterministic record framing.
- Verifiable payload content.
- Checksum to detect byte corruption.
- A commit marker/definition published only after synchronization succeeds.

Example logical layout:

```text
magic | version | sequence | operationId | length | payload | checksum
```

The recovery reader scans sequentially, validates `length` before allocating, and checks checksums and sequences. Only accept complete records per protocol. Truncated trailing records may be skipped/trimmed if policy permits; mid-file errors generally require quarantine or restoring from snapshot/backup.

### Test Levels

| Level | Fault Method | What Can Be Tested | What Is Not Proven |
|---|---|---|---|
| Unit / fault injection | Throw errors from writer, flush, force, or close | Exception handling, cleanup, suppressed exceptions | Real kernel and hardware behavior. |
| Process crash | Kill JVM abruptly at write points | Recovery when process skips cleanup | Page cache loss or power loss. |
| OS crash/reset | Force-reboot test environment | File system recovery and data after kernel restart | All power-loss patterns and hardware faults. |
| Power-loss test | Cut machine/device power safely | Data survival across power failure | Correctness on different hardware/firmware. |
| Storage fault test | Disconnect, volume failure, failover, or server errors | Error handling and ambiguous commit outcomes | Unsimulated physical failures. |

Perform hard resets or power-loss tests only on dedicated test equipment with data copies and safety procedures. Never run them on machines holding real data or shared equipment.

## 11. Defining Fault-Injection Points

To uncover bugs at each stage, add fault-injection hooks into a test writer. For example, halt the writer after:

1. Creating the temporary file.
2. Writing the header.
3. Writing a partial payload.
4. Writing the full payload, before `force`.
5. Calling `force`, before closing.
6. Closing and validating.
7. Executing atomic move.
8. Updating manifest/pointer.

At each point, restart and run recovery. Record which files exist, which checksums pass, which generation is selected, and whether the application reports commit states accurately.

Process crashes at these points effectively exercise the state machine. Testing power loss requires machine/device-level testing because killing processes never clears kernel or controller caches.

## 12. Example: Writing a Journal with Sequence and Checksum

The following snippet illustrates writing a simple record via `FileChannel` synchronously. Real formats need a recovery parser and strict read bounds.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

void appendCommittedRecord(Path journal, long sequence, byte[] payload)
        throws IOException, NoSuchAlgorithmException {
    byte[] checksum = MessageDigest.getInstance("SHA-256").digest(payload);

    ByteBuffer record = ByteBuffer.allocate(
            Long.BYTES + Integer.BYTES + payload.length + checksum.length)
            .order(ByteOrder.BIG_ENDIAN);
    record.putLong(sequence);
    record.putInt(payload.length);
    record.put(payload);
    record.put(checksum);
    record.flip();

    try (FileChannel channel = FileChannel.open(
            journal,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND,
            StandardOpenOption.DSYNC)) {
        while (record.hasRemaining()) {
            int written = channel.write(record);
            if (written == 0) {
                throw new IOException("Write made no progress");
            }
        }
    }
}
```

The example requests content sync via `DSYNC`. It does not yet address multi-writer locking, concurrent sequence allocation, operation IDs, `magic`/`version`, read-time length caps, or truncated records. SHA-256 here detects accidental byte corruption if protected alongside the record; it does not authenticate origin if an attacker can tamper with both payload and checksum.

If `write` fails or closing throws an error, the caller must not mark the operation committed. If write outcome on a network file system is ambiguous due to disconnection, the caller must use `operationId` and recovery to determine whether the record already exists before retrying.

## 13. Verifying the Platform Before Production

Build a storage environment profile for every deployment. Do not write merely "Linux + SSD"; collect enough detail to reproduce:

| Category | Information to Record |
|---|---|
| Java | Vendor, version, build, JVM flags, and file system provider. |
| OS/kernel | Operating system, kernel/build version, relevant drivers. |
| File system | File system type, version, mount options, quotas, and encryption if any. |
| Mount/volume | Local disk, virtual disk, container volume, NFS/SMB, or cloud volume; mount paths. |
| Device | Model, firmware, controller, cache mode, and PLP if present. |
| Hypervisor/storage | Cache policy, flush passthrough, replication, and snapshot policy. |
| Application | Open options, `force` policy, record protocol, locks, and recovery version. |
| Backup | Frequency, independent location, retention, and latest restore result. |

In Java, `FileStore` provides name, type, and usable space:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

void printStoreInfo(Path path) throws IOException {
    FileStore store = Files.getFileStore(path);
    System.out.println("Store name: " + store.name());
    System.out.println("Store type: " + store.type());
    System.out.println("Read-only: " + store.isReadOnly());
    System.out.println("Usable bytes: " + store.getUsableSpace());
    System.out.println("Total bytes: " + store.getTotalSpace());
}
```

This information helps with diagnostic logging, but does not identify physical hardware, mount options, or cache policies completely. Pair it with OS administration tools, hypervisor/storage platform configs, and vendor documentation.

## 14. Building a Durability Contract

Before choosing `SYNC`, `DSYNC`, or `force`, write an explicit contract for the data:

- When may the business API return success?
- Which records must survive process crashes, OS crashes, and power loss?
- How much data loss in time is acceptable (RPO)?
- What is the target recovery time (RTO)?
- Can a retry create duplicate records?
- If write/force throws an error, is commit state definitely failed or potentially undetermined?
- Across which failure domains are backups/replicas needed?
- Who verifies restores and how often are drills conducted?

Example contract for a transaction journal:

| Event | Sample Commitment |
|---|---|
| `write()` returns, not yet forced | Transaction must not be reported committed. |
| `force`/`DSYNC` completes and record checksum is valid | May report committed within tested failure model. |
| Process crash after commit | Committed record must be found by recovery. |
| OS crash or power loss | Promised only if file system, drivers, and hardware were verified for that failure level. |
| Total device failure | Requires independent replica/backup; `force` does not replace backups. |

The contract must state the failure model explicitly. Avoid vague claims like "zero data loss" without specifying under which conditions data is protected.

## 15. Backups and Replicas Do Not Replace `force`

`force` requests syncing updates of a file along the active storage path. Backups and replicas protect against different failure domains, such as hardware failure, accidental deletion, data-corrupting software bugs, or loss of an entire volume.

- Backups must reside in a failure domain sufficiently independent from primary data.
- Snapshots must be consistent across payloads, indexes, and manifests.
- Synchronous replicas can share logic bugs or regional incidents; understand failure domains.
- Backups must undergo restore drills, checksum checks, and business invariant checks.
- Encrypted backups require independent key management so decryption capability is never lost.

Never treat a snapshot on the same volume as your sole backup. If the volume or administrative account is deleted/compromised, co-located snapshots can vanish along with it.

## 16. Common Mistakes

### Using Process Kill to Prove Power-Loss Resilience

The kernel can continue flushing data after a process dies. Separate process crashes from OS crashes and power-loss tests.

### Assuming `force` Protects Against Hardware Failure

`force` cannot fix failing SSDs, broken controllers, lying firmware, or deleted volumes. Backups/replicas and restore testing are required.

### Assuming File System Journaling Protects Business Transactions

File system journals keep file system structure consistent per their mode. Applications still need record boundaries, checksums, sequences, and recovery.

### Assuming Atomic Rename Means the New Name Survives Power Loss

Namespace atomicity does not automatically ensure directory entries were durably synced. Understand platform limits and implement recovery.

### Testing Only on Development Machines

Production may use network volumes, virtual disks, or different cache policies. Test on the exact deployment stack.

### Ignoring Ambiguous Network Commit Outcomes

Clients can disconnect after the server commits. Use operation IDs/idempotency and recovery checks before retrying.

### Benchmarking Throughput Alone

Fast writes that violate RPO are the wrong choice. Measure latency, error rates, recovery duration, and restore capability as well.

## 17. Pre-Production Evaluation Workflow

1. Define failure model: process crash, OS crash, power loss, device failure, and storage network outage.
2. Write the durability contract covering commit points, RPO, RTO, and retry behavior.
3. Document Java, OS, file system, mount, volume, controller, and hardware profiles.
4. Select write mechanism: regular write + batched `force`, `DSYNC`, or `SYNC`.
5. Design record framing, checksums, sequences, operation IDs, and recovery.
6. Separate content durability from publication/rename durability.
7. Run unit fault-injection and process-crash tests at every write point.
8. Run OS reset/power-loss/storage-fault tests in safe environments when required.
9. Restore backups and validate data using the application's own validator.
10. Store results, configs, versions, and known limits as release evidence.

## Hands-On Exercise

Design an append-only journal featuring `sequenceNumber`, `operationId`, `length`, `payload`, and a checksum. Implement two writer modes: a normal channel paired with batched `force(false)`, and a channel opened with `DSYNC`. The recovery reader must detect truncated trailing records, bad checksums, duplicate sequences, and operations that were written while the client missed the response.

Next, run tests in at least two environments if available: a local file system and a virtual/network volume. Collect `FileStore`, Java runtime, OS, file system type, mount options, and storage backend details. Compare throughput, p95/p99 latency, records recovered after process crashes, and restore outcomes.

Finally, write a durability contract for the application: specify which data counts as committed, which failure models were tested, RPO/RTO, backup locations, and unverified limits. If power-loss tests or device cache/flush evidence were not performed, state that explicitly rather than claiming guarantees beyond your evidence.
