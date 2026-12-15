# Distinguishing Total, Unallocated, and Usable Space of `FileStore` (Modern Java)

## 1. Problem: Three Metrics with the Same Unit but Different Meanings

When implementing uploads, report exports, backups, logging, or file saving in Java, we often want to know "how much space does the disk have left?". That question actually has **at least three different meanings**:

1. **Total capacity of the storage store**: how large is the storage store overall?
2. **Unallocated (free) space**: how many bytes are unallocated in the store?
3. **Space usable by the JVM**: how many bytes is the running JVM reported as able to use for writing new data?

Java NIO.2 provides `java.nio.file.FileStore` and three corresponding methods:

```java
long total       = store.getTotalSpace();
long unallocated = store.getUnallocatedSpace();
long usable      = store.getUsableSpace();
```

This is an illustrative snippet inside a method that already has a `FileStore store` variable and handles `IOException`. **All three return byte counts as `long`**, yet they must not be used interchangeably.

Hypothetical example, **not actual figures from the learner's machine**:

| Metric | Hypothetical Space | Meaning |
| --- | ---: | --- |
| `getTotalSpace()` | 100 GiB | Scale of the file store |
| `getUnallocatedSpace()` | 40 GiB | Unallocated bytes according to the file store |
| `getUsableSpace()` | 25 GiB | Bytes currently reported usable by the JVM |
| `total - unallocated` | 60 GiB | **Estimate** of allocated portion |
| `unallocated - usable` | 15 GiB | Difference between unallocated and JVM-usable at measurement time |

In the example, **40 GiB unallocated does not mean the JVM can write 40 GiB**. Part of the space may be subject to access restrictions, system reservations, quotas, or file-system provider constraints. Nor should the entire **15 GiB difference** be attributed to a single cause without file system details.

**Important takeaway:** `getUsableSpace()` returns a **hint at the time of inspection**, **not a guarantee** that the next write operation will succeed.

### Place in Java 10

`FileStore` and these three space measurements have existed since **Java 7** (NIO.2); they are **not** new APIs introduced specifically in Java 10. In Java 10, `FileStore` gained `getBlockSize()`; the three methods `getTotalSpace`, `getUnallocatedSpace`, and `getUsableSpace` remain valid in modern Java. This lesson uses current semantics rather than presenting them as features introduced solely in Java 10.

## 2. Learning Objectives

After this lesson, you will be able to:

- Explain the exact meaning of the three FileStore metrics.
- Retrieve the right file store from a `Path` using `Files.getFileStore(path)`.
- Compute an **estimate** of allocated space using `total - unallocated` and understand the calculation's limits.
- Distinguish the unallocated portion from the JVM-usable portion, including cases restricted by quotas/permissions/reserved space.
- Know why `getUsableSpace()` cannot replace handling `IOException` when writing files.
- Understand that the metrics are **not necessarily measured at the exact same instant** and do not form an atomic snapshot.
- Convert bytes to GiB/GB, compute percentages, and avoid `int` overflow, integer division, and arithmetic overflow bugs.
- Use `FileStore.isReadOnly()` within its proper scope without assuming `false` guarantees writing a file will succeed.
- Avoid confusing file store capacity with `Files.size(file)`, RAM, or Java heap.
- Write a Java 17+ program containing a **deterministic simulation with fixed stdout** and an **optional real-system inspection**.
- Design pre-upload/backup checks as advisory hints while still handling real I/O errors.
- Recognize when numbers can differ due to mount points, quotas, networks, cloud storage, and file-system providers.

## 3. What Does `FileStore` Represent?

`FileStore` is an abstract representation of where files are stored. Per the Java API, it can be:

- A storage device or partition/volume.
- A storage pool or a specific file system.
- Network storage or an implementation-defined storage mechanism.
- A file store provided by a custom `FileSystemProvider`.

A `FileStore` **does not necessarily equal a physical disk**. For example, a partition, logical volume, mount point, or virtualized environment may represent storage differently from the "hard drive" concept visible to end users.

### Obtaining FileStore from a Path

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.FileStore;

Path directory = Path.of(".").toAbsolutePath();

FileStore store = Files.getFileStore(directory);

