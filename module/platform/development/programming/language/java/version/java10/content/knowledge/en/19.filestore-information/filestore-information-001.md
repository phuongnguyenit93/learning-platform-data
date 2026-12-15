# `FileStore` and File System Information Containing a `Path`

*Parent topic: FileStore Information. This lesson focuses on `java.nio.file.FileStore`, how to retrieve the storage corresponding to a `Path` using `Files.getFileStore(Path)`, and how to read capacity information, device/file system type, and supported attributes. The content covers only Java knowledge still applicable in modern Java; complete examples use JDK 17 or later.*

## 1. Purpose and Meaning of `FileStore`

Imagine an application is about to write a report file to a `Path`. Before writing, you need to know which **storage** the file will reside on, whether the storage is marked read-only, and what the total capacity and estimated usable bytes are.

`Path` describes the **location** of a file or directory. `FileStore` describes the **underlying storage** where that file/directory is stored: it can be a volume, partition, storage pool, device, mount point, or a file-system-provider-dependent representation.

How to connect the two concepts:

```java
// Illustrative snippet inside a method that handles IOException:
java.nio.file.Path path = java.nio.file.Path.of(".");
java.nio.file.FileStore store =
        java.nio.file.Files.getFileStore(path);
```

**`Files.getFileStore(path)` returns the `FileStore` for the location of the file referenced by `path`.** From `store`, you can call:

- `name()`: the name of the file store, platform-dependent.
- `type()`: the type of the file store, platform-dependent.
- `isReadOnly()`: whether the file store is marked read-only.
- `getTotalSpace()`: the total size of the file store, in bytes.
- `getUnallocatedSpace()`: the number of unallocated bytes.
- `getUsableSpace()`: the estimated number of bytes currently available to the JVM.
- `getBlockSize()`: the number of bytes per storage block, if supported by the implementation; **this method was added in Java 10**.
- `supportsFileAttributeView(...)`: whether the file system on the FileStore supports the queried attribute view.

**Historical distinction:** `FileStore` and `Files.getFileStore` have existed since Java 7 (NIO.2); not the entire class was newly introduced in Java 10. The content directly tied to Java 10 is `FileStore.getBlockSize()`. Both the remaining APIs and `getBlockSize()` remain useful knowledge, not legacy.

After this lesson, you will be able to choose the right path to query the storage, read metrics safely, write cross-platform examples without hardcoding GB numbers, and avoid turning a capacity check into a guarantee that a file write will succeed.

## 2. Three Distinct Layers: `Path`, `FileSystem`, and `FileStore`

Do not conflate these concepts into one:

| Object | Question Answered | Typical API |
| --- | --- | --- |
| `Path` | Where is the file/directory located? | `Path.of(...)`, `resolve(...)`, `toAbsolutePath()` |
| `FileSystem` | Which ruleset/path model/provider interprets the Path? | `path.getFileSystem()`, `FileSystems.getDefault()` |
| `FileStore` | Which storage/volume/pool is the file on? | `Files.getFileStore(path)` |
| `FileSystemProvider` | Which implementation performs file operations? | `path.getFileSystem().provider()` |

One `FileSystem` can comprise multiple `FileStore`s. For example, on an operating system with multiple volumes or mount points, files may share the default FileSystem while residing on different storage devices.

```java
var inputPath = java.nio.file.Path.of("data", "input.csv");
var fs = inputPath.getFileSystem();

// When inputPath points to an existing and accessible file:
var store = java.nio.file.Files.getFileStore(inputPath);
```

`fs` and `store` are not the same kind of object. `path.getFileSystem()` retrieves the FileSystem associated with the Path, whereas `Files.getFileStore(path)` needs to access information about the corresponding file location and can fail due to I/O.

### 2.1. `Path` Does Not Store Free Bytes Built In

There is no reason to use `path.toString()`, `path.getRoot()`, or a file extension to infer capacity or filesystem type yourself. A mount point can reside deep in a directory tree, a network drive can be mounted under a directory, and a provider can map paths in its own way.

Query the **actual location** using `Files.getFileStore(path)` instead of guessing that all paths sharing a root reside on the same device.

### 2.2. Different Files May Share a FileStore; Similar-Looking Paths May Have Different FileStores

Two `Path`s in the same normal directory are usually stored on the same FileStore, but **do not use a shared string prefix** as a store-detection rule. Conversely, you should also not rely on `store1 == store2` to decide whether two files share the same physical storage: the API does not guarantee object identity for `FileStore` instances returned by different calls.

When you genuinely need to compare characteristics of two locations, call `Files.getFileStore(...)` for each file and use the appropriate API/contract; do not construct an answer from path characters.

## 3. `Files.getFileStore(Path)` — The Entry Point from a Path

Java signature:

```java
public static FileStore getFileStore(Path path)
        throws IOException
```

This is an API reading signature, not a standalone Java declaration to copy outside a class. To call it:

```java
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.FileStore;
import java.io.IOException;

static FileStore storeFor(Path path) throws IOException {
    return Files.getFileStore(path);
}
```

This snippet is an illustrative method that must be placed inside a class. `Files.getFileStore` is not an instance method on `Path`: do not write `path.getFileStore()`.

