# Testing Across Different File System Providers

## 1. Goal: FileStore Is Not Synonymous with a Fixed Drive

When a Java application works with files, the same `java.nio.file.Files` code can run on multiple **file system providers** (*file system providers*): the machine's default file system, a ZIP/JAR opened as a file system, a virtual in-memory provider supplied by an external library, or an application-specific file system.

A `java.nio.file.FileStore` object represents a storage region exposed by a provider: it may be a volume, partition, device, virtual data store, or another mechanism chosen by the implementation. It **does not necessarily correspond to a physical disk**.

This lesson belongs to Java 10's **FileStore Information** group. The notable Java 10 feature is `FileStore.getBlockSize()`, which returns bytes per block **if supported by the provider**. The method still exists on current JDKs; it is **not** guaranteed to work on every provider.

~~~java
// Illustrative snippet in a method; requires importing java.nio.file.*
Path file = Path.of("example.txt");
FileStore store = Files.getFileStore(file);

try {
    long blockSize = store.getBlockSize();
    System.out.println("Has block size: " + (blockSize > 0));
} catch (UnsupportedOperationException unsupported) {
    System.out.println("Provider does not support getBlockSize");
}
~~~

This snippet assumes `example.txt` already exists and is accessible. When the system encounters an I/O error, `Files.getFileStore` or `getBlockSize` can also throw `IOException`; the complete example below declares/handles that case.

**Core rule:** test the **API contract** and fallback behavior; **do not** test against a single block size number, capacity, volume name, or file store ordering that only holds on the developer's machine.

## 2. Three Concepts You Must Distinguish

| Concept | Java API | Role |
| --- | --- | --- |
| FileSystemProvider | `java.nio.file.spi.FileSystemProvider` | Provider of operations for a file system; has a scheme such as `file` or `jar` in the corresponding providers |
| FileSystem | `java.nio.file.FileSystem` | A concrete file system with `Path`, roots, attribute views, and the list of `FileStore`s it supplies |
| FileStore | `java.nio.file.FileStore` | Describes a storage store: name, type, advisory capacity, read-only status, supported views, and possibly block size |

Example:

~~~java
// Illustrative snippet inside a method.
FileSystem fs = FileSystems.getDefault();
System.out.println(fs.provider().getScheme()); // Typically "file".

for (FileStore store : fs.getFileStores()) {
    System.out.println(store.name() + " / " + store.type());
}
~~~

The loop may print **different numbers of lines** across Windows, Linux, macOS, containers, or environments with remote mounts. Never fix stdout or claim every volume has a direct one-to-one `FileStore`.

To obtain the store associated with a specific `Path`:

~~~java
// Place inside a method with throws IOException.
Path existingPath = Path.of(".").toAbsolutePath();
FileStore store = Files.getFileStore(existingPath);
~~~

`Files.getFileStore(path)` queries the `Path`'s provider and returns the store where the path is stored. Test with an **existing** path in the test area; do not assume providers can always determine the store for a path not yet created.

One **provider** can have multiple stores. A `FileStore` can be a virtual model. Do not assume a ZIP inside a host file shares the same set of attributes as the drive hosting that ZIP file.

## 3. Which FileStore Methods Should Be Tested?

`FileStore` remains a standard NIO API. Key methods:

| Method | Meaning | Testing Notes |
| --- | --- | --- |
| `name()` | Name of the file store | Provider-defined; do not compare against a fixed string |
| `type()` | Filesystem/storage type reported by provider | Varies by OS and provider |
| `isReadOnly()` | Store's read-only status per provider | Not equivalent to checking all user file write permissions |
| `getTotalSpace()` | Store capacity in bytes | Varies by environment, quota, and time |
| `getUnallocatedSpace()` | Unallocated bytes | Reference measurement, not a guarantee of file creation success |
| `getUsableSpace()` | Bytes usable by the JVM | A **hint** that can change right after reading |
| `getBlockSize()` | Bytes per block, **since Java 10** | May throw `UnsupportedOperationException` |
| `supportsFileAttributeView(BasicFileAttributeView.class)` | Basic attribute view support | Javadoc specifies always returning `true` for Basic |
| `supportsFileAttributeView("posix")` | POSIX view support | Provider-dependent; do not assume always true |
| `getAttribute("view:name")` | Read extended store attribute | Provider-specific; may throw `UnsupportedOperationException` |
| `getFileStoreAttributeView(type)` | Retrieve store attribute view | May return `null` if view absent |

**Java 10 signature feature:**

~~~java
// Signature from FileStore Javadoc:
public long getBlockSize() throws IOException
~~~

