# UnsupportedOperationException When a FileStore Provider Does Not Support an Operation (Java 10+)

## 1. Problem and Objectives

`java.nio.file.FileStore` is the Java NIO.2 abstraction representing a storage region: a drive, partition, volume, storage pool, mounted file system, or a type of storage implemented by a *file system provider*. Applications can use it to read capacity information, storage type, read-only status, and certain file-system-specific attributes.

Since **Java 10**, `FileStore` includes `getBlockSize()` to query the **number of bytes in one block** of the storage region. However, a valid `FileStore` is **not required** to support this query. If the provider does not implement the feature, the call can throw:

```text
java.lang.UnsupportedOperationException
```

This is not necessarily a Java bug or a failing drive: it may simply mean **the queried capability does not exist in this provider**. The current Java SE contract permits that behavior.

This lesson focuses on:

1. Why `FileStore.getBlockSize()` can throw `UnsupportedOperationException`, even on recent JDKs.
2. Similar situations when reading optional attributes via `FileStore.getAttribute(String)`.
3. How to distinguish **unsupported feature** from **I/O failure**, **non-existent attribute**, or **unavailable view**.
4. Using `supportsFileAttributeView(...)` and `getFileStoreAttributeView(...)` properly without confusing them with `getBlockSize()` support.
5. Designing APIs with an "unknown/unsupported" outcome instead of guessing a block size or hiding errors.
6. Writing Java 10+ examples that **run consistently across all operating systems** using a simulated FileStore, then applying them to real `Files.getFileStore(path)` calls.
7. Testing success, unsupported, and I/O error branches; handling capability differences across local disks, network filesystems, in-memory filesystems, and custom providers.

All knowledge in this lesson relies on APIs **still applicable in modern Java**. No obsolete APIs or legacy workarounds are needed.

## 2. How Does FileStore Relate to FileSystemProvider?

A `Path` belongs to a `FileSystem`, and a `FileSystem` has a provider coordinating I/O behavior. A FileStore corresponds to the storage region containing that path:

```java
import java.nio.file.Files;
import java.nio.file.FileStore;
import java.nio.file.Path;
import java.nio.file.Paths;

Path location = Paths.get(".").toAbsolutePath().normalize();
FileStore store = Files.getFileStore(location);
```

This is a snippet to place inside a method that handles `IOException`; it is not a standalone Java file.

There are many valid implementation types:

- The default file system provider on various environments.
- Local volumes, network drives, or storage regions mounted through the OS.
- Filesystems implemented by libraries or applications, such as an in-memory filesystem.
- Providers exposing only a subset of metadata that the OS or underlying system allows querying.

Hence **the very same program** may receive block size information in environment A, yet encounter `UnsupportedOperationException` in environment B. Do not write code based on the assumption "it worked on my machine so every FileStore has a block size".

`Files.getFileStore(path)` can also fail due to I/O, permissions, or storage state. Simply **obtaining a FileStore object** does not mean every optional piece of metadata can be read.

### Core Methods to Recognize

| Method | Meaning | Key Points |
| --- | --- | --- |
| `name()` | Storage region name | Content is implementation-dependent |
| `type()` | Storage region type | Do not treat this string as an official feature flag |
| `isReadOnly()` | Read-only status | Do not infer block size from it |
| `getTotalSpace()` | Total capacity, in bytes | May throw `IOException` |
| `getUsableSpace()` | Bytes usable from the JVM's perspective | Only an advisory metric at a point in time |
| `getUnallocatedSpace()` | Unallocated bytes | Also an advisory metric that can change quickly |
| `getBlockSize()` | Bytes per block | **May throw `UnsupportedOperationException`** |
| `supportsFileAttributeView(...)` | Does it support a **file attribute view**? | Not a test for `getBlockSize` |
| `getFileStoreAttributeView(Class)` | Retrieves a **FileStore attribute view** | Returns `null` if the view is absent |
| `getAttribute(String)` | Reads a FileStore attribute by name | May throw `UnsupportedOperationException` |

Read the Javadoc of **each method** individually rather than applying one exception rule to the whole class.

## 3. Special Mechanism of getBlockSize() Since Java 10

Signature:

```java
public long getBlockSize() throws java.io.IOException
```

Contract:

- If supported and read successfully, returns a **positive** value representing the number of **bytes per block** of the FileStore.
- If an I/O error occurs, may throw `IOException`.
- If the operation is not supported, throws `UnsupportedOperationException`.
- The method was introduced in **Java 10**. It remains a valid API in current Java SE.

