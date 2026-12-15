# Reading and Writing Bytes with `Files` and Choosing a Strategy by Data Size in Java

## 1. The Problem: Small and Large Data Need Two Different Strategies

Suppose an application must handle three types of files:

- A small avatar image: all bytes need to be read to send to an API or compute a hash.
- A several-gigabyte backup file: needs to be copied elsewhere without loading all content into RAM.
- A continuously updated binary log: needs bytes appended or a new file created under non-overwrite rules.

In Java, the utility class **`java.nio.file.Files`** provides concise methods for reading/writing bytes and methods to open streams for chunked processing. `Files` belongs to Java NIO.2, introduced in **Java 7**, and is still used in modern Java versions.

There are two main approaches:

1. **Reading/writing everything via `byte[]`:** `Files.readAllBytes(path)` and `Files.write(path, data, options...)`. This is generally convenient for **small, bounded data**.
2. **Reading/writing in chunks:** `Files.newInputStream(path)` and `Files.newOutputStream(path, options...)`, combined with a buffered read-then-write loop. This keeps **memory usage proportional to the buffer size**, suitable when data is large or of unknown size.

Examples of the two different operations:

```java
import java.nio.file.Files;
import java.nio.file.Path;

Path source = Path.of("input.bin");
byte[] data = Files.readAllBytes(source);
```

And:

```java
try (var input = Files.newInputStream(source)) {
    byte[] buffer = new byte[8192];
    int count;
    while ((count = input.read(buffer)) != -1) {
        processChunk(buffer, count);
    }
}
```

These are **illustrative snippets placed inside a method with `throws IOException`**. `source` must be declared in the same scope; `processChunk` is an application method you must define yourself. Complete, independently compilable examples are in Section 10.

**Decision principle:** There is no universal threshold like "every file under X MB should use `readAllBytes`" that holds for every JVM. You must consider **memory limits, concurrency level, data type, processing needs, and maximum allowed size**. A 10 MB file may be small for a single-run CLI tool, yet too large if thousands of concurrent requests hold byte arrays simultaneously.

## 2. `Path` and `Files`: Path Values vs. I/O Operations

`Path` describes a path on the file system, while `Files` contains operations that access the file system:

```java
Path file = Path.of("data", "payload.bin"); // Only creates a Path value.
byte[] content = Files.readAllBytes(file);  // Performs actual I/O.
```

`Path.of` was introduced in **Java 11**. If compiling for Java 7/8, the compatible way to create a path is `Paths.get("data", "payload.bin")`. `Files.readAllBytes`, `Files.write`, `Files.newInputStream`, and `Files.newOutputStream` have existed since Java 7.

Creating a `Path` **does not create a file**, does not check whether the file exists, and does not open a stream. When calling `Files` methods, the program may encounter `IOException` due to a missing file, denied permissions, full disk, network errors, or provider errors.

`Files` methods operate on data **at the time of the call**. A file may be modified, deleted, or replaced by another process while the program is reading/writing. Do not treat `Files.size(path)` or `Files.exists(path)` as guarantees that the state will not change afterward.

## 3. Reading an Entire Small File: `Files.readAllBytes`

Familiar signature:

```java
byte[] bytes = Files.readAllBytes(path);
```

This is an illustrative expression inside a method with a `Path` variable `path` and `IOException` declared/handled. The method attempts to read all bytes of the file into **a new `byte[]` array**, then returns that array to the program.

Example with a four-byte file:

```java
Path small = Path.of("small.bin");
byte[] data = Files.readAllBytes(small);

// If actual content is 00 01 02 FF, data.length == 4.
```

**Advantages:**

- Short, easy-to-read, and easy-to-test code.
- Suitable when an algorithm needs all data at once, such as parsing a small format, computing a checksum, or processing a bounded binary config file.
- No need to write a loop or manually close an `InputStream` in the code calling `readAllBytes`.

**Important limitations:**

- Must allocate an array large enough to hold the data, plus any intermediate buffers the implementation may need.
- Java array size is bounded by `int` element indexing and practical JVM limits; `readAllBytes` cannot be considered a safe way to read a multi-gigabyte file.
- When a file is too large, allocation can cause `OutOfMemoryError`. Merely catching `IOException` **does not protect against running out of memory**.
- In a service handling many concurrent requests, the sum of **all live arrays** is what consumes heap.
- A file that appears small when checked may grow by the time it is read if another writer is active; the actual byte count is not guaranteed fixed in advance.

The API Javadoc also guides `readAllBytes` toward cases where reading all bytes is **convenient**, not as the default tool for very large files.

### Reading Bytes vs. Reading Text

`byte[]` holds **raw bytes** and has no intrinsic charset. Do not decode images, archives, PDFs, or binary payloads as UTF-8 strings merely because Java has a `String` constructor:

```java
byte[] bytes = Files.readAllBytes(path);
String text = new String(bytes, java.nio.charset.StandardCharsets.UTF_8);
```

