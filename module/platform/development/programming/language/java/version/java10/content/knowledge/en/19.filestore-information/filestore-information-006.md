# `IOException` and File System State Changes When Querying `FileStore` in Java

## Lesson Objectives

`java.nio.file.FileStore` represents storage observable by Java: a partition, volume, device, storage pool, file system, or a kind of storage defined by a **file-system provider**. We normally obtain a `FileStore` with `Files.getFileStore(Path)`, and then query total space, usable space, unallocated space, or block size.

These queries **do not freeze the file system**. While the application is running, files can be moved, volumes unmounted, removable drives disconnected, network mounts dropped, quotas changed, or space consumed by other processes. Consequently, `FileStore` involves both **checked `IOException`** and the fact that **metrics accurate at read time may cease to be accurate immediately afterwards**.

This lesson helps you:

- Identify exactly which `FileStore` APIs throw `IOException` and which may throw `UnsupportedOperationException`.
- Understand the impact of file system state changes on `Files.getFileStore(path)` and subsequent uses of `FileStore`.
- Distinguish `getUsableSpace()`, `getUnallocatedSpace()`, `getTotalSpace()`, and `isReadOnly()`.
- Avoid **time-of-check to time-of-use (TOCTOU)** bugs: checking sufficient space does not guarantee the next write succeeds.
- Design safe error handling, alerting, re-querying, and data writing.
- Run a Java 17+ program simulating drifting metrics and `IOException` with verifiable output, without disconnecting a real drive.

**Java scope:** `FileStore` and `Files.getFileStore` have existed since Java 7 and remain supported. `FileStore.getBlockSize()` specifically was added in **Java 10** and is also present in current JDKs. No legacy APIs are used.

## 1. From `Path` to `FileStore`

To obtain storage info where an **existing** path resides, use:

~~~java
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of(".").toAbsolutePath().normalize();
FileStore store = Files.getFileStore(path);
~~~

Here `Path.of(".")` points to the current working directory. Calling `Files.getFileStore(path)` asks the `Path`'s provider to identify the storage region containing that path.

`FileStore` **is not synonymous with a file**, nor always synonymous with a separate physical disk: a storage region can correspond to a mount, volume, device, virtual storage region, or custom provider. `store.name()` and `store.type()` are provider-defined; do not write business logic depending on a fixed name/type across all OSes.

**Key takeaway:** `Files.getFileStore(Path)` declares `throws IOException`. The query can fail if the path, provider, or file system is inaccessible at call time.

### Example Reading with Error Handling

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of(".").toAbsolutePath().normalize();

try {
    FileStore store = Files.getFileStore(path);
    long total = store.getTotalSpace();
    long usable = store.getUsableSpace();

    System.out.println("store: " + store.name());
    System.out.println("total bytes: " + total);
    System.out.println("usable bytes: " + usable);
} catch (IOException ex) {
    System.err.println("Cannot read storage info: " + ex.getMessage());
}
~~~

This is an **illustrative snippet inside a method**, not a standalone program. Printed values vary by machine, permissions, provider, and state at runtime; there is no single exact numeric stdout valid across all systems.

## 2. Which Methods Involve Errors?

| API | Result | Errors to Account For |
| --- | --- | --- |
| `Files.getFileStore(path)` | `FileStore` containing a path | `IOException` when unable to locate/access; exact subtype depends on provider |
| `store.getTotalSpace()` | Total bytes of the file store | `IOException` |
| `store.getUsableSpace()` | Bytes **usable by the current JVM**, estimated | `IOException` |
| `store.getUnallocatedSpace()` | **Unallocated** bytes | `IOException` |
| `store.getBlockSize()` | Block size, in bytes | `IOException`; **`UnsupportedOperationException` if unsupported** |
| `store.getAttribute(name)` | Provider-defined attribute | `IOException`; `UnsupportedOperationException` if attribute/view unsupported |
| `store.isReadOnly()` | Read-only `boolean` flag | Does not declare checked `IOException` in signature |
| `store.name()`, `store.type()` | Name and type strings of storage region | Do not declare checked `IOException` in signature |

For `getBlockSize()`, note the Java 10+ contract: the default implementation in the `FileStore` class throws `UnsupportedOperationException`. A provider **may** override and support this method, yet not every provider does so. Do not treat querying `getTotalSpace` successfully as proof that `getBlockSize` definitely works.

