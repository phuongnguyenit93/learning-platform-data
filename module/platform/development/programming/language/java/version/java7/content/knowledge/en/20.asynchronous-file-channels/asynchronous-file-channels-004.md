# Positional Reading and Writing Instead of a Shared Cursor — AsynchronousFileChannel in Java

## 1. Problem to Solve

A file can hold independent blocks of data:

~~~text
Byte offsets:
0       4       8      12
|-------|-------|-------|
ABCD    EFGH    IJKL
~~~

If multiple tasks continuously change the **current read/write position** of the same channel, coordinating them so they do not read the wrong region can get complicated. Java provides `java.nio.channels.AsynchronousFileChannel` with an important characteristic:

**AsynchronousFileChannel has no shared current file position cursor.** Each read/write operation must explicitly specify the **byte position in the file**.

~~~java
Future<Integer> a = channel.read(bufferA, 0L);
Future<Integer> b = channel.read(bufferB, 8L);
Future<Integer> c = channel.write(bufferC, 4L);
~~~

This is an illustrative snippet inside a method: `channel` has been opened with proper permissions, and each buffer belongs to a single operation. The three numbers `0L`, `8L`, and `4L` are **byte offsets from the start of the file**, not buffer positions and independent of prior reads/writes.

Each call returns a `Future<Integer>`; I/O may **not yet be complete** when the call returns. Choosing `get()` to wait or using `CompletionHandler` is a separate design decision.

### Key concepts to master

1. Clearly understand file offset, shared cursor, ByteBuffer position, and file size.
2. Distinguish `FileChannel`'s sequential reading from `AsynchronousFileChannel`'s **positional** reading.
3. Read/write via `read(ByteBuffer,long)` and `write(ByteBuffer,long)` with `Future<Integer>`.
4. Receive completion via `CompletionHandler<Integer,A>` and attachments.
5. Handle partial reads/writes, EOF, 0 results, exceptions, and timeouts.
6. Never share one ByteBuffer across multiple pending I/O operations.
7. Understand **byte-based** reads/writes, especially with UTF-8 data.
8. Initiate multiple operations with **non-overlapping offsets**, without relying on completion order.
9. Distinguish `size`, `truncate`, `force`, writing past EOF, executors, and channel lifecycle.
10. Design offset allocators, record writing, error/synchronization handling, and security.

**Version context:** `AsynchronousFileChannel` dates from **Java 7** and remains a current API. Complete programs in this lesson use **Java 17+**, adding `Files.writeString/readString` (Java 11+) for fixtures. API facts are checked against Java SE 26 Javadoc; no legacy techniques are relied upon.

**Verification:** The 11 programs below were compiled with `javac -encoding UTF-8 --release 17` and run successfully on JDK 17. Output is printed **after awaiting operation completion** so it does not depend on thread scheduling; timing/performance still depends on filesystem/provider.

## 2. Byte Position in a File Is Not Position in a ByteBuffer

Given the file `ABCDEFGHIJ`:

~~~text
File offset    0 1 2 3 4 5 6 7 8 9
File contents  A B C D E F G H I J
                         ^
                    offset = 4
~~~

`channel.read(dst,4L)` requests reading from byte `E`. The maximum byte count depends on `dst.remaining()` at initiation time.

Meanwhile, `ByteBuffer` has three distinct properties:

- `capacity`: the capacity of the buffer.
- `position`: the current index **inside the buffer**.
- `limit`: the accessible boundary; `remaining = limit - position`.

Example:

~~~text
Buffer capacity=5, position=0, limit=5
read from file -> receives 3 bytes "ABC"
Buffer position=3, limit=5
flip() -> position=0, limit=3
Read "ABC" from buffer; clear() prepares buffer for next I/O turn
~~~

**`flip()` and `clear()` only change ByteBuffer state**, not the file position. `clear()` also does not physically erase old data in memory.

### 2.1. Offsets are measured in bytes, not characters

UTF-8 uses a variable number of bytes per character. `"Café"` has **4 characters** but encodes to **5 bytes**. To write an exact block in a binary file, compute length from `"Café".getBytes(StandardCharsets.UTF_8).length`, not `String.length()`.

A text file containing multi-byte Unicode characters does not allow deriving a byte offset from a character index alone. To read a mid-file text segment, you need encoding/layout rules rather than slicing mid-character bytes.

## 3. APIs and Important Contracts

| API | Return | Meaning |
| --- | --- | --- |
| `read(ByteBuffer dst,long position)` | `Future<Integer>` | Reads up to `dst.remaining()` bytes from the specified offset |
| `write(ByteBuffer src,long position)` | `Future<Integer>` | Writes remaining bytes of `src` at offset |
| `read(dst,pos,attachment,handler)` | `void` | Invokes `completed/failed` upon completion |
| `write(src,pos,attachment,handler)` | `void` | Invokes `completed/failed` upon completion |
| `size()` | `long` | Gets current file size |
| `truncate(long)` | channel | Shrinks file if specified size is smaller than current size |
| `force(boolean)` | `void` | Pushes completed changes to storage per semantics |
| `lock(...)` / `tryLock(...)` | `FileLock` or Future/handler | Locks file/file region per provider |

**Note:** `size()`, `truncate()`, and `force()` are synchronous methods, despite belonging to a class named Asynchronous.

### 3.1. Opening the channel with the right permissions

~~~java
try (AsynchronousFileChannel channel =
         AsynchronousFileChannel.open(
             path,
             StandardOpenOption.READ,
             StandardOpenOption.WRITE)) {
    // Positional I/O.
}
~~~

This is an in-method snippet with `path` of type `Path`, handling/declaring exceptions.

Common current options:

- `READ`: permits reading.
- `WRITE`: permits writing.
- `CREATE`: creates file if absent when opening for write.
- `CREATE_NEW`: creates new file and rejects if the filename already exists.
- `TRUNCATE_EXISTING`: shrinks existing file to 0 bytes when opening for write — easy data loss if misused.
- `SYNC` and `DSYNC`: data/metadata synchronization policies.
- `SPARSE`: hint when creating a sparse file.
- `DELETE_ON_CLOSE`: best-effort request to delete file on close per provider.

If you open the channel `READ`-only and call write, you can get `NonWritableChannelException`. Negative offsets throw `IllegalArgumentException`.

**Do not infer an `APPEND` mode with a shared cursor for `AsynchronousFileChannel`.** Standard options listed in the `open` Javadoc do not describe `APPEND` as an automatic append mode. Reading `size()` and writing at the end from multiple threads **is not automatically safe**, as multiple writers can read the same size.

### 3.2. Comparison with FileChannel

`FileChannel.read(ByteBuffer)` uses the **current channel position** and updates it. Yet `FileChannel.read(ByteBuffer,long)` also supports **positional I/O** without changing the current position.

`AsynchronousFileChannel` differs in that it **has no current channel position at all**: every read/write carries an offset, and completion arrives via Future or CompletionHandler. Do not falsely state that only asynchronous channels have positional reads.

Sources: [AsynchronousFileChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html), [FileChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/FileChannel.html).

## 4. Example 1 — Reading Two File Regions at Two Offsets

Create `OffsetReadDemo.java`:

~~~java
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.concurrent.*;
import static java.nio.file.StandardOpenOption.*;