This illustrative snippet is appropriate **only when the content is known to be UTF-8 text**. For binary data, decoding may replace invalid UTF-8 byte sequences and fail to preserve the data. In Java 11+, if you need to process **text**, you can use `Files.readString(path, StandardCharsets.UTF_8)` under the proper charset contract. This lesson focuses on **byte** handling, so examples use `.bin` files and byte-level comparisons.

## 4. Writing All Bytes: `Files.write`

`Files.write(Path, byte[], OpenOption...)` writes the supplied bytes to the path. For small data already in RAM:

```java
byte[] header = {0x00, 0x01, 0x02, (byte) 0xff};

Path output = Path.of("output.bin");
Files.write(output, header);
```

This snippet is an example inside a method with `throws IOException`. When **no `OpenOption` is passed**, `Files.write` uses default open behavior equivalent to **`CREATE`, `TRUNCATE_EXISTING`, and `WRITE`**:

- If the file does not exist, create a new file per file system capabilities/permissions.
- If the file already exists, **truncate the old content** before writing.
- Write the array's bytes to the file.

**Do not call `Files.write(output, data)` when old content must be preserved.** If the system forbids overwriting, you must specify the appropriate open options explicitly.

### 4.1. Create New, Do Not Overwrite

```java
Files.write(output, header,
        java.nio.file.StandardOpenOption.CREATE_NEW,
        java.nio.file.StandardOpenOption.WRITE);
```

`CREATE_NEW` requests creating a new file and **fails if the target already exists**. It differs from `CREATE`, which allows an existing file and opens it according to other options. Choose `CREATE_NEW` when overwriting an old file is a business error, such as creating uniquely named artifacts.

### 4.2. Appending to the End of a File

```java
Files.write(output, new byte[] {42},
        java.nio.file.StandardOpenOption.APPEND);
```

If `output` already exists, byte `42` is appended rather than replacing the entire file. With this standalone `APPEND` form, **do not rely on a non-existent file being automatically created**. If policy allows creating it when missing:

```java
Files.write(output, new byte[] {42},
        java.nio.file.StandardOpenOption.CREATE,
        java.nio.file.StandardOpenOption.APPEND);
```

If multiple processes/threads append concurrently, do not automatically infer **atomicity of an entire record**, record ordering, or safety across all providers. Such guarantees depend on the file system, how the file is opened, and application synchronization mechanisms.

### 4.3. Open Options Determine Data-Loss Risks

| Option | Main Meaning | When to Use |
| --- | --- | --- |
| `CREATE` | Create file if it does not exist | Usable for new writes/appends when existing files are acceptable |
| `CREATE_NEW` | Create new and fail if already exists | Avoid overwriting existing files |
| `TRUNCATE_EXISTING` | Truncate existing file when opening to write | Intentionally replace all content |
| `APPEND` | Write at the end of the file | Binary logs or sequential records, with a clear contract |
| `WRITE` | Open for writing | Make output intent explicit |
| `READ` | Open for reading | Typically used with input streams |
| `SYNC` / `DSYNC` | Request synchronizing certain updates to storage device per contract | When there is a specifically designed and tested durability requirement |

Do not combine `OpenOption` values out of habit. Some combinations are invalid or have provider-dependent behavior. In particular, **`APPEND` and `TRUNCATE_EXISTING` do not express a consistent policy**; rather than passing both, explicitly choose appending or replacing.

A completed `write` call does not necessarily mean a multi-step update across multiple files has become an **atomic transaction**. When writing critical configuration files, consider creating a temporary file, syncing data, and then moving/renaming via a supported mechanism.

## 5. Reading Large Data: `Files.newInputStream` and Buffers

For large data, there is no need to load all bytes into an array. Open an `InputStream`, read in fixed-size chunks, and process each chunk:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static long countBytes(Path source) throws IOException {
    long total = 0;
    byte[] buffer = new byte[8192];

    try (InputStream in = Files.newInputStream(source)) {
        int count;
        while ((count = in.read(buffer)) != -1) {
            total += count;
        }
    }
    return total;
}
```

This is a **complete Java method to place inside a class**. Using a `long` counter lets you represent total byte counts beyond the `int` limit without keeping the data in RAM.

Key points to remember:

1. `newInputStream(source)` returns a stream to read the file; **it does not read the entire file when opened**.
2. `in.read(buffer)` reads **at most `buffer.length` bytes** and returns the number of bytes actually read.
3. You must use **`count`** to know how many valid bytes are in that read; never assume the array is always full.
4. `-1` indicates end of stream (EOF).
5. `try-with-resources` closes the stream automatically upon exiting the block, even if an exception occurs; if closing fails while a primary error is active, suppressed exceptions can preserve the close failure details.
6. Streams and read operations can throw `IOException`; the application must report the error or have an appropriate recovery policy.

### 5.1. Never Process the Entire Buffer After a Short Read

The following snippet is **wrong** for byte processing:

```java
byte[] buffer = new byte[8192];
int count = in.read(buffer);

