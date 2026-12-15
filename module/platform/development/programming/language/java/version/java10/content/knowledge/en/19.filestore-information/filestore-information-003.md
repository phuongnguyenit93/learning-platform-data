# Distinguishing Block Size from File Size in Java 10

## 1. Goal: Two Quantities with Different Scopes and Meanings

When querying storage information with Java NIO.2, two numbers are easily confused:

- **FileStore block size** (*file-store block size*): the number of **bytes per block**, obtained via `FileStore.getBlockSize()`. This is a **property of the storage system** containing the file, not the byte count of a file's contents. This method was added in **Java 10** and continues to exist in modern Java.
- **File size** (*file size*): the number of **bytes of the file** according to metadata, usually obtained via `Files.size(path)` or `BasicFileAttributes.size()`. For regular files, this is the **logical size**, which may differ from actual allocated storage space.

For example, a **5,001-byte** file can reside on a FileStore with a **4,096-byte** block size. These two numbers do not conflict:

- `5_001` is the logical size of the **specific file**.
- `4_096` is the size of **one storage block** in the hypothetical example.
- `8_192` is the result of **theoretically rounding** 5,001 bytes up to a multiple of 4,096. **Do not claim** this is the actual disk bytes allocated to the file without real allocation information.

The last point is especially important for **sparse files**, compression, deduplication, clone/reflink, network file systems, and metadata. `FileStore.getBlockSize()` is **not** an API for accurately measuring how much space an individual file occupies on a device.

### After This Lesson, You Will Be Able To

1. Distinguish bytes/block from bytes/file and from total FileStore capacity.
2. Use `Files.getFileStore(path)` combined with `FileStore.getBlockSize()` from Java 10.
3. Use `Files.size(path)` and `BasicFileAttributes.size()` and understand their limitations.
4. Explain block rounding: when it serves as an illustration and why it **does not guarantee** real allocated space.
5. Recognize `IOException` and `UnsupportedOperationException` when querying a FileStore.
6. Avoid confusing block size with sector size, page size, buffer size, file length, total capacity, or free space.
7. Run a Java 17+ example with deterministic stdout on systems with an appropriate FileStore provider.
8. Choose the right metric when displaying file sizes, calculating uploads, planning quotas, estimating capacity, and monitoring disks.

**Scope limit:** The content uses only APIs and principles still applicable in modern Java; it does not rely on assumptions about a single OS, drive, or file system.

## 2. Background Concepts: File, FileStore, and Block

### 2.1. `Path` Represents a File Location

In `java.nio.file`, a `Path` identifies a path to a file or directory according to a file-system provider:

~~~java
import java.nio.file.Path;

Path path = Path.of("data", "report.bin");
~~~

`Path` is a **path representation object**; it has no fixed block-size property derivable solely from the filename string. To obtain storage information, you must query the provider and FileStore containing that object.

### 2.2. `FileStore` Represents a Storage Pool/Store

`FileStore` in `java.nio.file` represents where the file system stores files and provides information such as:

- FileStore name and type: `name()`, `type()`.
- FileStore capacity: `getTotalSpace()`.
- Unallocated space: `getUnallocatedSpace()`.
- Space usable by the JVM: `getUsableSpace()`.
- Block size: `getBlockSize()` (**since Java 10**).
- Read-only status and supported file attribute views.

A single FileStore can contain many files, each with a **different size**, whereas querying `getBlockSize()` returns a property of **that FileStore**.

### 2.3. What Is a Block?

Storage is typically organized into **block units** (*blocks*). The JavaDoc for `FileStore.getBlockSize()` describes a block as the smallest unit of storage of a file store, and underlying read/write operations typically occur in multiples of blocks.

However, distinguish the **device/file-system layer** from **Java's byte read/write API**:

- `OutputStream.write(byte[])` can be called with an array of 1 byte, 100 bytes, or 5,001 bytes.
- `Files.write(path, byte[])` can create a file with a logical size that is not a multiple of the block size.
- The file system and buffers handle organizing underlying I/O operations. Callers **do not have to** pad byte-array lengths with extra bytes just because the block size is 4 KiB.

**Dangerous mistake:** writing extra padding bytes into a file so its length becomes a multiple of the block size can **alter the file's format and contents**. For most ordinary data formats, never do this.

## 3. `FileStore.getBlockSize()` — Core API of Java 10

Signature:

~~~java
public long getBlockSize() throws IOException
~~~

Class containing the method:

~~~java
java.nio.file.FileStore
~~~

According to the current JavaDoc:

| Property | Contract |
| --- | --- |
| **Since** | **10** |
| Return value | A **positive** `long`, representing the number of bytes per block of the FileStore. |
| `IOException` | May occur if an I/O error happens while querying storage information. |
| `UnsupportedOperationException` | May occur if the operation/provider does not support the query. |
| Implementation Requirements | The default implementation in the `FileStore` class throws `UnsupportedOperationException`; supporting providers must implement appropriate behavior. |