- Success: a positive `long`, in **bytes per block**.
- Provider **does not support**: `UnsupportedOperationException`.
- I/O error: `IOException`.
- Important: **the default implementation of this method in `FileStore` throws `UnsupportedOperationException`**. A provider may not override it, even when all other FileStore methods work.

Therefore, `getTotalSpace()` succeeding **does not imply** `getBlockSize()` is also supported.

### Do Not Use Byte Counts to Prove Writes Will Definitely Succeed

`getUsableSpace()` and `getUnallocatedSpace()` are only reference values at call time; other processes, quotas, filesystem policies, or missing access permissions can cause subsequent writes to fail. Do not write:

~~~java
// Broken logic regarding guarantees:
if (store.getUsableSpace() >= requiredBytes) {
    // Must not claim Files.write(...) will definitely succeed.
}
~~~

The right way is to treat capacity as a **hint for warnings/planning**, and then still handle `IOException` on the actual write operation.

## 4. Test Matrix: What Layers of Tests Are Needed?

A good test suite separates **simulated unit tests** from **integration tests on real providers**.

| Test Type | Environment | What Is Checked | Stability |
| --- | --- | --- | --- |
| Unit | Simulated `FileStore` returning positive block size | Supported branch works | Deterministic, OS-independent |
| Unit | Simulated `FileStore` keeping default implementation | Branch throwing `UnsupportedOperationException` is handled | Deterministic |
| Unit | Simulated `FileStore` throwing `IOException` | I/O error is not mistaken for "unsupported" | Deterministic |
| Integration | Default provider with temp files | Real read/write, path-based store lookup, Basic view, block size supported or unsupported | Depends on permissions and host system |
| Integration | `jdk.zipfs` with temp ZIP | Open, read/write entry, retrieve ZIP's FileStore, probe capabilities | Runs when ZIP provider is present |
| Integration | Windows/macOS/Linux/containers/other mounts | Permissions, store types, capacities, views, and distinct block sizes | Requires respective environments |
| Optional integration | Memory/cloud/custom provider added by project | Third-party provider's specific contract | Only when dependency installed and enabled |

**You cannot run tests only on a developer machine and conclude multi-provider compatibility.** In CI, include unit tests covering handling branches and integration tests on the operating systems and providers the product actually supports.

### What Should Be Fixed in Tests

- Short file content created by the test itself, such as `"hello"`.
- Exception type or handling result for `UnsupportedOperationException`.
- `BasicFileAttributeView` supported per Java contract.
- If `getBlockSize()` succeeds, byte count must be **positive**, not always `4096`.
- When ZIP provider is available: can create an entry and read back the exact content.
- Never require store name, total space, or enumeration order to match across all environments.

## 5. Handling getBlockSize by Capability, Not Assumption

### 5.1. Distinguishing Supported, Unsupported, and I/O Error

A probe function can return `SUPPORTED` or `UNSUPPORTED`. If `IOException` occurs, inform the caller that it is an **access/operation error** instead of treating the provider as unsupported.

~~~java
// Illustrative snippet of members in the same class.
enum BlockStatus {
    SUPPORTED,
    UNSUPPORTED
}

static BlockStatus probeBlockSize(FileStore store) throws IOException {
    try {
        long size = store.getBlockSize();
        if (size <= 0) {
            throw new AssertionError("getBlockSize must be positive");
        }
        return BlockStatus.SUPPORTED;
    } catch (UnsupportedOperationException unsupported) {
        return BlockStatus.UNSUPPORTED;
    }
}
~~~

**Why not write `catch (Exception) { return UNSUPPORTED; }`?**

- `UnsupportedOperationException` signals the provider does not support the feature.
- `IOException` signals an I/O error; this may be transient or a permissions issue needing separate inspection.
- `AssertionError` on non-positive byte counts flags a provider violating the success contract.
- Catching all `Exception`s as "unsupported" loses diagnostic data and lets tests silently ignore real failures.

### 5.2. Do Not Poll Repeatedly Just to "Confirm" Block Size

`getBlockSize()` is a query about a store attribute, not a performance benchmark; do not infer I/O speed, cache size, or optimal chunk size solely from block size. To measure performance, benchmark separately with realistic workloads. A positive store block size does not mean `Files.write` can only accept block multiples; that is a storage-organization detail, not a constraint on the application's byte-writing API.

### 5.3. Required Application Contracts

If the application only **displays information**: a block size absent due to lack of support can be shown as `N/A`.

If the application must choose a write strategy: provide an explicit fallback and do not use a fabricated block size as a real provider property. If missing block size renders an algorithm invalid, return an explicit error per requirements rather than silently returning an inaccurate result.

