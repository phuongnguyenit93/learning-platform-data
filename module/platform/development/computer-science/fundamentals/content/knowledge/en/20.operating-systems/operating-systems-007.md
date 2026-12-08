# Buffered, Blocking, Non-Blocking, and Asynchronous I/O

## 1. What Does an I/O Call Actually Do?

A program can compute rapidly across CPU registers, caches, and RAM, yet to read a file, receive a packet, append to a log, or send output over a network, it must interact with **a device or another external component**. Those operations are collectively called **I/O (Input/Output)**.

Consider:

~~~python
data = connection.recv(1024)
process(data)
~~~

This looks like two sequential statements, yet when `recv` returns depends on connection state, whether bytes have arrived, socket mode, timeouts, and how the operating system implements the call. `process(data)` may run immediately, block for a long time, or never run due to an error.

Another example:

~~~python
with open("result.txt", "w", encoding="utf-8") as file:
    file.write("Hoàn thành\n")
~~~

`write` may simply copy encoded bytes into a **library buffer**; when exiting the `with` block, data flushes downward and the file closes. Yet exiting the block normally **does not prove bytes are durably saved on the storage device** if power fails right afterward.

Four concepts appear together frequently yet must be **sharply distinguished**:

1. **Buffered I/O:** data is held temporarily in one or more buffers to batch operations, smooth speed mismatches, or reuse content.
2. **Blocking I/O:** the calling operation may wait until its API completion condition is met before returning control to caller code.
3. **Non-blocking I/O:** the operation is configured not to wait for a specific readiness condition; when unable to proceed immediately, it reports *would block* or partial progress.
4. **Asynchronous I/O:** the program initiates/submits I/O work and receives the result later via a callback, future, completion event, or equivalent mechanism.

**Core point:** *buffered*, *blocking*, *non-blocking*, and *asynchronous* **are not four mutually exclusive labels**. They describe different axes: **data path**, **waiting behavior**, and **completion delivery**.

This lesson belongs to the **Operating Systems** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. It links program execution to data structures, complexity, memory, networking, filesystems, databases, and production service design.

### 1.1. Learning Objectives

After this lesson, you can:

- Distinguish **application/library**, **kernel**, **page cache**, and **device** buffers.
- Explain why `read`/`recv`/`write`/`send` may block, transfer fewer bytes than requested, signal EOF, or fail.
- Distinguish **blocking** from **non-blocking**, and **readiness notifications** from **completion notifications**.
- Interpret `EAGAIN`/`EWOULDBLOCK`, `EINTR`, EOF, and *partial I/O* under POSIX contracts.
- Trace control flow across `select`/`poll`/`epoll`/`kqueue`, event loops, futures, coroutines, and completion APIs.
- Understand **backpressure**, queues, timeouts, cancellation, and buffer ownership.
- Pick I/O models for file reads, network sockets, logging, databases, and high-concurrency servers.
- Explain why `flush` does not equal `fsync` and `send` returning success does not prove the peer processed a message.
- Analyze an I/O flow with state tables and design fair performance benchmarks.

## 2. I/O Spans Multiple Layers, Not One Function Call

An I/O request traverses multiple layers:

~~~text
Application code
    |
    v
Libraries / runtime / application buffers
    |
    v
System calls / OS APIs
    |
    v
Kernel: buffers, caches, queues, scheduler, drivers
    |
    v
Devices or network stack
    |
    v
Disk / NIC / remote peer / external service
~~~

Actual paths vary by I/O type. For files cached in the page cache, reads skip physical storage. For TCP, the kernel manages send/receive buffers and protocol state. With `mmap`, code reads via virtual address mappings instead of `read` syscalls per slice.

### 2.1. Three Questions to Avoid Confusing Mechanisms

Whenever inspecting an I/O operation, ask:

- **Where are the bytes right now?** In library buffers, kernel buffers, the page cache, device hardware, or the peer's application?
- **Who waits?** Does the calling thread pause? Can an event loop advance other tasks?
- **When does the API declare success?** After copying into a buffer? Kernel acceptance? Device completion? Or peer application acknowledgment?

No single answer applies uniformly across every file/socket type and API.

### 2.2. Synchronous Does Not Mean "Blocks Forever"

**Synchronous** normally means the result returns directly inside the calling flow. A synchronous call returns `EAGAIN` immediately on a non-blocking descriptor. Thus **synchronous** and **blocking** are related yet not identical definitions.

Likewise, an async API can return an already completed future if data is cached; it does not always spawn a thread or suspend.

### 2.3. "Non-Blocking" Always Has a Specific Scope

Saying an API is "non-blocking" typically means **not waiting for descriptor data readiness** in a specific call—it **never promises zero syscalls, zero locks, or zero time spent allocating memory**.

For instance, an async library might run **blocking** file syscalls inside a worker pool so the caller's `await` or event loop never stalls. Separate **surface programming model** from **underlying execution mechanism**.

## 3. What Is Buffered I/O?

A **buffer** is temporary storage holding data while two components operating at different speeds, chunk sizes, or schedules exchange bytes.

Example: writing one character at a time:

~~~text
Application emits:
"A"  "B"  "C"  "D"
  \   |   |   /
   \  |   |  /
     Buffer
    [ A B C D ]
         |
         v
   One larger write call
~~~

Instead of issuing many tiny I/O operations, libraries accumulate bytes and issue one larger downstream write, cutting user/kernel transitions and per-call overhead.

### 3.1. What Problems Do Buffers Solve?

- **Batching:** coalescing tiny operations into fewer large transfers.
- **Rate matching:** producers bursting data while consumers drain at another pace.
- **Read-ahead:** prefetching bytes likely to be read next.
- **Write-behind:** deferring modified pages briefly before flushing downstream.
- **Caching:** reusing previously fetched data (caches act as buffers, though not all buffers have caching policies).
- **Framing / decoding:** collecting enough bytes to decode UTF-8, parse frames, or split lines.

### 3.2. Where Do Buffers Live?

| Layer | Examples | Key Distinction |
| --- | --- | --- |
| **Application** | Outbound message list | Managed directly by app logic |
| **Language library** | `io.BufferedWriter`, C `stdio` `FILE*` | Coalesces bytes before syscalls |
| **Kernel socket send buffer** | TCP bytes awaiting transmission | `send` returning does not prove peer processed them |
| **Kernel socket receive buffer** | Received TCP bytes unread by app | Bounded capacity subject to flow control |
| **OS page cache** | File pages cached in RAM | Can satisfy file I/O without disk reads |
| **Device** | SSD/NIC hardware buffers/caches | Device-specific policies and durability rules |

One operation often traverses **multiple stacked buffers**. Enlarging one buffer alone does not cure bottlenecks in another layer.

### 3.3. A Buffer Is Not an Infinite Queue

Buffers have finite memory/slot limits. When producers outpace consumers persistently, full buffers cause:

- Blocking the producer.
- Returning "would-block" / cannot-write errors.
- Expanding heap/queue usage if unbounded (risking OOM).
- Dropping payloads or returning overload errors per policy.

Understanding **buffer capacity** and **backpressure** is essential, especially in high-concurrency services.

## 4. User-Space Buffers vs. Kernel Buffers

Two distinct buffers are frequently lumped together as "the file buffer."

### 4.1. Library Buffers

In C `stdio` or Python buffered I/O, language-level `write` copies bytes into the library's user-space buffer and returns **before calling any syscall**.

Illustrative C example:

~~~c
#include <stdio.h>

int main(void) {
    FILE *f = fopen("output.txt", "w");
    if (f == NULL) {
        return 1;
    }

    fputs("A", f);
    fputs("B", f);
    fputs("C", f);

    if (fclose(f) == EOF) {
        return 1;
    }
    return 0;
}
~~~

Those three `fputs` calls do not necessarily issue **three file write syscalls**. Bytes accumulate in `stdio` buffers until full, flushed, or closed.

Exact syscall counts depend on implementation, buffer size, and stream state; avoid claiming "exactly one syscall" unconditionally.

### 4.2. Kernel Buffers and the Page Cache

Even after the library writes bytes into the kernel, the OS often holds dirty pages in the **page cache** or write queues, scheduling disk writeback asynchronously by policy.

~~~text
App writes "ABC"
     |
     v
stdio / user buffer
     | (fflush, buffer full, or close)
     v
kernel: page cache / dirty pages
     | (writeback, fsync...)
     v
storage controller / device
~~~

**A successful `write` syscall alone never proves bytes survived power loss.**

### 4.3. Socket Buffers Differ from File Buffers

On TCP, bytes handed to `send` enter the **kernel socket send buffer**, get segmented by TCP, cross the network, and enter peer buffers.

`send` returning success normally means the kernel **accepted that many bytes**, NOT that:

- The remote machine received all bytes.
- The peer application called `recv`.
- The peer parsed a complete message.
- The peer committed to a DB or completed business logic.

Confirming remote processing requires an **application-level acknowledgment protocol**.

## 5. Flush, Close, Sync: Distinct Completion Milestones

Operations sounding like "done writing" only finish at one specific layer.

### 5.1. Library Flush

~~~python
with open("events.log", "w", encoding="utf-8") as f:
    f.write("started\n")
    f.flush()
~~~

`f.flush()` pushes Python's user-space buffer down to the underlying OS descriptor per stream contract. It **does not** promise storage hardware durability across power loss.

### 5.2. Syncing File Data to Storage

On supporting OSes, Python exposes `os.fsync` to flush kernel state for a descriptor:

~~~python
import os

with open("events.log", "w", encoding="utf-8") as f:
    f.write("started\n")
    f.flush()
    os.fsync(f.fileno())
~~~

Ordering matters here:

1. `f.write` writes into Python's stream buffer.
2. `f.flush()` pushes Python's buffer into the OS.
3. `os.fsync(...)` requests storage synchronization per OS/filesystem contract.

**Limits:** true durability also depends on filesystem settings, device write caches, mount flags, and error handling. Atomic temp-file + rename patterns also often require syncing **parent directory metadata** for crash consistency. Never treat bare `fsync` as equivalent to a "DB transaction commit."

### 5.3. `close` Is Not a Business Commit

`close` frees stream resources and flushes user-space buffers per contract, yet:

- Errors during flush/close can happen and must be checked.
- Closing a socket never proves the peer processed the payload.
- Closing a file is not a database commit.

Always separate **I/O completion**, **durability**, and **business acknowledgment**.

### 5.4. When Does Flushing Aid Visibility?

Buffered logs may not appear immediately to operators watching a file or pipe. Using `flush=True` or explicit `flush()` pushes bytes downstream sooner, at the cost of **higher overhead** if overused.

Critical logging balances visibility delay, write throughput, crash safety, and overall performance.

## 6. `stdout` Buffering: Why Doesn't `print` Appear Immediately?

In C `stdio` and Python, **`stdout`** changes buffering strategy depending on whether it writes to an interactive terminal or a pipe/file, plus runtime and OS settings.

Common modes:

- **Unbuffered:** pushes bytes downstream per write call (still encountering OS buffers below).
- **Line-buffered:** flushes automatically upon newlines where supported.
- **Block-buffered:** accumulates until a block buffer fills or flushes explicitly.

### 6.1. Python `flush=True`

~~~python
import time

print("Đang xử lý...", end="", flush=True)
time.sleep(1)
print(" xong")
~~~

`flush=True` forces a flush after printing, preventing `"Đang xử lý..."` from sitting in Python's buffer until the next newline or exit.

Note that **downstream display layers** (terminals, IDEs, log collectors) may keep their own buffers; flushing your program does not control downstream pipelines.