### 3.1. Which `Path` Should You Pass?

- **An existing file:** pass the `Path` locating that exact file.
- **An existing directory:** pass the `Path` of the directory; used to identify the storage region where the directory resides.
- **A destination file not yet created:** if you only have a path you intend to write to, you do not yet have an actual file to query. You can retrieve the `FileStore` of an **existing parent directory** as reference data for writing there, while understanding mount point/provider constraints and the true destination location when creating the file.
- **A relative path:** `Path.of(".")` is the working directory as interpreted by the current FileSystem. If you need the exact location, convert it to an absolute path or real path as intended.

Example:

```java
var directory = java.nio.file.Path.of(".")
        .toAbsolutePath()
        .normalize();

var store = java.nio.file.Files.getFileStore(directory);
```

`normalize()` only processes path elements such as `.` and `..` syntactically; it does not check existence or resolve all symbolic links. When you need to determine the actual file behind links, consider `toRealPath()` with appropriate `IOException` handling.

**Do not rely on `Files.exists(path)` and assume `Files.getFileStore(path)` is guaranteed to succeed**. The file can be deleted, moved, lose permissions, or the storage can become unavailable between the two calls. `getFileStore` itself can throw `IOException`.

### 3.2. Are There Effects When a File Is Deleted After Obtaining Its `FileStore`?

The Javadoc states clearly: once a `FileStore` has been obtained, whether operations on that object continue to depend on the existence of the file is **implementation-specific**. In particular, if the file is deleted or moved to a different FileStore, subsequent behavior is not uniformly defined across all providers.

Therefore, do not treat `store` as a "permanent binding" between a `Path` and a volume in all situations. When the application needs fresh information after a file has been moved or deleted, re-fetch the data according to the appropriate workflow and account for I/O failure.

### 3.3. Symbolic Links and Providers

`Files.getFileStore(Path)` only has an overload taking `Path`; **there is no `LinkOption...` parameter to specify how symbolic links are handled in this call itself**. If symbolic link resolution affects your requirement (for example, a link pointing to another volume), identify the path you intend to query, use `toRealPath()` when appropriate, and check the provider contract.

Do not assume a path representing a link and its real target will definitely yield identical storage information on all file systems. Network file systems, mount points, virtual file systems, or archive providers may behave differently.

## 4. Information Provided by `FileStore`

Core methods:

| Method | Return Type | Meaning |
| --- | --- | --- |
| `name()` | `String` | Implementation-defined storage pool/volume name |
| `type()` | `String` | Implementation-defined storage/file system type |
| `isReadOnly()` | `boolean` | Whether the file store is marked as not supporting file changes |
| `getTotalSpace()` | `long` | Total capacity, in bytes |
| `getUnallocatedSpace()` | `long` | Unallocated space, in bytes |
| `getUsableSpace()` | `long` | Space usable by the JVM, estimated in bytes |
| `getBlockSize()` | `long` | Bytes per block if supported |
| `supportsFileAttributeView(String)` | `boolean` | Whether the file attribute view is supported by name |
| `supportsFileAttributeView(Class<?>)` | `boolean` | Whether the file attribute view is supported by interface type |
| `getFileStoreAttributeView(Class<V>)` | `V` or `null` | Retrieves a **store** attribute view if supported |
| `getAttribute(String)` | `Object` | Reads a provider-supported FileStore-specific attribute |

`FileStore` is an **abstract** class. You do not normally instantiate `new FileStore()` directly; instead, you receive an instance returned by `Files.getFileStore(...)` or a provider API.

`name()` and `type()` are **implementation-dependent strings**. You may see names such as drive labels, filesystem types, or mount volumes, but the exact format is not a portable contract. Do not write code like:

```java
// Do not hardcode application correctness to naming conventions:
if (store.type().equals("ext4")) {
    // Assumes all filesystem characteristics are identical across machines
}
```

Filesystem type is not a complete predictor of quotas, permissions, ACLs, or read/write speed. When you need a specific capability, check that capability directly or handle the result of the actual operation.

## 5. Distinguishing the Three Space Metrics

This is the most frequently misunderstood part of `FileStore`:

### 5.1. `getTotalSpace()` — Total Store Capacity

```java
long totalBytes = store.getTotalSpace();
```

This value represents the capacity of the entire storage, **not the size of the file** passed to `Files.getFileStore(path)`. To get a file's size, use `Files.size(path)`; the two methods measure two different objects.

For example, a 3-byte file can reside on a volume of hundreds of gigabytes. `Files.size(file) == 3` does not imply `store.getTotalSpace() == 3`.

### 5.2. `getUnallocatedSpace()` — Unallocated Space

```java
long freeBytes = store.getUnallocatedSpace();
```

This is the number of unallocated bytes on the store as reported by the provider. It **does not mean** all of these bytes are guaranteed to be available for the current process to write files. Part of the space may be reserved for the system, administrative accounts, user quotas, or other policies.

### 5.3. `getUsableSpace()` — Space Usable by the JVM

```java
long usableBytes = store.getUsableSpace();
```

