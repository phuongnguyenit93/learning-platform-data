# READ_ONLY_SYNC and READ_WRITE_SYNC for NVM Memory Mapping in Java

## 1. Objective: two special mapping modes for non-volatile memory

Java NIO supports **memory-mapped files**: instead of repeatedly calling `read()`/`write()` on a file, a program creates a `MappedByteBuffer` and reads or modifies bytes at positions within the buffer. Data is mapped to a file region through the operating system.

Since **JDK 14**, JEP 352 adds two mapping modes specifically for files backed by **non-volatile memory (NVM, persistent memory)**:

- **`ExtendedMapMode.READ_ONLY_SYNC`:** **read-only** mapping of an NVM-backed file.
- **`ExtendedMapMode.READ_WRITE_SYNC`:** **read/write** mapping of an NVM-backed file; calling `force()` on a buffer created with this mode uses a **cache-line writeback** mechanism instead of the regular file-device flush path, if supported by the implementation and platform.

The word `SYNC` in the name refers to the **synchronous mapping mode for NVM**; it does **not** mean every `get()` or `put()` call automatically syncs all data, nor does it turn multi-field updates into an atomic transaction.

These are **JDK-specific** modes in module `jdk.nio.mapmode`, **not** standard constants belonging to `FileChannel.MapMode`. The APIs remain present in **JDK 17, JDK 25, and JDK 26** documentation; this lesson presents only currently supported behavior, without relying on preview builds or removed legacy methods.

One critical rule throughout this lesson: **having the API in the JDK does not mean the hardware, operating system, and filesystem support NVM mapping**. You must probe actual capability and handle errors.

## 2. Exact syntax and where they are declared

The constants are defined at:

~~~java
import jdk.nio.mapmode.ExtendedMapMode;
~~~

Both have type `FileChannel.MapMode`:

~~~java
FileChannel.MapMode readMode = ExtendedMapMode.READ_ONLY_SYNC;
FileChannel.MapMode writeMode = ExtendedMapMode.READ_WRITE_SYNC;
~~~

The snippet above is **illustrative code placed inside a method/class**, not a standalone program with `main`.

They are used with the familiar method:

~~~java
MappedByteBuffer buffer = channel.map(mode, position, size);
~~~

Where `channel` is a `java.nio.channels.FileChannel`, `position` is a non-negative file offset, and `size` is the number of bytes to map. For the overload returning `MappedByteBuffer`, the size of a single mapped region **cannot exceed `Integer.MAX_VALUE`**; if you need to work with larger files, split into multiple mapped regions or use a suitable modern API on your target JDK version.

### Comparing with the three standard MapModes

| Mode | Declared in | Read | Write via mapping | Purpose |
| --- | --- | --- | --- | --- |
| `FileChannel.MapMode.READ_ONLY` | `java.base` | Yes | No | Standard read-only file mapping |
| `FileChannel.MapMode.READ_WRITE` | `java.base` | Yes | Yes | Standard read/write file mapping |
| `FileChannel.MapMode.PRIVATE` | `java.base` | Yes | Yes, private copy-on-write | Changes are not propagated to the backing file per contract |
| `ExtendedMapMode.READ_ONLY_SYNC` | `jdk.nio.mapmode` | Yes | No | Read-only mapping on file-backed NVM |
| `ExtendedMapMode.READ_WRITE_SYNC` | `jdk.nio.mapmode` | Yes | Yes | Read/write mapping on file-backed NVM, optimized `force` |

**Do not mistakenly write** `FileChannel.MapMode.READ_WRITE_SYNC` or `FileChannel.MapMode.READ_ONLY_SYNC` — those two names **do not** exist in the standard `FileChannel.MapMode` class. You must use `jdk.nio.mapmode.ExtendedMapMode`.

Furthermore, these are not `StandardOpenOption.SYNC` or `DSYNC`. Those two options are **channel open modes when performing file updates**; they do not replace the two NVM mapping constants and do not turn an SSD into DAX-capable NVM.

## 3. READ_ONLY_SYNC: reading an NVM file without allowing buffer writes

Concept in an environment **verified to support NVM mapping**:

