# Managing Files, Sockets, Locks, and Cleaning Up Bounded Resources

A program can still have plenty of RAM left and yet stop working because it **opened too many files**, **failed to close sockets**, **held a lock for too long**, or **did not return connections to a pool**. All of these incidents share one root cause: the program acquired a **bounded resource** and failed to release it at the right time.

For example, a learning platform opens a CSV file every time it generates a report. If an error branch forgets to close the file, each failing request can leave an extra file handle open. After enough requests, the process hits the operating system's handle/file descriptor limit. Another network service might accept TCP connections yet fail to close the socket when a client disconnects mid-transfer. Or a thread might hold a mutex across a slow API call, forcing other requests to wait or triggering a deadlock.

Resource management connects **state models**, **program correctness**, **operating systems**, **networking**, **databases**, **concurrency**, and **error-safe design**. In the **Programs and Memory** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, we build lifecycle models and code patterns that guarantee cleanup when a program encounters exceptions, timeouts, task cancellation, or concurrent contention.

**Principle:** Every resource acquisition must have a clear **owner**, **usage scope**, and **release path**. Assuming "the function will finish normally" is never a valid excuse to skip cleanup.

## 1. What Is a Bounded Resource?

A **resource** is something a program must acquire or manage to perform work. Some resources are logical runtime objects; many are provisioned by the operating system or external systems.

| Resource | Acquisition action | Action when finished | Risk when forgotten |
| --- | --- | --- | --- |
| File / file descriptor | open file | close; check flush/sync per goal | Handle exhaustion, buffered write failure |
| TCP/UDP socket | socket/connect/accept | close; finish protocol cleanly if needed | Descriptor exhaustion, lingering connections |
| Mutex / lock | acquire | release per protocol | Indefinite waiting, deadlock |
| Semaphore permit | acquire a slot | release held slot | Capacity starvation |
| DB connection in a pool | borrow connection | Return to pool | Pool exhaustion, hanging requests |
| Transaction | BEGIN | COMMIT/ROLLBACK | Lingering locks, unclear state |
| Thread / task / process | start/spawn | join/await/cancel/terminate per contract | Retained CPU/RAM/handles |
| Manually managed memory | malloc/new/mmap | corresponding free/delete/munmap | Leaks or memory access errors |
| Subscription / listener | Register callback | unsubscribe/remove listener | Duplicate handling, retained references |
| Temporary file | Create intermediate artifact | Delete or hand off | Disk consumption, information exposure |

**Not all resources are released the same way.** Closing a socket ends the process's authority to use that handle; it does not guarantee every TCP state across the network disappears instantly. Releasing a lock is not committing a transaction. Closing a file does not automatically mean the data is durable across a power loss.

### 1.1. Heap Memory and OS Resources Are Different

In environments with a **garbage collector (GC)**, the runtime can automatically reclaim memory of unreferenced objects. Yet object reclamation does not ensure a file or socket is closed **promptly**, or that a transaction was committed as intended.

GC timing in many runtimes is **non-deterministic**. An object wrapping a socket can survive long after code stopped using it; a finalizer might not even run if the process terminates abnormally.

**Distinguish:**
- Reclaiming **object memory**.
- Releasing **ownership of an external resource**.
- Completing **committed side effects**, such as flushing, committing, or sending messages.

These three actions are related, **not equivalent**.

### 1.2. Limits Are Multidimensional

A service may have enough RAM yet fail to open a descriptor; have enough descriptors yet exhaust the DB connection pool; or have sockets available yet lack bandwidth, CPU, or request-handling capacity.

Model of a single resource type:

\[
0\le U(t)\le C,
\]

where \(U(t)\) is the number of resources currently held at time \(t\) and \(C\) is the maximum capacity in the environment under consideration. A single real request may simultaneously occupy a socket, a DB connection, a worker slot, and memory. Raising \(C\) for one type does not automatically resolve bottlenecks in the others.

File descriptor/handle limits **depend on the operating system, configuration, and policy**; there is no universal number across all machines.

## 2. Resource Lifecycle: Acquire, Use, Release

Conceptual diagram:

~~~text
          Acquire
Unowned ----------> Owned / Active
                         |
                         | Use
                         v
                    Owned / Active
                         |
                         | Release / Close
                         v
                     Released
~~~

There are also error branches:

~~~text
Acquire fails -> no newly requested resource is owned
Use fails     -> acquired resource still needs cleanup
Release fails -> must have an error-reporting/recovery policy
~~~

For a pool, release may mean **returning the connection to the pool**, rather than closing the physical connection. For a lock, release means relinquishing exclusive access, not destroying the mutex object.

### 2.1. Ownership Invariants

Within a handle-management scope, maintain:

1. **Never use before acquire succeeds.**
2. **Never use after release**, unless reacquired by contract.
3. **Every successful acquire has a release path**, including exceptions and early returns.
4. **Never release an unowned resource** when no authority was transferred.
5. **Never close a shared resource while another component still uses it** without synchronization.
6. **When transferring ownership, the receiver must know its obligation to release.**

The lifecycle requirement can be stated as:

\[
Acquire(r)\Rightarrow Eventually\,Release(r),
\]

under conditions where the runtime remains able to run cleanup. This is not an absolute guarantee under hard process kills, power loss, or hardware failure.

### 2.2. Unsafe Pattern: Cleanup Only on the Happy Path

~~~python
def read_bad(path: str) -> str:
    file = open(path, "r", encoding="utf-8")
    data = file.read()
    file.close()
    return data
~~~

If `file.read()` raises an exception, the `close` line is skipped. An early `return` or another error branch can likewise leave the resource unclosed.

### 2.3. Safe Pattern: Scoped Ownership

~~~python
def read_text(path: str) -> str:
    with open(path, "r", encoding="utf-8") as file:
        return file.read()
~~~

`with` creates an **ownership scope**: whether leaving the block normally or via a standard Python exception, the context manager runs its exit/cleanup logic.

This does not guarantee the **read itself succeeds**. Exceptions can still propagate, but the cleanup path is deterministic.

### 2.4. Distinguishing Acquire Failures From Usage Failures

~~~python
def process(path: str) -> str:
    with open(path, "r", encoding="utf-8") as file:
        return file.read().strip()
~~~

If `open` fails, no valid file handle exists to close. If `open` succeeds and `read` fails, the context manager invokes the close step on block exit.

A harder case is acquiring **multiple resources sequentially**: if acquiring the second fails, the first must still be released.

## 3. Ownership, Aliases, and API Contracts

A handle can be assigned to multiple names or passed through several functions. Distinguish **referencing an object** from **owning the right to close a resource**.

### 3.1. One Socket, Multiple Names

~~~python
import socket

sock = socket.socket()
alias = sock

assert alias is sock
sock.close()
assert alias.fileno() == -1
~~~

`sock` and `alias` are two names referencing the same socket object. Closing via `sock` leaves `alias` no longer holding a valid socket for further operations. One cannot adopt a convention like "any function that receives a handle may close it" without defining ownership.

### 3.2. Owned, Borrowed, and Transferred

| Role | Typical rights | Responsibility |
| --- | --- | --- |
| **Owned** | Use and govern lifecycle | Cleanup when no longer needed |
| **Borrowed** | Use within granted scope | Do not close the owner's resource |
| **Transferred** | Receive handed-off ownership | Receiver assumes release obligation |

In C++/Rust, types and ownership rules express part of this at compile time. In Python/JavaScript, passing a reference usually **does not communicate ownership transfer**, so APIs and documentation must be explicit.

### 3.3. Returning a Handle Out of a `with` Block

~~~python
def return_closed_file(path: str):
    with open(path, "r", encoding="utf-8") as file:
        return file
~~~

The function returns a reference to `file`, but when `return` exits the block, the file is already closed. The caller receives an object **that can no longer be read**. Better designs return the processed content, let the caller own the `with` block, or return a context manager the caller enters in its own scope.

### 3.4. Distinguishing Borrowing Functions From Opening Functions

~~~python
def count_lines(file) -> int:
    return sum(1 for _ in file)


def count_lines_in_path(path: str) -> int:
    with open(path, "r", encoding="utf-8") as file:
        return count_lines(file)
~~~

`count_lines` **borrows** `file` and does not close it; `count_lines_in_path` **opens and owns** `file`, then closes it. The caller knows exactly which function manages the lifecycle.

### 3.5. Integer Handles Are Not Permanent Identifiers

In some operating systems, a descriptor is **a per-process integer**. After `close`, the OS can reassign that same integer to a different resource. If a program retains the old descriptor and accidentally uses it after closing, it can operate on **the new resource**, rather than being a harmless no-op.

Therefore, avoid **double-close**, use-after-close, and storing raw descriptors without clear ownership. In systems code, RAII/wrapper types or unique ownership greatly reduce this risk.

## 4. Structured Cleanup in Python: `with` and `try/finally`

### 4.1. `try/finally`

~~~python
def read_with_finally(path: str) -> str:
    file = open(path, "r", encoding="utf-8")
    try:
        return file.read()
    finally:
        file.close()
~~~

`finally` runs when control leaves `try` normally, via `return`, or via a standard Python exception. This explicitly separates cleanup from the success path. For resources supporting context managers, `with` is usually cleaner.

### 4.2. Context Managers With Enter and Exit

Conceptually:

~~~text
manager.__enter__()
    |
    v
perform work within scope
    |
    v
manager.__exit__(exception info if any)
~~~

This is not the entirety of `with` semantics. The `__exit__` method receives error information; if it returns a truthy value for an exception, the exception can be **suppressed**. Never accidentally swallow errors just for the sake of cleanup.

### 4.3. Custom Context Managers

~~~python
from contextlib import contextmanager


@contextmanager
def traced_section(name: str):
    print(f"BEGIN {name}")
    try:
        yield name
    finally:
        print(f"END {name}")


with traced_section("parse-report"):
    print("Processing")
~~~

The `finally` block executes when leaving scope under normal Python conditions. Note that `print` itself is a side effect and can fail with I/O errors; logging success does not prove business logic succeeded.

### 4.4. Why Not Rely on `__del__`?

~~~python
class FileHolderBad:
    def __init__(self, path: str):
        self.file = open(path, "r", encoding="utf-8")

    def __del__(self):
        self.file.close()
~~~

**Do not use this pattern as the primary mechanism:** finalization depends on the runtime, reference cycles, GC timing, and shutdown order. `__del__` itself can fail. Use `with`, `try/finally`, or an ownership pattern with deterministic cleanup.

