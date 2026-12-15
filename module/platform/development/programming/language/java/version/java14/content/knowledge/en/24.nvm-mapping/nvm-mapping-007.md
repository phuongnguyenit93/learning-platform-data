# Distinguishing Data Durability from Atomicity and Thread Synchronization in Java NVM Mapping

## 1. Three distinct properties that must not be used interchangeably

With Java NIO, a file can be mapped into a process's address space via `FileChannel.map(...)` and accessed as a `MappedByteBuffer`. When the file resides on memory that retains data upon power loss (*non-volatile memory*, NVM) and the platform supports appropriate mapping modes, the program can request that modifications be written durably.

However, **writing data down to the device does not mean the write operation is atomic; an atomic operation does not mean threads are synchronized; and synchronizing threads does not mean data is durable across crashes**.

Three concepts must be separated:

| Property | Question it answers | Example mechanisms | What it **does not** guarantee |
| --- | --- | --- | --- |
| **Durability** | After a write is acknowledged, has data been written to suitable storage rather than remaining only in volatile cache? | `MappedByteBuffer.force()`/`force(index,length)` on a supporting mapping; proper flush policy and device | Multiple fields updating together in an all-or-nothing manner |
| **Atomicity** | Does an update appear as **an indivisible unit** to observers or recovery? | Atomic primitives within applicable guarantees; transaction/WAL/copy-on-write protocols for multiple bytes/fields | Bytes having been pushed to NVM across a crash |
| **Synchronization/visibility** | How do threads/processes coordinate and what ordering and state of data do they see? | `synchronized`, `Lock`, acquire/release operations, cross-process `FileLock` protocols | Data having been durably flushed or a crash-safe transaction |

**Core message:** `force()` is a **persistence** operation—not `synchronized`, not a transaction, and not an instruction that merges two `putInt` calls into a single atomic update.

This lesson sits in the **"NVM Mapping" context of Java 14**. JEP 352 (*Non-Volatile Mapped Byte Buffers*) introduced specialized mapping modes in Java 14; the `MappedByteBuffer` and `jdk.nio.mapmode.ExtendedMapMode` APIs remain present in modern Java. Sample programs use **stable Java 17+**, without preview or legacy features.

## 2. NVM, memory mapping, and the scope of the persistence promise

### 2.1. What is mapping?

With `FileChannel.map(...)`, a region of a file is mapped into memory that Java can read/write through a `MappedByteBuffer`:

```java
// Snippet inside a method; channel is a FileChannel opened READ/WRITE.
MappedByteBuffer map =
        channel.map(FileChannel.MapMode.READ_WRITE, 0, 4096);

map.putInt(0, 42);
map.force(0, Integer.BYTES);
```

Two important APIs:

- `putInt(0, 42)`: modifies **mapping contents** at offset 0. There is no promise that the moment the call returns, all bytes are on persistent hardware.
- `force(0, Integer.BYTES)`: requests that changes belonging to that mapped range be written to the device per the API and mapping mode contract.

This is an illustrative snippet on a mapped file region. It **does not prove** `putInt` is atomic, nor does it permit skipping concurrency management if multiple threads share the buffer.

### 2.2. Mapping modes

| Mode | Meaning | Persistence notes |
| --- | --- | --- |
| `FileChannel.MapMode.READ_ONLY` | Read file region | Disallows writes; `force` is not used for writing |
| `FileChannel.MapMode.READ_WRITE` | Regular read/write file region | Can use `MappedByteBuffer.force` to push changes to storage |
| `FileChannel.MapMode.PRIVATE` | Private copy-on-write mapping | Private changes are not propagated to the source file like a shared writable mapping |
| `ExtendedMapMode.READ_ONLY_SYNC` | Specialized read-only mode for non-volatile RAM | Requires platform/filesystem support |
| `ExtendedMapMode.READ_WRITE_SYNC` | Specialized read/write mode for non-volatile RAM | `force` uses cache-line writeback on supporting implementations |

Both `ExtendedMapMode` constants reside in the **JDK module `jdk.nio.mapmode`**, not in standard `FileChannel.MapMode`. They remain current APIs but are **JDK- and platform-dependent**. On Linux, the implementation uses `MAP_SYNC`/`MAP_SHARED_VALIDATE` options on `mmap` when mapping suitable files.