A crucial detail in the official Javadoc:

> The implementation in this class throws UnsupportedOperationException.

This means the **default implementation in the FileStore class itself** throws `UnsupportedOperationException`. A subclass/provider wishing to expose block size must override the method according to the appropriate contract. Because it is a concrete method with a default implementation, a provider that does not override it can still be a valid FileStore implementation, yet **block size cannot be queried through that method**.

That is why you should not infer that:

- "Upgrading the JDK automatically makes providers support it."
- "`getTotalSpace()` works, so `getBlockSize()` definitely works."
- "`supportsFileAttributeView("basic")` returns true, so all FileStore info is available."
- "FileStores on Linux/Windows/macOS must always return `4096`."
- "If `getBlockSize()` fails, the filesystem is broken."

Instead, treat block size as **optional metadata**. The absence of that metadata should be expressed as "unsupported/unknown", never by recording an unsubstantiated number.

## 4. UnsupportedOperationException Is Not Like IOException

These two situations differ in **meaning**, retry behavior, and reporting:

### UnsupportedOperationException

```java
try {
    long blockSize = store.getBlockSize();
    System.out.println(blockSize);
} catch (UnsupportedOperationException ex) {
    System.out.println("Block size is not supported by this FileStore");
}
```

This snippet assumes `store` is already declared and the enclosing method handles `IOException`.

- `UnsupportedOperationException` is an **unchecked exception** under `RuntimeException`.
- It reports that **the operation is not supported**; it does not automatically prove physical storage failure.
- Retrying repeatedly on the same provider and configuration **usually will not make the feature appear**. Retry only when there is a clear reason involving a provider/environment change or a defined strategy.

### IOException

```java
try {
    long blockSize = store.getBlockSize();
    System.out.println(blockSize);
} catch (UnsupportedOperationException ex) {
    System.out.println("Unsupported capability");
} catch (java.io.IOException ex) {
    System.err.println("I/O failed while reading block size: " + ex.getMessage());
}
```

- `IOException` is a **checked exception**.
- It indicates an error occurred during the I/O query itself, not necessarily that the feature does not exist.
- If the data is required for business logic, usually **propagate the error to the caller** or let a boundary manage policy-driven retries. Never silently return a fake number.

**Do not catch generic `Exception`, log it, and return `4096` or `0` for all cases.** Doing so loses the distinction between "unsupported" and "currently failing", corrupting monitoring and data-allocation decisions.

A classification table:

| Situation | Java Signal | Recommended Handling |
| --- | --- | --- |
| Provider has block size | Returns `long > 0` | Use the data as current metadata |
| Provider lacks the feature | `UnsupportedOperationException` | Record `UNKNOWN/UNSUPPORTED` or skip optional feature |
| I/O failure | `IOException` | Report error or apply policy-based retry |
| Getting FileStore from Path fails | `Files.getFileStore` may throw `IOException` | Diagnose path/FS/permissions |
| Attribute name unsupported | `getAttribute` may throw `UnsupportedOperationException` | Do not guess attribute value |
| FileStoreAttributeView unavailable | `getFileStoreAttributeView` returns `null` | Check for null before using |

## 5. Reading Optional Metadata with OptionalLong

A deliberate way to design a contract for potentially absent information is `OptionalLong`:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.util.OptionalLong;

static OptionalLong readBlockSize(FileStore fileStore) throws IOException {
    try {
        return OptionalLong.of(fileStore.getBlockSize());
    } catch (UnsupportedOperationException unsupported) {
        return OptionalLong.empty();
    }
}
```

This is a method that can be placed in a Java class; a full runnable version is in Section 11.

Benefits:

1. A positive value is returned when supported by the provider.
2. The **unsupported** case becomes `OptionalLong.empty()`.
3. `IOException` **is preserved and propagated to the caller**, rather than disguised as "unsupported".
4. No need to use `0`, `-1`, or a guessed block size as a sentinel.
5. The caller decides whether this metadata is mandatory for its functionality.

Usage example:

```java
OptionalLong blockSize = readBlockSize(store);

if (blockSize.isPresent()) {
    System.out.println("Block size: " + blockSize.getAsLong() + " bytes");
} else {
    System.out.println("Block size: unknown (provider unsupported)");
}
```

This snippet assumes `store` and `readBlockSize` are available; the code sits inside a method declaring/catching `IOException`.

**Important note on semantics:** `OptionalLong.empty()` in this example is defined specifically as "unsupported" because the wrapper catches only that exception. If an application wants to distinguish multiple states such as "not attempted", "denied by permissions", "unsupported", and "I/O failure", design a result type with an explicit status enum and cause rather than collapsing every case into `OptionalLong.empty()`.

## 6. Distinguishing FileAttributeView Support from Block Size

`FileStore` has two overloads:

```java
boolean supportsFileAttributeView(
        Class<? extends java.nio.file.attribute.FileAttributeView> type);

