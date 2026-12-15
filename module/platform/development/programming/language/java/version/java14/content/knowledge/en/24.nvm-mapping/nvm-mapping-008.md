# UnsupportedOperationException When a Provider Does Not Support NVM Mapping

## 1. Lesson objectives

When mapping a file into memory using `FileChannel.map(...)`, Java supports standard modes such as `READ_ONLY`, `READ_WRITE`, and `PRIVATE`. Since Java 14, the JDK also provides **two modes for non-volatile memory mapping (NVM/persistent memory)**:

- `ExtendedMapMode.READ_ONLY_SYNC`
- `ExtendedMapMode.READ_WRITE_SYNC`

However, **having the API does not mean every platform can execute it**. If the `FileChannel` implementation or file-system provider **does not support the requested map mode**, `map(...)` may throw **`UnsupportedOperationException`**. An application running smoothly on Linux with properly configured persistent memory can still fail on Windows, macOS, unsupported filesystems, or a different Java provider.

This lesson explains **specifically when the provider lacks support**:
1. Where does `UnsupportedOperationException` occur, and what exactly does it mean?
2. Distinguish **unsupported map mode** from **I/O errors**, **insufficient read/write permissions**, **invalid arguments**, and **missing JDK modules**.
3. Why `READ_WRITE_SYNC` differs from `READ_WRITE` and must not be silently substituted in systems requiring persistent-memory semantics.
4. Designing **fail-fast** or **intentional fallback** policies.
5. Using Java 17+ to compile/run a realistic program; in environments without NVM support, observing the error, falling back, and verifying data.
6. Writing safe tests, useful logs, and compatible deployment configurations.

**Version note:** `jdk.nio.mapmode.ExtendedMapMode` was added in **Java 14** and remains present in **JDK 25** per current Oracle documentation. This lesson uses only currently applicable APIs, without preview APIs, old pmem libraries, or legacy workarounds.

## 2. What is NVM, and "map" does not mean "automatically durable"

**NVM (*non-volatile memory*)** is memory capable of retaining data across power loss, unlike traditional DRAM. Some **persistent memory** configurations can be exposed by the OS via **file-backed, direct-access mappings**, such as on Linux with filesystems supporting suitable DAX mechanisms.

Involved layers:

~~~text
Java code
   |
   | FileChannel.map(mode, position, size)
   v
FileChannel implementation / FileSystemProvider
   |
   | NIO mapping implementation
   v
Operating system memory mapping (mmap, file mappings...)
   |
   v
File system + device + memory/persistence capabilities
   |
   v
ByteBuffer / MappedByteBuffer manipulated by Java
~~~

**Key point:** Using `MappedByteBuffer` does not automatically prove the file resides on **NVM**; a regular mapping to an SSD/HDD also returns a `MappedByteBuffer`. The `*_SYNC` modes are meaningful only when the platform supports the appropriate mapping and persistence mechanisms.

Even when persistent-memory mapping succeeds, writing multiple related fields **does not automatically create an atomic transaction**. A durable persistence protocol still needs consistency, ordering, record formatting, checksums, recovery, and protection against torn writes on crashes.

### 2.1. Key terminology

| Term | Meaning in this lesson |
| --- | --- |
| **File mapping** | Mapping a file region into a process's address space for buffer access |
| **MappedByteBuffer** | Buffer created by `FileChannel.map` to manipulate mapped contents |
| **MapMode** | Mapping mode governing read-only/read-write/copy-on-write/extended sync |
| **NVM / PMem** | Non-volatile memory; some systems expose it via suitable file mappings |
| **DAX** | Mechanism enabling direct access to file-backed data per device/filesystem capabilities |
| **Provider/implementation** | Java and platform components implementing `FileChannel`/file-system mapping |
| **Fallback** | Using another mode when the preferred mode is unavailable, **only when application requirements allow** |
| **Durability** | Ensuring written data survives failures within defined scope/conditions |

## 3. Map modes to distinguish

### 3.1. Standard modes

`FileChannel.MapMode` provides:

~~~java
FileChannel.MapMode.READ_ONLY
FileChannel.MapMode.READ_WRITE
FileChannel.MapMode.PRIVATE
~~~

| Mode | Interpretation | Impact on file |
| --- | --- | --- |
| `READ_ONLY` | Mapped for reading; cannot write via buffer | Does not modify file through mapped buffer |
| `READ_WRITE` | Mapped for reading/writing | Changes may reflect on the file; use `force()` when pushing changes to storage |
| `PRIVATE` | Private copy-on-write mapping | Buffer changes **are not written back to the file** per contract |

**Do not use `PRIVATE` as a "safe fallback" for `READ_WRITE_SYNC`** if you need durable file writes: a copy-on-write mapping **does not satisfy that requirement**.

### 3.2. JDK-extended NVM modes

Class:

~~~java
import jdk.nio.mapmode.ExtendedMapMode;
~~~

provides:

~~~java
ExtendedMapMode.READ_ONLY_SYNC
ExtendedMapMode.READ_WRITE_SYNC
~~~

Both fields have **type `FileChannel.MapMode`**, so they can be passed directly to:

~~~java
MappedByteBuffer buffer = channel.map(mode, position, size);
~~~

Differences:

- **`READ_ONLY_SYNC`**: read-only mapping for files backed by non-volatile RAM. Does not allow buffer edits and should not use `force()` expecting writes to occur.
- **`READ_WRITE_SYNC`**: read/write mapping for NVM; per Oracle implementation notes, `force()` on buffers created with this mode may use **cache-line writeback** instead of regular mapping file-device flushing.
- **`READ_WRITE`**: standard mode on supporting files/environments; **does not establish that the device is NVM or that the application is using persistent-memory mapping with SYNC mode semantics**.

For Linux, `ExtendedMapMode` implementation notes state `mmap` uses flags **`MAP_SHARED_VALIDATE`** and **`MAP_SYNC`** for the two SYNC modes. This is a **Linux implementation detail**, not a Java API rule requiring every OS to have those flags.

## 4. Why does `UnsupportedOperationException` occur?

Oracle documentation for `ExtendedMapMode` explicitly states its meaning:

> When an implementation does not support a requested SYNC map mode, the `map` method throws `UnsupportedOperationException`.

The cause may be that the JVM/OS does not implement that mode, or the `FileChannel` instance comes from a provider that does not recognize/support the mapping request.

Example:

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE)) {
    MappedByteBuffer mapped =
            channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, 4096);
}
~~~

**This is an illustrative snippet**, requiring corresponding imports and a valid file `path`. In an environment without SYNC mode support, `channel.map(...)` can throw `UnsupportedOperationException` even when:
- The file exists.
- Opening the file for read/write succeeds.
- Mapping the same file with `FileChannel.MapMode.READ_WRITE` still succeeds.

**Therefore, this error does not by default prove the file is corrupted**; it may simply indicate the mapping mode **is not supported by the implementation**.

### 4.1. Identify which step produced the error

~~~text
FileChannel.open(path, READ, WRITE)
     |
     +-- channel open error: IOException / security / unsupported options...
     |
     v
channel.map(READ_WRITE_SYNC, 0, SIZE)
     |
     +-- UnsupportedOperationException
     |      -> implementation does not support requested map mode
     |
     +-- IOException
     |      -> I/O error or OS/filesystem conditions unmet
     |
     +-- NonWritableChannelException / NonReadableChannelException
     |      -> channel not opened with matching permissions
     |
     +-- IllegalArgumentException
     |      -> negative position/size, overflow, or violated preconditions
     |
     v
MappedByteBuffer succeeded
     |
     v
get/put/force...
~~~

Do not write an overly broad `try/catch` and blame every exception from `FileChannel.open`, `map`, or `force` on "the machine has no NVM."

### 4.2. Role of the file-system provider

`FileChannel.open(path, ...)` uses the provider associated with `Path`. Providers can:
- Not support **creating a FileChannel** with the requested open options.
- Support FileChannel yet implement only **regular map modes**.
- Support SYNC modes when OS/filesystem allow.
- Exhibit different behavior for SYNC requests on specific devices.

**Meaningful catch scope:** If you want to detect "SYNC mode rejected," place `catch (UnsupportedOperationException)` **tightly around `map(SYNC, ...)`**; do not wrap the entire channel-opening sequence and misreport the error source.

## 5. Distinguishing `UnsupportedOperationException` from `IOException`

A crucial practical point:

**`UnsupportedOperationException`** indicates **the map mode is unsupported by the implementation** per the API contract. However, **not every failed NVM mapping throws UOE**.

For example: on Linux with SYNC map mode implementation support where the file resides on a filesystem **lacking suitable DAX/MAP_SYNC capability**, the mapping operation may fail with **`IOException`** carrying an OS message like "Operation not supported."

Thus, you must distinguish:

| Error or symptom | Typical stage | Appropriate interpretation | How to handle |
| --- | --- | --- | --- |
| `UnsupportedOperationException` in `map(READ_WRITE_SYNC,...)` | Mapping | Implementation does not support requested map mode | Apply **strict or fallback policy** |
| `IOException` in `map(...)` | Mapping | OS/filesystem/device encountered an error or unmet mapping condition | Log cause and diagnose filesystem/device; do not treat every IOException as unsupported |
| `IOException` in `FileChannel.open(...)` | Opening file | Cannot open file, permissions, path, or I/O error | Fix source/permissions before mapping |
| `NonWritableChannelException` | Read/write mapping on channel lacking write permission | Channel open mode fails to satisfy requested map mode | Open channel with `READ + WRITE` if permitted |
| `NonReadableChannelException` | Mapping requiring read on channel lacking read permission | Channel open permissions are wrong | Add `READ` when appropriate |
| `IllegalArgumentException` | Mapping | Negative offset/size, overflow, or invalid preconditions | Validate parameters; do not fall back to mask bugs |
| `ReadOnlyBufferException` | Writing to read-only mapped buffer | Application uses buffer with wrong permissions | Fix write logic or use appropriate mode |
| `UncheckedIOException` at `MappedByteBuffer.force()` | Pushing data to storage | I/O error during force | Report persistence failure; do not pretend commit succeeded |
| `OutOfMemoryError` / address space limit | Mapping or app operation | Insufficient resources/address space or runtime limits | Analyze capacity; do not infer "mode unsupported" |

**Do not catch `Exception` or `RuntimeException` and switch by default to `READ_WRITE`.** You could mask security errors, parameter bugs, or device issues, letting the application proceed in an unguaranteed state.