~~~java
try (FileChannel channel = FileChannel.open(
        path, StandardOpenOption.READ)) {
    MappedByteBuffer mapped =
            channel.map(ExtendedMapMode.READ_ONLY_SYNC, 0, fileSize);
    byte value = mapped.get(0);
    System.out.println(value);
}
~~~

This is an **illustrative snippet** with `path` and `fileSize` supplied by the application, requiring imports of `FileChannel`, `MappedByteBuffer`, and `StandardOpenOption`. It is **not guaranteed to run** on regular filesystems or Windows; use it only when the platform genuinely supports sync mapping.

Key points:

1. Mode for **read-only** mapping of an NVM file. The channel must have **READ** permission.
2. The result has read-only semantics. Calling `mapped.put(...)` on a read-only buffer is rejected with `ReadOnlyBufferException`.
3. Since no data is written, calling `mapped.force()` to "save" read bytes makes no sense; `force` on a read-only mapping does not write any changes from the buffer.
4. `READ_ONLY_SYNC` is not a file-locking mechanism. It **does not guarantee** that other processes will not modify the file, does not provide a consistent snapshot, and does not resolve races between readers/writers.
5. If the backing file is unsuitable or the platform lacks support, `FileChannel.map(...)` can fail. Do not infer "because the file can be read with `Files.readAllBytes`, `READ_ONLY_SYNC` will surely work."

If the application only needs to **read a regular file** and has no reason to use file-backed NVM, `FileChannel.MapMode.READ_ONLY` is the more universal choice.

## 4. READ_WRITE_SYNC: writing NVM and flushing via a specialized path

Concept in a suitable DAX/NVM environment:

~~~java
try (FileChannel channel = FileChannel.open(
        path, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
    MappedByteBuffer mapped =
            channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, 4096);

    mapped.putInt(0, 2026);              // Modify mapped bytes
    mapped.force(0, Integer.BYTES);      // Request writeback of modified range
}
~~~

This is an **illustrative snippet**, not a standalone program. The file must exist and have a valid mapped range or be prepared according to `FileChannel.map` rules. `map` may fail if the device/filesystem does not support NVM sync.

Explanation:

- The channel is opened with both **READ** and **WRITE**, because `READ_WRITE_SYNC` is a read/write mapping.
- `mapped.putInt(0, 2026)` modifies bytes in the mapping. If byte-order conventions across programs are needed, explicitly set `mapped.order(ByteOrder.BIG_ENDIAN)` or `LITTLE_ENDIAN` before writing multi-byte data.
- `mapped.force(0, Integer.BYTES)` requests writing back the modified byte region to storage. For `READ_WRITE_SYNC`, the `ExtendedMapMode` API states a **cache-line writeback** mechanism instead of a regular file-device flush.
- `force(index, length)` has existed since Java 13 and takes an offset **within the buffer**, not an absolute file offset. The region starts at `index` and spans `length` bytes; the Javadoc permits implementations to sync additional bytes beyond the range if required by device granularity.
- You can call `mapped.force()` to request flushing the entire mapped region. Both overloads return the buffer itself.

**Do not confuse operations:** `putInt(...)` does **not** mean "durable transaction"; you must design `force` timing around the data contract. `READ_WRITE_SYNC` does not provide a transaction protocol, write-ahead log, checksums, or recovery protocol.

If working only with regular files without NVM/DAX, use `FileChannel.MapMode.READ_WRITE` and `MappedByteBuffer.force()` per the appropriate storage contract. **Do not claim** this fallback preserves the cache-line writeback mechanism or latency characteristics of sync mapping.

## 5. System requirements: NVM is not merely a "fast drive"

**Non-volatile RAM / persistent memory** is memory that retains data across power loss, exposed by the system under an appropriate storage model. With JEP 352, the two sync modes target **mapping files on NVM regions**; on Linux, Java documentation states that when using these modes, the system requires `mmap` with two flags:

~~~text
MAP_SHARED_VALIDATE | MAP_SYNC
~~~

This is a **Linux implementation note** in the Javadoc, not a flag that Java code passes directly to a public `mmap` API.

Conditions to consider:

- The JVM/JDK actually includes module `jdk.nio.mapmode` and supports those modes.
- The operating system and kernel support the corresponding synchronous mapping mechanism.
- The file resides in **NVM storage capable of suitable mapping**, such as a filesystem/DAX configuration supporting `MAP_SYNC` on that OS.
- The file is opened with proper **READ** or **READ+WRITE** permissions and sufficient access rights; size/offset are valid.
- The system actually has a valid **persistence path**; not merely renaming a directory or file to look like NVM.

**SSD/NVMe is not automatically equivalent to the file-backed NVM required by `ExtendedMapMode`.** An SSD can be fast and retain data across power loss per device capabilities, yet a regular file on an SSD does not by default provide directly persistently-addressable memory with DAX as required by sync modes.

Nor can every Linux + JDK 17 setup use this mode: the environment must be supported by the kernel and filesystem. On platforms or filesystems that do not qualify, sync mapping may be rejected.

### Actual errors when support is lacking

The `ExtendedMapMode` Javadoc states that `FileChannel.map` with a mode unsupported by the implementation throws **`UnsupportedOperationException`**. In certain specific situations, such as a Linux file not supporting `MAP_SYNC`, the OS error may be surfaced by Java as an **`IOException`**.

Do not write:

~~~java
// Avoid: silently assuming SYNC mode always works.
MappedByteBuffer buffer =
        channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, size);
~~~

and advertise that the application runs on every machine with Java 17. That is only an example under an assumed environment. Handle errors according to the **application's durability requirements**, rather than catching and ignoring them.

## 6. Compiling/running with the JDK-specific module

Because both constants reside in module `jdk.nio.mapmode`, do not merely import them and assume every environment resolves that module automatically. For Java files on the classpath, specify the module when compiling and running:

~~~bash
javac --release 17 --add-modules jdk.nio.mapmode -encoding UTF-8 SyncMappingProbeDemo.java
java --add-modules jdk.nio.mapmode SyncMappingProbeDemo
~~~

**Both commands were verified on JDK 24 targeting Java 17.** `javac --release 17` selects the target API/syntax; `--add-modules jdk.nio.mapmode` adds the specific JDK module to the module graph. On other JDKs or custom runtimes that excluded this module, build/launch may fail.

For modular projects with `module-info.java`, declare:

~~~java
module my.persistence.app {
    requires jdk.nio.mapmode;
}
~~~

This is **illustrative code in a modular project**, not a standalone runnable file. This is a **JDK-specific** dependency, so you cannot automatically demand that a Java SE-only runtime or a custom `jlink` image omitting the module behave identically.

### Avoid confusing module name with package name

- **Module:** `jdk.nio.mapmode`
- **Package:** `jdk.nio.mapmode`
- **Class:** `jdk.nio.mapmode.ExtendedMapMode`
- **Constants:** `ExtendedMapMode.READ_ONLY_SYNC` and `ExtendedMapMode.READ_WRITE_SYNC`

Having the same name for both module and package is not a mistake; a Java module can export a package with the same name.

## 7. Java 17+ program #1: comparing regular mode and probing SYNC mode

The following program **does not require NVM to run the regular mapping portion**. It attempts both sync modes on a temp file to demonstrate that **results depend on OS/filesystem/JVM**, without forcing success.

Create file **`SyncMappingProbeDemo.java`**:

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.ReadOnlyBufferException;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import jdk.nio.mapmode.ExtendedMapMode;