This is an **estimate of the number of bytes the JVM can use** on the FileStore at the time of the query. It is generally more useful than unallocated space if you want to know whether attempting to write a large file is reasonable, yet it **remains only a hint**, not a guarantee that `Files.write(...)` will succeed.

Space data can change immediately after the call: another application writes or deletes files, quotas change, remote mounted storage disconnects, or the provider updates its numbers. Do not use these calls as a space-locking reservation operation.

### 5.4. Comparison Table

| Question | Appropriate API | Should Not Be Interpreted As |
| --- | --- | --- |
| How large is the current file? | `Files.size(file)` | Volume capacity |
| What total capacity does the volume report? | `store.getTotalSpace()` | Application-specific limit |
| How much space is unallocated? | `store.getUnallocatedSpace()` | All of it guaranteed writable |
| How much can the JVM currently use? | `store.getUsableSpace()` | Future file write guaranteed to succeed |
| Is the store marked read-only? | `store.isReadOnly()` | Full permissions for a specific Path |
| How many bytes is a store block? | `store.getBlockSize()` | Mandatory buffer size for every operation |

**All space methods return byte counts as `long`**. Values can be very large and should not be cast down to `int` when storing or summing.

### 5.5. Converting Units for Reporting

```java
double usableGiB = store.getUsableSpace()
        / (1024.0 * 1024 * 1024);
```

GiB is a 1024-based unit; GB is 1000-based. When displaying values, use the proper unit label and appropriate formatting. Do not call `getUsableSpace()` and assume the result is already in MB.

If the application needs exact integers for threshold decisions, compare directly in **bytes** before formatting to GiB; rounding in the UI can hide small differences.

## 6. Complete Program — Retrieving the Store of a Temporary File

To avoid depending on paths like `C:\...` or `/home/...`, the example creates a temporary directory and creates a file inside that directory. Create **`FileStoreBasicDemo.java`**:

```java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.FileStore;

public class FileStoreBasicDemo {
    public static void main(String[] args) throws Exception {
        var directory = Files.createTempDirectory(
                "filestore-demo-");
        var file = directory.resolve("sample.txt");

        try {
            Files.writeString(file, "ABC", StandardCharsets.UTF_8);

            FileStore store = Files.getFileStore(file);
            long total = store.getTotalSpace();
            long usable = store.getUsableSpace();
            long unallocated = store.getUnallocatedSpace();

            System.out.println("fileExists=" + Files.exists(file));
            System.out.println("fileSize=" + Files.size(file));
            System.out.println("storeFound=" + (store != null));
            System.out.println("basicSupported="
                    + store.supportsFileAttributeView("basic"));
            System.out.println("spaceNonNegative="
                    + (total >= 0 && usable >= 0
                    && unallocated >= 0));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
    }
}
```

Compile and run with JDK 17 or later:

```bash
javac --release 17 FileStoreBasicDemo.java
java FileStoreBasicDemo
```

Expected stdout on a normal file system that allows creating files and reading attributes:

```text
fileExists=true
fileSize=3
storeFound=true
basicSupported=true
spaceNonNegative=true
```

Explanation:

1. `Files.createTempDirectory(...)` selects the temporary directory location of the running system; **it makes no assumption** about which drive it is on.
2. The file `sample.txt` is written with exactly 3 bytes because the three ASCII letters `ABC` in UTF-8 are 3 bytes long.
3. `Files.getFileStore(file)` retrieves the FileStore corresponding to the created file without guessing the mount point.
4. `supportsFileAttributeView("basic")` is `true` per the FileStore contract for the basic attribute view.
5. The space methods return non-negative `long` byte counts on a normal file store; the demo only checks the condition and **does not hardcode the GB figures of a specific machine**.
6. `finally` cleans up the created file and directory. If an I/O operation fails, the example may throw `IOException` instead of always producing the stdout above — which reflects the reality of accessing a real filesystem.

The lesson focuses on metadata, so the example does not attempt to create a huge file to "test" capacity. Do not use a demo to allocate gigabytes just to verify `getUsableSpace()`.

## 7. When You Need to Inspect Actual Numbers on the Running Machine

Monitoring applications or command-line tools can display the actual `FileStore`:

```java
// Illustrative snippet inside a method that throws IOException:
var target = java.nio.file.Path.of(".").toAbsolutePath();
var store = java.nio.file.Files.getFileStore(target);

System.out.println("name=" + store.name());
System.out.println("type=" + store.type());
System.out.println("readOnly=" + store.isReadOnly());
System.out.println("totalBytes=" + store.getTotalSpace());
System.out.println("unallocatedBytes=" + store.getUnallocatedSpace());
System.out.println("usableBytes=" + store.getUsableSpace());
```

**There is no single exact stdout** for this snippet: store name, filesystem type, read-only status, and capacities depend on the machine, OS, container/volume, and time of call. The snippet is not standalone because it must be placed in a class/method and handle I/O.

If you want to write automated tests, avoid patterns like:

```java
// Do not use as a portable assertion:
assert store.getTotalSpace() == 500_000_000_000L;
```

Verify invariants relevant to your functionality or create an abstraction for FileStore to test logic without depending on the actual capacity of the CI machine.

### 7.1. Do Not Log Unnecessary Infrastructure Information