boolean supportsFileAttributeView(String name);
```

They query support for a **file attribute view**, such as `BasicFileAttributeView` or the name `"basic"`, not the capability of every `FileStore` method.

Per specification, checking `BasicFileAttributeView` or `"basic"` returns `true`. Yet **that does not guarantee `getBlockSize()` is supported**.

```java
boolean basicAvailable =
        store.supportsFileAttributeView(
                java.nio.file.attribute.BasicFileAttributeView.class);

// Do not infer:
// if (basicAvailable) store.getBlockSize(); // Not guaranteed.
```

On some non-local filesystems, the Javadoc also notes that the default provider's ability to detect file attribute views may have accuracy limitations. Thus checking a view is only appropriate for **that view's functionality**, not a promise replacing `try/catch` around optional metadata calls.

**There is no standard `FileStore.supportsGetBlockSize()` method.** When an application needs to probe this capability, call `getBlockSize()` at a controlled boundary and handle `UnsupportedOperationException` explicitly.

## 7. FileStoreAttributeView and getAttribute(String) Are Two Different Mechanisms

Besides file attribute views for files, FileStore also has **store attribute views**:

```java
<V extends java.nio.file.attribute.FileStoreAttributeView> V
        getFileStoreAttributeView(Class<V> type)
```

According to the Javadoc, it returns **a view object** if available, or **`null`** when the requested view does not exist.

Hence:

```java
// Assumes VendorStoreView is a provider's FileStoreAttributeView subtype.
VendorStoreView view = store.getFileStoreAttributeView(
        VendorStoreView.class);

if (view == null) {
    // View absent; do not dereference.
}
```

This code is **illustrative** with a custom `VendorStoreView` interface not built into Java SE. Section 11 defines a simulated interface so it compiles and runs.

The other mechanism is:

```java
Object value = store.getAttribute("view-name:attribute-name");
```

Attribute names have the form `view-name:attribute-name`. When the view is unavailable or the attribute cannot be read, `getAttribute` may throw **`UnsupportedOperationException`**; on I/O errors, it may throw **`IOException`**. Reading an attribute can also return `null` if the **attribute actually has a null value** under the provider contract.

The Javadoc's example is a ZFS attribute if the corresponding view is supported:

```java
// Illustrative only for a provider that genuinely supports the attribute:
// boolean compression = (Boolean) store.getAttribute("zfs:compression");
```

Do not copy this line into a cross-platform application and assume every FileStore understands `"zfs:compression"`. Custom attributes must be governed by the provider/OS contract, and return types should be checked before casting when values come from an uncontrolled provider.

**Do not equate the three ways of signaling unavailability:**

| Mechanism | Method | When Unavailable |
| --- | --- | --- |
| Block size | `getBlockSize()` | `UnsupportedOperationException` |
| Store attribute read by name | `getAttribute("view:attr")` | `UnsupportedOperationException` |
| Strongly typed store attribute view | `getFileStoreAttributeView(View.class)` | `null` |
| File attribute view capability | `supportsFileAttributeView(...)` | `false` if unsupported; `basic` is guaranteed true |

`getFileStoreAttributeView` and `supportsFileAttributeView` refer to **two different kinds of views**. Do not use one as a general probe for the other.

## 8. Do Not Use Unsupported Block Size to Guess Allocation or Quotas

Some programs miscalculate:

```java
long block = store.getBlockSize();
long estimatedAllocated = (fileSize + block - 1) / block * block;
```

This is **not** an allocation formula guaranteed by Java SE across all filesystems. Beyond the risk that `getBlockSize()` is unsupported, this calculation can also be wrong because:

- **Sparse files** have holes that do not occupy physical blocks matching their logical size.
- Compression, deduplication, copy-on-write, metadata, and custom allocation mechanisms.
- Physical data size may differ from logical file size and reported block units.
- Filesystems may have multiple storage layers or complex allocation rules.
- The addition `fileSize + block - 1` can also **overflow `long`** for very large values.

Block size is only **one kind of FileStore metadata**, not a contract accurately predicting the exact bytes used by a file.

Similarly, `getUsableSpace()` and `getUnallocatedSpace()` return **advisory hints at query time**, with no guarantee that a future write will succeed. Space can change due to other processes, quotas, permissions, or I/O errors. Do not treat those APIs as "guaranteed writable N bytes".

If the goal is checking quotas or file-creation ability, design specific checks and **still handle errors from the actual write operation**.

## 9. Accessing a Real FileStore: Code to Contract, Not by Guessing the Environment

Example reading the block size of the storage region containing the working directory:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.FileStore;
import java.nio.file.Paths;

var path = Paths.get(".").toAbsolutePath().normalize();

try {
    FileStore store = Files.getFileStore(path);
    try {
        long bytes = store.getBlockSize();
        System.out.println("Block size: " + bytes + " bytes");
    } catch (UnsupportedOperationException unsupported) {
        System.out.println("Block size: unsupported by this provider");
    }
} catch (IOException ioFailure) {
    System.err.println("Cannot query storage: " + ioFailure.getMessage());
}
```

