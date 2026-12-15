# Java 7 — Asynchronous File Channels: ByteBuffer and Incomplete Reads and Writes

## 1. Objectives, Scope, and the Most Important Principle

`AsynchronousFileChannel` belongs to Java NIO.2, introduced in Java 7 and **still supported on Java 17+**. This API initiates asynchronous file read/write operations; results are received via `Future<Integer>` or `CompletionHandler<Integer, A>`.

**A completed `read` or `write` does not necessarily transfer all bytes the caller wanted.** The integer `n` upon completion reflects the *actual progress of that single I/O operation*. If the full data is needed, the application must loop properly.

This lesson helps you:

- Distinguish positions inside `ByteBuffer` from positions inside the file.
- Use `position`, `limit`, `capacity`, `remaining`, `flip`, `clear`, and `compact` at the right moments.
- Understand that `AsynchronousFileChannel` **has no current file position**: each operation passes an explicit `long filePosition`.
- Handle `n>0`, `n==0`, and `n==-1`; read EOF differs from a zero-progress state.
- Write `writeFully`, `readUntilEof`, or `readExactly` loops.
- Preserve unwritten bytes without overwriting buffers while I/O is pending.
- Use both `Future` and `CompletionHandler` to continue a chain of partial operations.
- Copy files in small blocks while managing two separate offsets.
- Read UTF-8 when a character's bytes are split across multiple turns.
- Handle exceptions, timeouts, cancellation, concurrent I/O, and changing files.
- Distinguish core Java 7 NIO.2 concepts from Java 9+/11+ conveniences used in examples.

Standalone programs are compiled using `javac --release 17` on a modern JDK. Each program uses its own temporary directory and cleans up resources. No deprecated or legacy APIs are included per the module's note.

## 2. Two Coordinate Systems to Distinguish

```text
FILE (byte offsets):
    0 1 2 3 4 5 6 7 8 9 ...
          ^
          filePosition (long) — passed by caller

ByteBuffer (indexes):
    0 1 2 3 4 5 6 7
    |   |       |   |
    0   position limit capacity

available region = [position,limit)
remaining = limit - position
```

| Property | Type | Meaning |
| --- | --- | --- |
| `ByteBuffer.capacity()` | `int` | Maximum capacity allocated for buffer |
| `ByteBuffer.position()` | `int` | Next relative byte index |
| `ByteBuffer.limit()` | `int` | Upper bound of valid buffer region |
| `ByteBuffer.remaining()` | `int` | `limit-position` |
| `ByteBuffer.hasRemaining()` | `boolean` | Are there bytes left in the active region? |
| `filePosition` of `read`/`write` | `long` | Starting byte position in the file, not stored in ByteBuffer |
| `n` of a completed I/O | `int` | Number of bytes actually read/written; read may return -1 |

Buffer invariant: `0 ≤ position ≤ limit ≤ capacity`.

**Important:** When `read`/`write` transfers `n>0` bytes, the operation itself updates `ByteBuffer.position()`. The caller must advance the next **file position** by `n`, **not manually advance `buffer.position` by `n` again**.

### 2.1. No current position on AsynchronousFileChannel

`FileChannel` has the concept of a current position as well as positional overloads. By contrast, `AsynchronousFileChannel` **has no current file position**. Every `read(dst, position)`/`write(src, position)` requires an explicit byte offset.

Two calls:

```java
channel.write(first, 0L).get();
channel.write(second, 0L).get();
```

both start at offset 0 and can **overwrite** each other; there is no automatic append. This is an illustrative snippet requiring appropriate variables, imports, and exception handling.

### 2.2. Buffer capacity does not guarantee transferred byte count

Suppose buffer capacity=8, position=0, limit=8. `remaining()==8` only means I/O may transfer **at most** 8 bytes. A single read/write may complete with `n=3`:

```text
Before: position=0,limit=8,remaining=8
After:  position=3,limit=8,remaining=5
Next file offset: old offset + 3
```

The remaining five bytes **have not been automatically processed**. To read/write all 8 bytes, continue operations after the previous one completes.

## 3. ByteBuffer Lifecycle: flip, clear, compact

### 3.1. Allocate and put

`ByteBuffer.allocate(5)` creates a heap buffer with `position=0`, `limit=5`, `capacity=5`. After `put` of 3 bytes, position=3, limit remains 5.

### 3.2. Flip: switching from filling to consuming

`flip()` sets `limit = oldPosition` and `position = 0`. Thus, after reading **from file into buffer**, call `flip` to bound the newly received byte region before decoding, forwarding, or writing to another channel.

### 3.3. Clear: preparing to refill

`clear()` sets `position=0` and `limit=capacity`; it **does not erase/zero-fill physical contents**. Only clear after prior data has been completely consumed/written or is no longer needed.

### 3.4. Compact: keeping unconsumed bytes

`compact()` shifts bytes in `[position,limit)` to the start of the buffer, sets position right after the remaining bytes, and sets limit=capacity.

For example, if holding `ABCDE` and `AB` has been read leaving `CDE`, `compact` preserves `CDE` so appending `FG` yields `CDEFG`. Do not use `clear` if `CDE` is still needed.

### 3.5. Wrap differs from allocate+put

`ByteBuffer.wrap(byte[])` already starts at `position=0`, `limit=length`. **Do not flip immediately** on a freshly wrapped buffer before any `put`; flipping would set limit to 0. Conversely, a buffer populated via `allocate` then `put` must be flipped before being used as a write source for a channel.

## 4. Program A — BufferStatesDemo.java

```java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;

public final class BufferStatesDemo {
    public static void main(String[] args) {
        ByteBuffer b = ByteBuffer.allocate(5);
        System.out.println("initial=" +
                b.position() + "/" + b.limit() + "/" + b.capacity());

        b.put("ABCDE".getBytes(StandardCharsets.US_ASCII));
        System.out.println("afterPut=" + b.position() + "/" + b.limit());

        b.flip();
        System.out.println("afterFlip=" + b.position() + "/" + b.limit());
        System.out.println("first=" + (char) b.get() +
                ",second=" + (char) b.get());

        b.compact();
        System.out.println("afterCompact=" +
                b.position() + "/" + b.limit());

        b.put("FG".getBytes(StandardCharsets.US_ASCII));
        b.flip();
        byte[] remaining = new byte[b.remaining()];
        b.get(remaining);
        System.out.println("remainingText=" +
                new String(remaining, StandardCharsets.US_ASCII));

        b.clear();
        System.out.println("afterClear=" +
                b.position() + "/" + b.limit());
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 BufferStatesDemo.java
java BufferStatesDemo
```