### 4.5. Cleanup Also Has Limits

On power loss, an uncatchable kill signal, or a severe runtime crash, cleanup in source code may **fail to run**. The operating system typically reclaims process-local resources when a process genuinely terminates, yet external systems may still hold state requiring timeouts, leases, heartbeats, or recovery.

For files and databases, **reclaiming a handle is not the same as committed or durable data**. You need appropriate flush/sync policies, transactions, or protocols.

## 5. Files: Open, Read, Write, Close, and I/O Errors

Files are familiar resources yet easily mismanaged: there is not only the **handle**, but also the **open mode**, **read/write position**, **buffering**, **encoding**, and **durability semantics** on the filesystem.

### 5.1. Choosing the Right Open Mode

| Python mode | Common meaning | What to remember |
| --- | --- | --- |
| `r` | Read existing file | Errors if nonexistent |
| `w` | Create new or truncate for writing | Can wipe old content immediately upon open |
| `a` | Append to end of file | Not for replacing entire content |
| `x` | Create only if nonexistent | Does not overwrite existing file |
| `rb` / `wb` | Read/write bytes | Does not decode or encode text automatically |
| `r+` / `w+` | Read and write per mode | Truncation and file-position rules differ |

Opening with mode `w` just to "test whether a file is writable" can destroy data. The open mode is part of the **side-effect contract**, not a minor technical flag.

### 5.2. Reading Text and Encoding

~~~python
def read_utf8(path: str) -> str:
    with open(path, "r", encoding="utf-8") as file:
        return file.read()
~~~

If the file does not contain valid UTF-8, reading can raise `UnicodeDecodeError`. Do not pick `errors="ignore"` merely to drop invalid bytes when data accuracy matters. The system must decide whether to **reject, replace characters, or handle another format**.

For large files, reading the entire file via `read()` can consume large amounts of RAM. Iterating line by line within scope helps:

~~~python
def count_nonempty_lines(path: str) -> int:
    count = 0
    with open(path, "r", encoding="utf-8") as file:
        for line in file:
            if line.strip():
                count += 1
    return count
~~~

Line-by-line reading avoids keeping **the entire content** in memory, though a single extremely long line can still pressure RAM. For untrusted inputs, you may need size bounds and chunked reads.

### 5.3. Writing and Closing Do Not Automatically Guarantee Durability

~~~python
def write_report(path: str, content: str) -> None:
    with open(path, "w", encoding="utf-8") as file:
        file.write(content)
~~~

`with` closes the file on exit; `close` usually flushes the file object's user-space buffer. Yet **successful write/close does not mean data survives a power failure**, and mode `w` may already have truncated the old file before the new content finished writing.

Distinguish these layers:

1. **Program-level buffer** receives bytes.
2. **Operating system** accepts write requests, potentially holding them in the page cache.
3. **Storage device** confirms persistence according to its protocol and filesystem.
4. **Application** verifies logical consistency of the whole dataset.

These layers acknowledge completion at different times. `flush()` typically pushes the file object's buffer down to the underlying layer; `os.fsync()` requests syncing the descriptor per OS semantics; not all devices, filesystems, or file types offer identical guarantees.

### 5.4. `flush` vs. `fsync`: Two Different Commitments

~~~python
import os