This snippet illustrates statements inside a method; it is not a standalone runnable file.

**Do not publish fixed stdout** for an example running against a real FileStore: name, type, and block size depend on the filesystem/provider/OS. On a real volume, `getBlockSize()` might return a positive number; on another provider, it might throw `UnsupportedOperationException`.

In restricted-permission applications, the operation may also be denied by the environment's security mechanisms. Do not equate permission issues with a metadata feature not being implemented by the provider.

If you want to print additional diagnostics:

```java
System.out.println("name=" + store.name());
System.out.println("type=" + store.type());
System.out.println("readOnly=" + store.isReadOnly());
```

These details serve diagnostics, yet **must not be used as an official feature detector for getBlockSize()**. Code reviews should require exception handling grounded in the contract of the specific call used.

## 10. Designing Responsible Fallback Behavior

Separate two categories of needs.

### Category A — Block Size Only for Display/Observation

A storage management application displays fields such as:

```text
Capacity: 1 TB
Usable: 250 GB
Block size: UNKNOWN
```

When unsupported, displaying `UNKNOWN` or `Unsupported` is appropriate. **Do not display `0 B`**, because a supported `getBlockSize()` must return a positive number and `0` looks like a real measurement.

You can design:

```java
static java.util.OptionalLong optionalBlockSize(FileStore store)
        throws java.io.IOException {
    try {
        return java.util.OptionalLong.of(store.getBlockSize());
    } catch (UnsupportedOperationException ignored) {
        return java.util.OptionalLong.empty();
    }
}
```

If the I/O query fails, the exception propagates so the dashboard classifies it as **ERROR** instead of showing `UNKNOWN`.

### Category B — Block Size Is a Mandatory Precondition of an Algorithm

If an operation **genuinely requires exact block size**, receiving `UnsupportedOperationException` should lead to **rejecting the operation or switching to an alternative algorithm with an appropriate contract**. Do not silently use `4096` as a universal constant.

Policy example:

```java
static long requiredBlockSize(FileStore store)
        throws java.io.IOException {
    try {
        return store.getBlockSize();
    } catch (UnsupportedOperationException ex) {
        throw new IllegalStateException(
                "This operation requires block-size metadata", ex);
    }
}
```

This turns the exception into a descriptive business-level failure while **preserving the original cause**. Only do this when an unskippable precondition truly exists.

**Note:** If the algorithm can operate correctly without knowing block size, it is better to design a fallback path independent of this metadata rather than throwing an unnecessary exception.

## 11. Complete Java 10+ Program: Verifying Supported/Unsupported and I/O Errors

Do not write tests that rely on whether a CI machine happens to have a FileStore throwing `UnsupportedOperationException`. Some machines return block size, others do not; such tests are flaky.

Instead, create a **purpose-built simulated FileStore**:

- `SyntheticStore` implements only the abstract members; it **does not override** `getBlockSize()`, thereby inheriting the default implementation that throws `UnsupportedOperationException`.
- `SupportedStore` overrides it to return a positive block size.
- `FailingStore` overrides it to throw `IOException` to test the error branch.
- `getAttribute` simulates one valid attribute and one unsupported attribute.
- `getFileStoreAttributeView` returns `null` per contract when a view is unavailable.