`store.name()` and `type()` may reveal mount names, volumes, or environment storage configurations. In production applications, restrict logging according to security policy; when only threshold evaluation is needed, log sizes in buckets/ranges rather than writing full user paths.

## 8. `getBlockSize()` — Specific Feature Added in Java 10

`FileStore.getBlockSize()` was introduced in **Java 10**. It returns a `long` representing the number of bytes per block in the storage model provided by the provider.

```java
long blockBytes = store.getBlockSize();
```

Be clear about what this means:

- **Block size is not file size**.
- **Block size is not total filesystem capacity**.
- **Block size is not a mandatory `InputStream` buffer size**. Do not enforce that every `read`/`write` must pass a byte array of length `blockBytes`.
- `FileStore.getBlockSize()` **may not be supported by the implementation**. The contract allows throwing `UnsupportedOperationException`; the default implementation of the method in the FileStore class throws this exception.
- If supported, it returns a positive value in bytes. An `IOException` may occur during the query.
- Do not assume every volume has a 4096-byte block size. Query the actual API or provide a fallback mode if the block size is not a mandatory requirement.

Proper handling example:

```java
try {
    long blockBytes = store.getBlockSize();
    System.out.println("blockBytes=" + blockBytes);
} catch (UnsupportedOperationException ex) {
    System.out.println("blockSize=unsupported");
}
```

This is an illustrative snippet requiring an already-obtained `store` variable. **Stdout depends on the provider**: if supported, it prints a specific positive number; if unsupported, it prints `blockSize=unsupported`. Do not put a single hardcoded number into expected output for all machines.

### 8.1. When Is Block Size Useful?

Block information can help evaluate storage characteristics or guide optimization after measurement. However, I/O performance also depends on caching, OS buffers, disk type, network, access patterns, and the Java implementation. Do not turn `getBlockSize()` into a "formula for choosing the optimal buffer" without benchmarking.

If you write a cross-OS library, treat `getBlockSize` as an **optional capability**: if unsupported, preserve core functionality instead of forcing the application to abort solely due to missing metadata.

## 9. Which File Attribute Views Does a FileStore Support?

`FileStore` has overloads:

```java
boolean supportsFileAttributeView(String name);

boolean supportsFileAttributeView(
        Class<? extends FileAttributeView> type);
```

Typical view names:

| Attribute View | Purpose | Notes |
| --- | --- | --- |
| `"basic"` / `BasicFileAttributeView` | Basic information such as modification times and file size | FileStore contract always supports basic |
| `"posix"` / `PosixFileAttributeView` | POSIX-style permissions/group/owner | Not available on all providers |
| `"dos"` / `DosFileAttributeView` | DOS flags such as hidden, read-only | Not available on all providers |
| `"acl"` / `AclFileAttributeView` | Access control lists | Provider-dependent |
| `"user"` / `UserDefinedFileAttributeView` | Application-defined custom attributes | Support not guaranteed |
| `"owner"` / `FileOwnerAttributeView` | File owner information | Provider-dependent |

Example:

```java
var store = java.nio.file.Files.getFileStore(path);

boolean basicSupported = store.supportsFileAttributeView("basic");
boolean posixSupported = store.supportsFileAttributeView("posix");

boolean typedBasicSupported = store.supportsFileAttributeView(
        java.nio.file.attribute.BasicFileAttributeView.class);
```

This is an illustrative snippet where `path` is an existing Path. `basicSupported` and `typedBasicSupported` must be `true` per the API; `posixSupported` depends on the filesystem and provider. A Windows volume may support different views than a Linux mount, and a virtual filesystem may differ from both.

### 9.1. Capability Is Not Permission on a Specific File

If `store.supportsFileAttributeView("posix")` is `true`, that **does not guarantee** the process is allowed to view or modify every POSIX attribute on every file on the store.

The right approach:

1. Ask the FileStore whether it supports the required attribute group.
2. Call `Files.getFileAttributeView(path, PosixFileAttributeView.class)` or the corresponding API for the specific file.
3. Handle `IOException`, permissions, and actual provider limits.

If you only need to check whether a file is writable, `Files.isWritable(path)` has a different meaning from `store.isReadOnly()`. Neither guarantees that a future write operation will succeed.

### 9.2. Do Not Confuse FileStore Attribute View with File Attribute View

Two API groups:

- `store.getFileStoreAttributeView(MyStoreView.class)` retrieves a **FileStore attribute view** if supported by the provider; it may return `null`.
- `Files.getFileAttributeView(path, BasicFileAttributeView.class)` retrieves the **attribute view of the file referenced by Path**.

They are not interchangeable. `getFileStoreAttributeView` has a generic bound of `FileStoreAttributeView`, not `BasicFileAttributeView`. Do not try passing `BasicFileAttributeView.class` to FileStore's method just because both names contain "AttributeView".

## 10. Complete Program — Distinguishing `FileSystem`, `FileStore`, and File Attributes

Create **`FileStoreVsSystemDemo.java`**:

```java
import java.nio.file.Files;
import java.nio.file.FileStore;

public class FileStoreVsSystemDemo {
    public static void main(String[] args) throws Exception {
        var directory = Files.createTempDirectory(
                "store-vs-system-");
        var file = directory.resolve("x.dat");

        try {
            Files.write(file, new byte[] {1, 2});

            var fileSystem = file.getFileSystem();
            FileStore store = Files.getFileStore(file);

            System.out.println("pathFileSystem="
                    + (fileSystem != null));
            System.out.println("pathFileStore="
                    + (store != null));
            System.out.println("basicView="
                    + store.supportsFileAttributeView("basic"));
            System.out.println("fileBytes=" + Files.size(file));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(directory);
        }
    }
}
```

Run:

```bash
javac --release 17 FileStoreVsSystemDemo.java
java FileStoreVsSystemDemo
```

Stdout:

```text
pathFileSystem=true
pathFileStore=true
basicView=true
fileBytes=2
```

What the code shows:

- `Path.getFileSystem()` accesses the FileSystem object associated with the Path.
- `Files.getFileStore(file)` accesses the actual storage containing the file.
- `Files.size(file)` returns the size of the **individual file**, whereas space metrics from `store` describe the entire storage.
- There is no requirement that `fileSystem` and `store` be equal or of the same type.
- Uses a short byte array as sample data without touching existing project files.

## 11. `isReadOnly()` — Useful, but Not a Full Permission Check

`store.isReadOnly()` returns `true` if the store does not support changes to files. This is information at the **storage layer**.

However:

- `false` **does not guarantee** a specific file/path is writable. The user may lack permissions, the parent directory may disallow file creation, quotas may be exhausted, or storage may be disconnected.
- `true` indicates the read-only property of the store, though the application still needs to handle write errors per the I/O contract.
- `Files.isWritable(path)` checks at the path level and available permissions according to the provider; its result can also change after the check.
- Do not treat "10 GiB usable left" plus "not read-only" as a space reservation or a guarantee of write permission.

A reasonable preflight can skip a pointless operation if the store is read-only, but **the actual write operation must handle failures itself**.

### 11.1. Why Keep the Phrasing "May Attempt Write" Instead of "Allowed to Write"?

If you need to allocate a large file, use `getUsableSpace()` metrics to **assess** the likelihood of success. In practice, however, quotas, access permissions, file types, provider policies, concurrent changes, and I/O errors also apply.

That is why a variable name like `mayAttemptWrite` is more accurate than `guaranteedCanWrite`.

## 12. Design Example — Space Preflight Is Only a Hint

Create **`StorageGuardDemo.java`**:

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.FileStore;

public class StorageGuardDemo {
    static boolean mayAttempt(
            FileStore store, long payloadBytes, long reserveBytes)
            throws IOException {
        if (payloadBytes < 0 || reserveBytes < 0) {
            throw new IllegalArgumentException("negative");
        }

        if (store.isReadOnly()) {
            return false;
        }

        long neededBytes = Math.addExact(
                payloadBytes, reserveBytes);

        return store.getUsableSpace() >= neededBytes;
    }

    public static void main(String[] args) throws Exception {
        var folder = Files.createTempDirectory(
                "storage-guard-");

        try {
            var store = Files.getFileStore(folder);

            System.out.println("zeroNeedsValidation="
                    + (mayAttempt(store, 0, 0)
                    == !store.isReadOnly()));

            try {
                mayAttempt(store, -1, 0);
            } catch (IllegalArgumentException ex) {
                System.out.println("negativeRejected=true");
            }
        } finally {
            Files.deleteIfExists(folder);
        }
    }
}
```

Run:

```bash
javac --release 17 StorageGuardDemo.java
java StorageGuardDemo
```

Stdout on a normal file system reporting non-negative space:

```text
zeroNeedsValidation=true
negativeRejected=true
```

Meaning:

1. The method rejects negative byte counts.
2. `isReadOnly()` and `getUsableSpace()` are used for a preliminary evaluation of a write operation.
3. `Math.addExact` checks for overflow in `long` addition; if the sum is unrepresentable, Java throws `ArithmeticException` instead of silently producing a negative number.
4. `mayAttempt(...) == true` **should never be interpreted as "write guaranteed to succeed"**. The caller still needs to perform the write and handle `IOException`, quota/permission issues, and cleanup on failure.
5. Use `long` bytes end-to-end instead of casting to `int` or rounding to GiB before comparing thresholds.

In real code, estimate the data to be written in the **exact byte representation** of the output; do not use `String.length()` as the byte count when encoding UTF-8 text or a multi-byte charset.

## 13. Enumerating All Stores and Getting a Path's Store Are Two Different Things

`Files.getFileStore(path)` retrieves **one** FileStore for that file/directory.

If you need to enumerate the stores exposed by a FileSystem:

```java
var fs = java.nio.file.FileSystems.getDefault();