if (count > 0) {
    process(buffer); // Wrong if process always uses all 8192 bytes.
}
```

`in` and `process` are application-supplied; this is an **intentionally buggy** example. If only 120 new bytes were read, the remaining 8072 positions may contain stale or unused values. Pass the valid byte count:

```java
if (count > 0) {
    process(buffer, 0, count);
}
```

This snippet illustrates **the contract for processing a slice of an array**. The `process(...)` API must be defined by the application. Similarly, when writing to a stream, use `out.write(buffer, 0, count)`, **not** `out.write(buffer)` when a read is partial.

### 5.2. Buffer Size Is a Performance Configuration, Not a File Size Limit

A `byte[8192]` array occupies only about 8 KiB of element storage. If a stream reads a 2 GiB file, multiple read/write iterations reuse **the same buffer**. The number of processed bytes can far exceed the buffer memory.

Sizes such as 4 KiB, 8 KiB, 16 KiB, or larger can be reasonable depending on the environment; **there is no single mandatory optimal number for every system**. Performance also depends on storage, network, provider, concurrency, and internal buffers.

`Files.newInputStream` does not promise to provide built-in buffering of an optimal size for every read pattern. If you need to reduce I/O calls when performing many tiny reads, you can wrap it in `BufferedInputStream`. In copy examples, reading larger chunks and using buffered streams are two techniques that can be combined.

## 6. Writing Large Data: `Files.newOutputStream` and Buffers

To write chunks of bytes sequentially instead of building a giant array and calling `Files.write` once, use `OutputStream`:

```java
import java.io.IOException;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeBlock(Path target, byte[] block) throws IOException {
    try (OutputStream out = Files.newOutputStream(
            target,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        out.write(block);
    }
}
```

This is an illustrative method placed in a class; `block` is passed from the caller. In a real pipeline, the method typically receives generated, downloaded, or input-stream chunks and calls `out.write(buffer, 0, count)` repeatedly.

If no options are passed to `Files.newOutputStream(path)`, the default open mode corresponds to **`CREATE`, `TRUNCATE_EXISTING`, and `WRITE`**. This carries the same overwrite risk that `Files.write` has when called without options.

**Writing does not automatically mean flushed to the physical device:** `OutputStream.close()` releases the stream and flushes buffered data per the stream's contract, whereas crash durability after power loss, synchronous writes, or multi-file updates are separate design topics. On write failure, the target file may already contain **partial data**.

### 6.1. Why Must Output Streams Be Closed?

`try-with-resources` guarantees calling `close()` upon exiting the scope, even if the `try` body executes `return` or throws an exception. This matters because output streams may hold buffers and OS resources.

```java
try (OutputStream out = Files.newOutputStream(target)) {
    out.write(data);
}
```

This is an illustrative snippet inside a method where `target` and `data` are declared. Do not close early and keep writing, do not ignore close exceptions just because the body finished writing, and do not manually call `close()` redundantly inside `try`.

### 6.2. Create New or Overwrite?

- New data **must not overwrite an existing file**: `CREATE_NEW`.
- Data is allowed to **replace** existing file contents: choose the appropriate create/truncate policy after validating permissions/path.
- Data is allowed to **append to the file**: `APPEND`, and possibly `CREATE` if creating a new file is permitted.
- Output is a critical file that must update **intact**: consider writing a temporary file and replacing via a safer workflow instead of truncating the target immediately and writing in chunks.

Do not decide based on `Files.exists` and then open the file in two steps, because the file can change between check and open (*time-of-check/time-of-use*). `CREATE_NEW` embeds the "must not exist" condition directly into the open/create call, aligning better with preventing overwrites.

## 7. Copying Bytes in Chunks with Bounded Memory

An application that wants to copy bytes from `source` to `destination` can use:

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long copyInChunks(Path source, Path destination)
        throws IOException {

    byte[] buffer = new byte[8192];
    long copied = 0;

    try (InputStream in =
                 new BufferedInputStream(Files.newInputStream(source));
         OutputStream out =
                 new BufferedOutputStream(Files.newOutputStream(
                         destination,
                         StandardOpenOption.CREATE_NEW,
                         StandardOpenOption.WRITE))) {

        int count;
        while ((count = in.read(buffer)) != -1) {
            if (count == 0) continue;
            out.write(buffer, 0, count);
            copied += count;
        }
    }
    return copied;
}
```

This is a **self-contained method** to place inside a class. `try-with-resources` closes both input and output in reverse declaration order when leaving the block. Closing the buffered output is necessary to flush remaining bytes to the underlying stream.

**Key invariants:**

- `copied` is the total number of bytes **actually read from input and written to the output stream** across successful calls, not inferred by multiplying `read` count by buffer size.
- Calling `out.write(buffer, 0, count)` ensures only the valid portion of the buffer for that read is written.
- Only one fixed-size data buffer is held (aside from stream buffers); no need to load the entire file content.
- `CREATE_NEW` prevents unintentionally overwriting an existing target file.
- If an error occurs midway, the target file **may exist and contain only partial data**. The caller must decide whether to keep it for investigation, delete the partial file, or handle the failure otherwise.
- Do not implicitly assume this code suits every special file copy scenario such as symbolic links, permissions/attributes, or directory trees; it copies **the bytes of the opened stream**, not all metadata.

### 7.1. Using `InputStream.transferTo` When You Don't Need Per-Chunk Control

Since **Java 9**, `InputStream.transferTo(OutputStream)` supports transferring all remaining contents to a target stream and returning the transferred byte count:

```java
try (InputStream in = Files.newInputStream(source);
     OutputStream out = Files.newOutputStream(
             destination,
             StandardOpenOption.CREATE_NEW,
             StandardOpenOption.WRITE)) {

    long copied = in.transferTo(out);
    System.out.println("bytes = " + copied);
}
```

This is an illustrative snippet inside a method with `Path` variables `source`/`destination` and `IOException` handling. `transferTo` **does not close** either stream; `try-with-resources` is still required to ensure resource closure.

Compared to a manual buffer loop:

- `transferTo` is concise and suitable when you only need to transfer all remaining bytes.
- A manual loop is suitable when you need to inspect chunks, update progress, hash, enforce byte limits, decrypt/process incrementally, or check timeouts/cancellation.
- `transferTo` is a Java 9+ API, **not present in original Java 7**.
- Do not infer that every `transferTo` implementation is OS-level **zero-copy** or has identical performance.

### 7.2. When You Only Want to Copy a File, There Is `Files.copy`

If you do not need to manipulate buffers manually, Java has dedicated APIs:

```java
Files.copy(source, destination);
```

By default, `Files.copy(Path, Path, ...)` will **fail if the destination file already exists**, unless an appropriate option is supplied. For example, allowing replacement of the target:

```java
Files.copy(source, destination,
        java.nio.file.StandardCopyOption.REPLACE_EXISTING);
```

These are illustrative statements inside a method with `Path` variables and `IOException` handling. `Files.copy` is a good choice to copy a file **without transforming bytes**. File attributes, symbolic links, cross-provider copying, and operation guarantees are governed by the API/options; do not assume all metadata is preserved identically.

**Pick the tool for the job:** do not rewrite a loop to copy an entire file verbatim if `Files.copy` meets the contract. Stream loops are useful when you genuinely need to transform or observe content during reading/writing.

## 8. Choosing the API by Size and Usage Pattern

| Scenario | Approach | Why |
| --- | --- | --- |
| Small, clearly bounded file needing all bytes at once | `Files.readAllBytes` | Simple syntax, data ready in `byte[]` |
| Already have a small byte array to write once | `Files.write` | Concise, can specify create/overwrite/append options |
| Large file or unknown size | `Files.newInputStream` + buffer | Avoids holding all bytes at once |
| Generating large output incrementally over time | `Files.newOutputStream` + chunk writes | Avoids accumulating full output in RAM |
| Transferring from one stream to another | Buffer loop or `InputStream.transferTo` | Data flows as a stream |
| Copying a file verbatim | `Files.copy` | Dedicated and concise API |
| Reading/writing at specific offsets of a large file | `FileChannel`/`SeekableByteChannel` when required | Supports positioning, buffers, and advanced I/O models |
| Data is **text** rather than binary | `Files.readString/writeString` (Java 11+) or charset Reader/Writer | Avoids mixing bytes with characters |
| Need to bound untrusted input size | Byte limit during streaming and rejection policy | Do not rely solely on `Files.size` |

### 8.1. Size Thresholds Are a Business Decision

Suppose an application sets an **illustrative threshold of 64 KiB**:

```java
private static final long MEMORY_LIMIT = 64 * 1024;

static String choose(Path path) throws IOException {
    return Files.size(path) <= MEMORY_LIMIT
            ? "readAllBytes" : "stream";
}
```

This is an **illustrative method in a class**, and the application must select its threshold based on real resources. The 64 KiB value here is **not a mandatory JDK recommendation**.

`Files.size(path)` itself only reports a size **observed at the time of the call**, and may be inaccurate for certain file types/file systems. The file may also change afterward. If the input is untrusted, add **a byte limit while reading**, rather than checking metadata and assuming `readAllBytes` will always allocate little memory.

### 8.2. Total Memory Matters More Than One File's Size

Suppose 200 concurrent requests run simultaneously, each holding a `byte[]` of roughly 20 MiB. The byte arrays alone consume approximately **4,000 MiB**, not counting overhead, caches, thread stacks, other objects, or pipeline copies.

If replaced with an 8 KiB buffer per request, this buffer data is only about **1,600 KiB**, though total resources still depend on stream/file descriptors, queuing elsewhere, and post-read processing.

Therefore, even a supposedly "small" file can overload the heap if the program retains too many concurrent copies. Designs should enforce upload/download caps, concurrency limits, backpressure, and rejection policies when limits are exceeded.

### 8.3. Java Array Limits

`byte[]` uses `int` indexing and cannot hold an arbitrary number of elements. Even on servers with large heaps, a **single array** still has element count limits and JVM overhead. Hence, for very large files, streaming is the safer choice for copying, checksums, sequential scanning, or block processing.

Do not treat adding more JVM RAM as the sole way to "fix" an unbounded file-reading path. Algorithm and data-transfer choices significantly determine safety.

## 9. Verifying Bytes, Integrity, and File Mutation

### 9.1. Reading Bytes Requires Binary Expectations

For bytes `00 01 02 FF`, the value `FF` can print as `-1` if you print a single Java `byte` as a signed number. That is **not a data error**. To inspect binary content, you can print hex using `HexFormat` (Java 17+):

```java
byte[] bytes = {0, 1, 2, (byte) 0xff};
String hex = java.util.HexFormat.of().formatHex(bytes);
// hex = "000102ff"
```

This illustrative snippet runs on Java 17+. `HexFormat` does not exist in Java 7; `byte[]` and the `Files` APIs have existed since Java 7.

### 9.2. `Files.mismatch` Compares Two Files Byte-by-Byte

Since **Java 12**, `Files.mismatch(Path, Path)` returns:

- `-1L` if no mismatch position is found and both files have identical byte content.
- The `long` index of the first differing byte when they differ.
- If one file is a prefix of the other, the mismatch position is **the length of the shorter file**.

```java
long mismatch = Files.mismatch(source, destination);
boolean identical = mismatch == -1L;
```

This is an illustrative snippet inside a method handling `IOException`. `Files.mismatch` may read data and remains subject to concurrent filesystem changes. It lets you **compare two files** without calling `readAllBytes` on both files in caller code.

If you already have small byte arrays in RAM, `java.util.Arrays.equals(byteA, byteB)` compares the contents of two arrays. Do not use `byteA == byteB` to compare contents because `==` compares **array references**.

### 9.3. Hashes/Checksums When Cross-System Reliability Is Needed

A digest like SHA-256 can be computed incrementally using `MessageDigest.update(byte[], offset, length)` while reading a stream, without gathering all data in RAM. This is useful when comparing across a network or verifying downloaded data against an expected hash.

However, **matching hashes are not absolute cryptographic proof that two files are byte-identical under every threat model**, and a hash alone does not authenticate **the origin** of data if an attacker can replace both content and expected hash. When origin verification is needed, pair hashes with properly designed digital signatures/authentication.

### 9.4. Do Not Assume the Bytes Written Match an Earlier File Size

A file may be appended to by another process while being copied. `Files.size` is an observation, not a data "lock". When a **consistent snapshot** is required, use temporary files, locking, storage-level snapshots, or an appropriate application synchronization protocol. A loop reading until EOF does not by itself guarantee all bytes belong to the same instant in time.

## 10. Complete Java 17+ Example: Size-Based Selection and Round-Trip Verification

The following program creates binary files in a **temporary directory** and tests two modes:

1. A small four-byte file: `Files.write` and `Files.readAllBytes`, printed in hex.
2. A large 131,072-byte file: generated block by block, selecting streaming because it exceeds the illustrative 64 KiB threshold, copied using an 8 KiB buffer.
3. Verifies both files match byte-for-byte, then appends one byte to show they are no longer identical.
4. Deletes temporary files on exit so it has no external data dependencies.

Create file **`FilesByteStrategyDemo.java`**:

```java
import java.io.BufferedInputStream;
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.HexFormat;

public final class FilesByteStrategyDemo {
    private static final long MEMORY_LIMIT = 64 * 1024;
    private static final int BUFFER_SIZE = 8 * 1024;

    private static String choose(Path path) throws IOException {
        return Files.size(path) <= MEMORY_LIMIT ? "readAllBytes" : "stream";
    }

    private static long copyInChunks(Path source, Path destination)
            throws IOException {
        long total = 0;
        byte[] buffer = new byte[BUFFER_SIZE];

        try (InputStream in =
                     new BufferedInputStream(Files.newInputStream(source));
             OutputStream out =
                     new BufferedOutputStream(
                         Files.newOutputStream(destination,
                             StandardOpenOption.CREATE_NEW,
                             StandardOpenOption.WRITE))) {
            int count;
            while ((count = in.read(buffer)) != -1) {
                if (count == 0) continue;
                out.write(buffer, 0, count);
                total += count;
            }
        }
        return total;
    }

    public static void main(String[] args) throws IOException {
        Path folder = Files.createTempDirectory("files-byte-demo-");
        Path small = folder.resolve("small.bin");
        Path large = folder.resolve("large.bin");
        Path copy = folder.resolve("large-copy.bin");

        try {
            Files.write(small, new byte[] {0, 1, 2, (byte) 0xff},
                StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
            byte[] smallContent = Files.readAllBytes(small);
            System.out.println("small hex = "
                + HexFormat.of().formatHex(smallContent));
            System.out.println("small choice = " + choose(small));

            byte[] block = new byte[4 * 1024];
            for (int i = 0; i < block.length; i++) {
                block[i] = (byte) (i % 251);
            }
            try (OutputStream out = Files.newOutputStream(
                    large, StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE)) {
                for (int i = 0; i < 32; i++) {
                    out.write(block);
                }
            }

            System.out.println("large size = " + Files.size(large));
            System.out.println("large choice = " + choose(large));
            long copied = copyInChunks(large, copy);
            System.out.println("copied bytes = " + copied);
            System.out.println("byte-for-byte equal = "
                + (Files.mismatch(large, copy) == -1L));

            Files.write(copy, new byte[] {42}, StandardOpenOption.APPEND);
            System.out.println("after append size = " + Files.size(copy));
            System.out.println("after append identical = "
                + (Files.mismatch(large, copy) == -1L));
        } finally {
            Files.deleteIfExists(copy);
            Files.deleteIfExists(large);
            Files.deleteIfExists(small);
            Files.deleteIfExists(folder);
        }
        System.out.println("cleanup = ok");
    }
}
```

Compile with **JDK 17+** to use `HexFormat`, `Path.of`, `Files.mismatch`:

```bash
javac --release 17 -Xlint:all -Werror -encoding UTF-8 FilesByteStrategyDemo.java
java FilesByteStrategyDemo
```

**Exact stdout in a typical test environment:**

```text
small hex = 000102ff
small choice = readAllBytes
large size = 131072
large choice = stream
copied bytes = 131072
byte-for-byte equal = true
after append size = 131073
after append identical = false
cleanup = ok
```

### 10.1. Small File Explanation

`small.bin` contains exactly four bytes: `00 01 02 FF`. `readAllBytes` returns a `byte[]` of length 4; `HexFormat` prints `000102ff`. `Files.size(small)` is less than `64 * 1024`, so the illustrative `choose` method returns `readAllBytes`. The program uses that choice to demonstrate strategy selection, not as a system that automatically routes every file read call.

### 10.2. Large File Explanation

The `block` array has 4,096 bytes and is written **32 times**, so the file is `4096 × 32 = 131072` bytes, exceeding the `65536` threshold. The `choose` method returns `stream`. `copyInChunks` allocates an 8,192-byte buffer and copies sequentially. Since the input file does not change during the test, `copied bytes = 131072`.

### 10.3. Byte-Exact Verification

`Files.mismatch(large, copy) == -1L` confirms the two files are byte-for-byte equal after copying. Next, `Files.write(copy, new byte[] {42}, APPEND)` adds **one byte** to the end of the existing file, making the target length 131,073 and causing `Files.mismatch(...)` to no longer return `-1L`.

Here byte `42` is the decimal value of a byte; there is no charset involved. The program never converts the payload to `String`, so binary data is preserved intact.

### 10.4. Guaranteed Scope of the Example

- Sample files and directory are created in a **temporary location**; actual paths are not printed, so output does not depend on directory names.
- `try-with-resources` closes streams; `finally` attempts to delete the files and directory on completion.
- If the environment forbids creating/reading/writing/deleting temp files or external actors interfere, the program can throw `IOException`; that is an I/O environment boundary.
- The `choose` function is merely a **heuristic based on `Files.size`**, not a reader that **automatically enforces size limits**. The next section explains how to enforce real limits when reading untrusted data.

## 11. Bounded-Size Reading for Untrusted Input

Suppose a service allows at most `MAX_BYTES` bytes per request. Checking `Files.size(path)` before reading is not enough, because the size can change or metadata may not reflect the actual number of bytes received. You must count the bytes **actually read** and reject when the limit is exceeded.

A stream-processing skeleton:

```java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;

static long consumeAtMost(Path path, long maxBytes)
        throws IOException {
    if (maxBytes < 0) {
        throw new IllegalArgumentException("maxBytes must be nonnegative");
    }
    long total = 0;
    byte[] buffer = new byte[8192];

    try (InputStream in = Files.newInputStream(path)) {
        int count;
        while ((count = in.read(buffer)) != -1) {
            if (count > maxBytes - total) {
                throw new IOException("Input exceeds limit");
            }
            total += count;
            // Process exactly count bytes at indices [0, count).
        }
    }
    return total;
}
```

This is a **method to place in a Java class**. Using `count > maxBytes - total` prevents integer overflow when evaluating `total + count` while `total` is kept within bounds. The code **does not gather all data in RAM**; per-chunk processing must be defined by the application and should not retain all blocks if the goal is bounding memory.

If policy requires reading up to a byte count and **stopping immediately upon reaching the limit without checking further bytes**, that is a different contract from "reject if the source has more bytes than the limit". The pattern above reads until EOF or until exceeding the limit is detected, fitting a policy that rejects oversized sources.

If integrity checks or network uploads are involved, the application must also enforce appropriate timeouts, transfer-rate limits, or storage quotas; a byte-count limit does not replace those policies.

### Should You Call `readAllBytes` After `Files.size <= maxBytes`?

You can when **the source is trusted and stable**, the data is small, and the API requires all bytes. However, do not treat a size check as a **hard guarantee** in systems with concurrent writers or adversarial inputs. To enforce hard bounds before large allocations, use a bounded-reading mechanism and appropriate processing structures rather than `readAllBytes` on uncontrolled sources.

## 12. Data Safety While Writing Files

### 12.1. Mid-Write Errors and Partially Written Files

Suppose output is opened via `Files.newOutputStream` and then the program throws `IOException` after a few blocks. Partial data may already reside in the target file. `try-with-resources` closes the stream, but **does not roll back** file contents like a database transaction.

If this is a critical configuration file or artifact, you can design:

1. Create a new temporary file in an appropriate directory with appropriate permissions.
2. Write the complete content to the temporary file, close it, and verify as needed.
3. Replace the target file via an appropriate move/rename operation; if atomicity is needed, consider `StandardCopyOption.ATOMIC_MOVE` and **handle the case where the provider does not support it**.
4. Clean up the temporary file on failure; define a clear recovery policy.

`Files.move` with `ATOMIC_MOVE` is not guaranteed to be supported on every file system or for every file-replacement pattern. You must test the target deployment environment and design error handling rather than concluding a single `move` line suffices for all durability requirements.

### 12.2. Do Not Overwrite Just Because a Path Looks Safe

`Path.resolve` or `normalize` manipulates path values. If part of a filename comes from a user, a symbolic link or `..` can cause file opening to touch a location outside the intended scope.

A `candidate.startsWith(root)` check after `normalize` checks only **lexical path syntax**, and does not prevent symbolic link changes or races between checking and writing. When working with untrusted files, combine root policies, permissions, link handling, safe open operations, and data-ownership boundaries.

### 12.3. Avoid Copying a File Onto Itself

When handling `source` and `destination`, do not assume two different `Path.toString()` values necessarily refer to two different files: symbolic links/hard links may resolve to the same file. Opening a truncating output onto the input file can destroy data immediately on open.

For **existing** files when file identity verification is required, `Files.isSameFile(source, destination)` can help check, though it performs I/O, can throw `IOException`, and remains subject to race conditions. For reliable copying, use dedicated APIs and appropriate file-creation, temporary-file, and verification policies rather than inferring from name strings.

## 13. Common Misconceptions

| Misconception | Problem | Correct Understanding |
| --- | --- | --- |
| `Files.readAllBytes` is a good choice for all file sizes | Easily causes OOME on large files or many concurrent requests | Use when data is known to be small and bounded |
| `Files.size` is an immutable size throughout reading | The file can change or metadata has limitations | Treat it as an observation/heuristic; enforce quotas while reading |
| `read(buffer)` always fills the array | A read may return fewer bytes than the buffer size | Use the returned `count` value |
| `out.write(buffer)` is always right after every `read` | Can write trailing garbage or stale buffer data | Use `out.write(buffer,0,count)` |
| Writing with `Files.write` without options means "create new only" | Existing files can be truncated and replaced | Use `CREATE_NEW` if existing files must be rejected |
| `APPEND` alone always creates a new file | Can fail if the file does not exist | Combine with `CREATE` if the contract allows creation |
| Streams close automatically when variables leave scope | No guarantee of timely closure on variable lifetime | Use `try-with-resources` |
| Treating `close()` as rollback on write failure | The file may already be partially written | Design temp-file write and replacement |
| Reading binary bytes via `new String` is risk-free | Charset decoding can alter data | Keep `byte[]`/streams; decode only text with a known charset |
| Assuming `Files.copy` always copies all metadata | Behavior depends on API/options/provider | Specify attribute requirements explicitly |
| Assuming `InputStream.transferTo` closes streams automatically | The API does not manage ownership that way | Use `try-with-resources` |
| Assuming `transferTo` is always zero-copy | Implementations may transfer via a buffer | Benchmark performance in the real environment |
| Using `int` for huge byte totals | Can overflow | Use `long` for byte counts |
| Checking file existence then writing safely | TOCTOU races and link/path traversal risks | Use proper open options and control actual I/O |
| Comparing only file size to conclude contents match | Equal lengths can still differ in bytes | Use `Files.mismatch`, digests, or appropriate content checks |
| Each small file should keep its own array for the entire request | Many concurrent arrays exhaust heap | Account for total memory; stream when needed |
| Passing untrusted input straight into `readAllBytes` | No limit on bytes actually received | Enforce read limits and quotas |
| Treating an 8 KiB buffer as the "optimal standard" | Throughput depends on storage/profiling | Choose size via measurement and target goals |

## 14. Exercises with Answers

### Exercise 1 — Choosing APIs for Two File Sizes

A utility must read a 2 KiB metadata blob and a 12 GiB binary log. Which APIs are appropriate?

**Answer:** The small, bounded metadata can use `Files.readAllBytes` for concise handling. The 12 GiB log is unsuitable for a single `byte[]`; use `newInputStream` with a buffer for sequential processing, or `Files.copy` if you only want to copy the whole file. Actual resource limits must still be determined per application.

### Exercise 2 — Why Is This Loop Wrong?

```java
byte[] buffer = new byte[4096];
int count = in.read(buffer);
if (count > 0) {
    out.write(buffer);
}
```

**Answer:** `count` can be less than 4096. `out.write(buffer)` writes all 4096 bytes, including elements outside the valid read. You must call `out.write(buffer,0,count)` and continue reading in a loop until `-1`.

### Exercise 3 — A Custom Threshold Is Not a Universal Standard

A program decides to use `readAllBytes` if the file size is under 64 KiB. Does Java mandate a 64 KiB threshold?

**Answer:** No. That is only an **illustrative application threshold**. The real decision depends on heap, concurrency, algorithm, and metadata reliability.

### Exercise 4 — Writing to an Existing File

If you call `Files.write(path, data)` without options on an existing file, what can happen?

**Answer:** With default open behavior equivalent to `CREATE`, `TRUNCATE_EXISTING`, `WRITE`, the old content may be deleted and replaced by the new bytes. To avoid overwriting, use `CREATE_NEW` with an appropriate error policy.

### Exercise 5 — Appending One Byte

File `data.bin` has size 100 bytes. Call `Files.write(data, new byte[]{42}, APPEND)` on it with no other writers. What is the expected size?

**Answer:** 101 bytes. This writes **one byte** at the end of the file; if the file did not exist and only `APPEND` was passed, do not assume it will be created. Add `CREATE` when the contract permits.

### Exercise 6 — Copy Options

If you only need to copy a file verbatim, without hashing, progress tracking, or byte-by-byte transformation, do you have to write a stream loop?

**Answer:** No. `Files.copy(source,destination)` is the dedicated API. If replacing the target is desired, specify `REPLACE_EXISTING` and metadata requirements; if chunk-level control is required, use streams/`transferTo` according to supported versions.

### Exercise 7 — Comparing File Contents

Two files are both 10,000 bytes long. Can we conclude they are equal?

**Answer:** No. They can differ at any byte. On Java 12+, `Files.mismatch(a,b)` can find the first differing position; a result of `-1L` indicates no difference at the time of inspection.

### Exercise 8 — Counting Very Large Byte Totals

A copy loop runs on multi-gigabyte files. Why is `long copied` better than `int copied`?

**Answer:** `int` can overflow when the total exceeds the 32-bit integer range; `long` represents much larger byte totals. However, it does not by itself protect copy code from I/O errors or storage capacity limits.

### Exercise 9 — Controlling Untrusted Files

A client supplies a path claiming the file is only 100 KiB; the server checks `Files.size(path)` before `readAllBytes`. What is missing?

**Answer:** Source/path and permission validation, file stability between steps, actual read quotas, concurrency limits, handling oversized files, and symbolic link/path traversal risks. If data is untrusted, use bounded streaming reads instead of trusting a single metadata check.

### Exercise 10 — Understanding Test Output

In `FilesByteStrategyDemo`, why is `after append identical = false` printed after the program had printed `byte-for-byte equal = true`?

**Answer:** Initially `copyInChunks` produced a target with the same 131,072 bytes; then `Files.write(copy,new byte[]{42},APPEND)` added one byte to the end of the existing file, making the target length 131,073. The two files no longer share identical content, so `Files.mismatch` no longer returns `-1L`.

## 15. Checklist for Modern Java Programs

- [ ] Identify whether data is **binary or text**; decode text only when the charset is known.
- [ ] Choose `readAllBytes` when total data is small, bounded, and genuinely needed in RAM.
- [ ] Choose streams/buffers or `Files.copy` for large files, changing files, and sequential copies.
- [ ] Do not use a single `Files.size` check as a hard quota guarantee; bound actual bytes read.
- [ ] Use `out.write(buffer,0,count)` according to the byte count returned by `read`.
- [ ] Use `long` for total bytes read/written.
- [ ] Apply `try-with-resources` to opened `InputStream`/`OutputStream` instances.
- [ ] Choose `CREATE_NEW`/`APPEND`/`TRUNCATE_EXISTING` according to data-overwrite rules.
- [ ] Handle `IOException`, missing files, denied permissions, mutating files, and mid-write failures.
- [ ] Have a policy for deleting or retaining partially written target files upon failure.
- [ ] If critical file contents must be preserved, consider temporary files and replacement operations per file system capability.
- [ ] For large data and concurrency, measure **total heap**, buffers, file descriptors, and throughput.
- [ ] When verifying files, compare bytes or appropriate hashes rather than relying solely on size.
- [ ] Note APIs by version: `Files.readAllBytes/write/newInputStream/newOutputStream/copy` (Java 7), `InputStream.transferTo` (Java 9), `Files.mismatch` (Java 12), `HexFormat` (Java 17).
- [ ] Test empty files, small files, files above threshold, short reads, invalid paths, permission errors, append, no-overwrite, and cleanup.

## 16. Summary

With `java.nio.file.Files`, **reading/writing an entire `byte[]`** is a simple solution when size is known and memory permits. **Streaming read/write in chunks** is better suited when files are large, sizes vary, or data must be processed sequentially. `Files.copy` and `InputStream.transferTo` reduce boilerplate for byte transfers, while still requiring resource management and an understanding of overwrite policies.

There is no universal size threshold applicable to every application: `Files.size` is a metadata observation, not a guarantee against mutation or out-of-memory failures. Choose a handling approach based on **byte limits, total memory, concurrency, file-open policies, integrity requirements, and untrusted-input risks**. These principles rest on NIO.2 from Java 7 and Java 9/12/17 utilities, all of which remain relevant in modern Java.
