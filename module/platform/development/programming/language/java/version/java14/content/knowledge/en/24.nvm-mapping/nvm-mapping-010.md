# Verifying Durability of NVM Mapping Under the Target Environment's Fault Model

## 1. The problem: "written to memory" does not mean "survives every failure"

When using **NVM / persistent memory** (*non-volatile memory*, memory retaining data under certain power-loss conditions), a Java program can access data mapped into its address space via `FileChannel.map(...)` and `MappedByteBuffer`. Since **Java 14**, **JEP 352 — Non-Volatile Mapped Byte Buffers** added JDK-specific mapping modes to support **files residing on NVM platforms capable of persistent mapping**.

The critical question is not merely "did `force()` return successfully?" but rather:

> After the exact **failure types** the product promises to tolerate, on real **hardware + OS + filesystem + JDK + storage**, what data must survive? What data may be lost? What data must never appear in a half-written state?

**Lesson objective:** design and execute **durability** verification grounded in the **target environment's** *fault model*, rather than extrapolating from a single run in the same JVM or from an API name.

Example hypothetical contract:

- Once the system reports **"commit succeeded,"** the corresponding record must remain valid after any failure within the supported model.
- If a failure occurs **before commit**, recovery may see either the old or new version **if policy permits**, yet must never accept a corrupted record.
- **Atomicity / crash consistency** must be designed separately; `MappedByteBuffer.force()` alone does not create multi-field transactions.
- Failures **outside the model** (permanent device destruction, malicious software bugs, correlated multi-disk loss, broken firmware) must be addressed by backups/replication or other contracts rather than assumed guaranteed by JEP 352.

**Special Note — currently valid knowledge only:** `jdk.nio.mapmode.ExtendedMapMode.READ_WRITE_SYNC` and `READ_ONLY_SYNC` were released in Java 14 and **remain present in JDK 17, 25, and modern JDK documentation**. This is a **JDK-specific API in module `jdk.nio.mapmode`**, not a Java SE mapping mode guaranteed to run on every OS/filesystem. This lesson uses Java 17+ and current APIs, without relying on obsolete preview/incubator features.

## 2. Model faults **before** writing tests

A "restart test" can prove very little: the machine stays powered, the kernel stays running, and filesystem caches still hold data. Different scenarios must be separated:

| Fault / event | Hardware state | Data risk | Appropriate test |
| --- | --- | --- | --- |
| **Graceful stop** | JVM, OS, and power remain intact | Proves nothing about crashes | Stop program, reopen in a new process |
| **Process kill / crash** | Kernel, page cache, devices still running | Application-level partial writes | Kill **test process** at failpoints then start a new process |
| **JVM crash** | OS continues running | Incomplete callbacks/flushes | Inject failures before/after each commit step |
| **OS crash / kernel panic** | OS halts abruptly | Data in caches/metadata may be unstable | Controlled lab VM or test host, recover across fresh boot |
| **Full-machine power loss** | Caches/controllers/devices lose power per design | Loss of writes outside persistence domain; torn writes | Test hardware with **approved** power-cut mechanism, reboot, and verify |
| **Storage reset / controller fault** | Part of write path may fail | False success reports, I/O errors, stale/torn blocks | Controlled storage fault injection |
| **Corruption / torn write** | Power may remain on | Header, payload, checksum, or marker mismatch | Intentionally corrupt bytes in a **test file**, verify recovery |
| **Two concurrent writers** | Crash not even needed | Overwrites/interleaving causing data races | Concurrent write tests and single-writer/locking policy |
| **Filesystem/directory metadata loss** | File data may exist | New file/rename lacks stable path | Test create/rename/metadata sync across crashes |
| **Permanent device/media loss** | A device is unreadable | Cannot recover via force alone | Backup/replication/restore drills |

**Avoid claiming "power-loss safe" after testing only `kill -9`.** Killing a process **does not clear the Linux page cache or simulate hardware capacitors/ADR/eADR**. Likewise, writing a file to a regular SSD and restarting is not a verification specific to DAX persistent memory.

### 2.1. Identify the **persistence domain**

A CPU write may traverse:

```text
Java put(...) into MappedByteBuffer
             |
             v
CPU stores / cache lines
             |
             v
Memory controller / pending write queues
             |
             v
NVM media or storage device
             |
             v
After failure: boot + read + validate
```

The **persistence domain** is the boundary of data **preserved** by hardware across the defined power-loss type. For example:

- **ADR** (*Asynchronous DRAM Refresh* in PMem hardware terminology): some systems preserve data that has reached the memory controller's queues, **without by default preserving CPU caches**.
- **eADR** (*extended ADR*): on supporting platforms, the preserved domain also includes CPU caches.
- **Regular storage** has its own controller caches, volatile RAM, or battery-backed protection; behavior depends on flush commands, firmware, device, and configuration.

Never claim "all NVM needs exactly one flush command" or "using eADR makes transactions atomic." **Durability of a byte range and atomicity of multiple operations are two distinct properties.** In practice you need CPU/BIOS/NVDIMM, kernel, filesystem documentation, and power-protection boundaries of the **specific deployment platform**.

### 2.2. Establish the **acknowledgement point**

A solid contract must answer:

**When may the application return "commit succeeded"?**

Example two-record protocol in this lesson:

```text
1. Write "invalid" to the staging slot, force marker.
2. Write header/payload/checksum, force body.
3. Write commit marker, force marker.
4. Only after step 3 completes, send ACK.
```

Under a model where **local storage properly upholds `force` guarantees** and hardware/OS assumptions are verified, step 4 is what the application treats as committed. If the process or power dies **before** ACK, the operation was not acknowledged; recovery must pick a valid copy obeying the agreed old/new rules. If death occurs **after** ACK, the ACKed copy must survive under the supported fault model.

Distinguish carefully:

- **Persistence ordering:** data from phases was forced in proper sequence.
- **Atomic commit:** recovery never accepts a half-written record.
- **Durable ACK:** once acknowledged, the record survives.
- **Idempotency:** retrying a request after timeout does not apply it twice.
- **Replication:** data surviving on one machine does not mean the cluster achieved durability.