for (var store : fs.getFileStores()) {
    System.out.println(
            store.name() + " / " + store.type());
}
```

This is an illustrative snippet whose stdout is machine-dependent. `FileSystem.getFileStores()` returns an `Iterable<FileStore>` representing the storage stores visible to that file system/provider. It is **not** equivalent to listing a directory, and it does not guarantee a fixed count, order, or names across Windows, Linux, virtual machines, containers, or file system providers.

| Need | API |
| --- | --- |
| Know which store `/data/report.csv` belongs to | `Files.getFileStore(path)` |
| Discover stores visible to the default FileSystem | `FileSystems.getDefault().getFileStores()` |
| Get the file system provider of a Path | `path.getFileSystem().provider()` |
| Get a list of files in a directory | `Files.list(path)` / `Files.newDirectoryStream(path)` |
| Get the size of a file | `Files.size(path)` |

**Do not assume `getFileStores()` returns every physical volume on the machine**. The list depends on the provider, permissions, and accessibility. A network store may appear or disappear; some virtual FileSystems also have different storage semantics from traditional volumes.

## 14. `getAttribute` and Provider-Specific Attributes

`FileStore.getAttribute(String attribute)` lets you read store-specific attributes, usually in the form:

```text
view-name:attribute-name
```

The Javadoc illustrates a hypothetical supported `zfs`-style view:

```java
// Example ONLY valid on a provider with the corresponding attribute:
boolean compression =
        (Boolean) store.getAttribute("zfs:compression");
```

**Do not run this line on every machine** because the `zfs` view/`compression` is not a universal attribute that Java SE requires every FileStore to support. It can throw `UnsupportedOperationException`; when an I/O error occurs, it can throw `IOException`.

Some providers expose custom attributes or custom `FileStoreAttributeView`s. When application code needs a non-standard attribute:

1. Verify that the filesystem/provider actually supports that feature.
2. Check the provider's documentation for view name, return type, and exceptions.
3. Keep a fallback branch if the view is absent.
4. Do not cast to `(Boolean)` or `(Long)` unless the provider clearly specifies the type.
5. Do not substitute real testing with merely recognizing `store.type()` as a familiar name.

**`supportsFileAttributeView("posix")` does not guarantee `getAttribute("posix:...")` makes sense as file-level attributes**. `supportsFileAttributeView` queries support for storing attributes on files; `FileStore.getAttribute` reads attributes belonging to the **store** according to provider-defined views.

## 15. Common Error Ordering and How to Handle Them

| Issue | Typical Cause | Handling Approach |
| --- | --- | --- |
| `Files.getFileStore(path)` throws `IOException` | File missing/inaccessible, storage/provider error | Validate path, permissions, and I/O state; handle error at call site |
| `getTotalSpace` / `getUsableSpace` throws `IOException` | Unable to read storage metrics | Display "unknown" or fail gracefully |
| `getBlockSize` throws `UnsupportedOperationException` | Provider does not support optional API | Use a fallback; do not assume a block size |
| `getAttribute("x:y")` throws `UnsupportedOperationException` | View/attribute absent or unsupported for reading | Do not use non-standard attributes without knowing the provider |
| `supportsFileAttributeView("posix")` is `false` | Store does not provide POSIX view | Choose platform-appropriate API/approach |
| `isReadOnly()` is `false` but write fails | Permission/quota/race/I/O | Still handle exceptions from the write operation |
| `getUsableSpace()` is large but file cannot be written | Space is only a hint; other limits apply | Do not use space check as a guarantee |
| `name/type` differs across machines | Implementation-dependent strings | Do not hardcode format in logic |
| Comparing `store1 == store2` is inconsistent | Object identity is not a portable mount criterion | Avoid inferring physical equivalence from `==` |
| FileStore obtained for a file, then file moves to another store | Stale info may no longer be meaningful | Re-fetch metadata when needed; do not retain object indefinitely |

For real I/O, catch `IOException` at the appropriate layer that can handle it, report errors properly, or propagate to the caller. Do not catch and ignore every `Exception` and lose diagnostic information about storage device state.

## 16. Temporal Instability and Concurrency

FileStore information is a **point-in-time observation**. Immediately after reading it:

- Another process may write large data, reducing usable space.
- A user may delete files or change quotas.
- A mount point or network drive may change connection state.
- The path may be replaced by a symbolic link or a different file.
- An application may move the file to another FileStore.

That is why checks like:

```java
long usable = store.getUsableSpace();