System.out.println(store.name());
System.out.println(store.type());
```

This is a code snippet placed in a method declaring or handling `IOException`. Because `"."` is normally an existing working directory, it works well for examples reading a file store without creating a new file.

- `store.name()`: file store name, system/provider-dependent.
- `store.type()`: file store type, also implementation-dependent, such as format or storage type.
- `store.isReadOnly()`: indicates whether the file store is declared read-only.
- `Files.getFileStore(directory)`: retrieves the file store where **that path** resides.

**Do not compare file store name or type against a fixed literal** across all OSes, and do not assert the file store name is always `C:` or `/dev/...`.

### What About Non-Existent Paths?

For an upload file **about to be created**, inspect the file store of the **existing destination directory**:

```java
Path targetDirectory = Path.of("data").toAbsolutePath();
// Ensure "data" exists and is accessible before calling:
FileStore store = Files.getFileStore(targetDirectory);
```

This is only an illustrative snippet; if `data` does not exist, the call may fail. Do not create a dummy target file beforehand just to query the file store unless necessary. If there is a mount point in the directory tree, the file store of `"."` may **differ** from the file store of the actual upload directory.

## 4. `getTotalSpace()`: Total Capacity of the File Store

Signature:

```java
public abstract long getTotalSpace() throws IOException
```

API contract: returns the **size of the file store, in bytes**.

Hypothetical example:

```text
File store has 100 GiB total.
getTotalSpace() = 100 × 1024³
                = 107374182400 bytes
```

This is the capacity of the **entire file store per the provider**, not the sum of bytes of files inside one directory or the remaining writable capacity.

What `getTotalSpace()` **does not mean**:

- Not "free space".
- Not "extra space the JVM is allowed to use".
- Not the size of a single file (`Files.size(path)`).
- Not JVM RAM or heap size.
- Not necessarily the physical capacity of a device: logical volumes/storage pools may report differently.

The API specifies that if the size exceeds `Long.MAX_VALUE`, the result saturates at `Long.MAX_VALUE`. Therefore, do not assume every `long` result is an unboundedly exact number for extremely large storage systems.

### Is Total Always Fixed Forever?

Do not assume so. Volume, storage pool, or quota capacity can change due to volume expansion/shrinking, configuration changes, or provider behavior. When a dashboard needs fresh metrics, re-query rather than keeping a `total` captured at startup for the entire system lifecycle.

## 5. `getUnallocatedSpace()`: Unallocated Capacity

Signature:

```java
public abstract long getUnallocatedSpace() throws IOException
```

API contract: returns the **number of unallocated bytes in the file store**. This generally corresponds to the idea of "free space" at the file store level, yet is not guaranteed to match "bytes the JVM can currently write".

Hypothetical example:

```text
Total:                100 GiB
Unallocated:           40 GiB

Estimated allocated:  100 - 40 = 60 GiB
```

Under normal conditions, you can compute:

```java
long allocatedEstimate =
        store.getTotalSpace() - store.getUnallocatedSpace();
