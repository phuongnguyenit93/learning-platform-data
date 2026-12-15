# Distinguishing Physical Non-Volatile Memory from Saving and Restoring Java Objects

## 1. Core issue: NVM retains bytes, it does not automatically restore Java objects

**Non-volatile memory (NVM)** is memory capable of retaining data after power loss according to hardware characteristics and operating modes. **Java object persistence**, by contrast, is an application's ability to save meaningful state and reconstruct objects in a different JVM run. They are not the same capability.

Suppose a JVM has its Java heap placed on a suitable NV-DIMM device:

~~~java
final class Order {
    String id = "order-42";
    int quantity = 3;
}

Order order = new Order();
~~~

When the JVM stops or the machine loses power, **you must not conclude** that the next JVM startup will automatically find that exact `order` object and resume running from the old state. The device may retain the contents of some bytes, yet the new JVM has new runtime metadata, new root references, its own garbage collection system, and its own class loading. **Java SE provides no mechanism to automatically reattach the entire live object graph of a previous JVM** merely because the heap's backing sits on physically non-volatile memory.

Three layers must be distinguished:

| Layer | Question | Example |
| --- | --- | --- |
| **Physical persistence** | Do bytes on the device remain after power loss? | Properly configured NVDIMM, persistent memory |
| **Durable logical state** | Has the application committed a complete, valid record/snapshot? | Versioned file, database transaction, WAL |
| **Java object recovery** | Can the new JVM read and recreate valid objects? | Decode into `new Order(...)`, load from DB |

**Takeaway:** a device's non-volatility is a property of the byte container; saving/restoring objects is an **application-layer or storage-engine design**.

### Why is this a Java 10 topic?

**OpenJDK JEP 316 — Heap Allocation on Alternative Memory Devices**, released in **JDK 10**, supports placing the Java object heap on an alternative memory device such as NVDIMM via a filesystem mapping, through the flag:

~~~text
-XX:AllocateHeapAt=<path>
~~~

This feature addresses **where the Java heap is allocated inside a running JVM**, **not** automatic snapshots or an object database. Oracle JDK 25's Java launcher and OpenJDK mainline documentation still describe `-XX:AllocateHeapAt`; therefore, do not claim this flag was removed. However, practical usability depends on JDK/HotSpot, OS, filesystem, hardware, and configuration permissions.

The Java 17+ example below demonstrates **saving and restoring state across two separate processes**, using still-supported Java SE APIs without requiring NVDIMM hardware.

## 2. Distinguishing DRAM, persistent memory, storage, and the Java heap

### 2.1. DRAM and NVM

- **DRAM** is conventional random-access memory whose contents do not survive power loss under ordinary operating behavior.
- **Persistent/non-volatile memory** can retain bytes across power loss, yet load/store behavior, latency, bandwidth, and atomicity depend on hardware.
- **SSD/HDD** are persistent storage devices, typically accessed via file/block I/O. Do not assume they provide the atomic operation semantics and performance required to serve as a Java heap.
- **DAX (Direct Access)** is a way the kernel/filesystem provides memory-mapped access to a compatible device, typically bypassing the conventional page cache.
- **Memory-mapped file** maps bytes from a file into a process's address space; mapping by itself does not mean every write has been synced or multi-field updates are atomic.

Not every **alternative memory device** is non-volatile, and a physically non-volatile device can also be used as **volatile memory** (merely expanding active working capacity, not persisting application data).

### 2.2. What is the heap in the JVM context?

The Java heap is where the JVM allocates objects and arrays per the Java contract, while the byte layout inside it is a **HotSpot/collector implementation detail**, not a persistent storage file format. The Java heap has these characteristics:

1. Object references are managed by the JVM.
2. Collectors may move/compact objects, reuse regions, and update references.
3. Roots may sit on thread stacks, static fields, JNI handles, and other runtime structures.
4. Class metadata, JIT code, and GC bookkeeping may reside **outside** the object heap.
5. After restart, the JVM loads classes and initializes heap and GC state from scratch.

Having some bytes persist physically does not prove all metadata and the root graph can be validly restored.

### 2.3. Virtual address ranges are not object IDs

Illustrative diagram:

~~~text
JVM run 1:
  Order@0xA000 --> String@0xB000
          |
          +------> Customer@0xC000

JVM run 2:
  different heap mapping, different class loaders,
  different GC metadata, different JNI/thread roots.

No public Java SE API exists:
  Object recovered = Runtime.reopenOldObjectAt(0xA000);
~~~

The method name on the final line is purely an **illustration of what Java SE does not provide**. A memory address, `identityHashCode`, or object location in the heap is not a stable business identifier across processes.

## 3. JEP 316: what does `AllocateHeapAt` help with, and what does it NOT help with?

### 3.1. Still-documented syntax

~~~bash
java -Xms1g -Xmx1g -XX:AllocateHeapAt=/mnt/pmem -jar app.jar
~~~