## 6. Unit Tests with Simulated FileStore: Covering Hard-to-Reach Branches

`FileStore` is an abstract class. You can write a test double extending it and implementing the required abstract methods **without** implementing a whole `FileSystemProvider`.

Minimal sketch showing the idea:

~~~java
// Simulation solely for tests, inside a test class.
class UnsupportedBlockStore extends FileStore {
    // Override the other abstract methods of FileStore.
    // DO NOT override getBlockSize(): the default method throws
    // UnsupportedOperationException on Java 10+.
}
~~~

This snippet is an **outline** missing abstract methods needed to compile. The complete program in Section 10 provides a fake `FileStore` with **all required overrides**, used directly with `probeBlockSize`.

Two key tests:

~~~java
// Below are illustrative expressions once the fakes are created.
probeBlockSize(new SupportedStore());   // SUPPORTED
probeBlockSize(new UnsupportedStore()); // UNSUPPORTED
~~~

Additionally, you need a fake whose `getBlockSize()` throws `IOException` to verify the error branch is not mistaken for `UNSUPPORTED`. Testing these branches on a dev machine is usually **not guaranteed**, because the default provider may always support or always not support on a given platform. Test doubles let the suite create each condition deliberately.

### Why Not Use Reflection to Replace Methods of a Real FileStore?

Do not hack private fields, rely on internal JDK class names, or reflect into implementations. That is brittle across JDK upgrades and may be blocked by module access rules. Test doubles built against public APIs are far cleaner.

A modern mocking library can generate test doubles instead of manual subclasses, though adding a framework is **not required** just to test three simple branches.

## 7. Integration Testing the Default Provider: Prefer Temporary Files

The default provider is an important environment, yet varies by OS and mount configuration. Use `Files.createTempDirectory(...)` or `Files.createTempFile(...)` so tests never touch real user files.

~~~java
// Example inside a method with throws IOException.
Path folder = Files.createTempDirectory("fs-test-");

try {
    Path file = folder.resolve("sample.txt");
    Files.writeString(file, "hello", StandardCharsets.UTF_8);

    FileStore store = Files.getFileStore(file);

    // Javadoc specifies BasicFileAttributeView is always supported.
    if (!store.supportsFileAttributeView(
            BasicFileAttributeView.class)) {
        throw new AssertionError("basic view missing");
    }

    // Do not assert a number like 4096; check contract only.
    probeBlockSize(store);

    if (!"hello".equals(
            Files.readString(file, StandardCharsets.UTF_8))) {
        throw new AssertionError("readback mismatch");
    }
} finally {
    Files.deleteIfExists(folder.resolve("sample.txt"));
    Files.deleteIfExists(folder);
}
~~~

Goals of the example:

- Path and content are owned by the test itself.
- `Files.getFileStore(file)` runs on an **actually existing** path.
- `supportsFileAttributeView(BasicFileAttributeView.class)` must be true per Javadoc.
- `probeBlockSize` accepts both supporting and non-supporting providers while never masking `IOException`.
- The test verifies **reading back the exact file content**, not merely succeeding at querying FileStore info.
- Cleanup in `finally` avoids polluting the environment.

Do not use `Path.of("/")` as the sole test path across all OSes. Windows has drive letters and different root semantics. Temporary files tie the test to where it actually runs.

### Properties That Vary by Environment

~~~java
// For manual diagnostics; DO NOT use as fixed expected output.
System.out.println("store=" + store.name());
System.out.println("type=" + store.type());
System.out.println("readOnly=" + store.isReadOnly());
System.out.println("usable=" + store.getUsableSpace());
System.out.println("unallocated=" + store.getUnallocatedSpace());
System.out.println("total=" + store.getTotalSpace());
~~~

Store name/type, permissions, and capacities can differ across CI servers, containers, Docker volumes, networks, and user accounts. Those lines only illustrate diagnostic logging; `store` must be in scope at runtime. **Do not** place those dynamic values into fixed demo stdout.

### isReadOnly Does Not Replace an Actual Write Test

`store.isReadOnly()` reflects the read-only status advertised by the provider. A store reporting non-read-only can still reject a write due to directory permissions, ACLs, quotas, sandboxes, mount state, or application policies. When write ability must be verified, create and delete a temporary file in the permitted area, handling `IOException` and corresponding permission errors.

## 8. Integration Testing with the JDK's ZIP/JAR Provider

The JDK ships module **`jdk.zipfs`**, a file-system provider treating ZIP/JAR contents like a file system. This module remains supported in modern Java (not a legacy API) and is normally present in full JDKs; custom runtime images built with `jlink` may omit it, or restricted environments may not install the provider.