Not all of these properties can be inferred from `force()` alone.

## 3. Current NVM mapping API: `ExtendedMapMode`

### 3.1. Modes to distinguish

Java SE provides `FileChannel.MapMode.READ_ONLY`, `READ_WRITE`, and `PRIVATE`. JEP 352 adds in module **`jdk.nio.mapmode`**:

```java
import jdk.nio.mapmode.ExtendedMapMode;

FileChannel.MapMode mode = ExtendedMapMode.READ_WRITE_SYNC;
```

| Mapping mode | Meaning | Conditions |
| --- | --- | --- |
| `FileChannel.MapMode.READ_ONLY` | Read regular mapping | Cannot write |
| `FileChannel.MapMode.READ_WRITE` | Read/write regular file mapping | `force()` uses flush path appropriate for OS/storage |
| `FileChannel.MapMode.PRIVATE` | Copy-on-write; changes not written back to source file per mode contract | Do not use for durable shared data |
| `ExtendedMapMode.READ_ONLY_SYNC` | Read-only mapping for NVM files | Platform must support synchronous NVM mapping |
| `ExtendedMapMode.READ_WRITE_SYNC` | Read/write mapping for NVM files | On supporting implementations, `force()` uses cache-line writeback |

On Linux, `ExtendedMapMode` Javadoc states the implementation uses `MAP_SHARED_VALIDATE` and `MAP_SYNC` flags when calling `mmap`. Mappings in `READ_WRITE_SYNC` mode implement `force()` via **cache-line writeback** instead of traditional file-device flushing.

This is a **critical mechanistic distinction**, not a promise that Java can enable persistent memory on **every file**, including SSDs, NTFS, or network drives.

### 3.2. Unsupported does not mean "NVM enabled"

The Javadoc states `FileChannel.map(READ_WRITE_SYNC, ...)` may throw `UnsupportedOperationException` if the implementation/platform lacks support. Other `IOException` errors may reflect file, filesystem, or access-permission issues.

**Proper behavior:** when the product **requires** DAX/NVM semantics, detect missing support and **fail closed**: refuse to start or switch to another **independently designed and tested** persistence mode. Never silently replace `READ_WRITE_SYNC` with `READ_WRITE` while telling users data still carries the same NVM guarantees.

### 3.3. Compiling Java 17 with the JDK module

Because `ExtendedMapMode` belongs to a JDK-specific module, standalone examples use:

```bash
javac --release 17 --add-modules jdk.nio.mapmode -encoding UTF-8 NvmDurabilityLab.java
java --add-modules jdk.nio.mapmode NvmDurabilityLab ...
```

This syntax compiled on JDK 24 in `--release 17` mode. In real modular applications, declare the module dependency properly and bundle `jdk.nio.mapmode` in the runtime image. Do **not** treat it as a portable Java SE API across all JDK implementations.

### 3.4. What does `MappedByteBuffer.force()` mean?

`MappedByteBuffer.force()` or `force(int index, int length)` forces changes of that mapped buffer portion to be written to the storage device holding the file, **with the guarantees stated in the Javadoc for local storage devices**. With `READ_WRITE_SYNC` on supported NVM, the writeback path can use cache-line operations. With regular `READ_WRITE`, the OS/file flush mechanism differs.

In code:

```java
mapped.put(20, (byte) 0x7F);
mapped.force(20, 1);
```

`force(20,1)` requests flushing a range measured **from the mapping's index**, not the absolute file offset. Implementations may flush wider than one byte due to page/cache-line granularity. Even if `force` succeeds, you still **cannot** infer a multi-field record was committed atomically.

**Do not confuse with `load()` or `isLoaded()`:** those two methods relate to whether data is present in physical memory, **not confirmation of durability across power loss**.

### 3.5. `FileChannel.force(true)` and mapping are two separate paths

`FileChannel.force(true)` forces file changes made **through channel methods** and relevant metadata, depending on storage/OS. Oracle Javadoc explicitly notes `FileChannel.force(...)` **does not necessarily** push bytes modified **through a mapped buffer**. To force changes made by `mapped.put(...)`, call **`mapped.force(...)`**.

```java
// After writing through FileChannel:
channel.force(true);

// After writing through MappedByteBuffer:
mapped.force();
```

These snippets only illustrate the principle; `channel` and `mapped` are existing variables. `channel.force(true)` also **does not automatically guarantee** a newly created file's directory entry or renamed name is durable; filesystem metadata has a separate contract examined in section 8.

### 3.6. Java NIO limits to remember

- `MappedByteBuffer` stays alive until unreferenced and collected by GC; closing `FileChannel` **does not immediately unmap** the old mapped region.
- Avoid altering/truncating mapped files from another process; the Javadoc warns mappings may become inaccessible with unspecified exceptions.
- `FileChannel.map(MapMode,long,long)` returning `MappedByteBuffer` limits a single mapping to at most `Integer.MAX_VALUE`. For larger files, split into windows/regions; do not attempt to map a file larger than the limit in one buffer.
- Mapping files on **network storage** or remote filesystems lacks the local-device guarantees in the Javadoc.
- `force()` can throw `UncheckedIOException` if writing buffer to device fails; the program must never return an ACK pretending commit succeeded when flush failed.
- A `READ_ONLY_SYNC` mapping does not become writable; `PRIVATE` mode is not a durable write path to the original file.

## 4. Distinguishing **durability, atomicity, consistency, and recovery**

| Property | Question to answer | Does `force()` provide it alone? |
| --- | --- | --- |
| **Durability** | After ACK and a failure within committed scope, does data remain? | Helps write to storage, still dependent on platform and contract |
| **Atomicity** | If dying mid-way through writing N fields, do we get half a transaction? | **No** |
| **Ordering** | Body fields must be durable before marker; is persistence order established? | Requires organizing multi-phase forces and verifying |
| **Consistency** | Does recovery return only records matching schema/checksum/version? | Must be checked by application |
| **Isolation** | Do two processes writing the same mapping conflict? | Does not provide transactions/locks automatically |
| **Availability** | When storage fails, can the application keep serving? | No, requires failover design |
| **Replication** | Is a replica on another machine durable and synchronized? | No |
| **Discoverability** | Does a file after CREATE/RENAME keep its name after power loss? | Must inspect metadata/directory sync separately |