## 6. Two valid policies: require NVM or allow fallback

Business requirements dictate error handling.

### 6.1. Policy A — `require-sync`: no downgrading of semantics

A database storage engine or system whose durability protocol **relies specifically on SYNC mapping** may require:

- `READ_WRITE_SYNC` must be supported.
- Never switch to normal mapping without explicit approval.
- If the mode is unavailable, **stop early with a clear error**.
- Log environment, non-sensitive provider/path, and cause, then return a deployment error code.

Example:

~~~java
try {
    buffer = channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, size);
} catch (UnsupportedOperationException unsupported) {
    throw new IllegalStateException(
            "Persistent-memory mapping is required; no fallback",
            unsupported);
}
~~~

This is a snippet inside a method that already has suitable `channel`, `buffer`, and `size`. `IllegalStateException` expresses that the application **fails to meet deployment requirements**, while retaining the original exception as `cause`.

### 6.2. Policy B — `allow-fallback`: SYNC is an optional optimization

If the product accepts regular storage semantics:

~~~java
MappedByteBuffer buffer;
boolean usedSync;

try {
    buffer = channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, size);
    usedSync = true;
} catch (UnsupportedOperationException unsupported) {
    buffer = channel.map(FileChannel.MapMode.READ_WRITE, 0, size);
    usedSync = false;
}
~~~

**Conditions** to apply this policy:
- The fallback path using `READ_WRITE` **is designed, tested, and accepted**.
- Writes and `force()` under the regular mapping contract suffice for application requirements.
- The system logs/emits metrics showing **fallback was used**, never faking SYNC mode.
- A successful read-back is never treated as proof of durability against power loss.
- If standard mapping also fails, **let the error propagate**; do not fall back endlessly.

**Specifically:** `READ_WRITE` can save file data per its specification, especially with `force()` on local storage; however, **that does not mean the two modes share the same flush mechanism, latency, hardware path, or persistent-memory contract**. If exact SYNC/NVM is needed, choose **fail fast**.

### 6.3. Should `IOException` fall back?

Not by default. An `IOException` may be:
- Filesystem reporting **unsupported MAP_SYNC** on a specific mount.
- Permission/space/file error.
- Real I/O failure risking data integrity.
- Other file/device error.

An advanced policy might **classify a well-understood platform-specific error code** and try regular mapping if business rules allow. However, the pure Java `IOException` API **does not provide a structured, cross-OS platform error code** to safely identify all cases. Do not catch all `IOException`s and silently switch modes; proper logging, OS-specific testing, and recovery procedures are required.

## 7. How to probe support accurately

**Do not merely check the OS name or whether the file exists.** Those checks are insufficient to conclude SYNC mode is permitted on **that specific file**.

| Check | Value | Limitation |
| --- | --- | --- |
| `System.getProperty("os.name")` | Identifies OS family | Does not prove a provider/filesystem supports SYNC |
| `Files.exists(path)` | Knows path existed at check time | Does not test map mode; races between check and use |
| `FileChannel.open(...)` succeeds | Channel can be opened | Does not prove `map(READ_WRITE_SYNC)` succeeds |
| `java --list-modules` shows `jdk.nio.mapmode` | JDK module available | Does not prove hardware/OS supports NVM |
| `map(ExtendedMapMode.READ_WRITE_SYNC, ...)` succeeds | **Mode accepted for specific channel/file** | Does not prove data protocol is crash-consistent |
| Write/read-back on buffer | Verifies logic and data path in test env | Not a verification of power-loss durability |

**Practical approach:** Test mapping on a file on the **exact target device and filesystem** with a small size/range, control side effects, catch errors at the right place, and decide per policy. Never test against a production data file actively written by another process.

### 7.1. Note the difference between file-system provider and device

Even when both files use the default provider:
- File A resides on a suitable DAX filesystem.
- File B resides on a regular disk/filesystem.

`map(SYNC)` outcomes can differ due to **filesystem/device capability**, not just the provider's Java class. Conversely, a custom `FileChannel` implementation may reject extended modes even when underlying hardware supports them.

### 7.2. Why can't support be checked using `MappedByteBuffer.isLoaded()`?

`isLoaded()` only provides a **hint** that buffer contents are likely in physical memory—**it is not an API for checking NVM support, durability, or provider modes**. Do not use it to prove a SYNC mapping is valid.

## 8. Complete Java 17+ program: demonstrating both policies

This example:
1. Opens/creates a small file to obtain a `FileChannel`.
2. Tries `READ_WRITE_SYNC` first.
3. If `map(SYNC)` throws `UnsupportedOperationException`:
   - For `require-sync`: throws `IllegalStateException` with cause, **no fallback**.
   - For `allow-fallback`: uses `FileChannel.MapMode.READ_WRITE` and explicitly records it.
4. Writes the integer `2026` via `MappedByteBuffer` and calls `force()`.
5. Reopens the file with `READ_ONLY` to verify the **read-back value**.

This is a **demo verifying code correctness and fallback policy**, **not a power-loss simulation experiment**. Demo data must not be taken as proof of crash consistency.

**Save to file `NvmMapFallbackDemo.java`:**

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import jdk.nio.mapmode.ExtendedMapMode;