Create **`FileStoreUnsupportedDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.FileAttributeView;
import java.nio.file.attribute.FileStoreAttributeView;
import java.util.OptionalLong;

public final class FileStoreUnsupportedDemo {
    interface VendorStoreView extends FileStoreAttributeView { }

    static class SyntheticStore extends FileStore {
        @Override public String name() { return "synthetic"; }
        @Override public String type() { return "test"; }
        @Override public boolean isReadOnly() { return false; }
        @Override public long getTotalSpace() { return 1_000_000L; }
        @Override public long getUsableSpace() { return 700_000L; }
        @Override public long getUnallocatedSpace() { return 800_000L; }

        @Override
        public boolean supportsFileAttributeView(
                Class<? extends FileAttributeView> type) {
            return type == BasicFileAttributeView.class;
        }

        @Override
        public boolean supportsFileAttributeView(String name) {
            return "basic".equals(name);
        }

        @Override
        public <V extends FileStoreAttributeView> V getFileStoreAttributeView(
                Class<V> type) {
            return null;
        }

        @Override
        public Object getAttribute(String attribute) throws IOException {
            if ("demo:mode".equals(attribute)) {
                return "test-only";
            }
            throw new UnsupportedOperationException("Unknown store attribute");
        }

        // Does not override getBlockSize(): inherits FileStore's default.
    }

    static final class SupportedStore extends SyntheticStore {
        @Override public long getBlockSize() { return 4096L; }
    }

    static final class FailingStore extends SyntheticStore {
        @Override public long getBlockSize() throws IOException {
            throw new IOException("simulated I/O error");
        }
    }

    static OptionalLong readBlockSize(FileStore fileStore) throws IOException {
        try {
            return OptionalLong.of(fileStore.getBlockSize());
        } catch (UnsupportedOperationException unsupported) {
            return OptionalLong.empty();
        }
    }

    static String describeBlockSize(FileStore fileStore) throws IOException {
        OptionalLong value = readBlockSize(fileStore);
        return value.isPresent() ? value.getAsLong() + " bytes" : "UNKNOWN";
    }

    public static void main(String[] args) throws Exception {
        var legacyProvider = new SyntheticStore();
        System.out.println("basicView=" +
                legacyProvider.supportsFileAttributeView(BasicFileAttributeView.class));
        System.out.println("unsupportedBlockSize=" +
                describeBlockSize(legacyProvider));
        System.out.println("totalSpace=" + legacyProvider.getTotalSpace());
        System.out.println("supportedCustomAttribute=" +
                legacyProvider.getAttribute("demo:mode"));

        try {
            legacyProvider.getAttribute("vendor:compression");
        } catch (UnsupportedOperationException expected) {
            System.out.println("unsupportedAttribute=UnsupportedOperationException");
        }

        System.out.println("missingStoreView=" +
                (legacyProvider.getFileStoreAttributeView(VendorStoreView.class) == null));
        System.out.println("supportedBlockSize=" +
                describeBlockSize(new SupportedStore()));

        try {
            describeBlockSize(new FailingStore());
        } catch (IOException expected) {
            System.out.println("blockIoError=" + expected.getMessage());
        }
    }
}
```

Run with a JDK supporting Java 10 compilation:

```bash
javac --release 10 FileStoreUnsupportedDemo.java
java FileStoreUnsupportedDemo
```

**Exact stdout verified by compiling and running:**

```text
basicView=true
unsupportedBlockSize=UNKNOWN
totalSpace=1000000
supportedCustomAttribute=test-only
unsupportedAttribute=UnsupportedOperationException
missingStoreView=true
supportedBlockSize=4096 bytes
blockIoError=simulated I/O error
```

### Analysis of Each Output Line

1. `basicView=true` illustrates that a FileStore can support `BasicFileAttributeView`. This **does not imply** it supports block size.
2. `unsupportedBlockSize=UNKNOWN` is the `SyntheticStore` branch that did not override `getBlockSize()`; throwing `UnsupportedOperationException` comes from **FileStore's default implementation**.
3. `totalSpace=1000000` shows a provider can return space metrics while still **not supporting** block size.
4. `supportedCustomAttribute=test-only` is a `demo:mode` attribute defined by the **simulated** provider, not a universal Java SE attribute.
5. `unsupportedAttribute=UnsupportedOperationException` illustrates that `getAttribute` can reject view/attribute names unsupported by the provider.
6. `missingStoreView=true` shows `getFileStoreAttributeView`-style APIs returning `null` when a view is absent, **distinct from** `getAttribute`'s exception path.
7. `supportedBlockSize=4096 bytes` is the case where a subclass overrides and returns data. **4096 is only a fixture value**, not a mandatory value across all filesystems.
8. `blockIoError=simulated I/O error` proves the wrapper does not swallow `IOException`. If a provider supports the query yet execution fails, the caller still sees that error.