### 6.2. `stdout` and `stderr` Behave Differently

`stderr` is conventionally configured for immediate error visibility, though exact buffering depends on runtime/version/config.

On crashes, lines sitting in buffered `stdout` may be lost while `stderr` messages already emitted. Never assume screen order between `stdout` and `stderr` matches exact program statement order when pipes/collectors capture them separately.

### 6.3. Why Can Printing Many Tiny Lines Be Slow?

Flushing every line or issuing character-by-character writes multiplies syscalls and rendering work. Buffering and batching cuts overhead dramatically.

Conversely, **buffering too long** delays urgent logs—a classic **throughput vs. latency** tradeoff.

## 7. Blocking I/O: The Calling Thread May Wait

**Blocking I/O** refers to calls that **wait** until data arrives, send space opens, the operation completes, a timeout/signal fires, or an error occurs.

Example:

~~~python
data = sock.recv(1024)
print("received", len(data))
~~~

On a blocking TCP socket, `recv` pauses if **no bytes are available** and the connection stays open. While paused, the calling thread **does not execute the `print` line**.

### 7.1. Blocking One Thread Does Not Freeze the Machine

While one thread waits on I/O, the OS scheduler runs other threads or processes on the CPU. Other threads in the same process keep executing cleanly.

Claiming "blocking I/O always spins CPU at 100%" is false. OSes normally sleep/suspend waiting threads rather than spinning on CPU.

### 7.2. Possible Outcomes of a Blocking Read

A read call can:

- Return a **positive byte count** up to the requested limit.
- Return **0** signaling EOF on streams/files per contract.
- Be interrupted by a signal or raise an error.
- Block indefinitely if peers never send or close and no timeout is set.
- Return **fewer bytes than requested** even when more may arrive later.

**Blocking does NOT mean `read(n)` always waits for all `n` bytes** on every descriptor. Blocking TCP `recv(n)` returns as soon as *any* positive bytes arrive.

### 7.3. Blocking Writes Can Wait Too

Pipes and sockets have bounded kernel buffers. If a peer stops reading and the send buffer fills, blocking `write`/`send` pauses until buffer space drains or errors/times out.

Believing *only reads ever block* is a classic misconception.

### 7.4. Strengths of Blocking I/O

It is often:

- Straightforward to read top-to-bottom.
- Simple to reason about control flow.
- Great for small scripts, batch tools, CLI apps, or dedicated worker threads.
- Free from manual event-loop plumbing.

Its limitation emerges when **a single thread** handles thousands of concurrent slow connections: waiting on one socket stalls everything else on that thread.

## 8. Non-Blocking I/O: Reporting "Not Ready Yet" Instead of Waiting

**Non-blocking I/O** configures operations on supported descriptors to report immediately when **no data is ready to read** or **no buffer room is ready to write**, rather than putting the thread to sleep.

Standard POSIX status errors on sockets, pipes, and supporting descriptors:

- `EAGAIN` or
- `EWOULDBLOCK`.

These two constants **may share the same integer value or differ** depending on OS; portable POSIX code checks both cleanly.

### 8.1. Conceptual Comparison with Sockets

~~~text
TCP socket with no readable bytes yet:

blocking recv:
    call recv -> sleep/wait ... -> bytes arrive -> return bytes

non-blocking recv:
    call recv -> report would-block -> return control immediately
    later bytes arrive -> call recv again -> return bytes
~~~

### 8.2. Python `setblocking(False)`

~~~python
import socket

sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
sock.setblocking(False)

# Must connect and handle readiness/errors before real recv.
# Once connected, when no bytes have arrived yet:
try:
    chunk = sock.recv(4096)
except BlockingIOError:
    chunk = None  # Not ready yet; NOT EOF.
~~~

This snippet only **illustrates the state distinction**, not a full client. Connecting a non-blocking TCP socket must handle **connect-in-progress** (`EINPROGRESS`) and check `SO_ERROR` rather than assuming immediate readiness after `connect`.

### 8.3. Would-Block Differs from EOF

On a connected TCP socket calling `recv(n)` with `n > 0`:

- Returning `b""` after orderly peer close and draining buffered bytes indicates **EOF**.
- Raising `BlockingIOError` (would-block) means **no bytes right now**, while the connection remains open.
- Returning `b"abc"` means **3 bytes received**, not necessarily a complete application message.

Confusing would-block with EOF causes apps to **drop healthy connections whenever peers pause briefly**.

### 8.4. Non-Blocking Does Not Mean "Always Succeeds Immediately"

When kernel send buffers fill, writes cannot proceed further. Non-blocking **does not create infinite buffers**; it simply returns a status error instead of suspending the thread.

### 8.5. Do Not Apply Blindly to Regular Files

On many POSIX systems, `O_NONBLOCK` governs sockets, pipes, and select devices cleanly, whereas **regular file** I/O may still pause on page faults, storage devices, or locks.

Never set `O_NONBLOCK` on a disk file and claim `read`/`write` can never wait.

## 9. A Three-Dimensional Matrix: Buffering, Blocking, and Completion

These three properties answer **orthogonal questions** and combine freely:

| Scenario | Buffered? | Blocking vs. Non-Blocking? | How Results Return |
| --- | --- | --- | --- |
| Python buffered file write | Python user buffer + page cache | Flush or underlying I/O may block | Function returns synchronously |
| Blocking TCP socket | Kernel send/recv buffers | Waits when empty/full | `recv`/`send` return directly |
| Non-blocking TCP socket | Still uses kernel buffers | Returns would-block when unready | `recv`/`send` return bytes or status |
| Readiness event loop | Still uses kernel buffers | Descriptors normally non-blocking | Wait for event, then invoke I/O |
| Async completion API | May use kernel/app buffers | Submit now, do other work | Future/callback/completion queue |
| Worker thread reading blocking file | Buffering per API | Worker thread may block | Caller receives future later |

**No universal pairing rule exists:** neither "buffered means blocking," "non-blocking means unbuffered," nor "`async/await` guarantees kernel-level threadless file I/O."

### 9.1. Synchronous Non-Blocking

Calling `recv` on a non-blocking socket is still a **synchronous call**: it runs on the calling thread and immediately yields bytes or would-block. The caller must **retry after readiness notification**.

### 9.2. Async APIs Can Wrap Thread Pools Underneath

An API returning a future right away may hand blocking `read` work to a **worker pool**. To the caller, the API looks asynchronous; to the worker thread, the syscall blocks. This is common where OSes lack uniform async completion APIs for a resource.

### 9.3. Buffering Still Exists in Async Systems

Event loops still buffer inbound bytes, outbound queues, protocol decoders, and pending tasks. Async does not eliminate RAM pressure or solve slow-consumer buildup on its own.

## 10. Partial Reads: One Read Never Guarantees All `n` Bytes

Byte-stream sources like TCP expose **a stream of bytes**, never preserving sender `send` boundaries at receiver `recv` calls.

If the sender writes:

~~~text
HELLO
~~~

A receiver calling `recv(5)` might observe:

~~~text
Call 1: HELLO
~~~

or:

~~~text
Call 1: HE
Call 2: LLO
~~~

or any split consistent with the stream contract.

### 10.1. `recv(n)` Specifies an Upper Bound, Not a Exact Promise

On TCP, `recv(4096)` can return 1, 20, or 4096 bytes, EOF, or an error. **Never** write a parser assuming `recv(header_size)` always returns the whole header in one call.

### 10.2. Reading Exact Byte Counts on Blocking Sockets

~~~python
def recv_exactly(sock, n: int) -> bytes:
    if n < 0:
        raise ValueError("n must be non-negative")

    parts = []
    remaining = n

    while remaining > 0:
        chunk = sock.recv(remaining)
        if chunk == b"":
            raise EOFError("Connection closed before receiving full payload")

        parts.append(chunk)
        remaining -= len(chunk)

    return b"".join(parts)
~~~

**Preconditions:** `sock` is connected in blocking mode; errors and timeouts propagate out, and slow peers can stall until timeout. With `n=0`, it returns `b""` without calling `recv`.

This guarantees receiving **exactly `n` bytes** or hitting EOF/error, not that payloads are valid business messages. Also validate untrusted `n` upfront so an attacker cannot request gigabytes and exhaust RAM in `parts`.

### 10.3. File Reads Can Also Return Fewer Bytes

POSIX `read(fd, buffer, count)` returns fewer than `count` positive bytes near EOF, when interrupted by signals after partial reads, or per device traits. Loops must advance by **actual bytes returned**.

### 10.4. EOF Is a Source State, Not a Data Byte

EOF means **no more bytes remain from the source**, not that a special "EOF byte" traveled over TCP. When `recv(n)` (`n>0`) returns `b""` on TCP, the peer closed its write half cleanly and all queued bytes have been drained.

Depending on half-close protocol semantics, the local app may still finish writing outgoing responses before closing its end.

## 11. Partial Writes: One Write May Send Only a Slice

Suppose an app wants to send `10000` bytes while the kernel socket buffer can accept only `3000` bytes right now. `send` returns **`3000`**, leaving the app responsible for sending the **remaining `7000` bytes** later.

### 11.1. Send Loop Model

~~~text
payload length = 10000
sent = 0

send(payload[0:])       -> 3000
sent = 3000

send(payload[3000:])    -> 5000
sent = 8000

send(payload[8000:])    -> 2000
sent = 10000
~~~

Each return counts bytes **accepted into the call**, not processed by the peer. Never resend from offset 0 after a partial send unless you want **corrupted duplicated streams**.

### 11.2. Python `socket.send` and `socket.sendall`

~~~python
# Assumes sock is a connected TCP socket.
payload = b"HELLO"

sent = sock.send(payload)
# sent may be < len(payload); handle the remainder per API.
~~~

Python's `sendall` loops until **all bytes transfer per API contract** or an error strikes:

~~~python
sock.sendall(payload)
~~~

`sendall` returns `None` on success; it **does not** return peer-processed counts, wait for application ACKs, or tell you precisely how many bytes succeeded if an error interrupts mid-transfer.

### 11.3. Non-Blocking Send Loops Must Handle Would-Block

~~~python
def try_send_available(sock, data: bytes, offset: int = 0) -> int:
    """Send as much as currently possible; return the new offset."""
    view = memoryview(data)
    if not (0 <= offset <= len(view)):
        raise ValueError("invalid offset")

    while offset < len(view):
        try:
            sent = sock.send(view[offset:])
        except BlockingIOError:
            return offset

        if sent == 0:
            raise ConnectionError("No send progress on connection")

        offset += sent

    return offset
~~~

**Contract:** `sock` is connected and non-blocking; if returned offset < `len(data)`, the caller waits for **writability** before resuming from that offset.

Keeping `offset` ensures **no accepted prefix ever gets resent** across multiple would-block cycles.

## 12. EOF, Would-Block, Timeout, and Errors: Never Merge Them Into One State

When building an I/O state machine, keep these distinct:

| Outcome | Typical Meaning per API | Typical Action |
| --- | --- | --- |
| `n > 0` bytes read | Data available | Process bytes, advance offset |
| `n = 0` on TCP read (`n>0`) | Peer closed write side after draining | Handle EOF/close per protocol |
| `EAGAIN`/`EWOULDBLOCK` | Cannot proceed without waiting | Wait for readiness, retry later |
| `EINTR` | Call interrupted by signal per rules | Check contract, retry if permitted |
| Timeout | Wait limit elapsed | Abort/close/mark failed per business rules |
| Connection reset | Peer reset/dropped connection | Clean up socket, evaluate safe retry |
| Short read/write | Partial progress made | Advance offset; never assume completion |
| Cancellation | Task stopped by caller | Clean up resources, track side effects |

