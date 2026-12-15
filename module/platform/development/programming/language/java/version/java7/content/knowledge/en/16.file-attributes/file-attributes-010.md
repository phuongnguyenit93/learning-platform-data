# `FileStore` and Checking Available Space in Java

## 1. The Problem: Where Will the Application Write Data and How Much Room Remains?

A service handling uploads, report exports, backups, or archive extraction often needs to know **how much space remains where the destination file will be stored**. Calling only `Files.size(file)` tells you the logical length of one file, not how many bytes remain on the drive. Measuring space at the program's working directory can measure the wrong volume if the target directory sits on another mount or drive.

Java NIO.2 provides `java.nio.file.FileStore`, introduced in Java 7 and **still supported today**. It represents a storage area defined by a file-system provider: a partition, volume, storage pool, file system, or abstract storage device/region.

How to obtain the file store containing the destination directory:

```java
import java.nio.file.Files;
import java.nio.file.FileStore;
import java.nio.file.Path;

// destinationDirectory already exists and the application has access permission.
Path destinationDirectory = Path.of("data", "uploads");
FileStore store = Files.getFileStore(destinationDirectory);
```

This is **illustrative inside a method** with `IOException` handling. It is not a standalone program. `Path.of(...)` dates from Java 11; the complete example in this lesson uses **JDK 17+**.

You can then query:

```java
long totalBytes = store.getTotalSpace();
long unallocatedBytes = store.getUnallocatedSpace();
long usableBytes = store.getUsableSpace();
boolean readOnly = store.isReadOnly();
```

The three capacity values are `long` measured in **bytes**; capacity methods can throw `IOException`.

**Key takeaway to remember immediately:** `FileStore.getUsableSpace()` is only an **estimate/hint at read time**—it does not reserve space. Even when the system reports plenty of room, creating files, writing, flushing, closing streams, and publishing results can still fail due to I/O, quotas, or concurrent modifications. You must handle those real errors.

## 2. Three Important Capacity Metrics

### 2.1. `getTotalSpace()` — Total Capacity

```java
long total = store.getTotalSpace();
```

This is the total capacity of the **file store** reported by the provider. It is not free space and not the size of the file at the inspected path.

If total bytes exceed `Long.MAX_VALUE`, the Java 17 API specifies returning `Long.MAX_VALUE`. Do not assume a `long` measures virtually unlimited storage with absolute exactness.

### 2.2. `getUnallocatedSpace()` — Unallocated Bytes

```java
long unallocated = store.getUnallocatedSpace();
```

This figure reflects **unallocated** bytes in the file store as interpreted by the provider. It is not necessarily the number of bytes the Java process is permitted to use. For instance, the system may reserve space or enforce per-account quotas.

Per the Java API, the value is a **hint**, not a guarantee those bytes can be used in the future. I/O outside the JVM can immediately invalidate the measurement.

### 2.3. `getUsableSpace()` — Bytes Available to the JVM

```java
long usable = store.getUsableSpace();
```

This method is documented as the number of bytes available to the **current JVM** on the file store. When checking **whether a destination can likely accommodate a write operation**, this is usually the metric to inspect first.

However:

- `usable` is not a contract that that exact byte count can definitely be written.
- It can change instantly due to other threads, other processes, quotas, network file systems, or I/O activity.
- It does not confirm whether a specific directory allows creating files.
- It does not fully reflect allocation requirements, block overhead, and metadata.
- It does not replace application-managed quotas across multiple users.

### 2.4. Comparison Table

| API | Information Returned | Use For | Limitations |
| --- | --- | --- | --- |
| `store.getTotalSpace()` | Total file-store bytes | Capacity dashboards | Not free space |
| `store.getUnallocatedSpace()` | Unallocated bytes | File-system monitoring | Not guaranteed usable by JVM |
| `store.getUsableSpace()` | Bytes reported usable by JVM | Preliminary warnings/checks | Does not guarantee I/O success |
| `Files.size(path)` | Logical length of one file | Estimating source payload | Not volume capacity |
| `store.isReadOnly()` | Whether file store is read-only | Checking write-blocking condition | Does not mean all directories are writable |
| `Files.isWritable(path)` | Signal of write permission at current path | Preliminary permission check | Does not guarantee next write succeeds |