public final class NvmMapFallbackDemo {
    private static final long SIZE = 16L;
    private static final int VALUE = 2026;

    public static void main(String[] args) throws IOException {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: NvmMapFallbackDemo <file> <require-sync|allow-fallback>");
        }

        Path path = Path.of(args[0]);
        boolean allowFallback = switch (args[1]) {
            case "require-sync" -> false;
            case "allow-fallback" -> true;
            default -> throw new IllegalArgumentException("Invalid policy");
        };
        System.out.println("Requested mode: READ_WRITE_SYNC");

        boolean usedSync;
        try (FileChannel channel = FileChannel.open(path,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {

            if (channel.size() < SIZE) {
                channel.position(SIZE - 1);
                channel.write(java.nio.ByteBuffer.wrap(new byte[]{0}));
            }

            MappedByteBuffer buffer;
            try {
                buffer = channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, SIZE);
                usedSync = true;
            } catch (UnsupportedOperationException unsupported) {
                System.out.println("SYNC mapping unsupported");
                if (!allowFallback) {
                    throw new IllegalStateException(
                        "Persistent-memory mapping is required; no fallback",
                        unsupported);
                }
                buffer = channel.map(FileChannel.MapMode.READ_WRITE, 0, SIZE);
                usedSync = false;
                System.out.println("Fallback mode: READ_WRITE");
            }

            buffer.order(ByteOrder.BIG_ENDIAN);
            buffer.putInt(0, VALUE);
            buffer.force();
        }

        try (FileChannel channel =
                     FileChannel.open(path, StandardOpenOption.READ)) {
            MappedByteBuffer read =
                    channel.map(FileChannel.MapMode.READ_ONLY, 0, SIZE);
            read.order(ByteOrder.BIG_ENDIAN);
            int found = read.getInt(0);

            System.out.println("SYNC mode used: " + usedSync);
            System.out.println("Reopened value: " + found);
            System.out.println("Result: " + (found == VALUE ? "PASS" : "FAIL"));
        }
    }
}
~~~

### 8.1. Why does the program prepare file size before mapping?

`FileChannel.map(mode, 0, SIZE)` requires mapping a range of a specific size. The lab proactively ensures the file has at least **16 bytes** by writing a byte at the last position if needed:

~~~java
if (channel.size() < SIZE) {
    channel.position(SIZE - 1);
    channel.write(java.nio.ByteBuffer.wrap(new byte[]{0}));
}
~~~

This code is already part of the complete program; do not use it directly on a file holding valuable data without verifying the write plan. Preparing the size avoids relying on inconsistent details when mapping past existing file size.

In real products, you also need policies validating **size, layout, integrity, and concurrency**; writing a byte at the end does not turn file contents into a valid data format.

### 8.2. Why is `ByteOrder.BIG_ENDIAN` needed?

`putInt(0, VALUE)` and `getInt(0)` must agree on multi-byte encoding. The example sets `BIG_ENDIAN` explicitly on both write and read to avoid depending on other code changing byte order. This is a storage-format decision; real applications must define a consistent byte order for all readers and writers.

### 8.3. Why is the catch inside `try (FileChannel ...)`?

`UnsupportedOperationException` is caught **specifically around `channel.map(ExtendedMapMode.READ_WRITE_SYNC, ...)`**. If `FileChannel.open(...)` throws `IOException` or the standard `READ_WRITE` fallback fails, the program does not lump those errors under "SYNC mapping unsupported." This makes logs more accurate and avoids hiding storage failures.

### 8.4. Compile and run

Class `ExtendedMapMode` resides in **module `jdk.nio.mapmode`**, not `java.base`. For non-modular programs, specify the module explicitly at compile/run time:

~~~bash
javac -encoding UTF-8 --release 17 --add-modules jdk.nio.mapmode NvmMapFallbackDemo.java
java --add-modules jdk.nio.mapmode NvmMapFallbackDemo mapped.bin allow-fallback
~~~

A JDK **17 or newer** providing `jdk.nio.mapmode` is required. This is a **JDK-specific module**, not a mandatory Java SE API for every Java implementation. For modular applications, if using the class directly, `module-info.java` needs a corresponding declaration:

~~~java
module com.example.persistence {
    requires jdk.nio.mapmode;
}
~~~

This is a **module descriptor snippet**, not a standalone program file with `main`. When distributing a slimmed runtime built with `jlink`, remember to include the required modules.

### 8.5. Stdout in an environment without SYNC mode support

Compiled and executed on **OpenJDK 24 / Windows**, targeting `--release 17` bytecode. In this test environment, `map(READ_WRITE_SYNC)` threw `UnsupportedOperationException`, so the program followed the allow-fallback policy.

**Exact stdout:**

~~~text
Requested mode: READ_WRITE_SYNC
SYNC mapping unsupported
Fallback mode: READ_WRITE
SYNC mode used: false
Reopened value: 2026
Result: PASS
~~~

**What was verified:**
- `ExtendedMapMode.READ_WRITE_SYNC` is present in the JDK.
- A regular file was opened for read/write.
- SYNC mapping was rejected by the implementation with `UnsupportedOperationException`.
- Standard `READ_WRITE` mapping on the same file succeeded.
- Wrote `2026` via `putInt`, called `force()`, closed channel, reopened `READ_ONLY`, and read back the exact value.

