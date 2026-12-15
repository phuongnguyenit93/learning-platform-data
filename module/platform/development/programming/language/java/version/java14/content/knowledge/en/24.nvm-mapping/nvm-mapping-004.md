# Hardware, Filesystem, and OS Requirements for NVM Mapping in Java

> **Context:** Java 14 → *NVM Mapping* → **Hardware, filesystem, and OS support requirements**. **JEP 352 – Non-Volatile Mapped Byte Buffers** introduced `ExtendedMapMode.READ_ONLY_SYNC` and `READ_WRITE_SYNC` in JDK 14. This API **is still present in Oracle JDK 25 documentation**. Examples use **Java 17+**, without preview features, incubators, or instructions valid only for legacy software.

## 1. The most important question: which conditions must all hold simultaneously?

Mapping an NVM file via `FileChannel.map(ExtendedMapMode.READ_WRITE_SYNC, ...)` is **not** a default capability of every disk, filesystem, or JVM. An environment may have the latest Java, a "non-volatile" SSD, and working regular `FileChannel.map()`, yet **SYNC mapping is still unsupported**.

For this mapping mode to work as designed, **the entire chain of conditions** must be evaluated:

1. **Device or memory layer:** the file resides on storage capable of **direct CPU access by memory address**, fitting the persistent memory / DAX model; not merely a drive that retains data when powered off.
2. **Controller and system software:** firmware, drivers, kernel, and persistence handling support the appropriate mapping; on Linux, Java's SYNC mapping relies on `mmap` with `MAP_SHARED_VALIDATE` and `MAP_SYNC`.
3. **Filesystem + actual file:** the filesystem has a suitable **Filesystem DAX (FS-DAX)** path and **the specific mapped file itself** is operating in DAX mode; merely checking a filesystem name like `ext4`/`xfs` is not enough.
4. **JVM/JDK implementation:** includes module `jdk.nio.mapmode`, `ExtendedMapMode`, and native implementation supporting sync maps on the active OS/architecture.
5. **Valid permissions and file:** the channel is opened with the corresponding read/write mode, the file is created or has valid length, and is not restricted by mount, security, quota, partition, or provider constraints.
6. **Testing on the actual target path:** execute `FileChannel.map(READ_WRITE_SYNC, ...)` on a file located inside the **exact intended DAX directory**, then write and `force()`. Check real errors.

~~~text
Does the JDK have ExtendedMapMode?
        |
        v
Does OS + kernel support the corresponding MAP_SYNC style?
        |
        v
Does the device / namespace actually support direct access?
        |
        v
Do the filesystem and TARGET FILE have appropriate DAX enabled?
        |
        v
Are permissions, file size, and FileChannel options valid?
        |
        v
Does map(READ_WRITE_SYNC,...) succeed?
        |
        +-- no  --> DO NOT conclude "NVM is working"
        |
        +-- yes --> SYNC mapping works at the tested path
                      |
                      v
                 test durability, crash consistency,
                 and performance at the application layer
~~~

**Principle:** having **"Java API present"** does not equal **"NVM hardware operational"**. A successful mapping only verifies **the tested combination of environment and file**; it does not guarantee every file on the machine has DAX.

## 2. Distinguishing NVM, PMEM, NVMe SSD, and RAM

Terms that are often conflated carry distinct meanings:

| Term | Meaning | Sufficient on its own for `READ_WRITE_SYNC`? |
| --- | --- | --- |
| **NVM (non-volatile memory)** | Memory that retains data after power loss; quite a broad term | **No**; must know how the CPU accesses it and what the OS layer exposes |
| **Persistent memory (PMEM)** | Memory capable of retaining data and usually presented via an address space for direct CPU access | **Not enough**; also requires DAX, kernel, filesystem, and JVM |
| **NVDIMM / DAX-capable PMEM region** | A type of device/namespace capable of supporting memory-mapped direct access | **Can be suitable**, when configured properly |
| **Regular NVMe SSD** | Block storage device, usually flash-based; data survives power loss | **Not by default** byte-addressable PMEM/FS-DAX |
| **DRAM / tmpfs** | Standard RAM and RAM-backed filesystems | No corresponding persistent-memory SYNC semantics; no guarantee data survives power loss |
| **Device DAX (`/dev/dax...`)** | Namespace exposing character-style device mapping, **bypassing regular filesystems** | Different from the FS-DAX path; do not treat `/dev/dax` as a directory containing files for `Files.createTempFile` |
| **Filesystem DAX (FS-DAX)** | Kernel allows direct file mapping into compatible device memory, bypassing the page cache for file contents | **Suitable candidate**, though Java SYNC mode must still be tested in practice |

