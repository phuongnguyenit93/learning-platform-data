# The `jdk.nio.mapmode` Module and `ExtendedMapMode` for NVM Memory Mapping

## 1. Context and Objectives

**NVM (Non-Volatile Memory)** is memory capable of retaining data after power loss. With appropriate hardware and filesystem support, an application can **map a file region on persistent memory** into the process's address space and then read/write through a `MappedByteBuffer`. This can bypass some traditional I/O layers, but it **does not automatically turn every write operation into a durable transaction**.

Since **Java 14**, JEP 352 — *Non-Volatile Mapped Byte Buffers* — adds two JDK-specific mapping modes:

- `ExtendedMapMode.READ_ONLY_SYNC` — read-only mapping on an NVM-backed file.
- `ExtendedMapMode.READ_WRITE_SYNC` — read/write mapping on an NVM-backed file, where `force` can use cache-line writeback.

Both constants are defined in the class `jdk.nio.mapmode.ExtendedMapMode` belonging to the **module named `jdk.nio.mapmode`**. In current JDKs, this module and class **still exist and remain documented**; this is a **JDK-specific API** rather than a cross-platform Java SE feature guaranteed to be supported by every JVM.

**Lesson objectives:** know how to declare the module, import the right class, use `FileChannel.map(...)` with `ExtendedMapMode`, distinguish it from standard `MapMode`s, control durability via `MappedByteBuffer.force()`, handle platform requirements, and have a Java 17+ program that runs even when the machine lacks NVM/DAX.

**Version note:** this lesson uses only syntax and APIs still valid in Java 17+, requiring no preview flags or legacy idioms. JEP 352's introduction in Java 14 is a historical milestone, not a promise that every machine running Java 14+ has storage hardware for `MAP_SYNC`.

## 2. Separating module, package, class, and MapMode type

Three names are very easy to confuse:

| Component | Full name | Role |
| --- | --- | --- |
| **JPMS module** | `jdk.nio.mapmode` | Provides JDK-specific file mapping modes |
| **Package** | `jdk.nio.mapmode` | Contains the `ExtendedMapMode` class |
| **API class** | `jdk.nio.mapmode.ExtendedMapMode` | Provides the `READ_ONLY_SYNC` and `READ_WRITE_SYNC` constants |
| **Constant type** | `FileChannel.MapMode` | Parameter type accepted by `FileChannel.map(...)` |

Although the module and package share the same name, **`requires` takes the module name, whereas `import` takes the class/package name**.

For a **named JPMS** application, declare in `module-info.java`:

```java
module com.example.nvm {
    requires jdk.nio.mapmode;
}
```

In the Java class, use:

```java
import jdk.nio.mapmode.ExtendedMapMode;
import java.nio.channels.FileChannel;
import java.nio.MappedByteBuffer;
```

You **do not need** to write `requires java.base;`, because every Java module automatically reads `java.base`, which contains `FileChannel` and `MappedByteBuffer`.

**Incorrect:** `requires jdk.nio.mapmode.ExtendedMapMode;`. That is a **class** name, not a module. There is also no reason to use `--add-exports jdk.nio.mapmode/...` for a public package already exported by the module.

### Using in a classpath application (unnamed module)

When there is no `module-info.java`, to make the compiler and launcher explicitly resolve this specific module, use:

```bash
javac --release 17 --add-modules jdk.nio.mapmode NvmMappingDemo.java
java --add-modules jdk.nio.mapmode NvmMappingDemo
```

`--add-modules jdk.nio.mapmode` adds this JDK module to the resolved module set for the classpath program. In a JPMS application with `requires jdk.nio.mapmode;`, resolution is driven by the module descriptor, so **you do not need to add `--add-modules` for the basic example**.

You can inspect the module on the active JDK:

```bash
java --describe-module jdk.nio.mapmode
```

The output will list the module and exported package, for instance a line `exports jdk.nio.mapmode`. If a custom runtime image created with `jlink` **does not contain this module**, a program depending on it may fail to start. Seeing the module **only proves the API is present**, not that the device supports synchronous map modes.