**What is not claimed:** The demo **does not prove every Windows/JDK has the same behavior**, does not prove persistence across power failures, and does not benchmark the NVM flush path.

### 8.6. When SYNC mapping is genuinely supported

If run in an environment supporting file-backed NVM mapping for **that specific input file**, the program can succeed immediately in SYNC mode. In that case, neither `SYNC mapping unsupported` nor `Fallback mode: READ_WRITE` appears. Output includes:

~~~text
Requested mode: READ_WRITE_SYNC
SYNC mode used: true
Reopened value: 2026
Result: PASS
~~~

This is the **expected result from that code branch**, not stdout observed on an actual NVM device. It clarifies the difference between the two execution paths without pretending the lab used persistent-memory hardware.

### 8.7. The `require-sync` policy in an unsupported environment

Run:

~~~bash
java --add-modules jdk.nio.mapmode NvmMapFallbackDemo mapped-required.bin require-sync
~~~

In the Windows/JDK 24 test run, the program printed:

~~~text
Requested mode: READ_WRITE_SYNC
SYNC mapping unsupported
~~~

Then the process **exited with a non-zero exit code**, due to `IllegalStateException` with message:

~~~text
Persistent-memory mapping is required; no fallback
~~~

while keeping `UnsupportedOperationException` as cause. **Exact stack traces, line numbers, and provider messages depend on JVM/build**, so do not treat a sample stack trace as required verbatim output on every machine.

This is the proper behavior when the contract demands persistent-memory mapping: **never write data in a weaker mode while pretending it succeeded**.

## 9. `READ_ONLY_SYNC`: also potentially unsupported

Even when only reading is needed, `READ_ONLY_SYNC` remains a **JDK-specific sync map mode**. It is not automatically available simply because standard `READ_ONLY` works.

Condensed check example:

~~~java
try (FileChannel channel = FileChannel.open(file, StandardOpenOption.READ)) {
    try {
        MappedByteBuffer mapped =
                channel.map(ExtendedMapMode.READ_ONLY_SYNC, 0, 8);
        System.out.println("SYNC read supported");
    } catch (UnsupportedOperationException unsupported) {
        MappedByteBuffer normal =
                channel.map(FileChannel.MapMode.READ_ONLY, 0, 8);
        System.out.println("READ_ONLY fallback value: " + normal.get(0));
    }
}
~~~

This is a **snippet**, requiring a file of at least 8 bytes plus imports and a valid `file`. Read fallback can be sensible if the application **only needs to read a file**; still, verify deployment policies, data protection, and I/O errors.

In an additional verification run on Windows/JDK 24, with a test file whose first byte was `1`:

~~~text
READ_ONLY_SYNC unsupported=UnsupportedOperationException
READ_ONLY value=1
~~~

This is stdout from a separate test program with custom print formatting, not verbatim output from the condensed snippet above. The test confirmed:
- `READ_ONLY_SYNC` was rejected with `UnsupportedOperationException`.
- `FileChannel.MapMode.READ_ONLY` still read the first byte correctly.

**Distinction:** When an application only reads data without requiring SYNC/NVM semantics, normal `READ_ONLY` can be completely sufficient. When reading specifically from an NVM mapping is required, apply the corresponding policy rather than falling back to normal mode and misreporting deployment capability.

## 10. Channel open permissions matter just as much as mode

### 10.1. Read/write modes require a channel with both read and write

~~~java
try (FileChannel channel =
        FileChannel.open(file, StandardOpenOption.READ)) {

    // Wrong if trying to map RW from a READ-only channel:
    // channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, 4096);
}
~~~

This is an illustrative snippet. If the implementation supports the mode yet the channel lacks permission, the result can be `NonWritableChannelException` rather than UOE. In the full example, `FileChannel.open` specifies both `READ` and `WRITE` to avoid confusing permission errors with unsupported map mode errors.

### 10.2. Do not rely on exception-check ordering to "auto-diagnose" causes

An implementation may check whether the map mode is supported before checking permissions, or vice versa. Seeing UOE in a case where you also opened the channel with wrong permissions does not mean channel permissions were valid. Always **ensure preconditions** before probing the mode.

### 10.3. Distinguish "file does not exist" from "map mode unsupported"

`FileChannel.open(path, READ, WRITE)` when the file does not exist can throw `NoSuchFileException`. `CREATE` applies only when combined with appropriate open options. That is a **source-opening error**, telling you nothing about the provider's SYNC support.

In the full program, `CREATE` is used to create a **new lab file**. For production data, never silently create an empty file when input was expected to exist and contain initialized data.

## 11. `force()`: understanding semantics correctly after mapping

`MappedByteBuffer.force()` requests pushing changes from the mapped buffer down to backing storage per the API and mode contract.

### 11.1. With normal `READ_WRITE`

~~~java
MappedByteBuffer mapped =
        channel.map(FileChannel.MapMode.READ_WRITE, 0, size);
mapped.putInt(0, 2026);
mapped.force();
~~~

Per the `MappedByteBuffer` API, for a file on a **local storage device**, `force()` provides the documented guarantees regarding buffer changes; for **non-local devices**, the guarantee scope may differ.