The command is only meaningful when `/mnt/pmem` is a filesystem path on a **suitable memory device** and the environment has sufficient permissions, capacity, and semantics. **Do not run it on a regular disk directory and claim NVDIMM is being used.**

According to Java launcher documentation:

- `-XX:AllocateHeapAt=<path>` asks HotSpot to memory-map the Java object heap on the alternative device indicated by the path.
- The device must provide DRAM-like semantics needed by the JVM, including corresponding atomic operations.
- Other structures, such as metaspace, code heap, and thread stacks, retain separate DRAM areas under the feature description.
- Flags like `-Xms`, `-Xmx`, and collector options continue operating within their respective scopes.

### 3.2. This is volatile use of non-volatile media

The word "persistent" in the device name does not automatically turn the JVM heap into a **durable object graph**. Even when backing memory is physically non-volatile, Java object allocations in that region remain subject to reachability and GC rules **within the current JVM session**.

JEP 316 **does not** provide:

- A stable snapshot for a new JVM to mount and restore.
- Standardized persistent object IDs or a root registry.
- A durable layout definition for `String`/`HashMap`/`record`.
- Automatic flushing of every field after every Java operation.
- Atomic transactions across multiple objects.
- Replay/recovery of GC, class-loader, and native runtime metadata.
- Ability to restore thread stacks, sockets, locks, or instruction pointers.
- A heap-image compatibility contract across JDK versions.

Therefore, do not call `AllocateHeapAt` "a flag that automatically saves Java objects". Nor take the mmap file used by the JVM as heap backing and hand it to another process to parse as a serialized file.

### 3.3. Does a full heap on an alternative device improve performance?

That cannot be claimed unconditionally. Alternative memory devices may have different latency/bandwidth from DRAM; collector, NUMA, working set, and GC pressure affect throughput, startup, and pauses. Benchmark on **real hardware, OS, JDK build, and workload**; do not guarantee "NVM is faster" or "once the heap is on NVM, DRAM RAM is no longer needed".

### 3.4. Does GC still run?

**Yes.** Objects no longer reachable can still be reclaimed by GC even when the heap uses NVM backing. Do not use non-volatile memory as an excuse to skip memory-leak analysis, heap sizing, or garbage collection tuning.

An object considered important to the business that is **no longer reachable** will not automatically be kept durably merely because the device does not lose power. **Object liveness** managed by GC differs from a database's **durable record lifetime**.

## 4. Why are raw heap bytes not stable recovery data?

### 4.1. JVM-dependent relationships

An object graph in Java contains references to other objects. Interpreting references can depend on heap base, compressed pointers, object layouts, collector, class loaders, and metadata.

After a JVM restart:

- Old objects have no root references in the new JVM.
- Java classes/fields may have changed when upgrading the application version.
- Heap memory may map at a different virtual address.
- The garbage collector may have been moving/reclaiming objects right before a crash.
- Native resources cannot be reused as before.
- Some writes may not yet have reached persistent hardware.

**Do not interpret raw bytes** as Java `Object`s in a new JVM. This is completely different from loading a binary file whose schema is managed by the application.

### 4.2. Crashes can occur between logical changes

Example money transfer:

~~~text
A.balance -= 100
B.balance += 100
~~~

If a crash occurs after the first step, even if the device retains the written bytes, the state can be inconsistent because the transaction involves **two related updates**.

Media non-volatility does not automatically provide transaction atomicity, isolation, or recovery. A WAL, copy-on-write, commit marker, transaction engine, or equivalent mechanism is required.

### 4.3. Byte durability and object safety differ

A valid snapshot needs:

- Format identifier and schema version.
- Business-meaningful data fields (ID, quantity, status, revision).
- Clear encoding and byte order.
- Maximum size bounds to avoid oversized data.
- Checksums to detect ordinary truncation/corruption.
- Validation of business invariants upon recovery.
- A commit protocol and policy for handling half-written records.
- Migration when schema/class versions change.

None of these appear automatically from `new Order()` or the `AllocateHeapAt` flag.

## 5. Non-volatile media, flushing, and transactions: distinct levels

| Level | Guarantee within design scope | NOT provided by that level alone |
| --- | --- | --- |
| Java Memory Model visibility | Another thread can observe writes per happens-before rules | Writes persisted across power loss |
| Persistent physical media | Some bytes may survive power loss | Valid file/application record schema |
| File durability | Writes and syncs data per API and storage semantics | Atomic multi-record updates |
| Application crash consistency | Recovery selects a complete committed state | Off-device backup/replication |
| Object reconstruction | Decodes and instantiates new Java objects | Resuming old process at exact instruction pointer |

### 5.1. Java `volatile` is NOT non-volatile hardware

~~~java
class ReadyState {
    volatile boolean ready;
}
~~~

`volatile` in Java is a mechanism for memory ordering/visibility among threads. It **does not** ensure the `ready` field is written to NVM or restored after a JVM restart.