**Why is "SSD also non-volatile" insufficient?** Many standard SSDs are accessed via **block I/O**; standard Java `mmap` may bring **DRAM page cache** pages into the address space, which does not mean the file is mapped directly to byte-addressable persistent memory. `READ_WRITE_SYNC` has different semantics and execution paths and does not turn every SSD into a PMEM device.

**Why must power loss still be considered?** Even on PMEM, data just written by the CPU may sit in processor caches or other buffering domains. `force()` with SYNC mapping relates to performing writeback/cache-line flushes per the implementation; this **does not automatically provide atomic transactions or post-crash data structure recovery**. Consistency designs such as write-ahead logs, versioned/checksummed records, and proper write ordering are still required.

## 3. Java API remains applicable on modern JDKs

Java provides two modes via module **`jdk.nio.mapmode`**:

| API | Meaning | Key limitation |
| --- | --- | --- |
| `ExtendedMapMode.READ_ONLY_SYNC` | Read-only mapping of a file backed by non-volatile RAM | Cannot write; not supported by all OSes/filesystems |
| `ExtendedMapMode.READ_WRITE_SYNC` | Read/write mapping of a file backed by non-volatile RAM | Requires suitable SYNC mapping environment; `force()` uses cache-line writeback per API notes |
| `FileChannel.MapMode.READ_ONLY` | Regular read-only file mapping | No NVM-specific semantics |
| `FileChannel.MapMode.READ_WRITE` | Regular read/write mapping | Does not verify DAX or persistence domain |
| `MappedByteBuffer.force()` / `force(index,length)` | Request flushing mapped region contents, with semantics defined by mode and file provider | Does not create transactions, locks, or backup copies |

The constants `READ_ONLY_SYNC`/`READ_WRITE_SYNC` are **JDK-specific**, not part of the three standard `FileChannel.MapMode` modes `READ_ONLY`/`READ_WRITE`/`PRIVATE`. The SYNC modes are declared under `jdk.nio.mapmode.ExtendedMapMode`, present since Java 14 and still recognized in JDK 25 documentation.

### 3.1. When can `map` fail?

`FileChannel.map(...)` can throw:

- `UnsupportedOperationException`: Java/implementation does not support the requested map mode.
- `IOException`: I/O or mapping operation rejected by the OS, filesystem, mount, device, or another cause.
- `NonReadableChannelException` / `NonWritableChannelException`: channel was not opened with permissions matching the mode.
- `IllegalArgumentException`: negative/invalid offset/size or other invalid arguments.
- Errors arising at `Files.createTempFile` or `FileChannel.open`: permissions, out of space, invalid path, quota, etc.

**Do not treat every error as "the device definitely lacks NVM support."** For example, a device with DAX where the user lacks write permissions will also cause the probe to fail. The conclusion should only be **unusable with the current file/JDK/OS/permission combination**, followed by reading the true cause.

### 3.2. `--add-modules jdk.nio.mapmode`

For an example program on the **classpath**, without `module-info.java`, use:

~~~bash
javac --release 17 --add-modules jdk.nio.mapmode NvmCapabilityProbe.java
java --add-modules jdk.nio.mapmode NvmCapabilityProbe /mnt/pmem/test-area
~~~

These are sample commands for **JDK 17+**, not commands that can run without an existing `/mnt/pmem/test-area` directory. If the application is a **Java module with `module-info.java`**, declare `requires jdk.nio.mapmode;` and configure the module path/build accordingly.