**Not every SSD, NVMe drive, or regular filesystem is a valid DAX/NVM mapping target.** A storage drive with good data retention does not mean `READ_WRITE_SYNC` is supported. Use this mode only when OS, hardware, filesystem, and runtime meet requirements; otherwise, the mapping call may fail, e.g., with `UnsupportedOperationException`.

### 2.3. What exactly does `force()` guarantee?

Under the `MappedByteBuffer.force` contract for a regular read/write mapping:

- For a **file on a local storage device**, when `force()` returns successfully, changes within the requested buffer range have been written to the device per the API guarantee.
- For a **file not on a local device**, the API offers no equivalent guarantee.
- `force(index, length)` applies to a range; implementations **may flush additional bytes outside the range**, due to device granularity.
- On read-only or private mappings, calling `force` may have no effect; on specialized modes, behavior depends on the mode/implementation.
- On write failure, the API may throw an exception such as `UncheckedIOException`. Never swallow the error and mark the write successful.

For `READ_WRITE_SYNC` on real NVM, `ExtendedMapMode` documentation explains that the `force` path uses **cache-line writeback** instead of file/block-device flushing. This is a technical persistence distinction, **not** a transaction promise.

**Very important limitation:** storage persistence guarantees also depend on the OS contract, drivers, filesystem, hardware, cache/flush correctness, and the device's power-loss protection. The Java API does not provide a transaction engine or multi-field recovery mechanism via a single `force` call.

## 3. Why does data durability not mean atomicity?

Suppose a record is encoded as **two 32-bit fields**:

```text
offset 0..3: balance
offset 4..7: checksum or a value dependent on balance
```

The program wants to transition state from `(100, -100)` to `(200, -200)`:

```java
map.putInt(0, 200);  // Write field 1
map.putInt(4, -200); // Write field 2
map.force(0, 8);     // Request durable write of this region
```

**This is not an atomic transaction.** Consider crash timing:

1. **Before the first write:** the file may still hold the old state.
2. **Between the two writes:** the program changed `balance` without updating the dependent value yet.
3. **After both writes but before `force` completes:** part, all, or none of the changes may have been pushed to storage; you cannot infer crash outcomes from normal execution.
4. **After `force` returns successfully on a local mapping/file meeting contract conditions:** the durability request for the flushed region has been executed. Yet this **does not make the two write statements all-or-nothing** when another thread can observe between statements or when a crash strikes mid-update.

Calling `force(0, 8)` **does not** replace a transaction commit mechanism. Nor can you assume a single `putInt` is always an atomic write at the storage/NVM level simply because Java has an `int` type.

### "Atomic" at what level?

Asking "is the write atomic?" must specify **who is observing**:

- **Atomic with respect to live Java threads?** A shared lock wrapping both fields can be used; only threads obeying that lock observe a consistent state.
- **Atomic with respect to a primitive/memory access?** Depends on API, size, alignment, access mode, and platform. Do not generalize `AtomicInteger` or `VarHandle` guarantees to arbitrary `MappedByteBuffer.putInt`/`putLong`.
- **Atomic across power loss/crash?** Requires a designed and tested storage and recovery protocol; a sequence of byte writes and `force` does not create all-or-nothing semantics on its own.

**Atomicity of "each individual store" differs from atomicity of "a multi-field record."** Even if each individual write is atomic in a defined context, a transaction composed of two writes can still expose an intermediate state.

## 4. Thread synchronization is another axis

### 4.1. `MappedByteBuffer` is not automatically thread-safe

Java NIO documentation states clearly that `Buffer`s **are not safe for concurrent use by multiple threads** without coordination. They hold position (`position`), limit (`limit`), mark state, and a shared data region.

```java
// Intentionally buggy example: multiple threads sharing buffer without coordination.
int current = map.getInt(0);
map.putInt(0, current + 1);
```

Two threads may both read `5` and both write `6`: one increment is lost. Calling `map.force()` afterward can push the **wrong value `6`** very durably to storage. **A durable bug is still a bug.**