On JDK 17+ with `jdk.zipfs`, you can create a new ZIP as a FileSystem using a `jar:` URI:

~~~java
// Snippet inside a method with throws IOException, illustrative only.
Path zip = tempDirectory.resolve("data.zip"); // Non-existent file.
URI uri = URI.create("jar:" + zip.toUri());

try (FileSystem zipFs = FileSystems.newFileSystem(
        uri, Map.of("create", "true"))) {
    Path entry = zipFs.getPath("/hello.txt");

    Files.writeString(entry, "hello zip", StandardCharsets.UTF_8);
    FileStore store = Files.getFileStore(entry);

    // Check required attribute view and probe block size.
    if (!store.supportsFileAttributeView(
            BasicFileAttributeView.class)) {
        throw new AssertionError("basic view missing");
    }
    probeBlockSize(store);

    if (!"hello zip".equals(
            Files.readString(entry, StandardCharsets.UTF_8))) {
        throw new AssertionError("ZIP round trip failed");
    }
}
~~~

`tempDirectory` is a temporary directory created by the test. When the ZIP FS closes, the provider finalizes writing the ZIP file; afterwards, delete the temporary ZIP file. **Do not pre-create an empty file and assume it is a valid archive:** with `create=true`, use a non-existent ZIP path as shown above.

This is a **different provider** from the default provider, even though the ZIP file sits on a host file store. Therefore, API/attribute capabilities inside ZIP FS can differ from the real file store:

- `FileStore.getBlockSize()` may be supported or throw `UnsupportedOperationException`. Do not require ZIP FS to return the same block size as disk.
- A `ZipFileStore` may report its own capacity info and store type. Do not treat those values as physical space usable for measuring free space on the drive hosting the ZIP.
- POSIX/DOS/ACL views and metadata support differ between the default provider, ZIP FS, and provider versions/configurations. Do not hardcode `supportsFileAttributeView("posix") == true`.
- One provider might not implement an operation for ZIP, and a feature supported on the default provider might be unsupported on the second provider.

### When the ZIP Module Is Absent

`FileSystems.newFileSystem(...)` can throw `ProviderNotFoundException` if no matching provider is found. In a cross-platform test suite, make an explicit policy decision:

- If ZIP FS is a **mandatory product feature**, a missing provider must make the test **FAIL** and report the missing dependency/runtime module.
- If ZIP FS is only a **supplemental test environment**, it may be marked **SKIP**, never claiming the test PASSED when it did not run.
- If creating a file fails or permissions are missing, that is usually an I/O environment error; do not automatically treat it as "provider absent".

When packaging a custom runtime image, verify module `jdk.zipfs` is included if the application needs to read/write ZIPs as a file system.

## 9. Other Providers: CI, External Libraries, and Assumptions to Avoid

### In-Memory Libraries or Third-Party Providers

A project may use an in-memory provider or cloud provider supplied by an external library. These are **not** mandatory built-in parts of Java SE. Add the dependency, create the FileSystem per the provider's docs, and run dedicated integration tests.

Do not assume every provider will:
- support POSIX permissions or ACLs;
- yield a positive number for `getBlockSize()`;
- have physically meaningful capacities like a disk drive;
- give `FileStore`s the same names and types across environments;
- support symbolic links, hard links, atomic moves, watch service, or file locking with identical semantics;
- handle path separators, case sensitivity, timestamps, and file attributes identically to the default system.

Do not turn OS-specific assumptions into a universal `FileStore` contract.

### Minimum CI Matrix

| Environment | Reason |
| --- | --- |
| Linux (or primary dev platform) | Test real file operations and check data contract |
| Windows, if supported by app | Differences in paths/volumes/permissions and filesystem attribute views |
| macOS, if supported by app | Check differing file store/metadata cases |
| Full JDK with `jdk.zipfs` | ZIP/JAR filesystem; test API via a second provider |
| Custom runtime image, if deployed | Catch missing modules/providers |
| Remote/container storage mounts, if actually used by product | Verify quotas, permissions, availability, and real failure modes |

Not every project needs to run every environment. **Test scope must match the platforms the product claims to support.** Fake unit tests should run fast in every pipeline; integration tests on specialized filesystems can run in dedicated CI jobs.

### Provider-Specific Assertions Must Be Labeled Clearly

A ZIP test should say "must read back the entry just written by the test", rather than "ZIP FS and ext4 must share the same block size". If the product relies on a non-Java-SE attribute, write a dedicated test that runs only on the provider/version supplying that attribute, with transparent skip/fail conditions.

## 10. Complete Java 17+ Program: Fake FileStore, Default, and ZIP