**Why is the simulated demo reliable?** Because it tests the branches defined by the API **without depending on the machine running the test**. A complementary integration test on a real filesystem should verify that the code handles either a valid block size or `UnsupportedOperationException`, rather than hardcoding an exact number.

All APIs in the program have existed since Java 10 or earlier and remain present on modern JDKs.

## 12. Testing Real Providers: Do Not Assert Specific Values

In integration tests or diagnostics tools, you can retrieve a FileStore from a real `Path`:

```java
var store = java.nio.file.Files.getFileStore(
        java.nio.file.Paths.get(".").toAbsolutePath().normalize());

try {
    long size = store.getBlockSize();
    if (size <= 0) {
        throw new AssertionError("Provider returned non-positive block size");
    }
    System.out.println("Block size=" + size);
} catch (UnsupportedOperationException unsupported) {
    System.out.println("Block size not supported here");
}
```

This snippet is placed inside a method handling `IOException`. Its output is **environment-dependent**, so this lesson **does not** claim this part's stdout is fixed.

Proper testing practices:

- **Supported** branch: check only that block size is positive; do not assert it always equals `4096` or `512`.
- **Unsupported** branch: confirm the application reports `UNKNOWN` and skips block-size-dependent calculations.
- **I/O failure** branch: simulate it to verify code does not swallow errors; simulating real storage failure is hard and unnecessary.
- Cross-platform providers: run on the product's important filesystem types if possible; do not treat tests on one machine as proof that all providers behave identically.

If you need to test filesystem-specific attributes, run those cases only on providers documented to support them; filesystems lacking the attribute represent a **normal unsupported case** within optional APIs.

## 13. Feature Support Is Not a Permanent System-Wide Flag

Do not set a global flag like `BLOCK_SIZE_SUPPORTED=true` merely because querying one FileStore succeeded. The same application may interact with:

- Multiple drives or mount points.
- Multiple different providers inside one JVM.
- Files on network or virtual filesystems.
- Runtime configurations changing after mount/unmount or environment switches.

Metadata readability is a **property of the FileStore/provider and query context**, not identical across all `Path`s in an application.

If caching, scope the cache to the FileStore/path object or appropriate storage identity, with a refresh strategy if the environment changes. Do not use `name()`/`type()` as an absolute cache key across all providers because formatting and uniqueness of those strings are not universally guaranteed by Java SE.

For a dashboard observing multiple volumes, one volume A lacking block size should not cause the whole dashboard to fail when that metadata is merely supplemental. However, if a business operation **requires** block size, halt the dependent feature explicitly.

## 14. Do Not Hide Errors with an Overly Broad Catch

Anti-pattern:

```java
try {
    return store.getBlockSize();
} catch (Exception ex) {
    return 4096;
}
```

This is an illustrative snippet placed inside a method returning `long` with `store` declared.

Problems:

1. `Exception` catches both `IOException` and `UnsupportedOperationException`, conflating two distinct causes.
2. `4096` is merely an **assumption**, with no guarantee of accuracy.
3. Logs/metrics can no longer separate a provider lacking a feature from failing storage.
4. Calculations using a fake block size can make wrong decisions, especially regarding performance, allocation, or quotas.
5. If a process needs fail-fast behavior, a silent default lets errors propagate further before discovery.

Better approach:

```java
static java.util.OptionalLong blockSizeIfAvailable(
        java.nio.file.FileStore store) throws java.io.IOException {
    try {
        return java.util.OptionalLong.of(store.getBlockSize());
    } catch (UnsupportedOperationException unsupported) {
        return java.util.OptionalLong.empty();
    }
}
```

And at the call site:

```java
var blockSize = blockSizeIfAvailable(store);

if (blockSize.isPresent()) {
    // Use the value returned by the provider.
} else {
    // Skip optional work or report unknown; do not guess.
}
```

**Note on catch boundaries:** Place `try/catch` tightly around **the exact call that can throw UnsupportedOperationException**. Do not wrap a long block of business logic, because an `UnsupportedOperationException` thrown elsewhere may indicate a genuine programming bug rather than "missing metadata".

## 15. Metrics, Logging, and API Responses

In storage observability systems, states should be recorded clearly:

| Block Size Measurement Status | Meaning | Suggested Display |
| --- | --- | --- |
| `AVAILABLE` | Read a positive block size | "4096 B" or the actual returned value |
| `UNSUPPORTED` | Provider does not support the operation | "N/A — unsupported" |
| `ERROR` | I/O failure during query | "Query failed" with logged cause |
| `NOT_QUERIED` | No query requested yet | "Not measured" |