**Do not automatically assume `total = used + usable`.** `usable` may be smaller than `unallocated` due to reserved space, permissions, or quotas; storage systems with compression, snapshots, and thin provisioning also calculate space differently. Nor does the API promise these values form an atomic snapshot taken at the exact same instant.

## 3. Selecting the Right `FileStore` for the Destination Path

### 3.1. File Does Not Exist Yet: Measure the Parent Directory

`Files.getFileStore(path)` takes a `Path` to an entry whose containing file store needs to be identified. If the destination file **does not exist yet**, calling it directly with the new filename can throw `NoSuchFileException` or `IOException`.

```java
Path target = Path.of("data", "uploads", "new-report.zip");

// Do not query a file that has not been created yet:
// FileStore store = Files.getFileStore(target);

Path existingParent = target.getParent();
FileStore store = Files.getFileStore(existingParent);
```

Precondition: `existingParent` actually exists, has been verified within an allowed area, and is accessible. For a bare filename path, `getParent()` can return `null`; in that case resolve the destination directory explicitly.

If directory structure must be created, `Files.createDirectories(parent)` is a separate I/O operation that can fail; never run it on untrusted input without root containment and authorization checks.

### 3.2. Measure Where Writing Actually Occurs, Not Where It Starts

A system may run from drive A while writing to drive B or a network share. Example:

```java
FileStore sourceStore = Files.getFileStore(sourceFile);
FileStore destinationStore = Files.getFileStore(destinationDirectory);
```

When deciding if a copy has enough room, inspect `destinationStore.getUsableSpace()`. Source space says nothing about whether the destination has enough room.

An upload pipeline can also have **two write locations**:

```text
HTTP stream
   |
   v
Staging temp on volume A
   |
   v
Final output on volume B
```

Both volumes may need separate checks and error handling. `Files.createTempFile(...)` without a directory argument creates files in the default temp area, which may be **on a different file store from the destination**. If staging should sit near the destination, use `Files.createTempFile(destinationDirectory, prefix, suffix)`.

### 3.3. Mount Points and Symbolic Links

On systems with separate mounts under a directory, two paths sharing a string prefix do not necessarily reside on the same volume. Symbolic links can also cross into different file systems.

`Files.getFileStore` resolves according to the provider and real path; if the application changes mounts, swaps files, or moves paths, previously held store info may no longer apply. Per the docs, behavior of a retained `FileStore` after the associated path is deleted or moved to another store is **implementation-dependent**.

Never cache a `usable` count from service startup to make decisions hours later.

## 4. Computing Reserve Headroom Without Overflow

A write operation typically needs more than just payload bytes: there may be metadata, block allocation, staging, temp files, or index structures. Applications can define `reserveBytes` by policy to avoid consuming all remaining space.

Conceptual policy example:

```text
usable  = 1,000 bytes
payload =   800 bytes
reserve =   100 bytes
=> Can proceed per hint: 800 + 100 <= 1000

usable  = 1,000 bytes
payload =   950 bytes
reserve =   100 bytes
=> Warn or reject early: exceeds reserve headroom
```

Use `long` rather than `int`. Do not check using:

```java
return usable >= payload + reserve;
```

because `payload + reserve` can **overflow `long`**, yielding a wrong result.

Overflow-safe version avoiding risky addition:

```java
static boolean hasHeadroom(
        long usable, long payload, long reserve) {
    return usable >= 0
            && payload >= 0
            && reserve >= 0
            && reserve <= usable
            && payload <= usable - reserve;
}
```

Guards:

1. All three parameters are non-negative.
2. `reserve` does not exceed `usable` before subtraction.
3. `payload` does not exceed the remaining headroom.

This method returns only an **arithmetic capacity-policy decision**. It does not reserve real space, prove write permissions, or account for all overhead. Names like `probablyEnoughSpace` or `hasHeadroom` are better than `willWriteSuccessfully`.

### 4.1. Arithmetic Boundary Cases

| `usable` | `payload` | `reserve` | Result |
| ---: | ---: | ---: | --- |
| 1,000 | 800 | 100 | `true` |
| 1,000 | 950 | 100 | `false` |
| 1,000 | 900 | 100 | `true` |
| 1,000 | 901 | 100 | `false` |
| 0 | 0 | 0 | `true` — arithmetic only, no write guarantee |
| 0 | 1 | 0 | `false` |
| 1,000 | -1 | 0 | `false` |
| `Long.MAX_VALUE` | `Long.MAX_VALUE` | 1 | `false`, no overflow |

If a payload spans multiple files, sum `Files.size` values with `Math.addExact` or overflow-safe accumulation. Never cast sizes down to `int` before summing.

### 4.2. Unknown File Size Up Front

HTTP uploads or archive extractions may not know total bytes to be written in advance. Do not treat `payload=0` as “proof of enough space”. Enforce byte limits **while reading/writing**, enforce quotas, and clean up staging if thresholds are exceeded.

For compressed archives, the archive size **is not** the extracted size; applications must bound both total extracted bytes and entry counts per security policy.

## 5. `isReadOnly` and `Files.isWritable`: Complementary, Not Substitutes for Writing

```java
boolean readOnly = store.isReadOnly();
boolean writableDirectory =
        Files.isWritable(destinationDirectory);
```

- `isReadOnly() == true` means the file store does not support write/modification operations. It is a strong signal to stop before writing.
- `isReadOnly() == false` **does not** mean every directory on the volume is writable.
- `Files.isWritable(directory)` probes accessibility at call time per provider capabilities; permissions and file-system state can change right afterward.
- Neither guarantees sufficient quota remains.

An early-blocking check:

```java
if (store.isReadOnly()
        || !Files.isWritable(destinationDirectory)) {
    throw new IOException("Destination is not writable");
}
```

This is **illustrative** inside a method importing `IOException` with existing variables. Afterward, you must still handle errors during actual `Files.newOutputStream`, `Files.copy`, `Files.move`, or `Files.write`.

**Never use `Files.isWritable` as a complete authorization mechanism.** For untrusted paths, applications must also evaluate roots, symlinks, path traversal, and user privileges per system model.

## 6. What Else Does `FileStore` Expose Besides Space?

### 6.1. `name()`, `type()`

```java
String name = store.name();
String type = store.type();
```

Both strings have formats **dependent on the file-system provider** and OS. They suit diagnostics, not capacity decisions. Do not assume every Windows volume returns the same `type()` or a `name()` formatted uniformly by drive letter.

### 6.2. `supportsFileAttributeView(...)`

```java
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.PosixFileAttributeView;

boolean basic = store.supportsFileAttributeView(
        BasicFileAttributeView.class);
boolean posix = store.supportsFileAttributeView(
        PosixFileAttributeView.class);
```

Per the Java API, `BasicFileAttributeView` is always supported by this method. `PosixFileAttributeView`, `DosFileAttributeView`, `AclFileAttributeView`, and other views may or may not exist depending on the provider. View support does not mean the caller has privilege to modify all attributes.

For network file stores, the default provider also may not guarantee accurate attribute-view checks in all cases (per the API note). This is a **feature check**, not a free-space check.

### 6.3. `getBlockSize()`

`getBlockSize()` dates from Java 10. It returns bytes per block if supported by the provider, or throws `UnsupportedOperationException` or `IOException`.

```java
try {
    long blockSize = store.getBlockSize();
    System.out.println(blockSize);
} catch (UnsupportedOperationException notAvailable) {
    // No block-size figure from this provider.
}
```