~~~java
try {
    long blockSize = store.getBlockSize();
    System.out.println("block size = " + blockSize);
} catch (UnsupportedOperationException ex) {
    // Provider does not support the block size attribute.
} catch (IOException ex) {
    // API-supported in principle, but query encountered an I/O error.
}
~~~

These are two distinct situations: **feature not supported** and **feature query failed**. Do not convert both to `0` because `0` is easily mistaken for a valid measurement.

## 3. Why Does `IOException` Occur?

`IOException` is a **checked exception**. It can occur both when **retrieving** a `FileStore` from a `Path` and when **reading info** from a `FileStore`.

Real-world scenarios:

| Change / Issue | Possible Impact |
| --- | --- |
| File or directory deleted before querying | `Files.getFileStore(path)` may fail; exact exception type depends on provider |
| Path moved to a different mount/volume | Previous query results may no longer correspond to where the file now lives |
| Removable drive unplugged, network share disconnected | Metadata or space queries may fail or lose meaning |
| Volume unmounted/remounted or provider changes state | Old FileStore may become inaccessible; handle with real I/O checks |
| Permissions, OS policies, or quotas change | Usable results may change; actual writes may be denied |
| File system closed (for closeable providers) | Related operations may throw unchecked `ClosedFileSystemException` |
| Storage or provider failure | May throw `IOException` whose exact subtype the application cannot predict precisely |

The `Files.getFileStore` documentation highlights an often-overlooked point: **once a `FileStore` is obtained, whether operations on that object continue to depend on the file's existence is implementation-specific**. Specifically, if the file **is deleted or moved to a different file store**, subsequent behavior of the old `FileStore` is **not guaranteed by the API**.

Therefore:

- Do not assume a long-lived `FileStore` reference always describes the location of a moved `Path`.
- Do not assume `store.getUsableSpace()` will always return a number merely because `store` was initially retrieved successfully.
- Do not assume a specific subtype like `NoSuchFileException` is mandatory across all providers.
- If the destination path's storage location can change, **re-determine the file store from the current target Path** when fresh info is needed — and still handle errors at time of use.

### `FileStore` Is Not an Always-Live Connection

A `FileStore` object is not `AutoCloseable` and has no separate `close()` to "refresh". Holding a reference does not lock the filesystem and does not prevent mount/unmount operations. To get current space, call the query methods again; to identify the **storage region of a new/moved path**, call `Files.getFileStore(path)` again while accounting for race conditions.

## 4. Space Is a Dynamic Metric, Not a Commitment

Three key quantities:

~~~java
long total = store.getTotalSpace();
long unallocated = store.getUnallocatedSpace();
long usable = store.getUsableSpace();
~~~

**`getTotalSpace()`**: total capacity of the storage region (bytes). In practice, total capacity can change when a storage pool, volume, thin provisioning, or partition configuration changes; do not treat it as an eternal constant.

**`getUnallocatedSpace()`**: unallocated capacity at query time. It does not mean the current process has permission to use all of those bytes.

**`getUsableSpace()`**: capacity estimated to be **usable by the current JVM**. This is usually the better metric for estimating an application's ability to write data, since it may reflect access restrictions or file system conditions.

Conceptual example:

~~~text
Total space       : 10 GiB
Unallocated space :  3 GiB
Usable space      :  2 GiB
~~~

These numbers are illustrative only, not measurements from a specific machine. Differences may stem from reserved space, quotas, or provider constraints. **There is no guarantee that usable always equals unallocated.**

### Use `long` for Byte Units

These space methods return `long`, since byte counts can exceed `int` limits. When converting units for display:

~~~java
long usableBytes = store.getUsableSpace();
double gib = usableBytes / (1024.0 * 1024 * 1024);
System.out.printf(java.util.Locale.ROOT, "usable GiB: %.2f%n", gib);
~~~

If using integer division, accept that it truncates fractional parts; when formatting numbers for machine readability, fix the `Locale` if consistent decimal separators are required.

### Consecutive Reads Do Not Form an Atomic Snapshot

~~~java
long total = store.getTotalSpace();
long usable = store.getUsableSpace();
long unallocated = store.getUnallocatedSpace();
~~~