**Verified stdout:**

```text
initial=0/5/5
afterPut=5/5
afterFlip=0/5
first=A,second=B
afterCompact=3/5
remainingText=CDEFG
afterClear=0/5
```

Analysis: after `get` of two bytes, `CDE` remains; `compact` preserves those three bytes, then `put FG` and `flip` form the `CDEFG` region. The final `clear` only resets position and limit, not erasing sensitive data from memory.

## 5. AsynchronousFileChannel.read Contract

Two main overloads:

```java
Future<Integer> pending = channel.read(dst, filePosition);

channel.read(dst, filePosition, attachment,
        new CompletionHandler<Integer, AttachmentType>() {
            public void completed(Integer n, AttachmentType a) {
                // Success: n bytes read or -1 at EOF.
            }
            public void failed(Throwable error, AttachmentType a) {
                // Asynchronous operation failed.
            }
        });
```

This is an **illustrative snippet**; `AttachmentType` is an application-defined type, not a built-in Java class.

`dst` must be a **writable** buffer, `filePosition >= 0`, and the channel must be open for reading. With Future, `get()` returns byte count or -1 at EOF; `get` may block the caller.

### 5.1. Three read outcomes

| Result `n` | Meaning | Handling |
| --- | --- | --- |
| `n > 0` | Read `n` bytes into buffer | Advance file offset `+=n`; process bytes after I/O completes |
| `n == 0` | Zero byte progress; e.g., destination has no remaining | Do not treat as EOF; enforce guard/deadline |
| `n == -1` | End-of-file at attempt time, e.g., file position ≥ size | Stop reading or report truncated data if exact N bytes required |
| Exception | Precondition/I/O/close/permission error | Handle explicitly |

A single read is permitted to read **fewer than `dst.remaining()`** bytes prior to the operation. Therefore, code needing a 100-byte record **must not** invoke one read and assume the buffer is full.

### 5.2. EOF is an observed state, not an immutable guarantee

If another process is appending to the file, a read at `offset=size` may return -1 **right now**, yet the file may have new data later. For log tailing or file publishing, you need a dedicated protocol to know when the source is finalized.

## 6. AsynchronousFileChannel.write Contract

Similarly:

```java
Future<Integer> pending = channel.write(src, filePosition);

channel.write(src, filePosition, attachment, handler);
```

`src` is the source buffer; the channel must be open for `WRITE`. `Future.get()` or `CompletionHandler.completed(n,...)` receives the number of bytes **written by that specific operation**.

- `n > 0`: progress; advance file offset `+=n`.
- `n == 0`: no progress yet; retry with bounded count/backoff.
- `n < 0`: not a normal write result per API; treat as logic error.
- Exception: handle via `getCause()` or handler `failed`.

**Do not confuse** `src.capacity()` with the number of bytes just written. If a buffer has 10 bytes and write returns 3, that same buffer still has 7 bytes left to write.

## 7. readExactly and writeFully Patterns

### 7.1. Reading exactly N bytes or reporting shortage

```java
static int readExactly(
        AsynchronousFileChannel channel,
        ByteBuffer dst,
        long offset) throws Exception {
    int readBytes = 0;
    int zeros = 0;

    while (dst.hasRemaining()) {
        int n = channel.read(dst, offset)
                .get(5, TimeUnit.SECONDS);

        if (n == -1) {
            throw new EOFException(
                    "Truncated record: got " + readBytes + " bytes");
        }
        if (n == 0) {
            if (++zeros > 16)
                throw new IOException("Read stalled");
            continue;
        }

        zeros = 0;
        readBytes += n;
        offset += n;
    }
    return readBytes;
}
```

This is an **illustrative helper** (not a standalone class). It requires `AsynchronousFileChannel`, `ByteBuffer`, `EOFException`, `IOException`, `TimeUnit`, and caller handling of `Exception`. It demands **the exact `dst.remaining()` bytes at call time**, does not close the channel itself, and cannot automatically tell when another writer finishes updating a file.

When reading into the **same buffer** to fill it up, **do not clear the buffer between partial reads**. The channel updates buffer position; the caller only updates file offset.

### 7.2. Writing the full buffer and returning the new offset

```java
static long writeFully(
        AsynchronousFileChannel channel,
        ByteBuffer src,
        long offset) throws Exception {
    int zeros = 0;

    while (src.hasRemaining()) {
        int n = channel.write(src, offset)
                .get(5, TimeUnit.SECONDS);

        if (n < 0)
            throw new IOException("Unexpected negative write");

        if (n == 0) {
            if (++zeros > 16)
                throw new IOException("Write stalled");
            continue;
        }

        zeros = 0;
        offset += n;
    }
    return offset;
}
```

This is an illustrative helper. Only when `!src.hasRemaining()` can you consider **all bytes of the buffer written**. There is no default operation automatically advancing a channel's current file position.

### 7.3. Two notes on timeouts

`future.get(5, TimeUnit.SECONDS)` bounds the **caller's wait time for one operation**, not the entire workflow. If `get` times out, the operation **may still be pending**. Never mutate or return the buffer to a pool immediately assuming a timeout equals cancellation. A dedicated cancel/close/completion policy is needed.

The `zeros > 16` guard in code is an **illustrative policy to prevent infinite loops**, not an NIO.2 standard. In real deployments, measure the provider, overall deadline, backoff, and safe retry capability.

## 8. Program B — PartialWriteDemo.java

To reliably illustrate multiple phases, the example **intentionally sets `limit=3`** and then expands `limit=10`. This is not a claim that the OS automatically partial-wrote 3 bytes on a 10-byte buffer.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.concurrent.*;