This snippet must sit inside a method handling `IOException`. Using `getBlockSize` is not mandatory for basic preflight checks. Knowing block size also does not give an application the ability to **reserve** blocks.

### 6.4. `getAttribute(String)`

`FileStore.getAttribute` supports certain provider-specific metadata in `view-name:attribute-name` form when offered by the provider. There is no universal list of extended attribute names across all file stores. For specialized attributes, verify support and handle `UnsupportedOperationException`/`IOException` instead of assuming ZFS, NTFS, ZIP, and network storage behave identically.

### 6.5. `getFileStores()` vs. `getFileStore(path)`

```java
for (FileStore s : FileSystems.getDefault().getFileStores()) {
    System.out.println(s.name() + " " + s.type());
}
```

This is **illustrative** requiring imports `java.nio.file.FileSystems` and `FileStore`. This method enumerates stores advertised by the default file system, not “returns the destination path's store first”.

Never use `getFileStores().iterator().next()` to decide where to write; applications need **`Files.getFileStore(destinationDirectory)`**. Store counts and order must not be assumed identical across environments.

## 7. Converting Bytes, MiB, GiB, and Percentages

`FileStore` returns bytes. Distinguish:

- `1 MB = 1,000,000 bytes` and `1 GB = 1,000,000,000 bytes` (decimal).
- `1 MiB = 1,048,576 bytes` and `1 GiB = 1,073,741,824 bytes` (binary).

Displaying GiB:

```java
double gib = usableBytes / (1024.0 * 1024 * 1024);
System.out.printf(
        java.util.Locale.ROOT, "%.2f GiB%n", gib);
```

This is an illustrative snippet where `usableBytes` is already declared. Using `Locale.ROOT` keeps number formatting consistent across locales in structured logs.

**Policy calculations should keep raw `long` bytes**, rather than comparing rounded GiB values. Computing usage percentage:

```java
if (totalBytes > 0) {
    double usedPct =
            100.0 * (totalBytes - unallocatedBytes) / totalBytes;
    System.out.printf(
            java.util.Locale.ROOT, "%.1f%%%n", usedPct);
}
```

This is only a descriptive metric from provider-reported numbers; do not treat it as exact physical usage on sparse files, snapshots, or deduplicating storage. Avoid dividing when `totalBytes == 0`.

## 8. Standalone Runnable Java 17+ Example

The following example uses an **isolated temporary workspace**. The program creates a 7-byte source file, measures `FileStore` at the **destination directory**, tests arithmetic boundary cases using simulated figures, then actually copies and verifies contents. Finally it deletes only the workspace it created, never user directories.

To keep stdout easy to verify across machines, the example does not print actual GB figures. One line reflects live capacity `live.hasRoomForSeven`; that line's value can vary by machine or time.

Create **`FileStoreCapacityDemo.java`**:

```java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.nio.file.attribute.BasicFileAttributeView;
import java.util.Arrays;

public final class FileStoreCapacityDemo {
    static boolean hasHeadroom(long usable, long payload, long reserve) {
        return usable >= 0
                && payload >= 0
                && reserve >= 0
                && reserve <= usable
                && payload <= usable - reserve;
    }

    static void check(boolean ok, String label) {
        if (!ok) throw new AssertionError(label);
    }

    static void deleteTree(Path root) throws IOException {
        Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
            @Override
            public FileVisitResult visitFile(
                    Path file, java.nio.file.attribute.BasicFileAttributes attrs)
                    throws IOException {
                Files.delete(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException cause) throws IOException {
                if (cause != null) throw cause;
                Files.delete(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }

    public static void main(String[] args) throws IOException {
        Path work = Files.createTempDirectory("file-store-lesson-");
        try {
            Path sourceDir = Files.createDirectory(
                    work.resolve("source"));
            Path destinationDir = Files.createDirectory(
                    work.resolve("destination"));
            Path source = sourceDir.resolve("payload.bin");

            byte[] payload =
                    "storage".getBytes(StandardCharsets.UTF_8);
            Files.write(source, payload);

            FileStore store = Files.getFileStore(destinationDir);
            long total = store.getTotalSpace();
            long unallocated = store.getUnallocatedSpace();
            long usable = store.getUsableSpace();

            boolean nonNegative =
                    total >= 0 && unallocated >= 0 && usable >= 0;
            boolean basic = store.supportsFileAttributeView(
                    BasicFileAttributeView.class);

            System.out.println(
                    "store.metricsNonNegative=" + nonNegative);
            System.out.println("store.basicView=" + basic);
            System.out.println("source.bytes=" + Files.size(source));
            System.out.println(
                    "policy.allow=" + hasHeadroom(1_000, 800, 100));
            System.out.println(
                    "policy.rejectReserve=" +
                    !hasHeadroom(1_000, 950, 100));
            System.out.println(
                    "policy.rejectOverflow=" +
                    !hasHeadroom(Long.MAX_VALUE, Long.MAX_VALUE, 1));
            System.out.println(
                    "policy.rejectNegative=" +
                    !hasHeadroom(1_000, -1, 0));
            System.out.println(
                    "live.hasRoomForSeven=" + hasHeadroom(usable, 7, 0));

            Path copy = destinationDir.resolve("payload.bin");
            Files.copy(source, copy);

            boolean copied = Arrays.equals(
                    payload, Files.readAllBytes(copy));
            System.out.println("copy.bytesEqual=" + copied);

            check(nonNegative && basic && Files.size(source) == 7
                    && hasHeadroom(1_000, 800, 100)
                    && !hasHeadroom(1_000, 950, 100)
                    && !hasHeadroom(Long.MAX_VALUE, Long.MAX_VALUE, 1)
                    && !hasHeadroom(1_000, -1, 0)
                    && copied, "file-store checks");
            System.out.println("checks=PASS");
        } finally {
            deleteTree(work);
        }
        System.out.println(
                "workspace.cleaned=" + !Files.exists(work));
    }
}
```

Compile and run with JDK 17+:

```bash
javac -encoding UTF-8 FileStoreCapacityDemo.java
java FileStoreCapacityDemo
```

**Actual output verified with `javac` and `java` (exit code 0):**

```text
store.metricsNonNegative=true
store.basicView=true
source.bytes=7
policy.allow=true
policy.rejectReserve=true
policy.rejectOverflow=true
policy.rejectNegative=true
live.hasRoomForSeven=true
copy.bytesEqual=true
checks=PASS
workspace.cleaned=true
```

#### Explaining Each Result

- `store.metricsNonNegative=true`: returned capacity metrics are non-negative in this test run.
- `store.basicView=true`: the basic attribute view is advertised as supported.
- `source.bytes=7`: `payload.bin` holds the exact 7 bytes of UTF-8 encoded ASCII `"storage"`.
- `policy.allow=true`: requesting 800 bytes with a 100-byte reserve is allowed when simulated `usable` is 1,000.
- `policy.rejectReserve=true`: 950 payload + 100 reserve exceeds 1,000 usable.
- `policy.rejectOverflow=true`: the `Long.MAX_VALUE` branch is rejected properly without overflow.
- `policy.rejectNegative=true`: negative payloads are rejected.
- `live.hasRoomForSeven=true`: **only the test machine's observation**, which could be `false` elsewhere; the program **does not assert this line must be true**.
- `copy.bytesEqual=true`: the copy contains identical bytes in the test.
- `checks=PASS` and `workspace.cleaned=true`: logic assertions passed and the workspace was cleaned up.

**What the example does not guarantee:** It does not verify ACL/owner/permissions on the copy, does not simulate real disk exhaustion, does not guarantee `getUsableSpace` accurately predicts larger writes, and does not prove every file-system provider offers identical capabilities.