### 12.1. Timeout Does Not Mean "Zero Side Effects"

If a client submits a grade update and times out before seeing a reply, possible states include:

- Request never reached the server.
- Server received it and is still processing.
- Server committed to DB, yet response lagged or dropped.
- Connection reset on the return path.

**Timeouts never prove whether an external transaction happened.** Safe retries require idempotency keys, transactions, or state queries.

### 12.2. Would-Block Differs from Permanent Errors

`EAGAIN` does not mean a dead socket. It reports a **temporary unready state**, resolved by waiting for event readiness.

### 12.3. `EINTR` Does Not Mean Infinite Blind Retries

POSIX syscalls may return `EINTR` on signal delivery before progress per rules. High-level libraries often auto-retry internally. Respect **deadlines, cancellation flags, and shutdown signals** rather than spinning blindly on `EINTR`.

## 13. POSIX `read`/`write`: Contracts at Syscall Level

Basic POSIX read/write signatures:

~~~c
ssize_t read(int fd, void *buf, size_t count);
ssize_t write(int fd, const void *buf, size_t count);
~~~

- `fd`: process **file descriptor**.
- `buf`: valid caller buffer matching read/write direction.
- `count`: maximum byte count requested.
- Positive `ssize_t` return: **actual bytes transferred**.
- `-1`: error, inspected via `errno`.
- `read` returning `0`: EOF (or special 0-byte count case).
- `write` returning `0` on non-empty count requires care per resource type; never spin infinitely with zero progress.

### 13.1. Why Loop?

Sending a full buffer on a suitable blocking descriptor:

~~~c
#include <errno.h>
#include <stddef.h>
#include <unistd.h>

int write_all(int fd, const unsigned char *data, size_t size) {
    size_t offset = 0;

    while (offset < size) {
        ssize_t n = write(fd, data + offset, size - offset);

        if (n > 0) {
            offset += (size_t)n;
        } else if (n == -1 && errno == EINTR) {
            continue;
        } else {
            return -1; /* error or zero progress */
        }
    }
    return 0;
}
~~~

**Scope notes:** assumes a blocking descriptor, valid buffer, and per-call sizes within OS/`SSIZE_MAX` limits; on `-1` error, a **prefix may already have been written**. On non-blocking descriptors, `EAGAIN` requires waiting for writability rather than failing permanently or tight spinning.

Production code also enforces deadlines, cancellation, resource-specific rules, and APIs like `sendall`.

### 13.2. Where Does `O_NONBLOCK` Mutate Descriptor State?

On POSIX, `fcntl` with `F_GETFL` and `F_SETFL` toggles flags like `O_NONBLOCK` on supporting descriptors:

~~~c
#include <fcntl.h>

int enable_nonblocking(int fd) {
    int flags = fcntl(fd, F_GETFL);
    if (flags == -1) {
        return -1;
    }

    return fcntl(fd, F_SETFL, flags | O_NONBLOCK);
}
~~~

Always check errors; file status flags bind to the **open file description** per POSIX, so duplicated/inherited FDs sharing that OFD observe the flag change too.

Enabling `O_NONBLOCK` **never auto-pushes readiness notifications**; pair it with `select`/`poll`/`epoll`/`kqueue` to avoid busy polling.

### 13.3. Descriptors and Library Streams Are Distinct Objects

C `stdio` `FILE *` holds its own user buffer/state wrapping an OS `fd`. Mixing `fread`/`fwrite` with raw `read`/`write` on the same underlying descriptor without careful buffer/offset flushing corrupts positions.

## 14. Busy Polling: Misused Non-Blocking Still Burns CPU

A common mistake:

~~~python
while True:
    try:
        data = sock.recv(4096)
        break
    except BlockingIOError:
        pass
~~~

While idle, this loop hammers `recv` syscalls and exception handling nonstop, pegging CPU at 100%. That is **busy polling**, defeating non-blocking multiplexing.

### 14.1. Does a Fixed `sleep` Fix It?

Adding:

~~~python
except BlockingIOError:
    time.sleep(0.01)
~~~

cuts CPU burn while adding **artificial latency** and fixed polling overhead—tolerable in simple scripts, unsuitable for thousands of server connections.

### 14.2. Waiting for Readiness Events

Ask the OS to notify you when descriptors become **readable/writable**, then try the syscall:

~~~text
No data available
      |
      v
Register / wait for read readiness
      |
      v
OS signals readable
      |
      v
Call non-blocking recv
      |
      +-- Bytes received: process
      +-- EOF: close/finish
      +-- Would-block: return to wait readiness
~~~

Combining **non-blocking I/O** with **event notification** eliminates tight spin loops.

## 15. Readiness Notification: `select`, `poll`, `epoll`, and `kqueue`

Operating systems offer different APIs to wait on descriptor events.

| Mechanism | Common Platforms | Core Idea |
| --- | --- | --- |
| **`select`** | POSIX and cross-platform wrappers | Wait on fd sets for read/write/exception readiness |
| **`poll`** | POSIX | Wait on descriptor array, returning status flags |
| **`epoll`** | Linux | Register fd interest set once, retrieve ready events |
| **`kqueue`** | BSD/macOS and supporting systems | General event notification across sources |
| **IOCP** | Windows | I/O completion notifications per completion model |
| **`io_uring`** | Linux (supported kernels) | Ring-buffer submission/completion queues, capabilities vary by kernel/opcode |

Do not treat them as 1-to-1 drop-in equivalents. Notably, **`epoll`/`kqueue` commonly serve readiness loops**, whereas **IOCP** exemplifies completion-based I/O.

### 15.1. `select` as a Conceptual Model

~~~text
read_fds  = [socketA, socketB]
write_fds = [socketC]

ready_read, ready_write, errors = select(...)

for s in ready_read:
    attempt recv(s)

for s in ready_write:
    attempt send(s) if outbound data queued
~~~

`select` itself **blocks the event-loop thread** while waiting for events. That does **not contradict** non-blocking sockets: the loop waits across **many sources simultaneously** instead of blocking one thread on a single socket's `recv`.

### 15.2. Readable Does Not Always Mean Positive Payload

A socket signaling "readable" may mean:

- Incoming bytes exist in the receive buffer.
- The peer closed its write half (EOF).
- A socket error or connection status changed.

Always **call `recv` after readiness and check the result** rather than assuming "readable ⇒ 4096 bytes guaranteed."

### 15.3. Writable Does Not Mean Infinite Write Capacity

Writable means some bytes can be accepted without blocking right now. Large outbound payloads still need **partial-send loops** and returning to wait on `EAGAIN`.

## 16. Level-Triggered vs. Edge-Triggered: Events vs. State

Readiness APIs supporting notifications often distinguish **level-triggered** vs. **edge-triggered** modes.

### 16.1. Level-Triggered (LT)

Under LT, as long as the readiness condition stays true, subsequent waits keep reporting readiness:

~~~text
Socket holds 100 readable bytes
  |
  +--> event signals readable
  |        app reads only 20 bytes
  |
  +--> 80 bytes still sit in buffer
  |        wait for next event
  |
  +--> event continues signaling readable
~~~

LT is generally easier to program safely because reading partially does not strand data silently (while still handling EOF and errors properly).

### 16.2. Edge-Triggered (ET)

Under ET, notifications fire on **state transitions**. Apps typically must **drain** non-blocking reads/writes until `EAGAIN` (or EOF/error) before returning to wait:

~~~text
event readable
    |
    v
loop recv:
   bytes >0 -> accumulate / process
   bytes >0 -> continue
   EAGAIN   -> drained for now, go back to wait
   EOF/err  -> handle close/error
~~~

**Dangerous mistake:** handling an ET event with a single `recv`, reading only part of the buffer, and waiting for another edge. Remaining bytes sit silently without triggering a new edge transition, **hanging the connection**.

Exact ET behaviors depend on OS and API; read platform docs carefully.

### 16.3. When to Watch for Writable?

An idle TCP socket almost always has empty send-buffer space, so staying permanently registered for writable spins the event loop nonstop even with **nothing to send**. Standard pattern:

- Watch writable **only when outbound queues hold unsent bytes**.
- Unregister writable interest once drained.
- Re-enable writable interest when new outbound data queues up (or after hitting `EAGAIN`).

This keeps event loops quiet when connections have no pending writes.

## 17. Event Loops: One Thread Managing Many Connections

An **event loop** typically repeats:

1. Register or update watched I/O/timer sources.
2. Wait for the OS to report ready events.
3. Dispatch matching handlers.
4. Do bounded **non-blocking work**.
5. Loop back to wait for more events.

Diagram:

~~~text
            +----------------------+
            | selector / event loop|
            +----------+-----------+
                       |
               OS signals readiness
                       |
          +------------+------------+
          |            |            |
       socket A      socket B      socket C
       readable      writable      error/EOF
          |            |            |
          v            v            v
       handler A     handler B     handler C
          \            |            /
           +-----------+-----------+
                       |
                 Back to wait
~~~

### 17.1. One Event Loop Does Not Run Handlers in CPU Parallel

If one handler runs heavy CPU math inside a single-threaded event loop, every other handler on **that same thread** freezes. Async I/O **overlaps I/O waits**; it does not parallelize CPU-bound loops across cores.

### 17.2. Fairness Across Connections

One chatty connection flooding bytes can starve siblings if handlers drain unboundedly without yielding. Event loops often cap **work per tick, read chunk limits, or scheduling quotas** to preserve fairness.

### 17.3. Per-Connection State Machine

A server TCP connection cycles through states:

~~~text
CONNECTING -> OPEN -> HALF_CLOSED -> CLOSED
                  \       /
                   ERROR
~~~

Alongside connection state, maintain:

- Partial inbound framing buffer.
- Outbound write queue/offset.
- Expected frame lengths.
- Deadlines and idle timeouts.
- Retry/cancellation rules.
- Resource ownership.

**Event loops change control flow scheduling**, never replacing parsing, protocol validation, or resource cleanup.

## 18. Readiness vs. Completion: "Ready to Try" vs. "Already Done"

Two major notification paradigms:

- **Readiness-based I/O:** the OS notifies that a descriptor looks **ready**, then the app executes read/write syscalls and checks how much transferred.
- **Completion-based I/O:** the app **submits an I/O request + buffer**, and later receives a **completion** event carrying final byte counts or errors via completion queues/callbacks.

### 18.1. Readiness Model

~~~text
Application                 Kernel / Device
    |                              |
    | register read interest       |
    |----------------------------->|
    |                              |
    | wait for events              |
    |<------- readiness -----------|
    |                              |
    | recv()                       |
    |----------------------------->|
    |<---- bytes / EOF / EAGAIN ---|
~~~

**Readiness** never tells you upfront how many bytes will succeed. State may even flip before your `recv` runs (e.g., another consumer drained it), so still handle would-block cleanly.

### 18.2. Completion Model

~~~text
Application                 Kernel / I/O Subsystem
    |                              |
    | submit operation + buffer    |
    |----------------------------->|
    |                              |
    | do other work                |
    |                              | executes I/O
    |<------- completion ----------|
    | receive result: n bytes/err  |
~~~

Completion reports that **the submitted operation finished** per API contract. It still does not prove the remote peer committed business state or that bytes survived storage power loss without sync.

### 18.3. A Completion Event Can Still Be Partial

Depending on API and operation, completions can report **fewer bytes than requested** or errors. Always inspect **status codes and transferred byte counts** instead of treating every completion as one full message.

### 18.4. How APIs Differ Across Families

