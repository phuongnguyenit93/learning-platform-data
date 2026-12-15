# Role of AsynchronousFileChannel in Java: Asynchronous File Reading and Writing

**Topic:** Java 7 — Asynchronous File Channels  
**Lesson:** Role of `AsynchronousFileChannel`  
**Practice Environment:** Java 17+; NIO.2 APIs in `java.nio.channels` and `java.nio.file`. Introduced in Java 7, `AsynchronousFileChannel` **remains a current API**, and all sample programs here use capabilities still applicable in modern Java.

## 1. Why Does Java Need AsynchronousFileChannel?

A file read/write task can take time: the filesystem must locate the data, bring data from the device or cache into RAM, write new data blocks, handle access permissions, and update metadata. In the **synchronous** style, the calling thread usually waits until the data transfer operation finishes:

```java
try (FileChannel channel =
        FileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(4096);
    int n = channel.read(buffer);
    // When read returns, the number of bytes read is already known.
}
```

This is an **illustrative snippet**, without the `path` declaration and imports. `FileChannel` has many strengths: a simple API, a current position, support for `transferTo/transferFrom`, memory mapping, and useful synchronous operations.

With `AsynchronousFileChannel`, the application **initiates a read/write operation**, receives an object representing a future result or registers a callback, and can then perform other work before the I/O completes:

```java
Future<Integer> pending = channel.read(buffer, 0L);
// Other work can be done; no need to wait immediately at the read call.
int transferred = pending.get();
```

This is a **snippet** requiring a channel, buffer, imports, and exception handling. `pending.get()` still **blocks the current thread** until the result is ready if it has not completed yet. Therefore, the asynchronous benefit appears most clearly when the design does not call `get()` immediately or has multiple overlapping tasks/I/O operations.

**Primary role of `AsynchronousFileChannel`**: to provide a **completion-based file I/O** API, where each read/write carries its own **file offset**, yields asynchronous results via `Future<Integer>` or `CompletionHandler<Integer,A>`, and supports multiple concurrent pending I/O operations. It decouples work scheduling from I/O completion time, **not a promise that every disk operation will be faster**.

### 1.1. Three common misconceptions

1. **Asynchronous ≠ faster hardware execution.** I/O still has finite latency and throughput; scheduling, executors, and overhead can even make small tasks slower than a simple API.
2. **Asynchronous ≠ no thread is ever blocked.** The implementation may use a thread pool to wait on or process I/O. JavaDoc states the channel is associated with a thread pool; how the OS executes it underneath is implementation-dependent.
3. **Asynchronous ≠ automatic ordering/atomicity.** Two pending operations may complete in a different order than initiated. When writing to overlapping regions, the application must define its own coordination policy.

### 1.2. Visualizing a workflow

```text
Application thread        AsynchronousFileChannel         File storage
        |                             |                           |
        |  read(buffer, offset)       |                           |
        |---------------------------->|---- read request -------->|
        |  Future / immediate return  |                           |
        |<----------------------------|                           |
        |  process other requests     |                           |
        |                             |<--- I/O completion -------|
        |  Future ready /             |                           |
        |  CompletionHandler runs     |                           |
        |<----------------------------|                           |
        |  process valid bytes        |                           |
```

This is a conceptual diagram; it **does not promise** that the channel must use native kernel async I/O or that callbacks run on a specific thread. According to JavaDoc, completion handlers are dispatched by the **thread pool associated with the channel**; a callback may sometimes execute directly if the call originates from a thread in that pool and the operation completes immediately.

## 2. API Components and Their Meanings

`AsynchronousFileChannel` is an abstract class implementing `AsynchronousChannel`, `Channel`, and `AutoCloseable`. Core APIs:

| API | Role | Synchronous or Asynchronous? |
| --- | --- | --- |
| `AsynchronousFileChannel.open(path, options...)` | Opens or creates a channel, selecting READ/WRITE and options | Opening the channel is a direct call; does not return a Future |
| `read(ByteBuffer dst, long position)` | Initiates a read from offset; returns `Future<Integer>` | Asynchronous in result |
| `read(dst, position, attachment, handler)` | Initiates a read and invokes handler on completion/error | Asynchronous in result |
| `write(ByteBuffer src, long position)` | Initiates a write from offset; returns `Future<Integer>` | Asynchronous in result |
| `write(src, position, attachment, handler)` | Initiates a write and invokes handler on completion/error | Asynchronous in result |
| `lock()` / `lock(position,size,shared)` | Requests a lock on a file region; returns `Future<FileLock>` | Asynchronous |
| `lock(..., handler)` | Acquires a lock and notifies via callback | Asynchronous |
| `tryLock(...)` | Attempts to acquire a lock immediately; may return `null` | Does not wait for another lock to release |
| `size()` | Gets current file length | Direct call; may perform I/O |
| `truncate(size)` | Truncates the file if needed | Direct call |
| `force(metaData)` | Requests flushing updates to storage per contract | Direct call; may take time |
| `isOpen()` / `close()` | Inspects/releases channel lifecycle ownership | Direct call; closing can affect pending I/O |

**Distinctive feature:** `AsynchronousFileChannel` **does not have a shared "current file position"**. Every read/write takes its own `long position`. This is a fundamental difference from the sequential read/write style of `FileChannel`.

### 2.1. Offset is a byte position, not a character index

`position = 0L` starts at the first byte. `position = 5L` starts at byte offset 5. In UTF-8, a single Unicode character can occupy multiple bytes; do not use String character indices as offsets when writing files with variable-length encodings.

In practical code, to turn text into a byte array for writing, use `text.getBytes(StandardCharsets.UTF_8)`. When reading, feed received bytes into an appropriate decoder, avoiding assuming a chunk always ends cleanly on a UTF-8 character boundary.

**Do not pass a negative offset:** the API may throw `IllegalArgumentException` immediately at call initiation, before any `Future` is returned. When reading at or past EOF, the result of `Future.get()` or the callback may be **`-1`**, not always 0.

## 3. Opening a Channel and Resource Lifecycle

Simplest option:

```java
try (AsynchronousFileChannel ch =
        AsynchronousFileChannel.open(
            path, StandardOpenOption.READ)) {
    // Perform I/O operations, wait/record results before leaving scope.
}
```

This is a **snippet**. Common options:

| StandardOpenOption | Meaning |
| --- | --- |
| `READ` | Open for read operations |
| `WRITE` | Open for write operations |
| `CREATE_NEW` | Create a new file; fail if the entry already exists |
| `CREATE` | Create if it does not exist; open if it already exists |
| `TRUNCATE_EXISTING` | Truncate existing file when opening for write |
| `DELETE_ON_CLOSE` | Request deletion on close on a best-effort basis |
| `SYNC` / `DSYNC` | Alter update synchronization policy per provider capabilities |

**Do not use `APPEND` as a default option for `AsynchronousFileChannel`**: the API focuses on **positional writes**, with no shared cursor to append sequentially. Standard options listed in the class documentation do not include `APPEND` among guaranteed options; if safe appending across multiple writers is needed, you must design offset allocation/transactions or use an appropriate abstraction.

A file path belongs to a specific filesystem provider. Do not assume `AsynchronousFileChannel.open` supports every provider (such as ZIPFS or virtual filesystems); `UnsupportedOperationException` can occur. In the sample programs, we use the OS default filesystem.

**Resource management:**