This program **needs no external libraries**. It performs:

1. Unit test of a simulated `FileStore` **whose** `getBlockSize()` returns `4096`.
2. Unit test of a simulated `FileStore` **not overriding** `getBlockSize()`, thereby receiving the default `UnsupportedOperationException`.
3. Unit test of a simulated `FileStore` throwing `IOException`, verifying I/O error **is not treated as UNSUPPORTED**.
4. Integration test with the default provider, temp file, Basic attribute view, and round-trip data check.
5. Integration test with `jdk.zipfs`'s ZIP filesystem if present. Missing module is reported separately as **SKIPPED**, never faked as PASS.

Save with the exact name **`FileStoreProviderTestDemo.java`**:

~~~java
import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileStore;
import java.nio.file.FileSystem;
import java.nio.file.FileSystems;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.ProviderNotFoundException;
import java.nio.file.attribute.BasicFileAttributeView;
import java.nio.file.attribute.FileAttributeView;
import java.nio.file.attribute.FileStoreAttributeView;
import java.util.Map;

public class FileStoreProviderTestDemo {

    enum BlockStatus {
        SUPPORTED,
        UNSUPPORTED
    }

    static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }

    static BlockStatus probeBlockSize(FileStore store)
            throws IOException {
        try {
            long blockSize = store.getBlockSize();
            check(blockSize > 0, "block size must be positive");
            return BlockStatus.SUPPORTED;
        } catch (UnsupportedOperationException ignored) {
            return BlockStatus.UNSUPPORTED;
        }
    }

    // Test double: all abstract methods have implementations.
    // Does not override getBlockSize: uses FileStore default.
    static class UnsupportedStore extends FileStore {

        @Override
        public String name() {
            return "fake";
        }

        @Override
        public String type() {
            return "fake";
        }

        @Override
        public boolean isReadOnly() {
            return false;
        }

        @Override
        public long getTotalSpace() {
            return 1000L;
        }

        @Override
        public long getUsableSpace() {
            return 600L;
        }

        @Override
        public long getUnallocatedSpace() {
            return 700L;
        }

        @Override
        public boolean supportsFileAttributeView(
                Class<? extends FileAttributeView> view) {
            return view == BasicFileAttributeView.class;
        }

        @Override
        public boolean supportsFileAttributeView(String view) {
            return "basic".equals(view);
        }

        @Override
        public <V extends FileStoreAttributeView> V
                getFileStoreAttributeView(Class<V> view) {
            return null;
        }

        @Override
        public Object getAttribute(String attribute) {
            throw new UnsupportedOperationException(attribute);
        }
    }

    static final class SupportedStore extends UnsupportedStore {
        @Override
        public long getBlockSize() {
            return 4096L;
        }
    }

    static final class IoFailureStore extends UnsupportedStore {
        @Override
        public long getBlockSize() throws IOException {
            throw new IOException("simulated file store I/O error");
        }
    }

    static void unitTests() throws IOException {
        check(probeBlockSize(new SupportedStore())
                == BlockStatus.SUPPORTED, "supported block");
        check(probeBlockSize(new UnsupportedStore())
                == BlockStatus.UNSUPPORTED, "unsupported block");

        boolean ioFailurePropagated = false;
        try {
            probeBlockSize(new IoFailureStore());
        } catch (IOException expected) {
            ioFailurePropagated = true;
        }
        check(ioFailurePropagated, "IOException was swallowed");

        System.out.println("fakeSupported=true");
        System.out.println("fakeUnsupported=true");
        System.out.println("fakeIOExceptionPropagated=true");
    }

    static void defaultProviderTest(Path folder)
            throws IOException {
        Path file = folder.resolve("local.txt");

        Files.writeString(file, "hello", StandardCharsets.UTF_8);

        FileStore store = Files.getFileStore(file);
        check(store.supportsFileAttributeView(
                BasicFileAttributeView.class), "basic view");
        probeBlockSize(store);

        check("hello".equals(
                Files.readString(file, StandardCharsets.UTF_8)),
                "default readback");

        System.out.println("defaultReadback=true");
        System.out.println("defaultBasicView=true");
        System.out.println("defaultBlockContractHandled=true");
    }

    static void zipProviderTest(Path folder) throws IOException {
        Path zipFile = folder.resolve("archive.zip");
        URI zipUri = URI.create("jar:" + zipFile.toUri());

        try (FileSystem zipFs = FileSystems.newFileSystem(
                zipUri, Map.of("create", "true"))) {

            Path entry = zipFs.getPath("/inside.txt");
            Files.writeString(
                    entry, "hello zip", StandardCharsets.UTF_8);

            FileStore store = Files.getFileStore(entry);
            check(store.supportsFileAttributeView(
                    BasicFileAttributeView.class), "ZIP basic view");
            probeBlockSize(store);

            check("hello zip".equals(
                    Files.readString(
                            entry, StandardCharsets.UTF_8)),
                    "ZIP readback");

            System.out.println("zipProvider=PASS");
        } catch (ProviderNotFoundException unavailable) {
            // Skip only when provider is missing; real I/O errors still propagate.
            System.out.println("zipProvider=SKIPPED_NO_PROVIDER");
        }
    }

    public static void main(String[] args) throws IOException {
        unitTests();

        Path folder = Files.createTempDirectory("fs-provider-");

        try {
            defaultProviderTest(folder);
            zipProviderTest(folder);
        } finally {
            Files.deleteIfExists(folder.resolve("local.txt"));
            Files.deleteIfExists(folder.resolve("archive.zip"));
            Files.deleteIfExists(folder);
        }
    }
}
~~~