## 3. Comparing standard `FileChannel.MapMode` and extended modes

`FileChannel` in `java.base` already has standard modes:

| Mode | API membership | Basic meaning |
| --- | --- | --- |
| `FileChannel.MapMode.READ_ONLY` | Java SE | Read-only mapping; modifying the buffer throws `ReadOnlyBufferException` |
| `FileChannel.MapMode.READ_WRITE` | Java SE | Read/write mapping; changes propagate to the file per mapping semantics |
| `FileChannel.MapMode.PRIVATE` | Java SE | Private/copy-on-write mapping; changes are not written back to the file |
| `ExtendedMapMode.READ_ONLY_SYNC` | JDK-specific | **Read-only** mapping with SYNC semantics for files on NVM |
| `ExtendedMapMode.READ_WRITE_SYNC` | JDK-specific | **Read/write** mapping with SYNC semantics for files on NVM; `force()` uses cache-line writeback on supporting implementations |

Both extended constants have **static type `FileChannel.MapMode`**, so they are used directly with the existing API:

```java
MappedByteBuffer readOnly = channel.map(
        ExtendedMapMode.READ_ONLY_SYNC, 0, length);

MappedByteBuffer readWrite = channel.map(
        ExtendedMapMode.READ_WRITE_SYNC, 0, length);
```

This is an **illustrative snippet**, assuming `channel` is a `FileChannel` with suitable access permissions and `length`, and the file resides on a device/filesystem supporting persistent-memory mapping. On regular machines, these calls **may fail** and must not be treated as examples that succeed in every environment.

**Key point:** `ExtendedMapMode` **does not create a new `map` method**. It only adds `MapMode` values that can be passed to `FileChannel.map(FileChannel.MapMode, long, long)`. The return type remains `MappedByteBuffer`.

### `READ_ONLY_SYNC` does not permit writes

`READ_ONLY_SYNC` is read-only. A `buffer.put(...)` call on a read-only region throws `ReadOnlyBufferException`, just like `FileChannel.MapMode.READ_ONLY`. Do not choose `READ_ONLY_SYNC` if you intend to read data and then update it in place.

### `READ_WRITE_SYNC` differs from `StandardOpenOption.SYNC`

These are **two different layers**:

- `ExtendedMapMode.READ_WRITE_SYNC`: a **mapping mode**, passed to `FileChannel.map` to use the NVM/DAX mechanism when supported.
- `StandardOpenOption.SYNC` or `DSYNC`: **file open options**, affecting how channel write methods synchronize data to storage.
- `MappedByteBuffer.force()`: requests writing **changes made through the mapped buffer** out to the corresponding storage region.

Do not assume that merely opening `FileChannel` with `StandardOpenOption.SYNC` gives you a `READ_WRITE_SYNC` memory mapping. And do not replace `buffer.force()` with `channel.force(true)` and assume every change made via `MappedByteBuffer.put(...)` is guaranteed to be flushed: `FileChannel.force` documentation only commits to a specific scope for channel-based writes.

## 4. Why does NVM require compatible hardware, filesystem, and OS?

**NVM is not synonymous with just any SSD/NVMe drive.** The name **NVMe** usually refers to a block storage device protocol; whereas JEP 352 targets **persistent memory that the OS supports mapping directly** through an appropriate mechanism, notably **DAX (Direct Access)** on Linux.

On Linux, `ExtendedMapMode` documentation notes that SYNC mapping uses the `MAP_SHARED_VALIDATE` and `MAP_SYNC` flags when calling `mmap`. Success requires coordinated support across:

1. **JVM/implementation:** supports these extended map modes.
2. **OS and architecture:** provides the necessary mapping and flushing mechanisms.
3. **Storage device:** has suitable NVM/persistent memory capabilities.
4. **Filesystem and mount configuration:** has the corresponding DAX/MAP_SYNC mechanism.
5. **Specific file:** resides on a supporting filesystem, opened with proper permissions, size, and valid map range.

Merely seeing `jdk.nio.mapmode` in `java --list-modules` **does not tell you** whether conditions 2–5 are satisfied.