Three separate concepts:

- **Java `volatile`:** visibility/ordering.
- **Non-volatile memory:** physical byte retention.
- **Persisted state:** the application/storage saved a meaningful record.

### 5.2. `FileChannel.force` is not yet a transaction

Java 17 has `java.nio.channels.FileChannel.force(boolean)`:

~~~java
// Illustrative snippet inside a method that throws IOException.
try (var channel = java.nio.channels.FileChannel.open(
        java.nio.file.Path.of("data.bin"),
        java.nio.file.StandardOpenOption.CREATE,
        java.nio.file.StandardOpenOption.WRITE)) {
    channel.force(true);
}
~~~

The code above has not written any bytes yet and only illustrates the API. In a real flow, write data first and then call `force(true)`. For local storage, the method requests syncing updates belonging to the file channel within Javadoc scope; `true` also requests metadata.

**Do not treat `force` as an atomic multi-file transaction.** The API does not automatically create commit markers, rollbacks, or schema checks. Remote filesystems, OS, firmware, and mount options can have different failure semantics.

### 5.3. Atomic rename and durable rename differ

A common snapshot strategy is:

~~~text
1. Write a complete new temp-file.
2. Sync temp-file contents.
3. Rename/move temp-file to main snapshot name via atomic move.
4. Sync directory metadata when required and supported by platform.
5. On restart, select a valid snapshot.
~~~

Step (3) avoids seeing a partially written file if the filesystem supports atomic moves. However, **atomicity of renaming** and **durability of the directory entry after power failure** are two different properties. Java SE provides no simple portable way to guarantee directory-entry syncing across all OSes/filesystems.

For systems requiring zero data loss, verify specific storage, filesystem, atomic replace semantics, and crash models; or use a database with a clear durability contract.

## 6. Saving application state: files, DBs, and event logs

An application can persist state in ways that remain appropriate today:

1. **Versioned file:** JSON or binary with schema, checksum, and replace/recovery.
2. **Relational database:** transactions, indexes, schema migrations, and backups.
3. **Key-value/document database:** stores records by business ID with a consistency contract.
4. **Write-ahead log:** records actions before applying state; replays on restart.
5. **Event sourcing:** stores events, rebuilds state or pairs with snapshots.
6. **Java Object Serialization:** API still exists, with compatibility/security constraints; deserializing untrusted input is not recommended.

None of these require the Java object heap to reside on NVM. A JVM on DRAM can save durable state to SSD/database. Conversely, a JVM with its heap on NVM still needs a mechanism to write logical state if recovery is desired.

### 6.1. Restoring objects means creating new objects

~~~text
JVM 1:                           JVM 2:
Order object                     Read file/database
  id=order-42    ---> write file     |
  qty=3              state           v
  rev=7                           Decode/validate
                                     |
                                     v
                                  new Order(...)
                                  id=order-42
                                  qty=3
                                  rev=7

Values match, but object identity does not survive across processes.
~~~

`Object.equals` can return true when comparing fields/values of two objects. `==` compares reference identity **within one JVM**, and cannot be used to compare true identity across two independent JVMs.

### 6.2. Why are business IDs important?

To link entities after restoration, store `orderId`, `customerId`, or a stable key; never store memory addresses or `System.identityHashCode`.

Data that should not be persisted verbatim includes:

- `Thread`, stack frames, and live monitors.
- Open sockets/TCP connections/DB connections.
- Native pointers/file descriptors that become invalid.
- `ExecutorService` and runtime-dependent queues upon recovery.
- JIT-compiled machine code.
- VM/GC internal metadata.

After restart, the application rebuilds runtime resources from configuration and persisted state.

## 7. Java Object Serialization is still supported, with limits

### 7.1. `ObjectOutputStream` and `ObjectInputStream`

`java.io.Serializable` and `ObjectOutputStream`/`ObjectInputStream` remain in Java SE. They encode an object graph into a byte stream, then deserialize it into **new** objects in another JVM when classes are compatible.

~~~java
// Illustrative code, only within a program handling checked exceptions.
record ItemState(String id, int count)
        implements java.io.Serializable {}

try (var out = new java.io.ObjectOutputStream(
        java.nio.file.Files.newOutputStream(path))) {
    out.writeObject(new ItemState("item-1", 3));
}
~~~

`path` is a `Path` variable that must be declared in a real program. **This is illustrative code**, not a standalone program; the full runnable example below uses an **explicit binary schema**, avoiding constraints of native Java serialization.

### 7.2. `Serializable` does not automatically save objects

Merely declaring `implements Serializable` **creates no file** and does not automatically sync field changes. You must explicitly invoke serialization to an output stream, close/flush per the proper contract, and implement recovery.

Items not automatically persisted as ordinary object state:

- `static` and `transient` fields.
- Runtime/native handles.
- Thread state and live locks.
- A submitted but uncommitted transaction.
- Objects that do not support serialization.
- Caches rebuilt after restart.