The three variables come from **three separate calls**. Between calls, other processes may write/delete data or file store state may change. Do not treat those three numbers as an atomic snapshot of the entire file system at one single instant.

When computing `used = total - unallocated` for a dashboard, treat it as an **estimate from measurements at slightly different instants**. With changing data or special providers, derived sums may not align strictly as expected. Do not turn instantaneous drift into a claim that the file system is corrupt.

## 5. `getUsableSpace()` Value Is Only a Hint

The Javadoc for `FileStore.getUsableSpace()` states explicitly: the returned byte count is a **hint**, not a guarantee that you can use most or all of those bytes. The info is typically most accurate **immediately after the query** and can quickly become stale due to I/O from this JVM or external systems.

Flawed thinking example:

~~~java
long available = store.getUsableSpace();
if (available >= uploadSize) {
    // Wrong if concluding Files.write(...) is guaranteed to succeed.
}
~~~

Between checking and writing:

- Another process may consume the space.
- User/container quotas may change or be near their limit.
- The destination may have moved to another storage region.
- The file system may become read-only, disconnect, or hit a write error.
- Metadata, journaling, block allocation, replication, or provider configuration may make the needed space differ from `uploadSize`.

**Consequence:** checking before writing is only a **feasibility preflight**, not a "space reservation", and never replaces catching `IOException` in the actual write operation.

### TOCTOU: Check First, Use Later

This is a form of **time-of-check to time-of-use** bug:

~~~text
T0: Files.getFileStore(targetDir)
T1: store.getUsableSpace() -> 500 MiB
T2: another process writes 480 MiB, or mount/permissions change
T3: application tries to write a 100 MiB file
T4: write operation may fail even though preflight reported "enough space"
~~~

The numbers are simulated. Do not try "re-measuring repeatedly until sure" because each new measurement still reflects only a single instant. What matters is handling errors directly **at the operation consuming the resource**.

## 6. `isReadOnly()` Also Does Not Guarantee Write Success

`store.isReadOnly()` indicates whether the file store is reported read-only:

~~~java
boolean readOnly = store.isReadOnly();
~~~

If it returns `true`, creating/modifying files on that storage region is not supported per contract. If it returns `false`, **you cannot** conclude that:

- The current process has write permission to every directory.
- Every file in the region allows modification.
- Quotas are sufficient.
- There are no device or network errors.
- State will stay the same until the actual write.

Therefore checks like:

~~~java
if (!store.isReadOnly() && store.getUsableSpace() > neededBytes) {
    // Can only be considered a preliminary condition, not a guarantee.
}
~~~

still require `try/catch IOException` around the write operation. `isReadOnly()` **does not declare checked `IOException`**, yet state/provider issues can still manifest in subsequent I/O operations.

## 7. Java 10's `getBlockSize()`: Different Error From Ordinary I/O

`FileStore.getBlockSize()` was added in **Java 10**. Its result is the storage region's block size in bytes, if exposed by the provider.

~~~java
try {
    long bytesPerBlock = store.getBlockSize();
    System.out.println("block size = " + bytesPerBlock);
} catch (UnsupportedOperationException ex) {
    System.out.println("Provider does not expose block size");
} catch (IOException ex) {
    System.out.println("Querying block size hit an I/O error");
}
~~~

**Distinctions to remember:**

- `UnsupportedOperationException`: this feature is not supported by the provider.
- `IOException`: actual failure during the I/O query.
- `getBlockSize()` is neither the byte count of a file nor free space.
- Block size alone does not prove the system has enough room for the file to be written, as actual allocation, metadata, and quotas can differ.

If this is merely secondary display data, an application can report **"unsupported"** and proceed with core functions. If the measurement is a strict prerequisite for a calculation, report a clear error rather than silently assuming a default block size and pretending it was measured.

## 8. Java 17+ Program Simulating Drift and `IOException`

Metrics from real drives have no fixed stdout; they depend on the system. Therefore, to verify exact error order and values, we create an **in-memory simulated FileStore for educational purposes**, without touching real disks or unmounting drives.

- 1st call to `getUsableSpace()`: 1200 bytes.
- 2nd call: 900 bytes (value drifted).
- 3rd call: throws `IOException`, simulating a provider unable to respond.
- `getBlockSize()` is not overridden: uses `FileStore`'s default contract, throwing `UnsupportedOperationException`.