public class OffsetReadDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("offset-read-", ".txt");
        try {
            Files.writeString(
                    file, "ABCDEFGHIJKL", StandardCharsets.US_ASCII);

            try (AsynchronousFileChannel ch =
                    AsynchronousFileChannel.open(file, READ)) {
                ByteBuffer buf = ByteBuffer.allocate(4);

                int first = ch.read(buf, 8L)
                        .get(5, TimeUnit.SECONDS);
                buf.flip();
                String at8 =
                        StandardCharsets.US_ASCII.decode(buf).toString();

                buf.clear();
                int second = ch.read(buf, 2L)
                        .get(5, TimeUnit.SECONDS);
                buf.flip();
                String at2 =
                        StandardCharsets.US_ASCII.decode(buf).toString();

                System.out.println("bytesAt8=" + first);
                System.out.println("textAt8=" + at8);
                System.out.println("bytesAt2=" + second);
                System.out.println("textAt2=" + at2);
                System.out.println("size=" + ch.size());
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

Run:

~~~bash
javac -encoding UTF-8 --release 17 OffsetReadDemo.java
java OffsetReadDemo
~~~

Stdout:

~~~text
bytesAt8=4
textAt8=IJKL
bytesAt2=4
textAt2=CDEF
size=12
~~~

**Analysis:**

1. File has 12 ASCII bytes.
2. `read(buf,8L)` reads four bytes `IJKL`; `Future.get(5,SECONDS)` awaits the result.
3. `flip()` switches the buffer to read the newly received bytes.
4. `clear()` prepares the buffer for the second I/O **after the previous Future completed**.
5. `read(buf,2L)` reads `CDEF` without needing to "seek the channel".
6. `size()` returns 12 since no file-modifying operation occurred.

**Do not confuse:** I/O is initiated asynchronously, yet the thread calling `get()` may still have to **wait**. To do other work while I/O runs, do not call `get` immediately or use a completion handler / suitable coordination.

## 5. Example 2 — Overwriting a Chosen Region Precisely

Initial file:

~~~text
HELLO_____
0123456789   <- byte offsets
     ^
   offset 5
~~~

We write `WORLD` starting at offset 5, without altering any shared cursor.

Create `PatchAtPositionDemo.java`:

~~~java
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.concurrent.*;
import static java.nio.file.StandardOpenOption.*;

public class PatchAtPositionDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("pos-write-", ".txt");
        try {
            Files.writeString(
                    file, "HELLO_____", StandardCharsets.US_ASCII);

            try (AsynchronousFileChannel ch =
                    AsynchronousFileChannel.open(file, READ, WRITE)) {
                ByteBuffer block = ByteBuffer.wrap(
                        "WORLD".getBytes(StandardCharsets.US_ASCII));

                int n = ch.write(block, 5L)
                        .get(5, TimeUnit.SECONDS);

                System.out.println("written=" + n);
                System.out.println("size=" + ch.size());
                System.out.println("afterPatch=" +
                        Files.readString(
                                file, StandardCharsets.US_ASCII));
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 PatchAtPositionDemo.java
java PatchAtPositionDemo
~~~

Stdout:

~~~text
written=5
size=10
afterPatch=HELLOWORLD
~~~

The result matches because the 5-byte payload overwrote existing region 5..9. The file does not change size. However, **you must not infer that every write always writes all remaining bytes in a ByteBuffer**; `n` is the actual bytes written, and production code must loop while `block.hasRemaining()`.

## 6. Using One ByteBuffer for Multiple Pending I/O Operations Is Wrong

When `read/write` is called, the ByteBuffer belongs to that operation until completion. Javadoc states that ByteBuffers **are not safe for use by multiple concurrent I/O operations**.

Avoid:

~~~java
ByteBuffer shared = ByteBuffer.allocate(4096);
Future<Integer> a = ch.read(shared, 0L);
Future<Integer> b = ch.read(shared, 4096L);
~~~

This snippet **illustrates incorrect ownership**: both operations can concurrently mutate state/data of the same buffer.

Prefer:

~~~java
ByteBuffer first = ByteBuffer.allocate(4096);
ByteBuffer second = ByteBuffer.allocate(4096);
Future<Integer> a = ch.read(first, 0L);
Future<Integer> b = ch.read(second, 4096L);
~~~

This is an illustrative snippet. Only `flip()`/process/reuse `first` after `a` completes, and `second` after `b` completes.

**Watch out for the backing array as well:** With `ByteBuffer.wrap(bytes)`, directly mutating the `bytes` array while a write is pending can also alter the data written. Do not think avoiding `buffer.position()` makes everything safe.

### 6.1. No shared file cursor does not mean no races

Suppose two write operations occur:

~~~text
A: offset 4, length 4 -> bytes 4,5,6,7
B: offset 6, length 4 -> bytes 6,7,8,9
                         ^ ^
                  overlapping write region
~~~

**There is no guarantee** B writes after A simply because B was submitted after A. Javadoc does not specify the execution order of outstanding I/O or the invocation order of completion handlers. For overlapping regions, you must serialize or design a conflict-resolution policy; with disjoint regions, tasks can be cleanly separated.

## 7. Example 3 — Three Writes on Disjoint Regions

Create `IndependentBuffersDemo.java`:

~~~java
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import static java.nio.file.StandardOpenOption.*;

public class IndependentBuffersDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("slots-", ".txt");
        try {
            Files.writeString(
                    file, "............", StandardCharsets.US_ASCII);

            try (AsynchronousFileChannel ch =
                    AsynchronousFileChannel.open(file, READ, WRITE)) {
                ByteBuffer a = ByteBuffer.wrap(
                        "ABCD".getBytes(StandardCharsets.US_ASCII));
                ByteBuffer b = ByteBuffer.wrap(
                        "EFGH".getBytes(StandardCharsets.US_ASCII));
                ByteBuffer c = ByteBuffer.wrap(
                        "IJKL".getBytes(StandardCharsets.US_ASCII));

                Future<Integer> fa = ch.write(a, 0L);
                Future<Integer> fb = ch.write(b, 4L);
                Future<Integer> fc = ch.write(c, 8L);

                int total =
                        fa.get(5, TimeUnit.SECONDS)
                        + fb.get(5, TimeUnit.SECONDS)
                        + fc.get(5, TimeUnit.SECONDS);

                System.out.println("writesSubmitted=3");
                System.out.println("writtenBytes=" + total);
                System.out.println("result=" +
                        Files.readString(
                                file, StandardCharsets.US_ASCII));
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 IndependentBuffersDemo.java
java IndependentBuffersDemo
~~~

Verified stdout:

~~~text
writesSubmitted=3
writtenBytes=12
result=ABCDEFGHIJKL
~~~

Three Futures are created **before** waiting. Each has its own buffer and non-overlapping file region. The program reads content back only after all three Futures signal completion; **it does not rely on completion order**. In production, you must still check whether each write transferred all bytes or needs continuation from the offset after bytes written.

### 7.1. Offset allocation for multiple workers

A fixed-record storage system can use a layout:

~~~text
Header: 4096 bytes
Record 0: offset 4096
Record 1: offset 8192
Record 2: offset 12288
...
Offset(record n) = headerSize + n * recordSize
~~~

For large data sizes, compute in `long` and guard against overflow:

~~~java
long offset = Math.addExact(
        headerSize,
        Math.multiplyExact(recordIndex, recordSize));
~~~

This is an illustrative snippet inside a method where `long` variables are already declared. Do not cast offsets to `int` or add without checking overflow risks.

For variable-length records, a synchronized allocator like `AtomicLong.getAndAdd(length)` can allocate **non-overlapping** regions within one JVM, though you still need appropriate file headers, publishing, failure recovery, multi-process coordination, and bounds validation.

## 8. How Do Future and CompletionHandler Receive Results?

There are two approaches:

**Future:**

~~~java
Future<Integer> future = ch.read(buffer, offset);
int transferred = future.get(5, TimeUnit.SECONDS);
~~~

**CompletionHandler:**

~~~java
ch.read(
        buffer,
        offset,
        attachment,
        new CompletionHandler<Integer, String>() {
            @Override
            public void completed(Integer n, String value) {
                // Successfully read n bytes.
            }

            @Override
            public void failed(Throwable error, String value) {
                // Handle error.
            }
        });
~~~

These snippets are **not standalone**; variables are assumed declared and imports `java.nio.channels.*`/`java.util.concurrent.*` are needed. In the callback, `attachment` carries request metadata such as record ID or offset.

| Criterion | Future | CompletionHandler |
| --- | --- | --- |
| How result is obtained | `future.get()` | `completed(Integer,A)` |
| How error is obtained | `ExecutionException.getCause()` | `failed(Throwable,A)` |
| Blocks caller thread? | `get()` may block | Initiation need not wait; callback runs later |
| Timeout | `get(timeout,unit)` | Must build custom timeout/cancellation policy |
| Per-request metadata | Stored in another structure | `attachment` |
| Buffer ownership | Hold until completion | Hold until `completed`/`failed` |

**`Future.get` timeout does not cancel I/O.** If `get` throws `TimeoutException`, the task may still be pending; do not reuse the buffer immediately just because waiting timed out.

## 9. Example 4 — CompletionHandler Writing at Offset 3

Create `HandlerWriteDemo.java`:

~~~java
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.concurrent.*;
import static java.nio.file.StandardOpenOption.*;

public class HandlerWriteDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("handler-write-", ".txt");
        try {
            Files.writeString(
                    file, "123-----", StandardCharsets.US_ASCII);

            CompletableFuture<String> done =
                    new CompletableFuture<>();

            try (AsynchronousFileChannel ch =
                    AsynchronousFileChannel.open(file, READ, WRITE)) {
                ByteBuffer src = ByteBuffer.wrap(
                        "XYZ".getBytes(StandardCharsets.US_ASCII));

                ch.write(
                        src,
                        3L,
                        "block1",
                        new CompletionHandler<Integer, String>() {
                    @Override
                    public void completed(
                            Integer n, String attachment) {
                        done.complete(attachment + ":" + n);
                    }

                    @Override
                    public void failed(
                            Throwable error, String attachment) {
                        done.completeExceptionally(error);
                    }
                });

                System.out.println("completion=" +
                        done.get(5, TimeUnit.SECONDS));
                System.out.println("text=" +
                        Files.readString(
                                file, StandardCharsets.US_ASCII));
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 HandlerWriteDemo.java
java HandlerWriteDemo
~~~

Stdout:

~~~text
completion=block1:3
text=123XYZ--
~~~

`write(src,3L,"block1",handler)` writes `XYZ` into bytes 3..5. The handler receives attachment `block1` and bytes written. `CompletableFuture` in the demo bridges back to the `main` thread to verify output, so `main` still waits on `done.get()`. In a real service, the callback can update state or dispatch the next event without blocking the original caller thread.

**Always implement the `failed` branch.** Omitting `failed` leaves the application blind when I/O fails. Callbacks run on the thread pool associated with the channel; do not assume they always run on the `write`-calling thread or in submission order.

## 10. Partial Read, Partial Write, and EOF

A read call does not promise to fill the entire ByteBuffer. If 8 bytes are requested at offset 100 and only 3 bytes are read, the next read must target offset **103**, not re-read from offset 100. Similarly, after writing 3 bytes, the next write offset must advance by 3.

General workflow:

~~~text
long start = initial offset
int transferredTotal = 0

while buffer.hasRemaining():
    n = read/write(buffer, start + transferredTotal).get()
    if read n == -1: EOF, stop
    if n == 0: no progress, retry/backoff or report error
    if n > 0: transferredTotal += n
~~~

This is an algorithm description, not standalone Java code.

- `read` returns `-1` when the read position is **greater than or equal to file size** at the time the read is attempted, provided the buffer needs data.
- A `read` may return a positive byte count less than `remaining`.
- A `write` may write fewer bytes than remaining.
- If the buffer still has space but `0` is returned repeatedly, do not busy-spin forever; enforce a retry/backoff limit or report an error.
- When the file is modified concurrently, do not treat multiple reads as a transactional snapshot.
- For fixed-length records, EOF before reading enough bytes may signal a truncated/corrupt file; handling depends on format.

## 11. Example 5 — readFully and EOF

Create `ReadFullyDemo.java`:

~~~java
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.concurrent.*;
import static java.nio.file.StandardOpenOption.*;

public class ReadFullyDemo {
    static int readFully(
            AsynchronousFileChannel ch,
            ByteBuffer buf,
            long start) throws Exception {
        int total = 0;

        while (buf.hasRemaining()) {
            int n = ch.read(buf, start + total)
                    .get(5, TimeUnit.SECONDS);

            if (n < 0) {
                break;
            }
            if (n == 0) {
                throw new IllegalStateException("No read progress");
            }
            total += n;
        }
        return total;
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("read-fully-", ".txt");
        try {
            Files.writeString(
                    file, "0123456789", StandardCharsets.US_ASCII);

            try (AsynchronousFileChannel ch =
                    AsynchronousFileChannel.open(file, READ)) {
                ByteBuffer buf = ByteBuffer.allocate(5);
                int total = readFully(ch, buf, 3L);
                buf.flip();

                System.out.println("read=" + total);
                System.out.println("text=" +
                        StandardCharsets.US_ASCII.decode(buf));
                System.out.println("eof=" +
                        ch.read(ByteBuffer.allocate(2), 100L)
                                .get(5, TimeUnit.SECONDS));
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 ReadFullyDemo.java
java ReadFullyDemo
~~~

Stdout:

~~~text
read=5
text=34567
eof=-1
~~~

Reading from offset 3 returns five bytes `34567`. Reading from offset 100 of a 10-byte file returns `-1`. The loop uses `start+total` to avoid duplicate reads, handling `0` with an intentional exception to prevent infinite loops. In production, establish clear retry/timeout/partial-record rules.

## 12. Example 6 — writeFully with a UTF-8 Payload

Create `WriteFullyUtf8Demo.java`:

~~~java
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.concurrent.*;
import static java.nio.file.StandardOpenOption.*;

public class WriteFullyUtf8Demo {
    static int writeFully(
            AsynchronousFileChannel ch,
            ByteBuffer data,
            long start) throws Exception {
        int total = 0;

        while (data.hasRemaining()) {
            int n = ch.write(data, start + total)
                    .get(5, TimeUnit.SECONDS);
            if (n <= 0) {
                throw new IllegalStateException("No write progress");
            }
            total += n;
        }
        return total;
    }

    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("write-utf8-", ".txt");
        try {
            Files.writeString(
                    file, "__.....__", StandardCharsets.UTF_8);

            try (AsynchronousFileChannel ch =
                    AsynchronousFileChannel.open(file, READ, WRITE)) {
                ByteBuffer data = ByteBuffer.wrap(
                        "Café".getBytes(StandardCharsets.UTF_8));

                int n = writeFully(ch, data, 2L);
                System.out.println("bytesWritten=" + n);
                System.out.println("bytesTotal=" + ch.size());
            }

            System.out.println("text=" +
                    Files.readString(file, StandardCharsets.UTF_8));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 WriteFullyUtf8Demo.java
java WriteFullyUtf8Demo
~~~

Stdout:

~~~text
bytesWritten=5
bytesTotal=9
text=__Café__
~~~

The initial file has 9 bytes `__.....__`; the payload `Café` has 5 UTF-8 bytes and is written starting at offset 2. `writeFully` advances `total` by actual bytes written. **Do not calculate offsets using Java character counts**. Picking an offset in the middle of an encoded code point can corrupt UTF-8 data.

## 13. Example 7 — Negative Offsets and Read/Write Permissions

Create `InvalidPositionDemo.java`:

~~~java
import java.nio.*;
import java.nio.channels.*;
import java.nio.file.*;
import static java.nio.file.StandardOpenOption.*;

public class InvalidPositionDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("invalid-pos-", ".bin");
        try {
            Files.write(file, new byte[]{10, 20, 30});

            try (AsynchronousFileChannel ch =
                    AsynchronousFileChannel.open(file, READ)) {
                boolean negativeRejected = false;
                boolean writeRejected = false;

                try {
                    ch.read(ByteBuffer.allocate(1), -1L);
                } catch (IllegalArgumentException ex) {
                    negativeRejected = true;
                }

                try {
                    ch.write(
                            ByteBuffer.wrap(new byte[]{1}), 0L);
                } catch (NonWritableChannelException ex) {
                    writeRejected = true;
                }

                System.out.println("negativeRejected=" +
                        negativeRejected);
                System.out.println("writeOnReadOnlyRejected=" +
                        writeRejected);
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 InvalidPositionDemo.java
java InvalidPositionDemo
~~~

Stdout:

~~~text
negativeRejected=true
writeOnReadOnlyRejected=true
~~~

`read(...,-1L)` violates the non-negative offset requirement; `write` on a `READ`-only channel is rejected. These are **initiation-time** errors in the test environment. I/O errors occurring *after submission* usually must be observed via `future.get()` or `handler.failed`; not all errors throw immediately at method invocation.

## 14. Example 8 — FileChannel Has a Current Position, Async Channel Does Not

Create `CompareFileChannelDemo.java`:

~~~java
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.concurrent.*;
import static java.nio.file.StandardOpenOption.*;

public class CompareFileChannelDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("compare-", ".txt");
        try {
            Files.writeString(
                    file, "ABCDEFGHIJ", StandardCharsets.US_ASCII);

            try (FileChannel sync = FileChannel.open(file, READ)) {
                ByteBuffer first = ByteBuffer.allocate(3);
                sync.read(first);
                System.out.println("afterRelativeReadPosition=" +
                        sync.position());

                ByteBuffer positional = ByteBuffer.allocate(3);
                sync.read(positional, 5L);
                positional.flip();
                System.out.println("fileChannelAt5=" +
                        StandardCharsets.US_ASCII.decode(positional));
                System.out.println("afterPositionalReadPosition=" +
                        sync.position());
            }

            try (AsynchronousFileChannel async =
                    AsynchronousFileChannel.open(file, READ)) {
                ByteBuffer at7 = ByteBuffer.allocate(3);
                ByteBuffer at0 = ByteBuffer.allocate(3);

                Future<Integer> f7 = async.read(at7, 7L);
                Future<Integer> f0 = async.read(at0, 0L);
                f7.get(5, TimeUnit.SECONDS);
                f0.get(5, TimeUnit.SECONDS);

                at7.flip();
                at0.flip();

                System.out.println("asyncAt7=" +
                        StandardCharsets.US_ASCII.decode(at7));
                System.out.println("asyncAt0=" +
                        StandardCharsets.US_ASCII.decode(at0));
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 CompareFileChannelDemo.java
java CompareFileChannelDemo
~~~

Stdout:

~~~text
afterRelativeReadPosition=3
fileChannelAt5=FGH
afterPositionalReadPosition=3
asyncAt7=HIJ
asyncAt0=ABC
~~~

**Remember:**

- `FileChannel.read(buffer)` starts from the current position, then advances position to 3.
- `FileChannel.read(buffer,5L)` is a positional read and does not alter position 3.
- `AsynchronousFileChannel.read(buffer,7L)` and `read(buffer,0L)` have independent offsets; no shared cursor exists to mutate.
- FileChannel also has positional overloads; the real differences are completion reporting and the async channel's lack of a current position.

## 15. Writing Beyond End-of-File and Gap Bytes

Per Javadoc, when a write starts at an offset **greater than file size** at operation time, the file grows to accommodate the written bytes. However, **the values of bytes between the previous EOF and the newly written region are unspecified** by the API contract.

~~~text
Initial file: size=0
write "OK" at offset 4
Byte index:   0 1 2 3 4 5
Contents:     ? ? ? ? O K
New file: size=6

The ? symbols have no API-guaranteed values.
~~~

Do not assume the first four bytes are always zero even though a particular filesystem may behave that way. If a format requires deterministic gap regions, the application must write those values explicitly or use a clear sparse-region protocol.

## 16. Example 9 — File Growth from Writing at a Distant Offset

Create `GapGrowthDemo.java`:

~~~java
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.concurrent.*;
import static java.nio.file.StandardOpenOption.*;

public class GapGrowthDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("gap-", ".txt");
        try {
            try (AsynchronousFileChannel ch =
                    AsynchronousFileChannel.open(file, READ, WRITE)) {
                System.out.println("initialSize=" + ch.size());

                int n = ch.write(
                        ByteBuffer.wrap(
                                "OK".getBytes(StandardCharsets.US_ASCII)),
                        4L).get(5, TimeUnit.SECONDS);

                ByteBuffer out = ByteBuffer.allocate(2);
                int nr = ch.read(out, 4L)
                        .get(5, TimeUnit.SECONDS);
                out.flip();

                System.out.println("written=" + n);
                System.out.println("size=" + ch.size());
                System.out.println("readAt4=" +
                        StandardCharsets.US_ASCII.decode(out));
                System.out.println("readBytes=" + nr);
            }
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 GapGrowthDemo.java
java GapGrowthDemo
~~~

Stdout:

~~~text
initialSize=0
written=2
size=6
readAt4=OK
readBytes=2
~~~

The test **does not read/print the four gap bytes** because Javadoc does not guarantee their values. It verifies what can be relied on: bytes written, new file size, and actual data at offset 4.

**Warning about appending:** `size()` is only a point-in-time measurement, not a reservation. If multiple writers fetch `size` concurrently and call `write` at that same size, they can overwrite one another. When concurrent appending is needed, use an offset allocator and proper synchronization policy.

## 17. size, truncate, and force Are Not Asynchronous Read/Write Operations

- `size()` returns the current file size in bytes.
- `truncate(newSize)` reduces file size if `newSize` is smaller than current size; if larger, the file **does not automatically grow**.
- `force(false)` requests flushing content updates to the storage device per semantics; `force(true)` also considers metadata. Guarantees have limits on network filesystems and OSes.
- These methods **do not return a `Future<Integer>`** like read/write.
- If writes are pending, calling `force` immediately does not guarantee those writes are finished; await Futures/handlers first.

### 17.1. Example 10 — Truncating a File and Checking EOF

Create `TruncateAndForceDemo.java`:

~~~java
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.concurrent.*;
import static java.nio.file.StandardOpenOption.*;

public class TruncateAndForceDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("truncate-", ".txt");
        try {
            Files.writeString(
                    file, "0123456789", StandardCharsets.US_ASCII);

            try (AsynchronousFileChannel ch =
                    AsynchronousFileChannel.open(file, READ, WRITE)) {
                ch.truncate(6L);
                System.out.println("sizeAfterShrink=" + ch.size());
                System.out.println("eofAt6=" +
                        ch.read(ByteBuffer.allocate(2), 6L)
                                .get(5, TimeUnit.SECONDS));

                ch.truncate(20L);
                System.out.println("sizeAfterLargeTruncate=" +
                        ch.size());
                ch.force(false);
            }

            System.out.println("content=" +
                    Files.readString(
                            file, StandardCharsets.US_ASCII));
        } finally {
            Files.deleteIfExists(file);
        }
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 TruncateAndForceDemo.java
java TruncateAndForceDemo
~~~

Stdout:

~~~text
sizeAfterShrink=6
eofAt6=-1
sizeAfterLargeTruncate=6
content=012345
~~~

`truncate(6)` shrinks the file from 10 to 6 bytes, so reading from offset 6 returns EOF. `truncate(20)` **does not** extend the file to 20. `force(false)` is called after relevant I/O operations have completed; the output makes no absolute promise of power-loss survival.

## 18. Thread Pool Associated with the Channel

Javadoc describes `AsynchronousFileChannel` as associated with a thread pool to handle I/O events and dispatch completion handlers.

You can rely on the default:

~~~java
AsynchronousFileChannel.open(file, StandardOpenOption.READ);
~~~

Or supply an `ExecutorService`:

~~~java
AsynchronousFileChannel.open(
        file,
        Set.of(StandardOpenOption.READ),
        executor);
~~~

These are in-method illustrations. Passing an executor does not mean every I/O must consume a dedicated thread; details depend on the provider. Javadoc advises that the executor at minimum support an unbounded work queue and not execute tasks immediately on the caller thread when `execute()` is invoked.

**Do not shut down the executor while the channel is open**; behavior when doing so is unspecified. Close the channel first, then shut down the executor when no tasks remain.

## 19. Example 11 — Self-Managing ExecutorService

Create `CustomExecutorDemo.java`:

~~~java
import java.nio.*;
import java.nio.channels.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;
import static java.nio.file.StandardOpenOption.*;

public class CustomExecutorDemo {
    public static void main(String[] args) throws Exception {
        Path file = Files.createTempFile("custom-exec-", ".txt");
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Files.writeString(
                    file, "POOL", StandardCharsets.US_ASCII);

            try (AsynchronousFileChannel ch =
                    AsynchronousFileChannel.open(
                            file, Set.of(READ), pool)) {
                ByteBuffer result = ByteBuffer.allocate(4);

                int n = ch.read(result, 0L)
                        .get(5, TimeUnit.SECONDS);
                result.flip();

                System.out.println("bytes=" + n);
                System.out.println("text=" +
                        StandardCharsets.US_ASCII.decode(result));
            }
        } finally {
            pool.shutdown();
            if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
                pool.shutdownNow();
            }
            Files.deleteIfExists(file);
        }

        System.out.println("executorShutDown=" +
                pool.isShutdown());
    }
}
~~~

~~~bash
javac -encoding UTF-8 --release 17 CustomExecutorDemo.java
java CustomExecutorDemo
~~~

Stdout:

~~~text
bytes=4
text=POOL
executorShutDown=true
~~~

The example closes the channel before shutting down the executor. Thread pool configuration is for demonstrating the API, **not** advice that two threads are always optimal. Performance depends on disk type, provider, queue depth, block sizes, and system load.

## 20. Timeouts, Failures, Cancellation, and Closing

With Future:

~~~java
Future<Integer> future = ch.read(buffer, position);
int n = future.get(5, TimeUnit.SECONDS);
~~~

This is an in-method snippet requiring handling of:

- `InterruptedException`: waiting thread interrupted; preserve/propagate interrupt signal properly.
- `ExecutionException`: I/O task failed; inspect `getCause()`.
- `TimeoutException`: **wait** time expired; does not mean I/O stopped.
- `CancellationException`: Future cancelled; do not infer every provider terminated I/O and the buffer is definitely safe to reuse.
- **Initiation-time** `read/write` errors such as `IllegalArgumentException` or `NonReadableChannelException` may throw immediately without a Future.

With callbacks, handle `completed(n, attachment)` and `failed(error, attachment)`. If a callback throws or fails, do not forget to mark the task failed or return the buffer to the pool.

### 20.1. Closing the channel while I/O remains

Javadoc specifies that when `close()` is called on a channel, outstanding async operations complete with `AsynchronousCloseException`. Shutting down a system can therefore follow this sequence:

1. Stop accepting new requests.
2. Wait for, cancel, or mark pending requests per policy.
3. Handle errors/timeouts and release buffers at the right time.
4. Close the channel.
5. Shut down any custom executor owned by the application.

Do not close the file and assume all pending writes automatically succeeded.

### 20.2. No guarantee of I/O and callback ordering

If you submit `write(A,0)` then `write(B,0)` at the same offset, the final result is not guaranteed to be B. Likewise, the second callback may be invoked before the first. To enforce sequential ordering, initiate the next task **after the prior task signals completion**, or use a coordinator/queue with explicit constraints.

### 20.3. FileLock does not replace record design

`lock`/`tryLock` methods are useful when locking a file/region is needed, but OS/providers differ and locking alone does not give you transactions, undo, offset correctness, or callback ordering. For writers in the same JVM, an offset allocator and record-publishing protocol are usually clearer than expecting FileLock to solve every race.

## 21. Designing Real Applications with Data Blocks

A sound application can use this model:

~~~text
Record layout
    header: version, length, checksum
    offset: long, allocated by allocator
    payload: byte[]/ByteBuffer owned by one request
    completion: Future or handler
    publish: only once required data completes
~~~

Steps:

1. Define record format and byte length.
2. Allocate a non-overlapping offset, checking overflow and file limits.
3. Create a dedicated buffer for the task; for text, encode UTF-8 before computing length.
4. Initiate `write(buffer,offset)`.
5. If Future/handler reports partial transfer, continue from `offset+totalWritten`.
6. When all required writes succeed, call `force` if durability is required.
7. Publish the record as "ready" only after meeting all protocol conditions.
8. Read at explicit offsets; if the file changes concurrently, use versioning/checksums or a snapshot strategy.
9. Bound pending requests to prevent excessive memory/thread consumption.
10. Monitor latency, throughput, timeouts, errors, and flush durations.

**`AsynchronousFileChannel` does not automatically provide multi-write transactions.** If the process crashes after writing the header but before writing the payload, the file can be left in a partial state. Having a format with length/checksum/commit markers or building a temp file and publishing is a separate application decision. When complex ACID guarantees are required, a database may be more suitable.

### 21.1. Do not assume async is always faster

Some OSes/providers may implement async file I/O using a thread pool executing blocking operations underneath; the API does not promise kernel-level async I/O on all platforms. For small tasks, scheduling overhead may outweigh benefits. If code calls `get()` right after every write, the caller still waits, yielding very little concurrency advantage.

Compare against `FileChannel` on your actual workload, measuring throughput, P95/P99 latency, CPU, memory, queue depth, and data durability.

## 22. Security and Consistency

Passing explicit offsets does not automatically solve:

- Untrusted paths, symbolic links pointing outside root, and filesystem permissions.
- Files deleted/moved/truncated by another process during I/O.
- Overlapping writes between two requests.
- Exceeding `long`/file-format limits when computing offsets.
- Reusing a shared ByteBuffer/backing array before completion.
- Partial reads/writes, timeouts, and closing while pending.
- Whether data has been durably forced or not.
- Mutating files where reads do not yield a consistent snapshot.

For files from untrusted sources, confine paths within an allowed directory, control permissions/ownership, and guard against symlinks/TOCTOU. `Files.exists(path)` before opening a channel does not lock the filesystem against changes; reading from a channel does not verify byte format or checksums.

## 23. Common Mistakes Table

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming async channel has a current position | Choosing wrong API or trying to seek | Always pass explicit offset |
| Setting offset by UTF-8 character count | Writing mid-code-point | Compute encoded bytes |
| Sharing a ByteBuffer for concurrent I/O | Data/position race | One buffer per task |
| Mutating buffer right after submit | I/O may not have finished reading buffer | Wait for completion |
| Assuming read always fills buffer | Record missing bytes | Loop by actual bytes read |
| Assuming write always writes everything | Missing data | Loop from accumulated offset |
| Not handling `-1` | EOF misunderstood | Stop / flag truncated record |
| Not handling `0` | Non-progressing busy-loop | Retry/backoff/abort |
| Submitting overlapping writes | Undefined ordering | Serialize or avoid overlap |
| Reading `size()` for concurrent appends | Multiple tasks get same offset | Offset allocator |
| Assuming callback order equals submit order | Wrong logic ordering | Coordinate completions |
| Calling `get()` immediately and thinking non-blocking | Caller can still wait | Callbacks or work scheduling |
| Reusing buffer after timeout | Pending I/O may still be running | Cancellation/cleanup policy |
| Closing channel before pending operations | `AsynchronousCloseException` | Manage lifecycle |
| Shutting down executor while channel is open | Unspecified behavior | Close channel first |
| Writing beyond EOF and reading gap as zeros | API does not guarantee gap bytes | Explicitly fill or use layout |
| Truncating to larger size expecting file growth | File does not grow | Write data at target offset |
| Calling `force` before Future completion | Pending writes not guaranteed forced | Wait for completion then force |
| Opening `READ`-only then writing | `NonWritableChannelException` | Choose proper options |
| Negative offset | `IllegalArgumentException` | Validate `>= 0` |
| Measuring performance with tiny examples | Wrong conclusions | Benchmark real workload |

## 24. Pre-Deployment Checklist

1. Does the task truly need random access or multiple outstanding I/O operations?
2. Does every read/write have an explicit byte offset?
3. Are negative offsets and arithmetic overflows prevented when computing layout?
4. Were appropriate `READ/WRITE/CREATE/TRUNCATE_EXISTING` permissions chosen?
5. Are file offsets and `Buffer.position` clearly distinguished?
6. Is `flip()` called after reading before parsing?
7. Does each buffer have dedicated ownership and stay untouched until completion?
8. Are partial reads/writes and EOF handled?
9. Are retries bounded when result is 0?
10. Is there a strategy for UTF-8 and binary records?
11. Do concurrent writes target non-overlapping regions or use synchronization?
12. Do concurrent appends use a dedicated offset allocator?
13. Is `Future.get` blocking distinguished from callbacks?
14. Are `ExecutionException` and `TimeoutException` handled properly?
15. Is `CompletionHandler.failed` treated as a mandatory branch?
16. Are completions awaited before calling `force`/publishing?
17. Is it understood that `size`/`truncate` are synchronous methods?
18. Is the channel closed after pending operations are handled?
19. If supplying an executor, is the channel closed before shutting it down?
20. Are permission errors, negative offsets, EOF, partial I/O, and close-while-pending tested?
21. Are paths/symlinks, permissions, data, and checksums validated per policy?
22. Were real benchmarks run instead of assuming async is always faster?

## 25. Self-Check Questions

**1.** Does `AsynchronousFileChannel` have a current position cursor?  
**Answer:** No; every read/write takes an explicit offset.

**2.** Where does `read(buf,5L)` read from?  
**Answer:** From byte offset 5 relative to the start of the file.

**3.** Is `Buffer.position` the file offset?  
**Answer:** No, it is the position within the ByteBuffer.

**4.** What does `Future<Integer>.get()` return?  
**Answer:** Actual bytes transferred, or `-1` when read encounters EOF.

**5.** Can `Future.get` block the thread?  
**Answer:** Yes, while the operation has not finished.

**6.** Does a write always transfer the full payload?  
**Answer:** No; check actual bytes written and loop.

**7.** Can the same ByteBuffer be used for two pending operations?  
**Answer:** Unsafe.

**8.** Are overlapping writes guaranteed to execute in submission order?  
**Answer:** No.

**9.** How many UTF-8 bytes is the string `Café`?  
**Answer:** Five bytes.

**10.** Writing two bytes at offset 4 of an empty file produces what size?  
**Answer:** Six bytes; gap bytes are unspecified by the API.

**11.** Does writing at an offset beyond EOF automatically zero-fill by contract?  
**Answer:** Not guaranteed by default.

**12.** Does `FileChannel` have positional overloads?  
**Answer:** Yes; `read/write(buffer,position)` does not alter current position.

**13.** Why is the async channel different?  
**Answer:** It has no current file position, and read/write report completion via Future/handler.

**14.** Does `truncate(20L)` extend a 6-byte file to 20 bytes?  
**Answer:** No.

**15.** Does a `Future.get` timeout mean the operation was cancelled?  
**Answer:** No.

**16.** What is `callback.failed` used for?  
**Answer:** Receiving errors and completing the failure-handling branch.

**17.** Should `force` be called before or after writes complete?  
**Answer:** After the relevant Futures/callbacks complete successfully.

**18.** Can the executor be shut down while the channel is still open?  
**Answer:** No; Javadoc specifies that behavior is undefined.

**19.** Is `size()+write` from multiple producers safe for appending?  
**Answer:** No, it has a race condition; an allocator/coordination is needed.

**20.** Is `AsynchronousFileChannel` always faster than `FileChannel`?  
**Answer:** No; benchmark according to workloads.

## 26. Official Documentation

- [Oracle Java SE 26 — AsynchronousFileChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html): no current position, explicit offset, Future, CompletionHandler, order of concurrent operations, ByteBuffer ownership, file growth, size/truncate/force, and executor.
- [Oracle Java SE 26 — FileChannel](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/FileChannel.html): current position and positional overloads not altering current position.
- [Oracle Java SE 26 — CompletionHandler](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/CompletionHandler.html): `completed/failed` and attachment.
- [Oracle Java SE 26 — ByteBuffer](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/ByteBuffer.html): position, limit, remaining, flip, clear.
- [Oracle Java SE 26 — Future](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/Future.html): get, timeout, cancellation.
- [Oracle Java SE 26 — CompletableFuture](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/CompletableFuture.html): coordinating completion.
- [Oracle Java SE 26 — StandardOpenOption](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/StandardOpenOption.html): READ/WRITE/CREATE/TRUNCATE_EXISTING/SYNC.
- [Oracle Java SE 26 — AsynchronousCloseException](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/AsynchronousCloseException.html): closing channel while I/O is incomplete.
- [Oracle Java SE 26 — FileLock](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/channels/FileLock.html): locking files/regions.
- [Oracle Java SE 26 — ExecutorService](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/concurrent/ExecutorService.html): managing thread pools.
- [Oracle Java SE 26 — Files](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/nio/file/Files.html): creating/reading fixtures and permissions/paths.
- [Oracle Java SE 17 — AsynchronousFileChannel](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html): cross-reference for Java 17 API used in programs.
- [Oracle Java SE 7 — AsynchronousFileChannel](https://docs.oracle.com/javase/7/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html): confirms API origins in Java 7.

**Key takeaway:** `AsynchronousFileChannel` does not use a shared file cursor. Each read/write takes its **own byte offset**. As a result, multiple tasks can access assigned regions without mutating a shared current position. Still, correctness demands separate buffers, handling partial I/O, EOF, overlaps, completion ordering, timeouts, closing, file permissions, and durable writes.