public class SyncMappingProbeDemo {
    static String tryMode(Path file, FileChannel.MapMode mode, boolean writable) {
        try (FileChannel channel = writable
                ? FileChannel.open(file, StandardOpenOption.READ, StandardOpenOption.WRITE)
                : FileChannel.open(file, StandardOpenOption.READ)) {
            MappedByteBuffer mapped = channel.map(mode, 0, 32);
            return mapped.isReadOnly() ? "mapped-read-only" : "mapped-read-write";
        } catch (UnsupportedOperationException e) {
            return "not-supported-by-implementation";
        } catch (IOException e) {
            return "mapping-rejected-by-file-or-os";
        }
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("sync-mode-demo-", ".bin");
        try {
            try (FileChannel channel = FileChannel.open(file,
                    StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                channel.truncate(0);
                MappedByteBuffer ordinary = channel.map(
                        FileChannel.MapMode.READ_WRITE, 0, 32);
                ordinary.order(ByteOrder.BIG_ENDIAN);
                ordinary.putInt(0, 2026);
                ordinary.force(0, Integer.BYTES);
            }

            try (FileChannel readOnly = FileChannel.open(
                    file, StandardOpenOption.READ)) {
                MappedByteBuffer ordinaryRead = readOnly.map(
                        FileChannel.MapMode.READ_ONLY, 0, 32);

                System.out.println("ordinaryValue=" + ordinaryRead.getInt(0));
                System.out.println("ordinaryIsReadOnly=" + ordinaryRead.isReadOnly());
                try {
                    ordinaryRead.put(0, (byte) 1);
                    throw new AssertionError("Write unexpectedly succeeded");
                } catch (ReadOnlyBufferException expected) {
                    System.out.println("ordinaryReadOnlyWriteRejected=true");
                }
            }

            System.out.println("readOnlySync=" +
                    tryMode(file, ExtendedMapMode.READ_ONLY_SYNC, false));
            System.out.println("readWriteSync=" +
                    tryMode(file, ExtendedMapMode.READ_WRITE_SYNC, true));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Compile and run commands:

~~~bash
javac --release 17 --add-modules jdk.nio.mapmode -encoding UTF-8 SyncMappingProbeDemo.java
java --add-modules jdk.nio.mapmode SyncMappingProbeDemo
~~~

**Verified stdout on Windows with OpenJDK 24.0.2:**

~~~text
ordinaryValue=2026
ordinaryIsReadOnly=true
ordinaryReadOnlyWriteRejected=true
readOnlySync=not-supported-by-implementation
readWriteSync=not-supported-by-implementation
~~~

### Correctly interpreting the output lines

1. `ordinaryValue=2026`: regular `READ_WRITE` mapping wrote an integer, called `force(...)`, and read it back via `READ_ONLY`; this is a basic functional check in the test environment.
2. `ordinaryIsReadOnly=true`: `FileChannel.MapMode.READ_ONLY` returns a non-modifiable buffer.
3. `ordinaryReadOnlyWriteRejected=true`: attempting to write to the read-only buffer throws `ReadOnlyBufferException` as expected.
4. The two `...=not-supported-by-implementation` lines: the active Windows/JVM **does not support** the two sync modes on that specific temp file. This is **not** an import/mapping syntax error.
5. On Linux with compatible mechanisms and file-backed NVM, the two sync lines **may** become `mapped-read-only` and `mapped-read-write`. On Linux lacking DAX, it may print `mapping-rejected-by-file-or-os`. Results depend on the environment; there is no universal stdout for those two lines.

**Important test note:** regular temp files **are not NVM/DAX regions**. The demo only proves the API exists and how to handle unsupported scenarios; **it does not verify NVM device performance or power-loss durability**. To test real NVM, supply a file on backing storage verified by the operator.

## 8. Java 17+ program #2: do not silently downgrade persistence when SYNC is unavailable

There are two distinct business requirements:

- **Sync NVM required:** if the system relies on NVM mapping properties for its persistence protocol, lack of support must **refuse to run** or switch to an equivalently designed/verified solution.
- **Regular mapping permitted:** if NVM is only an optional optimization and the application **already has an appropriate durability contract** for regular files, `FileChannel.MapMode.READ_WRITE` with `force` may be used. Do not call it "sync NVM" once fallen back.

The next program demonstrates an **explicit policy**. It only falls back when the implementation throws `UnsupportedOperationException`; **it does not swallow all `IOException`s**, because `IOException` can indicate file corruption, I/O failure, or conditions that should not be ignored. This is intentional for safety and debuggability.

Create file **`SyncModePolicyDemo.java`**:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.atomic.AtomicBoolean;
import jdk.nio.mapmode.ExtendedMapMode;

public class SyncModePolicyDemo {
    static final int SIZE = 16;

    static MappedByteBuffer mapForWrite(FileChannel channel,
            boolean mustBeSync, AtomicBoolean downgraded) throws IOException {
        try {
            return channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, SIZE);
        } catch (UnsupportedOperationException e) {
            if (mustBeSync) {
                throw new IllegalStateException(
                        "Synchronous NVM mapping is required", e);
            }
            downgraded.set(true);
            return channel.map(FileChannel.MapMode.READ_WRITE, 0, SIZE);
        }
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("sync-policy-", ".bin");
        try {
            try (FileChannel channel = FileChannel.open(file,
                    StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                channel.truncate(0);
                AtomicBoolean downgrade = new AtomicBoolean();
                String requiredStatus;
                try {
                    mapForWrite(channel, true, new AtomicBoolean());
                    requiredStatus = "supported";
                } catch (IllegalStateException expected) {
                    requiredStatus = "rejected-unsupported-implementation";
                }
                System.out.println("requiredStatus=" + requiredStatus);

                MappedByteBuffer buffer =
                        mapForWrite(channel, false, downgrade);
                buffer.putInt(0, 42);
                buffer.force(0, Integer.BYTES);
                System.out.println("fallbackUsed=" + downgrade.get());
            }

            try (FileChannel channel = FileChannel.open(
                    file, StandardOpenOption.READ)) {
                MappedByteBuffer mapped = channel.map(
                        FileChannel.MapMode.READ_ONLY, 0, SIZE);
                System.out.println("reopenedValue=" + mapped.getInt(0));
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Run:

~~~bash
javac --release 17 --add-modules jdk.nio.mapmode -encoding UTF-8 SyncModePolicyDemo.java
java --add-modules jdk.nio.mapmode SyncModePolicyDemo
~~~

**Verified stdout on Windows JDK 24, where SYNC map throws `UnsupportedOperationException`:**

~~~text
requiredStatus=rejected-unsupported-implementation
fallbackUsed=true
reopenedValue=42
~~~

Why is this test useful?

- With `mustBeSync=true`, it **does not silently switch** to `READ_WRITE`. On an unsupported test machine, the program clearly reports rejection.
- With `mustBeSync=false`, the program **allows policy-controlled downgrade**, using regular mapping and calling `force`.
- `reopenedValue=42` proves bytes are read back via the file in that environment. It **is not a power-pull experiment**, does not prove atomic commit, and does not compare cache-line flush against file-device flush.
- On hardware supporting SYNC, output may be `requiredStatus=supported` and `fallbackUsed=false`. Do not depend on a single outcome across all machines.
- **On Linux without `MAP_SYNC` support, `map` may throw `IOException` instead of `UnsupportedOperationException`.** In this demo `IOException` **propagates outward**, rather than silently falling back. A real application must explicitly decide how to classify recoverable errors, log causes, and configure alternatives instead of catching all I/O errors broadly.

If the business **requires NVM persistence** and no equivalent platform exists, do not use regular mapping while still claiming the data has the same NVM properties. If the application **permits** switching storage technology, specify and test crash recovery and performance on both paths.

## 9. Understanding `force()` properly: durability is not a transaction

In both regular `MappedByteBuffer` and sync NVM, `force()` is a key API, yet **storage durability**, **write ordering**, and **atomicity** must be distinguished:

| Aspect | `MappedByteBuffer.force()` / `force(index,length)` | Do not infer |
| --- | --- | --- |
| Goal | Request that mapped region changes be pushed to backing storage | All prior `put` calls auto-force without calling the method |
| `READ_WRITE_SYNC` | Javadoc states implementations use **cache-line writeback** instead of file device flush | Every device has identical latency/throughput |
| `READ_ONLY_SYNC` | Read-only mapping; no changes to write from the buffer | Forcing read-only will create/modify contents |
| Range scope | `force(index,length)` requests writing back a byte range | Always flushes strictly those bytes without touching other granularity |
| Synchronization | Durability of pushed data per API and storage contract | Multi-field writes are automatically atomic or linearizable to other readers |
| Errors | May encounter I/O errors, e.g. `UncheckedIOException` from `MappedByteBuffer.force` | A successful force ignores all hardware risks or logic bugs |

**Atomicity:** a record with header, length, payload, and checksum can be partially modified before the system crashes. Even when using SYNC mode, you still need a **protocol for write ordering, commit markers, checksums/versions, and recovery** if the application promises a record is always valid after restart. `force` does not provide multi-field transactions on its own.

**Visibility:** whether another thread or process sees new bytes is a separate question of memory visibility, synchronization, and OS mapping behavior. `SYNC` does not replace `synchronized`, `volatile`, locks, atomics, or a properly designed data-sharing protocol.

**File metadata:** mapped regions can depend on file size, metadata, or filesystem structures. If the persistence protocol requires a newly created file or directory entry to survive a crash, merely forcing a few bytes inside a mapping may not cover all durability requirements at the metadata and storage-system layers. You must design for the specific OS and storage.

## 10. Errors and edge cases when calling `FileChannel.map(...)`

| Situation | Behavior or mitigation |
| --- | --- |
| JVM/implementation does not support sync mode | `UnsupportedOperationException` per `ExtendedMapMode` Javadoc |
| Kernel/filesystem does not allow `MAP_SYNC` mapping | May be rejected with an I/O error; inspect specific cause |
| Channel opened only `WRITE` when read is needed | Must open `READ`; missing permission may throw `NonReadableChannelException` |
| `READ_WRITE_SYNC` without `READ + WRITE` on channel | Must open both permissions; missing write permission may throw `NonWritableChannelException` |
| `READ_ONLY_SYNC` followed by `put` after mapping succeeds | `ReadOnlyBufferException` |
| Negative offset/size or size exceeding `MappedByteBuffer` limit | `IllegalArgumentException` per `FileChannel.map` preconditions |
| File truncated or altered while mapping remains live | Mapped region may become inaccessible; exact behavior depends on OS |
| Same mapped region written by multiple threads | Need dedicated synchronization protocol to avoid data races and partial data |
| Calling `force` with invalid index/length | May throw `IndexOutOfBoundsException` |
| Failing to distinguish I/O error sources | Do not swallow exceptions; log/apply fallback only when contract permits |

**Closing `FileChannel` does not automatically unmap the buffer.** With the `map(...)` overload returning `MappedByteBuffer`, the mapping remains valid until the buffer itself is garbage-collected; lifecycle and native resources must be managed. On some OSes, a live mapping can affect truncating, deleting, or replacing the file. Therefore, do not treat temp files/buffer mappings as resources where calling `channel.close()` alone guarantees immediate release from memory.

**Avoid guessing performance:** memory-mapped files carry setup overhead and are not necessarily faster than regular read/write for small files. This holds true even when using NVM and NIO: measure against real workloads before deciding.

## 11. Practical implementation checklist

1. **Read the contract:** does the application need regular files, NVM cache-line writeback, or crash-consistent transactions?
2. **Verify runtime:** `jdk.nio.mapmode` must exist in the JDK/custom runtime; in modular builds, declare `requires jdk.nio.mapmode`.
3. **Verify backing storage:** the file must reside on managed real NVM/DAX, not just a regular SSD/NVMe drive.
4. **Verify OS/FS:** on Linux, confirm `MAP_SYNC` and `MAP_SHARED_VALIDATE` support for that file path per kernel/filesystem specifications.
5. **Open channel with proper permissions:** `READ_ONLY_SYNC` needs read; `READ_WRITE_SYNC` needs both read and write.
6. **Map valid sizes:** non-negative index/size, not exceeding `MappedByteBuffer` limits, deliberately handling undersized files.
7. **Catch support errors accurately:** `UnsupportedOperationException`; distinguish `IOException` from logic errors, permissions, or storage corruption.
8. **Choose fallback per contract:** if SYNC is mandatory, fail clearly; if optional optimization, log the actual mapping mode used and verify alternative durability.
9. **Design durable data:** use versioning/checksums/commit protocols if mid-operation recovery is required; do not mistake `force` for a transaction.
10. **Manage concurrency:** establish who writes, who reads, when to flush, and use appropriate Java memory synchronization tools.
11. **Manage lifecycle:** remember mapped buffers can outlive channel closing; avoid deleting/truncating files still used by another mapping.
12. **Test in the proper environment:** distinguish smoke tests on regular files from persistence tests on real NVM devices, including restart/crash tests if required.
13. **Track implementation changes:** these two modes are **JDK-specific**, not portable Java SE; check release notes, module availability, and target JVM support.

## 12. Self-check questions

**Question 1.** Which class contains the constants `READ_ONLY_SYNC` and `READ_WRITE_SYNC`?  
**Answer:** `jdk.nio.mapmode.ExtendedMapMode`, module `jdk.nio.mapmode`. Not `FileChannel.MapMode.READ_*_SYNC`.

**Question 2.** Can `READ_ONLY_SYNC` be used to modify bytes in the mapped buffer?  
**Answer:** No. It is a read-only mode; writing to the buffer is rejected.

**Question 3.** What benefit of `READ_WRITE_SYNC` for `force` is explicitly stated in the Javadoc?  
**Answer:** Using cache-line writeback for file-backed NVM instead of the regular file-device flush path, when sync mapping succeeds.

**Question 4.** With JDK 17 and an NVMe SSD, is `READ_WRITE_SYNC` guaranteed to map successfully?  
**Answer:** No. Compatible OS/filesystem and NVM/DAX support are required; a regular NVMe SSD does not equate to file-backed NVM.

**Question 5.** On Linux, which two `mmap` flags does the implementation note mention?  
**Answer:** `MAP_SYNC` and `MAP_SHARED_VALIDATE`.

**Question 6.** When the platform does not support the map mode, which exception is documented in `ExtendedMapMode` Javadoc?  
**Answer:** `UnsupportedOperationException`. Depending on OS/filesystem errors, `IOException` may also occur.

**Question 7.** Should you always fall back from SYNC to `READ_WRITE` when encountering an error?  
**Answer:** No. Only when application policy permits and the different durability behavior is accepted/verified; never silently downgrade.

**Question 8.** Does `mapped.putInt(0, value)` automatically guarantee the data is durable and atomic?  
**Answer:** No. Use `force` as required, and multi-field updates require dedicated transaction/recovery protocols.

**Question 9.** Does `MappedByteBuffer.force(4, 8)` take an offset from the start of the file or the start of the buffer?  
**Answer:** Offset is relative to the **buffer**; an 8-byte region starting at index 4.

**Question 10.** Does closing `FileChannel` make the mapping disappear immediately?  
**Answer:** No. The mapping persists until the buffer is garbage-collected under the contract of the overload returning `MappedByteBuffer`.

**Question 11.** Is `StandardOpenOption.SYNC` a `FileChannel.MapMode` value?  
**Answer:** No. It is a file/channel open option, distinct from sync map modes.

**Question 12.** Running the demo on Windows and seeing both modes report `not-supported-by-implementation`—does that prove the API is deprecated?  
**Answer:** No. The API remains present in modern JDKs; the output simply indicates the current implementation/platform/file does not support that NVM mapping.

## Official documentation

- **Oracle Java SE 26 — `ExtendedMapMode`:** both constants still apply; describes read-only, read-write, and cache-line writeback; unsupported mapping; Linux flags. https://docs.oracle.com/en/java/javase/26/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html
- **Oracle Java SE 17 — `ExtendedMapMode`:** stable API since Java 14; same semantics for Java 17+. https://docs.oracle.com/en/java/javase/17/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html
- **Oracle Java SE 26 — `jdk.nio.mapmode` module:** module for JDK-specific file mapping modes. https://docs.oracle.com/en/java/javase/26/docs/api/jdk.nio.mapmode/module-summary.html
- **Oracle Java SE 17 — `FileChannel.map(...)`:** read/write permissions, size limits, UnsupportedOperationException, mapping lifetime, standard MapModes. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/FileChannel.html
- **Oracle Java SE 17 — `MappedByteBuffer.force()` / `force(index,length)`:** writing mapping changes, force scope, I/O errors, and local storage conditions. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/MappedByteBuffer.html
- **OpenJDK JEP 352 — Non-Volatile Mapped Byte Buffers:** history of adding the two map modes in JDK 14 and purpose of leveraging persistent memory. https://openjdk.org/jeps/352
- **Oracle Java SE 17 — `StandardOpenOption`:** distinguishing `SYNC` and `DSYNC` for file operations from NVM mapping modes. https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardOpenOption.html
- **Linux manual — `mmap(2)`:** kernel/user-space documentation for `MAP_SHARED_VALIDATE` and `MAP_SYNC`, helpful for understanding DAX requirements on Linux. https://man7.org/linux/man-pages/man2/mmap.2.html