**Durability does not equal integrity.** Ensuring all bytes were flushed to a persistence domain cannot detect a logically miswritten record or one concurrently overwritten. Tie application invariants to layout versioning, checksums, and recovery procedures.

### 4.1. Torn writes and partial writes

A record may contain `generation`, `length`, `payload`, `checksum`, and `commit marker`. If dying mid-write, some fields may hold new values while others still hold old ones. If code checks only `marker==COMMITTED`, it can falsely trust a torn record (*torn record*).

At minimum you need:

1. **Two slots** or a copy-on-write structure avoiding overwriting the latest committed copy.
2. **Invalidate the target slot** before overwriting contents; force the invalid state.
3. Write body, checksum, and version/generation; force body.
4. Only then write marker and force marker.
5. Recovery verifies magic/version, length, checksum, marker, and generation before returning a value.

This is a **simple learning pattern**, **not a complete transactional NVM engine**. CRC32C can have collisions and is not a cryptographic signature; a 32-bit marker is also **not guaranteed by Java to write atomically across power loss on all devices**. Production designs must evaluate atomic write granularity, cache-line boundaries, persist ordering, fault injection, and prefer proven journal/WAL/transaction engines when contracts are strict.

### 4.2. Do not assume `ByteBuffer.putLong` is atomic

`mapped.putLong(...)` writes eight bytes from the Java API perspective. It **does not automatically promise** eight bytes are durably written atomically on every persistent memory across a power cut. Actual atomicity can depend on alignment, CPU, cache lines, filesystem, firmware, and how the crash occurs.

With multiple writers, mapped-buffer operations must also be **synchronized** per a concurrency protocol. `force()` does not replace locks, transaction isolation, or application memory-ordering discipline.

## 5. Runnable Java 17+ example: two records, two-phase commit, and recovery

The example uses a **128-byte** file split into **two 64-byte slots**, each slot holding:

| Offset in slot | Length | Meaning |
| --- | ---: | --- |
| 0 | 4 | `MAGIC` — format identifier |
| 4 | 8 | `generation` — monotonically increasing version |
| 12 | 4 | UTF-8 payload length |
| 16 | 4 | CRC32C over magic/generation/length/payload |
| 20 | 32 | Payload bytes region |
| 52 | 4 | Reserved |
| 56 | 4 | `COMMIT` marker |
| 60 | 4 | Reserved |

**The test file has only a single writer.** Slot A holds `generation=1, alpha`. Stage slot B with `generation=2, beta`, yet leave marker uncommitted. When recovery sees B uncommitted, it still returns A. Once B commits and marker is forced, recovery selects B. If B is intentionally corrupted, the checksum rejects B and recovery falls back to A.

The goal is demonstrating **verifiable invariants and failpoints**, not claiming coverage of all power-loss scenarios.

**File `NvmDurabilityLab.java` — Java 17+:**

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.zip.CRC32C;
import jdk.nio.mapmode.ExtendedMapMode;

public class NvmDurabilityLab {
    static final int SLOT_SIZE = 64;
    static final int FILE_SIZE = 2 * SLOT_SIZE;
    static final int MAGIC = 0x4E564D31; // NVM1
    static final int COMMIT = 0x434F4D54; // COMT
    static final int DATA_OFFSET = 20;
    static final int DATA_SIZE = 32;
    static final int MARKER_OFFSET = 56;

    record Record(long generation, String text) {}

    static int checksum(long generation, int size, byte[] content) {
        ByteBuffer data = ByteBuffer.allocate(4 + 8 + 4 + size)
                .order(ByteOrder.BIG_ENDIAN);
        data.putInt(MAGIC).putLong(generation).putInt(size)
                .put(content, 0, size);
        CRC32C crc = new CRC32C();
        crc.update(data.array(), 0, data.position());
        return (int) crc.getValue();
    }

    static Record read(MappedByteBuffer map, int slot, boolean needsCommit) {
        int base = slot * SLOT_SIZE;
        if (needsCommit && map.getInt(base + MARKER_OFFSET) != COMMIT) {
            return null;
        }
        if (map.getInt(base) != MAGIC) {
            return null;
        }
        long generation = map.getLong(base + 4);
        int size = map.getInt(base + 12);
        if (generation <= 0 || size < 0 || size > DATA_SIZE) {
            return null;
        }
        byte[] text = new byte[size];
        for (int i = 0; i < size; i++) {
            text[i] = map.get(base + DATA_OFFSET + i);
        }
        if (map.getInt(base + 16) != checksum(generation, size, text)) {
            return null;
        }
        return new Record(generation, new String(text, StandardCharsets.UTF_8));
    }

    static void stage(MappedByteBuffer map, int slot, long generation, String text) {
        byte[] raw = text.getBytes(StandardCharsets.UTF_8);
        if (raw.length > DATA_SIZE) {
            throw new IllegalArgumentException("payload too long");
        }
        int base = slot * SLOT_SIZE;

        // Invalidate the older slot first and persist that invalidation.
        map.putInt(base + MARKER_OFFSET, 0);
        map.force(base + MARKER_OFFSET, Integer.BYTES);

        // Write body, then persist it before publishing COMMIT.
        map.putInt(base, MAGIC);
        map.putLong(base + 4, generation);
        map.putInt(base + 12, raw.length);
        map.putInt(base + 16, checksum(generation, raw.length, raw));
        for (int i = 0; i < DATA_SIZE; i++) {
            map.put(base + DATA_OFFSET + i, i < raw.length ? raw[i] : (byte) 0);
        }
        map.force(base, DATA_OFFSET + DATA_SIZE);
    }

    static void commit(MappedByteBuffer map, int slot) {
        int index = slot * SLOT_SIZE + MARKER_OFFSET;
        map.putInt(index, COMMIT);
        map.force(index, Integer.BYTES);
    }