| Family | Examples | Key Notes for Learners |
| --- | --- | --- |
| Readiness multiplexing | `select`, `poll`, `epoll`, `kqueue` | Signals readiness, followed by caller read/write |
| Completion notification | Windows IOCP / overlapped I/O | Signals finished results of submitted requests |
| Submission/completion rings | Linux `io_uring` (supported kernels) | Batches submissions/completions across ring buffers; support varies by kernel/opcode |
| High-level async | Python `asyncio`, JS Promises | Unified `await` surface; underlying OS mechanism varies |

Never assume every `io_uring` operation avoids worker threads or supports every descriptor identically across kernel versions and filesystems.

## 19. Asynchronous I/O: Start Now, Collect Results Later

A typical asynchronous lifecycle:

1. **Submit/start:** register or enqueue the I/O operation.
2. **Continue:** run unrelated work or switch tasks.
3. **Completion:** system signals the result is ready.
4. **Resume/handle:** inspect payload, errors, timeouts, or cancellation.

Pseudocode:

~~~text
future = async_read(resource, 4096)
do_other_work()
result = await future
process(result)
~~~

Here `await` expresses **waiting on a future representing in-flight work**, independent of language syntax or underlying OS mechanism.

### 19.1. Async Does Not Mean "Everything Runs in Parallel"

When a coroutine `await`s I/O and the event loop switches to another coroutine, that is **concurrency** (interleaved progress), **distinct** from two CPU calculations running simultaneously across multiple cores (**parallelism**).

### 19.2. Async Is Not Always Faster for Every Workload

A CLI reading one file sequentially can be simpler and faster with plain blocking I/O when there is no independent work to overlap.

Async shines when managing **many independent I/O waits** concurrently—open sockets, DB queries, or RPC calls multiplexed on fewer threads.

### 19.3. Already-Completed Futures Are Normal

When bytes sit cached in memory, an async operation may resolve immediately before suspending. Never assume **"every `await` guarantees yielding control to another task."**

## 20. Python `asyncio`: Coroutines and Event Loops

Python `asyncio` offers a high-level async concurrency API powered by an event loop atop OS primitives.

~~~python
import asyncio


async def fetch_mock(name: str, delay: float) -> str:
    print("start", name)
    await asyncio.sleep(delay)
    print("finish", name)
    return name


async def main():
    results = await asyncio.gather(
        fetch_mock("A", 0.1),
        fetch_mock("B", 0.1),
    )
    print(results)


asyncio.run(main())
~~~

`asyncio.sleep` simulates **a non-blocking wait on the event loop**, not real network I/O. Running tasks concurrently via `gather` puts total elapsed time closer to the slowest task rather than the sum, subject to scheduling overhead.

Start/finish line order when timers fire close together is scheduler-dependent; never assert exact log line ordering without explicit synchronization.

### 20.1. `async def` Defines a Coroutine Function

~~~python
async def read_data():
    return 42

coroutine_object = read_data()
~~~

Calling `read_data()` constructs a **coroutine object** without running its body yet. It executes only when `await`ed or scheduled on a task/runner.

### 20.2. `await` Is a Coordination Point

~~~python
async def task():
    data = await some_async_operation()
    return process(data)
~~~

If the awaitable suspends, the event loop runs other tasks. However, if `process(data)` runs heavy CPU work without yielding, it **blocks the entire event-loop thread**.

### 20.3. `create_task`: Scheduling Independent Lifecycles

~~~python
async def main():
    task = asyncio.create_task(fetch_mock("A", 0.1))

    # Can run other work concurrently here.
    result = await task
    print(result)
~~~

`create_task` schedules execution on the event loop. Always **track spawned tasks**, await/retrieve exceptions, and cancel cleanly on shutdown—fire-and-forget tasks leak background errors and outlive requests.

### 20.4. Never Use `time.sleep` to Wait Inside an Event Loop

~~~python
# WRONG if trying to sleep without stalling the event loop:
async def bad():
    import time
    time.sleep(1)

# Right way to yield control to the event loop:
async def good():
    await asyncio.sleep(1)
~~~

`time.sleep` blocks the OS thread running the loop; `asyncio.sleep` schedules a timer and yields cleanly. Fixing blocking also requires using async-compatible DB/file/HTTP libraries.

## 21. `asyncio` Streams: Reading and Writing Framed Messages

When designing TCP protocols, separate the **byte stream** from **application messages**. A classic framing format is a **length prefix**: send a 4-byte unsigned big-endian length header, followed by exact payload bytes.

~~~text
+-------------------------------+-----------------------+
| 4-byte length (big-endian)    | payload length bytes  |
+-------------------------------+-----------------------+
~~~

### 21.1. Bounded Echo Server Example

~~~python
import asyncio

MAX_FRAME = 1_048_576  # 1 MiB payload limit per example protocol


async def handle_client(reader, writer):
    try:
        while True:
            try:
                header = await reader.readexactly(4)
            except asyncio.IncompleteReadError as exc:
                if exc.partial == b"":
                    break  # Clean EOF before starting a new header
                raise ConnectionError("Truncated header") from exc

            length = int.from_bytes(header, byteorder="big")
            if length > MAX_FRAME:
                raise ValueError("Frame exceeds limit")

            payload = await reader.readexactly(length)

            response = len(payload).to_bytes(4, "big") + payload
            writer.write(response)
            await writer.drain()

    except (asyncio.IncompleteReadError, ConnectionError, ValueError):
        pass  # Illustrative sample: production must log and enforce policy.
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass


async def main():
    server = await asyncio.start_server(handle_client, "127.0.0.1", 8765)

    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())
~~~

**Scope notes:** listens only on loopback, omits auth/TLS, rate limiting, idle timeouts, full operational error logging, and connection caps. Never expose unmodified on the public Internet.

### 21.2. Why Use `readexactly`?

`readexactly(4)` accumulates all 4 header bytes or raises `IncompleteReadError` on premature EOF. Then `readexactly(length)` collects the exact payload length.

**Validate `MAX_FRAME` before allocating/reading `payload`**, stopping untrusted peers from sending a giant length header to trigger OOM.

### 21.3. `writer.write` vs. `writer.drain`

- `writer.write(data)` enqueues bytes into the runtime's send buffer synchronously.
- `await writer.drain()` enforces flow control: pausing when write buffers exceed high watermarks until drained back down.

`drain` is **not a remote application ACK**, proving neither peer parsing nor storage persistence.

### 21.4. Async Still Needs EOF, Timeouts, and Error Handling

If a peer sends 2 bytes and goes silent without closing, `readexactly(4)` hangs forever unless bounded by deadlines. Real servers need **idle timeouts**, slowloris defenses, connection caps, and clean cancellation.

### 21.5. "Creating a Coroutine" Is Not "Creating a Thread"

`asyncio.start_server` multiplexes connections on one event-loop thread, advancing coroutines across `await` points while CPU-heavy handlers still block all siblings on that thread.

## 22. File I/O and Async: Look Beneath the Surface

A file operation can be:

- Executed **blocking** on the current thread.
- Dispatched to a **worker thread pool** returning a future to the event loop.
- Submitted through OS async completion APIs (`io_uring`, IOCP) where supported by kernel, filesystem, and runtime.
- Accessed via **`mmap`**, potentially incurring synchronous page faults without explicit `read` syscalls.

### 22.1. Python `asyncio.to_thread` with Blocking File Calls

~~~python
import asyncio


def count_lines(path: str) -> int:
    with open(path, "r", encoding="utf-8") as f:
        return sum(1 for _ in f)


async def main():
    count = await asyncio.to_thread(count_lines, "sample.txt")
    print("lines =", count)


# asyncio.run(main()) runs only when sample.txt exists.
~~~

Here `count_lines` runs **blocking file I/O inside a worker thread**, freeing the event loop to process other coroutines while awaiting the future. Do not cite this as proof the kernel performed threadless async disk I/O.

### 22.2. Worker Pools Are Finite

If 10,000 file tasks hit a small worker pool, tasks queue up. Returning a future quickly never means 10,000 disk operations run simultaneously; manage:

- Worker count.
- Queue bounds.
- Buffer and pending object memory.
- Deadlines and cancellation.
- Context switching and open FD counts.

### 22.3. Canceling `await` Does Not Kill the Blocking Syscall in the Worker

Canceling a coroutine awaiting `to_thread(...)` **does not abort the blocking `read` already running inside the thread pool worker**. That worker keeps executing until finished, so design explicit resource closing/cancellation safely.

### 22.4. Page Cache Hits Do Not Make Regular Files Non-Blocking

A file read returning fast from the page cache still uses a **blocking API contract**; cold misses or metadata locks still block. "Usually fast" never means "guaranteed non-blocking."

## 23. Comparing Four I/O Coordination Models

| Model | Organization | Strengths | Risks / Tradeoffs |
| --- | --- | --- | --- |
| **Sequential blocking** | One thread runs `read`/`write` one by one | Simple, direct code | One slow I/O stalls all other work |
| **Multi-threaded blocking** | Thread per connection/task | Simple sync APIs and legacy libraries | Stack RAM, switches, locks, pool limits |
| **Non-blocking + readiness loop** | Few threads handle many descriptors via events | Scales to huge idle/I/O connection counts | State machines, partial I/O, backpressure, fairness |
| **Async completion / coroutines** | Submit I/O, await future/completion | Clean expression of concurrent waits | Runtime constraints, cancellation, buffer lifetimes |
| **Hybrid** | Event loop + CPU/file worker pools + async DB | Balances I/O scale and compute/blocking libs | Multiple queues and operational complexity |

### 23.1. No Model Is "Always Best"

A CLI reading one file and exiting needs no event loop. A server holding tens of thousands of mostly idle sockets thrives on readiness/async. Heavy compute needs process pools or native threads across cores.

### 23.2. What Metrics to Measure

- Active open connections / tasks.
- Thread count and memory overhead.
- Syscall rates and context switches.
- Throughput and p50/p95/p99 latencies.
- Queue depth and would-block event counts.
- CPU utilization and starved tasks.
- I/O byte volume, cache hit rate, page faults, DB/network latency.

Never cite raw requests/sec while ignoring error rates, timeouts, corruption, or FD leaks.

## 24. Backpressure: When Producers Outpace Consumers

Suppose a client pushes 100 MB/s while the server processes 10 MB/s steadily. Without **slowing the producer** or bounding queues, pending bytes grow by:

\[
100-10=90\text{ MB/s}
\]

unboundedly—reaching **900 MB** in 10 seconds before hitting caps or OOM.

### 24.1. Backpressure Is a Rate-Control Signal

Backpressure propagates through:

- Full socket send buffers blocking `send`.
- Non-blocking `send` returning would-block.
- `await writer.drain()` suspending writes.
- Bounded application queues blocking `put` or rejecting entries.
- Transport receive-window reduction or protocol rate-limit signals.
- Returning HTTP overload status (e.g., 429/503) rather than buffering endlessly.

### 24.2. Bounded Queues in `asyncio`

~~~python
import asyncio

queue = asyncio.Queue(maxsize=100)


async def producer(items):
    for item in items:
        await queue.put(item)  # Waits when queue is full.


async def consumer():
    while True:
        item = await queue.get()
        try:
            await process_item(item)
        finally:
            queue.task_done()
~~~

Conceptual pattern (`process_item`, shutdown signal, and task cleanup omitted): `maxsize` caps queue depth and `await queue.put` applies backpressure automatically.

**Caution:** `maxsize=100` bounds **item count**, not total byte size. If each item holds multi-megabyte payloads, RAM can still spike—enforce **byte budgets** too.

### 24.3. Backpressure Differs from Dropping Data