Compile and run with **JDK 17 or later**:

~~~bash
javac --release 17 FileStoreProviderTestDemo.java
java FileStoreProviderTestDemo
~~~

**Exact sample stdout on a full JDK 17 with `jdk.zipfs`, when the environment allows creating temp files and all checks succeed:**

~~~text
fakeSupported=true
fakeUnsupported=true
fakeIOExceptionPropagated=true
defaultReadback=true
defaultBasicView=true
defaultBlockContractHandled=true
zipProvider=PASS
~~~

**If the runtime image lacks the ZIP provider**, the first six lines remain identical when the default-provider test passes, and the last line is:

~~~text
zipProvider=SKIPPED_NO_PROVIDER
~~~

If an I/O error or contract violation occurs, the program may throw an exception/`AssertionError` instead of printing all lines. That is a **failure requiring investigation**, not an stdout variant considered PASS. The fixed stdout lines do not print real capacities or block sizes; they verify proper handling of both valid states.

### Why Does the Program Run on Java 17?

- `FileStore.getBlockSize()` has existed since Java 10.
- `Files.writeString/readString` have existed since Java 11.
- `Map.of` has existed since Java 9.
- `jdk.zipfs` has been provided since Java 9 yet may be absent in minimal runtime images.
- Extending `FileStore` without overriding `getBlockSize()` in the fake accurately tests the current default implementation.
- Uses no internal `sun.*` or `jdk.nio.zipfs.*` APIs, only public `java.nio.file`.
- Temporary file data and ZIP filename are test-created, without writing to project files or user data.

### Reading Results per Test

**fakeSupported=true:** `SupportedStore.getBlockSize()` returns `4096L` (a value **deliberately simulated** by the test, not a claim about all drives). `probeBlockSize` accepts positive values.

**fakeUnsupported=true:** `UnsupportedStore` does not override `getBlockSize()`. `FileStore`'s default method throws `UnsupportedOperationException`; the probe function transitions to `UNSUPPORTED`.

**fakeIOExceptionPropagated=true:** the third fake throws `IOException`, and the probe function lets the exception propagate. The test confirms errors are not swallowed as "unsupported".

**defaultReadback / defaultBasicView / defaultBlockContractHandled:** the default provider allowed creating a file, reading back the exact string, supporting `BasicFileAttributeView`, and `getBlockSize` passed through either **positive value** or **unsupported**. No concrete block size value is printed.

**zipProvider=PASS:** the ZIP module is present, created a ZIP filesystem, wrote/read `inside.txt`, obtained the `FileStore` of the path inside the ZIP, and probed capabilities successfully. Uses `try-with-resources` to close the filesystem.

**zipProvider=SKIPPED_NO_PROVIDER:** no matching provider was found for URI `jar:`. This is a **justified** skip status when ZIP is only an optional test; if the application actually requires ZIP, change it to fail in CI.

## 11. Error Cases That Must Be Tested Separately

### 11.1. Unsupported Feature

~~~java
try {
    long bytes = store.getBlockSize();
    // bytes > 0 if successful.
} catch (UnsupportedOperationException unsupported) {
    // Decide fallback / display N/A.
}
~~~

`UnsupportedOperationException` is not a "broken provider" bug. It can be a valid state of a provider with no block-size concept readable by Java. However, if the application *strictly* requires block size, this remains a condition where the application's feature cannot meet its requirement.

### 11.2. Real I/O Errors

~~~java
try {
    long bytes = store.getBlockSize();
} catch (IOException io) {
    // Report I/O error, preserving cause and context info.
}
~~~