Do not use `0` for all three data-absent states, because 0 looks like a valid measurement. You can use `OptionalLong` for supported/unsupported and a separate exception channel for errors. If all four states are needed, define a result type with an appropriate enum and fields.

Logging principles:

- Do not spam logs on every refresh cycle when a provider is consistently unsupported; that may be a normal system characteristic.
- Log I/O exceptions with sufficient diagnostic context without arbitrarily exposing sensitive information.
- If the system requires metadata SLAs, alert proportionately to feature criticality; do not equate unsupported with a broken volume.
- Do not build tight retry loops for an unsupported operation.

## 16. Common Mistakes in Lessons and Code Reviews

**Mistake 1 — Assuming that because `getBlockSize()` has existed since Java 10, every provider must support it.** Wrong. The default implementation of `FileStore` throws `UnsupportedOperationException`; providers do not have to override it.

**Mistake 2 — Catching `IOException` while forgetting `UnsupportedOperationException`.** Wrong. `UnsupportedOperationException` is unchecked; declaring `throws IOException` does not handle it automatically.

**Mistake 3 — Catching every exception and returning `4096`.** Wrong. That is an assumed number, not a universal filesystem contract.

**Mistake 4 — Using `supportsFileAttributeView("basic")` as a check for block size.** Wrong. That is a capability of file attribute views, not `getBlockSize`.

**Mistake 5 — Calling `getFileStoreAttributeView(...)` without checking for null.** Wrong. The API explicitly returns null when the view is absent; do not invoke methods on null.

**Mistake 6 — Calling `getAttribute("zfs:compression")` on every volume.** Wrong. That attribute and view are provider-dependent, not a universal Java feature.

**Mistake 7 — Treating `getAttribute` returning null and throwing UnsupportedOperationException as the same.** Not necessarily: null can be a **valid value** of an attribute; the exception indicates reading the view/attribute is unsupported.

**Mistake 8 — Thinking block size is the number of bytes a specific file occupies on disk.** Wrong. Sparse files, compression, and filesystem metadata can create large differences.

**Mistake 9 — Assuming `getUsableSpace()` guarantees that many bytes can be written.** Wrong. It is an advisory hint that can change immediately after reading.

**Mistake 10 — Testing block size against the number on a developer's machine.** Wrong. Integration tests must allow the unsupported branch, while unit tests use simulation.

**Mistake 11 — Using `store.name()` or `store.type()` to infer whether a provider supports the feature.** Wrong. Those strings are implementation-dependent and do not form an official block-size detection API.

**Mistake 12 — Putting a broad `catch (UnsupportedOperationException)` around an entire workflow.** Wrong. Exceptions from other business steps may be swallowed, masking programming bugs.

**Mistake 13 — Treating unsupported as an access permission error.** Do not assume that. Unsupported indicates the operation is not provided; permission/I/O errors must be classified separately per each API's contract.

**Mistake 14 — Closing or disposing of a FileStore like a resource.** `FileStore` is a storage descriptor object, not a stream needing `close()`. Concrete resources like `FileChannel`/`InputStream` must be managed under their own contracts.

## 17. Pre-Deployment Checklist

- [ ] Identified which **metadata is optional** and which is mandatory.
- [ ] `getBlockSize` is called in a tight `try` block with a dedicated `catch UnsupportedOperationException`.
- [ ] `IOException` is not coerced into "unsupported"; callers/handlers have a clear policy.
- [ ] Unsupported results are represented with `OptionalLong.empty()` or an explicit status, never a fake block size.
- [ ] Not relying on `supportsFileAttributeView` to infer block-size readability.
- [ ] Checking for `null` when using `getFileStoreAttributeView`.
- [ ] Checking specific contracts when using `getAttribute("view:attribute")`.
- [ ] Not making provider-specific attributes a universal prerequisite across all filesystems.
- [ ] Not inferring actual disk allocation, quotas, or write guarantees from block size.
- [ ] Unit tests cover success, UOE, and IOException using a deterministic mock/synthetic provider.
- [ ] Cross-platform integration tests exist when the application targets multiple FileStore types.
- [ ] Observability distinguishes supported, unsupported, and error, avoiding unnecessary retries/log spam.
- [ ] Behavior is not branched on unstandardized `name/type` strings.
- [ ] Tests do not hardcode asserting `4096` on real providers.

## 18. Self-Check Questions and Answers

**Question 1.** On Java 10+, does `FileStore.getBlockSize()` always return a positive number?

**Answer:** No. When supported and successful, it returns a positive byte count; if unsupported, it throws `UnsupportedOperationException`, and I/O errors can cause `IOException`.