On overload, systems choose among:

1. **Wait (backpressure):** preserves data while raising latency.
2. **Reject:** fails fast with explicit overload status.
3. **Drop:** discards non-critical telemetry per contract.
4. **Coalesce/overwrite:** keeps only latest state updates.
5. **Spill to disk:** buffers persistently at higher I/O and operational cost.

Never silently drop financial or grading records; overflow policy is a **business decision**.

## 25. TCP Flow Control, Congestion Control, and Buffers

A TCP connection maintains buffers on both endpoints:

~~~text
Sending application
    |
    v
Kernel send buffer
    |
    v
TCP stack / network
    |
    v
Peer kernel receive buffer
    |
    v
Receiving application
~~~

### 25.1. Flow Control

TCP's **receive window** prevents fast senders from overflowing a slow receiver's kernel buffer. If the peer app reads slowly, its receive buffer fills and advertises a shrinking window back to the sender.

### 25.2. Congestion Control

**Congestion control** separately paces sending based on **network path congestion** (packet loss/ECN/RTT). Even with plenty of receiver buffer free, congested networks throttle send rates.

### 25.3. Successful `send` Is Not Application Receipt

Even when the local kernel accepts all bytes into its send buffer, you do not know whether the peer:

- Received all TCP segments.
- Called `recv` to read them.
- Parsed the message successfully.
- Committed updates to its database.

**End-to-end guarantees** require message IDs, application acknowledgments, timeouts/retries, and deduplication.

### 25.4. TCP Never Preserves Message Boundaries

Two calls `send(b"A")` and `send(b"B")` may arrive in one `recv` as `b"AB"`, or `send(b"HELLO")` may split across multiple `recv` calls.

Never assume "one `recv` equals one message."

## 26. Buffers, Text Encoding, and Multi-Byte Character Splits

Networks carry **bytes** while apps manipulate **Unicode strings**. Single Unicode characters often span multiple UTF-8 bytes.

Example:

~~~python
message = "đ"
encoded = message.encode("utf-8")
print(encoded)       # b'\xc4\x91' in bytes representation
print(len(encoded))  # 2
~~~

Those two UTF-8 bytes can arrive across **two separate `recv` calls**. Decoding each chunk independently corrupts multi-byte characters at chunk borders.

### 26.1. Use Incremental Decoders or Decode Whole Frames

Two clean solutions:

- Buffer raw `bytes` until a **complete framed payload** arrives, then decode once.
- Use an **incremental decoder** (`codecs.getincrementaldecoder("utf-8")`) carrying partial trailing bytes across chunks.

Never assume `len(text)` (characters) equals `len(text.encode("utf-8"))` (bytes).

### 26.2. Buffers Do Not Define Protocol Framing

Applications must enforce **wire framing** explicitly:

- Delimiters like `\n` with clear escaping.
- Explicit length prefixes.
- Structured record headers with checksums.
- Stateful streaming parsers.

Always enforce **max lengths**, truncated-stream checks, invalid byte handling, timeouts, and slow-sender limits.

## 27. Timeouts and Deadlines: Bounding Wait Times

I/O waits hang indefinitely on dead peers, network partitions, or overload. A **timeout** caps one operation/step; a **deadline** sets the latest wall-clock/monotonic point by which the **entire workflow** must finish.

### 27.1. Per-Operation Timeout Differs from End-to-End Deadline

Suppose receiving a message requires:

1. Reading a 4-byte header.
2. Reading a 100-byte payload.
3. Writing a reply.

Giving each step a fresh **5-second timeout** allows total duration to reach **15+ seconds** (or far more across many partial reads), violating a 5-second SLA even though no single step timed out.

Enforcing a **5-second end-to-end budget** requires checking one shared **overall deadline** across all steps.

### 27.2. Python `asyncio.timeout` Across Multi-Step Blocks

On **Python 3.11+**:

~~~python
import asyncio


async def exchange(reader, writer, payload: bytes) -> bytes:
    async with asyncio.timeout(5.0):
        writer.write(len(payload).to_bytes(4, "big") + payload)
        await writer.drain()

        header = await reader.readexactly(4)
        length = int.from_bytes(header, "big")
        if length > 1_048_576:
            raise ValueError("Response too large")
        return await reader.readexactly(length)
~~~

`asyncio.timeout(5.0)` bounds the **entire enclosed block**, not each individual `await`, raising `TimeoutError` outside if exceeded cleanly.

Production code still adds connection cleanup, transport errors, payload checks, and safe retry rules.

### 27.3. Timeouts Do Not Cancel Remote Work

Client timeouts only prove **no reply arrived in time**. The server may have already:

- Received part or all of the request.
- Waited on its database.
- Committed changes before the response packet dropped.

Never treat a client timeout as proof of "no side effect"—especially on **payments, orders, or grading**.

### 27.4. Use Monotonic Clocks for Deadlines

Measure remaining budget with a **monotonic clock** immune to wall-clock NTP/manual jumps:

~~~text
deadline = monotonic_now + 5s

before each wait:
    remaining = deadline - monotonic_now
    if remaining <= 0:
        timeout
    else:
        wait(maximum=remaining)
~~~

Never sum independent per-call timeouts when enforcing a global deadline.

## 28. Cancellation: Stopping a Wait Does Not Roll Back I/O

**Cancellation** asks a task to stop. In async runtimes, cancellation interrupts at `await` points so `finally` blocks can clean up.

### 28.1. `finally` Cleanup

~~~python
import asyncio


async def communicate(reader, writer):
    try:
        data = await reader.read(4096)
        return data
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass
~~~

`finally` runs on normal exit, errors, and task cancellation—yet **never runs on sudden `SIGKILL` or power failures**.

### 28.2. Canceling an Async Task Differs from Stopping Worker Threads

Canceling a coroutine waiting on `asyncio.to_thread` **leaves the worker thread's blocking syscall running** until completion—potentially causing side effects after the request timed out.

### 28.3. Remote Cancellation Requires Protocol Support

Canceling a DB query or RPC client-side only aborts client waiting unless the protocol/driver transmits cancellation downstream—and even then, **committed transactions cannot be un-committed by client cancellation**.

### 28.4. Sensitive Buffers

Canceled request buffers may linger in RAM until overwritten. Sensitive secrets require specialized zeroization-aware libraries rather than assuming `del data` or GC scrubs RAM immediately.

## 29. Retries, Idempotency, and "Not Knowing What the Peer Did"

When I/O fails or times out, retrying blindly duplicates side effects.

### 29.1. A Timed-Out Grade Update

~~~text
Client                     Server                    Database
  | POST complete S-101       |                         |
  |-------------------------->|                         |
  |                           | COMMIT completed=true   |
  |                           |------------------------>|
  |                           |       OK                |
  |                           |<------------------------|
  |<--- response dropped -----X                         |
  |                           |                         |
  | TIMEOUT                   |                         |
  | retry POST ...            |                         |
~~~

If the endpoint naively does `completed_count += 1` per POST, retrying **increments twice**.

### 29.2. Idempotency Keys

Attach a **unique operation identifier**:

~~~json
{
  "request_id": "req-2026-0001",
  "student_id": "S-101",
  "lesson_id": "CS-05",
  "action": "complete"
}
~~~

The server records `request_id` atomically alongside the business commit. Retries with the same `request_id` return the stored outcome without re-applying mutations.

**Critical rule:** deduplication must be **durable and atomic with the business mutation**. Generating a UUID client-side without persistent server-side checks provides zero idempotency.

### 29.3. At-Most-Once and At-Least-Once

- **At-most-once:** avoids duplicates, risking missed execution on failures.
- **At-least-once:** retries until confirmed, requiring consumers to handle duplicates.
- **"Exactly-once"** is meaningful only within a **defined scope and mechanism** (e.g., atomic transactional deduplication)—never guaranteed merely by TCP or async frameworks.

### 29.4. Bounded Retries and Backoff

Immediate retry storms hammer struggling servers. Sound policies use:

- Retries only for **transient** errors or idempotent operations.
- **Exponential backoff with jitter**.
- Retry caps and an **overall deadline**.
- Idempotency guarantees.
- Monitoring retry amplification and server load.

Never blindly retry authentication errors, validation failures, or permanent conflicts.

## 30. Database I/O: Waiting on Queries Is Waiting on I/O

A DB query traverses:

~~~text
App
 |
 v
DB driver / connection pool
 |
 v
Socket + network
 |
 v
DB server: parse, locks, buffer pool, disk, CPU
 |
 v
Result packets
 |
 v
App parse / process
~~~

### 30.1. Blocking Drivers

A synchronous DB call:

~~~python
rows = db_connection.execute(query)
~~~

suspends the calling thread while waiting for network/server results; other threads run, yet this thread waits.

### 30.2. Async Drivers

An illustrative async API:

~~~text
rows = await db.execute(query, params)
~~~

allows the event loop to run other coroutines while waiting, assuming true async socket integration underneath.

**Async DB drivers do NOT make SQL queries execute faster on the DB server.** Lock waits, full table scans, and slow disks keep query latency just as high.

### 30.3. Connection Pools Are Finite Resources

If 1,000 coroutines contend for a 10-connection DB pool, 990 coroutines wait for a free connection. Async does not grant infinite free DB connections; size pools carefully against DB capacity and concurrency.

### 30.4. Streaming Results Instead of Buffering All Rows

Server-side cursors / streaming fetch batches incrementally, cutting peak app RAM on huge result sets at the price of holding DB connections/transactions open longer.

### 30.5. Transactions vs. Query Completion

Finishing `await db.execute(...)` inside an explicit transaction does not commit changes until `COMMIT` completes—nor does `COMMIT` automatically prove remote async replicas or backups finished.

## 31. Logging and Files: Throughput, Latency, and Durability

Services emit massive log/event streams balancing three competing goals:

1. **Throughput:** records written per second.
2. **Visibility latency:** how quickly new entries appear to readers.
3. **Durability:** surviving crashes/power loss per contract.

### 31.1. Batched Buffering

Batching logs cuts syscalls and storage overhead, yet un-flushed **user-space buffers** vanish if a process crashes abruptly.

### 31.2. Line-by-Line Flushing

Flushing each line speeds visibility through library buffers while raising syscall cost and still lacking disk persistence without sync.

### 31.3. Batched `fsync`

Durable logs sync either **per record** (strict durability, high write overhead) or **per batch/group commit** (higher throughput, bounded loss window on crash). No universal frequency fits every system.

### 31.4. Keep Blocking Logging Out of Event Loops

Synchronous blocking disk writes directly inside an event loop stall network sockets. Offload logs through a **bounded async queue** with an explicit full-queue policy (block, shed debug logs, or fail—never silently drop mandatory audit logs).

## 32. Zero-Copy and `mmap`: Avoiding Redundant Copies

**Zero-copy** covers techniques minimizing **data copies across user/kernel buffers**, not eliminating all physical bus movement in hardware.

### 32.1. Conventional Path

Reading a file and sending over a socket:

~~~text
Storage -> page cache -> user buffer -> socket buffer -> NIC
~~~

Conceptual diagram: OSes/drivers also use DMA and scatter-gather I/O, so arrows are logical stages rather than literal CPU `memcpy` loops each time.

### 32.2. `sendfile` and Similar Mechanisms

On supporting OSes, `sendfile` transfers bytes directly between page cache and socket buffers without copying into **application user-space buffers**.

Benefits: fewer CPU copies, lower user RAM pressure, faster static file serving. Limits: kernel/FS support varies, and userspace encryption like TLS often still requires user-space copies unless kernel-offloaded TLS is configured.