Do not assume every custom runtime image or Java distribution includes `jdk.nio.mapmode`. You can check:

~~~bash
java --list-modules | grep '^jdk.nio.mapmode@'
~~~

The command above uses Linux/Bash and only confirms **the module is present in the runtime**; it **does not prove native OS mapping will succeed**.

## 4. Operating systems: check Linux first and do not extrapolate to other platforms

### 4.1. Why does Java documentation specifically mention Linux?

The **JDK 25** `ExtendedMapMode` Javadoc explicitly gives an implementation note:

- On **Linux**, when using SYNC modes, native `mmap` is requested with **`MAP_SYNC`** and **`MAP_SHARED_VALIDATE`**.
- `READ_WRITE_SYNC` directs `force()` to use **cache-line writeback** instead of the regular block file-device flush path.
- If the implementation does not support the mode, `FileChannel.map` throws `UnsupportedOperationException`.

This condition describes the **Linux implementation path**, **not a promise that every Linux kernel and every filesystem supports it**. The combination of kernel, CPU architecture, device, DAX filesystem, mount policy, and specific file must all align. A filesystem with DAX in general may still not satisfy `MAP_SYNC` in every situation.

### 4.2. Windows and macOS

You cannot infer that `READ_WRITE_SYNC` is supported on Windows/macOS simply because:

- The same program runs on Linux;
- You are using JDK 17/21/25;
- `ExtendedMapMode` appears in `java --list-modules`;
- The drive holding the file is an SSD or labeled "persistent."

During verification for this lesson on **Windows with OpenJDK 24**, Java code using `ExtendedMapMode.READ_WRITE_SYNC` compiled cleanly, while `map` returned `UnsupportedOperationException`. This is **one observation in the test environment**, not an absolute claim about every JVM/OS version.

For macOS or another JVM, **consult the distribution's documentation** and **test mapping directly**; if unsupported, use standard file-mapping APIs when suitable for the goal, or adjust the design around platform-supported features.

### 4.3. Virtual machines, containers, and remote filesystems

A Linux container running on a host with PMEM may **not be granted permissions or may not see a proper DAX mount**. Similarly, a VM may see a hypervisor-provided block device without having the same persistence semantics as the host.

- **Containers**: verify mount namespaces, user permissions, bind mount paths, LSM/seccomp policies, and true backing storage.
- **VMs**: verify guest kernel, exposed device type (e.g., virtiofs DAX if used), and persistence guarantees of the virtualization layer.
- **Network filesystems**: do not assume files on NFS/SMB/remote stores support `MAP_SYNC`; `force()` guarantees on non-local devices differ from local storage.
- **WSL**: do not rely merely on the name "Linux" in user space; inspect the kernel, filesystem mounts, and actual exposed DAX devices.

**Deployment principle:** test the **real file path used by `FileChannel.open`**, not just the host OS in general.

## 5. Linux filesystems: FS-DAX and the state of the file itself

### 5.1. Which filesystems have DAX?

Current **Linux kernel** documentation lists several filesystems with DAX support paths, such as **ext2, ext4, XFS, virtiofs, and EROFS**. However, this is a list of **DAX support in varying forms**, not a guarantee that every such filesystem can **create read/write files on PMEM and map `READ_WRITE_SYNC`** across all kernels.

For **read/write files placed on persistent memory under the FS-DAX model**, the commonly administered and verified configurations are **XFS** or **ext4** on a backing device/namespace capable of direct access. Other conditions still need verification:

1. The filesystem driver and kernel support the appropriate DAX path.
2. The underlying device/namespace truly supports direct access.
3. **DAX policy** is enabled for new or existing files.
4. The **active state** of the file is DAX, not merely having a flag requesting DAX.
5. `mmap` with `MAP_SYNC` succeeds for that specific file.
6. The user has read/write permissions and the file size is valid.

**Do not confuse a filesystem named XFS/ext4 with DAX being enabled.** An XFS directory on a regular SSD proves nothing about PMEM conditions.

### 5.2. `FS_XFLAG_DAX` vs. `S_DAX`