**Do not assume** every provider or every type of FileStore always supports `getBlockSize()`. For instance, a virtual provider, network storage, or custom implementation might not expose this information.

### 3.1. Querying FileStore from a Specific File

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void inspectBlockSize(Path file) throws IOException {
    FileStore store = Files.getFileStore(file);

    try {
        long bytesPerBlock = store.getBlockSize();
        System.out.println("Bytes per block: " + bytesPerBlock);
    } catch (UnsupportedOperationException ex) {
        System.out.println("Block size is not supported by this provider");
    }
}
~~~

The snippet above is a **standalone method** to be placed inside an appropriate class. It has no fixed stdout because block size depends on the actual FileStore.

Key takeaways:

1. `Files.getFileStore(file)` locates the **FileStore containing the object at the path**.
2. `store.getBlockSize()` queries a property **of the storage store**, not the size of `file`.
3. If a valid value is returned, it is **greater than 0**.
4. If unsupported, handle `UnsupportedOperationException` and adopt an alternative strategy per business requirements.
5. `IOException` can still occur in `Files.getFileStore` or `getBlockSize` and must be caught or declared.

Do not determine `FileStore.getBlockSize` by guessing from a drive letter or hardcoding 4096. Query the actual provider when a feature genuinely needs block information.

### 3.2. Why Is There No "Per-File Block Size" in This Call?

Signature-wise, `getBlockSize()` is a **method of `FileStore`** and takes no `Path` parameter. It cannot describe "how many bytes long file A is" or "how many physical bytes file B actually occupies".

Two files of different sizes on the **same FileStore** may share the same `store.getBlockSize()` value, yet that **does not imply** the two files consume the same actual space, or equal their respective rounded logical sizes.

### 3.3. Do Not Mix Block Size with Other Units

| Term | Scope | Notes |
| --- | --- | --- |
| **FileStore block size** | FileStore/file-system provider | `FileStore.getBlockSize()`, bytes/block; Java 10+. |
| **Logical file size** | Specific file | `Files.size(path)`, bytes/file. |
| **Device sector size** | Storage device layer | No contract saying it equals `FileStore.getBlockSize()`. |
| **Memory page size** | Operating system virtual memory | Not the parameter returned by `FileStore.getBlockSize()`. |
| **Java I/O buffer size** | Buffer used by the application | Can be chosen based on workload; not required to equal block size. |
| **FileStore total capacity** | Entire FileStore | `getTotalSpace()`, total bytes of the store. |
| **Available/usable space** | Entire FileStore relative to system/JVM | `getUnallocatedSpace()`, `getUsableSpace()`; not a single file's size. |

For example, Java using `byte[] buffer = new byte[8192]` does not mean the FileStore's block size is 8192 bytes. A buffer is a **software choice**, whereas a block size is a **storage property**.

## 4. `Files.size(path)` — Logical File Size

Signature:

~~~java
public static long size(Path path) throws IOException
~~~

`Files.size(path)` returns the number of bytes of the file. For a **regular file**, this is the standard way to get the logical size. It **differs** from the actual storage bytes used on the file system because it can be affected by:

- **Sparse** files with empty regions that have no corresponding physical data.
- **Compression** at the file system layer.
- Storage sharing/deduplication across multiple files.
- Other file system/provider-dependent factors.

For files that are **not regular files**, the JavaDoc does not define a universal meaning for the result of `Files.size`: the value is **implementation specific**. Do not use `Files.size(directory)` as the total size of all files inside a directory.

Example:

~~~java
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("report.bin");
long fileBytes = Files.size(path);

System.out.println("Logical file length: " + fileBytes);
~~~

This is an illustrative snippet: `report.bin` must exist and the caller must handle `IOException`. The call **does not provide** the number of blocks allocated on disk.

### 4.1. `BasicFileAttributes.size()` Is Also File Size

~~~java
import java.nio.file.Files;
import java.nio.file.attribute.BasicFileAttributes;

BasicFileAttributes attrs =
        Files.readAttributes(path, BasicFileAttributes.class);

long fileBytes = attrs.size();
~~~

`BasicFileAttributes` also tells you regular file, directory, symbolic link, modification time, etc. The `size()` value is the file size in bytes per the corresponding metadata contract.

For a **stable regular file**, `Files.size(path)` and `attrs.size()` normally give the same logical value. However, if the file is modified **between the two metadata reads**, do not assume the two values will match: this is not a system-wide atomic snapshot.

### 4.2. Do Not Infer File Size from `String` Length

If a file is saved as UTF-8:

~~~java
String text = "Aé";
System.out.println(text.length()); // 2

byte[] encoded = text.getBytes(java.nio.charset.StandardCharsets.UTF_8);
System.out.println(encoded.length); // 3
~~~

`String.length()` measures the **number of UTF-16 code units**, not the byte size of the encoded text. `é` (U+00E9) uses **two UTF-8 bytes** and one UTF-16 code unit, so `"Aé"` has:

- `String.length() == 2`.
- `getBytes(UTF_8).length == 3`.
- When written entirely to a UTF-8 file with no extra bytes, `Files.size(path) == 3`.

With emojis or non-BMP Unicode characters, the difference among UTF-8 bytes, UTF-16 code units, and Unicode code points can be even larger. **Only `Files.size` measures the logical size of a file on the file system**, not `String.length`.

## 5. Rounding Bytes by Block Size: A Model, Not a Disk Measurement

Assume a simple storage system using **4 KiB = 4096-byte blocks** where **each file is allocated whole blocks**. Then, to calculate the minimum block-rounded bytes under the model:

~~~text
blocks = ceil(logicalFileBytes / blockBytes)
roundedBytes = blocks * blockBytes
~~~

For non-negative integers and a positive block size:

~~~text
blocks = logicalFileBytes / blockBytes + (logicalFileBytes % blockBytes == 0 ? 0 : 1)
~~~

Illustrative table:

| Logical File Size | Assumed Block | Modeled Block Count | Modeled Rounded Bytes |
| ---: | ---: | ---: | ---: |
| 0 B | 4096 B | 0 | 0 B |
| 1 B | 4096 B | 1 | 4096 B |
| 4095 B | 4096 B | 1 | 4096 B |
| 4096 B | 4096 B | 1 | 4096 B |
| 4097 B | 4096 B | 2 | 8192 B |
| 5001 B | 4096 B | 2 | 8192 B |
| 8192 B | 4096 B | 2 | 8192 B |
| 8193 B | 4096 B | 3 | 12288 B |

**All "rounded bytes" values in this table are theoretical values for the stated assumption, not actual measured `allocatedBytes` of a file.**

### 5.1. Why Shouldn't 5001 → 8192 Be Treated as an Actual Measurement?

Because rounding applies only to **a simplified allocation model**. A real file system can:

- Omit allocating blocks for logical regions without data (**sparse file**).
- Compress data so stored bytes are fewer than logical size.
- Use metadata and additional storage structures.
- Share the same physical extents across multiple files.
- Have management structures, preallocation, snapshots, and different allocation policies.
- Write to the device using its own optimizations.

Therefore, **`ceil(Files.size(path) / store.getBlockSize()) * store.getBlockSize()` is not a standard API for obtaining a file's allocated space**.

### 5.2. Why Can an Empty File Still Consume Resources?

Under the simple data model, an empty file contains **0 bytes of content**, so the required content block count is 0. Yet the file system still must store the filename, metadata, or other structures. Thus **logical size 0** does not prove **overall storage cost is strictly 0**.

Do not arbitrarily add metadata into `Files.size`, because its return value has a different contract.

### 5.3. Avoiding Integer Overflow When Computing Block Rounding

Short form:

~~~java
// NOT safe if value is near Long.MAX_VALUE:
// long rounded = ((size + block - 1) / block) * block;
~~~

The expression `size + block - 1` and the final multiplication can **overflow `long`**. If you truly need a function computing **hypothetical** block-rounded bytes, use quotient/remainder and overflow checks:

~~~java
static long hypotheticalWholeBlocks(long logicalBytes, long blockBytes) {
    if (logicalBytes < 0 || blockBytes <= 0) {
        throw new IllegalArgumentException("Invalid sizes");
    }

    long blocks = logicalBytes / blockBytes;
    if (logicalBytes % blockBytes != 0) {
        blocks = Math.addExact(blocks, 1);
    }
    return Math.multiplyExact(blocks, blockBytes);
}
~~~

This function **does not access the file system**. It only computes a theoretical result from its two input parameters, and `Math.multiplyExact` may throw `ArithmeticException` when the result exceeds `long` range.

**Do not** use this function as a physical capacity measurement. It is only useful for simulations, demonstrating block rounding, or a protocol that explicitly defines padding rules.

## 6. Situations Where Logical Size Differs from Actual Storage Space

### 6.1. Sparse Files

A sparse file can have a **very large logical length**, while some logical regions have not been fully allocated on the storage device. The file system can represent those "holes" as zero bytes when read without storing all those zero bytes on disk.

Hence:

~~~text
Files.size(sparseFile) = large logical length
Allocated physical bytes = may be much smaller
~~~

Do not assume a 100 GiB logical file must have used 100 GiB physically. However, **not every provider/file system supports sparse files identically**, and allocation behavior can change after writing data.

### 6.2. File-System-Level Compression

A file containing easily compressible data may have a logical length of 10 MiB while needing less space after compression. `Files.size` still expresses the **logical length of the file**, not the compressed data size in storage.

Do not take `getBlockSize` and compute rounding to measure compression efficiency: these are properties at two different layers.

### 6.3. Hard Links and Shared Data

On file systems supporting hard links, two different path names can point to the **same file**. If you traverse all paths and sum `Files.size`, you may **double-count the same logical data**. Even when content bytes are allocated in ordinary blocks, the "extra space consumed by creating a hard link" is not the entire file size.