```

**The variable should be named `allocatedEstimate` or `usedEstimate`**, and should not be interpreted as the exact sum of user file content bytes. Allocated space can include file system metadata, system-private data, snapshots, storage management space, and structures other than regular files.

### Unallocated ≠ Portion Permitted for Use

A file store can report 40 GiB unallocated while the JVM can use only 25 GiB. There may be space reserved for admins/OS, quotas, permission limits, or provider logic.

**Subtle point:** measuring unallocated bytes does not guarantee an upcoming write will succeed. The Javadoc calls that number a **hint, not a guarantee**.

Do not use `getUnallocatedSpace()` as the sole number deciding how much more data an unprivileged process can write.

## 6. `getUsableSpace()`: Space Reported Usable to the Current JVM

Signature:

```java
public abstract long getUsableSpace() throws IOException
```

API contract: returns the **number of bytes currently reported as available to this Java virtual machine on the file store**.

`getUsableSpace()` is the closest metric to the question "how much more space can this JVM process use?". On some systems, it reflects constraints that `getUnallocatedSpace()` does not fully reflect.

Example:

```text
getTotalSpace()       = 100 GiB
getUnallocatedSpace() =  40 GiB
getUsableSpace()      =  25 GiB
```

Reasonable interpretation:

- The system reports 100 GiB total.
- 40 GiB remain unallocated at the file store level.
- Only 25 GiB are **reported** as usable to this JVM at the time of measurement.

**Do not conclude with certainty that 25 GiB can be written successfully**. Data may be written by another process immediately after the check; quotas, path permissions, mount state, or system limits can still cause failures. The Java API states clearly that usable space is only a **hint** and may quickly become inaccurate.

### The Unallocated-but-Unusable Difference

In the example above:

```text
unallocated - usable = 40 - 25 = 15 GiB
```

You can call this an **estimated difference at the time of inspection**. However, **do not** assume all 15 GiB are "reserved by the OS", "blocked by quota", or "unwritable under any account". The Java API does not tell you the exact cause from that subtraction.

### Reading `usable` vs. File Write Permissions

Even when `store.getUsableSpace() > 0`:

- The destination directory may prohibit file creation.
- The target file may be locked, colliding, read-only, or access-controlled.
- Quotas may be updated afterwards.
- Another process may consume the free space.
- The storage or network connection may fail.

Hence **always handle `IOException` on the actual write operation**. Do not turn a pre-check into a certainty promise.

## 7. Comparison Table of the Three Metrics

| Method | Proper Interpretation | Return Value | Guarantees That Many Bytes Can Be Written? |
| --- | --- | --- | --- |
| `getTotalSpace()` | Total scale of the file store | `long`, bytes | **No** |
| `getUnallocatedSpace()` | Total unallocated bytes | `long`, bytes | **No** |
| `getUsableSpace()` | Bytes reported usable by the current JVM | `long`, bytes | **No** |

| Business Need | Appropriate Metric or Evaluation Approach |
| --- | --- |
| Display total volume capacity | `getTotalSpace()` |
| Display unallocated bytes | `getUnallocatedSpace()` |
| Estimate allocated level | `total - unallocated`, checking consistency and freshness |
| Alert when process is running low on space | Primarily `getUsableSpace()`, with thresholds and monitoring |
| Preliminary check for a 2 GiB upload | Compare with `usable` as a **hint**; still catch `IOException` |
| Determine if a user has permission to write to a specific folder | Check access + attempt proper workflow; space alone is insufficient |
| Sum file sizes inside a folder | Do not use the three FileStore metrics; use a proper file traversal solution |
| Estimate RAM for the JVM | Do not use FileStore; check corresponding memory management APIs |

`getUsableSpace()` is usually the closest metric for deciding "is there enough room?", yet it is not a write-permission check, comprehensive quota check, or space reservation transaction.

## 8. The "Used" Formula Must Be Conditional

A common formula:

```java
long usedEstimate = total - unallocated;
```

It describes the **allocated** portion from two measurements, not necessarily the size of one application's files.

Similarly:

```java
long notUsableFromUnallocatedEstimate = unallocated - usable;
```

This is a reported difference, **not an exact physical classification** of reserved bytes.

### Do Not Use `total - usable` as "Used Space"

With 100 GiB total and 25 GiB usable:

```text
total - usable = 75 GiB
```

The 75 GiB figure includes both the **60 GiB allocated** and the **15 GiB unallocated yet not reported usable to the JVM** under our assumptions. Therefore:

```java
long wrongUsed = total - usable; // Wrong if the goal is "allocated"
```

It may have a separate meaning on a dashboard ("portion unavailable to the JVM"), but it is **not equivalent** to `usedEstimate = total - unallocated`.

### Do Not Impose the Formula as an Invariant Across All Providers

In an idealized hypothetical snapshot, one typically has:

```text
0 ≤ usable ≤ unallocated ≤ total
```

However, the Java API does not guarantee the three calls are read atomically at the same instant, nor that every provider defines and reports metrics identically. In practice:

- Another process may write/delete data between calls.
- Quotas, mount points, or sizes may be updated.
- Some providers report estimated figures or numbers saturated at `Long.MAX_VALUE`.
- Virtual/network file systems may reflect capacity differently.

Therefore, if measurements violate the expected ordering, **do not silently subtract into negative values and show them on a dashboard**. Display the raw metrics, record the inconsistency, and avoid deriving "used"/percentages from that set.

This is **defensive application handling**, not claiming every ordering violation is a JDK bug.

## 9. `FileStore` Does Not Provide an Atomic Snapshot of the Three Values

The calls:

```java
long total = store.getTotalSpace();
long unallocated = store.getUnallocatedSpace();
long usable = store.getUsableSpace();
```

are executed **separately**. Between them, another process or the OS can write/delete files, change allocations, or update quotas.

Consequences:

- `total`, `unallocated`, and `usable` may reflect slightly different points in time.
- `usedEstimate` and percentages are only **estimates near measurement time**.
- A "just-measured" number can become stale right before a write operation.
- Do not rely on a `usable` value cached hours earlier to decide on a large upload.

**Dashboard design:** store the sample timestamp, refresh at an appropriate cadence, and indicate these are observed values rather than authorized space reservations.

**File-writing design:** perform a quick pre-write check if useful for UX, yet the write operation itself must handle out-of-space, permission, quota, and other I/O errors.

### Why Can't You "Reserve Space" with `getUsableSpace()`?

Reading a metric does not make the OS set aside any bytes for the application. Two processes can both read "5 GiB left" and then concurrently attempt to write 4 GiB each. Each process sees a seemingly sufficient hint, yet total demand exceeds capacity. This is an example of *time-of-check to time-of-use* (TOCTOU).

If guaranteed space reservation is required, the solution belongs to quota/storage management layers or file-system-supported reservation/write mechanisms; **`FileStore` provides no reservation operation**.

## 10. Picking the Right FileStore with Multiple Volumes or Mount Points

### 10.1. The Real Target File/Directory Path Matters

A machine may have:

- Separate OS drive and data drive.
- Multiple partitions or mount points.
- Container volumes, network mounts, or storage pools.
- A temporary directory on a different file store than the final output directory.

Example:

```java
Path tempDir = Path.of(System.getProperty("java.io.tmpdir"));
Path outputDir = Path.of("data").toAbsolutePath();