**Question 2.** Why can a FileStore subclass that does not override `getBlockSize` still be valid?

**Answer:** `getBlockSize()` has a default implementation in `FileStore` that throws `UnsupportedOperationException`. Providers are not required to implement this optional metadata.

**Question 3.** Does `supportsFileAttributeView("basic") == true` guarantee `getBlockSize()` can be read?

**Answer:** No. The basic view belongs to file attributes; it does not prove `getBlockSize()` is supported by the provider.

**Question 4.** How do you distinguish unsupported from I/O failure?

**Answer:** Catch `UnsupportedOperationException` at the corresponding call to represent unavailable, and catch/propagate `IOException` per error policy. Do not lump them together with `catch Exception` and return a fixed number.

**Question 5.** Why shouldn't `0` be used as the block size when unsupported?

**Answer:** The success contract returns a positive number; using 0 easily creates misleading measurements, leading to bad math or confusion. Use "unknown/unsupported" or `OptionalLong`.

**Question 6.** When `getFileStoreAttributeView(MyView.class)` returns `null`, what does it mean?

**Answer:** That view is unavailable under the method's contract. Do not dereference; choose another feature or report unavailable.

**Question 7.** What exception can `getAttribute("vendor:feature")` throw when a view or attribute is unavailable?

**Answer:** `UnsupportedOperationException`. I/O errors throw `IOException`; some attributes may legitimately return `null`.

**Question 8.** When a FileStore returns a `4096` block size, can you conclude every file smaller than 4096 bytes occupies exactly 4096 physical bytes?

**Answer:** No. Allocation depends on the filesystem: sparse files, compression, metadata, CoW, and many other factors. Block size is not the exact allocated byte count of an individual file.

**Question 9.** Can a unit test on Linux and CI on a virtual filesystem produce different `getBlockSize` results?

**Answer:** Yes. This is a provider difference permitted by the contract. Unit tests should use a synthetic FileStore, while integration tests should handle both supported and unsupported branches without pinning a fixed number.

**Question 10.** If an application only displays block size on a dashboard, how should `UnsupportedOperationException` be handled?

**Answer:** Display "N/A/unsupported" or an equivalent status and keep the remaining information. There is no need to fail the entire dashboard.

**Question 11.** If an algorithm strictly requires knowing block size, should it fall back to `4096` when unsupported?

**Answer:** No. Reject the operation with a clear reason or use an independent algorithm that does not need that metadata. Do not fabricate measurements.

**Question 12.** Should an `IOException` from `getBlockSize` be treated as a permanent sign of being unsupported?

**Answer:** No. `IOException` is a query execution error that may warrant diagnostics or policy-based retry; `UnsupportedOperationException` indicates a contractual lack of capability.

## 19. Still-Applicable Official References

- [Java SE 25 — FileStore.getBlockSize()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/FileStore.html#getBlockSize()): block size value, requirement that default implementation throws UnsupportedOperationException, IOException, and Since 10.
- [Java SE 25 — FileStore.getAttribute(String)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/FileStore.html#getAttribute(java.lang.String)): provider-specific attributes, UnsupportedOperationException when view/attribute unsupported, and IOException.
- [Java SE 25 — FileStore.supportsFileAttributeView](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/FileStore.html#supportsFileAttributeView(java.lang.String)): checking file attribute views, not getBlockSize.
- [Java SE 25 — FileStore.getFileStoreAttributeView](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/FileStore.html#getFileStoreAttributeView(java.lang.Class)): returns a FileStoreAttributeView or null when unavailable.
- [Java SE 25 — Files.getFileStore(Path)](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html#getFileStore(java.nio.file.Path)): locating the FileStore containing a path.
- [Java SE 25 — UnsupportedOperationException](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/UnsupportedOperationException.html): unchecked exception representing an unsupported operation.
- [Java SE 25 — OptionalLong](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/OptionalLong.html): representing presence/absence of a long value without a sentinel.
- [Java SE 25 — FileAttributeView and FileStoreAttributeView](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/attribute/package-summary.html): distinguishing file metadata from storage metadata.

**Conclusion:** `UnsupportedOperationException` from `FileStore.getBlockSize()` or `getAttribute(...)` can simply mean the provider **does not supply the requested metadata**. Proper Java 10+ design must **distinguish unsupported from IOException**, avoid inferring block size from other capabilities, and use explicit fallbacks per application contract. When real values are needed, read from a supporting provider; when absent, report **unknown** rather than making up a number.