    static Record latest(MappedByteBuffer map) {
        Record a = read(map, 0, true);
        Record b = read(map, 1, true);
        if (a == null) return b;
        if (b == null) return a;
        return a.generation() >= b.generation() ? a : b;
    }

    public static void main(String[] args) throws IOException {
        if (args.length < 2 || args.length > 3 ||
                (args.length == 3 && !args[2].equals("sync"))) {
            throw new IllegalArgumentException(
                    "usage: <init|stage|commit|inspect|corrupt> <path> [sync]");
        }
        String action = args[0];
        Path path = Path.of(args[1]);
        boolean sync = args.length == 3;
        FileChannel.MapMode mode = sync
                ? ExtendedMapMode.READ_WRITE_SYNC
                : FileChannel.MapMode.READ_WRITE;

        if (action.equals("init")) {
            try (FileChannel ch = FileChannel.open(path,
                    StandardOpenOption.CREATE_NEW, StandardOpenOption.READ,
                    StandardOpenOption.WRITE)) {
                ch.position(FILE_SIZE - 1);
                ch.write(ByteBuffer.wrap(new byte[] {0}));
                ch.force(true);
                MappedByteBuffer map = ch.map(mode, 0, FILE_SIZE);
                map.order(ByteOrder.BIG_ENDIAN);
                stage(map, 0, 1L, "alpha");
                commit(map, 0);
                System.out.println("initialized=alpha");
            }
            return;
        }

        try (FileChannel ch = FileChannel.open(path, StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {
            if (ch.size() != FILE_SIZE) {
                throw new IOException("unexpected file size");
            }
            MappedByteBuffer map = ch.map(mode, 0, FILE_SIZE);
            map.order(ByteOrder.BIG_ENDIAN);
            switch (action) {
                case "stage" -> {
                    if (read(map, 0, true) == null) {
                        throw new IllegalStateException("baseline invalid");
                    }
                    stage(map, 1, 2L, "beta");
                    System.out.println("staged=beta");
                }
                case "commit" -> {
                    Record staged = read(map, 1, false);
                    if (staged == null || staged.generation() != 2L
                            || !staged.text().equals("beta")) {
                        throw new IllegalStateException("staged record invalid");
                    }
                    commit(map, 1);
                    System.out.println("committed=beta");
                }
                case "inspect" -> {
                    Record valid = latest(map);
                    System.out.println(valid == null
                            ? "latest=NONE"
                            : "latest=" + valid.generation() + ":" + valid.text());
                }
                case "corrupt" -> {
                    int index = SLOT_SIZE + DATA_OFFSET;
                    map.put(index, (byte) '?');
                    map.force(index, 1);
                    System.out.println("corruptedSlot=1");
                }
                default -> throw new IllegalArgumentException("unknown action");
            }
        }
    }
}
```

### 5.1. Compiling and running the demo **without NVM**

On Windows or regular filesystems, use the default `READ_WRITE` (omit the trailing `sync` argument). This tests the **recovery algorithm** and `MappedByteBuffer` APIs, **without proving NVM/power-loss durability**.

```bash
javac --release 17 --add-modules jdk.nio.mapmode -encoding UTF-8 NvmDurabilityLab.java

java --add-modules jdk.nio.mapmode NvmDurabilityLab init nvm-lab.dat
java --add-modules jdk.nio.mapmode NvmDurabilityLab inspect nvm-lab.dat
java --add-modules jdk.nio.mapmode NvmDurabilityLab stage nvm-lab.dat
java --add-modules jdk.nio.mapmode NvmDurabilityLab inspect nvm-lab.dat
java --add-modules jdk.nio.mapmode NvmDurabilityLab commit nvm-lab.dat
java --add-modules jdk.nio.mapmode NvmDurabilityLab inspect nvm-lab.dat
java --add-modules jdk.nio.mapmode NvmDurabilityLab corrupt nvm-lab.dat
java --add-modules jdk.nio.mapmode NvmDurabilityLab inspect nvm-lab.dat
```

**Exact verified stdout** (eight separate `java` invocations, each printing one line):

```text
initialized=alpha
latest=1:alpha
staged=beta
latest=1:alpha
committed=beta
latest=2:beta
corruptedSlot=1
latest=1:alpha
```

Explanation:

1. `init` creates a new **128-byte** file via `CREATE_NEW`, avoiding overwriting existing data files; initializes valid slot A with `gen=1,alpha`.
2. `inspect` is a **new process**, reading the file from storage/mapping. Recovery currently sees `alpha`.
3. `stage` prepares slot B: first invalidates commit marker and forces, then writes body/checksum and forces. Does **not** write the final marker yet.
4. The next `inspect` sees B is uncommitted and still returns `alpha`. This is the desired behavior if failure occurs during staging.
5. `commit` validates B's contents, sets the marker, and calls `force(index,4)`. The subsequent `inspect` picks `gen=2,beta`.
6. `corrupt` deliberately alters one byte in B's payload and forces. Recovery detects the checksum mismatch, rejects B, and falls back to valid slot A (`alpha`).

**Key point:** the entire test had an active OS and power, changing only processes; it proves **nothing** about surviving **OS crash/power cut**. The `corrupt` step is deliberate data corruption, not a full simulation of torn writes, controller caches, or power loss.

**Operational warning:** the program writes real files. Only run against a **new test file** inside a test directory. `init` rejects existing files; to run again, pick a fresh test path and delete old files only after confirming they hold no valuable data. Never run `corrupt` on production files.

### 5.2. Testing NVM mode on a **supported DAX platform**

Only in an environment **verified to have NVM + DAX filesystem + `MAP_SYNC` mapping support**, try adding `sync`:

```bash
java --add-modules jdk.nio.mapmode NvmDurabilityLab init /mnt/pmem-lab/nvm-lab.dat sync
java --add-modules jdk.nio.mapmode NvmDurabilityLab inspect /mnt/pmem-lab/nvm-lab.dat sync
```

**The path is only an example**; `/mnt/pmem-lab` must be configured by operations with real persistent-mapping hardware and filesystem. The command does not create a DAX device or enable `MAP_SYNC` on an arbitrary drive.

If `map(ExtendedMapMode.READ_WRITE_SYNC,...)` throws `UnsupportedOperationException`, `IOException`, or a mapping error, **do not consider durability verification passed**. Clearly record that the environment lacks support or is misconfigured and fix infrastructure before performing fault injection.

### 5.3. Capability verification results

In tests on Windows with OpenJDK/HotSpot 24.0.2:

- Compiling with `javac --release 17 --add-modules jdk.nio.mapmode`: **succeeded**.
- Regular `FileChannel.MapMode.READ_WRITE` mapping: **succeeded**, with the eight recovery commands producing the stdout above.
- Requesting `READ_WRITE_SYNC` on the Windows test file: **`UnsupportedOperationException`** in that environment.

This is evidence of **platform-checked API and mode selection**, **not** an indication that Java 24 dropped JEP 352 support. `READ_WRITE_SYNC` remains in modern Oracle Javadoc; lacking runtime mapping support simply means **the target environment does not satisfy the requirements**.

## 6. Intentional limitations of the demo

This lab uses **CRC32C + commit marker** to demonstrate recovery; do not use it as a full NVM database.

1. **No guaranteed atomic marker write:** storing `int COMMIT` does not automatically guarantee an atomic persistent store on all hardware. Checking checksum, generation, length, and redundant copies improves detection yet does not eliminate every edge case.
2. **CRC32C is not cryptographic:** has collision probability and does not defend against deliberate tampering. For threat models requiring tamper-resistant integrity, use proper authentication mechanisms and key management.
3. **No multi-writer safety checks:** code assumes a **single writer**; two JVMs writing simultaneously can corrupt state. File locking/serialization or an appropriate transactional engine is needed.
4. **No generation overflow handling:** production code needs wrap-around and versioning/migration policies.
5. **No guaranteed atomic rename/metadata:** `init` creates a file, yet `channel.force(true)` does not automatically ensure parent directory entry durability. Prepare file/data paths and metadata prior to power-loss testing.
6. **No hardware persistence-domain guarantee:** `force()` on local devices follows the Java API contract, yet power loss at device/firmware/PSU layers must be verified against real infrastructure.
7. **No external ACK oracle:** when a crash happens near response time, a mechanism is needed to distinguish whether a transaction was ACKed, possibly via independent logging or request IDs/idempotency keys.
8. **No throughput benchmarks:** the eight steps verify state logic rather than measuring write latency/durability rate or `force` overhead.
9. **No equating process restart with OS restart:** the program reopens the file after process exit, where the Linux page cache may remain intact if only a process is killed.
10. **No handling of device failure:** one file with two slots on the same device does not replace backups/replicas.

**If an application genuinely needs ACID transactions, multiple writers, failover, or high-level hardware fault protection, prefer a proven storage engine** (a database with WAL/snapshots/replication matching SLAs), and test it on the target infrastructure. This pattern exists to *learn durable write ordering and build tests*, not as a recommendation to write a new database in every product.

## 7. Fault-injection testing: checkpoint matrix

To verify durability, you must know **between which two operations a fault occurs**. With two slots A/B and `alpha` initially committed:

| Fault injection point | Theoretical state before fault | Acceptable recovery | Unacceptable recovery |
| --- | --- | --- | --- |
| Before starting write to B | A committed | `alpha` | Empty/corrupted while A is intact |
| After B marker = invalid, before forcing marker | A still intact | `alpha` | Returning uncommitted B |
| After forcing invalid marker, before writing B body | B invalid | `alpha` | Returning old B payload |
| Mid-write of B header/payload | B uncommitted | `alpha` | Returning half-old/half-new body as valid |
| After `force(body)`, before commit marker | B has body yet invalid | `alpha` | Returning `beta` as ACKed |
| Mid-write of B marker, before `force(marker)` returns | B may not be fully durable | Valid `alpha` or `beta`, per un-ACKed contract | Accepting corrupted/torn value |
| After `force(marker)` completes, **before ACK** | B requested persisted yet client unaware | `beta` if guarantee met; needs idempotency on retry | Accepting corrupted record |
| **After ACK** sent successfully | B committed per protocol | **Valid `beta`** | Losing `beta` or reverting to `alpha` within promised fault model |
| After B deliberately corrupted | B's CRC invalid | `alpha` from slot A | Returning corrupted B data |

**Note:** the table expresses **desired rules and assumptions**, not a theorem proved across every CPU/OS/filesystem combination. For crashes mid-marker-write, torn markers, reordering, and checksum collisions must be considered. Production designs may need journals, sequence metadata, double checksums, cache-line/alignment-friendly atomic commit fields, or dedicated transactional storage.

### 7.1. Creating failpoints in a test process

Perform this in experimental processes, **never** in user-facing applications. For example:

- Add a test option to **halt deliberately right after each `force` call**.
- On another run, halt **before** the next `force` call.
- Run a new process performing recovery and printing `generation`, `payload`, `checksumValid`.
- Repeat **many times** and across different write regions.

Calling `System.exit(...)` or terminating a process at a failpoint creates only a **process-level crash model**. On Linux, use test-harness-managed process termination; **do not** treat results as equivalent to kernel panics/power cuts.

In the demo, `init`, `stage`, and `commit` are deliberately **separate processes**, showing recovery does not rely on single-process state. For rigorous testing, add checkpoints **between individual stores**, not just at phase boundaries.

### 7.2. Testing kernel/power failures in an **authorized lab**

For contracts promising survival across power loss, a dedicated environment is required:

1. **Snapshot/back up test data and device baselines**; ensure zero impact on live services.
2. Confirm hardware persistence domain (ADR/eADR or equivalent), firmware, OS kernel, drivers, DAX filesystem, mount config, and JDK build.
3. Run workloads producing many generations, each with an ID and checksum.
4. Record an **ACK oracle** over an independent channel with appropriate durability, avoiding using the tested file itself as the sole source of truth.
5. At a controlled failpoint or moment, simulate an **OS crash** or **cut power to the test device** using approved infrastructure; never run destructive actions on production machines.
6. Reboot the **OS/machine**, not just the Java process; run recovery in an independent application.
7. Reconcile ACKed generations and invariants: no torn records, no lost committed ACKs, no invalid sequences, and metadata/file paths remain intact.
8. Collect I/O error logs, filesystem recovery status, hardware unsafe-shutdown counters/warnings, and torn-write patterns.
9. Repeat across multiple fault points, payload sizes, write pressures, and varying loads.
10. Record results per fault-model class; if only process kills were tested, label **"process crash verified,"** never **"power loss verified."**

**Operational safety:** only authorized lab administrators should perform power cuts or kernel fault injection on approved test hardware. Never place kernel-crash or forced-power-off commands in documentation where they might be copied into production.

### 7.3. Expected outcomes must rely on **real ACKs**

A commonly overlooked issue: the client loses network connectivity right as the server commits; the client does not know whether the request succeeded. In tests, do not assume "no ACK received" means the operation definitely did not commit. Specifications must allow **ambiguous result before ACK** and define retry/idempotency rules.

For ACKed operations (server sent success and client/harness confirmed receipt), after a crash within the supported fault model, the corresponding version or a valid newer state must exist. Otherwise, it is a **durability failure**.

Independent ACK recording also has its own fault model; an oracle losing data can mislead conclusions about the device under test. Choose an oracle channel and reconciliation method with appropriate reliability.

## 8. Metadata, file creation, and renames: another failure source

A mapped buffer covers only **the contents of the mapped region**. Files are reached through **filesystem directory entries and metadata**. To say "after a power cut I can still find file X containing data Y," **both layers** must be verified.

### 8.1. Buffer `force` does not mean the filename is durable

`mapped.force()` targets mapping contents. `FileChannel.force(true)` can request file data and metadata through the channel, yet **does not guarantee parent directory entries** on newly created or renamed files. The Linux `fsync(2)` manual notes that ensuring a directory entry reaches disk requires **`fsync` on the directory's file descriptor**.

Standard Java 17 APIs **lack a portable method guaranteeing directory fsync across all OSes**. For products needing crash-safe file creation/renaming, use supported native/platform-specific mechanisms, verify each filesystem, and test with power-loss fault injection.

### 8.2. Atomic rename does not equal durable rename

`Files.move(..., StandardCopyOption.ATOMIC_MOVE)` requests an atomic rename/move **if supported by the filesystem**, yet that does not mean the new name is persisted across a power cut. When creating a temp file, writing, forcing, and renaming, you must still consider **directory fsync** alongside storage and filesystem semantics.

Do not assume a "temp → rename" workflow on overlayfs, network mounts, or cross-filesystem moves survives failures identically to local ext4/xfs.

### 8.3. Preparing files and metadata before measuring persistence

Example `NvmDurabilityLab.init`:

- Creates a new file with `CREATE_NEW`, ensuring existing files are not overwritten.
- Writes the last byte so the file reaches size 128, then calls `channel.force(true)`.
- Maps and writes the committed initial record via `mapped.force`.
- Has no portable parent-directory fsync step in the demo.

Therefore, **do not use `init` as a test guaranteeing a newly created file keeps its name after power loss**. In endurance tests, files and metadata can be prepared **before** the fault-injection phase; you must still verify the OS/filesystem persisted preparation steps per policy.

## 9. Verifying Linux DAX / NVM environments

### 9.1. NVM does not equal SSD, and DAX is not enabled automatically

**NVM** is a property of hardware/storage paths. **DAX** (*Direct Access*) is the filesystem capability of mapping data from memory-like devices directly into user-space, bypassing an extra regular page-cache layer. Linux kernel documentation describes `S_DAX` as the **currently active** DAX state of an inode and `FS_XFLAG_DAX` as the configuration/inherited flag for files.

Do not infer a file is DAX simply because:

- The path sits under `/mnt/pmem`.
- The device name contains `pmem` or `nvdimm`.
- The filesystem was mounted with an option you recall as DAX.
- `MappedByteBuffer` reports `isLoaded()==true`.
- A Java program runs with regular mappings.

On modern Linux, consult kernel documentation for your **filesystem and kernel version**, inspect `S_DAX` via `statx`/appropriate kernel interfaces, and confirm `READ_WRITE_SYNC` mapping actually succeeds.

### 9.2. Infrastructure checklist to attach to test results

| Component | What to record |
| --- | --- |
| CPU/hardware | Model, cache-line behavior, ADR/eADR persistence domain, backup power details |
| NVM/storage | Device type, firmware, DAX namespace/config, health status |
| Kernel/OS | OS/version/kernel, memory-management and DAX drivers |
| Filesystem | ext4/xfs/other, actual `S_DAX`, mount options, journaling/policy |
| JDK | Vendor, full build, `jdk.nio.mapmode` module, GC/JVM options affecting workload |
| Mapping | `READ_WRITE_SYNC` vs. `READ_WRITE`, offset/size, alignment, exception |
| Data layout | Format version, marker, checksum, slot size, generation/epoch |
| Fault model | Process kill, OS crash, power loss, device fault, and fault-injection points |
| Observations | Flush error logs, ACK oracle, recovery outcome, raw file hashes if useful |
| Conditions | Trial count, background load, data sizes, measured failure rate |

Without describing the **injected fault**, a "PASS" result has no clear meaning. Record **"PASS for process kill"** or **"PASS for power cut with config X"** instead of a blanket PASS for all failures.

### 9.3. Network filesystems and virtualization

`MappedByteBuffer.force` Javadoc guarantees local-storage semantics within its specified scope, **promising nothing equivalent for remote filesystems**. With NFS, overlays, distributed filesystems, or virtual disks with write-back caches, guarantees depend on many other layers: client cache, server ACK, storage backend, replication, and hypervisor.

A VM restart **is not by default** equivalent to a **physical power cut**. If the VM/hypervisor still caches writes on the host, the test never hits the device's persistence boundary. State precisely which layer was actually crashed.

## 10. Designing performance benchmarks **without weakening durability**

`READ_WRITE_SYNC` with cache-line writeback aims to reduce overhead compared to traditional file flush paths on supported NVM, yet **there is no fixed speedup percentage**. Before optimizing:

1. Select a clear **durability contract** and fault model.
2. Pass correctness/recovery tests across all listed failpoints.
3. Hold hardware, OS, filesystem, JDK, dataset, layout, and payload sizes constant when comparing.
4. Measure latency of each `force(range)`, throughput, tail latency (p95/p99), CPU, cache flushes/OS faults.
5. Monitor CPU cache-line writeback and storage saturation with appropriate tools.
6. Measure failed-recovery rates after fault injection, not just transactions/s.
7. Increase batching / reduce `force()` calls **only when** still meeting the ACK point and allowable data-loss contract.
8. Never optimize by "removing force and observing data still survives a restart" — that is a methodological flaw.

**A design can be faster yet less durable** if it sends ACKs before appropriate forces. When benchmarking, hold **the guarantee level constant**, otherwise throughput numbers are incomparable.

### 10.1. Batching and group commit

Instead of forcing after every record, a system may group multiple records and persist the whole batch, provided:

- ACKs are sent **only after** the batch is durable per the fault model.
- A crash before batch force can lose the entire **un-ACKed** group.
- Recovery distinguishes confirmed batches from in-flight ones.
- No other callback sends an early ACK merely upon seeing bytes written to virtual memory.
- Memory/latency bounds are enforced and group-commit size is recorded in test reports.

This is a transaction-level technique, **not built into `ExtendedMapMode`**.

## 11. Common errors

### Error 1 — "`MappedByteBuffer.put(...)` succeeded, so data is durable"

Wrong: `put` edits the mapped region; durable persistence must follow `force`/storage contracts and fault models. **Fix:** define force + ACK points and verify across real crashes.

### Error 2 — "Called `force()`, so the 10-field transaction is atomic"

Wrong: `force` does not create transactions. **Fix:** use versioning/markers/checksums and a recovery protocol or proven storage engine.

### Error 3 — "`FileChannel.force(true)` always substitutes for `MappedByteBuffer.force()`"

Wrong: Javadoc does not guarantee channel force flushes all edits made through mappings. **Fix:** force the proper object and modified range.

### Error 4 — "`READ_WRITE_SYNC` works on every OS/file"

Wrong: it is a **JDK-specific mapping** needing platform support. **Fix:** check `UnsupportedOperationException`, DAX, and actual mapping.

### Error 5 — "Testing a process restart tests power loss"

Wrong: OS/device caches remain active. **Fix:** lab power loss / OS crash per authorized scope; classify PASS by fault class.

### Error 6 — "Every SSD is direct-mapped NVM"

Wrong: persistent SSD storage and byte-addressable DAX NVM have different semantics. **Fix:** verify hardware + filesystem + `MAP_SYNC`.

### Error 7 — "`READ_WRITE` and `READ_WRITE_SYNC` have identical persistence guarantees"

Do not assume this. `READ_WRITE_SYNC` on supported NVM has cache-line writeback and a distinct mapping contract. **Fix:** distinguish both modes and never silently downgrade.

### Error 8 — "`isLoaded()==true` proves data reached the device"

Wrong: that is a residency indicator, not persistence. **Fix:** use `force`/fault tests.

### Error 9 — "A single CRC32C protects against all errors and attackers"

Wrong: CRCs have collisions and lack cryptographic authentication. **Fix:** use it to detect accidental corruption in lessons; tamper-resistant threat models need different solutions.

### Error 10 — "ACKed yet data vanished is normal"

Not normal **if** the loss lies within the committed fault model. **Fix:** test post-ACK failures and block releases lacking durable guarantees.

### Error 11 — "No ACK received definitely means uncommitted"

Wrong: commit may have persisted while the response was lost. **Fix:** idempotency/retry protocols and transaction-ID reconciliation.

### Error 12 — "Forced the file, so the renamed filename also persists"

Uncertain. Directory metadata requires separate sync per OS semantics. **Fix:** use crash-safe tested create/rename strategies.

### Error 13 — "Simply using `Files.move(ATOMIC_MOVE)` is durable"

Atomic move does not automatically equal durable rename. **Fix:** distinguish atomic namespace updates from persistence of directory entries.

### Error 14 — "Two writers editing mapped bytes will be serialized by force"

No. Explicit concurrency control is needed; force provides no isolation. **Fix:** single writer, file locks, or transaction protocols.

### Error 15 — "`MappedByteBuffer.force(index,len)` flushes strictly one byte"

Not guaranteed; implementations may flush more due to hardware granularity. **Fix:** rely only on the chosen range's guarantee, not exact byte-level I/O cost.

### Error 16 — "Process recovery reads data back means power-loss safe"

Wrong: if the OS did not crash, buffers and caches survived. **Fix:** test at the right fault layer, stating whether kernel/host/power were affected.

### Error 17 — "Accessing a mapped file while truncating in another process is safe"

Wrong: the mapping may become inaccessible or raise unspecified exceptions. **Fix:** forbid altering backing files while mapped, using locks and lifecycle control.

### Error 18 — "Ignore `force()` errors and ACK anyway"

Wrong: `UncheckedIOException` or I/O failures must transition the operation to error/unknown state and be handled. **Fix:** never return a success ACK before completing the durability phase.

### Error 19 — "Benchmark latency only, without measuring recovery"

A design dropping force can be faster at the cost of durability. **Fix:** verify invariants first, comparing performance only among configurations with equivalent guarantees.

## 12. Pre-release verification checklist

- [ ] Enumerated fault models by class: process crash, OS crash, power loss, device fault, corruption, concurrent writers.
- [ ] Defined ACK point and exactly what "durable" means on the target environment.
- [ ] Verified NVM hardware and ADR/eADR or equivalent persistence domain.
- [ ] Verified filesystem is genuinely in DAX state if using `READ_WRITE_SYNC`.
- [ ] JDK vendor/version supports `jdk.nio.mapmode` and actual map mode tested.
- [ ] No silent fallback from `READ_WRITE_SYNC` to `READ_WRITE` when contract requires NVM.
- [ ] All mapped regions `force`d in proper order before ACK.
- [ ] Old/new record recovery implemented with version, checksum, marker, and corrupted-data handling.
- [ ] Verified crashing mid-body-write and mid-commit-marker-write.
- [ ] Verified crashing **after force and ACK**.
- [ ] Defined behavior when `force` fails; never assuming data is durable.
- [ ] Single-writer policy or appropriate locking/transactions established.
- [ ] Considered file/directory metadata, especially CREATE/RENAME.
- [ ] Tested on **real** OS/filesystem/JDK/firmware, not just VM/process restarts.
- [ ] Have an ACK oracle and result logs proving commits were acknowledged to clients.
- [ ] Have backups/replication when fault models exceed single-device survival.
- [ ] Have an isolated fault-injection environment, permissions, and safety procedures.
- [ ] Report clearly lists fault classes **not yet tested**.
- [ ] Bounded files/logs holding real data with encryption/access control as needed.
- [ ] Benchmarked latency/throughput only after correctness and durability passed.

## 13. Exercises and self-assessment

1. **Fault classification:** is killing a Java process while the OS stays running identical to rack power loss? List differences.
2. **API:** write the import and `ExtendedMapMode.READ_WRITE_SYNC` mode, explaining why module `jdk.nio.mapmode` is needed.
3. **Platform:** on a regular machine `map(READ_WRITE_SYNC,...)` throws `UnsupportedOperationException`; may you switch automatically to `READ_WRITE` while still claiming NVM persistence?
4. **Force:** distinguish `channel.force(true)` and `mapped.force(0,64)` when bytes are modified via a mapped buffer.
5. **Atomicity:** a record has 5 fields and crashes during the third write. Does a trailing `force()` turn them all into a transaction?
6. **Protocol:** why must the "invalid" marker be forced before overwriting an old slot?
7. **Failpoint:** run `init → inspect → stage → inspect`, explaining why `alpha` is still chosen.
8. **Commit:** run `commit → inspect`, explaining why `beta` is now chosen.
9. **Corruption:** run `corrupt → inspect`, explaining how CRC reverts recovery to `alpha`.
10. **Checksum:** is CRC32C a cryptographic signature and does it always catch all corruption?
11. **Directory metadata:** a file was `CREATE_NEW`ed and `mapped.force`d, yet the directory was not synced; what can be lost after a kernel crash?
12. **ACK:** client times out before receiving a response; server already forced commit. Under the contract, can the client be sure the transaction did not commit?
13. **Power failure:** design a lab test run including ADR/eADR, active DAX state, and failpoints.
14. **Virtual machine:** is a VM reboot while the host stays running enough to claim survival of physical power loss?
15. **Read-only mapping:** why is `READ_ONLY_SYNC` not a path for committing data?
16. **Large file:** if a file exceeds `Integer.MAX_VALUE` bytes, can it be mapped into a single `MappedByteBuffer`?
17. **Production:** build a `PASS/FAIL/NOT TESTED` matrix per fault class, including JDK build, filesystem, firmware, and data invariants.

**Answer hints:** (1) OS/device caches survive process-only kills; (2) JDK-specific module API; (3) no, must fail closed or use another tested solution; (4) channel force does not guarantee mapped writes; (5) no; (6) avoids resurrecting an old slot still bearing a commit marker; (7) B is uncommitted; (8) B has valid marker/CRC and higher generation; (9) B checksum mismatches while A remains valid; (10) CRCs have collisions; (11) filename/directory entry may not be durable; (12) no, idempotency is needed; (13) approved environment, comparing old/new and ACKs; (14) no; (15) read-only; (16) must split into mappings/windows; (17) claim only tested fault classes.

## 14. Official and currently valid references

- **OpenJDK JEP 352 — Non-Volatile Mapped Byte Buffers (Java 14):** motivation and NVM mapping mechanism, design reference: https://openjdk.org/jeps/352
- **Oracle Java SE 17 `ExtendedMapMode`:** `READ_ONLY_SYNC`, `READ_WRITE_SYNC`, `MAP_SYNC`, potential `UnsupportedOperationException`: https://docs.oracle.com/en/java/javase/17/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html
- **Oracle Java SE 25 `ExtendedMapMode`:** confirms the JDK-specific API remains in modern JDKs: https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html
- **Oracle Java SE 17 `MappedByteBuffer`:** `force()`/`force(index,length)`, local storage guarantees, and mapping limits: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/MappedByteBuffer.html
- **Oracle Java SE 25 `FileChannel`:** `force(boolean)`, `map(...)`, and relationship to mapped buffers: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/FileChannel.html
- **Oracle JDK 14 Migration Guide:** confirms JEP 352 added file mapping modes for NVM since Java 14: https://docs.oracle.com/en/java/javase/14/migrate/index.html
- **Linux kernel — Direct Access for Files:** `S_DAX` vs. `FS_XFLAG_DAX` and filesystem conditions: https://www.kernel.org/doc/html/latest/filesystems/dax.html
- **Linux `fsync(2)`:** data, metadata, and directory-entry sync requirements: https://man7.org/linux/man-pages/man2/fsync.2.html
- **Linux `msync(2)`:** OS-level synchronization of changes from memory-mapped files: https://man7.org/linux/man-pages/man2/msync.2.html
- **Persistent Memory Glossary, ADR/eADR:** distinguishing persistence domains: https://pmem.io/glossary/

**Key takeaway:** Durability of an NVM-mapped file is not proved by `put`, a single `force`, or merely re-running a program. **Define the faults to tolerate**, design the sequence **body → force → commit marker → force → ACK**, verify **mapping capability and persistence domain** on the target platform, and then **inject the exact failure types and recover with a fresh process/OS** to reconcile against ACKs and invariants. `ExtendedMapMode.READ_WRITE_SYNC` remains a meaningful API from Java 14 onward, yet **does not create atomic transactions, durable filenames, or universal hardware-fault guarantees by mode name alone**.