On Linux **ext4/XFS**, the kernel distinguishes two states:

| State | Meaning | Why does it matter? |
| --- | --- | --- |
| `FS_XFLAG_DAX` | **Advisory/persistent** flag attached to an inode or directory requesting DAX policy, inheritable by new files | Having this flag **does not guarantee** DAX is active |
| `S_DAX` | **Actually active** DAX state in the kernel for the file inode | This is what needs verification, observable via `statx` with `STATX_ATTR_DAX` |
| `dax=inode` | Per-inode flag mount policy on XFS/ext4, the default in many modern kernel configurations | New files must inherit or be configured properly |
| `dax=always` | Mount policy forcing attempts to enable DAX for files per filesystem mechanism, ignoring the advisory flag | Only effective if backing storage and kernel truly support it |
| `dax=never` | Disables DAX state regardless of advisory flags | NVM `MAP_SYNC` may fail |

Kernel documentation warns that the older mount option **`-o dax`** is an alias that may be deprecated/removed; to describe filesystem-wide mode on modern kernels, prefer the explicit **`dax=always`** semantics. **Do not alter mount options on a live server** without operational authority: policy changes can impact data, availability, and bootability.

Changing `FS_XFLAG_DAX` on an already open file does not necessarily flip `S_DAX` immediately; the kernel has rules around **closing files / evicting inodes** before re-evaluating. Thus, **checking a flag on a directory alone** is insufficient to conclude a specific file's state.

### 5.3. Checking DAX on Linux non-destructively (read-only)

An observational preflight sequence:

~~~bash
# 1. Inspect the filesystem containing the exact target path.
findmnt -T /mnt/pmem/test-area -o TARGET,SOURCE,FSTYPE,OPTIONS

# 2. Inspect devices, namespaces, and filesystem types.
lsblk -o NAME,TYPE,FSTYPE,MOUNTPOINTS

# 3. If xfs_io is available, check attributes on a REAL FILE,
#    not just the directory.
xfs_io -c 'lsattr' /mnt/pmem/test-area/probe.bin

# 4. Check active DAX state (S_DAX) via statx.
xfs_io -c 'statx -r' /mnt/pmem/test-area/probe.bin
~~~

The paths `/mnt/pmem/test-area` and `probe.bin` are **examples** and must be replaced with the actual mount and file. `probe.bin` must exist before running steps 3–4. `xfs_io` may not be installed, and its `statx` command depends on tool version. `lsblk`/`findmnt` primarily report **backing device and mount** details, not proof that a specific file has `S_DAX`.

Per kernel documentation, `STATX_ATTR_DAX` indicates the `S_DAX` state reported by the kernel. An illustrative output might display:

~~~text
stat.attributes = 0x2000
~~~

`0x2000` is the `STATX_ATTR_DAX` bit flag in the reported attributes field, **not output measured on the current machine**. Versions of `xfs_io` may print additional fields; inspect the **actual flag** rather than matching an entire line verbatim.

**In particular:** newly created files can inherit DAX policy from their parent directory when using `dax=inode`. Therefore, the Java probe below creates a **temp file directly inside the specified directory** so the test binds to the target deployment environment rather than the default temp directory, which might reside on another drive.

### 5.4. FS-DAX vs. Device-DAX

**Filesystem DAX (FS-DAX):** storage mounted into a filesystem; you create a regular file and map that file. This lesson uses `FileChannel.open(Path)` and `Files.createTempFile` under that model.

**Device DAX (devdax):** a namespace exposed as a special device (typically `/dev/daxN.M`), with no XFS/ext4 on top and no regular files like `/mnt/pmem/data.bin`. Designing an application to map a device directly is a **different problem**, requiring checks on device permissions, memory ranges, and specific APIs/drivers; **do not pass `/dev/dax0.0` into an example expecting a directory for temp files**.

DAX in the kernel sense can be used in scenarios beyond byte-addressable persistent memory, so **DAX capability alone does not confirm data survives power loss**. Storage and platform properties must be verified separately.