Save to **FileStoreDriftDemo.java**:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.attribute.FileAttributeView;
import java.nio.file.attribute.FileStoreAttributeView;

public class FileStoreDriftDemo {
    static final class ChangingStore extends FileStore {
        private int reads;

        @Override
        public String name() {
            return "sample";
        }

        @Override
        public String type() {
            return "demo";
        }

        @Override
        public boolean isReadOnly() {
            return false;
        }

        @Override
        public long getTotalSpace() throws IOException {
            return 4096;
        }

        @Override
        public long getUnallocatedSpace() throws IOException {
            return 2048;
        }

        @Override
        public long getUsableSpace() throws IOException {
            ++reads;
            if (reads == 1) {
                return 1200;
            }
            if (reads == 2) {
                return 900;
            }
            throw new IOException("store unavailable");
        }

        @Override
        public boolean supportsFileAttributeView(
                Class<? extends FileAttributeView> type) {
            return false;
        }

        @Override
        public boolean supportsFileAttributeView(String name) {
            return false;
        }

        @Override
        public <V extends FileStoreAttributeView> V getFileStoreAttributeView(
                Class<V> type) {
            return null;
        }

        @Override
        public Object getAttribute(String attribute) throws IOException {
            throw new UnsupportedOperationException("not supported");
        }

        // Does not override getBlockSize():
        // FileStore.getBlockSize() throws UnsupportedOperationException by default.
    }