- Close the channel with `try-with-resources`.
- **Do not close** the channel immediately after initiating I/O if you still expect it to succeed.
- In tests, use `Future.get(timeout)` or `CountDownLatch.await(timeout)` to confirm I/O completion before scope ends.
- If using a custom executor, close the channel first, then shut down the executor in a controlled manner.
- Do not rely on `isOpen()` as a guarantee that the next I/O will succeed: another thread can close it right after the check.
- For errors in callbacks, propagate errors to the appropriate state/future/log; do not merely throw an exception on the callback thread and leave the caller falsely believing everything succeeded.

## 4. Future<Integer>: Starting a Read and Receiving the Result Later

A Future-based read:

```java
Future<Integer> pending = channel.read(buffer, offset);
int n = pending.get(5, TimeUnit.SECONDS);
```

This is a snippet. `read` may return a Future **before bytes are ready**; `get` waits up to the requested deadline. Outcomes to handle:

- `n > 0`: `n` bytes were transferred into the buffer; advance offset by `n`.
- `n == 0`: no bytes were transferred on that attempt; should not be treated as file completion.
- `n == -1`: EOF at the offset used at the time of the read.
- `get` throws `TimeoutException`: waiting for the result timed out; **do not assume the underlying I/O was cancelled**.
- `get` throws `ExecutionException`: the operation completed with an error; inspect `getCause()`.
- `get` throws `InterruptedException`: the waiting thread was interrupted; preserve the application's interrupt policy.

### 4.1. Runnable example: reading with Future at a specific offset

Save as `AsyncFutureReadDemo.java`:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.file.*;
import java.util.concurrent.*;
public class AsyncFutureReadDemo {
  public static void main(String[] args) throws Exception {
    Path path=Files.createTempFile("async-read-", ".txt");
    try {
      Files.writeString(path,"HELLO-ASYNC",StandardCharsets.UTF_8);
      try(AsynchronousFileChannel channel=AsynchronousFileChannel.open(path,StandardOpenOption.READ)){
        ByteBuffer bytes=ByteBuffer.allocate(11);
        int total=0;
        while(bytes.hasRemaining()){
          Future<Integer> result=channel.read(bytes,total);
          int n=result.get(5,TimeUnit.SECONDS);
          if(n<0) throw new IOException("Unexpected EOF");
          total+=n;
        }
        bytes.flip();
        System.out.println("bytes="+total);
        System.out.println("text="+StandardCharsets.UTF_8.decode(bytes));
      }
    }finally{Files.deleteIfExists(path);}
  }
}
```

Compile and run on JDK 17+:

```bash
javac -encoding UTF-8 -Xlint:all AsyncFutureReadDemo.java
java AsyncFutureReadDemo
```

**Verified stdout:**

```text
bytes=11
text=HELLO-ASYNC
```

The program uses a temporary file with an **11-byte ASCII** string, so byte counting is deterministic across operating systems. The `while(bytes.hasRemaining())` loop avoids assuming a single `read` always fills the buffer.

**Points to note:**

- `ByteBuffer.allocate(11)` creates a buffer with `position=0`, `limit=11`.
- `channel.read(bytes,total)` initiates a read from file position `total`.
- `get(5,SECONDS)` is only used to demonstrate the result and bring the demo to a deterministic state; an application that does not want to block the thread should use a callback or interleave other work.
- `bytes.flip()` switches the buffer from **writing bytes into the buffer** to **reading bytes out of the buffer**.
- `StandardCharsets.UTF_8.decode(bytes)` in the demo uses complete ASCII/UTF-8 data; for chunks containing multi-byte Unicode, a stateful decoder is needed if characters can split across chunk boundaries.
- The temporary file is deleted in `finally` after closing the channel.

If you want to read a file of arbitrary length, you cannot allocate a buffer equal to a `length` read from metadata and trust the file won't change. You should stream/chunk and handle EOF, size limits, concurrent changes, and partial results.

## 5. Future<Integer> for Writes: Advance Offset by Bytes Written

`write(ByteBuffer, position)` returns a `Future<Integer>`. The bytes transferred in **that write** may be fewer than the remaining buffer bytes. Common mistake:

```java
channel.write(buffer, 0L);
channel.close(); // Wrong: Future not awaited, result may not be written.
```

This snippet illustrates an **unsafe** pattern. Another bug is calling `channel.write(buffer, 0L)` multiple times without advancing the offset: bytes may overwrite the same file region.

Correct pattern in principle:

```java
long position = 0L;
while (buffer.hasRemaining()) {
    int n = channel.write(buffer, position).get();
    if (n <= 0) {
        throw new IOException("Write made no progress");
    }
    position += n;
}
```

This is a snippet in a method permitting checked exceptions. In production, handle timeouts, interruption, file growth, quotas, and deadlines; do not let `get()` wait indefinitely.

### 5.1. Runnable example: creating a file and writing the full buffer

Save as `AsyncFutureWriteDemo.java`:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.file.*;
import java.util.concurrent.TimeUnit;
public class AsyncFutureWriteDemo {
  public static void main(String[] args)throws Exception{
    Path dir=Files.createTempDirectory("async-write-");
    Path path=dir.resolve("result.txt");
    try{
      long position=0;
      try(AsynchronousFileChannel channel=AsynchronousFileChannel.open(
              path,StandardOpenOption.CREATE_NEW,StandardOpenOption.WRITE)){
        ByteBuffer source=ByteBuffer.wrap("HELLO".getBytes(StandardCharsets.UTF_8));
        while(source.hasRemaining()){
          int n=channel.write(source,position).get(5,TimeUnit.SECONDS);
          if(n<=0)throw new IOException("No write progress");
          position+=n;
        }
        channel.force(false);
      }
      System.out.println("written="+position);
      System.out.println("readback="+Files.readString(path,StandardCharsets.UTF_8));
    }finally{
      Files.deleteIfExists(path);
      Files.deleteIfExists(dir);
    }
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncFutureWriteDemo.java
java AsyncFutureWriteDemo
```

**Verified stdout:**

```text
written=5
readback=HELLO
```

Explanation:

1. `CREATE_NEW` uses a new file name in a temporary directory; if the file already exists, the operation fails rather than overwriting unintentionally.
2. The buffer contains five UTF-8 ASCII bytes.
3. Each `write` writes from the **current position**, and position increases by the **actual bytes completed**.
4. `force(false)` is called **after** all write Futures have completed. `force` is a direct call and may block; passing `false` prioritizes ensuring content updates rather than all metadata, per contract for local devices.
5. The channel closes before reading back with `Files.readString`.
6. Data is verified and safely cleaned up.

**Do not assume `force(false)` guarantees permanent immutability:** on network storage, JavaDoc does not offer the same guarantees as local storage; power loss, controller caches, replication, and filesystem semantics still matter. `force` also does not automatically turn multiple files into a single transaction.

## 6. CompletionHandler: Handling Results Without Calling get()

`AsynchronousFileChannel` provides overloads:

```java
<A> void read(
        ByteBuffer dst, long position,
        A attachment, CompletionHandler<Integer, ? super A> handler);

<A> void write(
        ByteBuffer src, long position,
        A attachment, CompletionHandler<Integer, ? super A> handler);
```

These are illustrative signatures of the two overloads; `A` is the **attachment** type you send along with the request and receive back in `completed` or `failed`.

The `CompletionHandler<V,A>` interface has:

- `completed(V result, A attachment)`: invoked when I/O completes successfully.
- `failed(Throwable exc, A attachment)`: invoked if the operation fails.