Similarly, clone/reflink or deduplication can cause multiple files to share physical data regions. The sum of `Files.size` across paths is **not** the corresponding increase in physical bytes.

### 6.4. Preallocation, Metadata, and Management Structures

A file system may preallocate space, maintain metadata, or use extents or other allocation structures. Not all of these costs are reflected in the `Files.size` of each regular file.

Hence you must ask the exact question:

- Want the **logical content length** of a file? Use `Files.size`.
- Want the **block unit** of a FileStore? Use `getBlockSize` when supported.
- Want **total/usable space of a FileStore**? Use the corresponding getSpace APIs.
- Want **blocks actually allocated to an individual file**? Standard Java APIs **do not provide a direct portable measurement via `FileStore.getBlockSize()`**. Provider-specific attributes or OS tools may be needed, and their semantics must be understood.

## 7. Comparison Table of Commonly Confused Java APIs

| API | Returns | Scope | Since Version | Is It Bytes Allocated per File? |
| --- | --- | --- | --- | --- |
| `Files.size(path)` | `long` file bytes | Specific file | Java 7 | **No**, it is logical file size. |
| `BasicFileAttributes.size()` | `long` file bytes | File metadata | Java 7 | **No**. |
| `Files.getFileStore(path)` | `FileStore` | FileStore containing the path | Java 7 | No; it is an object for querying. |
| `FileStore.getBlockSize()` | `long` bytes/block | FileStore | **Java 10** | **No**, only bytes per block. |
| `FileStore.getTotalSpace()` | `long` bytes | Entire FileStore | Current API | **No**, it is store capacity. |
| `FileStore.getUnallocatedSpace()` | `long` bytes | Entire FileStore | Current API | **No**, it is unallocated bytes. |
| `FileStore.getUsableSpace()` | `long` bytes | FileStore, per JVM | Current API | **No**, it is bytes usable by the JVM. |
| `FileStore.getAttribute(name)` | Provider-defined `Object` | FileStore attribute | Current API | Not a portable API for per-file allocated size. |

**Memory tip:** When you see **`FileStore`**, the info may apply to a **store containing many files**; when you see **`Files.size(path)`**, you are asking for the **size of one file object at the path**. Do not swap the two scopes.

## 8. Relationship with `getTotalSpace`, `getUnallocatedSpace`, and `getUsableSpace`

To retrieve capacity parameters of a FileStore:

~~~java
import java.nio.file.FileStore;
import java.nio.file.Files;

FileStore store = Files.getFileStore(path);

long total = store.getTotalSpace();
long unallocated = store.getUnallocatedSpace();
long usable = store.getUsableSpace();
~~~

Distinctions:

- `getTotalSpace()`: overall size of the FileStore.
- `getUnallocatedSpace()`: reported unallocated space.
- `getUsableSpace()`: space currently regarded as usable by the JVM/caller, which may differ from unallocated due to quotas, permissions, or restrictions.
- `getBlockSize()`: **bytes per block**, not free block count or total capacity.
- `Files.size(path)`: logical bytes of a **specific file**, not remaining space.

The JavaDoc notes that free/usable space values are only **hints at the time of the query**, with no guarantee that the application can subsequently write those exact bytes. Other processes, quotas, file system policies, and subsequent I/O operations can change the numbers.

### 8.1. Why Isn't `total / blockSize` the Number of Writable Blocks?

If both numbers are meaningful in the same model, the quotient `total / blockSize` can help convey relative scale. However, **do not** treat it as the number of blocks a user is allowed to write:

- Part of the space may be used for metadata or reserved.
- Access permissions/quotas may restrict `usable`.
- The file system may provide special allocation features.
- `total`/`usable` are values that change with the system and over time.

Capacity-management calculations must pick the right API for the purpose, rather than combining divisions without checking semantics.

### 8.2. Two Files on the Same FileStore Can Have Different Sizes

Logical example:

~~~text
FileStore block size = 4096 B (assumed)

file-a.bin: Files.size = 1 B
file-b.bin: Files.size = 5001 B
file-c.bin: Files.size = 2_000_000 B
~~~

All three files can belong to the **same FileStore** and share the same block size value. That is completely normal; block size **does not** restrict files to sizes that are multiples of 4096 bytes.

## 9. Complete Java 17+ Program with Deterministic Results

The following program creates a **temporary file**, writes exactly 5,001 bytes, reads its logical size, queries the FileStore via the Java 10 API, and then replaces the file content with UTF-8 text to illustrate the difference between bytes and `String.length`.

**Note:** the example does not print the **actual block size value** because it depends on the OS, file system, and provider. The program verifies the contract if supported or handles the unsupported case, keeping stdout deterministic in normal environments.

Create **`BlockVsFileSizeDemo.java`**:

~~~java
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

public class BlockVsFileSizeDemo {
    static long hypotheticalWholeBlocks(long logicalBytes, long blockBytes) {
        if (logicalBytes < 0 || blockBytes <= 0) {
            throw new IllegalArgumentException("Invalid sizes");
        }

        long blocks = logicalBytes / blockBytes;
        if (logicalBytes % blockBytes != 0) {
            blocks = Math.addExact(blocks, 1);
        }
        return Math.multiplyExact(blocks, blockBytes);
    }