    public static void main(String[] args) throws IOException {
        FileStore store = new ChangingStore();

        System.out.println(
                "store: " + store.name() + " (" + store.type() + ")"
        );
        System.out.println("total: " + store.getTotalSpace());
        System.out.println("unallocated: " + store.getUnallocatedSpace());
        System.out.println("first usable: " + store.getUsableSpace());
        System.out.println("second usable: " + store.getUsableSpace());

        try {
            store.getUsableSpace();
        } catch (IOException ex) {
            System.out.println("third usable: IOException");
        }

        try {
            store.getBlockSize();
        } catch (UnsupportedOperationException ex) {
            System.out.println("block size: UnsupportedOperationException");
        }

        System.out.println("read only: " + store.isReadOnly());
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac FileStoreDriftDemo.java
java FileStoreDriftDemo
~~~

**Exact stdout:**

~~~text
store: sample (demo)
total: 4096
unallocated: 2048
first usable: 1200
second usable: 900
third usable: IOException
block size: UnsupportedOperationException
read only: false
~~~

**Analysis:**

1. `FileStore` is an abstract class, so the test creates `ChangingStore` to control outputs without invoking a real file system.
2. `getTotalSpace()` and `getUnallocatedSpace()` return fixed example numbers.
3. The two usable reads differ; this illustrates that an old result cannot be treated as the current value for a subsequent query.
4. The third read simulates `IOException`. No valid `long` value is returned from a failed call.
5. `getBlockSize()` throws `UnsupportedOperationException` because the simulated implementation inherits the default method from `FileStore`. This is **not** a full-disk or out-of-quota condition.
6. `isReadOnly() == false` cannot prove real write operations succeed; the test deliberately shows other queries can still fail.

This is a **deterministic simulation** for learning the API and error handling; on real systems, byte counts, specific exception types, and failure timing depend on the provider. You do not need and should not break real drive connections to test.

## 9. Reading a Real `FileStore`: Machine-Dependent Output, No Fixed Stdout

The following shows how to collect real metrics on an existing directory. This is a **different standalone program**, not a direct addition to the simulation program in Section 8.

Save as **FileStoreInspection.java**:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

public class FileStoreInspection {
    public static void main(String[] args) {
        Path path = Path.of(".").toAbsolutePath().normalize();

        try {
            FileStore store = Files.getFileStore(path);

            System.out.println("store: " + store.name());
            System.out.println("type: " + store.type());
            System.out.println("readOnly: " + store.isReadOnly());
            System.out.println("total bytes: " + store.getTotalSpace());
            System.out.println("usable bytes: " + store.getUsableSpace());
            System.out.println("unallocated bytes: "
                    + store.getUnallocatedSpace());

            try {
                System.out.println("block bytes: " + store.getBlockSize());
            } catch (UnsupportedOperationException ex) {
                System.out.println("block bytes: unsupported");
            }
        } catch (IOException ex) {
            System.err.println(
                    "FileStore query failed: " + ex.getClass().getSimpleName()
            );
        }
    }
}
~~~

Run:

~~~bash
javac FileStoreInspection.java
java FileStoreInspection
~~~

**Do not publish fixed numeric stdout** for this program. Store name, filesystem type, total space, usable/unallocated bytes, and block-size support depend on the machine, container, mount, and provider. On query failure, the program prints the observed `IOException` subtype name. For production needs, log fuller details (path, operation, exception/cause, and timestamp), while avoiding exposing sensitive paths to unauthorized users.

## 10. Do Not Treat a Single `FileStore` Read as a Guarantee of Write Success

An upload flow often needs to estimate space before accepting large data:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean likelyEnoughSpace(
        Path existingTargetDirectory, long bytesNeeded, long reserveBytes)
        throws IOException {

    if (bytesNeeded < 0 || reserveBytes < 0) {
        throw new IllegalArgumentException("negative size");
    }

    FileStore store = Files.getFileStore(existingTargetDirectory);
    long usable = store.getUsableSpace();

    // Avoid adding bytesNeeded + reserveBytes and overflowing long.
    return usable >= bytesNeeded
            && usable - bytesNeeded >= reserveBytes;
}
~~~

This is an **illustrative method inside a class**, not a separate program. A `true` result only means that **by estimate at query time**, the application appears to have enough space for the task after subtracting a reserve margin. It is **not a guarantee that writing will succeed**.

When writing for real:

~~~java
// Illustrative inside a method; target and bytes are already prepared.
try {
    Files.write(target, bytes);
} catch (IOException ex) {
    // Report write failure, handle partial file/cleanup per business contract.
    throw ex;
}
~~~

Regardless of preflight checks, `Files.write` can still throw `IOException`. For large write streams, the application may have already written **partial data** before failure occurs. Design temp-file handling, cleanup, checksum/length verification, and publication as needed, rather than checking space and assuming failure is impossible.

### Note When the Destination Does Not Yet Exist

`Files.getFileStore(path)` queries the storage region **where a file/path exists**. If the file path to be created **does not exist yet**, query an **existing parent directory** that is genuinely where the write is planned. Do not blindly call `Files.getFileStore(newFilePath)` relying on results for a non-existent path; providers may throw `IOException`.

If the path passes through a symlink, a directory is renamed, or a mount changes, the result on the parent directory at T0 still does not guarantee the destination path at T1 belongs to the same file store. Fully resolving path race conditions requires platform-appropriate safe file access/path identity design, not merely re-calling `getFileStore`.

## 11. When to Re-Query vs. When Not to Retry

A sound strategy distinguishes **reading metadata for display** from **data-writing operations with side effects**.

### Displaying Space Status

- Collect on an appropriate cadence, **attaching the measurement timestamp**.
- When `getUsableSpace()` throws `IOException`, display "unavailable" / "unknown" along with diagnostic errors in logs; **never convert it to `0 bytes`**.
- Do not keep displaying stale results as if freshly measured; if keeping old numbers, mark them clearly as **stale** with the last success timestamp.
- When a file store disappears or becomes unreachable, consider re-discovering from the path rather than calling repeatedly on the same stale object.
- Avoid overly tight polling that adds load or spams logs during storage/network outages.

### Query Failing with `IOException`: Should You Retry?

You may retry **a bounded number of times with delay/backoff** when the error is likely transient (such as an intermittent network filesystem), provided you:

1. Ensure the metadata read operation is safe to retry.
2. Verify the source/path is still the intended target.
3. Cap retry attempts and wait times; support cancellation where appropriate.
4. Never mask persistent errors with an infinite loop.
5. Distinguish unsupported-feature errors (`UnsupportedOperationException`) from transient I/O errors: retrying cannot turn an unsupported provider API into a supported one.

When retrying **write operations**, requirements are stricter: if an earlier attempt left partial content, ensure idempotency or cleanup before retrying; never automatically repeat writes without knowing destination state.

## 12. Enumerating All FileStores: Not an Immutable List

Besides querying `FileStore` by `Path`, you can iterate:

~~~java
import java.nio.file.FileStore;
import java.nio.file.FileSystems;

for (FileStore store : FileSystems.getDefault().getFileStores()) {
    try {
        System.out.println(store.name() + ": "
                + store.getUsableSpace() + " bytes");
    } catch (IOException ex) {
        System.err.println("Cannot query store: " + store.name());
    }
}
~~~

This is an illustrative snippet inside a method. Per the `FileSystem.getFileStores()` contract:

- File store ordering is **not guaranteed**.
- The list can change during the JVM's lifetime due to mounts, unmounts, removable devices, or providers.
- When a store is inaccessible due to an I/O error, **the iterator may omit that store** rather than necessarily throwing `IOException` during iteration.
- Even for a store already enumerated, a subsequent `getUsableSpace()` call can still throw `IOException`.

Therefore, "store not appearing in the enumeration" **does not conclusively prove** the device does not exist. Nor should a once-enumerated set be treated as a complete, fixed inventory for all times.

If you need the storage region of **a specific path**, `Files.getFileStore(path)` is generally more direct than matching store names from the list.

## 13. Monitoring, Logging, and Actionable Error Handling

Good error reporting distinguishes:

| Status | Meaning | Appropriate Action |
| --- | --- | --- |
| `OK` | Metrics read at measurement time | Use metrics for display / preliminary assessment |
| `IO_ERROR` | Failed to query an attribute | Log operation and cause; do not use fake values |
| `UNSUPPORTED` | Provider lacks secondary attribute, e.g., block size | Hide secondary metric or show "not available" |
| `STALE` | Only previously measured value remains | Show timestamp, attempt controlled refresh |
| `READ_ONLY` | File store reports read-only | Do not schedule writes; still handle other errors |
| `WRITE_FAILED` | Actual write operation failed | Handle cleanup/transaction state, report error |

A measurement architecture typically separates **measurement results** from **query errors**, such as a record containing `measuredAt`, `totalBytes`, `usableBytes`, `unallocatedBytes`, `status`, and `errorType`. If a measurement fails, do not emit a record with `usableBytes=0` without clearly indicating it was unmeasured.

When collecting inside containers, NAS, or network shares, effective process limits/quotas may differ from expectations of "whole-machine free disk". Rely on metrics describing **usability by the JVM** and still evaluate actual write operations.

### Must FileStore Be Re-Queried on Every UI Read?

Not necessarily. A dashboard can cache briefly with a timestamp; caching is a decision about **data freshness**, not turning values immutable. For sensitive decisions like preparing a large upload, measure as close to use time as possible without mistaking it for a write guarantee.

## 14. Common Misconceptions

| Misconception | Reality | How to Handle |
| --- | --- | --- |
| "Once a FileStore is obtained, future queries won't fail." | Storage, paths, and providers can change. | Catch `IOException` when re-querying. |
| "`getUsableSpace` is bytes reserved for the application." | It is only a current estimate/hint. | Still catch errors in the actual write operation. |
| "`total`, `usable`, `unallocated` are an atomic snapshot." | Three calls happen at different times. | Display as observed measurements; assert no concurrency invariant. |
| "`getUnallocatedSpace` equals bytes I am allowed to write." | Not necessarily, due to quotas/permissions/limits. | Use `getUsableSpace` to gauge JVM write ability. |
| "`isReadOnly() == false` means every write will succeed." | Directory permissions, quotas, and I/O errors can still block writes. | Attempt the write and handle `IOException`. |
| "Java 10 `getBlockSize` is always supported." | By default it can throw `UnsupportedOperationException`. | Provide a fallback / report unsupported. |
| "A moved path still maps accurately to the old FileStore." | Javadoc gives no guarantee after deletion or move to another store. | Re-fetch FileStore for the current path when needed. |
| "A file store missing from the list means it doesn't exist." | Iterator may skip inaccessible stores. | Use appropriate authoritative sources and unknown status. |
| "On query error, free space equals 0." | Query failure is **unknown**, not 0 bytes free. | Separate metrics from status/error. |
| "Retrying until IOException disappears is safe." | False for many errors; can hang threads and hide outages. | Bounded retries, backoff, alerting. |
| "Sufficient preflight free space lets you skip try/catch around writes." | TOCTOU can still cause writes to fail. | Catch errors at execution point and clean up partial files. |
| "FileStore name/type identifies volumes across all OSes." | `name()`, `type()` are provider-specific. | Use paths/providers and proper metadata instead of hardcoding. |

## 15. Self-Check

### Exercise 1 — Three Measurements

Suppose the same `FileStore` successively returns from `getUsableSpace()`: `1000L`, `700L`, and then throws `IOException`.

- A. May you cache `1000` and claim it is the current space on the third attempt?
- B. What should be recorded when the third query fails?
- C. If you need to create a 500-byte file and the second read returned 700 bytes, can you guarantee the write succeeds?

**Answer:** A = no, metrics can change; B = an unqueryable status, optionally keeping the old measurement **labeled stale with a timestamp**; C = no, because of TOCTOU, quotas, and other I/O errors.

### Exercise 2 — Exception Types

~~~java
try {
    long block = store.getBlockSize();
} catch (UnsupportedOperationException ex) {
    // ?
} catch (IOException ex) {
    // ?
}
~~~

**Answer:** the first branch handles **the provider not supporting the block-size attribute**; the second branch handles **I/O errors** during the query. The two states must not be conflated.

### Exercise 3 — File Moved to Another Volume

An application obtains `FileStore a = Files.getFileStore(path)`, after which another process moves the file referenced by `path` to another storage region. Can you trust that all operations on `a` still accurately describe the file's new location?

**Answer:** no. Behavior after the path is deleted or moved to another file store is **implementation-specific/unguaranteed** per Javadoc. When info for the new location is needed, re-identify it from the current path and handle errors/race conditions.

### Exercise 4 — Enumerating Stores

`FileSystems.getDefault().getFileStores()` returns two stores. Earlier the dashboard displayed three stores. Is that sufficient proof to conclude the third store was completely deleted?

**Answer:** no. File stores can change during the JVM lifecycle; the iterator may omit stores inaccessible due to I/O errors. Cross-check using appropriate data sources and query statuses.

### Exercise 5 — Estimating Before Upload

When `getUsableSpace()` reports enough room to write, what should the application code do next?

**Answer:** proceed **if other business conditions are valid**, while still catching errors during the actual data write and handling cleanup/partial output. FileStore metrics only assist preliminary decisions; they do not grant write permissions or reserve space.

## 16. Takeaways and Official Documentation

- `Files.getFileStore(Path)` and `FileStore` space methods can throw **checked `IOException`**.
- `FileStore.getBlockSize()` has existed since **Java 10**; besides `IOException`, account for `UnsupportedOperationException` when unsupported.
- `getUsableSpace()` and `getUnallocatedSpace()` are **dynamic metrics/hints** that can quickly grow stale due to other I/O; they cannot guarantee write success.
- `getTotalSpace()` is total bytes of the file store at query time; do not treat the file system as immutable.
- When a path is deleted or moved to a different store, the behavior of the old `FileStore` object **is not guaranteed**.
- `FileSystem.getFileStores()` has no fixed ordering, can change with mounts, and may omit inaccessible stores.
- Pre-write space checks **do not replace** I/O error handling during the actual write.
- When a query fails, distinguish **UNKNOWN/IO_ERROR** from "0 bytes remaining"; when stale data is displayed, attach a stale label and measurement timestamp.
- Design bounded retries with limits and verify retry side effects, especially for write operations that may leave partial files.

Current standard documentation:

- [Java SE 17 — `FileStore`, `getTotalSpace`, `getUsableSpace`, `getUnallocatedSpace`, `getBlockSize`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileStore.html)
- [Java SE 25 — `FileStore`, `IOException` contract and dynamic space](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/FileStore.html)
- [Java SE 17 — `Files.getFileStore(Path)`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html#getFileStore(java.nio.file.Path))
- [Java SE 17 — `FileSystem.getFileStores()`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html#getFileStores())
- [Java SE 17 — `IOException`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/io/IOException.html)

**Conclusion:** `FileStore` lets you **observe** storage state without locking that state or guaranteeing future write outcomes. To write safe code, handle `IOException`, distinguish unsupported APIs, accept that metrics can grow stale, and always catch errors at the **actual file operation**.