### What happens when the environment lacks support?

The `ExtendedMapMode` Javadoc states that `FileChannel.map(...)` can throw **`UnsupportedOperationException`** if the implementation does not support the mode. On a filesystem or device that does not support the requested mapping, the call may also fail with **`IOException`** due to a native mapping error.

This is not a Java syntax error. A program can **compile completely cleanly** and still be unable to perform a SYNC mapping at runtime.

Cases to consider separately:

- **Windows / machines without supporting mapping mode:** usually rejected.
- **Linux on a regular filesystem without DAX/MAP_SYNC support:** may reject even though the JVM provides `READ_WRITE_SYNC`.
- **Linux with true DAX:** may succeed, yet you must still check I/O, permissions, map region size, and system flush capability.
- **Trimmed runtime image missing the module:** may fail **at module resolution time**, before the application ever calls `map`.

**Do not write a silent fallback and treat it as equivalent to NVM.** If the product **requires** NVM to meet durability or performance goals, *fail fast* with clear diagnostics. If NVM is only an **optional optimization**, you may fall back to standard `READ_WRITE` with a clear explanation of the semantic and performance differences.

## 5. Complete Java 17+ example that does not require NVM hardware

The following sample does two things:

1. **Always** writes/reads a small file using standard mapping to practice `FileChannel.map` and `MappedByteBuffer.force()`.
2. **Attempts** to use `ExtendedMapMode.READ_WRITE_SYNC` on the test file. On an unsupported machine, it reports the status rather than requiring NVM to work. The probe path is a **capability check**, not a substitute for benchmarking or verifying durability of a real device.

Save the complete code as **`NvmMappingDemo.java`**:

```java
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import jdk.nio.mapmode.ExtendedMapMode;

public class NvmMappingDemo {
    public static void main(String[] args) throws Exception {
        System.out.println("module=" + ExtendedMapMode.class.getModule().getName());
        System.out.println("readOnlyMode=" + ExtendedMapMode.READ_ONLY_SYNC);
        System.out.println("readWriteMode=" + ExtendedMapMode.READ_WRITE_SYNC);

        Path file = Files.createTempFile("jep352-demo-", ".bin");
        try {
            Files.write(file, "ABCD".getBytes(StandardCharsets.US_ASCII));
            try (FileChannel channel = FileChannel.open(
                    file, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                MappedByteBuffer standard = channel.map(
                        FileChannel.MapMode.READ_WRITE, 0, 4);
                standard.put(0, (byte) 'N');
                standard.force();
            }

            System.out.println("standardReadBack=" +
                    Files.readString(file, StandardCharsets.US_ASCII));

            try (FileChannel channel = FileChannel.open(
                    file, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
                try {
                    MappedByteBuffer sync = channel.map(
                            ExtendedMapMode.READ_WRITE_SYNC, 0, 4);
                    sync.put(1, (byte) 'V');
                    sync.force();
                    System.out.println("syncMapping=SUPPORTED");
                } catch (UnsupportedOperationException e) {
                    System.out.println("syncMapping=UNSUPPORTED");
                } catch (java.io.IOException e) {
                    System.out.println("syncMapping=IO_ERROR");
                }
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
```

Compile and run with **JDK 17 or later**, explicitly resolving the extended module:

```bash
javac --release 17 --add-modules jdk.nio.mapmode NvmMappingDemo.java
java --add-modules jdk.nio.mapmode NvmMappingDemo
```

**Verified output on OpenJDK 24 / Windows without SYNC mapping support:**

```text
module=jdk.nio.mapmode
readOnlyMode=READ_ONLY_SYNC
readWriteMode=READ_WRITE_SYNC
standardReadBack=NBCD
syncMapping=UNSUPPORTED
```

Explanation:

1. `module=jdk.nio.mapmode`: class `ExtendedMapMode` belongs to the JDK module named `jdk.nio.mapmode`.
2. `readOnlyMode` and `readWriteMode`: prints the **name values of the two `MapMode`s** from the extended API.
3. `standardReadBack=NBCD`: the file region initially held `ABCD`, mapped with standard `READ_WRITE`; `put(0, 'N')` modifies the first byte, `force()` requests synchronization, and reading back yields `NBCD`.
4. `syncMapping=UNSUPPORTED`: the JVM on **this specific test machine** does not allow `READ_WRITE_SYNC`. **This is not a missing `--add-modules` error**, because the module and constants resolved cleanly.
5. Only when SYNC mapping is genuinely supported does the program print `syncMapping=SUPPORTED`; if `IOException` occurs at the map step, it prints `syncMapping=IO_ERROR`.

**Do not extrapolate the last line to every machine:** the first four lines are stable where the API is present; the `syncMapping` line **depends on the platform/file**. On Linux DAX you may see `SUPPORTED`; on a filesystem lacking prerequisites you may see `IO_ERROR` or `UNSUPPORTED`. This lesson does not claim to have verified the SYNC branch succeeding on real NVM.

**Why does the example not automatically fall back when SYNC `map` fails?** Because the goal is to **observe support capability**, not mask errors with regular mapping. In a real system, if a fallback exists, you must distinguish "mode unsupported" from "corrupted file, insufficient permissions, out of disk space, or I/O error"; do not catch all `IOException`s and quietly treat it as having NVM durability.

**Resource note:** the example uses a temp file and deletes it in `finally`. A `MappedByteBuffer` mapping has a lifetime tied to the buffer (typically until GC collects it), so **closing `FileChannel` does not immediately unmap**. On OSes/filesystems with strict file-locking rules, deleting a still-mapped file may fail; do not use temp files as a production lifecycle model. Creating/deleting test files requires appropriate permissions.

## 6. JPMS application: `requires jdk.nio.mapmode;`

If your project has a `module-info.java`, the `--add-modules` flag of classpath programs can be replaced by an explicit module descriptor.

### 6.1. Project layout

```text
src/
└── com.example.nvm/
    ├── module-info.java
    └── com/
        └── example/
            └── nvm/
                └── Main.java
```

### 6.2. `src/com.example.nvm/module-info.java`

```java
module com.example.nvm {
    requires jdk.nio.mapmode;
}
```

### 6.3. `src/com.example.nvm/com/example/nvm/Main.java`

```java
package com.example.nvm;

import jdk.nio.mapmode.ExtendedMapMode;

public class Main {
    public static void main(String[] args) {
        System.out.println("module=" + ExtendedMapMode.class.getModule().getName());
        System.out.println("syncMode=" + ExtendedMapMode.READ_WRITE_SYNC);
    }
}
```

### 6.4. Compile and run

From the parent directory of `src`:

```bash
javac --release 17 -d out --module-source-path src -m com.example.nvm
java --module-path out --module com.example.nvm/com.example.nvm.Main
```

**Verified stdout on OpenJDK 24:**

```text
module=jdk.nio.mapmode
syncMode=READ_WRITE_SYNC
```

This modular example only verifies **dependency declaration + API access**. It **does not call `FileChannel.map(READ_WRITE_SYNC, ...)`**, so it needs no DAX and does not test actual SYNC mapping support. When adding `map` operations to a full JPMS application, the filesystem/hardware support conditions in section 4 still apply.

**Key differences to remember:**

- **Classpath:** use `javac ... --add-modules jdk.nio.mapmode` and `java --add-modules jdk.nio.mapmode ...` as in section 5.
- **JPMS:** declare `requires jdk.nio.mapmode;` in `module-info.java`; build/run with `--module-source-path` and `--module-path`.
- **Minimal runtime images:** when packaging with `jlink` or `jpackage`, ensure module `jdk.nio.mapmode` is included in the runtime; compile-time presence does not mean it is bundled in the runtime image.

## 7. Using `READ_WRITE_SYNC` when NVM/DAX is genuinely available

The snippet below is **specific to environments with DAX**, is not a standalone program, and is **not expected to succeed on Windows or regular filesystems**:

```java
Path file = Path.of("/mnt/dax/records.bin");

// Assumption: file already exists, is at least 4096 bytes long,
// and resides on a filesystem supporting persistent-memory MAP_SYNC.
try (FileChannel channel = FileChannel.open(
        file, StandardOpenOption.READ, StandardOpenOption.WRITE)) {

    MappedByteBuffer buffer = channel.map(
            ExtendedMapMode.READ_WRITE_SYNC, 0, 4096);

    buffer.putLong(0, 42L);
    buffer.force(0, Long.BYTES);
}
```

In a real class you need to `import` `Path`, `FileChannel`, `MappedByteBuffer`, `StandardOpenOption`, and `ExtendedMapMode`, as well as handle `IOException` and unsupported errors. The path `/mnt/dax/records.bin` **merely illustrates** an operator-configured mount, not a fixed NVM path across all Linux machines.

### Why call `force`?

`READ_WRITE_SYNC` configures how the file region is mapped with the guarantees of SYNC mode on supported platforms. **It does not mean every `buffer.putLong(...)` call automatically becomes a durable transaction requiring no synchronization.**

According to `ExtendedMapMode` documentation, for a buffer mapped with `READ_WRITE_SYNC`, the `force` operation on supporting implementations **uses cache-line writeback** instead of a traditional file-device flush. Therefore:

```java
buffer.putLong(0, value);
buffer.force(0, Long.BYTES);
```

is the core pattern: **write data, then request pushing the necessary changes to persistent storage**.

**`MappedByteBuffer.force()` differs from `load()`:** `load()` only tries to bring memory pages into RAM/physical memory for faster access; **it is not a durability-guaranteeing operation**. `isLoaded()` is also merely a hint about loaded state, not a check that data will survive a crash.

**`force(int index, int length)`** can synchronize a specific range; `force()` applies to the entire capacity. The flush mechanism is free for the implementation to write additional adjacent bytes according to device granularity.

### Durability does not replace crash-safe design

Even with `MAP_SYNC` and `force`, you still must consider:

- A multi-field update can crash midway; it is not implicitly atomic.
- Header, length, checksum, and payload require valid update ordering if interruption is possible.
- Two processes mapping the same file need locking/synchronization rules and ordering; `force` does not resolve data races.
- File, permissions, filesystem, and hardware must provide the recovery capabilities required by the design.
- Checking **read-back capability** immediately after `force` does not prove power-loss resilience; controlled restart/crash/power-cycle recovery tests are needed if high durability is required.

A serious design may employ versioned records, checksums, commit markers, double-buffering, or write-ahead logging alongside recovery logic. Do not treat ExtendedMapMode as a free transaction/database solution.

## 8. Working with `READ_ONLY_SYNC`

The read-only mode fits when you want to **observe a file region on NVM without modifying it**:

```java
try (FileChannel channel = FileChannel.open(
        file, StandardOpenOption.READ)) {
    MappedByteBuffer buffer = channel.map(
            ExtendedMapMode.READ_ONLY_SYNC, 0, size);
    byte first = buffer.get(0);
    System.out.println(first);
}
```

This is an **illustrative snippet**, assuming `file` contains data and `size` is positive and within mapping limits; the same NVM/DAX requirements apply as with `READ_WRITE_SYNC`. `FileChannel` must be opened for reading. Do not use `buffer.put(...)`, because the buffer is read-only.

If specialized NVM mapping features are not needed, `FileChannel.MapMode.READ_ONLY` is a **more common and portable Java SE choice** requiring no `jdk.nio.mapmode` module.

## 9. Important limits and behaviors of memory-mapped buffers

### 9.1. Mapping size

In Java 17, `FileChannel.map(FileChannel.MapMode,long,long)` returns a `MappedByteBuffer`, whose indexing API is based on `int`. A single mapped buffer has a size limit tied to `Integer.MAX_VALUE`; when processing very large files you should **map in windows (regions)** or consider modern APIs suited to your target JDK rather than expecting a `MappedByteBuffer` to hold arbitrary capacities.

`position` and `size` must be non-negative and valid per the API; always check file size, map region, and access permissions. Avoid mapping beyond valid bounds and creating hard-to-diagnose I/O errors.