### 32.3. `mmap`

`mmap` maps files into virtual addresses so accesses avoid `read` syscalls per slice. Still:

- Reads can trigger **page faults**.
- Pages may load synchronously from storage.
- Mappings must stay valid during use.
- Modified pages need explicit sync (`msync`/flush rules).
- Concurrent file truncation causes platform-specific faults/errors.

**Memory-mapped I/O is NOT guaranteed non-blocking or zero-I/O.**

### 32.4. Buffer Ownership with Async Completion

When submitting async completion I/O (`io_uring`, IOCP) passing a buffer pointer, code must keep that buffer **alive and unmodified** per contract until the completion event fires. Freeing or reusing buffers prematurely causes silent memory corruption.

## 33. Safety and Security for Untrusted I/O

I/O bugs compromise **correctness and security**, not merely speed:

### 33.1. Never Blindly Trust Length Prefixes

If a peer sends a 4 GiB frame length while your limit is 1 MiB, **reject before allocating memory**. Never allocate first and check bounds afterward.

### 33.2. Slow Clients

Malicious or degraded clients trickle 1 byte slowly to tie up sockets/buffers. Defend with:

- Idle timeouts.
- Per-header and per-payload deadlines.
- Concurrent connection caps.
- Minimum byte-rate limits.
- Bounded read/write buffers.
- Admission control and overload shedding.

### 33.3. Compression Bombs

Checking compressed payload length is insufficient when decompression expands megabytes into gigabytes. Bound **compressed size, decompressed output, CPU time, and nesting depth**.

### 33.4. UTF-8 Multi-Byte Splits

Wait for trailing bytes or use stateful incremental decoders rather than dropping split characters arbitrarily.

### 33.5. TLS Is a Stateful Layer Above TCP

Even when a TCP socket signals readable/writable, a **TLS handshake or key renegotiation** may require opposite-direction network reads/writes before plaintext progress continues. Integrate TLS state machines ("want-read" / "want-write") properly with event loops rather than treating TLS sockets like raw plaintext TCP.

### 33.6. Event-Driven Is Not a Security Boundary

Event loops reduce per-connection thread overhead; they do **not** provide authentication, authorization, flood protection, safe parsing, or transactional safety on their own.

## 34. Measuring I/O Performance: Throughput, Latency, and Little's Law

Track at least two orthogonal axes:

- **Throughput:** bytes or requests processed per second.
- **Latency:** time from request start to defined completion milestone.

High throughput can coexist with terrible **tail latency** under deep queuing.

### 34.1. Average Latency vs. Percentiles

99 requests at 10 ms plus 1 request at 5 seconds cannot be understood from one average. Track **`p50`, `p95`, `p99`**, and timeout counts to expose **tail behavior**.

### 34.2. Little's Law in Steady State

Under steady-state assumptions:

\[
L=\lambda W,
\]

where `L` is average in-flight items, \(\lambda\) is average arrival/completion rate, and `W` is average time inside the measured scope.

At **200 requests/second** averaging **0.05 seconds** residency:

\[
L=200\times0.05=10.
\]

This connects **steady-state averages**, without dictating queue sizes or guaranteeing p99 latency under bursty loads.

### 34.3. High Async Concurrency Still Uses Substantial Buffer RAM

Suppose **1,000 connections** each buffer **256 KiB** in memory:

\[
1000\times256\text{ KiB}=250\text{ MiB}.
\]

Payload buffers alone take ~**250 MiB**, before counting Python objects, sockets, coroutines, or kernel buffers. Fewer threads do **not** automatically mean tiny RAM usage.

### 34.4. Bottlenecks Span Layers

| Observation | Hypothesis to Test |
| --- | --- |
| Low CPU, many waiting threads | Blocking I/O or lock contention |
| High CPU spinning on `EAGAIN` | Busy polling without readiness wait |
| Steadily growing queues | Producers outpacing consumers |
| TCP socket send buffers full | Slow peer or congested network |
| Cold file reads slow, repeats fast | Page cache misses vs. hits |
| High event-loop lag | CPU-bound callback or sync call blocking loop |
| High DB tail latency | Pool wait, locks, query plans, storage I/O |
| RSS climbing with connection count | Unbounded buffers/tasks or leaks |
| High throughput yet slow UX | Over-batching or deep queuing inflating latency |

Each row is a **hypothesis**, confirmed via metrics, traces, and representative tests.

### 34.5. Benchmarking I/O Models Fairly

When comparing a thread pool vs. an event loop:

1. Enforce identical protocols and validation.
2. Match payload sizes, connection counts, and datasets.
3. Verify identical outputs and error rates.
4. Measure throughput, latency percentiles, RAM, CPU, and timeouts together.
5. Separate CPU-bound vs. I/O-bound phases.
6. Keep heavy logging out of only one variant.
7. Watch FD limits, DB pools, OS caps, and peer capacity.
8. Sweep across load levels instead of cherry-picking one peak point.

**Never declare "async is always faster"**: gains depend on overlapping I/O wait, handler complexity, runtime overhead, and downstream limits.

## 35. Readiness Example with `select`: Reading Only Ready Sockets

To contrast **waiting for readiness** with **reading bytes**:

~~~python
import select

def handle_ready(sockets):
    """sockets is a list of connected, non-blocking TCP sockets."""
    readable, _, _ = select.select(sockets, [], [], 1.0)

    for sock in readable:
        try:
            data = sock.recv(4096)
        except BlockingIOError:
            continue  # Readiness may flip before recv runs.

        if data == b"":
            print("peer closed sending")
        else:
            print("received", len(data), "bytes")
~~~

**Assumptions:** `sockets` holds valid connected non-blocking TCP sockets; this demonstrates one pass without accept loops, cleanup/unregistration, framing, or full error handling.

### 35.1. Step by Step

1. `select.select(..., 1.0)` waits up to ~1 second for readiness, returning empty lists on timeout.
2. For each `sock` in `readable`, the app calls **`recv`** to read bytes.
3. If readiness changed and `recv` raises `BlockingIOError`, never misread it as EOF.
4. If `recv` returns `b""` (with positive request count on TCP), handle EOF/half-close.
5. Positive bytes feed into a **protocol framing buffer**, never treated as an automatic whole message.

### 35.2. Why Isn't This a Complete Server?

A production server also needs:

- Listening sockets and accepting new connections.
- Adding/removing closed or active sockets from selector registration.
- Per-connection outbound queues and partial-send handling.
- Protocol parsers, length caps, and timeouts.
- Offloading CPU-heavy work off the loop.
- Logging, metrics, error recovery, and resource cleanup.
- Connection limits and backpressure.

**Readiness is a scheduling mechanism**, not an entire application protocol or server framework.

## 36. Capstone Scenario: Recording Learning Progress Over the Network

Suppose **COMPUTER_SCIENCE_FUNDAMENTALS** ingests thousands of events:

~~~text
student_id = S-101
lesson_id  = OS-07
event      = completed
request_id = evt-0001
~~~

Each event must be validated, persisted idempotently in a DB, and acknowledged to the client.

### 36.1. Data Path

~~~text
                  CLIENT
                    |
                    | TCP/TLS: length + payload
                    v
             RECV SOCKET BUFFER
                    |
                    v
           APP RECEIVE/FRAME BUFFER
                    |
                    | full header + full payload
                    v
          PARSE / AUTH / VALIDATE
                    |
                    v
        BOUNDED WORK QUEUE / LIMITER
                    |
                    v
             ASYNC DB QUERY
                    |
                    | transaction + request_id
                    v
             COMMIT RESULT
                    |
                    v
             RESPONSE BUFFER
                    |
                    v
         TCP SEND + writer.drain
                    |
                    v
                  CLIENT
~~~

Every arrow carries **its own buffers, waits, errors, and limits**. Nothing turns the whole flow into one automatic atomic operation.

### 36.2. Request State Machine

~~~text
NEW
 |
 v
RECEIVING_HEADER
 | 4 bytes received
 v
RECEIVING_PAYLOAD
 | n bytes received, n within limit
 v
VALIDATING
 | valid and authorized
 v
WAITING_FOR_DB_CAPACITY
 | acquired pool slot/connection
 v
COMMITTING
 | commit or return stored result for request_id
 v
QUEUED_RESPONSE
 | room in send buffer
 v
SENDING
 | handed to transport API
 v
FINISHED

Any state can transition to ERROR / TIMEOUT / CANCELLED.
~~~

**`FINISHED`** reflects **server-side handling** per contract; the client confirms completion only upon reading and parsing the reply, never from its own `send` call.

### 36.3. Why Enforce Multiple Caps?

| Resource | Illustrative Cap | Reason |
| --- | --- | --- |
| Header | Fixed 4 bytes | No oversized preallocation before checking length |
| Payload | Max 1 MiB | Caps client-driven allocation |
| Connections | Capacity-bounded | Prevents FD and RAM exhaustion |
| Active DB requests | Semaphore / bounded pool | Prevents overloading DB |
| App queue | Bounded queue + byte budget | Enforces backpressure |
| Read duration | Header/payload deadlines | Stops slowloris clients |
| DB query duration | Driver timeouts | Preserves request SLA budget |
| Response queue | Per-connection quota | Stops slow readers inflating server RAM |

Specific numbers are **engineering choices**, not universal constants.

### 36.4. Common Bug: Equating Writable Socket with Processed Request

Even after `writer.write(response)` and `await writer.drain()` succeed, that only reflects **local server send-buffer progress**—never proving the client read, saved, or acted on the response without disconnects.

Bind **business success** strictly to durable DB commits, never to socket write timing.

### 36.5. Handling Timeouts Mid-Transaction

If a client times out waiting on DB commit and retries `request_id="evt-0001"`:

1. Server looks up `request_id` in durable deduplication storage.
2. If already applied, return the stored result cleanly.
3. If unseen, execute update atomically with concurrency control and save `request_id` in the same transaction.
4. If DB state is indeterminate, return a retryable/pollable status per contract.

Keeping an in-memory `seen = set()` fails across multiple server instances and restarts.

### 36.6. Choosing the Right I/O Model

- **Few connections:** blocking I/O on one or a few threads is simple and effective.
- **Many long-waiting connections:** non-blocking + event loop / async APIs cut thread overhead.
- **Blocking files or legacy sync libraries:** isolate in bounded worker pools.
- **Heavy CPU parsing/transforms:** offload to process pools so the event loop stays responsive.
- **DB bottleneck:** cut queries, tune SQL/indexes/transactions, cap concurrency; switching sync→async alone never speeds up slow queries.

### 36.7. What to Measure Post-Rollout

- End-to-end latency `p50`/`p95`/`p99` and timeout rates.
- Active connections, tasks, and pending bytes.
- App queue wait and DB pool wait times.
- Would-block/partial I/O rates and event-loop lag.
- RAM per connection/request.
- Parse errors, connection resets, and retries.
- Deduplicated duplicate requests.
- Verified business completion accuracy.

**A fast server that double-counts completions is broken.** Optimizing I/O must preserve correctness and business invariants.

## 37. Exercises with Answers and Explanations

Try answering yourself before checking solutions. Numeric exercises use the **stated problem model**, not universal OS hardware specs.

### Exercise 1. Does Buffered Mean Blocking?

**Prompt:** A non-blocking TCP socket still uses kernel send/receive buffers. Is it buffered or unbuffered I/O?

**Answer:** It is still **buffered**. "Non-blocking" governs waiting when unready; "buffered" describes where bytes sit temporarily. Both axes are **independent**.

### Exercise 2. Does `flush()` Guarantee SSD Durability?