Using absolute-index `getInt(0)`/`putInt(0, value)` avoids mutating `position` concurrently, yet **does not make a read–modify–write operation atomic**. `duplicate()` and `slice()` have separate positional state, yet **share the byte contents** of the original mapping; they do not prevent data races in overlapping byte regions.

### 4.2. What do `synchronized` and `Lock` solve?

A shared lock ensures threads **following the same protocol** do not concurrently execute the critical update section:

```java
Object mutex = new Object();

synchronized (mutex) {
    int next = map.getInt(0) + 1;
    map.putInt(0, next);
    map.putInt(4, -next);
}
```

If **every reader and writer in the JVM** uses the same `mutex` for that pair of fields, they will not see half-updated states from interleaved execution. At the same time, the monitor lock enforces the appropriate Java Memory Model **happens-before** edge: actions before releasing the lock are observable in order by a thread subsequently acquiring the same lock.

However:

- `synchronized` **does not flush data to NVM**.
- This lock only applies to code within the **same JVM** using the **same lock object**.
- If a thread skips the lock or an independent process accesses the same file, the internal lock offers no protection.
- If the JVM/OS crashes between the two writes, the lock vanishes with the process; it does not turn the update sequence into a durable transaction.

`ReentrantLock` provides corresponding memory-synchronization guarantees per the `Lock` API, yet does not replace `force`.

### 4.3. Do `volatile`, `AtomicInteger`, or `VarHandle` replace `force`?

No. `volatile`/`VarHandle` with appropriate access modes define **atomicity/visibility/ordering** for supported accesses within the Java memory model; `AtomicInteger` provides atomic operations on the corresponding Java variable. Those mechanisms do not perform a **storage flush**.

For example, an `AtomicInteger` safely incremented on the heap can still lose its entire state when the JVM/host shuts down unless persistence logic exists. Likewise, `VarHandle.setRelease(...)` is not a "persist bytes to NVM" instruction and does not make a multi-write sequence crash-atomic.

If an application uses `MethodHandles.byteBufferViewVarHandle(...)` for atomic operations on a direct/mapped buffer, it must satisfy the API's **alignment, access type, and platform support** rules, and still design durability, recovery, and cross-process synchronization separately. Do not use this API as a shortcut to bypass transaction principles.

## 5. Synchronization across **processes**: `FileLock`'s specific role

Two independent JVMs can open/map the same file concurrently. A `synchronized (mutex)` in process A **does not prevent** process B from updating the file.

`FileChannel.lock()`/`tryLock()` returns a `FileLock`, a coordination mechanism backed by the OS's locking facilities:

```java
// Snippet inside a method; channel is a validly opened FileChannel.
try (java.nio.channels.FileLock lock = channel.lock()) {
    // Perform operations per the application protocol.
}
```

Important notes from Java documentation:

- File locks are held **on behalf of the entire JVM**, so they are **unsuitable for coordinating threads within the same JVM**. Use `synchronized`/`Lock` for that.
- On some OSes/filesystems, file locks are merely **advisory**: cooperating processes must obey the locking protocol to stay safe; the lock does not prevent reads/writes from a program that ignores it.
- Some systems impose restrictions when combining **file locks and memory mapping**, or may disallow both simultaneously.
- A file lock **does not guarantee durability** and does not recover incomplete transactions when a process dies.
- Data versions/formats must be coordinated, along with handling crashes occurring after releasing a lock or before flushing.

Thus, with multiple JVMs, you may need **both intra-JVM locks + a file-locking protocol + a persistence protocol**, depending on access patterns. Never assume every filesystem or OS gives the same cross-process guarantees.

## 6. Standalone Java 17+ program: two threads, one mapping, and one reopen

This example intentionally uses **regular `READ_WRITE` file mapping**, **not specialized NVM/DAX**, so it runs on common development machines. It demonstrates three **separate** activities:

1. **Synchronization:** two threads concurrently update the pair `(counter, -counter)` under a shared `mutex`.
2. **Durability request:** after both threads finish, the program calls `MappedByteBuffer.force(0, 8)`.
3. **Read-back verification:** a **new Java process** reopens the file and verifies the values persisted across normal termination.