A callback should be **fast**: update state, complete a promise/future, or enqueue heavy work onto an appropriate executor. If you parse a large file or wait on a database directly inside the callback, you can occupy threads used to dispatch I/O completions.

### 6.1. Runnable example: callback reading and signaling completion

Save as `AsyncCompletionHandlerDemo.java`:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.*;
import java.nio.file.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;
public class AsyncCompletionHandlerDemo {
  public static void main(String[] args)throws Exception{
    Path path=Files.createTempFile("async-handler-", ".txt");
    try{
      Files.writeString(path,"CALLBACK",StandardCharsets.UTF_8);
      try(AsynchronousFileChannel channel=AsynchronousFileChannel.open(path,StandardOpenOption.READ)){
        ByteBuffer buffer=ByteBuffer.allocate(8);
        CountDownLatch done=new CountDownLatch(1);
        AtomicReference<Throwable> error=new AtomicReference<>();
        CompletionHandler<Integer,Long> handler=new CompletionHandler<>(){
          public void completed(Integer n,Long offset){
            if(n<0){error.set(new IOException("Unexpected EOF"));done.countDown();return;}
            long next=offset+n;
            if(buffer.hasRemaining())channel.read(buffer,next,next,this);
            else done.countDown();
          }
          public void failed(Throwable failure,Long offset){
            error.set(failure);
            done.countDown();
          }
        };
        channel.read(buffer,0L,0L,handler);
        if(!done.await(5,TimeUnit.SECONDS))throw new IOException("Timeout");
        if(error.get()!=null)throw new IOException("Read failure",error.get());
        int count=buffer.position();
        buffer.flip();
        System.out.println("bytes="+count);
        System.out.println("text="+StandardCharsets.UTF_8.decode(buffer));
      }
    }finally{Files.deleteIfExists(path);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncCompletionHandlerDemo.java
java AsyncCompletionHandlerDemo
```

**Verified stdout:**

```text
bytes=8
text=CALLBACK
```

**Role of each part:**

- `handler` receives `Integer n`, the byte count of the **just-completed read**.
- `Long offset` is the **attachment** describing the start position of the read; the callback computes `next=offset+n` to continue if the buffer still has room.
- `AtomicReference<Throwable>` safely holds errors across threads.
- `CountDownLatch` synchronizes the `main` thread with the callback so the buffer is read **only after all demo I/O finishes**.
- `channel.read(..., this)` from the callback issues the next read. Do not share that buffer with another read/write running in parallel.
- `CountDownLatch.await(5,SECONDS)` in the test program is only for deterministic stdout. This is not a full production event-driven loop.

**Note on `n==0`:** the demo continues requesting reads and suits a local temp file; on filesystems with special conditions, design retry limits/deadlines to avoid excessive looping. For live data files that another writer might modify, you need policies to detect EOF, partial changes, and file replacement events.

### 6.2. Attachment differs from the I/O result

`attachment` is **not** the byte count read or OS-generated data. It is application data attached to each operation, such as:

- Request ID needed by the callback.
- File position/offset being processed.
- State object for a multi-chunk operation.
- Correlation ID / trace context.
- Reference to a queue or lifecycle-managed promise.

If you pass a mutable object as an attachment and share it across multiple callbacks, proper synchronization is required. `CompletionHandler` alone does not make a mutable object thread-safe.

## 7. No Current Position: Multiple Reads at Independent Offsets

Unlike sequential reading on a `FileChannel` that can rely on a shared cursor, `AsynchronousFileChannel` **requires a separate offset for each read/write**. This fits processing multiple independent file segments, such as a block from the start of the file and another block in the middle.

**Practical benefits:**

- A scheduler can issue multiple read requests for different ranges.
- Buffers and offsets are bound per request; no contention on a current position.
- Easy to partition chunked work when file size/version is known.
- **Must not** assume two requests will complete in submission order or faster than a single sequential read.

**Limitations:** multiple overlapping writes to the same range can make final contents unpredictable. Avoid overlaps or coordinate via transactions, partitioning/ownership, or explicit synchronization.

### 7.1. Runnable example: two pending reads at two offsets

Save as `AsyncPositionalReadsDemo.java`:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.file.*;
import java.util.concurrent.*;
public class AsyncPositionalReadsDemo {
  static void complete(AsynchronousFileChannel channel,ByteBuffer buffer,
                       long start,Future<Integer> first)throws Exception {
    long position=start;
    int n=first.get(5,TimeUnit.SECONDS);
    if(n<0)throw new IOException("Unexpected EOF");
    position+=n;
    while(buffer.hasRemaining()){
      n=channel.read(buffer,position).get(5,TimeUnit.SECONDS);
      if(n<0)throw new IOException("Unexpected EOF");
      position+=n;
    }
  }
  public static void main(String[] args)throws Exception {
    Path file=Files.createTempFile("async-offset-", ".txt");
    try{
      Files.writeString(file,"ABCDEFGHIJ",StandardCharsets.UTF_8);
      try(AsynchronousFileChannel channel=AsynchronousFileChannel.open(file,StandardOpenOption.READ)){
        ByteBuffer first=ByteBuffer.allocate(5);
        ByteBuffer second=ByteBuffer.allocate(5);
        Future<Integer> pendingFirst=channel.read(first,0L);
        Future<Integer> pendingSecond=channel.read(second,5L);
        complete(channel,first,0L,pendingFirst);
        complete(channel,second,5L,pendingSecond);
        first.flip();second.flip();
        System.out.println("first="+StandardCharsets.UTF_8.decode(first));
        System.out.println("second="+StandardCharsets.UTF_8.decode(second));
        System.out.println("both-positions-independent=true");
      }
    }finally{Files.deleteIfExists(file);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncPositionalReadsDemo.java
java AsyncPositionalReadsDemo
```

**Verified stdout:**

```text
first=ABCDE
second=FGHIJ
both-positions-independent=true
```

The first two `channel.read` calls are initiated back-to-back, **before** the program calls `get` on the first one. That creates two potentially overlapping pending operations. Each operation uses its **own buffer** and offset `0` or `5`.

The `complete` method takes the first Future and **reads any remaining bytes** if a single read does not fill the buffer. Because the demo file has ten fixed bytes, both halves read completely.

Do not infer from stdout printing `ABCDE` before `FGHIJ` that I/O at offset 0 always completes before offset 5. **Print order is chosen by the main thread**, not a completion order guaranteed by the API.

## 8. ByteBuffer and Risks While I/O Is Pending

`ByteBuffer` is the interface between the I/O channel and in-memory data. It has:

- **`capacity`:** total bytes it can hold.
- **`position`:** index of the next byte to read/write in the buffer.
- **`limit`:** current limit for buffer operations.
- **`remaining()`:** bytes between position and limit.

For **reading** into a buffer:

1. Allocate a buffer with appropriate capacity.
2. Call `channel.read(buffer, fileOffset)`.
3. **Wait for completion** via Future or callback before reading/modifying the buffer.
4. If `n > 0`, buffer position reflects received bytes.
5. `flip()` the buffer so the consumer can read bytes.
6. `clear()`/`compact()` according to the strategy for subsequent chunks.

For **writing** from a buffer:

1. Put data into the buffer and `flip()` if populated via `put(...)`.
2. Call `channel.write(buffer, fileOffset)`.
3. While I/O is pending, **do not modify** the buffer or share it with another operation.
4. Upon completion, advance file offset by the exact **`n` actual bytes**; if `buffer.hasRemaining()`, schedule the next write.
5. Only reuse the buffer after completion and after required data has been consumed.

**Warning:** `ByteBuffer` is not inherently thread-safe. The fact that the channel permits multiple pending I/O operations **does not mean you may concurrently use the same `ByteBuffer`** across multiple requests. JavaDoc explicitly states that buffers should not be accessed until the operation completes; results are undefined if a buffer is modified while I/O is pending.

### 8.1. Choosing between heap and direct buffers

`ByteBuffer.allocate(size)` creates a heap buffer. `ByteBuffer.allocateDirect(size)` creates a direct buffer that some I/O implementations can use more efficiently. **There is no guarantee** direct buffers are always faster; allocation, GC pressure, memory ownership, buffer reuse, and OS/provider all play a role.

In small programs, use heap buffers for simplicity. For high-throughput pipelines, run real benchmarks with corresponding buffer sizes, concurrency, and file sizes instead of assuming direct buffers are mandatory.

### 8.2. Multiple chunks and EOF

Do not assume a single `read` fills the buffer. For large files, perform reads with advancing offsets until EOF is encountered. For multi-byte charsets, handle decode boundaries; if content is binary, preserve raw bytes.

### 8.3. Runnable example: reading a file in multiple chunks

Save as `AsyncChunkedReadDemo.java`:

```java
import java.io.ByteArrayOutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.file.*;
import java.util.Arrays;
import java.util.concurrent.TimeUnit;
public class AsyncChunkedReadDemo {
  public static void main(String[] args)throws Exception{
    Path file=Files.createTempFile("async-chunks-", ".bin");
    byte[] original="0123456789".repeat(250).getBytes(StandardCharsets.UTF_8);
    try{
      Files.write(file,original);
      ByteArrayOutputStream result=new ByteArrayOutputStream();
      int requests=0;
      try(AsynchronousFileChannel channel=AsynchronousFileChannel.open(file,StandardOpenOption.READ)){
        ByteBuffer buffer=ByteBuffer.allocate(31);
        long position=0;
        while(true){
          buffer.clear();
          int n=channel.read(buffer,position).get(5,TimeUnit.SECONDS);
          requests++;
          if(n<0)break;
          if(n==0)continue;
          position+=n;
          buffer.flip();
          byte[] chunk=new byte[buffer.remaining()];
          buffer.get(chunk);
          result.write(chunk);
        }
      }
      System.out.println("bytes="+result.size());
      System.out.println("multiple-requests="+(requests>1));
      System.out.println("data-matches="+Arrays.equals(original,result.toByteArray()));
    }finally{Files.deleteIfExists(file);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncChunkedReadDemo.java
java AsyncChunkedReadDemo
```

**Verified stdout:**

```text
bytes=2500
multiple-requests=true
data-matches=true
```

The demo creates 2,500 ASCII bytes and reads using a 31-byte buffer, requiring multiple reads. The `get` calls in the loop **synchronize at completion**, while each I/O operation is issued through the asynchronous API.

**Do not copy `ByteArrayOutputStream` verbatim for multi-GiB files**: it accumulates the entire file in RAM, which fits a 2,500-byte demo. For large files, stream chunks into a parser, checksum, sink, or backpressure-aware pipeline. For untrusted sources, enforce byte quotas and processing time limits.

## 9. Thread Pools and Executors: Managing Completion Dispatch

Every `AsynchronousFileChannel` is associated with a thread pool to process events and dispatch completion handlers. When no executor is supplied, it uses an **implementation-dependent default thread pool**, which may be shared across channels.

An overload allows specifying an executor:

```java
AsynchronousFileChannel ch = AsynchronousFileChannel.open(
        file,
        Set.of(StandardOpenOption.READ),
        executor);
```

This is a **snippet**: `executor` is an `ExecutorService` and requires imports. Creating a custom executor is valuable when you want **control over resources** and shutdown responsibility; it is not automatically the best default for every use case.

Per JavaDoc, an executor used for a file channel should support an unbounded queue as required by how the executor processes I/O events, and must not execute tasks directly on the `execute` caller thread. Executor configuration must respect the **implementation-specific nature of I/O tasks**. Do not use `CallerRunsPolicy` and assume it has no effect on semantics; do not shut down the executor **while the channel is still open**, because behavior in that case is unspecified.

**Practical rule:** if using a custom pool, create the pool first, open the channel with the pool, wait for needed operations to complete, close the channel, and only then shut down the pool. Do not create a new pool per byte or per small read.

### 9.1. Runnable example: callback with custom executor

Save as `AsyncExecutorDemo.java`:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.nio.channels.*;
import java.nio.file.*;
import java.util.Set;
import java.util.concurrent.*;
public class AsyncExecutorDemo {
  public static void main(String[] args)throws Exception{
    Path file=Files.createTempFile("async-executor-", ".txt");
    ExecutorService pool=Executors.newFixedThreadPool(2);
    try{
      Files.writeString(file,"Z",StandardCharsets.UTF_8);
      try(AsynchronousFileChannel channel=AsynchronousFileChannel.open(
              file,Set.of(StandardOpenOption.READ),pool)){
        ByteBuffer target=ByteBuffer.allocate(1);
        CompletableFuture<String> done=new CompletableFuture<>();
        CompletionHandler<Integer,String> handler=new CompletionHandler<>(){
          public void completed(Integer n,String tag){
            if(n<0){done.completeExceptionally(new IOException("EOF"));return;}
            if(n==0){channel.read(target,0L,tag,this);return;}
            target.flip();
            done.complete(tag+":"+StandardCharsets.UTF_8.decode(target));
          }
          public void failed(Throwable error,String tag){
            done.completeExceptionally(error);
          }
        };
        channel.read(target,0L,"file",handler);
        System.out.println("callback="+done.get(5,TimeUnit.SECONDS));
      }
    }finally{
      pool.shutdown();
      if(!pool.awaitTermination(5,TimeUnit.SECONDS))pool.shutdownNow();
      Files.deleteIfExists(file);
    }
    System.out.println("pool-shutdown="+pool.isShutdown());
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncExecutorDemo.java
java AsyncExecutorDemo
```

**Verified stdout:**

```text
callback=file:Z
pool-shutdown=true
```

Meaning:

- `Executors.newFixedThreadPool(2)` creates a pool with a queue serving tasks under standard implementation behavior.
- `Set.of(StandardOpenOption.READ)` specifies the channel's read mode.
- The callback completes `CompletableFuture<String>` so the demo can await the result and test stdout.
- `attachment` is `"file"`, used as a correlation tag.
- The file contains **one byte**; if read returns 0, the handler retries. On normal filesystems, read receives 1 byte.
- The channel closes **before** the executor shuts down, and the temporary file is deleted afterward.

**Warning:** `CompletableFuture` in the example is an application-built bridge. `AsynchronousFileChannel` **has no standard overload directly returning `CompletableFuture`**; the channel's default Future is `Future<Integer>`. In production designs, manage cancellation, timeouts, error states, and close ownership explicitly.

### 9.2. Pool size does not equate to actual parallel I/O count

Setting a pool size of 32 does not guarantee 32 simultaneous disk reads. The environment has device bandwidth limits, filesystem locks, OS queue depth, storage locality, and executor mechanics. Too much concurrent I/O can even cause thrashing and higher latency.

Metrics to measure:

- Throughput bytes/s, operations/s per workload type.
- P50/P95/P99 latency, queue wait, timeout rate.
- Number of pending requests and total retained buffer size.
- Thread count / CPU / RAM, direct memory.
- File handle count, open channels, and OS limits.
- Error rate: access denied, closed channel, quota, I/O exception.
- Differences among local SSD, HDD, mounted network FS, and virtualized storage.

**Do not schedule an unbounded new request every time a callback returns 0** in production. Enforce deadlines/backoff and proper backpressure.

## 10. File Locks: AsynchronousFileChannel Is Not Just for Read/Write

Besides read/write, the channel provides file-region locking APIs:

- `lock()`: begins acquiring an **exclusive lock** and returns `Future<FileLock>`.
- `lock(position,size,shared)`: acquires a lock for a specified region.
- `lock(attachment,handler)` and other overloads: report result via completion handler.
- `tryLock()`/`tryLock(...)`: attempts immediately; may return `null` if held by another process.
- `FileLock.release()`: releases an acquired lock.
- Closing the channel may cause the lock to be released per contract/provider.

**Locks are not an absolute business-rule mechanism.** On some environments, locks may be advisory; another process not following the locking protocol may not be restricted as expected. Do not use file locks as a substitute for authorization, database transactions, or data validation.

### 10.1. Runnable example: acquiring and releasing an exclusive lock

Save as `AsyncFileLockDemo.java`:

```java
import java.nio.channels.AsynchronousFileChannel;
import java.nio.channels.FileLock;
import java.nio.file.*;
import java.util.concurrent.TimeUnit;
public class AsyncFileLockDemo {
  public static void main(String[] args)throws Exception {
    Path file=Files.createTempFile("async-lock-", ".bin");
    try{
      try(AsynchronousFileChannel channel=AsynchronousFileChannel.open(
              file,StandardOpenOption.READ,StandardOpenOption.WRITE)){
        FileLock lock=channel.lock().get(5,TimeUnit.SECONDS);
        System.out.println("acquired="+lock.isValid());
        lock.release();
        System.out.println("released="+!lock.isValid());
      }
    }finally{Files.deleteIfExists(file);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncFileLockDemo.java
java AsyncFileLockDemo
```

**Verified stdout on a filesystem supporting file locks:**

```text
acquired=true
released=true
```

This is a new temporary file owned solely by the demo process, so no contention occurs. On filesystems/providers that do not support the requested lock semantics, the operation may fail: a portable test should not automatically report a "Java bug", but check features/permissions and report the proper exception type.

**`OverlappingFileLockException`** can occur if a region is already locked or has a pending lock request by the same JVM per contract. If you want two workers writing different regions, region locks must also be defined rather than acquiring a whole-file exclusive lock for every request.

## 11. size(), truncate(), and force() Are Not Future-Returning APIs

The class name `AsynchronousFileChannel` **does not make every method asynchronous**:

```java
long length = channel.size();
channel.truncate(100L);
channel.force(true);
```

This is a snippet; `channel` must be open, `truncate` requires a writable channel, and `force` can take time. These calls do not return a Future. `size()` is the state **at the moment of observation**, which may change afterward if another writer is active.

- `size()`: useful for planning chunks, not an immutable snapshot.
- `truncate(long newSize)`: shrinks the file when `newSize` is less than size; not an operation to automatically extend to a larger size.
- `force(boolean metadata)`: requests flushing updates per contract; local storage has guarantees described in JavaDoc, whereas remote storage does not share the same guarantees.
- `tryLock()` is an operation that returns/throws immediately, **not** waiting asynchronously like `lock()`.

Be careful with **outstanding writes**: if you call `force` before Futures complete, do not assume uncompleted writes have been forced. Design an explicit commit sequence: complete writes -> force (if policy requires) -> close -> publish result.

**Extending a file by writing at an offset past EOF** is supported per contract, but bytes in the "gap" between the previous EOF and the newly written region have **unspecified values**. Do not rely on them being zero across every provider if a deterministic data format is required.

## 12. Errors Commonly Occur at Two Different Times

Some errors are detected **immediately when calling** `read/write`; other I/O errors are reported when the operation **completes asynchronously**.

| Situation | Where the Error May Appear |
| --- | --- |
| `position < 0` | `IllegalArgumentException` at `read/write` call time |
| `read` into a read-only buffer | `IllegalArgumentException` at call time |
| `read` on a WRITE-only channel | `NonReadableChannelException` |
| `write` on a READ-only channel | `NonWritableChannelException` |
| File deleted, permission lost, or I/O error after request created | `Future.get()` may throw `ExecutionException` with cause; or `handler.failed(Throwable,attachment)` |
| Wait timeout | `Future.get(timeout,unit)` throws `TimeoutException` |
| Waiting thread interrupted | `InterruptedException` |
| Future cancelled | `CancellationException` when retrieving result, per Future state |
| Channel closed while operation pending | May receive `AsynchronousCloseException`; inspect error details |
| Async channel/open option unsupported | `UnsupportedOperationException` at open time per provider |

**Do not treat `Future.get()` throwing `ExecutionException` as the root cause.** Inspect `getCause()`, e.g., `IOException`. In callbacks, handle `failed` and update business state rather than logging and leaving a pending job hanging forever.

### 12.1. Runnable example: negative offset and non-writable mode errors

Save as `AsyncArgumentValidationDemo.java`:

```java
import java.nio.ByteBuffer;
import java.nio.channels.AsynchronousFileChannel;
import java.nio.channels.NonWritableChannelException;
import java.nio.file.*;
public class AsyncArgumentValidationDemo {
  public static void main(String[] args)throws Exception{
    Path file=Files.createTempFile("async-args-", ".txt");
    try{
      Files.writeString(file,"X");
      try(AsynchronousFileChannel channel=AsynchronousFileChannel.open(
              file,StandardOpenOption.READ)){
        try{
          channel.read(ByteBuffer.allocate(1),-1L);
          System.out.println("negative-rejected=false");
        }catch(IllegalArgumentException ex){
          System.out.println("negative-rejected=true");
        }
        try{
          channel.write(ByteBuffer.wrap(new byte[]{1}),0L);
          System.out.println("write-rejected=false");
        }catch(NonWritableChannelException ex){
          System.out.println("write-rejected=true");
        }
      }
    }finally{Files.deleteIfExists(file);}
  }
}
```

```bash
javac -encoding UTF-8 -Xlint:all AsyncArgumentValidationDemo.java
java AsyncArgumentValidationDemo
```

**Verified stdout:**

```text
negative-rejected=true
write-rejected=true
```

Both errors above were detected **immediately at operation call time** in the test environment, without waiting for `Future.get()`. This demonstrates that `AsynchronousFileChannel` does not defer all errors to callbacks.

**Do not catch a generic `RuntimeException` and treat it as "I/O not ready yet".** `IllegalArgumentException` and `NonWritableChannelException` typically indicate a precondition bug or channel open configuration error; retrying without fixing the bug accomplishes nothing.

## 13. Timeouts, Cancellation, and Closing a Channel While I/O Is Pending

When a worker calls `Future.get(5, SECONDS)` and receives `TimeoutException`, only the **wait** has expired. You cannot conclude that the I/O operation has finished. You need a policy:

1. Track the Future and keep the `ByteBuffer` valid until the operation genuinely ends/cleanup is guaranteed.
2. If deciding to cancel, understand that `Future.cancel(...)` has implementation semantics/caveats; do not automatically reuse the buffer immediately just because cancellation was requested.
3. If closing the channel to shut down, outstanding operations may fail with `AsynchronousCloseException` per contract.
4. When stopping a service, prevent new requests, coordinate pending tasks, and close in a step with clear ownership.
5. Ensure callbacks/workers do not use the buffer or channel after the owner has improperly released resources.

### 13.1. Do not schedule a close too early

Lifecycle mistake:

```java
Future<Integer> pending;
try (AsynchronousFileChannel channel =
        AsynchronousFileChannel.open(file, StandardOpenOption.READ)) {
    pending = channel.read(buffer, 0L);
}
// channel is already closed, while pending is not guaranteed finished.
int n = pending.get();
```

This snippet illustrates an error, not a runnable program. Solution: wait for operations to complete **within the scope where the channel remains open**, or explicitly hand channel ownership to a lifecycle manager until callbacks/processing finish.

**Do not assume sleeping a few milliseconds before closing is enough.** I/O delays have no fixed upper bound, especially with network storage, HDDs, system load, or device errors.

### 13.2. InterruptedException and boundary handling

If code catches `InterruptedException` while waiting:

```java
try {
    return pending.get(timeout, unit);
} catch (InterruptedException ex) {
    Thread.currentThread().interrupt();
    throw ex;
}
```

This snippet applies at boundaries with appropriate checked exceptions. Restore the interrupt flag when propagating/rethrowing the error, and ensure pending channels/buffers are cleaned up/closed according to policy. Do not swallow interrupts and loop forever just to keep processing.

### 13.3. Which thread may invoke the callback?

JavaDoc guarantees that completion handlers run on a thread in the pool associated with the channel; if I/O completes immediately and the initiating thread also belongs to the pool, the callback **may** execute directly on the initiating thread. Therefore:

- Do not rely on callbacks always running on "a new background thread".
- Do not rely on completion handler order matching initiation call order.
- Do not directly manipulate UI-thread-only objects from a callback if the framework requires a dedicated event thread.
- Do not make long blocking calls inside a callback when work can be enqueued to a separate worker.
- Have the callback handle failures explicitly and finalize request state exactly once.

## 14. Concurrent Reads/Writes: Thread Safety Does Not Mean Data Safety

Per JavaDoc, the channel is **safe for use by multiple concurrent threads**. This means the channel implementation provides thread-safety guarantees for its methods; it does **not** mean:

- Shared `ByteBuffer`s used by operations are thread-safe.
- Two overlapping writes produce final content in a defined order.
- A running read sees a consistent snapshot if a writer modifies the same region.
- File size or attributes remain unchanged between calls.
- When one callback completes, another callback has already run prior to it.
- You can close the channel at any time and still guarantee all outstanding operations succeed.
- `Future.get()` across multiple requests will collect bytes in the right order when offsets were set wrongly.

**Good pattern for chunked reads:**

1. Record a file identity/version or require the producer to have published an immutable file.
2. Split `[offset, length]` into **non-overlapping** regions.
3. Use a separate buffer per pending operation.
4. Enforce a bound on pending requests/buffers.
5. Track status, timeout/retry policy, and completed byte count for each operation.
6. Only parse/merge once **all required chunks have completed** and been placed in proper offset order.
7. If the file changes version mid-read, discard/restart per policy.

**Good pattern for chunked writes:**

1. One coordinator allocates a distinct offset for each chunk.
2. Write each chunk into its allocated region, handling partial writes.
3. Do not read the final file as "complete" before writes have succeeded.
4. Verify checksum/length/schema.
5. `force`/close/publish according to durability policy, if needed.
6. Record downstream idempotency/transaction state.
7. Do not let two writers obtain offsets by both reading `channel.size()` and appending themselves: that is a race condition.

## 15. Is AsynchronousFileChannel Needed for Every File Operation?

**No.** Choose an API based on the problem, data size, workload volume, and operability.

| Situation | Usually Reasonable Choice | Reason |
| --- | --- | --- |
| Reading a small config file at startup | `Files.readString` or `Files.readAllBytes` with bounds | Simple, easy error handling; no callbacks needed |
| Sequentially reading a large file | `FileChannel` or buffered/streaming I/O | Easy-to-follow code; often sufficient throughput |
| Copying a file from one location to another | `Files.copy` or `FileChannel.transferTo/transferFrom` where suitable | Dedicated copy/transfer APIs |
| Multiple reads at different offsets needing overlap with other work | `AsynchronousFileChannel` | Completion-based and positional I/O |
| Writing multiple independent chunks to one file | `AsynchronousFileChannel` with a coordinator | No shared cursor, each chunk has a position |
| Handling many concurrent requests reading different files | Consider async file I/O, bounded workers, or appropriate blocking API | Requires benchmarking and resource management |
| Asynchronous socket handling | `AsynchronousSocketChannel` or networking I/O framework | Different model from file channels |
| Sequential log appending | Single coordinated writer, `FileChannel` / logging framework | Needs ordering and business atomicity |
| Single read followed immediately by `Future.get()` | Synchronous API likely suffices | Async wrapper unlikely to add benefit |
| File on ZIP/custom provider without async channel support | `Files`/`FileSystem` API appropriate to provider | Do not assume all providers support `AsynchronousFileChannel.open` |

### 15.1. FileChannel's role remains very important

`FileChannel` is not an obsolete API. It has synchronous `read/write`, positional variants, map, transfer, locks, and useful utilities. `AsynchronousFileChannel` does not have all convenience methods of `FileChannel` such as mapping or transfer-to.

Choose between them based on **concurrency requirements and processing model**, not on the assumption that the word "Asynchronous" means an always-better replacement.

### 15.2. Do virtual threads and CompletableFuture replace AsynchronousFileChannel?

In modern Java, there are many ways to organize concurrency, such as `CompletableFuture` (Java 8+) or virtual threads in newer Java versions. They **do not make `AsynchronousFileChannel` semantics obsolete**:

- `CompletableFuture` is an abstraction for completion/composition; it does not turn every file operation into non-blocking I/O.
- A `Files.readString` task running on an executor is still a **blocking file call on a worker** at the API level, even if the initiating thread does not directly wait.
- `AsynchronousFileChannel` is a **completion-based file I/O API** implemented by the provider per contract.
- Virtual threads can make organizing many blocking-style tasks easier on supported runtimes, but still require throughput/resource benchmarking and proper lifecycle; they are not proof of native async I/O at the device layer.

This lesson practices on **Java 17+**. Avoid using syntax or APIs exclusive to newer versions as a requirement for running the examples, so core concepts stay compatible with Java 17 and modern LTS releases.

## 16. Usage in Common Pipelines

### 16.1. Chunked upload/storage

A service receives chunks with offsets and IDs:

```text
Upload session
  ├── chunk A: offset=0,       size=4096
  ├── chunk B: offset=4096,    size=4096
  ├── chunk C: offset=8192,    size=2038
  └── commit when all chunks verified
```

`AsynchronousFileChannel.write(buffer, offset)` is a fitting primitive because **offsets are managed by the coordinator**. However, you must:

- Validate offset/length to prevent improper overlaps.
- Reject data not belonging to the session/tenant.
- Limit pending bytes and number of futures.
- Handle partial writes, retries, and duplicate chunks.
- Verify total length/checksum, then publish the file.
- Prevent readers from seeing an incomplete staging file.

**Do not treat completion of chunk C as completion of the entire upload**. Committing requires the status of all chunks.

### 16.2. Indexed or positioned block reading

If a file has a header, offset table, and multiple blocks, blocks at different positions can be read with multiple requests. This avoids shared-cursor contention and can overlap I/O with parsing on suitable systems.

However, if the file is concurrently modified by a writer, there is **no default consistent snapshot**. Use immutable publication/versioning or locks/protocols adhered to by all parties.

### 16.3. Batch file processing

A batch job processing hundreds of files can initiate a bounded number of parallel reads. **Do not open tens of thousands of channels simultaneously without limits**: each channel/file handle, buffer, and outstanding request consumes resources. Schedule via semaphores/bounded executors, setting per-file quotas and metrics.

### 16.4. Data requiring durability

For financial/transactional data:

1. Write to a staging file with identity/version.
2. Wait for all asynchronous writes to succeed; verify size/hash.
3. Call `force(...)` per local storage policy.
4. Close the channel, handling close errors.
5. Publish using an appropriate filesystem mechanism.
6. Record an idempotent transaction/checkpoint at the business layer.
7. Document remote filesystem limitations and crash-recovery guarantees.

**`AsynchronousFileChannel` itself does not provide transaction commit, atomic multi-file updates, or database durability**.

## 17. Limitations and Security Concerns

An asynchronous task receiving a `Path` from a client or an untrusted file still faces all standard I/O risks:

- **Path traversal** via `../` or unintended absolute paths.
- **Symlink/TOCTOU:** a validated path may be swapped between check and open; an ancestor directory could be a symlink.
- **Permissions/ACL:** the process may lack permission to open the file, or storage may have its own policies.
- **Resource exhaustion:** oversized buffers, too many outstanding operations, quota/handle limits.
- **Malicious content:** abnormally large data, malformed binaries, archive bombs when consumed by downstream parsers.
- **Concurrent mutation:** file truncated/recreated or writer overwriting bytes while reader is reading.
- **Disclosure:** logging paths/causes/buffers can leak filenames or private data.

**Defense in depth:** open only under an application-managed root, grant least privilege, verify file type and ownership, do not follow arbitrary symlinks, bound in-flight I/O, validate bytes/schemas, separate staging/published data, and handle exceptions per security policy.

Checking `Path.normalize().startsWith(root)` is **only a lexical path check**; it does not fully protect against ancestor symlinks or concurrent swaps. Do not treat it as absolute sandbox proof.

## 18. Testing: How to Avoid Flaky Tests

With asynchronous I/O, the following test practices are typically **invalid**:

- `Thread.sleep(10)` then assuming the callback has finished.
- Asserting callback A always runs before callback B.
- Asserting a read always fills the buffer.
- Asserting file reads always return snapshot bytes while the test writes concurrently.
- Asserting callbacks run on a fixed thread name.
- Asserting simply giving an executor more threads makes disk operations faster.
- Asserting a timeout means the I/O was cancelled.
- Asserting locks are always supported on every filesystem/provider.
- Asserting a file in `%TEMP%` represents the network mount used in production.

**Good testing strategy:**

1. Create temporary files owned exclusively by the test with deterministic byte content.
2. Use `Future.get(timeout)` or `CountDownLatch.await(timeout)` with realistic deadlines, not arbitrary sleeps.
3. Read/write based on **actual bytes transferred**, not assuming short transfers are errors.
4. Verify final data (bytes/hash) and file positions, not callback arrival order.
5. Separate pure logic/offset coordinator tests from integration tests on real storage.
6. For races, build executors/test harnesses with explicit coordination rather than relying on lucky scheduling.
7. For file locking and POSIX/ACLs, test on target filesystems with a defined skip/fail policy.
8. Ensure channels are closed and temporary files deleted even when a test throws an exception.
9. For throughput, benchmark across multiple iterations/warmups, file sizes, and storage types instead of treating demo stdout as a benchmark.
10. In CI, distinguish environment failures from callback/buffer design defects.

### 18.1. Compiling all examples

Classes in each section are **standalone programs**, each in a correspondingly named file. Compile them in the directory containing the files as follows:

```bash
javac -encoding UTF-8 -Xlint:all AsyncFutureReadDemo.java
javac -encoding UTF-8 -Xlint:all AsyncFutureWriteDemo.java
javac -encoding UTF-8 -Xlint:all AsyncCompletionHandlerDemo.java
javac -encoding UTF-8 -Xlint:all AsyncPositionalReadsDemo.java
javac -encoding UTF-8 -Xlint:all AsyncChunkedReadDemo.java
javac -encoding UTF-8 -Xlint:all AsyncExecutorDemo.java
javac -encoding UTF-8 -Xlint:all AsyncFileLockDemo.java
javac -encoding UTF-8 -Xlint:all AsyncArgumentValidationDemo.java
```

Then run a specific class:

```bash
java AsyncFutureReadDemo
```

No external Maven/Gradle dependencies are required for these examples; they use JDK 17+ and the default filesystem. Real file locking and file I/O operations still depend on permissions and the filesystem.

## 19. Common Mistakes and Fixes

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Thinking `AsynchronousFileChannel` is a faster `FileChannel` | No current file position and different outcome timing | Understand positional I/O, Future/handler, and benchmark |
| Calling `future.get()` immediately and claiming non-blocking | `get` can block the caller | Overlap work or use callbacks when needed |
| Closing channel immediately after `write` | I/O may not be complete | Wait for all Futures/callbacks before closing |
| Reusing a `ByteBuffer` before completion | Data race / undefined contents | Separate buffers for pending operations |
| Using the same buffer in two concurrent reads | Concurrent buffer mutation | One buffer per request; reuse after completion |
| Using offset `0` for every write chunk | Overwrites and corrupts data | Advance offset by completed bytes |
| Treating requested byte count as actual byte count | Read/write can be partial | Check `n` and continue if needed |
| Forgetting `flip()` after read | Consumer reads from wrong position/limit | Follow proper ByteBuffer lifecycle |
| Treating `n==0` as EOF | EOF is `-1` for reads per contract | Distinguish 0 from -1 |
| Believing callbacks follow initiation order | API does not guarantee completion order | Tag offset/request and merge in order |
| Treating multi-thread safe channel as safe shared buffer | Two different safety levels | Synchronize or avoid sharing buffers |
| Calling `force` while writes are pending | Those writes may not have finished | Complete writes before calling force |
| Shutting down executor while channel is open | Behavior is unspecified | Close channel then shut down executor |
| Long file parsing inside completion handler | Can starve completion-handling thread pool | Offload heavy work to separate workers |
| Relying on `Future.cancel` as proof operation stopped | Cancellation has limitations | Design lifecycle and avoid early buffer reuse |
| Assuming timeout definitely means operation failed | Timeout may just be wait expiration | Track state/cancel/close per policy |
| Catching `ExecutionException` and ignoring cause | Loses actual I/O root cause | Inspect `getCause()` |
| Treating position as UTF-8 character count | Offsets are in **bytes** | Encode first and manage byte positions |
| Using APPEND with async channel like FileChannel | No shared current position | Allocate offsets with synchronization |
| Treating file metadata as an immutable snapshot | Writers can modify the file | Versioning or immutable publication |
| Reading unbounded untrusted files into RAM | Memory exhaustion | Chunk streaming, quotas/backpressure |
| Thinking file locks force all writers to cooperate | Lock semantics can be advisory/provider-specific | Agree on protocol and test on target FS |
| Using async API for a small file needing no concurrency | Adds unnecessary complexity | `Files.readString` or `FileChannel` |
| Assuming every provider supports async file channels | Optional operation | Feature test and handle `UnsupportedOperationException` |

## 20. Code Review Checklist

1. Does the problem truly need **completion-based file I/O**, or is a simpler synchronous API enough?
2. Was `AsynchronousFileChannel` chosen correctly rather than confusing it with `AsynchronousSocketChannel`?
3. Did you account for **no current position**, passing an offset every time?
4. Are all offsets non-negative and calculated in **bytes**?
5. Depending on read/write, is the channel opened with proper `READ`/`WRITE` options?
6. If creating files, is there a `CREATE`/`CREATE_NEW` policy and collision handling?
7. Are `Future<Integer>` and `CompletionHandler<Integer,A>` properly distinguished?
8. Is it clear that `get()` still blocks when the result is not yet ready?
9. Are partial reads/writes handled using actual `n`, not requested count?
10. Is EOF `-1` distinguished from a `0`-byte read?
11. Does every pending ByteBuffer have clear ownership and avoid premature modification?
12. Are `flip/clear/compact` called at the right stages?
13. For Unicode text, are charsets/decoders managed across chunk boundaries?
14. Are overlapping offset writes by multiple writers disallowed outside policy?
15. Is commit truly performed only after all required chunks complete?
16. With handlers, are both `completed` and `failed` implemented?
17. Do callbacks avoid long blocks or complex lock acquisition?
18. Is attachment thread-safety managed if mutable?
19. If using a custom executor, is it kept alive until after the channel closes?
20. Is the number of pending operations/buffers/channels bounded?
21. Are there timeout/deadline, interruption, and cancellation policies?
22. Are `ExecutionException.getCause()`, `AsynchronousCloseException`, and I/O failures handled?
23. Were provider features and permissions checked on the target filesystem?
24. Are `size`/`truncate`/`force` treated as direct calls, not Futures?
25. If using `FileLock`, are lock semantics and cross-process coordination understood?
26. Were throughput/latency measured on real storage rather than assuming "async is always fast"?
27. Are files/buffers/streams kept alive until completion and cleaned up in `finally`/TWR?
28. For sensitive data, are root policies, ACL/permissions, validation, quotas, and symlink controls in place?
29. Are tests free of assumptions about callback arrival order or thread counts?
30. Was the right abstraction chosen if the goal is sequential append, transfer, memory mapping, or socket I/O?

## 21. Exercises

**Exercise 1 — Identifying asynchrony.** Run `AsyncFutureReadDemo` and pinpoint the exact line that initiates I/O, the line that waits for completion, and the line that consumes bytes. If `get()` is moved after a short CPU task, what changes in execution scheduling?

**Exercise 2 — Partial read.** Change the buffer in `AsyncFutureReadDemo` to be smaller than the file and read across multiple chunks. Why can you not claim a single `read` always returns the exact requested byte count?

**Exercise 3 — Partial write.** Run `AsyncFutureWriteDemo` with 2,000 bytes of content. Check bytes written and advance file offset accurately by `n`. Do not omit the `while(source.hasRemaining())` loop.

**Exercise 4 — CompletionHandler.** Run `AsyncCompletionHandlerDemo`. Change the attachment to a record holding an ID and offset. Propagate errors via `AtomicReference`/CompletableFuture instead of just printing inside the callback.

**Exercise 5 — Multiple offsets.** Run `AsyncPositionalReadsDemo` with 3 non-overlapping byte regions. Retrieve Futures in different orders, yet assemble the data by offset to reproduce the original string.

**Exercise 6 — Buffer lifecycle.** Run `AsyncChunkedReadDemo` with `ByteBuffer.allocate(7)`. Explain the differences between `clear`, `flip`, `position`, `limit`, and `remaining`.

**Exercise 7 — Concurrency.** Write a coordinator that issues up to four outstanding reads with separate buffers, recording results into a map keyed by offset. Do not rely on completion order.

**Exercise 8 — Executor.** Run `AsyncExecutorDemo` and change pool size from 2 to 1; verify functionality remains correct. Benchmark separately under sufficient load rather than inferring speed from thread count.

**Exercise 9 — File lock.** Run `AsyncFileLockDemo`. Open two channels and attempt to lock overlapping regions to observe `OverlappingFileLockException` per API; do not lock real user files.

**Exercise 10 — Preconditions.** Run `AsyncArgumentValidationDemo`. Try reading into a read-only `ByteBuffer` and distinguish errors thrown at operation initiation from errors returned through Future.

**Exercise 11 — Timeout.** Simulate slow I/O completion using a `CompletableFuture` test double instead of trying to make a real disk slow. Build a policy for when `get(timeout)` fails and explain why the buffer is not reused immediately.

**Exercise 12 — Durability.** Design an upload session: write chunks to completion, force, close, verify, publish, and write a checkpoint. State the boundaries between asynchronous I/O, atomic rename, and application transactions.

**Exercise 13 — Security.** A client-provided file path points to a symlink outside the allowed directory. Design least-privilege access, path/entry validation, and TOCTOU prevention; explain why `normalize()` alone is insufficient.

**Exercise 14 — Provider.** Try opening an `AsynchronousFileChannel` on a virtual filesystem or archive provider in an integration test, handling `UnsupportedOperationException` per policy. Do not assume all providers behave like the default filesystem.

**Exercise 15 — Choosing an API.** For three scenarios — small config, multi-chunk upload, and large file copy — choose among `Files`, `FileChannel`, and `AsynchronousFileChannel`. Explain based on ordering, resource ownership, complexity, and concurrency needs.

## 22. Summary

- **`AsynchronousFileChannel` is the current API for completion-based file I/O**; it is not an "always faster" version of `FileChannel`.
- **Each `read/write` requires its own file byte offset; there is no shared current position.**
- The two result-receiving styles are **`Future<Integer>`** and **`CompletionHandler<Integer,A>`**; `Future.get()` can block, and callbacks must handle both success and failure.
- **A `ByteBuffer` with pending I/O must not be reused or arbitrarily modified**. Transferred byte count may be less than requested; reading at EOF returns `-1`.
- Multiple reads/writes can be pending, but **completion order is not guaranteed**; overlapping region writes require application coordination.
- The channel uses a **thread pool** for I/O events/completions; there is no guarantee that all file I/O uses native non-blocking OS calls or automatically increases throughput.
- `lock` has asynchronous overloads; **`size/truncate/force` are direct calls** that do not return a Future.
- **Close, timeout, cancellation, executor, and locks** must have explicit ownership/lifecycle management.
- For small files or simple I/O, `Files` or `FileChannel` may be easier to follow and more suitable.
- Always test on the target filesystem, handle I/O exceptions, protect paths, and bound resources; asynchrony does not replace validation, transactions, or security.

## Official Documentation

- [AsynchronousFileChannel — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/AsynchronousFileChannel.html): `open/read/write/lock/force` overloads, thread pools, completion order, and lifecycle.
- [CompletionHandler — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/CompletionHandler.html): `completed/failed` callbacks and attachments.
- [ByteBuffer — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/ByteBuffer.html): position, limit, flip, clear, direct/heap buffers.
- [Future — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/util/concurrent/Future.html): `get`, timeout, completion, and cancellation.
- [FileChannel — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/FileChannel.html): comparison with synchronous read/write, transfer, and mapping.
- [FileLock — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/channels/FileLock.html): lock regions, release, and platform limitations.
- [StandardOpenOption — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/StandardOpenOption.html): file open options.
- [Files — Java SE 21](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/nio/file/Files.html): utilities, filesystem permissions, and file handling.