## 6. Java 17+ program: safely probing SYNC mapping on the target directory

The example creates **a new file with a random name** inside the specified directory, writes 4096 bytes, then tries `READ_WRITE_SYNC` and calls `force(...)`. It does not overwrite existing data and does not alter mount/DAX policies. Upon completion, it deletes the test file.

**File: `NvmCapabilityProbe.java`**

~~~java
import java.io.IOException;
import java.io.UncheckedIOException;
import java.nio.ByteBuffer;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import jdk.nio.mapmode.ExtendedMapMode;

public class NvmCapabilityProbe {
    public static void main(String[] args) throws IOException {
        if (args.length != 1) {
            System.out.println("usage: NvmCapabilityProbe <directory>");
            return;
        }

        Path directory = Path.of(args[0]);
        if (!Files.isDirectory(directory)) {
            throw new IllegalArgumentException("not a directory");
        }

        // Create a NEW file on the exact filesystem to test.
        Path file = Files.createTempFile(
                directory, "nvm-probe-", ".bin");

        try {
            try (FileChannel channel = FileChannel.open(
                    file,
                    StandardOpenOption.READ,
                    StandardOpenOption.WRITE)) {

                final int size = 4096;
                ByteBuffer initial = ByteBuffer.allocate(size);
                while (initial.hasRemaining()) {
                    channel.write(initial);
                }

                try {
                    MappedByteBuffer mapped =
                            channel.map(
                                    ExtendedMapMode.READ_WRITE_SYNC,
                                    0, size);

                    mapped.putInt(0, 42);
                    mapped.force(0, Integer.BYTES);

                    System.out.println("syncMap=SUPPORTED");
                    System.out.println("value=" + mapped.getInt(0));

                } catch (UnsupportedOperationException
                         | IOException
                         | UncheckedIOException ex) {

                    System.out.println("syncMap=UNAVAILABLE");
                    System.out.println(
                            "cause=" + ex.getClass().getSimpleName());
                }
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Compile on JDK 17+ with module `jdk.nio.mapmode`:

~~~bash
javac --release 17 --add-modules jdk.nio.mapmode NvmCapabilityProbe.java
~~~

Run **on Linux with a verified FS-DAX directory**:

~~~bash
java --add-modules jdk.nio.mapmode \
  NvmCapabilityProbe /mnt/pmem/test-area
~~~

Or run on Windows PowerShell to **check the current path, without expecting PMEM**:

~~~powershell
java --add-modules jdk.nio.mapmode NvmCapabilityProbe .
~~~

### 6.1. Output and interpretation

**On Windows/JDK 24 tested during authoring**, the program prints:

~~~text
syncMap=UNAVAILABLE
cause=UnsupportedOperationException
~~~

**On a Linux/device/file setup genuinely supporting the mode**, the success branch prints:

~~~text
syncMap=SUPPORTED
value=42
~~~

The success output is a **conditional expected result**; it is not output measured on a Linux DAX machine during this verification run.

If the kernel/file does not support `MAP_SYNC`, the device lacks the feature, the mount does not enable DAX, or an I/O error occurs, the program may print `syncMap=UNAVAILABLE` with cause `IOException` or `UnsupportedOperationException`. Errors during **file creation, channel opening, or deletion** are allowed to propagate so they are not confused with map-mode-specific errors.

### 6.2. Why is the code written this way?

1. `Files.createTempFile(directory,...)` creates a new file **directly on the tested filesystem** without touching real data files.
2. Opens `FileChannel` with **READ and WRITE**; `READ_WRITE_SYNC` requires corresponding read/write permissions.
3. Writes a full 4096 bytes to the file before mapping so region `[0,4096)` exists; the `while (initial.hasRemaining())` loop avoids assuming a single `write` call writes everything.
4. `channel.map(ExtendedMapMode.READ_WRITE_SYNC, 0, size)` is the **actual capability test** of the Java → OS → FS → device path.
5. `mapped.putInt(0,42)` writes into the mapped region.
6. `mapped.force(0,Integer.BYTES)` requests synchronizing the modified range under SYNC mode semantics; does not create a transaction.
7. `try-with-resources` closes the file channel; `finally` deletes the test file.
8. If unsupported, the program **clearly reports UNAVAILABLE** rather than silently switching to `MapMode.READ_WRITE` and printing "SUPPORTED".

**No unintended file deletion:** the program only deletes the **new file it created itself**. If the OS cannot delete a file while still mapped (platforms have varying rules), cleanup may fail and the program reports an error rather than silently leaving the file behind.

### 6.3. Two testing levels, not to be conflated

**Level 1 — capability probe:** whether `map` + `force` succeeds on the **exact file**. The program above tests this level.

**Level 2 — persistence correctness:** whether data **recovers accurately after a crash/power loss**, whether the application handles interrupted/torn writes, and whether metadata/directory entries persist in the proper order. This requires **integration testing and storage design**, which cannot be confirmed merely from `mapped.getInt(0) == 42` right after writing.

Do not induce or test power-loss failures in production environments just to check NVM. Use test systems and controlled persistence verification procedures.

## 7. Without NVM/DAX: use regular mapping for its intended purpose

If the goal is solely **reading/writing large files via memory mapping** rather than requiring persistent-memory SYNC semantics, `FileChannel.MapMode.READ_ONLY` or `READ_WRITE` remains valuable on regular filesystems.

Example **snippet inside a method** when a suitable `FileChannel channel` already exists:

~~~java
MappedByteBuffer regular =
        channel.map(FileChannel.MapMode.READ_WRITE, 0, 4096);

regular.putInt(0, 42);
regular.force();
~~~

The snippet requires importing `java.nio.MappedByteBuffer` and `java.nio.channels.FileChannel`; the file needs a valid region and the channel needs appropriate permissions.

**Warning:** a successful `READ_WRITE` map **does not indicate the file resides on NVM, does not prove DAX, and does not replace `READ_WRITE_SYNC`**. Use it as a fallback **only when application requirements allow standard semantics**; do not automatically switch modes and claim you still achieve NVM persistence guarantees.

For applications with critical data, sometimes **`FileChannel.write + force(true)`**, a transactional database, or a storage library designed for crash recovery is more appropriate. Choose based on real durability, throughput, and data integrity needs.

## 8. Errors and easily misdiagnosed symptoms

| Symptom | What **could** be happening | What to do |
| --- | --- | --- |
| `javac` reports package `jdk.nio.mapmode` does not exist | JDK/runtime lacks the module or modules are misconfigured | Check `java --list-modules`, JDK version, `--add-modules` |
| Compiles cleanly but `map` throws `UnsupportedOperationException` | Mode is unsupported by JVM/provider at runtime | Check OS/JDK implementation; test on target platform if available |
| `map` throws `IOException` or OS error `Operation not supported` | File lacks `MAP_SYNC` support, missing DAX, incompatible mount/driver, or other I/O error | Check filesystem and `S_DAX` of the **specific file**, plus OS logs |
| `FileChannel.open` reports `AccessDeniedException` | Missing directory/file permissions or security policy | Fix permissions following least privilege |
| `channel.map` reports `NonWritableChannelException` | Opened file read-only then used `READ_WRITE_SYNC` | Open channel READ+WRITE and verify file allows writing |
| XFS/ext4 mounted yet SYNC map fails | DAX not active for file or backing lacks support | Inspect `findmnt`, `statx`, kernel/namespace config |
| `FS_XFLAG_DAX` present without `S_DAX` | Advisory flag does not reflect active state | Inspect mount policy, backing storage, file lifecycle |
| File on NVMe SSD and `READ_WRITE` maps cleanly | That is regular mmap through the filesystem | Do not infer `READ_WRITE_SYNC` will work |
| File resides in `/tmp` rather than PMEM directory | Probing the wrong mount, possibly `tmpfs` or another disk | Create probe directly on the target filesystem |
| `/dev/dax0.0` passed as directory | Device DAX differs from FS-DAX directory | Choose the deployment path matching the namespace type |
| `force()` runs without error yet data corrupts after crash | No transactions, incorrect write/metadata ordering | Redesign crash consistency using checksums/WAL/versioning |
| VM sees a virtualized device | Backing/persistence semantics may differ from host | Verify guarantees of the virtualization layer |
| Java `READ_WRITE_SYNC` works in one folder, fails in another | Backing mounts and active DAX states differ | Test on the **exact path** to be deployed |
| Writing mapped buffer then truncating file in another process | Mapping may become inaccessible | Do not arbitrarily truncate/unlink files in active use |

### A note about mapped regions

The `MappedByteBuffer` Javadoc states that a file mapping may remain active until the buffer is GC'd; closing `FileChannel` does not mean the mmap region is immediately unmapped. Do not arbitrarily resize or alter the file concurrently; truncating a file can cause accesses to the mapped region to fail, even if the Java code ran normally earlier.

Applications requiring tight mapping lifecycle management can look at the **Foreign Function & Memory** API stabilized since Java 22, including `FileChannel.map(MapMode,long,long,Arena)` on corresponding JDKs. However, **a different memory management API does not eliminate DAX/OS/hardware requirements**; this Java 17+ lesson continues using `MappedByteBuffer` to ensure compatibility.

## 9. Why does `force()` not equal a durable transaction?

`READ_WRITE_SYNC` is intended to allow the system to flush cache lines associated with persistent memory, unlike the traditional file-device flush path. Still, distinguish:

- **Durability of modified bytes:** requesting that modified data reach storage via the appropriate mechanism.
- **Atomicity:** multiple fields/bytes updating **all together or not at all** — not automatically provided by `force()`.
- **Consistency:** data after power loss remaining in a valid structure — governed by file format and update protocol design.
- **Concurrency:** multiple threads/processes writing to a shared mapped region needing proper synchronization, locks, ordering, and race control.
- **Metadata durability:** file creation, file extension, renames, directory entries, and metadata synchronization have separate OS/FS rules.

For example, suppose you have a header containing `length` and `checksum`. If the two fields are written separately into mapped memory, a crash between the two writes can produce an inconsistent header. Simply calling `force()` once at the end does not turn two writes into an atomic commit.

**Application-level measures:** use a format with versions and checksums; apply a transactional update protocol or WAL/dual-slot/commit markers, define explicit write and flush ordering, and test recovery. When handling critical data, also check power-fail domains and firmware/hardware policies instead of trusting a "persistent" label.

## 10. Operational checklist before choosing `READ_WRITE_SYNC`

- [ ] Verified the **goal truly requires NVM SYNC mapping** rather than regular mmap.
- [ ] Active JVM/JDK has `jdk.nio.mapmode` and `ExtendedMapMode`; not relying on old incubator modules.
- [ ] OS/kernel/JVM implementation supports the mode, especially the `MAP_SYNC`/`MAP_SHARED_VALIDATE` path on Linux.
- [ ] Device/namespace satisfies direct-access and persistence requirements; not treating regular NVMe SSDs as NVDIMMs.
- [ ] File resides on suitable **FS-DAX** if using regular-file mapping; not confused with device DAX.
- [ ] Checked filesystem, mount, and path with `findmnt`/`lsblk` or appropriate tools.
- [ ] Confirmed **file's `S_DAX`/`STATX_ATTR_DAX`**; not just relying on ext4/XFS name or `FS_XFLAG_DAX` flag.
- [ ] Temp file created in the exact target directory, with read/write permissions, sufficient capacity, and valid size.
- [ ] `FileChannel.map(READ_WRITE_SYNC,...)` actually succeeds; not equating compile PASS with runtime PASS.
- [ ] Code handles `UnsupportedOperationException`, `IOException`, and permission/metadata errors.
- [ ] Does not automatically fall back to `READ_WRITE` while still advertising NVM durability.
- [ ] Calls `force()` on the appropriate data range when persistence is needed; handles flush and storage errors.
- [ ] Has a crash-consistency protocol, checksums/transactions, or appropriate recovery mechanism.
- [ ] Tested across restarts/crashes in a controlled environment without risking production data.
- [ ] Clear decision for Windows/macOS/VMs/containers: actual capability or intentional fallback.
- [ ] Logs JDK version, OS/kernel, filesystem, backing device, `S_DAX`, and probe outcome, **without logging secrets**.

## 11. Self-study exercises

1. State three reasons why a non-volatile NVMe SSD alone is insufficient for Java `READ_WRITE_SYNC` to work.
2. Distinguish **FS-DAX** from **Device DAX**. Which type does `Files.createTempFile(dir,...)` require?
3. Inspect `ExtendedMapMode` on your JDK. Which module contains `READ_ONLY_SYNC` and `READ_WRITE_SYNC`? How do they differ from `FileChannel.MapMode.READ_WRITE`?
4. Run `java --list-modules` and compile `NvmCapabilityProbe.java` with `--release 17 --add-modules jdk.nio.mapmode`. If compilation succeeds, what have you proved? What have you not proved?
5. Run the probe on a regular filesystem directory and observe the error. Explain why you must not infer "the entire hardware lacks PMEM support" from a single path.
6. On a Linux server you are authorized to administer, inspect `findmnt -T`, `lsblk`, and `S_DAX` status using `statx`. Why is `FS_XFLAG_DAX` insufficient to conclude a file is in DAX mode?
7. Distinguish the three policies `dax=inode`, `dax=always`, and `dax=never`. Why should mount options not be arbitrarily changed on a live machine?
8. State reasons why a VM or container might not be able to use SYNC mapping even if the host has PMEM.
9. When `map` succeeds, explain why `mapped.getInt(0)==42` immediately after writing is **insufficient** to prove proper data recovery after power loss.
10. Design an intentional experiment using a new file, testing `READ_WRITE_SYNC`, `force()`, unmap/lifecycle, and recovery across a restart in a test environment.
11. Suppose you must run the same application on Linux and Windows. Describe how to clearly report "NVM feature unavailable", handle fallback if business requirements permit, and avoid misreporting capability status.
12. An application stores index + payload on PMEM. Diagram the write/flush/commit ordering to avoid the index pointing to invalid data after a crash.

## 12. Current official documentation

- [Oracle JDK 25 — ExtendedMapMode](https://docs.oracle.com/en/java/javase/25/docs/api/jdk.nio.mapmode/jdk/nio/mapmode/ExtendedMapMode.html): defines both SYNC modes, potential `UnsupportedOperationException`, Linux `MAP_SYNC`/`MAP_SHARED_VALIDATE` notes, and cache-line writeback.
- [Oracle JDK 25 — FileChannel.map](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/channels/FileChannel.html#map(java.nio.channels.FileChannel.MapMode,long,long)): open mode conditions, size, exceptions, and map modes.
- [Oracle JDK 25 — MappedByteBuffer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/MappedByteBuffer.html): `force`, mapped range, impact when a file is truncated.
- [Linux kernel — Direct Access for files](https://docs.kernel.org/filesystems/dax.html): current list of DAX-supporting paths, `FS_XFLAG_DAX`, `S_DAX`, `STATX_ATTR_DAX`, and `dax=inode/always/never`.
- [Linux NVDIMM docs — FS Mount Options](https://nvdimm.docs.kernel.org/fs_mount_options.html): distinguishing advisory flags from regular-file DAX state.
- [Linux NVDIMM docs — Persistent Memory](https://nvdimm.docs.kernel.org/): distinguishing filesystem DAX, device DAX, and persistent memory namespaces.
- [OpenJDK JEP 352 — Non-Volatile Mapped Byte Buffers](https://openjdk.org/jeps/352): context for introducing non-volatile memory mapping in JDK 14.

**Key takeaway:** for Java to map **NVM using `READ_WRITE_SYNC`**, **having the right API is necessary but not sufficient**. You must have **compatible device/backing, kernel and OS support, a filesystem/file genuinely using DAX, and proper permissions and channel options**, and then **test `map` + `force` on the actual deployment path**. If any link in the chain is missing, report "unavailable" clearly and fall back only when the data contract allows it.