if (usable >= expectedBytes) {
    // Must still handle Files.write(...) errors during actual write.
}
```

are only preflights. Do not follow a "check then trust forever" (time-of-check-to-time-of-use) pattern. Even calling `Files.exists(path)` before `getFileStore(path)` cannot prevent a race condition where the file is deleted.

**For uploads or large file writes**, pay attention to resource policies, quotas, application-layer size limits, temporary file writes, and cleanup on failure. `FileStore` provides an initial signal rather than replacing resource management or data transactions.

## 17. How to Test Cross-Platform?

### 17.1. What Can Be Asserted Reliably

In an example with a program-created temporary file and `"ABC"` data:

- `Files.exists(file)` is `true` immediately after a successful write.
- `Files.size(file)` is `3` bytes.
- `Files.getFileStore(file)` returns a FileStore or throws `IOException`.
- `store.supportsFileAttributeView("basic")` is `true` per the Java contract.
- The software should return an appropriate result or a handled I/O error if storage is unavailable.

### 17.2. What Should Not Be Hardcoded

- `store.name()` equals a specific volume string.
- `store.type()` always equals `NTFS`, `ext4`, or a single filesystem type.
- `store.getUsableSpace()` equals a fixed byte value or remains identical across two calls.
- `store.getBlockSize()` always returns `4096`; it might be unsupported.
- `FileSystems.getDefault().getFileStores()` always has exactly two elements in some order.
- An `isReadOnly`/`isWritable` check suffices to guarantee future writability.

If you want to test threshold-comparison logic, decouple it from I/O calls or use a mock abstraction independent of real CI machine capacity. Do not write a test expecting the system to have over 10 GiB free to prove a function correct.

### 17.3. Do Not Use `Path.toString()` as a FileStore Identifier

`Path` represents a logical path according to a provider. Differences in casing, separators, symbolic links, mounts, or mapped drives can cause different Path strings to point to the same storage region, or strings with the same prefix to yield different actual stores.

Choose APIs based on **semantics**: `Files.getFileStore` returns storage info for a file; `Files.isSameFile` compares files when appropriate; `Path.toRealPath` resolves existing paths. Do not use one API to infer the contract of another.

## 18. Common Misconceptions

| Misconception | Accurate Explanation |
| --- | --- |
| "`FileStore` is an entirely new type in Java 10." | FileStore has existed since Java 7; `getBlockSize` was added in Java 10 |
| "`Path` has `getFileStore()`." | Call `Files.getFileStore(path)` |
| "`path.getRoot()` reliably identifies the actual volume." | Not in all mount/provider cases |
| "`FileStore.getTotalSpace` returns the file size." | It returns store capacity; use `Files.size(path)` for a file |
| "`getUnallocatedSpace` is the number of bytes the JVM can definitely write." | It is unallocated bytes; the JVM may be subject to quotas/restrictions |
| "`getUsableSpace` guarantees writing will succeed." | It is an advisory hint that changes continuously |
| "`isReadOnly=false` guarantees every file is writable." | Permissions and I/O errors can still deny writes |
| "`getBlockSize` is definitely available on every store." | It can throw `UnsupportedOperationException` |
| "Block size is always 4 KiB." | Depends on FileStore/provider |
| "`supportsFileAttributeView("posix")` is always true." | POSIX is not available on every provider |
| "Having the POSIX view means every file can be chmod'd." | Capability differs from permissions on a specific file |
| "FileStore and FileSystem are the same." | FileSystem defines the path system; FileStore is a storage region |
| "`name()` or `type()` has a universal format across all OSes." | Implementation-specific |
| "`FileStore.getAttribute("zfs:compression")` is always valid." | Provider-specific attribute |
| "`getFileStore(path)` after a file is deleted remains always valid." | Javadoc defines no universal behavior when a file is deleted/moved |
| "All Paths sharing a root reside on one store." | Mount points and providers can cause them to differ |
| "One FileStore contains only one file." | A FileStore normally contains many files/directories |
| "`getFileStores()` lists all files in a directory." | It lists the FileSystem's stores, not files |
| "Reading capacity once allows reusing it forever." | Metadata changes; consider time-of-check/time-of-use |

## 19. Exercises with Answers

### Exercise 1 — Path and Store

```java
var path = java.nio.file.Path.of("reports", "daily.txt");
// No code has created daily.txt yet.
var fs = path.getFileSystem();
```

What is `fs`? How do you obtain the store containing the file once the file exists?

**Answer:** `fs` has type `FileSystem` associated with the Path, **not FileStore**. When the file exists and is accessible, call `Files.getFileStore(path)`. If the intended file does not exist yet, you can inspect the FileStore of an **existing parent directory** as a hint for where you plan to create the file, while still handling the actual file creation operation.

### Exercise 2 — File Size and Store Capacity

`Files.size(file)` returns `4096L`, while `store.getTotalSpace()` returns a much larger number. Is there a contradiction?

**Answer:** No. The first result is the size of that specific file in bytes; the second result is the total capacity of the FileStore containing the file.

### Exercise 3 — Unallocated and Usable

`getUnallocatedSpace()` returns a large number, yet `getUsableSpace()` is smaller. How can this be explained?

**Answer:** The provider/OS may restrict how much space the JVM is allowed to use (quotas, reserved space, etc.). `getUnallocatedSpace` describes unallocated bytes, whereas `getUsableSpace` estimates bytes usable by the JVM.

### Exercise 4 — Block Size

```java
var store = java.nio.file.Files.getFileStore(path);
var blockBytes = store.getBlockSize();
```

Why might the second statement fail even though Java 17 has the `getBlockSize` API?

**Answer:** The method has existed since Java 10, but a provider may not support it; it is permitted to throw `UnsupportedOperationException`. You need to handle the unsupported branch if block size is only optional metadata.

### Exercise 5 — POSIX Attributes

```java
boolean supported = store.supportsFileAttributeView("posix");
```

If `supported` is `true`, does the application already have permission to edit owner/permissions of every file?

**Answer:** No. This is a capability of the FileStore; permissions on individual files and actual operations still depend on the filesystem, user account, and provider, and can throw `IOException`.

### Exercise 6 — Read-Only

`store.isReadOnly() == false` and `getUsableSpace() > 1_000_000L`. Can you guarantee writing a 1 MB file will succeed?

**Answer:** No. The directory may lack create-file permissions, or there may be quotas, I/O failure, or space changes after the check. You still must catch errors when writing.

### Exercise 7 — Volatile Metadata

You obtain a `FileStore` for file A, then delete A and move a new file to another mount. Can you trust that results from the earlier `store` still describe the new file?

**Answer:** No. The Javadoc does not define universal behavior for an already-obtained FileStore when a file is deleted or moved across stores. Re-query for the appropriate file/path when current information is needed.

### Exercise 8 — Listing Stores

Distinguish `FileSystems.getDefault().getFileStores()` and `Files.getFileStore(path)`.

**Answer:** The first returns an Iterable of FileStores exposed by the default FileSystem; the second returns the store associated with a specific file location. Do not turn the count or format of the first list into a portable assumption.

### Exercise 9 — Same Root, Different Mount

A system has files `/data/a.txt` and `/mnt/archive/b.txt`; both paths share the root `/`. Can you conclude they are on the same volume?

**Answer:** No. The syntactic root `/` is not enough to identify the mount/storage. Call `Files.getFileStore` for the actual location and handle the corresponding filesystem provider.

### Exercise 10 — CI Testing

A test asserts `store.getUsableSpace() == 10_000_000L`. Why is this fragile?

**Answer:** Free space depends on the system, other processes, and timing. Test byte-based logic using controlled data instead of requiring real metadata to equal a fixed value.

### Exercise 11 — Estimating Memory/Space Needed to Write

A report contains 1 million characters. Can you treat `1_000_000` characters as `1_000_000` bytes to compare against `getUsableSpace`?

**Answer:** Not in general. With UTF-8, many Unicode characters use more than one byte; some characters outside the BMP use two `char` units yet take four UTF-8 bytes. Estimate or compute the **actual byte count of the output encoding**, add reasonable overhead/reserve, and still account for I/O failure.

### Exercise 12 — Storage Attributes

Can you call `store.getAttribute("zfs:compression")` on every Windows and Linux machine?

**Answer:** No. That is an example of a provider-dependent attribute. Use it only when the provider/file store has a supporting view and documented name/type, with branches handling `UnsupportedOperationException`/`IOException`.

## 20. Project Application Checklist

Before using `FileStore` in a feature, check:

1. **Does the queried Path locate the exact file/directory?** Avoid guessing from file name or root.
2. **Does the file already exist?** If not, inspect an existing parent directory and understand the result is only advisory.
3. **Is `IOException` from `Files.getFileStore` handled?** Even if `Files.exists` returned true beforehand.
4. **Are `FileSystem` and `FileStore` kept distinct?** They are two different layers.
5. **Do you need file size or volume capacity?** `Files.size` differs from `getTotalSpace`.
6. **Are you using usable or unallocated?** Do not treat the two numbers as equivalent.
7. **Are you using `long` for bytes and proper GiB/GB labels?** Do not downcast to `int`.
8. **Do you treat space as only a hint?** The actual write operation must still handle errors.
9. **Are you checking read-only for the right purpose?** `isReadOnly` is not a file permission check.
10. **Are you using `getBlockSize`?** Have you handled `UnsupportedOperationException` when the provider does not support it?
11. **Do you need to know POSIX/DOS/ACL support?** Check capability with `supportsFileAttributeView`.
12. **Are you confusing `FileStoreAttributeView` and `FileAttributeView`?** Choose the right attribute level.
13. **Are you using specialized `getAttribute` calls?** Only use names/types actually provided by the provider.
14. **Do you rely on `name/type` for business logic?** Avoid inferring behavior from implementation-specific string formats.
15. **Do you compare FileStores with `==` to conclude they are the same volume?** Do not rely on object identity.
16. **Do you account for changes after a file is deleted/moved?** Old metadata has no contract describing a new file.
17. **Do you need continuously updated data?** Refresh appropriately; do not cache free bytes forever.
18. **Do you infer all volumes from `getFileStores()`?** Enumeration is provider-dependent.
19. **Are your tests portable?** Do not hardcode store names, types, block sizes, or free GB numbers.
20. **Do you need user-side resource limits?** Enforce upload/backup limits at the application layer rather than relying solely on storage metadata.
21. **Are there concurrent accesses from multiple threads/processes?** Space is not a reservation; design for race handling.
22. **Do you have a proper error-handling policy?** If store information cannot be read, do not assume there is always enough space.

**Takeaway:** `Files.getFileStore(Path)` identifies the **FileStore containing the file/directory located by Path**, from which you can query name, type, read-only status, space metrics, and file system attribute capabilities. `FileStore` has existed since NIO.2/Java 7; `getBlockSize()` was added in Java 10 and may be unsupported. Space metrics are **point-in-time and advisory**, not a guarantee that writes will succeed. Keep clear boundaries between file, file system, and file store, and write code that handles I/O and platform-dependent results.

### API Documentation

- [Files.getFileStore(Path) — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/Files.html)
- [FileStore — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileStore.html)
- [FileSystem — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/FileSystem.html)
- [BasicFileAttributeView — Java SE 17](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/attribute/BasicFileAttributeView.html)