**Prompt:** Python runs `f.write(...)` followed by `f.flush()`. Can you guarantee bytes are durably saved on SSD?

**Answer:** **No.** `flush` clears Python's library buffer to the OS; kernel page caches and device caches still buffer writes. Persistence requires explicit sync contracts such as `fsync` per OS/filesystem/hardware guarantees.

### Exercise 3. Buffered `print`

**Prompt:**

~~~python
print("A", end="")
print("B")
~~~

Why might a user not see `A` immediately after the first line?

**Answer:** `stdout` is often buffered by library/runtime; the first call omits a newline and `flush=True`. Line/block buffering holds `"A"` until the second call or flush depending on environment.

### Exercise 4. Blocking Thread and CPU

**Prompt:** A thread blocks inside `recv`. Can you conclude it consumes 100% of a CPU core?

**Answer:** **No.** The OS normally suspends waiting threads and runs other work on the CPU. **Non-blocking busy polling** without waiting for events is what burns 100% CPU.

### Exercise 5. Does One `recv` Return an Entire Message?

**Prompt:** Peer sends 100 bytes in one `send`; receiver calls TCP `recv(100)`. Is receiving all 100 bytes in one call guaranteed?

**Answer:** **No.** TCP is a byte stream; `recv` can return fewer bytes. Loop and track progress until complete, or use `readexactly` with EOF/error handling.

### Exercise 6. EOF vs. Would-Block

**Prompt:** An open non-blocking TCP socket has no bytes available. Does `recv` normally return `b""` or report would-block?

**Answer:** While open without bytes, it reports **`EAGAIN`/`EWOULDBLOCK`** (`BlockingIOError` in Python). Returning `b""` on a positive read indicates EOF/peer write closure. Never equate the two.

### Exercise 7. Partial Read

**Prompt:** You need 10 bytes. First `recv` returns 4 bytes; second returns 3 bytes. How many remain?

**Answer:** `10 − 4 − 3 = 3` bytes. Concatenate received chunks **in order** rather than restarting at byte 0 or treating 7 bytes as complete.

### Exercise 8. Partial Send

**Prompt:** Payload is 12 bytes. `send` returns 5, 4, and 3 sequentially. What are the offsets after each step?

**Answer:** **5, 9, and 12**. Reaching offset 12 finishes handing bytes to the local send API—without yet proving the peer read them.

### Exercise 9. Would-Block Mid-Write

**Prompt:** A non-blocking socket accepted 5/12 bytes before returning `EAGAIN`. Should you resend from byte 0 once writable?

**Answer:** **No.** Resume from **offset 5**, or you duplicate the first 5 bytes already queued.

### Exercise 10. `EINTR`

**Prompt:** POSIX `write` returns `-1` with `errno=EINTR` where retries are permitted. Does this prove the file is corrupted?

**Answer:** **No.** `EINTR` signals interruption by a signal. Retry per contract while honoring deadlines, cancellation, and signal policy.

### Exercise 11. `O_NONBLOCK` on Regular Files

**Prompt:** You set `O_NONBLOCK` on a regular file before reading. Can you promise reads will never wait on storage hardware?

**Answer:** **No.** `O_NONBLOCK` behavior on regular files differs from sockets/pipes; reads still wait on page cache misses, page faults, devices, and locks.

### Exercise 12. Busy Polling

**Prompt:**

~~~python
while True:
    try:
        sock.recv(1024)
    except BlockingIOError:
        continue
~~~

Why does this burn CPU?

**Answer:** While idle, it loops `recv` syscalls and exception handling continuously without waiting on readiness—classic busy polling. Use readiness notifications or proper waits.

### Exercise 13. `select` Reports Readable

**Prompt:** `select` flags a socket readable. Does `recv(4096)` definitely return 4096 bytes?

**Answer:** **No.** Readable can mean fewer bytes, EOF, or an error. Always call `recv` and inspect the actual return value.

### Exercise 14. Does `select` Block?

**Prompt:** An event loop calls `select` with a timeout when nothing is ready. Can that thread sleep? Does that contradict non-blocking sockets?

**Answer:** Yes, **`select` waits/sleeps**, and **no, there is no contradiction**: the loop waits across **many sources at once**, while sockets themselves remain non-blocking during `recv`/`send`.

### Exercise 15. Level-Triggered

**Prompt:** A socket holds 100 readable bytes. A level-triggered handler reads 20 bytes and returns to waiting. Why does it keep getting readable events?

**Answer:** **80 bytes** remain in the buffer; the readable condition remains true under LT.

### Exercise 16. Edge-Triggered

**Prompt:** Under `epoll` ET, a handler reads one partial chunk without draining to `EAGAIN` and waits for another event. What breaks?

**Answer:** Remaining bytes may trigger no new state-change edge, causing **stalled progress / hangs**. Drain until `EAGAIN`, EOF, or error under ET rules.

### Exercise 17. Readiness vs. Completion

**Prompt:** API A says "socket is readable"; API B says "read request #17 finished with 200 bytes." Classify A and B.

**Answer:** A is **readiness notification** (caller must still call `read`/`recv`); B is **completion notification** (reporting results of already submitted work).

### Exercise 18. Does `await` Spawn a Thread?

**Prompt:** Every time Python hits `await reader.read(...)`, does the OS spawn a new thread?

**Answer:** **No.** Many coroutines multiplex on one event-loop thread, depending on underlying runtime APIs.

### Exercise 19. `time.sleep` in a Coroutine

**Prompt:** A coroutine calls `time.sleep(2)` on the event-loop thread. Do sibling coroutines on that thread slow down?

**Answer:** **Yes.** `time.sleep` blocks the OS thread. Use `await asyncio.sleep(2)` to sleep non-blockingly and yield the event loop.

### Exercise 20. Async File via Thread Pool

**Prompt:** Does `await asyncio.to_thread(read_big_file, path)` prove the kernel executed file I/O via a pure threadless async syscall?

**Answer:** **No.** `read_big_file` blocks inside a worker thread while the coroutine awaits its future so the event loop keeps running.

### Exercise 21. Task Cancellation

**Prompt:** A client cancels a coroutine awaiting `to_thread(write_file)`. Can you conclude the file was never written?

**Answer:** **No.** The worker thread may continue writing to completion. Understand cancellation boundaries and side effects.

### Exercise 22. Length-Prefix Framing

**Prompt:** A 4-byte big-endian hex header reads `00 00 01 02`. How many payload bytes follow?

**Answer:**

\[
0x0102=1\times256+2=258.
\]

Verify `258` is within frame limits and read all payload bytes before declaring a complete frame.

### Exercise 23. Split Headers

**Prompt:** Peer sends a 4-byte header, yet TCP delivers 2 bytes first and 2 bytes next. Is the data corrupted?

**Answer:** Not necessarily. TCP splits byte streams arbitrarily. Accumulate header bytes or use `readexactly(4)` with EOF and timeout checks.

### Exercise 24. Multi-Byte UTF-8

**Prompt:** `"đ"` encodes to two UTF-8 bytes arriving in separate `recv` calls. Should you run `chunk.decode("utf-8")` independently on each byte?

**Answer:** **No.** Wait for the full frame or use an **incremental decoder** preserving partial multi-byte characters across chunks.

### Exercise 25. Buffer Backlog

**Prompt:** A producer emits 80 MB/s while a consumer processes 30 MB/s and the system keeps accepting everything. Ignoring other factors, how much backlog grows after 4 seconds?

**Answer:**

\[
(80-30)\times4=200\text{ MB}.
\]

Without backpressure or caps, queues grow unsustainably.

### Exercise 26. Queue `maxsize`

**Prompt:** Does `asyncio.Queue(maxsize=100)` guarantee queued payloads stay under 100 bytes?

**Answer:** **No.** `maxsize` bounds **item count**, not cumulative byte size of objects inside the queue.

### Exercise 27. `writer.drain`

**Prompt:** `await writer.drain()` completes; is the peer guaranteed to have saved the response in its database?

**Answer:** **No.** `drain` manages local transport flow control. Knowing the peer processed business work requires an **application-level ACK**.

### Exercise 28. Timeouts and Retries

**Prompt:** A client's grade-update POST times out, so it resends the same POST. Is it guaranteed the first POST never ran?

**Answer:** **No.** The server may have committed already. Safe retries need idempotency/transactions or status lookup by `request_id`.

### Exercise 29. Per-Stage Timeouts

**Prompt:** Three sequential steps each allow a 5-second timeout. Does the whole request stay under 5 seconds?

**Answer:** **No.** Total duration can easily exceed 5 seconds. Use one shared overall deadline bounding remaining time across stages.

### Exercise 30. Little's Law

**Prompt:** A steady-state service completes 150 requests/second averaging 80 ms residency. What is average in-flight request count?

**Answer:**

\[
L=150\times0.08=12.
\]

This represents a steady-state average under Little's Law, not p99 concurrency or max capacity.

### Exercise 31. File Writes and `fsync`

**Prompt:** Why might a service running `f.write(...); f.flush()` still need `os.fsync`?

**Answer:** `flush` clears library buffers, whereas `fsync` asks the OS/filesystem to sync to storage per contract—accounting for metadata and device policies where durability matters.

### Exercise 32. Model for Few Connections

**Prompt:** A CLI reads one small file and exits. Must it use an event loop to be faster?

**Answer:** **No.** Plain blocking I/O is simpler and plenty fast. Async helps when overlapping many independent waits.

### Exercise 33. Model for Many Network Connections

**Prompt:** A service holds thousands of mostly idle sockets. Why does an async/readiness event loop help?

**Answer:** A few threads can **multiplex thousands of sockets**, doing work only when events fire instead of dedicating a blocking thread per idle socket—while still enforcing buffer caps, backpressure, and non-blocking handlers.

### Exercise 34. CPU-Bound Handler

**Prompt:** An async handler runs 2 seconds of pure CPU calculation with zero `await`s on the event-loop thread. Do other connections suffer?

**Answer:** **Yes.** Async I/O does not parallelize CPU compute. Offload CPU-heavy work to worker/process pools.

### Exercise 35. Completion Differs from Durability

**Prompt:** An API reports "completed writing into kernel buffer." Is that enough to guarantee survival across power loss?

**Answer:** No. Understand **what milestone completion signifies** and follow storage/file/DB durability contracts explicitly.

### Exercise 36. TLS and Readiness

**Prompt:** A TCP socket reports writable. Is writing plaintext via a TLS library guaranteed to proceed without needing network reads?

**Answer:** No. TLS handshakes and renegotiations may need read/write turns; obey the TLS state machine ("want-read"/"want-write") alongside the event loop.

## 38. Common Misconceptions and Corrections