## 9. Designing Production Preflight Checks Before Uploads or Copies

A reasonable sequence:

```text
Validate input and write permissions
       |
Select an application-owned staging directory
       |
Files.getFileStore(stagingDirectory)
       |
Read isReadOnly, getUsableSpace, and apply reserve/quota
       |
Insufficient -> notify, reject early, or pick another location
Looks enough -> write with bounded controls
       |
Close streams/channels and check results
       |
Verify bytes, size, checksum per requirements
       |
Publish complete result; clean up failed staging
```

An illustrative helper:

```java
static boolean probablyEnough(
        Path existingTargetDirectory,
        long expectedPayloadBytes,
        long reserveBytes) throws IOException {
    if (expectedPayloadBytes < 0 || reserveBytes < 0) {
        throw new IllegalArgumentException("Negative capacity");
    }

    FileStore store = Files.getFileStore(existingTargetDirectory);
    if (store.isReadOnly()) {
        return false;
    }

    return hasHeadroom(
            store.getUsableSpace(), expectedPayloadBytes, reserveBytes);
}
```

This is an **illustrative method inside a class** that has `hasHeadroom` and imports `FileStore`, `Files`, `Path`, `IOException`. It creates no paths and performs no I/O to reserve space; every `true` result must still be followed by real write error handling.

### 9.1. Staging and Atomicity

`Files.copy` is not an atomic operation. If copying is interrupted, the target can exist with incomplete content. Some systems should copy into isolated staging, verify, and only then publish.

`Files.move(staging, target, StandardCopyOption.ATOMIC_MOVE)` is possible only when supported by the provider and permitted by file-system conditions; it can throw `AtomicMoveNotSupportedException`. `ATOMIC_MOVE` does not guarantee all forms of data durability/snapshots and does not make `Files.copy` atomic.

### 9.2. Handling Actual Out-of-Space Conditions

Even when preflight succeeds, writing can throw `IOException` or a provider-specific subclass. The application must:

- Stop writing and never publish a partial file.
- Preserve the original exception for diagnostics.
- Clean up **only staging owned by that job**.
- If cleanup fails, log or attach a suppressed exception appropriately.
- Update metrics/alerts instead of retrying indefinitely.
- Never attempt to “free space” by deleting other directories outside its ownership.

Never try creating a huge file just to probe whether the disk has enough room: that wastes I/O and risks harming other users' data.

## 10. Quotas, Concurrency, and TOCTOU

**TOCTOU** (*time of check to time of use*) means conditions change between checking and using. For example:

```text
T0: getUsableSpace() -> 100 MiB
T1: another process writes 90 MiB
T2: application attempts to write 50 MiB
```

Even though T0 showed enough room, at T2 the write can fail. Two concurrent requests reading `usable` can both pass preflight and contend for the same free space.

Application-level solutions include internal quotas/reservations across jobs and byte limits while writing. Even so, those **do not reserve space against external processes**. When true snapshots or transactions are needed, storage-specific mechanisms are required.

For multi-tenant services, `getUsableSpace()` does not replace per-user/organization business quotas. Business quotas must also track active jobs, reserved space, and reclamation policies.

## 11. Cross-Platform Limitations

### 11.1. Local Disks and Network File Systems

Network shares may report capacity from a remote server, use caching, or disconnect. Values can fluctuate and providers can throw errors. Never extrapolate guarantees for all storage from a single local-disk test.

### 11.2. ZIP and Virtual File Systems

A ZIP file system has a storage model distinct from the file system holding the outer archive itself. Do not assume every virtual `FileStore` reports bytes matching the backing store's physical free space.

### 11.3. Mounts, Permissions, and Symlinks

If a directory contains symlinks, mount aliases, or is altered during operations, `Path.normalize()` only cleans **name syntax**, without resolving real storage paths. Never use `Files.getFileStore` as an authorization checker; protect inputs, access permissions, allowed roots, and race risks.