**Note:** reading back **is not a power-loss test**, does not prove the field-pair update is crash-atomic, and does not prove `READ_WRITE_SYNC` works on NVM.

### File `Main.java`

```java
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class Main {
    private static final int SIZE = 8;
    private static final int UPDATES_PER_THREAD = 500;

    static void write(Path path) throws Exception {
        try (FileChannel channel = FileChannel.open(
                path,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {
            MappedByteBuffer map =
                    channel.map(FileChannel.MapMode.READ_WRITE, 0, SIZE);
            map.order(ByteOrder.BIG_ENDIAN);
            map.putInt(0, 0);
            map.putInt(4, 0);

            Object mutex = new Object();
            Runnable task = () -> {
                for (int i = 0; i < UPDATES_PER_THREAD; i++) {
                    synchronized (mutex) {
                        int next = map.getInt(0) + 1;
                        map.putInt(0, next);
                        map.putInt(4, -next);
                    }
                }
            };
            Thread first = new Thread(task, "writer-one");
            Thread second = new Thread(task, "writer-two");
            first.start();
            second.start();
            first.join();
            second.join();

            synchronized (mutex) {
                int count = map.getInt(0);
                System.out.println("THREADS_DONE="
                        + (!first.isAlive() && !second.isAlive()));
                System.out.println("COUNTER=" + count);
                System.out.println("PAIR_VALID=" + (map.getInt(4) == -count));
                map.force(0, SIZE);
                System.out.println("FORCE_RETURNED=true");
            }
        }
    }

    static void read(Path path) throws Exception {
        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            MappedByteBuffer map =
                    channel.map(FileChannel.MapMode.READ_ONLY, 0, SIZE);
            map.order(ByteOrder.BIG_ENDIAN);
            int count = map.getInt(0);
            System.out.println("REOPENED_COUNTER=" + count);
            System.out.println("REOPENED_PAIR_VALID="
                    + (map.getInt(4) == -count));
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException("Usage: Main write|read file");
        }
        Path path = Path.of(args[1]);
        switch (args[0]) {
            case "write" -> write(path);
            case "read" -> read(path);
            default -> throw new IllegalArgumentException(args[0]);
        }
    }
}
```

### Compile and run

```bash
javac --release 17 -encoding UTF-8 Main.java
java Main write state.dat
java Main read state.dat
```

**Exact stdout verified on a modern JDK:**

```text
THREADS_DONE=true
COUNTER=1000
PAIR_VALID=true
FORCE_RETURNED=true
REOPENED_COUNTER=1000
REOPENED_PAIR_VALID=true
```

**Why the output is deterministic:**

- Both threads each perform `500` increments **while holding `mutex` across the read–modify–write**, so the total after `join()` is `1000`.
- Each iteration updates `counter` and its negation `-counter` inside the same locked section. The check after both threads finish prints `PAIR_VALID=true`.
- `map.force(0, SIZE)` requests flushing the mapped file region before printing `FORCE_RETURNED=true`. That only reports that **the call returned without error** in this test, not a crash-safe transaction guarantee.
- `java Main read state.dat` is a **separate process**. It opens the file read-only, reads both fields, and validates them again. Consistency after a **normal** exit does not prove the data structure can recover if power fails right between the two writes.
- The example writes 8 bytes at offsets 0 and 4; `ByteOrder.BIG_ENDIAN` is set explicitly in both processes for consistent binary formatting.

Re-running `write` resets the file to `(0,0)` and increments back up to `1000`. Do not use this example as a transactional or corruption-resistant persistent counter in production; it is a lesson illustrating **separating the roles of locking and force**.

## 7. Specialized NVM mapping with `READ_WRITE_SYNC`

When a **non-volatile RAM** device/file backing, OS, and filesystem support synchronous mode, the JDK provides:

```java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import jdk.nio.mapmode.ExtendedMapMode;

class SyncNvmExample {
    static void writePersistentNvm(Path daxFile) throws IOException {
        try (FileChannel channel = FileChannel.open(daxFile,
                StandardOpenOption.READ, StandardOpenOption.WRITE)) {
            MappedByteBuffer map = channel.map(
                    ExtendedMapMode.READ_WRITE_SYNC, 0, 4096);
            map.putInt(0, 42);
            map.force(0, Integer.BYTES);
        }
    }
}
```