### 7.3. The object graph is reconstructed, not reusing old references

Java serialization can preserve reference sharing/cycles within a stream per specification rules, yet those references are **recreated** inside the new process/JVM. They are not raw addresses retrieved from a JEP 316 heap.

### 7.4. Serious security notice

Deserialization from untrusted sources poses security risks, especially if the classpath contains unsafe classes during initialization/deserialization. Calling `ObjectInputStream.readObject` directly on network requests or attacker-controlled files is not recommended.

When its use is unavoidable, apply `ObjectInputFilter` (JEP 290) to restrict classes/depth/array sizes/bytes, authenticate the source, and perform threat modeling. Filters do not replace schema validation and do not automatically guarantee safety for every graph.

**Modern practice:** prefer formats with explicit schema/versioning, parsers checking sizes and business fields, and error handling; use Java serialization only when there is a sound reason and the data **is trusted**.

## 8. File mapping and NVM: saving bytes, not Java objects

### 8.1. `MappedByteBuffer`

`MappedByteBuffer` is a view of a mapped file region, created by `FileChannel.map`. Illustrative example only, assuming the file is already at least 4,096 bytes:

~~~java
try (var channel = java.nio.channels.FileChannel.open(
        java.nio.file.Path.of("data.bin"),
        java.nio.file.StandardOpenOption.READ,
        java.nio.file.StandardOpenOption.WRITE)) {
    var mapped = channel.map(
            java.nio.channels.FileChannel.MapMode.READ_WRITE,
            0, 4096);
    mapped.putInt(0, 42);
    mapped.force();
}
~~~

`putInt(0, 42)` writes four bytes in the buffer's byte order; it **does not** place an `Integer` object into a persistent object store.

On restart, a new mapping can read those four bytes if the file remains and was saved, but the application must know what offset 0 means. For multiple records, you need ID/length/checksum/version formatting and recovery.

### 8.2. `ExtendedMapMode` supports non-volatile mapping on compatible platforms

JDK 14 introduced map modes in module `jdk.nio.mapmode`:

~~~java
jdk.nio.mapmode.ExtendedMapMode.READ_ONLY_SYNC
jdk.nio.mapmode.ExtendedMapMode.READ_WRITE_SYNC
~~~

Oracle Java SE 25/26 Javadoc still documents these modes. With `READ_WRITE_SYNC` on a supporting platform, `force` can use cache-line writeback for NVM rather than conventional file-device flushing.

**Do not expect this to run on machines lacking appropriate DAX/NVM capability:** `FileChannel.map` can throw `UnsupportedOperationException` for modes unsupported by the implementation.

Even on supporting devices, map modes **only provide access and flushing of mapped bytes**, not an automatic transaction engine for the Java heap.

### 8.3. Foreign Function & Memory API is not object persistence

The Foreign Function & Memory API was standardized in **Java 22** (JEP 454), providing `Arena` and `MemorySegment` to manage off-heap/native memory with deterministic lifetimes.

It is useful for native data layouts and mapped memory, yet still requires code to define **logical format, commits, validation, and recovery** if data must survive restarts. The Java 17 example in this lesson avoids Java 22 APIs to stay runnable on Java 17.

## 9. Complete Java 17+ program: saving and restoring state across two JVMs

This example **does not depend on NV-DIMM**. It demonstrates the exact boundary: an object in JVM 1 is **encoded into a record**, and JVM 2 **decodes and creates a new object**.

The application saves one record:

~~~text
orderId  = order-42
quantity = 3
revision = 7
~~~

Format of `order-snapshot.bin`:

| Component | Format | Meaning |
| --- | --- | --- |
| Magic | 4-byte int = `0x4A533031` | Identifies `JS01` |
| Format version | 2-byte unsigned int = `1` | Schema check |
| Order ID | `DataOutputStream.writeUTF` | Java Data stream Modified UTF-8 |
| Quantity | 4-byte int | Quantity |
| Revision | 8-byte long | State revision |
| CRC32 | 4-byte int | Detects ordinary corruption |

**CRC32 is not a MAC/signature against malicious tampering.** If the file faces an attacker threat model, appropriate authentication/encryption/permissions are needed.

### 9.1. Full source code

Save file **`PersistentMemoryVsObjectStateDemo.java`**:

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.zip.CRC32;

public final class PersistentMemoryVsObjectStateDemo {
    private static final int MAGIC = 0x4A533031; // JS01
    private static final int VERSION = 1;
    private static final int MAX_BYTES = 4096;
    private static final String FILE_NAME = "order-snapshot.bin";

    private PersistentMemoryVsObjectStateDemo() {
    }

    record OrderState(String id, int quantity, long revision) {
        OrderState {
            if (id == null || id.isBlank() || id.length() > 100
                    || quantity < 0 || revision < 0) {
                throw new IllegalArgumentException(
                        "invalid order state");
            }
        }
    }