| Misconception | Correct Understanding |
| --- | --- |
| "Buffered, blocking, and async are mutually exclusive." | They describe **orthogonal axes** and combine freely. |
| "Buffered means calls never block." | Buffers are finite; flushes and full buffers still block. |
| "Non-blocking means zero buffers." | Non-blocking sockets still use kernel send/recv buffers. |
| "Non-blocking guarantees zero time spent in syscalls." | Non-blocking covers readiness waiting; locks, faults, allocations still take time. |
| "Blocking `recv` pins CPU at 100%." | OS puts waiting threads to sleep and schedules others. |
| "Blocking `read(n)` always returns `n` bytes." | Can return fewer near EOF, on streams, or after signals. |
| "TCP turns each `send` into an identical `recv`." | TCP is an unframed **byte stream**; apps need framing. |
| "Empty `recv` and `EAGAIN` mean the same thing." | `b""` means EOF; `EAGAIN` means temporarily unready. |
| "One `send` always transmits the entire buffer." | Partial sends occur; track byte offsets. |
| "Retrying a partial send should restart from byte 0." | Restarting at 0 duplicates sent bytes; resume from offset. |
| "`EINTR` is always fatal." | Interrupted syscalls can retry per contract respecting deadlines/cancel. |
| "Setting `O_NONBLOCK` makes regular disk files non-blocking." | Applies cleanly to sockets/pipes; regular files still wait on cache/faults/disk. |
| "Catching `EAGAIN` in an infinite `while` loop is event-driven." | That is CPU-burning **busy polling**; await readiness instead. |
| "`select` returning readable guarantees a full payload." | Readable can mean 1 byte, EOF, or an error. |
| "`select` blocks so it can't pair with non-blocking sockets." | `select` waits across **many sources**, while each socket stays non-blocking. |
| "Edge-triggered works like level-triggered with one read per event." | ET requires draining until `EAGAIN`/EOF to avoid stalled bytes. |
| "Writable events mean unlimited buffer space." | Only signals partial write room; partial-write loops remain required. |
| "Readiness notifies that I/O finished." | Readiness means **try now**; completion reports **finished work**. |
| "Completion always transfers all requested bytes." | Completions can report partial byte counts or errors; inspect both. |
| "Async spawns a new thread on every `await`." | Many coroutines multiplex on one event-loop thread. |
| "Async automatically parallelizes CPU work across cores." | Async overlaps I/O waits, not CPU-bound loops. |
| "Calling an `async def` function runs its body immediately." | It creates a coroutine object needing `await` or task scheduling. |
| "`await` always yields the event loop." | Already-completed awaitables can return inline without yielding. |
| "`time.sleep` inside a coroutine is non-blocking." | It blocks the OS thread running the event loop. |
| "`to_thread` uses kernel threadless async file syscalls." | It runs blocking code on a worker thread pool. |
| "Canceling `await` rolls back external I/O." | Worker threads or remote servers may continue running. |
| "`writer.drain` confirms peer processed the response." | It handles local transport flow control, not business ACKs. |
| "`flush` ensures file data survives power loss." | Library `flush` differs from OS/device `fsync` durability. |
| "Closing a socket proves the server committed." | Requires application-level ACKs and transactions. |
| "Timeout proves the server never ran the request." | Server may have committed while the reply dropped. |
| "Retrying every POST is safe." | Requires idempotency, state queries, or safe contracts. |
| "Async DB drivers speed up SQL inside the DB engine." | Async prevents stalling the app loop; DB CPU/locks/I/O stay unchanged. |
| "Queue `maxsize` caps bytes." | Usually caps **item count**, not byte sizes inside payloads. |
| "A huge buffer fixes a faster producer." | Finite buffers still fill and OOM without backpressure. |
| "Non-blocking TLS acts like plaintext sockets at every step." | Handshakes/renegotiation need state-machine read/write coordination. |
| "Zero errors in a benchmark means production safety." | Also need validation, timeouts, quotas, cancellation, security, and correctness. |
| "Async is always faster than blocking." | Depends on wait overlap, concurrency, runtime overhead, and bottlenecks. |

## 39. Checklist for Buffered, Blocking, and Async I/O Design

Before choosing APIs or reviewing an I/O flow, ask:

1. **What is the resource?** Regular file, pipe, TCP/UDP socket, device, DB, or HTTP API?
2. **Which API layer is used?** `stdio`, POSIX syscalls, Python streams, event loop, completion ring?
3. **Where are buffers?** App, library, kernel, page cache, device?
4. **What milestone does completion signify?** Buffer copy, syscall return, hardware write, or peer ACK?
5. **Can the calling thread block?** If yes, under what conditions?
6. **Is non-blocking valid for this descriptor?** Does the resource support the expected semantics?
7. **Is would-block handled separately from EOF and errors?**
8. **Do partial reads/writes advance byte offsets accurately?**
9. **Are you falsely equating one `recv` with one message?**
10. **Is message framing explicit?** Delimiter, length prefix, or stateful streaming parser?
11. **Are frame limits validated before allocating payload buffers?**
12. **Can multi-byte UTF-8 characters split across chunks?**
13. **Are `EINTR` and transport errors handled per contract?**
14. **With readiness loops, do you inspect event results via syscalls afterward?**
15. **With edge-triggered modes, do you drain until would-block/EOF?**
16. **Do you avoid permanent writable watches when send queues are empty?**
17. **With async completion APIs, do buffers stay valid and pinned until completion?**
18. **Are any blocking or CPU-heavy tasks sitting on the event-loop thread?**
19. **Are spawned tasks awaited, checked for errors, and cleaned up?**
20. **Do worker, socket, and DB pools have finite bounds?**
21. **Are app buffers/queues capped by bytes, not just item counts?**
22. **How does backpressure propagate when producers outpace consumers?**
23. **Are end-to-end deadlines paired with per-stage timeouts?**
24. **Does cancellation release resources and account for already committed side effects?**
25. **Are retries bounded with backoff and backed by idempotency?**
26. **Did you separate `flush` from `fsync`/durability?**
27. **Is the DB transaction actually committed, not merely transported?**
28. **Is there an application-level ACK if business confirmation is needed?**
29. **Are quotas enforced against slow clients, huge frames, and growing queues?**
30. **With TLS, are handshake want-read/want-write states integrated into the loop?**
31. **Are errors logged cleanly without blocking the event loop?**
32. **Did you distinguish I/O concurrency from CPU parallelism?**
33. **Which metrics pinpoint bottlenecks?** Queue waits, loop lag, DB latency, CPU, bandwidth, p99?
34. **Do benchmarks preserve identical protocols, inputs, and correctness checks?**
35. **Do connection/request shutdowns release descriptors and buffers cleanly?**
36. **Do claims match your exact OS, runtime, descriptor type, and drivers?**

## 40. Core Glossary

| Term | Short Definition |
| --- | --- |
| **I/O** | Reading/writing data between programs and devices/services |
| **Buffer** | Temporary storage staging bytes to coalesce, pace, or queue transfers |
| **Buffered I/O** | I/O passing through one or more data buffer layers |
| **Unbuffered I/O** | API skipping library-level user buffers (without denying kernel buffers) |
| **User space** | Unprivileged execution realm for application code |
| **Kernel space** | Privileged OS realm managing hardware and resources |
| **Page cache** | OS-managed RAM cache holding file pages |
| **Blocking I/O** | Calls that may suspend until an I/O condition completes |
| **Non-blocking I/O** | Calls configured to return unready status instead of waiting |
| **Synchronous I/O** | Results delivered directly within the calling control flow |
| **Asynchronous I/O** | Work submitted upfront with results delivered later via future/callback/completion |
| **File descriptor** | Integer referencing an open resource in a POSIX process |
| **System call** | Protected entry invoking OS kernel services |
| **Stream** | Ordered byte/data sequence preserving no automatic message boundaries |
| **Partial read** | Read returning fewer bytes than requested limit |
| **Partial write** | Write accepting only a prefix of provided data |
| **EOF** | End of File/Stream per API state signaling no remaining bytes |
| **`EAGAIN`/`EWOULDBLOCK`** | Non-blocking status meaning operation cannot advance without waiting |
| **`EINTR`** | POSIX error signaling interruption by a signal per rules |
| **`O_NONBLOCK`** | POSIX flag enabling non-blocking mode on supporting descriptors |
| **Readiness** | Signal indicating an operation can likely proceed without blocking |
| **Completion** | Signal reporting a submitted I/O request finished with byte count/status |
| **`select`/`poll`** | POSIX APIs waiting for readiness across descriptor sets |
| **`epoll`/`kqueue`** | Scalable event/readiness APIs on Linux and BSD/macOS respectively |
| **IOCP** | Windows completion notification architecture |
| **`io_uring`** | Linux ring-buffer submission/completion I/O interface where supported |
| **Event loop** | Coordinator waiting on events and dispatching non-blocking handlers |
| **Level-triggered** | Fires readiness whenever the condition currently holds |
| **Edge-triggered** | Fires on readiness transitions; typically requires draining until would-block |
| **Busy polling** | Repeatedly retrying unready calls in a tight loop, wasting CPU |
| **Callback** | Function invoked when an event or result arrives |
| **Future / Promise** | Object representing pending or completed async results |
| **Coroutine** | Suspendable/resumable function scheduled by a runtime |
| **`async`/`await`** | Language syntax organizing asynchronous coordination |
| **Concurrency** | Multiple tasks making overlapping/interleaved progress over time |
| **Parallelism** | Multiple tasks executing simultaneously across distinct cores |
| **Thread pool** | Bounded group of worker threads serving queued tasks |
| **Backpressure** | Pacing producers when consumers cannot keep up |
| **Flow control** | Transport/protocol pacing protecting receiver buffers |
| **Congestion control** | Network pacing adapting to path congestion |
| **High/low watermarks** | Buffer thresholds pausing and resuming writes |
| **Message framing** | Structuring message boundaries inside a byte stream |
| **Length prefix** | Fixed-size header encoding payload byte count |
| **Flush** | Pushing data through a stream buffer layer per contract |
| **`fsync`** | Syscall syncing file bytes/metadata to storage per OS/FS contract |
| **Durability** | Data survival across crashes/power loss per system guarantees |
| **Timeout** | Wait limit on an individual operation/stage |
| **Deadline** | Latest timestamp allowed for overall workflow completion |
| **Cancellation** | Request to halt a task (never automatically undoing remote effects) |
| **Retry** | Re-attempting failed work with bounded limits and deduplication |
| **Idempotency** | Re-applying an operation produces no duplicated business side effects |
| **Acknowledgment** | Protocol confirmation that a layer reached a defined milestone |
| **Queue length** | Pending items/bytes waiting per measurement scope |
| **Throughput** | Requests or bytes completed per unit time |
| **Latency** | Elapsed time across a measured operation |
| **Tail latency** | High-percentile delays such as p95/p99 |
| **Zero-copy** | Techniques minimizing redundant user/kernel buffer copies |
| **`mmap`** | Mapping files/memory into virtual address spaces |
| **TLS** | Transport security protocol with its own stateful read/write machine |

## 41. Conclusion: Always Ask "Who Waits Where" and "Which Layer Completed?"

**Buffered I/O** governs **which buffers data passes through**. It cuts syscalls and shapes throughput/visibility without making operations synchronous or asynchronous on its own.

**Blocking I/O** lets the calling thread **wait** until completion rules hold, while **non-blocking I/O** reports temporary unreadiness and returns immediately. Pairing non-blocking descriptors with **readiness notifications** lets an event loop juggle thousands of sockets without dedicating a blocked thread to each.

**Asynchronous I/O** separates **initiating work from receiving results later** via completions, futures, callbacks, or coroutines. It does not magically spawn threads, parallelize CPU math across cores, or eliminate queues and buffers.

Core principles for reliable real-world software:

- **Verify actual bytes transferred**: streams experience partial I/O, EOF, would-block, and errors.
- **Define explicit message framing**: TCP moves bytes, never application messages.
- **Enforce backpressure**: producers must never grow queues unboundedly when consumers lag.
- **Bound deadlines, cancellation, and retries cleanly**: timeouts never prove remote cancellation or uncommitted state.
- **Separate completion milestones by layer**: `flush`, syscall completion, durable storage sync, and application ACKs are distinct guarantees.
- **Measure the true bottleneck**: async helps when overlapping I/O waits or cutting thread footprint, not merely for trendier syntax.

Whenever reading I/O code, keep asking: **"Which buffer currently holds the bytes, which thread waits, which milestone completed, and what must hold before business logic declares success?"**