### 11.4. Read-Only File Systems and Attribute Capabilities

When `isReadOnly()==true`, do not try to write or assume `usable > 0` means writing is possible. When `supportsFileAttributeView("posix")==false`, POSIX attributes cannot be used as if supported. Capacity numbers and attribute-view capabilities must be understood independently.

## 12. Performance, Observability, and Alerting

`FileStore` is useful for monitoring and alerting on low disk space. Sample application metrics to export:

- `filestore_total_bytes`.
- `filestore_unallocated_bytes`.
- `filestore_usable_bytes`.
- `filestore_read_only`.
- `app_reserved_bytes` if the application implements its own reservation tracking.
- `write_failed_total` and `staging_cleanup_failed_total`.

These are **application-defined** metric names, not automatic JVM metrics. When collecting them, include timestamps/volume identifiers and avoid exposing sensitive paths. On network file systems, polling too frequently can add overhead or fail.

Thresholds can be based on **usable GiB**, **utilization percentage**, or burn rate. 10% free on a huge volume differs vastly from 10% free on a tiny volume. Combine absolute and percentage thresholds when business logic calls for it.

## 13. Common Pitfalls

| Mistake | Why Is It Wrong? | Fix |
| --- | --- | --- |
| Using `getTotalSpace` to see how much room remains | Total is not free space | Consult `getUsableSpace` |
| Using `getUnallocatedSpace` instead of usable | Unallocated bytes may be unusable by JVM | Account for quotas and reserved space |
| Getting the store of the working directory | Target may be on another volume | `Files.getFileStore(targetParent)` |
| Getting the store of a nonexistent new file | May throw `IOException` | Query the existing target directory |
| Assuming `usable >= size` guarantees success | TOCTOU, quotas, I/O, and permissions | Always handle real write errors |
| Writing `payload + reserve` unguarded | Can overflow `long` | Compare `payload <= usable - reserve` with guards |
| Using `int` for byte capacities | Overflows on large volumes | Use `long` |
| Confusing GB and GiB | Mismatched unit reporting | Label units according to divisor |
| Measuring only at startup | Snapshots quickly go stale | Measure closer to the operation |
| Assuming `isReadOnly()==false` means every path is writable | Per-directory permissions differ | Check further and handle I/O |
| Measuring only publish destination, ignoring staging | Staging may sit on a different volume | Measure every real write location |
| Taking the first element of `getFileStores()` | Unrelated to the target | `Files.getFileStore(path)` |
| Relying on OS quotas as tenant quotas | Does not handle concurrent app use cases | Track application-level quotas |
| Leaving partial files unhandled | Space leaks, corrupt files | Use staging and cleanup |
| Testing by filling a shared disk | Can harm the environment | Use arithmetic fakes or isolated quota sandboxes |

## 14. Proper Testing for This Topic

### 14.1. Unit Tests for `hasHeadroom`

Test `(usable, payload, reserve)` combinations such as `(1000,800,100)`, `(1000,950,100)`, `(0,1,0)`, `(0,0,0)`, negative values, and `Long.MAX_VALUE`. These are **pure arithmetic tests** runnable on any machine without creating real files.

### 14.2. Integration Tests with a Real `FileStore`

Verify:

- `FileStore` of an existing directory queries successfully.
- A nonexistent target file can fail; logic uses its parent.
- Returned metrics satisfy API type and range contracts.
- Small files can be created/copied in a temp workspace.
- Read-only, low-quota, or permission-denied cases in a managed test environment.
- Target location differing from working directory, and staging differing from target.
- Virtual/network providers if actually supported by the product.
- I/O errors during writing are still handled even when preflight reported “enough room”.

Never test by asserting `getUsableSpace() == a_fixed_GiB_number`, because available space constantly changes. Nor should you fill up a user's disk to simulate errors; use isolated test file systems or quota sandboxes.

## 15. Self-Check Questions