`IOException` is not `UnsupportedOperationException`; never return a fake `0` and treat it as a valid block size. When using `Files.getFileStore(path)`, `IOException` must also be handled.

### 11.3. Permissions and Sandbox Environments

If the process lacks permission to create files in the temp directory, integration tests may fail. Do not turn every `AccessDeniedException` into "provider unsupported". Grant proper permissions/test path options or clearly document that the CI environment failed prerequisites.

### 11.4. Unsupported Attribute Views

~~~java
if (store.supportsFileAttributeView("posix")) {
    // Can test POSIX operations when the system supports them.
} else {
    // Skip POSIX-specific parts; do not force this provider to fake POSIX.
}
~~~

Check view support before calling APIs needing that view. For remote storage systems, the Javadoc also notes that reporting support for some attribute views may have provider-imposed limitations. Do not treat every `true` value as a guarantee that every metadata update will succeed in all situations.

### 11.5. FileStoreAttributeView and Specific Attributes

`getFileStoreAttributeView(SomeView.class)` can return `null`. `getAttribute("someView:attribute")` can throw `UnsupportedOperationException`. Attributes outside the application's common standard must be probed conditionally, never hardcoded across all providers.

### 11.6. Fluctuating Space

Tests like:

~~~java
// Fragile assertion; should not be used:
assert store.getUsableSpace() == 10_000_000_000L;
~~~

A space measurement changes with system activity, quotas, and time. Tests can verify data type and valid contract responses without demanding a specific number. When testing "enough space to write" limits, still perform writes and handle real I/O errors.

## 12. Common Mistakes in Multi-Provider Testing

| Assumption / Mistake | Why Is It Wrong? | Right Approach |
| --- | --- | --- |
| "Every FileStore has `getBlockSize()`." | The Java 10 method has a default implementation throwing `UnsupportedOperationException`. | Test both supported and unsupported branches. |
| "Block size of every drive is 4096." | Depends on filesystem/provider. | Assert positive when supported; do not assert a specific value. |
| "`getUsableSpace` is always guaranteed writable space." | Only a hint; can change immediately after reading. | Handle actual write errors. |
| "`isReadOnly()==false` means the user can definitely write." | Directory permissions, quotas, ACLs, sandboxes still apply. | Test writing in a valid area; handle errors separately. |
| "ZIP shares every attribute with the volume hosting the ZIP." | ZIP is a separate provider with its own FileStore model. | Query FileStore from the ZIP Path; do not guess. |
| "`supportsFileAttributeView("posix")` is always true." | POSIX does not exist on all providers. | Check support before using. |
| "Store name/type is a fixed string." | Depends on OS/provider/mount. | Log for diagnostics only; test against contract. |
| "Whenever ZIP fails to run, just skip it." | IOException, corrupt files, or bugs may be real failures. | Skip only when provider is missing per policy; fail otherwise. |
| "Paths `/tmp` or `C:\` are valid everywhere." | Paths and permissions depend on platform. | Use `Files.createTempDirectory`. |
| "`FileSystems.getDefault()` is the opened ZIP FS." | ZIP is opened through a different FileSystem. | Use `Path` from that exact ZIP FS. |
| "FileStore is merely a wrapper over a physical disk." | Providers can represent virtual storage. | Rely on FileStore contract. |
| "Mocking only block size proves the app runs on all providers." | Unit fakes do not replace real integration tests. | Combine fakes + default + ZIP + platform CI. |
| "If an API throws `UnsupportedOperationException`, you can swallow `IOException` too." | The two exceptions have different semantics. | Classify capability vs. I/O error clearly. |
| "Order of `getFileStores()` and store count are always fixed." | List can change with mounts/CI changes. | Do not assert non-contractual order or count. |

## 13. Code Review and CI Operations Checklist

### Design Checklist

- [ ] Distinguished `FileSystemProvider`, `FileSystem`, and `FileStore`?
- [ ] Obtained FileStore with `Files.getFileStore(existingPath)` of the **right provider**?
- [ ] Handled both `UnsupportedOperationException` and `IOException` from `getBlockSize()`?
- [ ] Avoided hardcoding block size, total space, or store name/type?
- [ ] Treated capacity as a hint rather than a write guarantee?
- [ ] Tested Basic attribute view and conditionally checked POSIX/DOS/ACL?
- [ ] Included fake unit tests for supported, unsupported, and I/O failure?
- [ ] Included integration test with temp files on the default provider?
- [ ] Run ZIP FS if `jdk.zipfs` is a supported dependency?
- [ ] If ZIP is absent, is SKIPPED vs. FAIL governed by explicit policy?
- [ ] Cleaned up temp files and closed ZIP FileSystem with try-with-resources?
- [ ] Run CI on the real OSes/providers/storage types supported by the product?
- [ ] Kept diagnostic logs sufficient to distinguish provider errors from missing permissions/infrastructure?
- [ ] Avoided tests relying on internal JDK implementation classes and reflection?
- [ ] Checked Java target version for APIs added in Java 10?