Do not assume every OS/filesystem/device/hardware combination shares identical latency, ordering, or power-fail behavior from a single `force()` call.

### 11.2. With `READ_WRITE_SYNC`

`ExtendedMapMode.READ_WRITE_SYNC` uses the NVM mapping path supported by the implementation. According to Oracle's Linux notes, `force()` on a buffer created with this mode may be implemented via **cache-line writeback**, instead of regular file-device flushing.

That **does not mean**:
- Every `putInt` automatically equals a durable transaction.
- An automatic `commit()` transaction API exists for multiple fields.
- A multi-field record cannot suffer a torn write on crash.
- Normal mode and SYNC mode have identical performance/semantics.

When building a storage engine, proper storage protocols are needed: versioning, checksums, persist ordering, crash recovery, and post-failure validation. Those details go beyond diagnosing UOE, yet explain **why you must not silently fall back** when the system requires NVM semantics.

### 11.3. `force()` can fail after mapping succeeds

A successful mapping **does not prove all subsequent writes/forces will succeed**. `MappedByteBuffer.force()` can throw `UncheckedIOException` if pushing data fails.

**Proper handling:** treat it as a data-saving failure, never log "commit succeeded." A production system may need to mark storage unhealthy, preserve the cause, and invoke recovery.

## 12. Resources, mapping lifecycle, and I/O hazards

### 12.1. `FileChannel.close()` does not mean immediate unmapping

`FileChannel.map` documentation states that once created, a mapping **does not depend on the FileChannel remaining open**, and closing the channel does not destroy the mapping. `MappedByteBuffer` has its own lifecycle; it is not `AutoCloseable` for direct use in `try-with-resources`.

Consequences:
- Do not assume `try (FileChannel channel ...)` frees the mapped address range upon exiting the block.
- On some OSes, a currently mapped file cannot be renamed/deleted as expected until the mapping is released.
- Do not use reflection tricks calling private cleaner APIs as a standard solution in modern JDKs.
- When deterministic mapping lifecycle management is needed, consult currently supported APIs and application architecture; do not access internal `sun.nio.ch`.

### 12.2. Do not truncate a file while mapped

`MappedByteBuffer` may become **wholly or partially inaccessible** if the underlying file is truncated or concurrently altered incompatibly. The API notes that accessing an invalidated region may raise unspecified exceptions at the time of access or later.

For applications storing critical data, explicitly design:
- Who owns the file.
- Whether multiple processes map the file concurrently.
- When resizing/truncating/replacing is permitted.
- Locking/concurrency/versioning mechanisms.
- Flush/force sequencing before altering metadata or files.

### 12.3. Do not test on production files

To probe SYNC support, **create a separate test file** on the exact target filesystem/device with authorized permissions, then clean it up once no mapping/process uses it. Avoid mapping and randomly writing into live database or journal files serving real traffic.

## 13. Designing logs and metrics for fallback

Applications must distinguish the true state of the storage backend. Conceptual log event example:

~~~text
storage.mapping.requested=READ_WRITE_SYNC
storage.mapping.actual=READ_WRITE
storage.mapping.fallback=true
storage.mapping.reason=SYNC_UNSUPPORTED
~~~

This is an **informational log example**, not a mandatory Java or metric-system syntax. Fields should show:
- **Requested mode** and **actual mode used**.
- **Policy**: `require-sync` vs. `allow-fallback`.
- **Exception/cause type** observed right at the mapping call.
- **OS/JDK/provider/filesystem** and instance as needed, while avoiding logging sensitive paths to end users.
- **Data verification result** after write/read; if power-loss was not tested, do not claim durable.
- **Fallback rate / mapping errors**, because an environment change can silently shift an entire cluster from NVM to regular storage.

### 13.1. Why must fallback be logged clearly?

Otherwise, after deploying to a new machine:
- The program still runs.
- Accessing data via a regular mapped file still works functionally.
- Yet the system is no longer using the intended optimized NVM path.
- Latency and persistence characteristics may differ.

Clear **requested vs. actual mode** logging catches configuration regressions before they become performance or data incidents.

## 14. Scenario-based handling table

| Scenario | What should you do? | What should you avoid? |
| --- | --- | --- |
| Java implementation lacks `jdk.nio.mapmode` | Choose a supporting JDK or remove module dependency in design | Expecting `onError`/UOE catch in `main` to fix module resolution errors |
| `map(SYNC)` throws UOE, strict policy | Stop, clearly report unsupported map mode, keep cause | Silently using `READ_WRITE` and reporting NVM succeeded |
| `map(SYNC)` throws UOE, fallback policy allowed | Try regular `READ_WRITE`, log true mode, test write/read | Catching all RuntimeExceptions and falling back |
| Linux has mode yet target FS lacks MAP_SYNC support | Inspect `IOException`, mount/FS/device/OS, and deployment policy | Simply concluding "Java provider lacks support" |
| Channel lacks WRITE permission | Open channel with proper permissions if policy permits | Overriding permissions or catching UOE to mask bad preconditions |
| `force()` fails | Report storage failure, trigger error handling/recovery | Reporting transaction succeeded |
| `READ_ONLY_SYNC` unsupported, app only needs to read | Use `READ_ONLY` if contract permits | Switching to `PRIVATE` and pretending it equals NVM |
| Storage requires crash consistency | Design write/recovery protocol and test properly | Treating `reopened value == 2026` as proof of surviving power failure |
| Multiple providers/OSes | Test matrix with real configurations; log actual mode | Hard-coding `os.name` as an absolute support check |