**Syntax check command on Java 17+:**

```bash
javac --release 17 --add-modules jdk.nio.mapmode SyncNvmExample.java
```

The syntax **compiled cleanly**. This example is a **helper class without `main`**, not a standalone runnable program. When writing a classpath application needing module `jdk.nio.mapmode`, you may need `--add-modules jdk.nio.mapmode` at run time; for modular applications, put `requires jdk.nio.mapmode;` in `module-info.java`.

**Real execution requirements:** `daxFile` must be an NVM file/region of sufficient size on an OS/filesystem/JDK supporting sync mapping. **Do not run this verbatim on a regular file and treat it as an NVM benchmark.** Some environments reject the mode with an exception; do not silently swap to `READ_WRITE` while claiming `READ_WRITE_SYNC` guarantees.

`READ_WRITE_SYNC` optimizes the NVM flush path via cache-line writeback when supported by the implementation. It **does not change** the fact that `putInt` is just a data write and does not create a two- or multi-field transaction. Clearly separate choosing a **storage mapping mode** from choosing a **data-update algorithm**.

## 8. Does one `force` or two `force`s create a transaction?

Consider a record with data `A` and `B`:

```text
Initial state:  A=100, B=-100
Planned update: A=200, B=-200

write(A=200)
write(B=-200)
force()
```

If a crash happens midway, there is no all-or-nothing transaction guarantee. Consider trying:

```text
write(A=200)
force(A)
write(B=-200)
force(B)
```

This adds **two persistence-request steps** and can help construct an ordered write protocol when environment/hardware provide suitable guarantees, yet **on its own it still does not create atomicity for the field pair**. A crash between steps can leave `(200,-100)`. Never confuse **"partial durable writes"** with **"an atomic full-transaction commit."**

### A recovery protocol is required

Common techniques in systems needing *crash consistency* include:

- **Write-ahead log (WAL):** records sufficient info to redo/undo plus a commit confirmation mechanism; recovery distinguishes completed transactions from partial ones.
- **Copy-on-write / two copies (double buffering):** writes a new version into an unpublished slot, ensures it is durable in proper order, and then updates the pointer to the valid version. That publication step must also guard against torn writes.
- **Version + length + checksum/CRC:** helps detect inconsistent or corrupted records during recovery; **checksums only detect errors**—they do not auto-repair and do not make writes atomic.
- **Commit markers and recovery validation:** only accepts records with valid markers/metadata, though atomic write size, flush ordering, failure domains, and device testing must be designed carefully.

**There is no single fixed recipe valid for every NVM/filesystem.** Guarantees such as *atomic write size*, *cache-line persistence ordering*, *power-failure atomicity*, and *write barriers* must come from documentation of the active OS, CPU, filesystem, NVM, and API/engine. Simply adding a `committed=true` field and calling `force` **is not enough to prove** the protocol recovers cleanly after power loss.

### Atomicity and durability are two independent axes

A transaction can be:

1. **Atomic yet not durable:** threads never observe intermediate states, yet data has not been flushed when the device fails.
2. **Flushed yet not atomic:** some fields of the transaction were durably written while others had not yet been written.
3. **Synchronized yet not cross-process:** threads in the same JVM coordinate cleanly, yet another process can still corrupt the file without a shared protocol.
4. **Durable with a recovery protocol:** only when design, environment, and testing prove all properties should an update be called crash-safe.

## 9. `MappedByteBuffer.force` and `FileChannel.force` are not quite the same

Java NIO has both:

```java
map.force();
map.force(0, 8);
channel.force(true);
```

Yet they operate on **different targets and scopes**:

| API | Purpose | Points to remember |
| --- | --- | --- |
| `MappedByteBuffer.force()` | Flush mapping changes | Use to request persistence for bytes modified via the mapped buffer |
| `MappedByteBuffer.force(index,length)` | Flush a sub-region of the mapping | Starts at mapping/buffer index, not "update count"; may flush extra bytes |
| `FileChannel.force(false)` | Request persisting content modified via channel | Not guaranteed to cover changes made **through the mapped buffer** |
| `FileChannel.force(true)` | Request persisting content/metadata per channel contract | Does not replace `map.force` for mapped writes; metadata impact is OS-dependent |