public final class PartialWriteDemo {
    static long writeFully(
            AsynchronousFileChannel ch, ByteBuffer src, long offset)
            throws Exception {
        int zeros = 0;
        long position = offset;

        while (src.hasRemaining()) {
            Future<Integer> pending = ch.write(src, position);
            int n = pending.get(5, TimeUnit.SECONDS);

            if (n < 0)
                throw new IOException("unexpected negative write");

            if (n == 0) {
                if (++zeros > 16)
                    throw new IOException("write stalled");
                continue;
            }

            zeros = 0;
            position += n;
        }
        return position;
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("partial-write-");
        Path file = root.resolve("data.bin");

        try {
            ByteBuffer src = ByteBuffer.wrap(
                    "ABCDEFGHIJ".getBytes(StandardCharsets.US_ASCII));

            try (AsynchronousFileChannel ch =
                         AsynchronousFileChannel.open(
                                 file,
                                 StandardOpenOption.WRITE,
                                 StandardOpenOption.CREATE_NEW)) {
                src.limit(3);
                long afterFirst = writeFully(ch, src, 0);

                src.limit(10);
                long afterSecond = writeFully(ch, src, afterFirst);

                System.out.println("firstPhaseBytes=" + afterFirst);
                System.out.println("secondPhaseBytes=" +
                        (afterSecond - afterFirst));
                System.out.println("bufferRemaining=" + src.remaining());
                System.out.println("fileSize=" + ch.size());
            }

            System.out.println("fileContent=" + Files.readString(file));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 PartialWriteDemo.java
java PartialWriteDemo
```

**Verified stdout:**

```text
firstPhaseBytes=3
secondPhaseBytes=7
bufferRemaining=0
fileSize=10
fileContent=ABCDEFGHIJ
```

Because `ByteBuffer.wrap` initially had `limit=10`, after the first phase `position=3`. Re-expanding limit to 10 exposes the exact 7 remaining bytes; no `clear` or `flip` is needed. Both phases use offsets 0 and 3, creating the full 10-byte file. The helper still handles **genuine partial results** of each operation if the provider returns fewer bytes than remaining.

### 8.1. Buggy coding patterns

- Calling `channel.write(src, 0).get()` once and immediately closing the channel.
- Passing `offset=0` again in phase two so later bytes overwrite initial bytes.
- Calling `clear` after phase one, resetting position to 0 and rewriting old bytes.
- Checking only `future.isDone()` and reporting full data written without checking `n` and `hasRemaining`.

## 9. Reading in Small Chunks: The Right Loop

When reading until EOF and consuming data immediately:

```text
while true:
    buffer.clear()
    n = await read(buffer, fileOffset)
    if n == -1: break
    if n == 0: handle zero-progress
    else:
        fileOffset += n
        buffer.flip()
        consume exact buffer.remaining() bytes
```

With buffer capacity=4 and a 9-byte file, reads do not necessarily return 4, 4, 1 in order. The algorithm must remain correct even if the provider returns 2, 2, 3, 1, 1. After `flip`, only bytes within the active region are consumed.

**Do not copy the entire `buffer.array()` on each turn** while ignoring the actual byte count; the tail can contain stale bytes from the previous turn.

## 10. Program C — ChunkedReadDemo.java

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.concurrent.*;

public final class ChunkedReadDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("chunked-read-");
        Path file = root.resolve("data.txt");

        try {
            Files.writeString(
                    file, "ABCD12345", StandardCharsets.US_ASCII);

            try (AsynchronousFileChannel ch =
                         AsynchronousFileChannel.open(
                                 file, StandardOpenOption.READ)) {
                ByteBuffer dst = ByteBuffer.allocate(4);
                ByteArrayOutputStream all =
                        new ByteArrayOutputStream();
                long offset = 0;
                int zeros = 0;
                boolean eof = false;

                while (true) {
                    dst.clear();
                    int n = ch.read(dst, offset)
                            .get(5, TimeUnit.SECONDS);

                    if (n == -1) {
                        eof = true;
                        break;
                    }
                    if (n == 0) {
                        if (++zeros > 16)
                            throw new IllegalStateException("read stalled");
                        continue;
                    }

                    zeros = 0;
                    offset += n;
                    dst.flip();

                    byte[] part = new byte[dst.remaining()];
                    dst.get(part);
                    all.write(part);
                }

                System.out.println("data=" +
                        new String(all.toByteArray(),
                                StandardCharsets.US_ASCII));
                System.out.println("total=" + offset);
                System.out.println("eof=" + eof);
                System.out.println("bufferCapacity=" + dst.capacity());
                System.out.println("fileSize=" + ch.size());
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ChunkedReadDemo.java
java ChunkedReadDemo
```

**Verified stdout:**

```text
data=ABCD12345
total=9
eof=true
bufferCapacity=4
fileSize=9
```

The program uses `ByteArrayOutputStream` to gather 9 bytes, so output does not depend on the OS's number of read turns. For large files, process blocks immediately or stream to output; do not accumulate unbounded bytes in RAM.

### 10.1. Why is `flip` mandatory?

After reading `n>0`, buffer position has advanced. Without flipping before calling `get`, you may read the remaining empty region **not containing new data**. `flip` sets limit precisely to newly received bytes and position to 0. Only after consuming should you clear to reuse the buffer for the next read.

## 11. EOF and Short Reads of a Record

There are two different contracts:

- **Read until EOF:** if the file currently contains 3 bytes, receiving 3 bytes then EOF means completion.
- **Read exactly 5 bytes:** if the file only has 3 bytes, receiving 3 then EOF means **insufficient data**, and you cannot report "got all 5".

With `AsynchronousFileChannel.read`, `-1` indicates EOF when file position ≥ file size at the time of the attempt. **Do not use `n<=0` as the EOF condition**, since `0` means something else.

A `ByteBuffer` with `remaining()==0` has no room; on the test JDK, `read(emptyBuffer,0)` returns 0. That does not prove the file is empty.

## 12. Program D — ShortReadEofDemo.java

```java
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.concurrent.*;

public final class ShortReadEofDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("short-read-");
        Path file = root.resolve("cat.txt");

        try {
            Files.writeString(
                    file, "cat", StandardCharsets.US_ASCII);

            try (AsynchronousFileChannel ch =
                         AsynchronousFileChannel.open(
                                 file, StandardOpenOption.READ)) {
                ByteBuffer dst = ByteBuffer.allocate(5);
                long offset = 0;
                int zeros = 0;
                boolean eof = false;

                while (dst.hasRemaining()) {
                    int n = ch.read(dst, offset)
                            .get(5, TimeUnit.SECONDS);

                    if (n == -1) {
                        eof = true;
                        break;
                    }
                    if (n == 0) {
                        if (++zeros > 16)
                            throw new IllegalStateException("read stalled");
                        continue;
                    }

                    zeros = 0;
                    offset += n;
                }

                dst.flip();
                byte[] part = new byte[dst.remaining()];
                dst.get(part);

                System.out.println("requested=5");
                System.out.println("read=" + offset);
                System.out.println("eofBeforeFull=" + eof);
                System.out.println("fullyRead=" + (offset == 5));
                System.out.println("data=" +
                        new String(part, StandardCharsets.US_ASCII));

                ByteBuffer zero = ByteBuffer.allocate(0);
                System.out.println("emptyBufferRead=" +
                        ch.read(zero, 0)
                                .get(5, TimeUnit.SECONDS));

                ByteBuffer one = ByteBuffer.allocate(1);
                System.out.println("readFromEof=" +
                        ch.read(one, 3)
                                .get(5, TimeUnit.SECONDS));
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 ShortReadEofDemo.java
java ShortReadEofDemo
```

**Verified stdout:**

```text
requested=5
read=3
eofBeforeFull=true
fullyRead=false
data=cat
emptyBufferRead=0
readFromEof=-1
```

Three bytes `cat` were read accurately, yet **they do not satisfy the 5-byte requirement**. `emptyBufferRead=0` differs from `readFromEof=-1`. If parsing a file format with a fixed header, you must report truncated record/EOF rather than zero-padding two bytes or reading stale buffer bytes.

## 13. Future and CompletionHandler: Two Ways to Receive the Same Progress

| Aspect | `Future<Integer>` | `CompletionHandler<Integer,A>` |
| --- | --- | --- |
| How initiated | `read(buf,pos)` / `write(buf,pos)` | `read(buf,pos,a,handler)` |
| Success | `future.get()` returns n | `completed(n,a)` |
| Failure | `ExecutionException.getCause()` | `failed(Throwable,a)` |
| Can caller block? | `get` can block | Does not force caller to wait for callback |
| Loop state | Stored in caller | Stored in attachment/state |
| Action on partial | Caller calls next when needed | Handler initiates next operation when needed |

**Regardless of approach, a single operation does not guarantee a full read/full write**. The application itself must check `n` and `hasRemaining()`.

### 13.1. Future.get right after read is still a blocking wait

`Future.get` provides an easy-to-verify sequential style, not a claim that the entire workflow never blocks. Use handlers for event-driven orchestration, while still controlling pending operation counts, thread pools, buffer ownership, and backpressure.

### 13.2. Handler must also handle failed

If a callback implements only `completed` and ignores `failed`, the workflow can wait forever or report an inaccurate status when I/O fails. Errors must never become successes simply because code initiated an operation.

## 14. Program E — HandlerWriteDemo.java

Example writing `handler-data` via a chain of callbacks. Attachment `State` holds the buffer itself, file offset, and final outcome. After each `completed(n,s)`, if bytes remain in the buffer, it issues the next `write` at the updated offset.

```java
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.concurrent.*;

public final class HandlerWriteDemo {
    static final class State {
        final AsynchronousFileChannel channel;
        final ByteBuffer buffer;
        final CompletableFuture<Long> done;
        long offset;
        int empty;

        State(AsynchronousFileChannel ch,
              ByteBuffer b, CompletableFuture<Long> d) {
            channel = ch;
            buffer = b;
            done = d;
        }
    }

    static final CompletionHandler<Integer, State> HANDLER =
            new CompletionHandler<>() {
        public void completed(Integer n, State s) {
            if (n == null || n < 0) {
                s.done.completeExceptionally(
                    new IllegalStateException(
                        "unexpected write result"));
                return;
            }
            if (n == 0 && ++s.empty > 16) {
                s.done.completeExceptionally(
                    new IllegalStateException("write stalled"));
                return;
            }
            if (n > 0) {
                s.empty = 0;
                s.offset += n;
            }
            if (s.buffer.hasRemaining()) {
                s.channel.write(s.buffer, s.offset, s, this);
            } else {
                s.done.complete(s.offset);
            }
        }

        public void failed(Throwable failure, State s) {
            s.done.completeExceptionally(failure);
        }
    };

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("handler-write-");
        Path file = root.resolve("data.txt");

        try {
            ByteBuffer src = ByteBuffer.wrap(
                    "handler-data".getBytes(StandardCharsets.US_ASCII));
            CompletableFuture<Long> done = new CompletableFuture<>();

            try (AsynchronousFileChannel ch =
                         AsynchronousFileChannel.open(
                                 file,
                                 StandardOpenOption.WRITE,
                                 StandardOpenOption.CREATE_NEW)) {
                State state = new State(ch, src, done);
                ch.write(src, 0L, state, HANDLER);

                long count = done.get(5, TimeUnit.SECONDS);
                System.out.println("bytesWritten=" + count);
                System.out.println("bufferDrained=" +
                        (!src.hasRemaining()));
            }
            System.out.println("content=" + Files.readString(file));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 HandlerWriteDemo.java
java HandlerWriteDemo
```

**Verified stdout:**

```text
bytesWritten=12
bufferDrained=true
content=handler-data
```

Explanation: each callback receives the progress of **one write**, then initiates the next if needed. `done` completes only when the source buffer is drained. `failed` forwards errors through the future. The data is 12 ASCII bytes, independent of any specific callback count.

**Production note:** This is a small demo. You must cover synchronous errors at `write` initiation, avoid heavy callbacks on dispatcher threads, enforce zero-progress/backoff policies, handle timeouts/cancellation, keep the channel open long enough, and never reuse buffers while pending.

## 15. Independence Between File Offset and Buffer Position: Intentional Overwrites

Writing `ABCDE` at offset 0 and then writing `xy` at offset 2 yields `ABxyE`; the second offset **does not automatically become 5**.

```text
Before: offset 0 1 2 3 4
        bytes  A B C D E
Write:  start at fileOffset=2, source="xy"
After:         A B x y E
```

This is the power of positional I/O, yet also a severe bug if the application forgets to track offsets. When multiple writers update a file concurrently, `channel.size()` is not an atomic append-offset reservation across all threads.

## 16. Program F — PositionalWriteDemo.java

```java
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.concurrent.*;

public final class PositionalWriteDemo {
    static long writeFully(
            AsynchronousFileChannel ch, ByteBuffer b, long offset)
            throws Exception {
        long p = offset;
        int zeros = 0;

        while (b.hasRemaining()) {
            int n = ch.write(b, p).get(5, TimeUnit.SECONDS);
            if (n <= 0) {
                if (++zeros > 16)
                    throw new IllegalStateException("write stalled");
                continue;
            }
            zeros = 0;
            p += n;
        }
        return p;
    }

    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("positional-write-");
        Path file = root.resolve("data.bin");

        try {
            try (AsynchronousFileChannel ch =
                         AsynchronousFileChannel.open(
                                 file,
                                 StandardOpenOption.WRITE,
                                 StandardOpenOption.CREATE_NEW)) {

                long firstEnd = writeFully(
                        ch, ByteBuffer.wrap(
                                "ABCDE".getBytes(
                                        StandardCharsets.US_ASCII)),
                        0L);

                long secondEnd = writeFully(
                        ch, ByteBuffer.wrap(
                                "xy".getBytes(
                                        StandardCharsets.US_ASCII)),
                        2L);

                System.out.println("firstEnd=" + firstEnd);
                System.out.println("secondEnd=" + secondEnd);
                System.out.println("fileSize=" + ch.size());
            }
            System.out.println("fileText=" + Files.readString(file));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 PositionalWriteDemo.java
java PositionalWriteDemo
```

**Verified stdout:**

```text
firstEnd=5
secondEnd=4
fileSize=5
fileText=ABxyE
```

`firstEnd=5` because 5 bytes were written from offset 0; `secondEnd=4` because 2 bytes were written from offset 2. The helper's return value is the **next offset after the written region**, not the cumulative bytes across all phases.

## 17. Block-by-Block File Copy: Partial Read and Partial Write

A lossless copy algorithm requires **two loops**:

1. Outer loop reads a block from source. If `-1`, EOF; if `n>0`, update `readOffset+=n`.
2. `buffer.flip()`.
3. Inner loop writes **that entire block**: call `write(buffer,writeOffset)` repeatedly until `!buffer.hasRemaining()`, advancing `writeOffset` by actual `w`.
4. Only after the block is fully written do you `clear` the buffer to read the next block.

```text
AsynchronousFileChannel source
          |
          | read(buffer,readOffset)
          |  → n bytes, readOffset += n
          v
      ByteBuffer
          |
          | flip()
          | write(buffer,writeOffset) ... until drained
          | writeOffset += written bytes
          v
AsynchronousFileChannel destination
```

If a new block is read before the write finishes, the buffer can be overwritten while the destination is still taking bytes, corrupting destination data. Forgetting to advance `writeOffset` after a partial write causes bytes to overwrite each other.

## 18. Program G — AsyncCopyDemo.java

```java
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.concurrent.*;

public final class AsyncCopyDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("async-copy-");
        Path src = root.resolve("source.txt");
        Path dst = root.resolve("copy.txt");

        try {
            Files.writeString(
                    src, "0123456789abcdefghij",
                    StandardCharsets.US_ASCII);

            long readOffset = 0;
            long writeOffset = 0;
            ByteBuffer buffer = ByteBuffer.allocate(4);

            try (AsynchronousFileChannel in =
                         AsynchronousFileChannel.open(
                                 src, StandardOpenOption.READ);
                 AsynchronousFileChannel out =
                         AsynchronousFileChannel.open(
                                 dst,
                                 StandardOpenOption.WRITE,
                                 StandardOpenOption.CREATE_NEW)) {

                int zeros = 0;
                while (true) {
                    buffer.clear();
                    int n = in.read(buffer, readOffset)
                            .get(5, TimeUnit.SECONDS);

                    if (n == -1) break;

                    if (n == 0) {
                        if (++zeros > 16)
                            throw new IllegalStateException("read stalled");
                        continue;
                    }

                    zeros = 0;
                    readOffset += n;
                    buffer.flip();

                    int writeZeros = 0;
                    while (buffer.hasRemaining()) {
                        int w = out.write(buffer, writeOffset)
                                .get(5, TimeUnit.SECONDS);
                        if (w <= 0) {
                            if (++writeZeros > 16)
                                throw new IllegalStateException("write stalled");
                            continue;
                        }

                        writeZeros = 0;
                        writeOffset += w;
                    }
                }
            }

            System.out.println("bytesRead=" + readOffset);
            System.out.println("bytesWritten=" + writeOffset);
            System.out.println("contentsMatch=" +
                    Files.readString(src)
                            .equals(Files.readString(dst)));
            System.out.println("destSize=" + Files.size(dst));
        } finally {
            Files.deleteIfExists(dst);
            Files.deleteIfExists(src);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 AsyncCopyDemo.java
java AsyncCopyDemo
```

**Verified stdout:**

```text
bytesRead=20
bytesWritten=20
contentsMatch=true
destSize=20
```

With a capacity-4 buffer, the 20-byte content transfers across multiple operations. Correctness **does not depend on a read always returning 4 bytes**: every read advances offset by actual `n`, and every write advances offset by actual `w`.

The example compares strings because the data is small ASCII. For binary or large files, use byte/hash/manifest comparisons as needed and do not hold the entire data in RAM.

### 18.1. What if copy fails midway?

The destination file may be **partially** written. Do not report success if a read/write errors or times out. For workflows requiring the copy to appear only when complete, write to a temp file, verify, and publish per appropriate workflow, accounting for filesystem `ATOMIC_MOVE` capabilities and concurrent writers modifying the source.

## 19. Precondition Errors: Negative Offset, Read-Only Buffer, READ Channel

`AsynchronousFileChannel` requires:

- `filePosition >= 0`.
- Destination buffer of `read` must be writable (not a read-only buffer).
- Channel opened for `READ` if reading, and `WRITE` if writing.
- Pending operations must be handled separately from synchronous precondition exceptions.

A `ByteBuffer.asReadOnlyBuffer()` **cannot be used as a `read` destination**, yet it can be a **`write` source** (`write` only pulls bytes from the buffer). Do not equate "read-only buffer" with "forbids all I/O".

## 20. Program H — InvalidBuffersDemo.java

```java
import java.nio.ByteBuffer;
import java.nio.channels.*;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;

public final class InvalidBuffersDemo {
    public static void main(String[] args) throws Exception {
        Path root = Files.createTempDirectory("invalid-buffers-");
        Path file = root.resolve("source.txt");

        try {
            Files.writeString(
                    file, "abc", StandardCharsets.US_ASCII);

            try (AsynchronousFileChannel ch =
                         AsynchronousFileChannel.open(
                                 file, StandardOpenOption.READ)) {

                try {
                    ch.read(ByteBuffer.allocate(2), -1L);
                    System.out.println("negativeReadRejected=false");
                } catch (IllegalArgumentException expected) {
                    System.out.println("negativeReadRejected=true");
                }

                try {
                    ch.read(
                            ByteBuffer.allocate(2).asReadOnlyBuffer(),
                            0L);
                    System.out.println("readonlyDestRejected=false");
                } catch (IllegalArgumentException expected) {
                    System.out.println("readonlyDestRejected=true");
                }

                try {
                    ch.write(
                            ByteBuffer.wrap(new byte[] {1, 2}), 0L);
                    System.out.println(
                            "writeOnReadonlyChannelRejected=false");
                } catch (NonWritableChannelException expected) {
                    System.out.println(
                            "writeOnReadonlyChannelRejected=true");
                }
            }
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 InvalidBuffersDemo.java
java InvalidBuffersDemo
```

**Verified stdout:**

```text
negativeReadRejected=true
readonlyDestRejected=true
writeOnReadonlyChannelRejected=true
```

All three are invalid input/mode cases that should not be bypassed by silently ignoring errors and reporting success. Note that exceptions can occur immediately when initiating an operation, not only at `future.get()`.

## 21. UTF-8: Byte Boundaries Do Not Match Character Boundaries

The string `A🙂éB` encodes to **8 bytes** in UTF-8, yet `String.length()==5` (UTF-16 code units). A buffer of capacity 3 can split a 4-byte emoji across two read calls.

If you do:

```java
String text = new String(part, StandardCharsets.UTF_8);
```

independently per chunk and a chunk ends mid-multi-byte sequence, replacement characters can appear. Concatenating the mis-decoded Strings afterward **cannot recover the original bytes**.

Two right approaches:

- **Small files:** Accumulate intact bytes, then decode once.
- **Large files:** Use a stateful `CharsetDecoder`, handle `CoderResult.UNDERFLOW`, and retain incomplete bytes (e.g., via `compact`) before loading more.

**File offsets are always measured in bytes returned by I/O**, not `String.length()`, code points, or rendered glyph count.

## 22. Program I — Utf8BoundaryDemo.java

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.*;
import java.util.concurrent.*;

public final class Utf8BoundaryDemo {
    public static void main(String[] args) throws Exception {
        String original = "A\uD83D\uDE42\u00E9B";
        byte[] bytes =
                original.getBytes(StandardCharsets.UTF_8);

        Path root = Files.createTempDirectory("utf8-boundary-");
        Path file = root.resolve("text.txt");

        try {
            Files.write(file, bytes);
            ByteArrayOutputStream received =
                    new ByteArrayOutputStream();

            try (AsynchronousFileChannel ch =
                         AsynchronousFileChannel.open(
                                 file, StandardOpenOption.READ)) {
                ByteBuffer b = ByteBuffer.allocate(3);
                long offset = 0;
                int zeros = 0;

                while (true) {
                    b.clear();
                    int n = ch.read(b, offset)
                            .get(5, TimeUnit.SECONDS);

                    if (n == -1) break;

                    if (n == 0) {
                        if (++zeros > 16)
                            throw new IllegalStateException("read stalled");
                        continue;
                    }

                    zeros = 0;
                    offset += n;
                    b.flip();

                    byte[] part = new byte[b.remaining()];
                    b.get(part);
                    received.write(part);
                }

                System.out.println("byteCount=" + offset);
            }

            String decoded = new String(
                    received.toByteArray(), StandardCharsets.UTF_8);

            System.out.println("utf16Length=" +
                    original.length());
            System.out.println("utf8RoundTrip=" +
                    original.equals(decoded));
            System.out.println("fileSizeMatches=" +
                    (Files.size(file) == bytes.length));
        } finally {
            Files.deleteIfExists(file);
            Files.deleteIfExists(root);
        }
    }
}
```

Run:

```bash
javac --release 17 -encoding UTF-8 Utf8BoundaryDemo.java
java Utf8BoundaryDemo
```

**Verified stdout:**

```text
byteCount=8
utf16Length=5
utf8RoundTrip=true
fileSizeMatches=true
```

The program prints booleans so output does not depend on terminal fonts/encodings when rendering emoji. Java escapes `\uD83D\uDE42\u00E9` produce the exact Unicode string in source. The buffer is only 3 bytes yet **loses no data** because bytes are reassembled prior to decoding.

## 23. Buffer Ownership with Multiple Concurrent Operations

Java `AsynchronousFileChannel` supports multiple outstanding operations and the channel can be shared across threads. However, per Java documentation:

- Read/write order and completion handler order **are not guaranteed** to match call order.
- `ByteBuffer`s used for I/O are unsafe when **the same buffer** participates in multiple concurrent operations.
- After initiating an operation, do not access or mutate the buffer until the operation completes.

**Anti-pattern:**

```java
ByteBuffer same = ByteBuffer.allocate(4096);
channel.read(same, 0L);
channel.read(same, 4096L);
```

Two outstanding reads into the same buffer can corrupt position and data. To run in parallel, use separate buffers and non-overlapping offsets.

### 23.1. Two separate buffers may still not be safe enough

If two writes use separate buffers yet both write at `offset=0`, the resulting file depends on ordering/concurrency. For correctness, partition offsets, serialize where needed, and publish only after key completions.

### 23.2. Timeout/cancellation does not immediately release a buffer

`Future.get(timeout)` throwing `TimeoutException` **does not mean I/O has stopped**. `Future.cancel` or close have their own semantics; work may still be executing in the provider. In all cases, do not return a buffer to a pool before knowing it can be safely reused.

### 23.3. CompletionHandler can run on an executor thread

Completion handlers are dispatched through the thread pool associated with the channel; code must avoid heavy blocking and delaying other completions. A separate executor/bounded worker queue can be used for business logic while bounding outstanding tasks.

## 24. Errors and Lifecycle States That Must Be Handled

| Situation | Exception / Symptom | Correct Action |
| --- | --- | --- |
| Negative file offset | `IllegalArgumentException` | Validate `>=0` |
| Read-only destination buffer | `IllegalArgumentException` | Use a writable buffer for read |
| Write called on `READ`-only channel | `NonWritableChannelException` | Open with proper mode and permissions |
| Read called on `WRITE`-only channel | `NonReadableChannelException` | Open with proper mode |
| Channel already closed | `ClosedChannelException` or stage-dependent failure | Manage lifecycle |
| Closed while I/O pending | `AsynchronousCloseException` when pending operation fails | Do not assume full success |
| I/O error in Future | `ExecutionException` with cause | Classify cause |
| Interrupted while waiting | `InterruptedException` | Restore interrupt flag when exiting per policy |
| Timed get expired | `TimeoutException` | Pending I/O may still run; do not reuse buffer |
| Handler failure | `CompletionHandler.failed` | Complete workflow exceptionally |
| Consecutive `n==0` | Zero-byte progress | Bounded retry/backoff/deadline |
| Read `-1` before N | EOF / truncated record | Report insufficient data |
| Filesystem lacks async channel support | `UnsupportedOperationException` on open | Check provider or fallback |
| File modified/truncated concurrently | Changing size/EOF results | Define snapshot/consistency policy |
| Multiple writers on same region | Overwrites, nondeterministic ordering | Serialize / partition offsets |
| Write beyond EOF | File grows; gap bytes unspecified | Initialize needed regions |

### 24.1. Error handling with Future

```java
try {
    int n = future.get();
    // Decide success only after inspecting n.
} catch (ExecutionException e) {
    Throwable cause = e.getCause();
    // Report I/O cause, do not fake n=0.
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    // Exit according to cancellation policy.
}
```

This is an illustrative snippet requiring `future` to be `Future<Integer>` and matching imports. If using timed `get`, add `TimeoutException` with an explicit policy.

### 24.2. CompletionHandler.failed is a mandatory error path

Do not merely log an error and still complete the `CompletableFuture` with success. The caller needs to know the workflow did not finish writing all data and whether the destination may contain partial bytes.

### 24.3. Completion timing does not prove durability

`Future.get` succeeding proves the operation completed at the API level; it **does not automatically guarantee data became an atomic/durable transaction on every device**. `AsynchronousFileChannel.force(metaData)` has semantics to push changes to storage per provider capability, yet does not turn multiple writes into a single transaction. When integrity and safe publishing are needed, design temp files, verification, fsync/force, and filesystem-contract moves.

## 25. Common Mistakes

1. **Calling `write` once and reporting full success.** Must loop until `!hasRemaining`.
2. **Calling `read` once and parsing the buffer as full.** Must use `n`/limit or read exact N.
3. **Advancing `fileOffset` by `buffer.capacity()`.** Must advance by actual `n`.
4. **Manually advancing `buffer.position` by `n`.** The channel already updates it upon completion.
5. **Flipping a newly wrapped buffer with no `put`.** Can cause `remaining=0`.
6. **Calling `clear` while unwritten bytes remain.** Loses data.
7. **Using `buffer.array()` to grab the full capacity.** May include stale bytes; direct buffers may lack a backing array.
8. **Treating `n==0` as EOF.** Read EOF is `-1`.
9. **Treating `-1` as a valid write result.** Write does not use an EOF sentinel.
10. **Reusing a buffer before Future/handler completes.** Data race / corruption.
11. **Treating timeout as successful cancellation.** Pending I/O may still be running.
12. **Using one ByteBuffer for two pending I/Os.** Buffer is unsafe for this.
13. **Writing two different buffers to the same offset without intending to overwrite.** Completion order is not guaranteed.
14. **Using `String.length` to advance file offsets.** Offsets are counted in bytes.
15. **Decoding each UTF-8 chunk independently.** Can split mid-multi-byte character.
16. **Assuming a read EOF means the file can never receive new bytes.** Writers can append.
17. **Writing past EOF and expecting the gap to be zero-filled.** Gap contents are unspecified by the API.
18. **Handling only callback `completed` and ignoring `failed`.** Workflow can hang or misreport.
19. **Closing the channel immediately after initiating a handler.** Pending I/O may fail.
20. **Assuming async is always faster than sync.** Benchmark actual workloads and providers.
21. **Leaving pending buffers/operations unbounded.** Risk of memory, file descriptor, and executor queue pressure.
22. **Not validating files opened/written.** Use temp files and proper options; avoid truncating user data.

## 26. Test Matrix

| Scenario | Expected Behavior | Do Not Hardcode |
| --- | --- | --- |
| ByteBuffer allocate(5) | pos 0 limit 5 capacity 5 | Backing array already contains file data |
| Put/flip/get/compact | Preserves unconsumed portion | Compact automatically writes to file |
| Forced two-phase write 3+7 | 10-byte file `ABCDEFGHIJ` | Provider naturally producing exact 3+7 partial writes |
| Read 9-byte file with 4-byte buffer | Total 9 bytes, EOF, matching contents | Each read always returns 4 bytes |
| Read 3-byte file into 5-byte buffer | Got 3, EOF before full | Automatically zero-padding 2 bytes |
| Empty-buffer read | May return 0, not EOF | 0 equivalent to -1 |
| Read at offset=size | `-1` when destination has remaining space | File cannot be appended to later |
| Handler write | Total 12 bytes, buffer drained | A single callback is always enough |
| Positional write offset 2 | `ABxyE`, size 5 | FileOffset auto-advancing after first write |
| Copy 20-byte file | bytesRead=20, bytesWritten=20 | Source file never changes in production |
| Negative read position | Rejected | Negative offset coerced to 0 |
| Read into read-only buffer | Rejected | Read-only buffer cannot be write source |
| Write into READ-only channel | Rejected | Channel auto-upgrading to WRITE |
| UTF-8 buffer(3) | Byte count 8, round-trip true | `String.length == byte count` |
| Concurrent writes | Independent buffers and regions as needed | Completion in submission order |
| Timeout | Caller did not receive result by deadline | Pending operation definitely cancelled |
| I/O error | Failure propagates | Faking n=0 and ignoring |
| Partial destination | Needs cleanup/publish policy | Write failure auto-rolling back |
| Provider support | API behavior per contract | Every OS returning the same progress count |

Programs use fixed ASCII or Unicode bytes, avoid printing temp filenames, and wait for completion before observing state. Thus, stdout shown here was verified on JDK/Windows; **no guarantee is made regarding timing, partial operation counts, or throughput across all providers**.

## 27. Exercises and Solutions

**Exercise 1.** Buffer capacity 10, put 6, flip, get 2, compact: pos/limit after each step? **Answer:** after put (6,10), flip (0,6), get 2 (2,6), compact (4,10).

**Exercise 2.** Does a buffer wrapping `"hello"` need flipping right before write? **No:** wrap is already ready for reading bytes out. Allocate+put does require flip.

**Exercise 3.** File offset=100, one write transfers 3 bytes. Next offset? **103**, do not add capacity.

**Exercise 4.** Writing a 6-byte buffer returns 2, 1, 3 successively: how many calls needed? **3**, adding actual `n` and stopping when `remaining == 0`.

**Exercise 5.** Want to read exactly 7 bytes; reads return 3, 2, 2: do you clear the buffer between the three reads? **No**, we are filling the same destination buffer.

**Exercise 6.** File has only 3 bytes left while record needs 5; next result is `-1`: what to return? **Truncated record/EOF**, do not report full success.

**Exercise 7.** Buffer remaining 0, read returns 0: is that EOF? **No**, read EOF sentinel is `-1`.

**Exercise 8.** Why can two writes at offset 0 overwrite each other? **No auto-advancing current file position**.

**Exercise 9.** Timeout in `Future.get`: may you clear the buffer immediately? **No**, the operation may still be pending.

**Exercise 10.** What must the handler do when result `n=3` yet 5 bytes remain in the buffer? **Advance offset +3 and initiate the next write** after prior completion; handle `failed` explicitly.

**Exercise 11.** Are two concurrent reads sharing one ByteBuffer safe? **No**, even though the channel is thread-safe.

**Exercise 12.** Are two separate buffers writing the same file region safe? **Final content is not guaranteed** unless ordering is coordinated.

**Exercise 13.** During copy, when a write transfers only 2 bytes of a 4-byte block, can you clear to read the next block? **No**, you must write the remaining two bytes first.

**Exercise 14.** Buffer holds `ABCDE`, `AB` has been consumed, want to append `FG` while keeping `CDE`: what to call? **compact**.

**Exercise 15.** Why not decode each UTF-8 chunk independently? **Multi-byte characters can be split across two chunks**.

**Exercise 16.** Is `String.length` the file offset byte count? **No**.

**Exercise 17.** `read(dst,-1L)`? **`IllegalArgumentException`**.

**Exercise 18.** Can `asReadOnlyBuffer` be used as a read destination? **No**. Can it be a write source? **Yes**, because the operation reads bytes from the buffer.

**Exercise 19.** Writing at an offset past EOF, is the gap guaranteed to be all zeros? **No**.

**Exercise 20.** Is EOF on a log file with an appending writer a permanent end? **No**, a tail/publish policy is required.

**Exercise 21.** Is Future write success an atomic durable transaction? **No**.

**Exercise 22.** Why not always use direct buffers for every file? **Allocation cost/lifecycle/performance depend on workload**; benchmark first.

**Exercise 23.** Does a 5-second timeout per operation cap an entire 100-operation copy at 5 seconds? **No**.

**Exercise 24.** Two outstanding operations write to the same region with only one buffer? What is needed? **Independent buffers and offset regions, plus order coordination**, rather than relying on channel thread safety.

**Exercise 25.** Write a test simulating a provider returning `n=2,1,3` for a 6-byte buffer. **Suggested solution:** extract offset/remaining update logic, use a fake adapter, and assert total 6 without relying on the OS producing real partial writes.

## 28. Project Usage Checklist

- [ ] Clearly define bytes to read: until EOF or exact N.
- [ ] File offset is `long`, always non-negative.
- [ ] Buffer position/limit are `int`; do not substitute capacity for `n`.
- [ ] `read` distinguishes `n>0`, `n==0`, and `n==-1`.
- [ ] `write` finishes only when `!src.hasRemaining()`.
- [ ] File offset advances by actual bytes transferred per operation.
- [ ] Do not manually advance `buffer.position` after operation completion.
- [ ] Do not clear/flip the buffer at the wrong time.
- [ ] Flip the buffer before consuming read bytes.
- [ ] When unconsumed bytes remain, consider `compact`.
- [ ] Do not use a buffer with pending I/O for another operation.
- [ ] Do not reuse a buffer immediately upon timed `get` timeout.
- [ ] Do not block heavily inside a completion handler.
- [ ] Implement both `completed` and `failed`.
- [ ] Handle `ExecutionException`/`InterruptedException`/`TimeoutException`.
- [ ] Concurrent reads/writes must have separate buffer and offset ownership.
- [ ] Do not assume completion order matches initiation order.
- [ ] Do not treat current EOF as preventing future appends.
- [ ] Do not decode UTF-8 per block if characters may be split.
- [ ] Do not use `String.length` as a byte count.
- [ ] Bound memory, retries, concurrency, and queues.
- [ ] Handle partial destination files if a write fails.
- [ ] Consider snapshots, integrity, `force`, and publishing when needed.
- [ ] Do not overwrite real files to run examples.
- [ ] Verify on the actual target provider/operating system.
- [ ] Keep API knowledge current; `Files.writeString`/`readString` are from Java 11, `CompletableFuture` from Java 8, anonymous diamond from Java 9, while core `AsynchronousFileChannel`/`ByteBuffer` APIs are from Java 7.

## 29. Official Documentation

- [Java SE 17 — `AsynchronousFileChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html): explicit position, partial reads/writes, Future/handler, buffer concurrency, close, force.
- [Java SE 17 — `AsynchronousByteChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/AsynchronousByteChannel.html): read/write buffer remaining, zero-progress, EOF semantics.
- [Java SE 17 — `ByteBuffer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html): byte buffer storage, allocate/wrap/direct, get/put.
- [Java SE 17 — `Buffer`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/Buffer.html): position, limit, capacity, flip/clear/compact.
- [Java SE 17 — `CompletionHandler`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/CompletionHandler.html): completed/failed.
- [Java SE 17 — `Future`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): waiting, cancellation, timeout.
- [Java SE 17 — `CharsetDecoder`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/charset/CharsetDecoder.html): handling multi-byte characters across boundaries.
- [Java SE 17 — `StandardOpenOption`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/file/StandardOpenOption.html): file open modes.
- [Java SE 17 — `FileChannel`](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/channels/FileChannel.html): contrasting synchronous channel position.

**Conclusion:** With `AsynchronousFileChannel`, **a completed I/O does not guarantee the buffer was fully read/written**. Handle actual `n`, advance the explicit file offset by `n`, let the buffer manage its own position, call `flip/clear/compact` in the right places, read until EOF or exact N as required, and loop writes until `!hasRemaining`. While I/O is pending, never mutate/recycle the buffer; when processing concurrently, coordinate offsets/ownership and errors. That is the foundation for preventing data loss and overwrites in asynchronous file I/O flows in modern Java.