**Q1.** Does `FileStore` represent a file or a storage region?  
**Answer:** A provider-defined storage region.

**Q2.** How do the three space methods differ?  
**Answer:** `getTotalSpace` is total; `getUnallocatedSpace` is unallocated bytes; `getUsableSpace` is bytes reported usable by the JVM.

**Q3.** Should you measure `getUsableSpace` on the source drive before copying to a destination drive?  
**Answer:** No. Measure where data will be written, typically the destination directory.

**Q4.** When the target file does not exist yet, where do you obtain the `FileStore`?  
**Answer:** The existing destination parent directory, after verifying the path and access permissions.

**Q5.** Does `getUsableSpace` returning enough bytes mean file creation is guaranteed?  
**Answer:** No. It is only a hint and does not reserve space; every write must still handle `IOException`.

**Q6.** Why can checking `payload+reserve` fail?  
**Answer:** `long` overflow; use guarded subtraction or overflow-safe arithmetic.

**Q7.** Does `isReadOnly()==false` prove a path is writable?  
**Answer:** No. Directory/file permissions and I/O state must be checked separately.

**Q8.** Why might a program running in a container report different capacity from the host?  
**Answer:** File stores, mounts, quotas, and providers visible inside the container can differ from the host; do not extrapolate from host to application path.

**Q9.** Does the size of a compressed archive tell you the bytes needed to extract it?  
**Answer:** No. Enforce separate limits/estimates for decompressed contents.

**Q10.** Does measuring enough space replace staging cleanup?  
**Answer:** No. File copying can still fail mid-way and leave incomplete data behind.

## 16. Project Application Checklist

- [ ] Identified the exact **directory that will hold the data** and verified it exists.
- [ ] Used `Files.getFileStore(destinationDirectory)` rather than picking an arbitrary store.
- [ ] Distinguished `total`, `unallocated`, `usable`, and file size.
- [ ] Treated `usable` as a hint, never a guarantee.
- [ ] Handled `IOException` on both queries and actual write operations.
- [ ] Accounted for quotas, reserve headroom, and allocation overhead.
- [ ] Computed in `long` bytes with overflow/negative checks.
- [ ] Avoided using rounded GiB figures for policy decisions.
- [ ] Considered `isReadOnly`, permissions, and mounts/symlinks.
- [ ] Measured staging if it resides on a different volume from publishing.
- [ ] Enforced byte limits on unknown-size uploads/extractions.
- [ ] Defined policies for concurrent requests and changing data.
- [ ] Implemented staging, verification, publishing, and cleanup on failed copies.
- [ ] Tested with arithmetic unit tests plus real-provider integration tests.
- [ ] Timestamped metrics/alerts, distinguishing hints from write failures.

## 17. Conclusion and Current Standard References

**`FileStore` lets an application inspect information about the storage region behind a path.** Among its methods, `getUsableSpace()` is best suited for a **preliminary writability capacity check**, while `getTotalSpace()` and `getUnallocatedSpace()` support capacity monitoring. All measurements can change immediately after being read.

Sound design measures on the **existing destination directory**, handles reserves/quotas without arithmetic overflow, and performs I/O with thorough error handling. Never rely on a single free-space figure as a guarantee from the operating system.

Current Oracle JDK documentation:

- [Java SE 17 — `java.nio.file.FileStore`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileStore.html): `getTotalSpace`, `getUnallocatedSpace`, `getUsableSpace`, `isReadOnly`, `getBlockSize`, attribute views.
- [Java SE 17 — `Files.getFileStore(Path)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html#getFileStore(java.nio.file.Path)): identifying the store of a path.
- [Java SE 17 — `java.nio.file.Files`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html): `size`, `isWritable`, `copy`, `createTempDirectory`, and I/O operations.
- [Java SE 17 — `FileSystem`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html): `getFileStores` and file-system providers.
- [Java SE 17 — `BasicFileAttributeView`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributeView.html): basic file attributes.