`FileChannel` documentation only guarantees `channel.force(...)` for changes made via the specified channel/file-stream methods; it **may or may not** flush changes written via a mapped buffer. Therefore, when editing with `map.putInt(...)`, use **`map.force(...)`** for the mapped region per its contract.

Also do not confuse `map.load()` or `map.isLoaded()` with durability. Those two methods concern whether the region may be paged/resident in **physical RAM**, not confirmation that bytes are durable on storage.

## 10. Cross-process visibility is not the Java Memory Model guarantee

A commonly misunderstood scenario:

- Process A uses `synchronized`, edits a mapped file, and calls `force`.
- Process B holds a mapping of the same file and reads values.

You must not claim "because A called `force`, B is **forced** to immediately see an intact record." The Java Memory Model governs happens-before among **Java threads**, not synchronization contracts between **two independent JVMs**.

`FileChannel` and `MappedByteBuffer` documentation note that visibility of mapping changes across processes/other software can be **OS- and filesystem-dependent**, especially on network filesystems. A process reading flushed bytes also has no guarantee of seeing a **multi-field consistent** transaction if it reads while another process is modifying them.

**An inter-process protocol must be defined**, covering:

1. Who may write, who may read, and which regions are shared?
2. What OS-supported cross-process locking/publication/synchronization mechanisms exist?
3. When does the writer perform its persistence flush, and when may the reader trust a new version?
4. If the writer crashes midway, how do readers/recovery check validity?
5. If power fails or mmap becomes invalid due to file truncation, how are errors handled?

That last point matters because `MappedByteBuffer` can become inaccessible if a file is unexpectedly truncated/resized. Never use `force` to cure races with file-size changes.

## 11. How to properly test all three properties

All three cannot be tested with a single "run and print PASS" command. **Three distinct test groups** are required:

| Goal | Test approach | Do not infer |
| --- | --- | --- |
| **Thread synchronization** | Multiple writers/readers in the same JVM; check races, counters, invariants; run under heavy contention | One passing run does not prove every path is race-free |
| **Regular persistence** | Write mapping, call `force`, shut down process normally, reopen from another process, read back | Does not verify power loss mid-update |
| **Crash atomicity/recovery** | Inject failures across write/flush/commit milestones; restart and run recovery; verify valid record per protocol | `force` returning does not prove multi-field transactions are atomic |

### Crash tests must have verifiable states

With two data copies and checksums, halt the test process at specific algorithm points (before/after writing data, before/after flush, before/after publishing commit). At each point, simulate the appropriate failure, run recovery, and verify the system chooses **either the valid old copy or valid new copy** rather than returning a hybrid pair of fields.

However, **`kill -9` or `Process.destroyForcibly()` is not equivalent to physical power loss**: the OS stays alive and can flush dirty pages after the process is killed. To verify real power-failure guarantees, appropriate fault injection methods and hardware/storage layers are required.

### Aim concurrency tests at the right target

- Have multiple threads read/write over sustained periods, not just two sequential calls.
- Readers and writers must share the same locking protocol when testing **lock-based** consistency.
- Verify zero lost updates, valid `(A,B)` invariants, completion deadlines, no deadlocks, and no races.
- Across multiple processes, test **file locks / separate coordination** specifically, not just intra-JVM synchronization.
- For storage, test `IOException`/`UncheckedIOException` paths, out-of-space errors, unsupported sync mapping, and file modifications.

Throughput/latency benchmarks belong after data correctness is established. Dropping locks for speed while producing corrupt data makes higher ops/s worthless.

## 12. Common mistakes