    public static void main(String[] args) throws IOException {
        System.out.println("1-byte example=" +
                hypotheticalWholeBlocks(1, 4096));
        System.out.println("4096-byte example=" +
                hypotheticalWholeBlocks(4096, 4096));
        System.out.println("4097-byte example=" +
                hypotheticalWholeBlocks(4097, 4096));
        System.out.println("0-byte example=" +
                hypotheticalWholeBlocks(0, 4096));

        Path file = Files.createTempFile("java-block-size-", ".bin");
        try {
            Files.write(file, new byte[5001]);
            long logical = Files.size(file);
            BasicFileAttributes attrs =
                    Files.readAttributes(file, BasicFileAttributes.class);
            System.out.println("file logical bytes=" + logical);
            System.out.println("basic attribute agrees=" +
                    (attrs.size() == logical));

            FileStore store = Files.getFileStore(file);
            try {
                long blockBytes = store.getBlockSize();
                if (blockBytes <= 0) {
                    throw new AssertionError("Nonpositive block size");
                }
            } catch (UnsupportedOperationException expected) {
                // This provider does not support getBlockSize.
            }
            System.out.println("FileStore query handled");

            Files.writeString(file, "Aé", StandardCharsets.UTF_8);
            System.out.println("UTF-8 file bytes=" + Files.size(file));
            System.out.println("String.length=" + "Aé".length());
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Compile and run with JDK 17 or later:

~~~bash
javac -encoding UTF-8 BlockVsFileSizeDemo.java
java BlockVsFileSizeDemo
~~~

**Stdout verified with JDK 24 on a test machine:**

~~~text
1-byte example=4096
4096-byte example=4096
4097-byte example=8192
0-byte example=0
file logical bytes=5001
basic attribute agrees=true
FileStore query handled
UTF-8 file bytes=3
String.length=2
~~~

### 9.1. Output Analysis

1. **`1-byte example=4096`:** under the hypothetical 4 KiB block model, one byte sits in one block.
2. **`4096-byte example=4096`:** exactly one block in the model.
3. **`4097-byte example=8192`:** crosses the single-block boundary, theoretically needing two blocks.
4. **`0-byte example=0`:** the formula counts blocks only for **logical data**, excluding metadata.
5. **`file logical bytes=5001`:** `Files.write(file, new byte[5001])` creates a file with exactly 5,001 bytes of content.
6. **`basic attribute agrees=true`:** `BasicFileAttributes.size()` agrees with `Files.size()` on the same stable regular file.
7. **`FileStore query handled`:** the program queried the Java 10 API. If the provider returns a block size, it must be positive; if unsupported, `UnsupportedOperationException` is handled. `IOException` may still be thrown out of `main` if an actual I/O query error occurs.
8. **`UTF-8 file bytes=3`:** after `Files.writeString`, the file contains UTF-8 of `"Aé"`, three bytes long.
9. **`String.length=2`:** the string has two UTF-16 code units, differing from the UTF-8 byte count.

The program uses `try/finally` to delete the temporary file and does not modify any application data files. Test numbers **do not prove** the file was physically allocated 4 KiB or 8 KiB; they only illustrate measurements at the right layers.

### 9.2. What If Another Machine Has a Different Block Size?

`FileStore.getBlockSize()` may return a value other than 4096, or the provider may not support it. This is **not a lesson error**. The number 4096 in `hypotheticalWholeBlocks` is a **hypothetical parameter passed by code** for illustration, not a value reported by an actual FileStore.

If you want to print the real value to inspect the environment, replace the query section with:

~~~java
FileStore store = Files.getFileStore(file);
try {
    System.out.println("Actual file-store block size: " +
            store.getBlockSize());
} catch (UnsupportedOperationException ex) {
    System.out.println("Block-size query not supported");
}
~~~

This snippet must be inside a method with `file` of type `Path` and `IOException` handling. **Do not write fixed stdout** for this auxiliary query snippet because it depends on the environment.

## 10. Practical Evaluation: Do Not Turn Block Size into Allocated Size

When assessing a file's storage size, distinguish:

| Practical Question | Needed Information |
| --- | --- |
| How many bytes of content is the user uploading? | `Files.size(path)` of the regular file. |
| How many bytes per block does the FileStore have? | `Files.getFileStore(path).getBlockSize()` if supported. |
| What is the FileStore's total capacity? | `getTotalSpace()`. |
| Roughly how many bytes can the JVM still use in the FileStore? | `getUsableSpace()` as a current hint. |
| How many bytes are actually allocated on disk for the file? | Use a **provider- or OS-specific** API/tool with a clear definition of allocated size; do not use `Files.size` or multiply block size. |
| How much space does a directory occupy? | Traverse contents and clearly define whether you want total **logical file bytes** or **disk usage**; `Files.size(directory)` is not a recursive sum. |

### 10.1. Platform-Specific Allocation Attributes: Optional, Non-Portable

Some file systems/OSes have separate metadata for blocks allocated to a file. In POSIX environments or specific providers, a metric similar to `st_blocks` may exist, but **this is not a portable attribute guaranteed across all systems by standard Java SE**.

Do not put an attribute string like `"unix:blocks"` into a cross-platform library and assume Windows, macOS, Linux, cloud file systems, and custom providers all return the same result. If a project strictly requires physical disk usage:

1. Identify the exact platform and file-system provider.
2. Check which attributes/APIs are genuinely supported.
3. Understand the unit of the result (some block counters have their own unit, **not necessarily** equal to `getBlockSize()`).
4. Account for hard links, sparse extents, compressed/shared data, and quota semantics.
5. Have a fallback or an **unknown** state rather than fabricating an exact value.

### 10.2. Why Can't "Disk Used" Equal Logical Size for Every File?

For display purposes like a file manager or upload UI, logical size is useful. However, when analyzing storage billing, backups, compression, dedup, shared blocks, snapshots, or sparsity, total physical bytes **do not automatically equal** total logical bytes.

A file can have a very large logical size while storing few blocks, or have metadata/allocation characteristics making its cost differ from content byte length. Two files can share data via clones/hard links. There is no single portable formula from `Files.size` and `FileStore.getBlockSize` covering all those cases.

## 11. Implementation Notes: Errors, Limits, Metadata, and Concurrency

### 11.1. `UnsupportedOperationException` Is Not `IOException`

The following snippet is **incomplete** if the provider does not support block size:

~~~java
try {
    long block = store.getBlockSize();
} catch (java.io.IOException ex) {
    // Handles only I/O errors.
}
~~~

`UnsupportedOperationException` is a **runtime exception**, not a subclass of `IOException`. Therefore, add the corresponding catch if the code might run on an unsupported provider:

~~~java
try {
    long block = store.getBlockSize();
} catch (UnsupportedOperationException ex) {
    // Query is not supported by the provider.
} catch (java.io.IOException ex) {
    // I/O error during query.
}
~~~

In this method, `store` is already a valid `FileStore`. `IOException` is a checked exception; `UnsupportedOperationException` may be thrown per the API contract. **Do not** treat unsupported as 0 bytes/block: JavaDoc requires a positive value on a successful query.

### 11.2. `Files.size` Can Fail or Change

~~~java
long before = Files.size(path);
// Another process may modify the file here.
long after = Files.size(path);
~~~

`before` and `after` are not required to be equal if the file is updated. The result of `Files.size` is the value at the time metadata was read; it **does not lock the file** or create an immutable snapshot.

Additionally, `Files.size` can throw `IOException` when the file does not exist or metadata cannot be read. Do not use a freshly measured figure as a guarantee that the file will not change in the next processing step.

If integrity is required during upload or hashing, model the data source, permissions, and dedicated verification/locking/snapshot mechanisms.

### 11.3. FileStore Can Differ by Path

Do not assume every file on a machine always resides on the same FileStore. Two different paths may reside on different partitions, volumes, mount points, or providers.

~~~java
FileStore storeA = Files.getFileStore(pathA);
FileStore storeB = Files.getFileStore(pathB);
~~~

If querying block size or capacity to decide where to store a file, query the **FileStore corresponding to the actual destination path**. Do not use the block size of the drive hosting the program to infer properties of every output file.

### 11.4. Non-Regular Files

For directories, symbolic links, special files, or virtual file systems:

- `Files.size(path)` does not necessarily mean "regular file content bytes".
- The value on non-regular file objects is **implementation-specific**.
- Symbolic links may cause the measurement's meaning to depend on how the method follows links and on `NOFOLLOW_LINKS` options of the respective method.
- To process only regular files, check file type with `Files.isRegularFile` or `BasicFileAttributes.isRegularFile`, along with your chosen symbolic-link policy.

Do not take `Files.size(directory)` and interpret it as the total of files underneath. To sum logical lengths in a directory, use a file-tree traversal algorithm with clear rules and care for hard links, symlinks, access errors, and files changing during traversal.

### 11.5. Bytes and Display Units

When `getBlockSize()` or `Files.size()` returns a `long`, the base unit is **bytes**. When displaying:

- `1 KiB = 1024 B`.
- `1 MiB = 1024 KiB`.
- `1 GiB = 1024 MiB`.
- `1 kB = 1000 B` in decimal.

Pick the right symbol. A **4096 B** block is **4 KiB**, not exactly 4 kB under the SI definition. If using MB/GB units in a UI, document the conversion convention to avoid discrepancies when users compare with OS tools.

## 12. Examples Distinguishing "Same Number, Different Meaning"

### Example A: Block Size Matches File Size

Suppose a 4096-byte file resides on a FileStore with `getBlockSize() = 4096`. The two numbers **coincidentally match**, yet still differ in semantics:

- File size is the logical content byte count of a file.
- Block size is the byte count of one FileStore block.

If the file grows to 4097 bytes, the block size **can still be 4096** while the file size changes to 4097.

### Example B: Empty File

`Files.size(emptyFile) = 0`, yet the FileStore's `getBlockSize` can still return a positive number, such as 4096. Do not infer that the FileStore has a block size of 0 just because a file is empty.

### Example C: Large File on a Small-Block FileStore

A 20 GiB logical file can reside on a FileStore with a block size of a few KiB. Knowing only the block size **does not reveal** whether the file is compressed, sparse, or how many actual extents were allocated.

### Example D: UTF-8 Text

The Java string `"Aé"` is 2 UTF-16 code units long; after writing UTF-8, the file has 3 bytes. The block size may be thousands of bytes. All three quantities sound like "size", yet answer three different questions.

### Example E: Storage Quotas

`Files.size(file) = 1 GiB` does not guarantee `store.getUsableSpace()` drops by exactly 1 GiB after adding the file: compression, sparsity, metadata, caching, data sharing, and concurrent changes can all affect it. Do not use simple subtraction to measure cost across all file systems.

## 13. Common Mistakes When Working with FileStore

| Misconception | Issue | Fix |
| --- | --- | --- |
| "`FileStore.getBlockSize()` returns file size." | Block size belongs to the FileStore. | Use `Files.size(path)` to measure logical file length. |
| "`Files.size()` gives actual disk bytes occupied." | Sparse files, compression, hard links, and metadata create differences. | Separate logical size and allocated size; use appropriate tools/providers. |
| "File size must be divisible by block size." | Logical files can be 1 or 5001 bytes long. | Do not pad files to match block size. |
| "Just `ceil(size/block) * block` gives disk usage." | That is only a theoretical model, not a measurement. | State assumptions or obtain actual allocation metadata. |
| "Block size is always 4096." | Depends on FileStore and provider. | Query `getBlockSize()` when supported; do not hardcode. |
| "`getBlockSize()` is definitely available on every provider." | May throw `UnsupportedOperationException`. | Handle unsupported and I/O errors. |
| "Unsupported `getBlockSize()` returns 0." | Successful contract requires a positive result. | Represent unknown/unsupported state explicitly. |
| "`getBlockSize()` equals sector/page/buffer size." | They belong to different layers. | Do not interchange these parameters. |
| "`FileStore.getTotalSpace()` is file size." | It is total FileStore capacity. | Distinguish scope. |
| "`getUnallocatedSpace()` definitely equals bytes I can write." | Quotas/privileges and concurrent changes apply. | Treat `getUsableSpace()` as a hint; check write errors. |
| "`Files.size(directory)` is total directory size." | Not specified as such. | Traverse regular files according to an explicit policy. |
| "`String.length()` equals `Files.size` of a UTF-8 file." | UTF-16 code units differ from UTF-8 bytes. | Use proper encoding and `Files.size`. |
| "I can sum all `Files.size` to get exact disk usage." | Hard links, compression, shared blocks apply. | Define logical vs. physical metrics and avoid double-counting. |
| "Two `Files.size` calls always return the same number." | Files can change. | Consider concurrency and snapshots/locking. |
| "Knowing block size lets you always pick the optimal buffer." | Performance depends on OS, API, cache, workload. | Benchmark on the target system; do not infer directly. |

## 14. Practice Questions with Answers

### Question 1 — Distinguishing Scope

A file has `Files.size(file) = 100`. Its containing FileStore has `getBlockSize() = 4096`. What do the two values represent?

**Answer:** `100` is the number of **logical bytes of the file**; `4096` is the number of bytes/block **of the FileStore**. Neither measures both.

### Question 2 — Hypothetical Rounding

In a simple model allocating in 4096 B blocks, how many blocks minimum does a file with `logicalSize = 4097` need by calculation?

**Answer:** 2 blocks, corresponding to 8192 bytes **under the model**. You must not claim the actual allocated space is exactly 8192 bytes.

### Question 3 — Sparse File

Must a sparse file with a 10 GiB logical size occupy 10 GiB physically?

**Answer:** No. Some logical regions may not be allocated. `Files.size` does not directly measure allocated bytes.

### Question 4 — Unsupported Provider

If `store.getBlockSize()` throws `UnsupportedOperationException`, should you use 4096 as an "exact" value?

**Answer:** No. Handle the unsupported state. Use 4096 only if it is an **explicitly documented simulation assumption**, not an actual measured value.

### Question 5 — Different-Layer APIs

Explain how `FileStore.getTotalSpace()` and `FileStore.getBlockSize()` differ.

**Answer:** `getTotalSpace` gives bytes for the **entire FileStore**; `getBlockSize` gives bytes **per block**. Neither API directly measures the size of a specific file.

### Question 6 — Java Text

A UTF-8 file contains `"Aé"`, with no BOM or extra bytes. What are `String.length()` and `Files.size`?

**Answer:** `String.length() = 2` UTF-16 code units, while `Files.size(file) = 3` bytes if the file contains solely the UTF-8 encoding of that string.

### Question 7 — Method Naming

Is the following function named properly?

~~~java
long allocatedBytes(Path file) throws IOException {
    return Files.size(file);
}
~~~

**Answer:** No. `Files.size` measures **logical file bytes**; the name `allocatedBytes` implies physical allocated space, which is misleading. Better names are `logicalFileBytes` or `fileSizeBytes`.

### Question 8 — Files in a Directory

Does `Files.size(directory)` give the sum of regular files inside it?

**Answer:** No. For objects other than regular files, the result has no portable meaning as a recursive total size. You must traverse the file tree and define handling for symlinks/hard links, access errors, and changing files.

### Question 9 — Time of Query

Another process increases a file's size right after `Files.size` returns. Does the measured value update automatically?

**Answer:** No. It is a `long` returned at an earlier moment; it does not constrain future file size.

### Question 10 — Block Size and Buffer

A FileStore reports a 4096 block size. Is every `InputStream.read(byte[100])` wrong?

**Answer:** No. Java I/O allows callers to read/write byte quantities per the API. The file system/device layer handles block organization. Not every Java buffer has to be a multiple of block size.

### Question 11 — Rounding and Overflow

Why shouldn't `(size + block - 1) / block * block` be used across all `long` values?

**Answer:** `size + block - 1` or the final multiplication can overflow `long`. Use quotient/remainder combined with `Math.addExact` and `Math.multiplyExact`, or `BigInteger` if a wider range is needed. Even when computed accurately, the result remains **theoretical**.

### Question 12 — Quotas

`getUnallocatedSpace()` is larger than the file size you plan to write. Is the write guaranteed to succeed?

**Answer:** No. Permissions, quotas, concurrent updates, I/O errors, or file system policies can still block the operation. `getUsableSpace()` is more useful for JVM privileges, yet it too is only an unguaranteed hint.

## 15. Pre-Use Storage Metrics Checklist

- [ ] I know whether I am querying **block size**, **file length**, **store capacity**, or **allocated disk usage**.
- [ ] If I need logical file bytes, I use `Files.size(path)` for regular files.
- [ ] If I need block size, I obtain `FileStore` from the right `Path` and call `getBlockSize()` (Java 10+).
- [ ] I handle `UnsupportedOperationException` and `IOException` per contract, never treating unsupported as 0.
- [ ] I do not hardcode 4096 as a truth for all FileStores.
- [ ] I do not treat block size as sector size, memory page size, or Java buffer size.
- [ ] I understand block-rounding calculations are **valid only under stated assumptions**.
- [ ] I do not use `roundUp(Files.size(), getBlockSize())` to claim real allocated bytes.
- [ ] I have considered sparsity, compression, hard links, shared extents, metadata, and quotas.
- [ ] I do not treat `Files.size(directory)` as a recursive total size.
- [ ] I distinguish UTF-8 file bytes from `String.length()`.
- [ ] I do not rely on a measurement as an immutable snapshot when files are being modified.
- [ ] I know `getTotalSpace`/`getUnallocatedSpace`/`getUsableSpace` measure the whole FileStore and are mutable metrics.
- [ ] If real allocated bytes are needed, I identify the API/provider/OS and the semantics of the measurement.
- [ ] I have tested exceptions and unsupported-provider cases in the deployment environment.

## 16. Still-Applicable Official Documentation

- [Oracle Java SE 26 — `FileStore`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/FileStore.html): `getBlockSize()` **Since 10**, positive bytes/block return value, `IOException` and `UnsupportedOperationException`, and space methods.
- [Oracle Java SE 25 — `Files.size(Path)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html#size(java.nio.file.Path)): file size in bytes and possible differences from actual usage due to compression, sparse files, and other reasons.
- [Oracle Java SE 25 — `Files.getFileStore(Path)`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html#getFileStore(java.nio.file.Path)): locating the FileStore containing the specified object.
- [Oracle Java SE 25 — `BasicFileAttributes`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/attribute/BasicFileAttributes.html): `size()`, `isRegularFile()`, and related metadata.
- [Oracle Java SE 25 — `Files.writeString`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/file/Files.html#writeString(java.nio.file.Path,java.lang.CharSequence,java.nio.charset.Charset,java.nio.file.OpenOption...)): Java 11+ example for writing encoded text to a file.
- [Oracle Java SE 25 — `StandardCharsets`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/nio/charset/StandardCharsets.html): UTF-8 and standard charsets.
- [Oracle Java SE 25 — `Math.multiplyExact`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Math.html#multiplyExact(long,long)): handling overflow when computing large byte counts.

**Conclusion:** `FileStore.getBlockSize()` (Java 10) returns the **bytes per block of a storage store**; `Files.size(path)` returns the **logical size of a file**; and physical bytes allocated to a file is a **third quantity**, which must not be inferred accurately by rounding file size to block size across all file systems. Choose your API and interpretation according to the exact question being answered.