## 15. Common mistakes

### Mistake A — "Class `ExtendedMapMode` exists, so NVM is supported"

**Wrong.** Having the class in the JDK only means the API is present. `map(...)` must be permitted by the implementation and platform.

**Fix:** test actual mapping on an appropriate file and catch errors at the exact site.

### Mistake B — Catching UOE around the entire file-opening flow

~~~java
try {
    FileChannel.open(path, StandardOpenOption.READ);
    // ...other operations...
} catch (UnsupportedOperationException e) {
    System.err.println("NVM unsupported");
}
~~~

**Wrong:** UOE could come from a provider not supporting **opening FileChannel** or open options, not `map(SYNC)`.

**Fix:** catch the exception **directly around `channel.map(SYNC, ...)`**.

### Mistake C — Assuming every failed SYNC mapping is `UnsupportedOperationException`

**Wrong.** On Linux with a filesystem lacking specific mapping support, it may be `IOException`; permissions and argument errors also exist.

**Fix:** classify errors by stage and type, retain cause, and avoid assuming a single subtype.

### Mistake D — Using fallback `READ_WRITE` yet logging "SYNC/NVM=true"

**Wrong:** the actual mode is normal mapping and does not share the same flush contract/behavior.

**Fix:** the `usedSync` flag must reflect the branch executed, with consistent logs and metrics.

### Mistake E — Treating `MappedByteBuffer.force()` as equivalent to a transaction

**Wrong:** `force()` is a data synchronization operation for the mapped region, not automatic atomicity for multiple writes.

**Fix:** design persistence/recovery protocols for critical data.

### Mistake F — Omitting `java --add-modules jdk.nio.mapmode`

For programs on the classpath (unnamed module), the JDK-specific module may not be resolved by default.

**Fix:** pass `--add-modules jdk.nio.mapmode` when compiling/running, or declare `requires jdk.nio.mapmode` in modular applications.

### Mistake G — Using `READ_ONLY` and attempting `putInt`

**Wrong:** read-only mappings disallow writes.

**Fix:** use read-only for reading, RW/SYNC when permissions and contract allow; do not catch `ReadOnlyBufferException` to blindly "retry."

### Mistake H — Checking only whether the file exists

**Wrong:** `Files.exists` does not prove provider, filesystem, and device support SYNC.

**Fix:** run a valid probe mapping on a separate file and confirm policy.

### Mistake I — Using `PRIVATE` as a data-saving path

**Wrong:** copy-on-write edits are not written back to the file per contract.

**Fix:** if saving to file is needed and policy permits normal mapping, use `READ_WRITE` with appropriate persistence handling.

### Mistake J — Treating successful read-back as a power-loss test

**Wrong:** OS page caches/buffers and storage layers have not undergone an abrupt failure.

**Fix:** test recovery on suitable infrastructure; never corrupt live data to test.

### Mistake K — Assuming mapping unmaps immediately upon channel close

**Wrong:** mappings have independent lifetimes; closing the channel does not immediately invalidate `MappedByteBuffer`.

**Fix:** manage lifecycle and file operations intentionally without reflection into private APIs.

### Mistake L — Catching broadly and discarding the cause

~~~java
catch (RuntimeException e) {
    throw new IllegalStateException("NVM unavailable");
}
~~~

**Wrong:** hides unrelated program bugs and loses the original stack/cause.

**Fix:** catch only the exception meant to be handled at its source, preserve cause, and report actual state.

## 16. Hands-on exercises with answers

### Exercise 1 — Identify the exception

~~~java
MappedByteBuffer buffer =
        channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, 4096);
~~~

**Question:** The channel opened successfully, yet the implementation does not accept SYNC mode. Which exception does the API specify?

**Answer:** `UnsupportedOperationException` at `map(...)`. Successfully opening `FileChannel` alone does not prove SYNC mapping support.

### Exercise 2 — Is fallback allowed?

A file-analysis tool only needs to save results with regular file semantics, not relying on NVM cache-line writeback. On an OS without SYNC support, code wants to use `READ_WRITE`.

**Answer:** Possible, **if policy permits**, the fallback path is tested, and logs accurately report the real mode. Never claim NVM-specific mapping is still in use.

### Exercise 3 — Database requiring SYNC

A storage engine explicitly specifies: "Must not start without persistent-memory mapping." What if `map(SYNC)` throws UOE?

**Answer:** **Fail fast**, preserve the cause, and report unmet requirements. Never silently map `READ_WRITE`.

### Exercise 4 — Distinguish three errors

1. `channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, size)` throws UOE.
2. `channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, size)` throws `IOException` from FS.
3. `buffer.force()` throws `UncheckedIOException`.

**Answer:**
1. The implementation does not support the requested mode.
2. Mapping hit an I/O error or OS/FS conditions are unmet; inspect cause and check platform.
3. Mapping existed yet **writing/forcing failed**; must not be treated as successful persistence.

### Exercise 5 — Choosing read-only mode

A job only needs to read existing file data without requiring NVM-specific SYNC. `READ_ONLY_SYNC` is unsupported.