| Misconception | Issue | Correct understanding |
| --- | --- | --- |
| "`force` creates a transaction" | Flushing does not combine writes into all-or-nothing | Requires commit/recovery protocol |
| "A single `putLong` is definitely atomic on any NVM" | Java NIO makes no such crash-atomic storage write promise | Check API, alignment, hardware/failure domain |
| "`synchronized` ensures data survives power loss" | Locks coordinate threads, they do not flush | Combine with separate persistence |
| "`volatile` equals a persistent write barrier" | Java visibility differs from storage durability | Use proper storage flush/API |
| "`FileLock` suffices for threads inside one JVM" | File locks are JVM/OS-level, not for intra-JVM threads | Use `synchronized`/`Lock` |
| "`FileLock` forces every process to obey on every OS" | Some systems only provide advisory locks | Design cooperative protocols and test OS |
| "`READ_WRITE_SYNC` runs on every SSD/NVMe drive" | Mode requires a supporting NVM mapping environment | Check DAX, filesystem, JVM, and exceptions |
| "Mapped file reads back after process exit means crash-safe" | That is normal shutdown, not a crash | Test recovery/fault injection |
| "`channel.force(true)` definitely flushes all `map.put`s" | Channel contract makes no such guarantee | Use `map.force` for mapped writes |
| "`isLoaded() == true` means persisted" | Only indicates RAM residency | Do not use as a durability check |
| "Using `duplicate()` isolates threads per byte" | Duplicates share contents | Use proper locking/atomic mechanisms |
| "Storing a checksum alone gives a transaction" | Checksums detect bad states, they do not auto-recover | Redundancy + recovery + commit protocol |
| "After `force`, all other processes immediately see a complete record" | Cross-process visibility and atomicity have separate limits | Synchronize and validate versions/invariants |

## 13. Self-check

**Question 1.** Two threads run `counter = map.getInt(0) + 1` then `map.putInt(0,counter)` without locking, followed by `force`. Are lost updates prevented?

**Answer:** No. `force` can durably save a **value affected by a lost update**. Proper synchronization or atomic read–modify–write is required.

**Question 2.** You write two fields `A` and `B` and call `force(0, 8)`. If a crash strikes while writing both fields, is only the old or new version guaranteed?

**Answer:** No. No all-or-nothing transaction is automatically created by two `putInt` calls and `force`.

**Question 3.** When do you use `FileLock` instead of `synchronized`?

**Answer:** `FileLock` helps **processes coordinate** per OS/filesystem policy. For threads inside the same JVM, Java locks are needed. If both kinds of contention exist, both may be needed.

**Question 4.** Why can a program using `READ_WRITE_SYNC` fail on a regular filesystem?

**Answer:** It is a specialized map mode for non-volatile RAM depending on OS, filesystem, driver, and hardware. Not every environment provides sync mapping.

**Question 5.** Why does "reopening the file in a new JVM and seeing `1000`" not prove the transaction is crash-safe?

**Answer:** The writer exited normally after calling `force`. No failure occurred between writes and no recovery protocol was tested.

**Question 6.** Does `MappedByteBuffer.load()` guarantee data has been written durably?

**Answer:** No. It relates to loading mapped data into physical memory, not requesting persistence to storage.

**Key takeaway:** In NVM mapping, **durability**, **atomicity**, and **thread/process synchronization** are three **distinct** requirements. `force` requests durable writes of mapped data per API conditions; locks/VarHandles manage coordination or visibility under their own contracts; while multi-field atomicity and crash recovery require a **dedicated transaction/recovery design**. Only conclude a data-writing system is safe after verifying all three aspects on the real target platform and hardware.

### Official documentation

- [JEP 352 — Non-Volatile Mapped Byte Buffers, Java 14](https://openjdk.org/jeps/352)
- [Java SE 21 — `MappedByteBuffer`, `force`, and mapping](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/MappedByteBuffer.html)
- [Java SE 25 — `ExtendedMapMode.READ_WRITE_SYNC`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html)
- [Java SE 21 — `FileChannel`, `force`, and `map`](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/FileChannel.html)
- [Java SE 21 — `FileLock` and cross-process limits](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/FileLock.html)
- [Java SE 21 — `Buffer`, Thread Safety section](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/Buffer.html)
- [Java Language Specification, Chapter 17 — Threads and Locks](https://docs.oracle.com/javase/specs/jls/se21/html/jls-17.html)