    static byte[] encode(OrderState state) throws IOException {
        var bytes = new ByteArrayOutputStream();

        try (var out = new DataOutputStream(bytes)) {
            out.writeInt(MAGIC);
            out.writeShort(VERSION);
            out.writeUTF(state.id());
            out.writeInt(state.quantity());
            out.writeLong(state.revision());
        }

        byte[] data = bytes.toByteArray();
        var crc = new CRC32();
        crc.update(data);

        return ByteBuffer.allocate(
                data.length + Integer.BYTES)
                .put(data)
                .putInt((int) crc.getValue())
                .array();
    }

    static OrderState decode(byte[] data) throws IOException {
        if (data.length < 24 || data.length > MAX_BYTES) {
            throw new IOException("invalid snapshot length");
        }

        int contentLength = data.length - Integer.BYTES;
        int storedChecksum = ByteBuffer.wrap(
                data, contentLength, Integer.BYTES).getInt();

        var crc = new CRC32();
        crc.update(data, 0, contentLength);

        if (storedChecksum != (int) crc.getValue()) {
            throw new IOException("snapshot checksum mismatch");
        }

        try (var in = new DataInputStream(
                new ByteArrayInputStream(
                        data, 0, contentLength))) {
            if (in.readInt() != MAGIC) {
                throw new IOException("invalid snapshot magic");
            }
            if (in.readUnsignedShort() != VERSION) {
                throw new IOException(
                        "unsupported snapshot version");
            }

            String id = in.readUTF();
            int quantity = in.readInt();
            long revision = in.readLong();

            if (in.read() != -1) {
                throw new IOException(
                        "unexpected trailing bytes");
            }

            try {
                return new OrderState(id, quantity, revision);
            } catch (IllegalArgumentException ex) {
                throw new IOException(
                        "invalid persisted business state", ex);
            }
        }
    }