### Self-Check Exercises

**Question 1.** Since which Java version has `FileStore.getBlockSize()` existed, and what does it do when a provider does not support it?

**Answer:** Since Java 10; it may throw `UnsupportedOperationException`. The default implementation of `FileStore` throws this exception.

**Question 2.** If `getBlockSize()` returns `8192` on a filesystem, what is guaranteed?

**Answer:** The returned value is a positive byte count per block according to the provider. It does not prove every other provider also has an `8192` block size, nor is it a promise about I/O speed.

**Question 3.** Why shouldn't `getUsableSpace() == 0` be treated as an absolute forecast for the future?

**Answer:** Space is a dynamic state affected by quotas, system activity, and read timing. Use it for reference, never as a replacement for attempting writes and catching I/O errors.

**Question 4.** Should a general Java test running on Windows too assert `store.type().equals("ext4")`?

**Answer:** No. Filesystem type depends on the environment. Assert specific types only in tests tagged to run on the target filesystem.

**Question 5.** Why does `FileStore.getBlockSize()` need unit tests using test doubles?

**Answer:** Because on a real machine it is very hard to force the default provider to support, not support, and throw IOException on demand. Test doubles deterministically test all three branches.

**Question 6.** Must `Files.getFileStore(zipEntry)` equal `Files.getFileStore(zipArchivePath)`?

**Answer:** No. `zipEntry` belongs to the ZIP FileSystem, whereas `zipArchivePath` belongs to the default provider holding the ZIP file. They may report different FileStores/attributes.

**Question 7.** Which JDKs might require module `jdk.zipfs` to run the integration test?

**Answer:** JDKs/runtime images implementing the ZIP filesystem through module `jdk.zipfs`; custom runtimes may omit the module. If ZIP is a mandatory feature, missing the provider must fail rather than pass.

**Question 8.** Is `supportsFileAttributeView("posix")` always true on Windows and ZIP FS?

**Answer:** There is no such guarantee. Check the specific provider before invoking operations requiring the POSIX view.

**Question 9.** Should you ignore every `IOException` in the ZIP test and conclude the provider is absent?

**Answer:** No. `IOException` may signal a genuine error creating, writing, or reading the ZIP; only an actually absent provider is a conditional skip case.

**Question 10.** Does an integration test passing on one machine suffice to prove the application is compatible with every filesystem?

**Answer:** No. You need unit tests for the contract and an integration matrix covering the actual providers/OSes supported by the product.

## 14. Still-Applicable Official Sources

- [Oracle Java SE 26 — FileStore](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileStore.html): still-valid specification, `getBlockSize` since Java 10, potential `UnsupportedOperationException`/`IOException`, and space/attribute-view methods.
- [Oracle Java SE 17 — FileStore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileStore.html): API on target Java 17, block-size rules, Basic view, and unsupported attributes.
- [Oracle Java SE 17 — Files.getFileStore](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html#getFileStore(java.nio.file.Path)): retrieving FileStore from a path.
- [Oracle Java SE 17 — FileSystem](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html): `getFileStores()`, `provider()`, roots, file attribute views, and lifecycle management.
- [Oracle Java SE 17 — FileSystemProvider](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/spi/FileSystemProvider.html): SPI for providers executing NIO operations.
- [Oracle Java SE 17 — FileSystems](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystems.html): `getDefault()` and `newFileSystem(...)` to open specialized filesystems.
- [Oracle Java SE 17 — jdk.zipfs](https://docs.oracle.com/en/java/javase/17/docs/api/jdk.zipfs/module-summary.html): official ZIP/JAR filesystem provider, `jar` scheme, and `create=true` option.
- [Oracle Java SE 17 — BasicFileAttributeView](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributeView.html): basic file attribute view.
- [OpenJDK — jlink](https://docs.oracle.com/en/java/javase/17/docs/specs/man/jlink.html): custom runtime images may include only selected modules; verify providers/modules required by the application.

**Takeaway:** **Multi-provider testing must stick to the Java NIO contract rather than the numbers of a single drive.** `FileStore.getBlockSize()` has existed since Java 10 yet providers have the right **not to support it**; use fakes to cover all branches, test with temp files on the default provider and ZIP/JAR provider when present, distinguish missing capability from I/O error, and only assert properties genuinely guaranteed by the API or specific provider.