### 9.2. Mapping lifecycle

`MappedByteBuffer` is a direct byte buffer mapped to a file. The mapping may **persist after `FileChannel` is closed**, until the buffer is collected by GC. Java 17 has no standard public `unmap()` method on `MappedByteBuffer`.

Therefore:

- Do not retain mapped buffers longer than needed.
- Do not rely on `channel.close()` as a promise that unmapping occurred.
- Do not delete/truncate/resize a file being accessed by a mapping without coordination.
- Check file open and deletion policies on target OSes, especially Windows.
- Do not invoke internal APIs `sun.misc.Unsafe` or `jdk.internal.*` solely to force unmapping without clear compatibility/maintenance evaluation.

If you are on a newer JDK with APIs providing explicit memory mapping lifecycles, that is a **different** architectural choice depending on version and needs; this lesson keeps examples uniform on Java 17+.

### 9.3. Reading/writing the same data from multiple places

A mapping can reflect changes from the file or other processes per OS rules, but **when changes become visible across processes may not be guaranteed like an ordinary Java variable**. When data is shared, the design must handle synchronization, locking (if appropriate), checksums, and structural consistency.

### 9.4. Data security

File mapping does not automatically encrypt contents. NVM data can **persist after process termination or system reboot**, so you must manage file permissions, directory ACLs, deletion/retention policies, and sensitive information protection just as with persistent storage. Do not write secrets to an unprotected test file thinking it is "only in memory."

## 10. Common errors and how to handle them

| Mistake | Cause | How to handle |
| --- | --- | --- |
| Writing `requires jdk.nio.mapmode.ExtendedMapMode;` | Confusing class name with module name | Use `requires jdk.nio.mapmode;` |
| Forgetting to resolve this JDK module on classpath | Compiler/runtime cannot find package/class | Add `--add-modules jdk.nio.mapmode` when compiling and running |
| Thinking `ExtendedMapMode` is a new `FileChannel` | The API only defines extended modes | Use `FileChannel.map(ExtendedMapMode.READ_WRITE_SYNC, ...)` |
| Assuming API presence means every machine supports SYNC mapping | Missing OS, DAX, NVM, or filesystem support | Check actual `map` behavior on target environment |
| Calling `READ_WRITE_SYNC` on Windows or regular disk | Platform/map mode may be unsupported | Handle `UnsupportedOperationException`, diagnose `IOException` |
| Confusing NVMe SSD with DAX persistent memory | Two technologies have different access characteristics | Verify hardware, filesystem, and kernel |
| Treating `READ_WRITE_SYNC` as auto-syncing every byte on `put` | Missing flush operation/policy | Use `MappedByteBuffer.force()` per durability contract |
| Calling only `FileChannel.force()` after `buffer.put(...)` | Not a guaranteed substitute for flushing the mapped buffer | Call `buffer.force()` |
| Treating `buffer.load()` as a durability check | `load` only hints at paging into memory | Use `force` and test real recovery |
| Using `READ_ONLY_SYNC` and calling `put` | Mapping is read-only | Choose `READ_WRITE_SYNC` when writing is truly needed |
| Catching every `IOException` and silently falling back | May hide file corruption, permission denial, disk errors | Distinguish unsupported from real I/O errors and log properly |
| Assuming channel `close()` unmaps immediately | Mapping has its own lifecycle | Manage buffers and avoid premature deletion/truncation |
| Mapping a huge file with one `MappedByteBuffer` | `int` index limit | Map by windows or choose a suitable API |
| Designing multi-field writes without commit/recovery | Crash mid-update can corrupt records | Use checksums, logs, commit markers, and recovery |
| `jlink` runtime image missing `jdk.nio.mapmode` | Module is not resolved at runtime | Include module in image or use full runtime |
| Equating `READ_WRITE_SYNC` with database transactions | `force` does not guarantee logical atomic updates | Design a dedicated transactional protocol when needed |

## 11. Exercises with answers

**Question 1.** What is the name of the module containing `ExtendedMapMode`?  
**Answer:** `jdk.nio.mapmode`. The class's full name is `jdk.nio.mapmode.ExtendedMapMode`.