def write_and_request_sync(path: str, data: bytes) -> None:
    with open(path, "wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
~~~

This example requests synchronizing **file contents** after writing; it can raise `OSError`. Actual durability guarantees depend on the OS, filesystem, and hardware.

If a program replaces a critical file via rename/replace, durability of the **directory entry change** may require separate directory/metadata syncing depending on the platform. Do not equate "called fsync on a file" with "multi-file updates are transactionally durable".

### 5.5. Write-Temporary-Then-Replace

Suppose you need to write a complete configuration file so readers never observe a half-written file. A common strategy:

~~~text
1. Create a temporary file on the appropriate same filesystem/directory.
2. Write the entire new content.
3. Flush and sync according to durability requirements.
4. Close the temporary file.
5. Replace the target file with an appropriate replace/rename operation.
6. If crash durability is required, sync directory metadata per platform.
7. Remove leftover temporary files on failure per policy.
~~~

**Atomic replace** (where platform and conditions allow) lets readers observe **either the old version or the new version**, instead of partial contents in the target file. However, rename atomicity **differs** from power-loss durability, and not all network filesystems, cross-device moves, or Windows/POSIX cases follow identical rules.

You must also ensure permissions, ownership, metadata, symlinks, paths, and temporary-file security are handled properly. Never blindly overwrite files outside authorized scope.

### 5.6. Write or Close Errors Must Also Be Reported

An I/O error can surface **late** during `flush` or `close` because data was buffered. If an exception during cleanup masks the primary processing exception, diagnosis becomes harder.

The contract for an important file-writing task should specify:

- When is the operation reported as successful?
- Could partial data have been written?
- On error, what state remains on disk?
- Is retry safe without duplicating or mis-overwriting data?
- Should both primary and cleanup errors be recorded?

**Closing a resource is necessary; it is not a certificate that the entire business operation succeeded.**

## 6. File Descriptors, Handles, and Leaks

A file descriptor (commonly a per-process integer on POSIX) and a handle (whose exact semantics vary across operating systems) let a program reference kernel-managed resources. Sockets consume descriptors/handles similarly to files.

### 6.1. Resource Leaks Differ From Ordinary Memory Leaks

A program might retain very few Python objects yet continually open files or sockets without closing them. Once the process reaches the descriptor limit, further opens fail with errors equivalent to **too many open files** on the platform.

Consequences include:

- Inability to open logs when needed for diagnostics.
- Inability to accept new connections.
- DNS lookups or DB connections failing.
- Indirectly used resources failing to allocate.
- Gradual service degradation under load even when CPU is idle.

Raising the descriptor limit without fixing the leak merely postpones failure until the higher limit is reached.

### 6.2. How a Leak Builds Up With Traffic

Suppose each request forgets to close one descriptor on average and nothing else reclaims them. After \(r\) requests:

\[
U(r)=U_0+r.
\]

If \(C\) is the prevailing limit, the approximate number of requests before hitting the limit is:

\[
r_{\max}\approx C-U_0.
\]

This is an **idealized model**; it does not reflect GC, per-type limits, descriptor reuse, or concurrent open resources. Yet it shows how a per-request leak accumulates even when every request completes quickly.

### 6.3. Acquiring Multiple Resources and Failing Midway

~~~python
def unsafe_two_files(path_a: str, path_b: str):
    first = open(path_a, "rb")
    second = open(path_b, "rb")   # If this fails, first is never closed.
    try:
        return first.read(), second.read()
    finally:
        second.close()
        first.close()
~~~

If `open(path_b)` fails **before entering `try`**, `finally` never runs. This version leaks despite the author remembering `finally`.

Fix it with **nested `with` blocks** or `ExitStack`:

~~~python
def read_two_files(path_a: str, path_b: str):
    with open(path_a, "rb") as first:
        with open(path_b, "rb") as second:
            return first.read(), second.read()
~~~

If opening `second` fails, `first`'s `with` block exits cleanly and closes `first`. This illustrates a vital rule: **attach cleanup immediately after each successful acquire**, rather than waiting until all acquisitions finish.

### 6.4. Do Not Close What You Only Borrow

A function accepting an already-open file:

~~~python
def first_line(file) -> str:
    return file.readline()
~~~

This function normally **should not close `file`** if the caller still needs subsequent lines. Closing it breaks the caller's lifecycle management. Functions meant to **take ownership** should make that explicit, e.g., `consume_and_close` or an ownership-transferring wrapper.

### 6.5. Operational Signs and Observability

Useful metrics:

- Open descriptors/handles over time.
- Active sockets and sockets by TCP state.
- Borrowed pool connections and queued requests.
- Error rates when opening files or new connections.
- Hanging tasks or timeouts waiting for resources.
- Temporary file disk usage and leftover artifacts.

Diagnostic tools depend on the OS and runtime. On many POSIX systems you can inspect process descriptors via OS interfaces or process tools; on Windows use appropriate handle utilities. **Do not assume sockets in `TIME_WAIT` automatically indicate an application leak:** `TIME_WAIT` is a normal TCP state after closing connections, requiring context and trend analysis.

## 7. Sockets: Creating, Connecting, Exchanging, and Closing

A socket is a resource connecting a program to the network. A **TCP socket** provides a bidirectional byte stream with TCP's guarantees; a **UDP socket** uses datagrams without the same connection or delivery semantics.

### 7.1. Scoped TCP Client Pattern

~~~python
import socket


def request_bytes(host: str, port: int, payload: bytes) -> bytes:
    with socket.create_connection((host, port), timeout=5.0) as sock:
        sock.settimeout(5.0)
        sock.sendall(payload)
        return sock.recv(4096)
~~~

Key ideas:

- `create_connection` establishes a connection and returns a socket or raises an exception.
- `with` closes the socket when exiting the block.
- `settimeout` bounds waiting time for appropriate blocking socket operations.
- `sendall` attempts to send all bytes; `recv` receives **at most** 4096 bytes per call.

**This is not a complete application-protocol client.** A single `recv` may return fewer bytes than one logical message, even if the server intends to send more. To read a framed response, you need rules determining **a complete message**.

If a timeout occurs after `sendall`, the peer may already have received and processed the request. Closing the socket does not undo side effects such as placing an order or charging a balance.

### 7.2. TCP Server: Listener Socket vs. Accepted Socket

~~~python
import socket


def serve_one_connection() -> None:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen(1)
        listener.settimeout(10.0)

        conn, address = listener.accept()
        with conn:
            conn.settimeout(5.0)
            data = conn.recv(4096)
            if data:
                conn.sendall(data)
~~~

There are **two sockets with distinct lifetimes**:

1. `listener` is the listening socket, wrapped in an outer `with`.
2. `conn` represents **one accepted connection**, wrapped in its own `with`.

Closing only `listener` while forgetting `conn` leaves accepted connections open. Closing only `conn` without closing `listener` keeps the listening port occupied. Real services handling multiple concurrent connections must manage both levels.

This example serves a single connection on localhost solely to demonstrate cleanup; it is not a production server covering framing, authentication, concurrency, or shutdown.

### 7.3. Closing a Socket vs. Half-Close

For TCP:

- **`close()`** releases the socket object/handle per API semantics and initiates closing.
- **`shutdown(SHUT_WR)`** signals no more data will be sent in that direction, while reading may continue per protocol.
- **`shutdown(SHUT_RD)`** and **`SHUT_RDWR`** carry other API-defined semantics.

You do not always need `shutdown` before `close`. However, if a protocol uses "finished sending request, awaiting response", **half-close can serve as a designed end-of-input signal**. Do not call `shutdown` haphazardly as a substitute for clear framing.

Closing the client socket does not mean the server has not processed the request, and a closed socket object must not be used afterward.

### 7.4. Sockets Receiving Empty Bytes

On a TCP socket, calling `recv(size)` with a positive `size` and receiving `b""` under normal conditions indicates **the peer closed its sending direction and no more bytes remain**, i.e., EOF on that stream.

A single `recv` call may return:

- **Fewer** bytes than `size`.
- Exactly `size` bytes.
- Empty bytes on EOF under the corresponding conditions.
- An exception on timeout, network error, or invalid socket.

**Never interpret "`recv` returned fewer bytes" as "the message has ended".** TCP is a byte stream with no built-in application message boundaries.

### 7.5. Why `close` Alone Cannot Replace Protocol Guarantees

A client may send a command and immediately close the connection. The server might:

- Not have received all bytes yet.
- Have received all bytes and processed them successfully.
- Be mid-processing when the client closed.
- Have finished processing while the response failed to reach the client.

If business logic needs confirmation that a command committed, you need **application-layer acknowledgment**, request IDs, status checks, or idempotency. Socket management solves **connection lifecycle**, not **distributed transactions**.

## 8. Reading and Writing Sockets Along Message Boundaries

### 8.1. `send` vs. `sendall`

On a TCP socket, `send(data)` **may send fewer bytes** than `len(data)`; the caller must check the return value and send the remainder if needed. `sendall(data)` attempts to send all bytes or raise an error.

Yet if `sendall` raises an exception, the application typically **does not know exactly how many bytes arrived** before the error. Thus you cannot conclude the server did nothing. Retrying a side-effecting request requires idempotency and application logic.

### 8.2. Reading Exactly `n` Bytes

~~~python
def recv_exact(sock, size: int) -> bytes:
    if size < 0:
        raise ValueError("size must be non-negative")

    chunks = []
    remaining = size

    while remaining > 0:
        part = sock.recv(remaining)
        if not part:
            raise EOFError("Connection closed before receiving enough data")
        chunks.append(part)
        remaining -= len(part)

    return b"".join(chunks)
~~~

This function reads until exactly `size` bytes arrive or an error/EOF occurs. It assumes `sock` has blocking `recv` behavior appropriate for the call. If the socket has a timeout and times out mid-read, the function raises and partial bytes sit in local variables; the application needs its own rules if it must preserve partial reads across calls.

Never allow untrusted network input to request an arbitrarily huge `size`. Reading `n` bytes upfront can take `O(n)` memory.

### 8.3. A Simple Length-Prefixed Protocol

~~~python
import struct


def send_frame(sock, payload: bytes) -> None:
    if len(payload) > 1_000_000:
        raise ValueError("Frame exceeds limit")
    header = struct.pack("!I", len(payload))
    sock.sendall(header + payload)


def receive_frame(sock) -> bytes:
    header = recv_exact(sock, 4)
    length = struct.unpack("!I", header)[0]
    if length > 1_000_000:
        raise ValueError("Frame exceeds limit")
    return recv_exact(sock, length)
~~~

This protocol uses a 4-byte big-endian unsigned integer as **payload length**, followed by that exact number of payload bytes. The 1,000,000-byte limit here is an **illustrative policy**, not a mandatory network standard.

Notes:

- TCP can split header/payload across packets; `recv_exact` handles short reads.
- Check `length` **before allocating/reading `length` bytes** to prevent resource-abuse inputs.
- Specify encoding if payloads are text, and schema versioning if payloads are structured.
- The socket must be closed by its owning scope; `send_frame`/`receive_frame` **borrow the socket** and do not close it.

### 8.4. Using `makefile` and Layered Ownership

A Python socket can create a file-like wrapper via `makefile`. When stacking wrappers, know which resource holds references and the appropriate **closing order**. One pattern:

~~~python
import socket


def read_first_line(host: str, port: int) -> bytes:
    with socket.create_connection((host, port), timeout=5.0) as sock:
        with sock.makefile("rb") as reader:
            return reader.readline()
~~~

This reads one line terminated by newline or EOF. If the peer sends neither a newline nor an EOF, the call can wait; timeouts and `makefile` also carry caveats when operations are interrupted. For serious protocols, pick one consistent framing scheme and avoid arbitrarily mixing buffered readers with raw `recv` calls on the same stream, since the buffer may have read ahead.

## 9. Timeouts and Network Limits

A socket without an appropriate timeout can hang longer than expected if the peer stops responding. Yet a timeout is **not** an automatic cleanup mechanism in every library: you must still ensure the exception path exits the owning scope.

### 9.1. Different Kinds of Timeouts

- **Connection timeout:** Bounds time spent establishing a connection.
- **Read timeout:** Bounds waiting for bytes in a read operation.
- **Write timeout:** Bounds waiting to write under certain conditions.
- **Overall deadline:** Bounds an entire request or transaction.
- **Idle timeout:** Ends a session after prolonged inactivity.

Setting a timeout on **a single `recv`** does not necessarily bound **the total time across many `recv` calls**. If one byte arrives just before expiry each time, a program resetting per-call timeouts can stall indefinitely. When enforcing a total SLA, maintain an **overall deadline** using a monotonic clock to compute remaining time.

### 9.2. Retries Can Multiply Open Resources

An application that retries on timeout while forgetting to close the old socket can rapidly pile up connections. Even when closing properly, aggressive retries can **amplify load on the server** and trigger cascading failures.

Strategies typically consider:

- Capping retry count and total retry duration.
- Controlled backoff with jitter where appropriate.
- Idempotency for side-effecting operations.
- Releasing resources from the previous attempt.
- Circuit breakers, bulkheads, or concurrency limits by design.
- Recording errors and uncertain states.

### 9.3. Pools and Concurrency Limits

A service may use a connection pool to reuse connections instead of opening a fresh socket/DB connection per request. A pool has finite slots. When full, callers may wait or be rejected on timeout; that is often **backpressure**, not necessarily a pool bug.

Holding a pooled connection across heavy CPU computation or external service calls inflates resource hold times. **Shrink the borrow window** without breaking transactional consistency requirements.

## 10. Locks (Mutexes): Protecting Shared State

A **mutex (mutual exclusion lock)** is a synchronization primitive limiting tasks from entering a **critical section** concurrently under that lock's scope.

A race condition can occur when a seemingly simple operation actually comprises multiple steps:

~~~text
initial counter = 0

A: read counter -> 0
B: read counter -> 0
A: compute 0 + 1
B: compute 0 + 1
A: write 1
B: write 1

Result: counter = 1 despite two increments.
~~~

This is a **lost update**. A mutex ensures that the read–modify–write block within the same process does not overlap among threads **that all adhere to the same lock**.

### 10.1. Python `threading.Lock` and `with`

~~~python
import threading


class SafeCounter:
    def __init__(self) -> None:
        self._count = 0
        self._lock = threading.Lock()

    def increment(self) -> int:
        with self._lock:
            self._count += 1
            return self._count

    def get(self) -> int:
        with self._lock:
            return self._count


counter = SafeCounter()
assert counter.increment() == 1
assert counter.get() == 1
~~~

The `with` block pairs `lock.acquire` and `lock.release` via the context-manager protocol. If code inside raises a normal Python exception, the lock is released on exit.

You must also protect **reads** when a consistent snapshot is required. If every write locks yet complex reads do not, code can observe intermediate states across multiple fields.

### 10.2. Why Not Acquire and Manually Release at the End?

~~~python
def update_bad(lock, state):
    lock.acquire()
    state["count"] += 1
    might_fail()
    lock.release()
~~~

If `might_fail()` raises an exception, `release` never runs. Other threads may wait forever.

If you must acquire manually, use `try/finally`:

~~~python
def update_safely(lock, state):
    lock.acquire()
    try:
        state["count"] += 1
        might_fail()
    finally:
        lock.release()
~~~

This **assumes** `lock.acquire` succeeded. Timed acquires or try-locks return a status flag and must only be released if acquired.

### 10.3. Acquire With Timeout

~~~python
import threading


def try_update(lock: threading.Lock, state: dict, delta: int) -> bool:
    acquired = lock.acquire(timeout=0.2)
    if not acquired:
        return False

    try:
        state["value"] += delta
        return True
    finally:
        lock.release()
~~~

If the timeout expires without acquiring the lock, the code returns `False` and **does not release**. If acquired, `finally` releases even if updating fails.

Type annotations here are illustrative; use the appropriate lock type for your Python version and type checker. The key pattern is **an `acquired` flag + `try/finally`**.

### 10.4. The GIL Does Not Replace Application Locks

In some Python implementations such as CPython there is a **Global Interpreter Lock**, yet the GIL is no guarantee that multi-step updates to shared data are atomic, nor that multithreaded business logic is automatically correct.

Steps of an operation can interleave in ways requiring analysis; extensions, I/O, and varying Python runtimes/configurations behave differently. **Never substitute the GIL for explicit synchronization design.**

### 10.5. In-Process Locks vs. Cross-Process and Distributed Locks

- `threading.Lock` normally coordinates threads within the same process.
- `multiprocessing` provides primitives for inter-process coordination.
- File locks depend on OS APIs and advisory vs. mandatory semantics, unlike Python's `threading.Lock`.
- Distributed locks require leases, fencing tokens, and network-failure handling under their own contracts.

A mutex inside one web server process **does not protect** a DB record when two server instances update it concurrently. For cross-machine shared state, use transactions/atomic updates at the source of truth or an appropriate coordination protocol.

## 11. Lock Hold Duration and Deadlocks

### 11.1. Narrow the Critical Section

A design flaw:

~~~python
with lock:
    shared_state["count"] += 1
    slow_network_call()  # Network I/O while holding the lock.
~~~

If `slow_network_call()` takes seconds, all other tasks needing that lock block. If that call indirectly depends on work requiring the same lock, deadlock threatens.

One option when semantics permit:

~~~python
with lock:
    shared_state["count"] += 1
    snapshot = shared_state["count"]

slow_network_call(snapshot)
~~~

We capture a sufficient snapshot inside the critical section and run I/O outside the lock. **Do not arbitrarily move all I/O outside locks** if side-effect ordering or business consistency demands serialization: examine the contract and consider alternatives like queues, transactions, or version checks.

### 11.2. Deadlock From Opposite Acquisition Order

Two locks `A` and `B`:

~~~text
Thread 1: acquire(A)
Thread 2: acquire(B)

Thread 1: waits to acquire(B)
Thread 2: waits to acquire(A)
~~~

Both wait on resources held by the other. Without timeouts or recovery, they can stay stuck forever.

One avoidance strategy is a **global lock ordering**: all code needing `A` and `B` acquires `A -> B` and releases in reverse. That is not the only technique, but it prevents this class of wait cycles.

### 11.3. Four Classical Conditions Associated With Deadlock

In classical resource models, deadlock relates to:

1. **Mutual exclusion:** certain resources can be held by only one task at a time.
2. **Hold and wait:** a task holds one resource while waiting for another.
3. **No preemption:** resources cannot safely be forcibly reclaimed in that model.
4. **Circular wait:** a cycle of waiting exists among tasks.

Breaking an appropriate condition prevents deadlocks matching the model. Real applications involve varied waits, devices, and retries; analyze the concrete **resource wait graph**.

### 11.4. `RLock` and Reentrancy

Python's `threading.RLock` is a **reentrant lock**: the thread currently owning the lock can acquire it again, with the responsibility to release the matching number of times.

`RLock` helps when a lock-holding function calls another function needing the same lock. However, it does not fix deadlocks **across different locks**, does not prove invariants hold across reentrant calls, and carries its own costs/semantics. **Do not convert every `Lock` to `RLock` to paper over design flaws.**

### 11.5. Deadlock, Livelock, and Starvation Differ

| Phenomenon | Description | Example |
| --- | --- | --- |
| Deadlock | Tasks wait on each other, making no progress | A holds lock 1 waits for 2; B holds 2 waits for 1 |
| Livelock | Tasks stay active without useful progress | Two parties repeatedly yield and retry simultaneously |
| Starvation | A task goes unserved for too long | Continuously bypassed by higher-priority tasks |
| Contention | Many tasks compete for the same resource | Many requests contending for one mutex |
| Priority inversion | A high-priority task waits on a resource held by a low-priority task | Lock held by a delayed thread |

Remedies include lock ordering, shorter hold times, timeouts, backoff, fairness policies, or message-passing designs. No single primitive fixes every case.

## 12. Semaphores, Connection Pools, and Concurrency Bounds

Whereas a mutex typically guards entry to a critical section, a **semaphore** represents a finite **number of permits**.

If at most 5 tasks may concurrently call an external service, a semaphore initialized to 5 can cap active operations.

### 12.1. Python `BoundedSemaphore`

~~~python
import threading


limit = threading.BoundedSemaphore(value=5)


def call_limited_service(payload):
    with limit:
        return call_remote_service(payload)
~~~

`with` acquires the semaphore before entering the bounded region and releases on exit. `BoundedSemaphore` raises an error if releases exceed the initial permit count under its checking rules, helping catch over-release bugs.

**Note:** `call_remote_service` here is application pseudocode needing real implementation. A semaphore bounds **concurrent calls**; it does not set network timeouts, perform retries, or enforce state-update policies.

### 12.2. Timed Acquire and Conditional Release

~~~python
import threading


def borrow_slot(
    sem: threading.BoundedSemaphore,
    task,
) -> bool:
    acquired = sem.acquire(timeout=1.0)
    if not acquired:
        return False

    try:
        task()
        return True
    finally:
        sem.release()
~~~

Do not release if acquire fails. If `task()` raises an exception, `finally` returns the permit and the exception propagates.

If a caller holds a permit while doing unrelated work, throughput drops. Hold permits strictly for the duration actually needed.

### 12.3. A Semaphore Alone Is Not Thread Safety

A semaphore of 5 permits **up to five tasks** inside the guarded area simultaneously; it **does not ensure only one** task mutates a shared variable. For atomic counter updates, use a mutex or suitable synchronization construct.

Similarly, capping DB connections at 5 prevents overwhelming the pool, yet does not stop two concurrent transactions from overwriting the same record.

### 12.4. Pools: Borrow/Release Is Not Connect/Close

A pool may keep physical connections alive across many requests. When the application calls **release**, the connection returns to the pool for reuse, potentially requiring session reset, rolling back unfinished transactions, and health validation.

Do not assume a pool API method named `close` always closes a physical socket; many libraries use `close` to mean **return to the pool**. Read the driver/pool contract.

### 12.5. Cascading Congestion Across the System

Suppose 100 requests wait on a 10-connection pool, each tying up a worker thread while waiting. Without timeouts, bounded queues, or backpressure, queued tasks accumulate, consuming RAM, FDs, and eventually degrading the entire service.

Well-bounded systems typically need:

- Concurrency limits matched to capacity.
- Timeouts or deadlines for resource waits.
- Bounded queues with explicit rejection policies when full.
- Tracking pool/lock wait latency.
- Returning resources as soon as scope ends.

## 13. Condition Variables, Events, and Waiting Properly

Not every wait should hold a lock and sleep. A **condition variable** lets a thread wait for a state predicate while temporarily releasing the associated lock per primitive rules.

### 13.1. Condition With a Predicate

~~~python
import threading


queue = []
condition = threading.Condition()


def put_item(item):
    with condition:
        queue.append(item)
        condition.notify()


def take_item():
    with condition:
        condition.wait_for(lambda: len(queue) > 0)
        return queue.pop(0)
~~~

Here `condition` uses its associated lock. `wait_for` checks the predicate under the lock, and while waiting, releases the lock so producers can enter `put_item`, append data, and call `notify`.

Some systems experience **spurious wakeups**, so waiting must use a **predicate-checking loop**, not assume "woken by notify means data is guaranteed present". `wait_for` encapsulates this pattern.

### 13.2. Unbounded Waits Can Hang Forever

`take_item` above can wait forever if no producer arrives. Real applications often need:

- Timeouts and distinguishing timeout expiry.
- Shutdown signals waking waiting threads.
- Capacity-bounded queues.
- Abandonment or cancellation policies.
- Avoiding slow work while holding the mutex.

Python's `queue.Queue` and higher-level primitives are usually safer than hand-rolling a list-based queue in production code.

### 13.3. When to Notify

Typically, **update state** so the predicate holds inside the synchronized block, then notify so waiting threads can recheck. Signaling without updating state or mutating outside synchronization can leave the condition false.

Do not treat `notify` as "a specific work item handed directly to a chosen waiter"; a condition signals **a potential state change**, while the predicate remains the source of truth.

## 14. Scoped Cleanup in C++: RAII

**RAII (Resource Acquisition Is Initialization)** binds resource lifetime to an object's lifetime. When an automatic object leaves scope, its destructor runs per language rules on both normal exits and exception stack unwinding.

### 14.1. `std::lock_guard` for Mutexes

~~~cpp
#include <mutex>

std::mutex m;
int counter = 0;

void increment() {
    std::lock_guard<std::mutex> guard(m);
    ++counter;
}
~~~

Constructing `guard` acquires the mutex per contract; when `guard` leaves scope, its destructor releases it. No manual unlock calls are needed across every return or exception branch. This mirrors Python's `with`, **tied directly to object lifetime** in C++.

### 14.2. `std::unique_lock` for Flexible Control

`std::unique_lock` supports `defer_lock`, `try_lock`, `unlock`/`relock`, and transferring lock ownership. It pairs with `condition_variable` and cases requiring more control than `std::lock_guard`.

However, manually unlocking while shared state is inconsistent breaks invariants. Greater flexibility demands explicitly documenting **where data is protected**.

### 14.3. RAII for Files and Pointers

~~~cpp
#include <fstream>
#include <stdexcept>
#include <string>

std::string first_token(const std::string& path) {
    std::ifstream input(path);
    if (!input.is_open()) {
        throw std::runtime_error("Cannot open file");
    }

    std::string token;
    input >> token;
    return token;
}
~~~

`input` is destroyed when leaving scope, closing the file per library rules. Still, I/O operations **can fail or set stream error flags**; if flushing/durability on writes must be verified, check stream status and invoke explicit sync protocols.

### 14.4. Move Ownership and Avoiding Double-Close / Double-Free

In C++, `std::unique_ptr` models unique ownership of a dynamically allocated object and supports **moving ownership**. RAII wrappers for file descriptors typically disable copying and support moving so two destructors never close the same descriptor.

Conceptual pattern:

~~~text
Owner A holds fd=7
        |
        | move ownership
        v
Owner B holds fd=7
Owner A becomes empty/invalid
        |
        v
Owner B destructor -> close(fd)
~~~

If a unique-ownership wrapper allowed arbitrary copying, two copies could both close the same descriptor, causing a **double-close** and even affecting a newly assigned resource sharing that fd integer. Ownership must be encoded in the type.

### 14.5. Limits of RAII

RAII gives deterministic cleanup when destructors **run**, yet hard process kills, severe crashes, or power failures can prevent destructors from executing. Destructors are also poorly suited for reporting recoverable I/O errors: **commit/flush steps may need explicit methods** with dedicated error reporting, leaving destructors as cleanup safety nets.

**RAII does not replace transactions, durability, or distributed protocols.**

## 15. Java, Go, and Rust: Three Ways to Bind Cleanup to Lifetimes

Despite sharing the requirement "ensure resources are released even on error", languages offer distinct mechanisms. Understanding their exact semantics prevents blindly copying idioms.

### 15.1. Java `try-with-resources`

In Java, objects implementing `AutoCloseable` can be used in **try-with-resources**:

~~~java
import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;

class Example {
    static String firstLine(String path) throws IOException {
        try (BufferedReader reader =
                 new BufferedReader(new FileReader(path))) {
            return reader.readLine();
        }
    }
}
~~~

When exiting `try` via return or exception, Java calls `close` per try-with-resources rules. With **multiple resources**, successfully initialized ones are closed in reverse declaration order.

If both the block body and `close` throw exceptions, Java's suppressed-exception mechanism records the closing error without silently discarding the primary error, aiding multi-layer I/O diagnosis.

**Note:** Implementing `AutoCloseable` does not dictate identical physical meaning for `close`. For pool or transaction objects, check the library contract.

### 15.2. Go `defer`

Go provides **`defer`** to schedule calls to run when the enclosing function returns:

~~~go
package example

import (
    "io"
    "os"
)

func readAll(path string) ([]byte, error) {
    f, err := os.Open(path)
    if err != nil {
        return nil, err
    }
    defer f.Close()

    return io.ReadAll(f)
}
~~~

`defer` runs `Close` on normal return, error return, or panic unwinding. However, the snippet above **ignores any error returned by `Close`**; for write operations where flush/close errors matter, handle the return error per policy rather than treating `defer` as sufficient.

Notably, `defer` runs **when the enclosing function returns**, not at the end of each loop iteration:

~~~text
for each file:
    open file
    defer close file

# If a long loop stays inside one function:
# many files may remain open until the function returns.
~~~

Fixes include delegating each iteration to a **helper function** with its own `defer` scope, or closing explicitly at the end of each iteration.

### 15.3. Rust Ownership and `Drop`

Rust manages resources through **ownership, borrowing**, and the **`Drop`** trait. When an owning variable goes out of scope normally or via stack unwinding, dropping releases the resource.

~~~rust
use std::fs::File;
use std::io::{self, Read};

fn read_all(path: &str) -> io::Result<String> {
    let mut file = File::open(path)?;
    let mut text = String::new();
    file.read_to_string(&mut text)?;
    Ok(text)
}
~~~

At return or the `?` operator, `File` is dropped on scope exit, releasing the handle. The borrow checker also prevents many lifetime misuse bugs at compile time.

However, **`Drop` cannot directly return errors to the caller**; if flushing or syncing requires explicit error handling, call an explicit method before leaving scope. Also note panic=abort modes or process termination where destructors do not run.

### 15.4. Comparing C++ RAII, Java `try-with-resources`, Go `defer`, and Python `with`

| Mechanism | Cleanup trigger | Strength | Caveat |
| --- | --- | --- | --- |
| Python `with` | Leaving context block | Near acquisition, clear scope | `__exit__` can suppress exceptions |
| Python `try/finally` | Leaving `try` | Flexible across scenarios | Must enter `try` immediately after acquire |
| C++ RAII | Object scope destructor | Natural with ownership and move | Not commit or durability |
| Java `try-with-resources` | Leaving `try` | `AutoCloseable`, suppressed exceptions | Objects must be managed properly |
| Go `defer` | Enclosing function return | Registered right beside acquire | Loops in one function can retain resources too long |
| Rust ownership/`Drop` | End of owning lifetime | Strong static ownership/borrow checks | `Drop` cannot arbitrarily return commit errors |

**Good mechanisms bind release obligations to lifetimes.** Syntax matters less than handling **cancellation, exceptions, early returns, mid-acquire failures, and ownership transfers**.

## 16. Async Execution, Cancellation, and Cleanup

In `asyncio` or async runtimes, tasks can be **cancelled** while awaiting I/O or locks. Designs assuming only normal returns easily miss cleanup.

### 16.1. `async with` for Asynchronous Resources

Resources may require async open/close steps, such as network connections or pools:

~~~python
async def use_connection(pool):
    async with pool.acquire() as conn:
        return await conn.fetch("SELECT 1")
~~~

This is a **conceptual pool API using an async context manager**; actual method names (`acquire`, `fetch`) depend on the library. `async with` invokes async enter/exit hooks, running exit on block leave, including exceptions and propagated cancellations.

This does not guarantee every disconnect callback **completes under all cancellation conditions**: async cleanup itself can fail or be cancelled, demanding clear runtime contracts.

### 16.2. `asyncio.Lock`

~~~python
import asyncio


class AsyncCounter:
    def __init__(self) -> None:
        self.value = 0
        self.lock = asyncio.Lock()

    async def increment(self) -> int:
        async with self.lock:
            self.value += 1
            return self.value
~~~

`asyncio.Lock` coordinates **tasks within a matching event loop**—it is neither an inter-process mutex nor a multi-server lock. Do not treat it as cross-instance DB protection.

### 16.3. Cancellation While Holding a Resource

~~~python
import asyncio


async def worker(lock: asyncio.Lock, operation):
    async with lock:
        await operation()
~~~

If the task is cancelled during `await operation()` and cancellation propagates per `asyncio` rules, `async with` runs its exit to release `lock`.

However, if `operation()` swallows cancellation or blocks the event loop synchronously, cancellation cannot take effect promptly. For reliable systems, avoid long blocking calls on the event loop and enforce timeouts/deadlines.

### 16.4. `finally` Can Contain `await`, Yet Must Handle Repeated Cancellation

~~~python
async def work_with_cleanup(resource):
    try:
        return await resource.read()
    finally:
        await resource.aclose()
~~~

This aims to run async cleanup even when `read()` errors or cancels. Yet cleanup **can itself fail or be cancelled**. Stricter requirements may call for timeouts, shielding, or lifecycle supervision—bearing in mind the caveats around cleanup tasks outliving cancelled callers.

Avoid blanket advice like "just shield all cleanup": it can leave untracked tasks running or stall graceful shutdown.

### 16.5. Structured Concurrency

A common bug:

~~~python
async def start_bad():
    asyncio.create_task(do_background_work())
    return "done"
~~~

A background task is spawned without being tracked or awaited under a management contract. The caller thinks the action finished while the task still uses sockets/connections or fails unobserved.

**Structured concurrency** manages child tasks within **a parent task's scope**; when the parent exits, child tasks are awaited or cancelled per clear policy, avoiding orphaned work.

Modern Python offers `asyncio.TaskGroup` in supported versions:

~~~python
import asyncio


async def run_both(first, second):
    async with asyncio.TaskGroup() as group:
        group.create_task(first())
        group.create_task(second())
~~~

`TaskGroup` scopes the lifetimes of both child tasks. Yet it **does not** automatically guarantee tasks used transactions properly, avoided duplicate side effects, or cleaned up external resources on a hard process kill.

### 16.6. Async Generators and `aclosing`

An async generator can retain resources across `yield` points. If a consumer exits early, ensure its lifecycle closes properly:

~~~python
from contextlib import aclosing


async def consume_first(source):
    async with aclosing(source) as stream:
        async for item in stream:
            return item
    return None
~~~

`aclosing` calls `aclose` on the async generator within the managed scope, even on early exit from a loop. Use it when generators perform `finally` cleanup or hold open streams/connections.

## 17. Database Connections, Transactions, and Connection Pools

A DB connection is a **system resource**; a transaction is a **business consistency boundary**. Their lifecycles interact yet are not identical.

### 17.1. Closing/Returning a Connection Is Not Committing

A code snippet:

~~~text
conn = pool.borrow()
update_row(conn)
pool.release(conn)
~~~

does not tell you whether data committed or rolled back. Depending on driver and autocommit settings, behavior differs. For explicit transactions, define:

~~~text
BEGIN
    check preconditions within the transaction
    update row A
    update row B
COMMIT if both succeed

ROLLBACK if unable to complete
~~~

**Commit/rollback belongs to business correctness**, not mere cleanup. If a transaction fails or its outcome is uncertain, surface errors or reconcile accordingly.

### 17.2. Important Warning About Python's `sqlite3`

In Python, `sqlite3.Connection`'s context manager manages **committing or rolling back a transaction per its contract**, but **does not automatically close the connection** on block exit.

A pattern covering both scopes:

~~~python
import sqlite3
from contextlib import closing


def add_course(path: str, course_id: int, title: str) -> None:
    with closing(sqlite3.connect(path)) as conn:
        with conn:
            conn.execute(
                "INSERT INTO courses(course_id, title) VALUES (?, ?)",
                (course_id, title),
            )
~~~

- `with conn` governs `sqlite3`'s transaction scope and commit/rollback behavior per connection state/transaction mode.
- `with closing(...)` ensures `conn.close()` runs on outer scope exit.
- Using `?` placeholders avoids concatenating user data into SQL strings.

This assumes the `courses` table exists with matching schema and write permission; do not run on live data unchecked.

Never generalize "`with connection` always closes the connection" across drivers: **context-manager contracts are library-specific**.

### 17.3. Connection Pools Must Reset Session State Before Reuse

When a connection returns to the pool, the pool or driver may need to roll back open transactions, reset session settings, and verify connection health before lending it out again. Leaving an open transaction behind can corrupt subsequent requests.

**Never manually close the underlying physical connection** if the pool API expects return/release for reuse; and never assume release handles business state without reading the driver's contract.

### 17.4. Borrowed-Connection Pattern

~~~python
def read_student_count(conn) -> int:
    cursor = conn.execute("SELECT COUNT(*) FROM students")
    row = cursor.fetchone()
    return int(row[0])
~~~

This function **borrows `conn`** and does not close or commit it. The caller owns the connection lifecycle:

~~~text
with pool.acquire() as conn:
    count = read_student_count(conn)
~~~

API names here are conceptual; specific pools may support context managers or require manual release. Contracts should specify **who closes cursors**, whether autocommit is active, and whether snapshot consistency is required.

### 17.5. DB Deadlocks Differ From Mutex Deadlocks

Two transactions updating two rows in opposite orders can create a DBMS lock wait cycle. The DBMS may detect the deadlock, abort one transaction, and return an error. The application must **roll back and retry the entire transaction when appropriate**, rather than keeping results derived from a stale snapshot unchecked.

As with mutexes, updating resources in a **consistent order** reduces deadlocks. However, storage engines, isolation levels, and indexes introduce diverse locks; never assume SQL statement order in source code equals physical locking order.

## 18. Multiple Resources at Once: Partial Cleanup and Reverse Order

A single task may open three files, borrow a DB connection, and acquire a lock. If the third acquisition fails, the first two **must still be released**.

### 18.1. Problem With Placing `try` Too Late

~~~python
def unsafe(paths):
    a = open(paths[0], "rb")
    b = open(paths[1], "rb")
    c = open(paths[2], "rb")  # On failure, a and b remain open.
    try:
        return a.read(), b.read(), c.read()
    finally:
        c.close()
        b.close()
        a.close()
~~~

The `finally` block does not cover the first two acquisitions. Attach cleanup to **each individual success**.

### 18.2. `contextlib.ExitStack`

~~~python
from contextlib import ExitStack


def read_many(paths: list[str]) -> list[bytes]:
    with ExitStack() as stack:
        files = [
            stack.enter_context(open(path, "rb"))
            for path in paths
        ]
        return [file.read() for file in files]
~~~

`ExitStack` registers cleanup immediately upon each successful `enter_context`. If opening a later file fails, already-registered context managers exit in **reverse order**.

A key advantage is handling a resource count **known only at runtime**, without static nested `with` blocks.

Note that `read_many` keeps all file contents in RAM in a list of `bytes`. For huge inputs, stream instead of buffering everything.

### 18.3. LIFO and Dependency Ordering

Suppose you create a socket, wrap it in a file-like reader, and pass that reader to a parser:

~~~text
Acquire socket
    Acquire reader
        Acquire parser
        Release parser
    Release reader
Release socket
~~~

Releasing in **reverse acquisition order** cleans up wrappers before underlying resources close. Yet ownership varies: a parser might not own the reader, and releasing the parser might just flush internal buffers.

**Proper cleanup order follows the resource dependency graph**, rather than blindly reversing close calls in every situation.

### 18.4. `AsyncExitStack`

For dynamic async context managers, Python provides `AsyncExitStack`:

~~~python
from contextlib import AsyncExitStack


async def read_from_sources(sources):
    async with AsyncExitStack() as stack:
        resources = []
        for source in sources:
            resource = await stack.enter_async_context(source.open())
            resources.append(resource)

        return [await resource.read() for resource in resources]
~~~

This assumes `source.open()` returns an async context manager and `resource.read()` is awaitable. If opening fails partway, already-entered async exits are invoked.

Again, consider **cancellation during cleanup** and network errors for stronger guarantees.

### 18.5. Container-Scoped Cleanup

A class can own multiple resources over a service's lifetime—for example, a listener socket, a connection pool, and a task supervisor. On shutdown:

1. Stop accepting new requests.
2. Signal running tasks to finish or cancel.
3. Wait up to a bounded grace period.
4. Reclaim remaining connections/sockets and tasks per policy.
5. Flush/persist required state.
6. Report completion status and errors.

This is architectural **graceful shutdown**. Cleanup cannot always complete perfectly during abrupt power loss, yet an ordered procedure reduces risk and improves observability.

## 19. Cleanup Under Errors: How Much Guarantee Is Enough?

Errors can occur during **main processing** or during **cleanup itself**. Ignoring the latter can misreport success or obscure diagnostic evidence.

### 19.1. Processing Errors and Close Errors Occurring Together

Suppose a parser throws `ValueError` while reading, and then `file.close()` throws `OSError` due to an I/O failure. Both events matter:

- `ValueError` indicates invalid data.
- `OSError` indicates cleanup or buffer-flush failed.

In manual cleanup code, an exception in `finally` can mask the primary exception at higher layers. Languages/frameworks may offer **suppressed exceptions** or exception chaining to preserve both.

**Design rule:** Never silently swallow all cleanup errors; nor arbitrarily discard the primary error. Decide how to record and surface errors based on recoverability and business requirements.

### 19.2. Should Cleanup Be Idempotent?

Some `close` APIs are **idempotent** on the wrapper object: closing twice has no additional effect. Other APIs—releasing locks, freeing memory, releasing permits—**do not allow** double release.

Example:

~~~python
import threading

lock = threading.Lock()
lock.acquire()
lock.release()

# Do not call release again: lock ownership is gone.
~~~

Safe practice is **calling release exactly once per successful acquire**, not calling release repeatedly inside `try/except`. Even if a file/socket wrapper tolerates repeated `close`, keep lifecycle clear to avoid use-after-close and broken ownership.

### 19.3. Cleanup Does Not Undo Business Side Effects

If a server sends an email and then fails closing a socket, socket cleanup cannot **unsend the email**. If a DB transaction already committed, returning the connection does not roll back that commit. If a file was truncated, closing it does not restore prior content.

Ask three separate questions:

1. **Resource cleanup:** Have handles/locks/permits been returned?
2. **Atomicity/consistency:** Does persisted state satisfy invariants?
3. **External effects:** Might emails, payments, or events already have occurred?

Fault-tolerant designs address each explicitly rather than pretending one `finally` solves all three.

### 19.4. Compensating Actions Are Not Instant Rollbacks

Distributed workflows sometimes rely on **compensating actions**, such as issuing a refund after a charge committed. Compensation is itself a side effect that can fail and demands tracking and idempotency.

No universal undo exists for external actions: a delivered notification cannot be erased from a user's memory; a sent email cannot be reliably recalled. Therefore, **defer irreversible external side effects until commit points** whenever architecture allows.

### 19.5. Shutdown Order and Completion Guarantees

When a service receives `SIGTERM`, it may have limited time to drain requests. Many platforms grant a grace period before forced termination, configured per environment.

A solid shutdown flow:

~~~text
Receive stop signal
    |
    v
Stop accepting new work
    |
    v
Ask in-flight work to finish or cancel
    |
    v
Wait up to a reasonable deadline
    |
    v
Close listeners and held connections
    |
    v
Drain pools, flush data where appropriate
    |
    v
Close managed resources and report status
~~~

If cleanup exceeds the deadline, the system may force-kill the process; recovery then relies on transactions, recovery logs, leases, and timeouts. **A shutdown procedure cannot replace crash-safe design.**

## 20. Testing Resource Cleanup Correctness

Testing only **return values** is insufficient for resources. A function can return the right file text while leaking the handle, or compute the right value while leaving a lock held.

### 20.1. Testing Both Success and Failure Paths

With a fake test resource:

~~~python
class FakeResource:
    def __init__(self) -> None:
        self.closed = False
        self.used = False

    def use(self) -> None:
        self.used = True

    def close(self) -> None:
        self.closed = True


def run_task(resource: FakeResource, fail: bool) -> None:
    try:
        resource.use()
        if fail:
            raise ValueError("Illustrative error")
    finally:
        resource.close()


r1 = FakeResource()
run_task(r1, fail=False)
assert r1.used and r1.closed

r2 = FakeResource()
try:
    run_task(r2, fail=True)
except ValueError:
    pass

assert r2.used and r2.closed
~~~

The test confirms **`close` runs even on failure**. However, `FakeResource` does not simulate errors inside `close`, aliasing, or concurrent contention—add tests matching your risk profile.

### 20.2. Testing Failure on the Second Acquire

A high-value test: create two fake context managers where the first enters cleanly and the second raises on enter. Verify the first exits exactly once:

~~~python
from contextlib import ExitStack


class FakeManager:
    def __init__(self, *, fail_enter=False):
        self.fail_enter = fail_enter
        self.exits = 0

    def __enter__(self):
        if self.fail_enter:
            raise RuntimeError("Failed to acquire resource")
        return self

    def __exit__(self, exc_type, exc, tb):
        self.exits += 1
        return False


first = FakeManager()
second = FakeManager(fail_enter=True)

try:
    with ExitStack() as stack:
        stack.enter_context(first)
        stack.enter_context(second)
except RuntimeError:
    pass

assert first.exits == 1
assert second.exits == 0
~~~

Key assertion: **the previously acquired resource is released**, while the resource that failed acquisition is never exited as if owned.

### 20.3. Testing That Locks Are Released After Exceptions

~~~python
import threading


lock = threading.Lock()

try:
    with lock:
        raise RuntimeError("Error inside critical section")
except RuntimeError:
    pass

acquired = lock.acquire(blocking=False)
assert acquired
if acquired:
    lock.release()
~~~

Using a non-blocking try-lock confirms the lock can be reacquired after an exception exits `with`. **Do not mistake this test for a proof against deadlocks under all schedules**; race conditions require separate tests and reasoning.

### 20.4. Real Resources Need Integration Tests

Fakes verify **close/release call logic**, not real OS/driver behavior:

- Open a temporary file and test real write/close semantics in your target environment.
- Open local TCP sockets with timeouts and test EOF and error branches.
- Measure handle counts before and after large request loops.
- Exercise DB pools under concurrency, failing queries, and rollbacks.
- Cancel async tasks while holding locks or connections.
- Shut down the service while requests are in flight.

In tests, isolate test paths and avoid touching production data or user files.

### 20.5. Do Not Measure Open Counts Only at Test End

A program might free everything after 60 seconds yet spike above limits in the first second, failing before cleanup runs. Also measure:

- **Peak active handles/connections**.
- **Hold times** for locks, permits, and connections.
- Count of requests **waiting** for resources.
- **Acquire/close error rates**.
- Graceful shutdown duration and leftover live tasks.
- Long-term growth trends relative to traffic.

Clean counts at shutdown mean little if the system **ran out mid-load**.

## 21. Capacity Analysis, Load, and Resource Pressure

### 21.1. Little's Law and Concurrency

In a stable system under queueing-theory assumptions, **Little's Law** relates:

\[
L=\lambda W,
\]

where \(L\) is the average number of requests in the system, \(\lambda\) is average throughput, and \(W\) is average time spent in the system.

If every request holds **one DB connection** throughout its processing time, average occupied connections scale with **hold duration**. For example:

- Service handles 100 requests/second.
- Each request holds a connection for 0.05 seconds on average.
- Average active connections needed \(\approx 100\times0.05=5\).

This is an **average**, not an automatic optimal pool size. Account for bursts, processing-time distributions, tail latency, DB limits, and requests that need no connection.

### 21.2. Shortening Hold Time Can Increase Throughput

If a request holds a connection for 0.5 seconds instead of 0.05 seconds at the same idealized throughput, average connections jump from ~5 to ~50. Moving independent CPU work **outside the borrow window** cuts concurrent connection demand.

However, if those computations must read a consistent transaction snapshot, shrinking scope must not break **business correctness**. Every optimization must preserve invariants.

### 21.3. Buffer Limits and Payload Sizes

Handling file uploads on a server typically requires:

- Request size limits.
- Chunked streaming instead of reading everything into RAM.
- Temporary files or streaming directly to target storage.
- Timeouts, quotas, and backpressure.
- Cleaning up temporary files on cancelled uploads.
- Format validation and access checks.

Reading all at once:

~~~python
payload = request_body.read()
~~~

can fail badly if a client uploads gigabytes into bounded RAM. Streaming reduces peak memory, provided you **also close streams and clean temp files on errors**.

### 21.4. Locks Are Resources With Hold Times

A mutex guarding an in-memory cache might normally be held briefly; accidentally calling a database inside that critical section can raise hold time thousand-fold.

Track **lock hold time**, **wait time**, **contention rate**, and timeouts—looking at percentiles (`p95`, `p99`), not just averages, since rare long holds stall many callers.

### 21.5. Quotas Are Part of Safe Protocol Design

Facing untrusted inputs, enforce:

- Maximum concurrent sockets?
- Concurrent upload streams per client?
- Maximum network frame bytes?
- Maximum DB connection hold time per request?
- Maximum queued tasks?
- Error vs. wait behavior when limits hit?

**Bounds** are part of resource-exhaustion defense. Increasing capacity without quotas leaves systems vulnerable to external load spikes or abuse.

## 22. Real-World Scenario: Assignment Submission and Grading Service

Suppose a learning platform has an endpoint accepting assignment uploads, saving metadata to a DB, and enqueuing a message for grading workers. One request may touch:

1. An HTTP socket managed by the web server/framework.
2. An upload stream reading bytes.
3. A temporary file receiving content.
4. A pooled DB connection and transaction writing metadata.
5. A queue producer publishing a message.
6. A semaphore capping concurrent uploads.

### 22.1. Layered Ownership

| Resource | Appropriate owner | When to release |
| --- | --- | --- |
| Framework-accepted HTTP socket | Web server/framework | When request/connection finishes per protocol |
| Request stream | Framework or handler per contract | After reading or request abort |
| Temporary file | Upload handler/job | After moving to durable storage or on error |
| DB connection pool | Pool; borrowed by handler | After transaction and before request finishes |
| Message producer | Service or dedicated pool | Per producer lifecycle, not per request if shared |
| Semaphore permit | Handler-level limiter | Immediately after bounded upload phase |

No single rule like "any function receiving a reference must close it" fits the entire list. **Each resource has a distinct owner.**

### 22.2. Idealized Processing Flow

~~~text
REQUEST ARRIVES
    |
    v
Check permissions + size limits
    |
    v
Acquire upload permit
    |
    v
Open temp file -> stream chunks -> validate data
    |
    v
Move file to durable storage per protocol
    |
    v
Borrow DB connection
    |
    v
BEGIN -> write metadata -> COMMIT
    |
    v
Publish grading request reliably
    |
    v
Return response to user
    |
    v
Release connection / temp file / permit per ownership
~~~

This diagram shows logical stages, **without magically making everything atomic as one transaction**. Specifically, writing to object storage, committing to a DB, and publishing to a queue span **separate systems**.

### 22.3. Failures That Must Be Distinguished

- **Upload over quota:** Stop buffering unchecked; return error, clean partial temp state.
- **Client disconnects:** Handler detects cancellation/EOF and cleans streams/temp files.
- **File write failure:** Do not claim saved; release acquired resources.
- **DB timeout:** Do not hold connection indefinitely; determine commit state when uncertain.
- **Queue unreachable:** Do not claim grading is queued; persist intent or retry cleanly.
- **Duplicate grading message:** Grading jobs must be idempotent.
- **Process killed:** Code cleanup may not run; use recovery policies for orphaned temp files and incomplete jobs.

### 22.4. Transactional Outbox for DB–Queue Boundaries

To ensure a committed DB record has its **event-publishing intent** stored durably within the same DB transaction, apply the **transactional outbox** pattern:

~~~text
BEGIN DB transaction
    save submission metadata
    save outbox event SubmissionCreated
COMMIT

A separate worker:
    reads committed outbox rows
    publishes message
    marks publication status per policy
~~~

This reduces the risk of **DB committing while the process dies before recording the message intent**, provided both writes share the same transaction.

Still, the relay worker can crash after sending and before marking the outbox row, causing **duplicate delivery**. Consumers must apply idempotency/deduplication; outbox alone does not magically give end-to-end exactly-once semantics.

### 22.5. Crash Recovery Procedures

Reliable systems account for resources that bypassed cleanup:

- Temp files carry **TTL/age rules** and safe sweepers removing only files confirmed inactive.
- Jobs carry **stable IDs** and durable status to detect retries/duplicates.
- DB uses transactions and state constraints.
- Queues use acknowledgments and redelivery on worker failure.
- Stored objects reconcile periodically against DB state.
- Cleanup jobs themselves obey least privilege, quotas, and monitoring.

Exact details depend on your stack. **A `finally` block cannot replace process-crash recovery or distributed consistency.**

## 23. Resource-Lifecycle Design Workflow for a New Feature

Apply this process upfront rather than waiting for handle exhaustion in production:

**Step 1 — List all resources.** Beyond RAM: files, sockets, DB connections, transactions, mutexes, permits, subprocesses, timers, subscriptions, temp files, caches, and external writes.

**Step 2 — Assign owners.** Did this function create it, borrow it, or transfer it? Who closes/releases? Avoid two owners double-closing or zero owners leaking.

**Step 3 — Pinpoint acquire timing.** If cache satisfies a read, do you even need a DB connection yet? Narrow hold windows unless transactions forbid it.

**Step 4 — Bind cleanup right after successful acquire.** Use `with`/`async with`/`ExitStack` in Python, RAII in C++, `try-with-resources` in Java, scoped `defer` in Go, or ownership/`Drop` in Rust.

**Step 5 — Handle partial-acquire failures.** If file A opens and file B fails, A still closes. If holding a permit and DB borrow fails, release the permit.

**Step 6 — Trace error and cancellation paths.** Early returns, exceptions, timeouts, cancellations, EOF, retries, and shutdown—does every exit clean up?

**Step 7 — Separate commit from handle cleanup.** Closing a file is not `fsync`; returning a connection is not commit; closing a socket is not remote execution proof. Define success boundaries.

**Step 8 — Define release order.** Wrappers usually close before underlying resources; locks release after shared invariants hold; transactions end before pooled connections return.

**Step 9 — Set timeouts, deadlines, and quotas.** Waits for locks, pools, or sockets can hang; bound waits, retries, and queue lengths. Treat timeout as a **failure path**, not proof of release.

**Step 10 — Evaluate concurrency.** Shared across threads, async tasks, processes, or hosts? Does an in-process mutex suffice? Could reversed lock orders deadlock?

**Step 11 — Instrument observability.** Track active handles, checked-out connections, lock wait times, queue depths, cleanup errors, and post-restart leftovers.

**Step 12 — Test happy and failure paths.** Inject faults after each acquire step, test partial initialization, timeouts, cancellations, concurrent load, and graceful shutdown.

**Step 13 — Plan crash recovery.** When killed or powered off, which external states need leases, TTLs, logs, sweepers, or reconciliation?

**Step 14 — Document API contracts.** E.g., "Borrows open file, does not close"; "Returns context manager for `with`"; "Releases connection back to pool"; "Reports success only post-commit".

### 23.1. Resource-Management Contract Template

~~~text
Resource:
  Resource type:
  Allocating system:
  Limit / quota:

Ownership:
  Who acquires:
  Who owns:
  Is borrowing allowed:
  When ownership transfers:

Lifecycle:
  When acquired:
  Usage scope:
  When released:
  Release order:
  Can release fail:

Failure paths:
  Acquire fails:
  Use fails:
  Timeout:
  Cancellation:
  Process crash:

Correctness:
  Required invariants:
  Commit/rollback semantics:
  Retry and idempotency:
  Concurrency rules:

Observability:
  Metrics:
  Logs/events:
  Happy-path tests:
  Failure and recovery tests:
~~~

This template scales from a small file helper to a high-concurrency service, ensuring **critical lifecycle questions are never skipped**.

### 23.2. Triage Order for Resource-Exhaustion Incidents

When seeing "too many open files" or "connection pool exhausted":

1. Confirm **which exact resource is exhausted** and its active limit.
2. Graph open resource trends against time and request rate.
3. Locate every acquire and cleanup site across normal and error paths.
4. Measure **active, pending, and hold time** by component.
5. Audit timeout, cancel, retry, exception, and partial-acquire branches.
6. Fix ownership, scoping, or backpressure, then verify under comparable load.
7. Only then raise quotas/pool size if justified by real capacity needs.

Never blindly increase descriptor limits and declare a leak solved. Nor blame every saturation event on a leak: **genuine concurrent load growth** may call for capacity or throttling.

## 24. Common Misconceptions

| Misconception | Why wrong or incomplete | Accurate view |
| --- | --- | --- |
| "GC means no need to close files/sockets" | GC manages memory; finalization can lag arbitrarily | Close explicitly via scope/ownership |
| "Just put `close` after `return`" | Code after `return` never executes | Use `with`, `finally`, or RAII |
| "`finally` only runs without exceptions" | `finally` runs on normal exits and standard exceptions | Still account for kills/crashes and errors inside `finally` |
| "Open several resources then use one `try`" | Second acquire can fail before entering `try` | Bind cleanup per acquire or use `ExitStack` |
| "Closed file guarantees power-loss safety" | `close` differs from flush/fsync/durability | Match write guarantees to OS and filesystem |
| "Opening with `w` leaves old data intact until `write`" | Opening can truncate immediately | Choose mode carefully; consider temp + replace |
| "Socket `recv(4096)` returns one full message" | TCP is a byte stream | Use explicit framing and read loops |
| "`sendall` succeeding means server processed request" | Only means bytes were handed off locally | Require application-level acknowledgment |
| "Timeout means the command wasn't executed" | Response may drop after server committed | Use request IDs, state checks, idempotency |
| "Closing a socket erases all TCP state" | TCP has teardown and kernel states | Separate process handles from protocol state |
| "`TIME_WAIT` always means a leak" | Often normal TCP teardown behavior | Check trends, socket types, and traffic rate |
| "Repeated lock release is harmless" | Extra release on locks/semaphores errors or breaks invariants | Release once per successful acquire |
| "`with lock` protects across all processes" | In-process locks have single-process scope | Choose synchronization matching system scope |
| "GIL makes `counter += 1` always business-safe" | Multi-step logic and runtimes still race | Use proper locks, atomics, or transactions |
| "Holding mutex across slow API calls is safer" | Long I/O drives contention and deadlocks | Shrink critical sections when semantics allow |
| "Swapping `Lock` for `RLock` fixes deadlocks" | `RLock` does not break multi-lock cycles | Analyze lock ordering and wait graphs |
| "Semaphore of 5 means mutual exclusion" | Permits up to 5 concurrent tasks | Use a mutex for exclusivity |
| "`notify` means condition holds permanently" | Waiters must recheck predicates | Use `wait_for` or `while` loops |
| "Returning DB connection means transaction committed" | Connections and transactions have distinct lifecycles | End transactions explicitly |
| "`with sqlite3.connect` closes connection" | `sqlite3` context manager manages transactions, not closing | Use `closing`/`close` at owner scope |
| "`async with` guarantees cleanup under process kill" | Cleanup needs runtime execution and can fail/cancel | Design cancellation and crash recovery |
| "Spawning a background task and returning means done" | Tasks can linger or fail silently | Use structured concurrency / supervisors |
| "RAII proves data was durably committed" | Destructors primarily release; commits need explicit checks | Separate cleanup from durability |
| "Checking return value tests cleanup" | Handles/locks can leak despite right outputs | Assert post-call resource release across errors |
| "Bigger pool fixes all timeouts" | Can overload DB and hide leaks | Measure hold time, leaks, throughput, and capacity |
| "Resource cleanup rolls back business effects" | Emails, payments, commits are not auto-reversed | Design transactions, idempotency, compensation |

## 25. Practice Exercises and Solutions

### Exercise 1 — Spot the Leak in a File Reader

Given:

~~~python
def read_first(path):
    f = open(path, "r", encoding="utf-8")
    text = f.read()
    if not text:
        return "EMPTY"
    f.close()
    return text
~~~

Where can this leak resources? Fix it.

**Answer:** Returning `"EMPTY"` skips `close`. Also if `read` raises, `close` is skipped. Fix:

~~~python
def read_first_safe(path):
    with open(path, "r", encoding="utf-8") as f:
        text = f.read()
        return text if text else "EMPTY"
~~~

The `with` scope closes even on early returns or standard Python exceptions.

### Exercise 2 — Two Files and Second-Acquire Failure

Given:

~~~python
a = open("first.txt", "r", encoding="utf-8")
b = open("second.txt", "r", encoding="utf-8")
try:
    print(a.read(), b.read())
finally:
    b.close()
    a.close()
~~~

What happens if opening `second.txt` fails?

**Answer:** Execution never enters `try/finally`, so **`a` can remain open**. Use nested `with` or `ExitStack`:

~~~python
with open("first.txt", "r", encoding="utf-8") as a:
    with open("second.txt", "r", encoding="utf-8") as b:
        print(a.read(), b.read())
~~~

If the second open fails, `a`'s `with` block still exits and closes `a`.

### Exercise 3 — Closed Handle With Remaining Alias

~~~python
f = open("lesson.txt", "r", encoding="utf-8")
g = f
f.close()
~~~

Can `g.readline()` still be used validly?

**Answer:** Not under an open-file contract. `f` and `g` point to the same file object; closing through `f` closes it. Reading via `g` can raise an error. **An alias does not grant an independent resource.**

### Exercise 4 — `flush`, `fsync`, and `close`

An app writes a config file, calls `close`, and declares "guaranteed to survive power loss". Is that claim warranted?

**Answer:** No. `close` may flush file-object buffers without automatically guaranteeing device persistence everywhere. High durability requires `flush`/`fsync` and platform-appropriate directory/metadata syncing, alongside consistency, backups, or recovery protocols.

### Exercise 5 — Single TCP `recv`

A client expects a 10,000-byte message, calls `recv(10000)` once, and gets 900 bytes. Can it conclude the server only sent 900 bytes?

**Answer:** No. TCP is a byte stream; `recv` can return fewer bytes than requested while more data is in flight. You need framing and a read loop until enough bytes arrive or EOF/error/deadline occurs.

### Exercise 6 — `sendall` and Partial Transmission Errors

A client sends a payment command with `sendall`, hits a timeout, and immediately retries. What can go wrong?

**Answer:** `sendall`/timeout leaves unclear how far the server processed the request. The first attempt may have committed payment, making a naive retry charge twice. Use idempotency keys, status checks, and retry policies. Closing the old socket is necessary yet **does not stop duplicate business effects**.

### Exercise 7 — Locks and Exceptions

~~~python
lock.acquire()
state["balance"] -= 10
validate()
lock.release()
~~~

If `validate()` raises, what goes wrong?

**Answer:** The lock stays acquired, blocking other tasks; and `state` was mutated prior to validation. Use `with lock` or `try/finally` to guarantee release, and **validate before mutating** (or apply transactions/rollback) to preserve invariants.

### Exercise 8 — Timed Acquire

A function calls `lock.acquire(timeout=1)` and gets `False`. Should `finally` call `lock.release()`?

**Answer:** No. It never acquired ownership, so releasing is invalid. Record the boolean result and release only if `True`. Specific lock APIs vary, yet this ownership check is universal.

### Exercise 9 — Two Locks and Deadlock

Thread A acquires X then waits for Y; Thread B acquires Y then waits for X. Why can the program hang? Suggest one prevention strategy.

**Answer:** The two threads can form a circular wait. Enforce a **global ordering (always acquire X before Y, release in reverse)**. Other options include timed try-locks, redesigning ownership, or avoiding holding multiple locks concurrently.

### Exercise 10 — Semaphores Are Not Mutexes

A semaphore is initialized to 4. How many tasks can enter the guarded section simultaneously? Does it prevent two concurrent tasks from corrupting a global counter?

**Answer:** Up to 4 tasks holding permits per contract. It does **not** ensure mutually exclusive mutation, since multiple tasks enter at once. Use a mutex or atomics for exclusive read–modify–write updates.

### Exercise 11 — Condition Variables

A consumer wakes from notification yet finds the queue empty. Is this necessarily a bug in the condition variable?

**Answer:** No. Consumers must recheck the predicate in a `while` loop or `wait_for`; spurious wakeups or another consumer popping the item can occur. `notify` signals **possible state change**, not a reserved item.

### Exercise 12 — Go `defer` Inside a Loop

A Go function processes 10,000 files, calling `os.Open` and `defer f.Close` directly inside one loop in one function. Why can descriptors run out despite `defer`?

**Answer:** Deferred calls run when the **enclosing function returns**, not per loop iteration. While looping, thousands of files remain open. Move per-file handling into a helper function with its own `defer` scope, or close explicitly per iteration.

### Exercise 13 — SQLite Context Manager

In Python, does `with sqlite3.connect(path) as conn` automatically **close** `conn` when leaving `with`?

**Answer:** No. On `sqlite3.Connection`, the context manager handles committing/rolling back transactions per library rules; it **does not close the connection**. Call `conn.close()` or wrap with `contextlib.closing` in the owning scope.

### Exercise 14 — Async Cancellation

An `asyncio` task inside `async with lock` gets cancelled while awaiting I/O. Under standard cancellation, what ensures the lock is released? What edge cases still need attention?

**Answer:** The async context manager's exit runs as propagated cancellation exits the block, releasing `lock`. Edge cases include errors/cancellations during async cleanup, blocking calls or code swallowing cancellation, and hard process kills bypassing cleanup—requiring deadlines, shutdown policies, and recovery.

### Exercise 15 — Connection Pools

A pool has 8 connections; each request borrows one and then calls an external API taking 5 seconds before returning it. What is wrong, and how to improve it?

**Answer:** Only ~8 requests can hold connections concurrently; others stall or time out even while waiting on external APIs rather than the DB. If semantics allow, finish the DB transaction and return the connection **before calling the external API**, reborrowing later if needed. If strict continuous consistency is required, redesign the workflow rather than splitting transactions improperly.

### Exercise 16 — Sizing and Little's Law

Each task holds a connection for 0.1 seconds on average; the service handles 200 requests/second. Under a steady-state model where each request holds one connection for that duration, roughly how many connections are busy on average?

**Answer:**

\[
L=\lambda W=200\times0.1=20.
\]

Roughly 20 busy connections **on average**. This is not an automatic optimal pool size; account for bursts, tail latency, failures, transactions, and DB caps.

### Exercise 17 — Temp Files After Request Cancellation

An upload API writes a temp file and handles cancellation. If `finally` runs cleanup, is the problem completely solved?

**Answer:** Not completely. `finally` handles normal runtime cancellation, whereas process crashes or hard kills still leave temp files behind. Add TTLs or safe sweepers using stable IDs/locks to avoid deleting active files, plus storage reconciliation.

### Exercise 18 — Cleanup vs. Commit

A request commits a DB transaction and then fails closing the response socket. Can `socket.close()` roll back the DB? Can we conclude the business operation did not happen?

**Answer:** No. The transaction already committed; `socket.close()` never reverses a commit. The client may miss the response and retry, making request IDs, idempotency, and status queries essential. Socket cleanup and transaction correctness are separate duties.

### Exercise 19 — Planning Multiple Resources

A function acquires a semaphore permit, opens a file, and borrows a DB connection, with potential exceptions anywhere. Describe a sound cleanup order and Python structure.

**Solution:** Bind cleanup immediately after each acquire; use `with semaphore`, `with open(...)`, and a pool context manager (or `ExitStack` for dynamic sets). Clean up in reverse order (connection after ending transaction per policy, then file, then permit). Never release connections/permits if acquire failed; never confuse release with commit.

### Exercise 20 — Diagnosing Descriptor Exhaustion

After 100,000 requests, open descriptors grew from 100 to 10,000 while few requests are currently running. What investigative steps help?

**Hints:** Plot descriptors over time and by type; inspect socket/file open sites, exception/timeout/retry/cancel branches, wrapper references, and untracked background tasks. Run a repeatable load loop measuring handles before and after. Do not merely raise OS limits; use data to tell a leak from real load.

## 26. Summary

**Files, sockets, locks, semaphores, and DB connections** are all resources with **bounds, lifetimes, and ownership contracts**. A correct program not only computes results, it **reclaims everything acquired** properly—even across exceptions, timeouts, cancellations, and partial acquisition failures.

Practical principles:

- **Every successful acquire needs a matching release path.** Bind cleanup beside acquire via `with`, `finally`, `ExitStack`, RAII, `try-with-resources`, `defer`, or ownership/`Drop`.
- **Distinguish owned, borrowed, and transferred.** Never close a caller's borrowed resource; never return an already-closed handle as if usable.
- **Know cleanup limits.** GC does not replace prompt closing; `file.close` differs from `fsync`/durability; returning a connection differs from commit; `socket.close` does not prove remote processing.
- **Keep lock and permit hold scopes minimal and valid.** Never release without acquiring; avoid slow I/O inside locks; analyze deadlocks, starvation, and lock order.
- **Respect TCP as a byte stream.** One `recv` is not one message; use framing, deadlines, and size caps.
- **Handle cancellation and errors everywhere.** Async cancellation, retries, and graceful shutdown all need cleanup policies; hard process kills still demand external recovery.
- **Measure and enforce quotas.** Track active handles, hold times, queues, contention, and acquire errors; bound concurrency to stop leaks and cascading overload.
- **Test failure paths.** Beyond return values, prove files close, locks unlock, connections return, transactions stay consistent, and external side effects do not duplicate.

Make these design questions a habit: **"Who provisions this resource, who owns it, how long is it held, who releases it, what happens if the next step fails, and how do we prove the final state is right?"** Answering them clearly underpins safe, stable, reliable programs on real operating systems, networks, and databases.