    static void save(OrderState state) throws IOException {
        Path dest = Path.of(FILE_NAME).toAbsolutePath();
        Path dir = dest.getParent();
        Path temporary = Files.createTempFile(
                dir, ".order-snapshot-", ".tmp");

        try {
            byte[] content = encode(state);
            try (var channel = FileChannel.open(
                    temporary,
                    StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                var buffer = ByteBuffer.wrap(content);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                channel.force(true);
            }

            try {
                Files.move(
                        temporary,
                        dest,
                        StandardCopyOption.ATOMIC_MOVE,
                        StandardCopyOption.REPLACE_EXISTING);
            } catch (AtomicMoveNotSupportedException ex) {
                throw new IOException(
                        "atomic move unsupported", ex);
            }
        } finally {
            Files.deleteIfExists(temporary);
        }
    }

    static OrderState load() throws IOException {
        byte[] bytes = Files.readAllBytes(
                Path.of(FILE_NAME));
        return decode(bytes);
    }

    static String describe(OrderState s) {
        return s.id() + "|" + s.quantity() + "|"
                + s.revision();
    }

    public static void main(String[] args)
            throws IOException {

        if (args.length != 1) {
            throw new IllegalArgumentException(
                    "expected save or load");
        }

        switch (args[0]) {
            case "save" -> {
                var original = new OrderState("order-42", 3, 7);
                save(original);
                System.out.println(
                        "saved=" + describe(original));
            }

            case "load" -> {
                OrderState restored = load();
                OrderState expected =
                        new OrderState("order-42", 3, 7);

                System.out.println(
                        "loaded=" + describe(restored));
                System.out.println(
                        "equalValues="
                        + restored.equals(expected));
                System.out.println(
                        "sameReference="
                        + (restored == expected));
            }

            default -> throw new IllegalArgumentException(
                    "expected save or load");
        }
    }
}
~~~

### 9.2. Compile/run two separate processes

Run inside a **new writable test directory** with no important files. Compile:

~~~bash
javac --release 17 -encoding UTF-8 PersistentMemoryVsObjectStateDemo.java
~~~

Run the **first JVM**:

~~~bash
java PersistentMemoryVsObjectStateDemo save
~~~

**Exact stdout if write succeeds:**

~~~text
saved=order-42|3|7
~~~

The file `order-snapshot.bin` is now **encoded logical state**. The Java object `original` in the first process no longer exists as a live object once that process exits.

Run the **second JVM** in the same directory after the command above finishes:

~~~bash
java PersistentMemoryVsObjectStateDemo load
~~~

**Exact stdout:**

~~~text
loaded=order-42|3|7
equalValues=true
sameReference=false
~~~

Explanation:

1. The new JVM reads the file, checks magic, schema version, CRC32, size bounds, and data.
2. The new JVM calls the `OrderState` constructor to instantiate the `restored` record. This is **not** restoring the memory address of an object from the prior JVM.
3. `expected` is a **different** record created in the new JVM to verify logic.
4. `equals==true` because both records have identical component values.
5. `==false` because `restored` and `expected` are references to two distinct objects.
6. If the file is deleted, truncated, has its checksum altered, or mismatches version, the program throws an error rather than pretending recovery is possible.
7. `writeUTF` uses Java Data streams' **modified UTF-8**, so do not claim the format is directly interchangeable as standard UTF-8 across every language.

### 9.3. Does the demo guarantee zero data loss on power outage?

**Not comprehensively.** The example takes several good steps:

- Creates a temp file in the same directory.
- Writes all bytes and checksum.
- Calls `FileChannel.force(true)`.
- Uses `Files.move` with `ATOMIC_MOVE`.
- Validates the format on load.

However, limitations remain:

- **Atomic rename is not necessarily a durable rename**. A filesystem may require syncing directory metadata after the move.
- There is no single portable Java SE way to guarantee directory-entry syncing across every OS/filesystem.
- `ATOMIC_MOVE` may be unsupported; the code deliberately throws `IOException` rather than silently treating an ordinary move as atomic.
- When the target already exists, atomic-move overwrite semantics depend on the provider; production code must verify.
- The demo lacks concurrent-writer coordination, multi-record transactions, backups, or replication.
- File size is checked **after `readAllBytes`**; for files from untrusted sources or large sizes, check size beforehand/stream-read to protect memory.
- CRC32 detects ordinary corruption only, **not** protection against an attacker who can modify the file.

Therefore, this program demonstrates **save/restore across two JVMs**, not a transactional database or zero-data-loss certification.

## 10. When a real application needs complex recovery

### 10.1. One snapshot is insufficient for many records

If an application has millions of orders, balances, and relations, one simple file cannot solve:

- Concurrent updates.
- Partial writes and crashes after the first write step.
- Multi-record transaction atomicity.
- Data deduplication and ID generation.
- Snapshot versioning and schema migration.
- Backup/replication and disaster recovery.
- Indexing and fast recovery.
- Encryption, authorization, and auditing.

When transactions are required, consider **database transactions/WAL** rather than building a heap persistence engine from scratch.

### 10.2. Do not serialize all objects indiscriminately

Classify state:

~~~text
Durable source of truth:
  Orders, payments, balances, audit records

Rebuildable data:
  Indexes, caches, compiled query plans, projections

Runtime resources:
  Threads, sockets, JDBC connections, executors,
  process-local locks, native pointers

Only the group of state genuinely needing durability must be designed
to be saved/restored under the corresponding data contract.
~~~

Saving every live object bloats snapshot size, couples class versions, and stores unnecessary objects/caches.

### 10.3. Java Serialization is a tool, not a durability guarantee

Even if `out.writeObject(state)` succeeds, you must still ensure output file/storage commit, compatibility, and recovery policies. Java serialization specifies stream format, not a substitute for fsync/WAL/database commits.

### 10.4. Logical references instead of pointers

If `Order` has a `customer`, the format can store `customerId`, and upon recovery use a repository to look up the right `Customer` and reconnect the association. Do not persist JVM pointer addresses or assume a virtual address always represents the same object.

### 10.5. Process checkpoint/restore is a separate topic

Checkpoint/restore technologies can reduce startup or restore part of a process's state in specific environments, yet carry constraints around JVM, OS, JDK build, sockets, file descriptors, and security. **JEP 316 does not provide a universal Java SE checkpoint/restore API.**

Do not use the term checkpoint as another way of saying "heap on NVM".

## 11. Container/Kubernetes: persistent volumes differ from a persistent heap

In containers, even if the host uses SSDs or persistent memory, files written to the **ephemeral container layer** can be lost when a Pod/container is replaced.

To persist logical state across Pod lifecycles, use a database or storage volume with an appropriate persistence contract (such as Kubernetes PersistentVolume/PersistentVolumeClaim) and verify backup/restore.

~~~text
JVM heap backed by NVM device
    DIFFERS FROM
snapshot file on a PVC
    DIFFERS FROM
committed database transaction
    DIFFERS FROM
object graph of a new JVM after restore
~~~

A persistent PVC does not create ACID transactions on its own; it is only a storage layer. And `-XX:AllocateHeapAt` does not alter the chain of responsibility for saving/restoring application data.

### If a container is OOMKilled, do objects survive?

Not automatically. The kernel can terminate the Java process, and a new JVM initializes a fresh heap. Only state that was written/committed and resides on surviving storage can be recovered by the application per its schema. Even if the backing device retains bytes, JEP 316 still provides **no** automatic object recovery.

## 12. Durability design and testing workflow

### Step 1: Define the contract

For example:

~~~text
After the API returns "confirmed":
  order state must survive a JVM restart.
  status/quantity/total must remain consistent.
  payment transactions must never be lost or duplicated.
~~~

Before saying "persist", define **when a commit is considered successful** and the failure model (JVM crash, OS crash, power failure, node loss).

### Step 2: Choose storage fit for purpose

- Infrequently changing config files: versioned atomic replace.
- Business transactions: transactional database with WAL.
- Audit/event streams: durable log with offsets/commits.
- Caches: rebuildable after restart.
- Specialized NVM byte data: NVM-aware storage engine with layout/flush/recovery.

### Step 3: Define format and migration

Attach magic/version or schema name/version, stable business IDs, required fields, length bounds, checksums, and validation. Build migration logic when adding/removing fields. Never store raw Java memory layouts verbatim.

### Step 4: Design commit/crash consistency

Define write order, flushes, commit markers, atomic publish, rollback/replay, and retry idempotency. Check local/remote storage systems and directory durability conditions. Do not treat standalone `Files.writeString` as proof data is durable across all failure modes.

### Step 5: Verified recovery

When a new JVM starts:

1. Read state from durable storage.
2. Check integrity, version, and bounds.
3. Migrate schema if the contract allows.
4. Construct new objects via constructors/validation.
5. Rebuild caches/indexes and reopen connections.
6. Replay/roll back incomplete transactions.
7. Mark the application ready only after recovery succeeds.

### Step 6: Test failure windows

Practice in an **isolated** environment without destroying real data:

- Normal JVM restart.
- SIGKILL between two writes.
- Corrupted/truncated snapshot file.
- Disk full or permission denied.
- Storage unavailable.
- Incompatible schema upgrade.
- Pod rescheduled to another node.
- Transaction retries/duplicate execution.
- Crash right after sending response but before durable commit.
- Restore from backup on disk failure.

One successful restart test does not prove the system survives every power loss.

## 13. Quick decision table

| Real goal | Appropriate tool/design | What NOT to rely on |
| --- | --- | --- |
| Increase live Java heap capacity on another device | `-XX:AllocateHeapAt` when supported by JDK/hardware | Mistaking it for a snapshot |
| Persist a config/versioned record | Java NIO file I/O + schema + flush/atomic publish | Raw object memory |
| Persist money/transactions | Database/WAL/transactions | Calling `System.gc()` once |
| Rebuild cache after restart | Source of truth + cache warm-up | Serializing the whole heap |
| Store bytes on NVM map | `MappedByteBuffer`, suitable NVM mapping | Treating map = object DB |
| Safe native memory access in Java 22+ | `Arena`/`MemorySegment` | Treating memory lifetime = persistence |
| Restore object values across JVMs | Decode/validate into new objects | Memory addresses/`==` |
| Protect data across node failure | Backup/replication + storage durability policy | Single-node non-volatile device alone |

## 14. Common errors when learning this topic

| Claim | Why is it wrong? | Correct understanding |
| --- | --- | --- |
| NVM still has bytes so the JVM resumes from old objects | Classes/GC/threads/heap roots are not restored | Explicit state recovery |
| `AllocateHeapAt` is a snapshot-saving command | It only selects memory backing for the live heap | Use separate storage |
| Heap on NVM means no GC | GC still manages object liveness | Tune/optimize GC normally |
| `volatile` fields automatically survive reboots | Java volatile governs visibility/order | Use file/DB commits |
| `-Xmx` determines snapshot size | Xmx is the heap limit | Storage files have their own logic |
| Save object pointer and reopen later | Virtual addresses are unstable and not IDs | Save business keys |
| Flushing field A guarantees transaction A+B | Multi-write atomicity is lacking | WAL/transactions |
| `MappedByteBuffer` is a persistent Java object store | Only maps file bytes | Schema and decoding |
| `FileChannel.force` is always a DB commit | Only syncs within API scope | Separate transactions/atomicity |
| Atomic rename is always durable after power loss | Directory entry may need syncing | Check filesystem |
| `Serializable` automatically saves every object | Must actually write to an output stream | Explicit saving |
| Deserializing network data is always safe | Can exploit classpath gadgets | Avoid/filter/validate |
| After load, `==` must be true | Objects are newly constructed | Compare values/IDs |
| CRC32 is a security signature | Has no secret key | Use appropriate MAC/signature |
| NVM always has the same latency as DRAM | Hardware tiers differ | Benchmark |
| Java 17 has the final FFM API | FFM finalized in Java 22 | Use Java 17 NIO for demo |
| One snapshot is a complete database | Lacks concurrency/transactions/replication | Valid storage engine |
| PVC automatically creates state transactions | PVC is a storage layer | Commit protocol |
| One passing crash test is enough | Multiple failure windows exist | Systematic testing |

## 15. Code review checklist

- [ ] Clearly stated whether this is **physical byte retention** or **application state recovery**?
- [ ] Not claiming JEP 316 automatically restores the Java heap after restart?
- [ ] Checked JDK/OS/hardware and `AllocateHeapAt` conditions before deploying?
- [ ] Not confusing DRAM, NVM, SSD, DAX, and file mapping?
- [ ] Not persisting memory addresses or JVM internal metadata?
- [ ] Schema version, magic, file/record size bounds, and validation included?
- [ ] Checksum or integrity protection suited to the threat model?
- [ ] Storage persistent across Pod/host lifecycles as required?
- [ ] Commit/force/atomic publish present and durability limits understood?
- [ ] Transactions used when multiple records are related?
- [ ] Migration and backup strategy included?
- [ ] Untrusted deserialization avoided?
- [ ] Plan to reopen runtime handles after restoration?
- [ ] Tested multiple failure windows in a test environment?
- [ ] Measured performance/GC if using real alternative memory?
- [ ] RPO/RTO and recovery requirements distinguished?

### 15.1. Self-check questions

**Question 1.** What does JDK 10 JEP 316 allow?

**Answer:** Placing the live Java object heap on a suitable alternative memory device using `-XX:AllocateHeapAt`.

**Question 2.** Does a heap on NVDIMM automatically restore Java objects after restart?

**Answer:** No. JEP 316 provides no schema, object IDs, roots, or runtime recovery.

**Question 3.** Does Java `volatile` make data survive power failure?

**Answer:** No; `volatile` manages thread visibility/ordering.

**Question 4.** When decoding a snapshot in a new process, are the old objects reused directly?

**Answer:** No, the JVM constructs new objects from persisted logical data.

**Question 5.** Is `ObjectOutputStream` still supported?

**Answer:** Yes, but you must explicitly write to the stream, there are security risks with untrusted input, and compatibility must be managed.

**Question 6.** Does `MappedByteBuffer.force()` automatically create multi-object transactions?

**Answer:** No. It relates to syncing mapped bytes; transactions require separate design.

**Question 7.** Does CRC32 prevent malicious data tampering?

**Answer:** No; it only detects ordinary corruption.

**Question 8.** Can an object be restored via its old `System.identityHashCode`?

**Answer:** No. It is not a persistent object ID across processes.

**Question 9.** Why is a schema version needed?

**Answer:** Because the application/classes can upgrade versions and the storage format must support checking/migration.

**Question 10.** Is a snapshot file in ephemeral container storage guaranteed to survive Pod replacement?

**Answer:** No. Persistent storage/databases and understanding failure semantics are needed.

**Question 11.** Why is an atomic rename not necessarily durable across power loss?

**Answer:** Directory metadata may not have synced per filesystem/OS behavior.

**Question 12.** How should a Java 17 program persist state without NVDIMM?

**Answer:** Save to a file/DB with clear schema and commits, then read/validate on restart and construct new objects.

## 16. Still-applicable official sources

- [OpenJDK JEP 316 — Heap Allocation on Alternative Memory Devices](https://openjdk.org/jeps/316): goal of the Java 10 feature regarding memory placement.
- [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-XX:AllocateHeapAt` remains documented; notes other parts stay in DRAM.
- [OpenJDK mainline — java launcher source documentation](https://github.com/openjdk/jdk/blob/master/src/java.base/share/man/java.md): current description of `AllocateHeapAt`.
- [Oracle Java SE 17 — FileChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/FileChannel.html): `force(boolean)`, file mapping, read/write, and local/remote limits.
- [Oracle Java SE 17 — MappedByteBuffer](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/MappedByteBuffer.html): mapped memory and `force()`.
- [Oracle Java SE 25 — ExtendedMapMode](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html): `READ_WRITE_SYNC`/`READ_ONLY_SYNC` when NVM mapping is supported.
- [Oracle Java SE 17 — ObjectOutputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/ObjectOutputStream.html): Java object serialization stream.
- [Oracle Java SE 17 — ObjectInputStream](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/ObjectInputStream.html): reconstructing objects from streams and input warnings.
- [Java Object Serialization Specification — System Architecture](https://docs.oracle.com/en/java/javase/17/docs/specs/serialization/serial-arch.html): object graph contract and compatibility.
- [OpenJDK JEP 290 — Filter Incoming Serialization Data](https://openjdk.org/jeps/290): filtering deserialized data when usage is unavoidable.
- [OpenJDK JEP 352 — Non-Volatile Mapped Byte Buffers](https://openjdk.org/jeps/352): mapped modes for NVM since Java 14.
- [OpenJDK JEP 454 — Foreign Function & Memory API](https://openjdk.org/jeps/454): standard API since Java 22 for native memory; does not automatically guarantee persistence.
- [Oracle Java SE 17 — Files.move](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html#move(java.nio.file.Path,java.nio.file.Path,java.nio.file.CopyOption...)): atomic file move and implementation limits.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): storage lifecycle and PVC usage permissions.

**Conclusion:** **Non-volatile memory** can retain physical bytes; a **Java heap on NVM** remains a heap managed by the JVM/GC within one process. JEP 316 **does not** automatically turn objects into durable records. To have state survive restarts, you must **encode into a versioned schema format, write and commit per storage requirements, verify integrity, and decode/construct new objects**. Properly distinguishing the physical, transactional, and recovery layers prevents serious design errors in Java systems.