// If both directories exist:
FileStore tempStore = Files.getFileStore(tempDir);
FileStore outputStore = Files.getFileStore(outputDir);
```

This is illustrative code with `Path`, `Files`, `FileStore` imports, requiring the paths to exist and handling `IOException`.

Do not retrieve the `FileStore` of `"."` and apply those figures to an upload actually written to another mount. If the target file does not exist yet, retrieve the FileStore of the **existing parent directory** where the file will be created, while still checking permissions on the actual path.

### 10.2. Mount Points Can Change

`Files.getFileStore(Path)` returns the file store where the path resides. If the file is deleted or moved to a different file store after obtaining the object, the Javadoc states that subsequent behavior of the `FileStore` object may be implementation-dependent.

Therefore, when paths or mount states can change, re-use the current path and handle real errors rather than treating a one-time FileStore handle as permanently accurate.

### 10.3. Enumerating File Stores

```java
for (FileStore fs : FileSystems.getDefault().getFileStores()) {
    System.out.println(fs.name() + " / " + fs.type());
}
```

Illustrative snippet with `FileStore` and `FileSystems` imports. The order of returned file stores is **not guaranteed**; the list can change over time and may omit inaccessible stores when an I/O error occurs.

Do not equate "one store in the list" with "one physical hard drive", and do not mechanically sum the capacities of all stores if they may overlap, cross-map, or represent virtual pools/volumes. Reporting total infrastructure capacity requires a system-level storage model.

## 11. `isReadOnly()` Is Not a Capacity Measurement

`FileStore.isReadOnly()` indicates whether the file store is declared **read-only**:

```java
boolean readOnly = store.isReadOnly();
```

If `readOnly == true`, do not attempt to create/write files on the store as if it were normally writable. However:

- `readOnly == false` **does not guarantee** a user/process has write permission to every directory in the store.
- `usable > 0` **does not guarantee** the target path allows writing.
- Conversely, **do not strictly assume** every provider must report `usable == 0` when `readOnly == true`; the API describes two metrics with different purposes.

For example, a volume may be writable in principle, while `/private` only grants write permission to another user. FileStore may still report a `usable` figure, while the application's actual operation fails with `AccessDeniedException` or another appropriate `IOException`.

**Proper design:** use `isReadOnly()` to detect a clear disqualifying condition; use directory info, permissions, and **handling the real outcome of the write call** to determine success.

## 12. Bytes, KB, KiB, GB, and GiB: Don't Get Units Wrong

All three FileStore space APIs return **bytes**. Accurate unit conversions:

```text
1 KB  = 1,000 bytes
1 KiB = 1,024 bytes

1 MB  = 1,000,000 bytes
1 MiB = 1,048,576 bytes

1 GB  = 1,000,000,000 bytes
1 GiB = 1,073,741,824 bytes
```

In Java:

```java
long bytesPerGiB = 1024L * 1024L * 1024L;
long bytesPerGB  = 1000L * 1000L * 1000L;

double gib = totalBytes / (double) bytesPerGiB;
double gb  = totalBytes / (double) bytesPerGB;
```

This is an illustrative snippet assuming `totalBytes` is already declared.

### Why Use `1024L` Instead of Just `1024`?

The `long` type ensures multiplication is carried out in 64-bit width. With realistic file store sizes, using `int` overflows easily.

```java
long gib = 1024L * 1024L * 1024L; // Correct: 1_073_741_824
long hundredGiB = 100L * gib;      // Correct with long

// int wrong = 100 * 1024 * 1024 * 1024; // int overflow
```

If an input such as `requestedGiB` is very large, multiplying into bytes can still exceed even `Long.MAX_VALUE`. When defensive checking is needed, use `Math.multiplyExact(requestedGiB, GIB)` to detect overflow, or validate bounds before multiplying.

### Integer Division and Percentages

```java
long total = 100L * gib;
long unallocated = 40L * gib;