**Answer:** `FileChannel.MapMode.READ_ONLY` is an appropriate fallback if data has no other NVM-specific requirements. There is no need to open WRITE permission just to read.

### Exercise 6 — Why is `PRIVATE` unsuitable?

**Question:** When file writes are required to survive JVM exit, can `PRIVATE` replace `READ_WRITE_SYNC`?

**Answer:** **No.** `PRIVATE` is copy-on-write; mapping changes **are not written back to the file** per contract. If degradation is allowed, consider `READ_WRITE` and `force()`, never `PRIVATE`.

### Exercise 7 — Missing module

You see module `jdk.nio.mapmode not found` before `main` is invoked.

**Answer:** This is a **module availability/resolution** error, not an exception from `FileChannel.map`. Verify the JDK includes the module, check `--add-modules`/`module-info.java`, or check the runtime image. A `catch (UnsupportedOperationException)` inside `main` cannot catch this error.

### Exercise 8 — Verifying data

The demo prints `Result: PASS` after reading back `2026` from the file. Can you report "passed power-loss testing"?

**Answer:** **No.** The test only verifies the write/force/read-back path while running normally. Claiming power-loss recovery requires corresponding test scenarios, suitable infrastructure, and a consistent protocol.

### Exercise 9 — Test matrix

List three cases that should be included in automated/integration tests.

**Suggested answer:**
1. Environment with real SYNC mapping support: `require-sync` succeeds, buffer forces and reads back.
2. Environment rejecting SYNC with UOE: `require-sync` halts properly, `allow-fallback` uses regular mapping and logs actual mode.
3. Filesystem/permission errors: `IOException`/`NonWritableChannelException` are reported accurately rather than turned into "unsupported" or a successful fallback.

## 17. Safe implementation checklist

- [ ] Determined whether the app **mandates SYNC/NVM or only prefers it as an optimization**.
- [ ] Running on a JDK containing module `jdk.nio.mapmode` and resolving the module properly.
- [ ] Test file located on the **exact target device/filesystem**, not an arbitrary path.
- [ ] Channel opened with read/write permissions matching the mode.
- [ ] `UnsupportedOperationException` caught **right around `map(SYNC, ...)`**.
- [ ] Distinguished `IOException`, `IllegalArgumentException`, permissions, and `force()` failures.
- [ ] Fallback used only under an **intentional policy** and where differing semantics are handled properly.
- [ ] Explicitly logged requested mode, actual mode, and fallback reason.
- [ ] Never using `PRIVATE` for data requiring persistence to file.
- [ ] Never using `isLoaded()`, `Files.exists()`, or OS name as proof of support.
- [ ] Never equating `force()` with a transaction/crash-consistent format.
- [ ] Managed concurrency and avoided truncating mapped files in active use.
- [ ] Re-tested when changing JVM, provider, kernel, mount options, hardware, or filesystem.
- [ ] Tested success, strict failure, fallback, I/O errors, and recovery.
- [ ] Never writing test data into production files.

## 18. Conclusion

- `ExtendedMapMode.READ_ONLY_SYNC` and `READ_WRITE_SYNC` are **JDK-specific map modes introduced in Java 14**, still present in current JDKs.
- When `FileChannel.map(...)` receives a mode the implementation **does not support**, it may throw **`UnsupportedOperationException`**. This is a **mapping support capability** error, not proof of a corrupted file.
- On an OS/filesystem implementing the mode where the **file is unsuitable**, the error can also be **`IOException`**; do not collapse every exception into UOE.
- **Opening the channel successfully ≠ SYNC map succeeding**, and **SYNC map succeeding ≠ every write/force succeeding**.
- If NVM persistence is **mandatory**, **fail fast** and retain cause. If it is only an optimization, controlled fallback to `READ_WRITE` or `READ_ONLY` as appropriate is possible.
- `READ_WRITE` **is not an alias of `READ_WRITE_SYNC`**; keep in mind differences in mapping/persistence/performance.
- The Java 17+ lab verified on OpenJDK 24/Windows: SYNC map hits UOE, regular map works, force and reading back `2026` succeed; strict policy halts properly.
- Treat logs, policies, and tests on **target infrastructure** as mandatory parts of NVM-support design, rather than relying on an OS check or class presence.

**Official, still-applicable sources:**
- [Oracle Java SE 25 — `ExtendedMapMode`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html): both SYNC modes, `UnsupportedOperationException` when unsupported, Linux notes.
- [Oracle Java SE 25 — `FileChannel.map`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/FileChannel.html#map(java.nio.channels.FileChannel.MapMode,long,long)): mapping semantics, exceptions, and lifecycle.
- [Oracle Java SE 25 — `MappedByteBuffer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/MappedByteBuffer.html): `force`, `isLoaded`, and resource notes.
- [Oracle Java SE 25 — `jdk.nio.mapmode` module](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/module-summary.html): module containing extended map modes.
- [OpenJDK JEP 352 — Non-Volatile Mapped Byte Buffers](https://openjdk.org/jeps/352): background for introducing the feature in Java 14.
- [OpenJDK JDK-8207851 — Implement JEP 352](https://bugs.java.com/bugdatabase/view_bug?bug_id=8207851): distinguishing unsupported platforms from supporting platforms with unsuitable devices.