**Question 2.** In `module-info.java`, what is the exact directive?  
**Answer:** `requires jdk.nio.mapmode;`.

**Question 3.** In a classpath application without `module-info.java`, what option helps resolve the module?  
**Answer:** `--add-modules jdk.nio.mapmode` on `javac`/`java` commands as needed, as shown in the tested program.

**Question 4.** What are the names of the two constants in `ExtendedMapMode` and what is their type?  
**Answer:** `READ_ONLY_SYNC` and `READ_WRITE_SYNC`, both of type `FileChannel.MapMode`.

**Question 5.** Can you write `channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, 4096)` on a machine with a regular NVMe SSD and expect it to succeed by default?  
**Answer:** No. NVM/DAX mapping support from the JVM, OS, filesystem, and device is required. A regular NVMe SSD is not equivalent to NVM DAX.

**Question 6.** Does `READ_WRITE_SYNC` automatically turn every `putLong` into a durable, atomic data transaction?  
**Answer:** No. `MappedByteBuffer.force()` relates to flushing; atomicity/consistency of multi-byte records requires separate design.

**Question 7.** Why use `buffer.force()` instead of only `channel.force(true)` after writing through a `MappedByteBuffer`?  
**Answer:** `FileChannel.force` does not always guarantee flushing changes made through a mapped buffer; `MappedByteBuffer.force` is intended for changes on the buffer.

**Question 8.** On a machine without NVM that wants standard file mapping, what should you choose?  
**Answer:** `FileChannel.MapMode.READ_WRITE` or `READ_ONLY`, without needing `jdk.nio.mapmode`.

**Question 9.** Does closing `FileChannel` guarantee immediate buffer unmapping?  
**Answer:** No. The mapped buffer may continue living until GC releases the mapping.

**Question 10.** Is `--enable-preview` required for `ExtendedMapMode` in Java 17+?  
**Answer:** No. It is a JDK-specific API introduced in Java 14 and documented in current JDKs, not a preview feature.

**Question 11.** What proves data durability across power failures better than reading back immediately in the same process?  
**Answer:** Controlled recovery testing across restarts/crashes/power interruptions on a suitable environment and device, verifying structure and checksums; do not arbitrarily cut power on live systems.

## 12. Summary and official sources

**One sentence to remember:** `jdk.nio.mapmode` is the **module**, `ExtendedMapMode` is the **class providing two SYNC `FileChannel.MapMode`s**, and `FileChannel.map(...)` is **where mapping happens**.

To apply correctly:
1. Declare/resolve module `jdk.nio.mapmode`.
2. Choose `READ_ONLY_SYNC` or `READ_WRITE_SYNC` according to read/write permissions.
3. Verify the environment **genuinely supports NVM/DAX/MAP_SYNC**.
4. When writing data via mapping, use `MappedByteBuffer.force()` and design appropriate crash-recovery.
5. If NVM is absent, use standard map modes or report an error per product requirements; **do not label a fallback with SYNC capability**.

**Still-valid official documentation:**

- [Oracle Java SE 25 — module `jdk.nio.mapmode`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/module-summary.html): module name, package, and JDK-specific nature.
- [Oracle Java SE 25 — `ExtendedMapMode`](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html): `READ_ONLY_SYNC`, `READ_WRITE_SYNC`, unsupported errors, and `MAP_SYNC`/cache-line writeback notes.
- [Oracle Java SE 17 — `FileChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/FileChannel.html): `map`, `force`, access permissions, and `MapMode` types.
- [Oracle Java SE 17 — `MappedByteBuffer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/MappedByteBuffer.html): `force()`, `force(index,length)`, `load()`, mapping lifecycle, and consistency.
- [Oracle Java SE 17 — module `jdk.nio.mapmode`](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.nio.mapmode/module-summary.html): module introduced in Java 14 and still exported in Java 17.
- [OpenJDK JEP 352 — Non-Volatile Mapped Byte Buffers](https://openjdk.org/jeps/352): rationale for adding the two SYNC map modes in Java 14.