System.out.println(unallocated / gib); // 40
```

This is whole GiB truncated downward if there is a remainder. For percentages, avoid:

```java
long wrongPercent = (unallocated / total) * 100; // 0
```

because `unallocated / total` uses integer division. Use:

```java
double pct = 100.0 * unallocated / total;
```

and check `total > 0` to prevent division by zero. When formatting for display, pass `Locale.ROOT` or an explicit locale if consistent decimal separators are required.

## 13. Calculating Percentages and Reporting Space Meaningfully

With the hypothetical numbers:

```text
total = 100 GiB
unallocated = 40 GiB
usable = 25 GiB
```

We have the proportions relative to **total**:

```text
allocated estimate / total = 60%
unallocated / total        = 40%
usable / total             = 25%
```

**Common pitfall:** `60% + 40% = 100%` in a consistent model because allocated and unallocated are complements. However, **do not add** `allocated% + usable%` expecting 100%: `usable` is a **potential subset** of the unallocated portion in the usual model.

If a dashboard only has two colors "used" and "remaining", clearly choose which perspective you are describing:

- **File store perspective:** allocated vs. unallocated.
- **JVM perspective:** bytes reported usable vs. remaining bytes not usable by the JVM (which may include allocated space plus other limits).

Do not mix the two perspectives into a single percentage bar without labeling.

### When Total Equals 0 or Metrics Lack Consistency

You may encounter special providers, missing measurements/representations atypical of normal storage, or a reported read error. If `total <= 0`, **do not compute percentages**. If metrics do not satisfy typical ordering, display raw values and a warning state rather than generating fake percentages or negative numbers.

## 14. Using Metrics for Pre-Upload Checks: Pre-Checks Are Only Hints

Suppose an application plans to save a new file of size 20 GiB.

```java
long requestedBytes = 20L * 1024 * 1024 * 1024;
long usable = store.getUsableSpace();

if (usable < requestedBytes) {
    System.out.println("Reported usable space is low.");
} else {
    System.out.println("Reported usable space appears sufficient.");
}
```

This is an **advisory pre-check**, not a space reservation command. No file has been written solely by these measurements.

Right after the pre-check:

- Another process may start writing.
- The system may update quotas.
- Directory permissions may differ from store-level availability.
- Actual content may exceed the expected size due to encoding, metadata, block allocation, or file-system overhead.
- Network storage may disconnect or the filesystem state may change.

Hence the actual file-saving step must still handle exceptions and ensure cleanup.

### Process-Level Design Pattern

```text
1. Identify the real destination directory and its file store.
2. Read usable space as a reference metric.
3. If usable is low: warn or reject per product policy.
4. Perform the file write per application design.
5. Handle IOException, quota/permission/disk-full, and partial files.
6. If critical: write to temp file, verify, safely publish/rename.
7. Collect post-operation monitoring.
```

**Do not use `getUsableSpace()` as a guarantee that a write will succeed**, and do not omit `IOException` handling after passing the pre-check.

## 15. Why Doesn't Total File Size Equal "Used" Space of FileStore?

Suppose a program uses `Files.walk` to traverse a folder and sums `Files.size(file)`. That result is the **sum of logical sizes** of the files visited, not the allocated bytes across the entire file store.

Differences can come from:

- File system metadata and management structures.
- Files on the same volume outside that folder.
- Hard links, symbolic links, or snapshots.
- Compression, sparse files, and block allocation strategies.
- OS content, recycle bin, or data without traversal permissions.
- Provider-specific traits.

`Files.size(path)` is also not documented as guaranteed to equal actual disk space allocated to a file, especially with compression/sparse files.

Therefore, **do not claim `getTotalSpace() - getUnallocatedSpace()` is wrong** merely because summing `Files.size` of one folder differs from it. The two measurements describe **two different layers**.

Similarly, `Runtime.getRuntime().freeMemory()` or `maxMemory()` is information about **JVM memory**, not file store capacity.

## 16. Standalone Java 17+ Program: Deterministic Simulation and Live Measurement When Needed

Create **`FileStoreSpaceDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Locale;

public class FileStoreSpaceDemo {
    static final long GIB = 1024L * 1024L * 1024L;

    record Space(long total, long unallocated, long usable) {
        boolean typicalOrdering() {
            return total >= 0
                    && unallocated >= 0
                    && usable >= 0
                    && unallocated <= total
                    && usable <= unallocated;
        }

        long allocatedEstimate() {
            if (!typicalOrdering()) {
                throw new IllegalStateException(
                        "Inconsistent or non-typical storage metrics");
            }
            return total - unallocated;
        }

        long unallocatedNotUsableEstimate() {
            if (!typicalOrdering()) {
                throw new IllegalStateException(
                        "Cannot derive space difference reliably");
            }
            return unallocated - usable;
        }

        boolean enoughForHint(long requestBytes) {
            return requestBytes >= 0 && usable >= requestBytes;
        }
    }

    static String percent(long part, long total) {
        if (total <= 0) {
            return "n/a";
        }
        return String.format(Locale.ROOT, "%.1f%%",
                100.0 * part / total);
    }

    static Space readSpace(FileStore store) throws IOException {
        return new Space(
                store.getTotalSpace(),
                store.getUnallocatedSpace(),
                store.getUsableSpace());
    }

    static void showLiveStore(Path existingPath) throws IOException {
        var store = Files.getFileStore(existingPath.toAbsolutePath());
        var live = readSpace(store);

        System.out.println("liveName=" + store.name());
        System.out.println("liveType=" + store.type());
        System.out.println("liveReadOnly=" + store.isReadOnly());
        System.out.println("liveTotalBytes=" + live.total());
        System.out.println("liveUnallocatedBytes=" + live.unallocated());
        System.out.println("liveUsableBytes=" + live.usable());
        System.out.println("liveTypicalOrdering="
                + live.typicalOrdering());
        if (live.typicalOrdering()) {
            System.out.println("liveAllocatedEstimateBytes="
                    + live.allocatedEstimate());
        }
        // Live figures vary by machine, volume, and time of measurement.
    }

    public static void main(String[] args) throws IOException {
        var sample = new Space(
                100L * GIB,
                40L * GIB,
                25L * GIB);

        System.out.println("totalGiB="
                + sample.total() / GIB);
        System.out.println("unallocatedGiB="
                + sample.unallocated() / GIB);
        System.out.println("usableGiB="
                + sample.usable() / GIB);
        System.out.println("allocatedEstimateGiB="
                + sample.allocatedEstimate() / GIB);
        System.out.println("unallocatedNotUsableEstimateGiB="
                + sample.unallocatedNotUsableEstimate() / GIB);

        System.out.println("typicalOrdering="
                + sample.typicalOrdering());
        System.out.println("allocatedPercent="
                + percent(sample.allocatedEstimate(), sample.total()));
        System.out.println("unallocatedPercent="
                + percent(sample.unallocated(), sample.total()));
        System.out.println("usablePercent="
                + percent(sample.usable(), sample.total()));

        System.out.println("enough20GiBHint="
                + sample.enoughForHint(20L * GIB));
        System.out.println("enough30GiBHint="
                + sample.enoughForHint(30L * GIB));
        System.out.println("totalMinusUsableGiB="
                + (sample.total() - sample.usable()) / GIB);
        System.out.println("oneGiBBytes=" + GIB);
        System.out.println("zeroTotalPercent=" + percent(0, 0));

        var inconsistent = new Space(100, 150, 40);
        System.out.println("inconsistentOrdering="
                + inconsistent.typicalOrdering());

        if (args.length > 0) {
            showLiveStore(Path.of(args[0]));
        }
    }
}
```

### Running the Simulation with Deterministic Stdout

```bash
javac --release 17 -encoding UTF-8 FileStoreSpaceDemo.java
java FileStoreSpaceDemo
```

**Exact stdout with no arguments:**

```text
totalGiB=100
unallocatedGiB=40
usableGiB=25
allocatedEstimateGiB=60
unallocatedNotUsableEstimateGiB=15
typicalOrdering=true
allocatedPercent=60.0%
unallocatedPercent=40.0%
usablePercent=25.0%
enough20GiBHint=true
enough30GiBHint=false
totalMinusUsableGiB=75
oneGiBBytes=1073741824
zeroTotalPercent=n/a
inconsistentOrdering=false
```

### Reading a Real FileStore (Environment-Dependent Output)

After compiling, you can run:

```bash
java FileStoreSpaceDemo .
```

The dot `.` refers to the current directory. When an existing path is passed, the program calls `Files.getFileStore(path)` and prints the store name, store type, `isReadOnly`, and the three real capacities of the **volume containing the path**. No fake stdout is provided for this part because values **are not fixed** across machines, containers, mounts, or timestamps.

By default, the program **does not write files, delete files, or reserve space**. It simply runs an illustration with hypothetical data. The argument mode only reads file store metadata.

### Analysis of Deterministic Stdout

1. Total 100 GiB, unallocated 40 GiB, usable 25 GiB.
2. Allocated estimate: `100 - 40 = 60 GiB`.
3. Unallocated-but-not-reported-usable difference: `40 - 25 = 15 GiB`.
4. All three percentages divide by `total`: 60%, 40%, 25%. Do not add 60% and 25% looking for 100%.
5. The 20 GiB pre-check returns true because `20 <= 25`; the 30 GiB pre-check returns false. **`True` is only a hint**, not a guarantee that writing succeeds.
6. `totalMinusUsableGiB=75` differs from `allocatedEstimateGiB=60`: 75 GiB must not be called "allocated" in the example.
7. `percent(0, 0)` returns `n/a` instead of dividing by 0.
8. The inconsistent hypothetical tuple `(total=100, unallocated=150)` causes `typicalOrdering` to return false. The program avoids calculating "used" from anomalous numbers.
9. When run with an argument, the code prints live info yet **infers no write guarantee**.

### Why Doesn't the Example Try to Predict Real Metrics?

An educational program needs deterministic stdout for accurate QA, whereas real storage metrics change continuously. Separating **simulation for testing logic** from **real-system measurement for observation** avoids false assertions about a learner's machine capacity.

## 17. Common Mistakes and How to Fix Them

### Mistake A: Calling `getTotalSpace()` Free Space

```java
long free = store.getTotalSpace(); // Wrong variable name and meaning
```

**Fix:** use `total`; to query unallocated use `getUnallocatedSpace`, and to query JVM-usable use `getUsableSpace`.

### Mistake B: Treating `total - usable` as "Used"

```java
long used = total - usable; // Not equivalent to "allocated"
```

**Fix:** if metrics are sufficiently consistent, use `total - unallocated` as an **allocated estimate**; make clear it does not equal total file sizes.

### Mistake C: Assuming `unallocated == usable`

This is not an invariant. Quotas, permissions, reserved regions, providers, and sampling-time differences can make the two numbers diverge.

**Fix:** display both when analyzing system space and prefer `usable` for preliminary assessment of space writable by the JVM.

### Mistake D: Believing `usable >= requestBytes` Guarantees Upload Success

`getUsableSpace` is only a hint that can become stale before writing. Besides running out of space, permissions, network, file locks, and other I/O conditions exist.

**Fix:** keep the pre-check as an advisory warning, still `try/catch IOException` during writing, and handle cleanup.

### Mistake E: Getting the FileStore of the Working Directory While Writing to Another Volume

```java
FileStore wrongStore = Files.getFileStore(Path.of("."));
// Yet the actual file is written to another mount/volume.
```

**Fix:** obtain the store of the **actual existing destination directory**.

### Mistake F: Using `int` and Integer Division

```java
int size = 100 * 1024 * 1024 * 1024; // May overflow int
long percent = (free / total) * 100; // May become 0
```

**Fix:** use `long`/`1024L`, `Math.multiplyExact` when needed, and floating-point division for ratios.

### Mistake G: Confusing GB with GiB

Use 1000³ to convert to GB and 1024³ to convert to GiB. If a UI writes "GB" yet calculates in GiB, users see numbers differing from OS reports.

**Fix:** declare units and formulas consistently.

### Mistake H: Thinking `store.isReadOnly() == false` Means Every Folder Is Writable

`isReadOnly` describes the file store, not the user's file-creation permissions for every path. **Fix:** handle path-specific permissions and actual write errors.

### Mistake I: Treating the Three Measurements as an Atomic Snapshot

The calls are independent; the system can change between them. **Fix:** include timestamps, interpret them as near-time measurements, and avoid deriving nonsensical negative numbers.

### Mistake J: Summing `Files.size` of a Directory and Comparing Directly with `usedEstimate`

Folder data does not cover the entire filesystem, while allocated space can include metadata, files outside the folder, snapshots, and other file-system mechanisms.

**Fix:** treat folder measurements and FileStore metrics as two different layers.

### Mistake K: Hardcoding FileStore Results Across All Machines

FileStores on Windows, Linux, containers, VMs, or network storage can report completely differently.

**Fix:** test logic with hypothetical data, run integration tests on supported environments, and do not assert literal real capacities.

### Mistake L: Not Handling `IOException` When Reading Statistics

All three methods declare `throws IOException`. **Fix:** report genuine measurement errors; do not default every error to "0 bytes free" because that distorts operational data.

## 18. Checklist for Real Feature Implementation

1. **Where is the real write path?** Identify an existing destination directory.
2. **Do you want to display total, unallocated, or usable?** Pick the right method.
3. **Is the data in bytes or GiB/GB?** Label units clearly.
4. **Are you using `long`?** Do not store byte counts in `int`.
5. **Can metrics change over time?** Timestamp them and refresh appropriately.
6. **Do you compute used from `total - unallocated`?** Treat it strictly as an allocated estimate; avoid `total - usable`.
7. **Do you infer reserved bytes from subtraction?** Do not assign a specific cause given only the three numbers.
8. **Are there quota/permission limits?** Do not assume unallocated = usable.
9. **Is the file store read-only?** Check `isReadOnly` and directory permissions.
10. **Do you use pre-checks as guarantees?** No; still handle I/O errors during writes.
11. **Are there file-size/transaction quota limits?** Enforce per application policy, not solely per store.
12. **Are you using the path on the right mount?** Avoid reading from one volume and writing to another.
13. **Could percentages divide by 0?** If total is invalid, display n/a.
14. **Can measurements be inconsistent?** Display raw values and avoid negative subtraction results.
15. **Have you tested on virtual/network storage?** Providers may report differently from local disks.
16. **Could you double-count file stores?** Check volume/storage-pool models when aggregating.
17. **Do you distinguish FileStore metrics from total `Files.size`?** The two numbers are not synonymous.
18. **What if writing an important file fails midway?** Handle temporary files, cleanup, and accurate error reporting.

## 19. Self-Assessment Exercises

**Question 1.** Does `getTotalSpace()` return total bytes, unallocated bytes, or JVM-usable bytes?

**Question 2.** Does `getUnallocatedSpace()` always equal `getUsableSpace()`?

**Question 3.** Given `total=100 GiB`, `unallocated=40 GiB`, `usable=25 GiB`, what is the allocated estimate?

**Question 4.** With the same numbers, why **cannot** `total - usable = 75 GiB` be called the allocated portion?

**Question 5.** Does the difference `unallocated - usable = 15 GiB` prove all 15 GiB are reserved by the OS?

**Question 6.** If `usable=5 GiB` and a planned file write is 4 GiB, does Java guarantee the write succeeds?

**Question 7.** Why must you call `Files.getFileStore(targetDirectory)` instead of always calling it on `"."`?

**Question 8.** Do the three space calls form an atomic snapshot?

**Question 9.** `getTotalSpace` returns bytes; what do you divide by to display GiB?

**Question 10.** Does `isReadOnly()==false` prove the application can write to `/protected`?

**Question 11.** A directory has total `Files.size` of 20 GiB, yet FileStore reports 70 GiB allocated. Is a measurement definitely wrong?

**Question 12.** Why shouldn't a test run `assertEquals(100*GiB, Files.getFileStore(Path.of(".")).getTotalSpace())`?

**Question 13.** If total=0, what should `usedPercent` display?

**Question 14.** Why can `long request = 100 * 1024 * 1024 * 1024` be wrong even though the target variable is `long`?

**Question 15.** Were the three FileStore metrics newly introduced in Java 10, or did they exist earlier?

**Answers:**

1. Bytes of **total file store capacity**.
2. No. `usable` measures bytes usable by the JVM; quotas/permissions/reservations and other circumstances can create a difference.
3. `100 - 40 = 60 GiB`, which is only an estimate of the allocated portion.
4. Because 75 includes both the allocated portion and unallocated space not reported usable to the JVM.
5. No. The difference is an observation; it does not pinpoint every exact cause.
6. No. A pre-check is only a hint; write errors must still be handled.
7. To inspect the actual volume/mount containing the file to be saved.
8. No. The measurements are independent; the system can change between them.
9. Divide by `1024L * 1024L * 1024L`; label the unit GiB.
10. No. Path permissions and I/O errors are separate matters.
11. No. Total file size of a folder differs from allocated space across the entire store.
12. Machine capacity, mounts, and timestamps vary; tests should use simulated data for logic.
13. `n/a` or unknown status; do not divide by 0.
14. Multiplication can be evaluated as `int` and **overflow before** assignment to `long`. Use `100L * 1024 * 1024 * 1024`.
15. `FileStore` and these measurements have existed since Java 7; `getBlockSize()` was added in Java 10. These measurements remain in use in modern Java.

## 20. Takeaways and Official Java Sources

- **`getTotalSpace()`:** total bytes of the file store.
- **`getUnallocatedSpace()`:** unallocated bytes in the file store.
- **`getUsableSpace()`:** bytes reported usable to the **current JVM**, not a write guarantee.
- **Allocated estimate:** `total - unallocated` if metrics are sufficiently consistent. **Do not use `total - usable` as "used".**
- **The difference `unallocated - usable` does not explain its own cause**; it may relate to quotas/permissions/reserved space/provider traits.
- **All three measure in `long` bytes, can change over time, and are not an atomic snapshot.**
- **Pick the exact FileStore of the destination directory**; pre-checks do not replace `IOException` handling on writes.
- Use **GiB/GB** accurately, avoiding `int` overflow and integer division when computing ratios.
- `FileStore` and the three metrics belong to NIO.2 from Java 7; the `getBlockSize()` addition appeared in Java 10. All knowledge presented remains applicable today.

Official, still-valid documentation:

1. [Java SE 26 — `java.nio.file.FileStore`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileStore.html): file store concept, `getTotalSpace`, `getUnallocatedSpace`, `getUsableSpace`, `isReadOnly`, and `getBlockSize`.
2. [Java SE 26 — `Files.getFileStore(Path)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#getFileStore(java.nio.file.Path)): identifying the file store containing a path and limitations when a file is moved/deleted.
3. [Java SE 26 — `FileSystem.getFileStores()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileSystem.html#getFileStores()): enumerating file stores, with no guaranteed ordering.
4. [Java SE 26 — `Files.size(Path)`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html#size(java.nio.file.Path)): logical file size may differ from actual allocated space.
5. [Java SE 26 — `java.io.File.getUsableSpace()`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/io/File.html#getUsableSpace()): similar API on `File`, useful for comparison without replacing `FileStore` semantics.
