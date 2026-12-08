# Inter-Process Communication and Data Sharing Mechanisms

Imagine a learning platform: an API server process receives assignment submissions, a grading process runs heavy jobs, an analytics process updates progress, and another service dispatches notifications. They must exchange data such as **submission IDs**, **grading results**, **job status**, and **error reports**. If each process has its own private memory, how does one process send data to another? If multiple processes view a shared region, who prevents writes from overwriting each other?

Those questions belong to **Inter-Process Communication (IPC)** and **synchronized data sharing**. The operating system provides mechanisms such as **pipes**, **sockets**, **shared memory**, and synchronization primitives. Libraries, message brokers, files, and databases build higher-level communication on top. Choosing a mechanism is not just about raw speed: it also governs **data lifetimes, trust boundaries, ordering, atomicity, memory caps, failure recovery, and scalability**.

This lesson belongs to the **Operating Systems** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**. It connects concepts to data structures (queues, ring buffers), algorithms (invariants, termination), data representation (bytes and serialization), programs and memory, OSes, networking, and databases. Examples use Python and Unix-style interfaces; availability and exact guarantees vary across platforms.

## Learning Objectives

After this lesson, you can:

1. Explain why **processes typically hold separate virtual address spaces**, whereas threads inside one process share memory regions.
2. Distinguish **message passing** from **shared memory** and identify the synchronization costs of each.
3. Compare **anonymous pipes**, **named pipes/FIFOs**, **sockets**, **message queues**, **shared memory**, **memory-mapped files**, regular files, and databases.
4. Understand **byte streams vs. framed messages**, framing, serialization, protocol versioning, and input validation.
5. Analyze **race conditions**, **lost updates**, **critical sections**, **mutexes**, **semaphores**, **condition variables**, **events**, **atomicity**, and **deadlocks**.
6. Use Python examples to pass messages via `multiprocessing.Pipe`/`Queue` and share data via `shared_memory` or `Value` with locks.
7. Recognize the impacts of **backpressure**, timeouts, task cancellation, crashes, retries, duplicate messages, and lost messages.
8. Design security boundaries for IPC: permissions, authentication, authorization, untrusted payload defense, resource caps, and secret hygiene.
9. Choose IPC mechanisms tailored to a learning platform's real requirements and know how to test, benchmark, and diagnose failures.

## 1. Processes, Threads, and Memory Boundaries

A **process** is an OS-managed execution context carrying execution state, security credentials, open resources, and its own **virtual address space** per the OS model. A **thread** is an execution control stream inside a process; sibling threads typically share that process's address space.

```text
Process A                           Process B
┌───────────────────────────┐       ┌───────────────────────────┐
│ Code, data, heap of A     │       │ Code, data, heap of B     │
│ Thread A1   Thread A2     │       │ Thread B1                 │
│    ↘          ↙           │       │     │                     │
│  Shared addresses in A    │       │  Private addresses of B   │
└────────────┬──────────────┘       └────────────┬──────────────┘
             │                                   │
             └──── IPC / shared resources ───────┘
```

Variables in two different processes can print **the exact same virtual address number**, yet **do not point to the same physical RAM page or object**. Address mappings are managed per address space alongside explicitly configured shared regions.

### 1.1. Isolation for Safety and Fault Containment

Process boundaries allow the OS to isolate memory and resources. If an image-processing worker crashes, it does not directly corrupt the HTTP server's heap. Still, a process **can cause harm across IPC** if interfaces skip permission checks, input validation, or resource caps.

### 1.2. Threads Do Not Need IPC to Share Objects

Two threads inside one process can access a shared data structure directly, needing synchronization for concurrent writes. Two separate processes **do not automatically** share a Python `list` merely by importing the same module.

### 1.3. `fork` and Copy-on-Write Are Not "Shared Mutable Memory"

On Unix-like systems, `fork` spawns a child process from the caller. The OS often uses **copy-on-write (COW)** to share physical backing pages until either writes. With ordinary private memory, mutating a variable in the child **does not update the parent's variable**.

```python
# Illustrative example only for environments supporting os.fork();
# not portable Python across every platform.
import os

value = 10
pid = os.fork()
if pid == 0:
    value = 99
    print("Child:", value, flush=True)
    os._exit(0)
else:
    os.waitpid(pid, 0)
    print("Parent:", value)  # 10
```

This illustrates **state separation**, not a recommendation to call `fork` casually inside complex multithreaded runtimes. Python versions and OSes support different process start methods.

### 1.4. Framing the IPC Problem

For two processes to cooperate, we either send **payloads** or provide a **shared accessible resource**:

- **Message passing:** sender transmits bytes/messages; receiver materializes its own copies.
- **Shared state:** both sides map or access a common mutable store, requiring explicit synchronization protocols.

Both combine cleanly—for example, placing huge image bytes in shared memory while passing **segment name, offset, and length** over a socket.

## 2. Families of Communication Mechanisms

| Mechanism | Exchange Unit | Typical Scope | Synchronization / Key Traits |
| --- | --- | --- | --- |
| **Anonymous pipe** | Unidirectional byte stream | Related processes inheriting descriptors | Bounded buffer; EOF follows writer handle lifetimes |
| **Named pipe / FIFO** | Byte stream | Same-host processes opening a FIFO path | Opening/reading/writing may block; not persistent logs |
| **Unix-domain socket** | Byte stream or datagram | Same-host on supporting OSes | Bidirectional; supports OS peer credentials and FS permissions |
| **TCP socket** | Ordered byte stream in a connection | Same-host or over network | Preserves no application message boundaries |
| **UDP socket** | Datagram | Same-host or over network | Preserves datagram boundaries; no delivery/ordering guarantees |
| **OS message queue** | Queued messages | Same-host / supported OSes | Size caps, permissions, priority rules depend on API |
| **Process library queue** | Serialized objects or API payloads | Worker processes managed by library | Cross-host support or durability depends on backend |
| **Shared memory** | Raw bytes / memory region | Primarily same-host | Multiple readers/writers must synchronize explicitly |
| **Memory-mapped file** | Bytes across mapped region | Processes sharing a filesystem | Write visibility, flushes, and durability depend on OS |
| **File / database** | Records or documents | Local or networked | Permissions, locks/transactions, I/O cost, and durability |
| **Message broker** | Application messages | Multi-process / distributed | Queuing, retries, ACKs, durability depend on broker/config |

This is a conceptual map rather than claiming every OS implements every API identically. For instance, **Unix-domain sockets** vary across platforms, and **Windows named pipes** differ significantly from POSIX FIFOs.

### 2.1. Practical Selection Axes

Before picking a mechanism, ask:

1. Are peers on the **same host** or **different hosts**?
2. Are you transferring **byte streams**, **small messages**, or **huge blobs**?
3. Does data only live while both processes run, or must it **survive crashes**?
4. Do you need **unidirectional**, **bidirectional**, or **one-to-many** communication?
5. Are there multiple concurrent writers? **Who is the source of truth?**
6. If the receiver lags or dies, should the sender **block, drop data, persist, or fail**?

A low-syscall option is not automatically better if it shifts complex synchronization and crash recovery onto application code.

## 3. Byte Streams Lack Built-In Message Boundaries

If a sender writes two chunks:

```text
Send: "ABC"      then "DEF"
```

a **stream** receiver may observe:

```text
Read 1: "AB"
Read 2: "CDEF"
```

or any split/coalescing pattern. Sender `send`/`write` counts never match receiver `recv`/`read` counts 1-to-1.

### 3.1. Framing Is Required

Common wire protocols use:

- **Fixed length:** every record has known size.
- **Length prefix:** send byte length header followed by exact payload bytes.
- **Delimiters:** e.g., newline-delimited JSON with explicit escaping rules.
- **Structured headers:** version, message type, length, checksums, etc.

Simple framed layout:

```text
┌───────────────────┬──────────────────────────────────┐
│ 4-byte length N   │ N bytes UTF-8/JSON payload       │
└───────────────────┴──────────────────────────────────┘
```

Without bounding `N`, an untrusted peer can trick the receiver into allocating gigabytes. **Framing and size caps** are part of any safe protocol contract.

### 3.2. Datagram Boundaries Differ

UDP and datagram sockets preserve **one datagram** boundaries at the transport layer, yet packets can drop, reorder, or truncate if receive buffers are too small. Transport boundaries still do not automatically produce valid Python/JSON objects.

**Transport units** and **payload semantics** remain two separate layers.

## 4. Anonymous Pipes: Connecting One Process's Output to Another's Input

A Unix-style **pipe** pairs one read end and one write end. One side writes bytes into a kernel buffer; the other reads them—commonly wired by shells or parent processes launching children.

### 4.1. Shell Pipelines

```bash
# Illustrative Unix-like shell pipeline:
printf '%s\n' 'lesson:71' 'lesson:72' 'course:7' | grep '^lesson:'
```

`printf`'s `stdout` connects to `grep`'s `stdin` via a pipe. `grep` performs filtering; the kernel knows nothing about "lesson" semantics.

### 4.2. EOF Depends on Open Write Ends

Only after **all write-end descriptors close** and buffered bytes drain do readers observe EOF. If any process accidentally **keeps an open duplicate write descriptor**, readers hang forever awaiting EOF even after the main sender exits.

Closing **unused pipe ends in both parent and child** is mandatory for correctness.

### 4.3. Bounded Buffers and Blocking

Pipes have **finite kernel capacity**, not infinite RAM. Writing faster than readers drain eventually **blocks** writes (or returns would-block in non-blocking mode).

If all readers close first, writing triggers **`SIGPIPE`** or `EPIPE` on Unix-like OSes. Not every pipe failure means "out of data."

### 4.4. Python `subprocess`: Talking to Child Processes

```python
import subprocess
import sys

script = (
    "import sys\n"
    "for line in sys.stdin:\n"
    "    print(line.strip().upper())\n"
)

completed = subprocess.run(
    [sys.executable, "-c", script],
    input="lesson 71\nlesson 72\n",
    text=True,
    capture_output=True,
    timeout=5,
    check=True,
)
print(completed.stdout)
# LESSON 71
# LESSON 72
```

Python spawns the child, feeds `stdin`, captures `stdout`/`stderr`, and waits under `subprocess.run`'s contract. `text=True` handles text encoding per locale/settings; binary protocols require raw `bytes` and explicit encoding.

**Security note:** argument lists like `[sys.executable, "-c", script]` avoid shell string splitting. Still, if `script` or the executable path comes from untrusted input, **arbitrary code execution** remains possible—`subprocess` is not automatically safe.

### 4.5. Deadlocks with Manual Pipes

If a parent waits for the child to exit before reading `stdout`, while the child fills the pipe buffer waiting for the parent to read `stdout`, **both deadlock permanently**.

With `Popen`, calling `communicate()` multiplexes `stdin`/`stdout`/`stderr` safely alongside wait timeouts—noting `communicate()` buffers output in memory, so stream or redirect to disk for huge payloads.

## 5. Named Pipes / FIFOs: Unrelated Processes Without a Common Parent

A POSIX **FIFO** places a named entry in the filesystem so unrelated processes knowing its path can open it. Kernel pipes still shuttle bytes in memory; **a FIFO is not a persistent log file on disk**.

### 5.1. Illustrative Commands

```bash
# Run only in a controlled Unix-like test environment.
mkfifo ./course-events.fifo

# Terminal 1: wait and read incoming lines.
cat ./course-events.fifo

# Terminal 2: send one event line.
printf '%s\n' '{"course_id":7,"event":"completed"}' > ./course-events.fifo

# After experimenting: close programs and clean up FIFO name.
rm ./course-events.fifo
```

**Opening** a FIFO can block until a peer opens the opposite end depending on mode and OS; non-blocking opens require handling missing-peer states. This illustrates the mechanism, not crash-durable event logging.

### 5.2. Path Permissions Do Not Replace Business Auth

Filesystem permissions restrict which OS accounts may open the FIFO path, yet applications still need **application-level authentication/authorization** when distinct roles share an OS account.

### 5.3. Windows Named Pipes Are a Separate Family

Windows named pipes expose duplex channels, message/byte modes, and NT security descriptors. Never assume `os.mkfifo` runs on Windows or conflate Windows named pipes with POSIX FIFOs.

## 6. Sockets: Bidirectional IPC and the Bridge to Networking

A **socket** is a communication endpoint provided by the OS/runtime across multiple address families and types.

### 6.1. Unix-Domain Sockets vs. TCP Sockets

| Aspect | Unix-Domain Socket | TCP Socket |
| --- | --- | --- |
| Scope | Usually same machine | Same machine or across networks |
| Addressing | Filesystem path or OS-internal name | IP address + port |
| Delivery | Stream, datagram, or OS variants | Ordered byte stream in a connection |
| Peer identity | OS may expose local peer UID/PID creds | Needs app auth and usually TLS across networks |
| Overhead | Usually skips network stack layers | Traverses TCP/IP stack, routing, network links |
| Security | Socket file permissions and peer cred checks | Firewalls, TLS, identities, authorization |

**Never assume absolute speed rankings** without measuring your environment. Local sockets still pay copy, buffer, and context-switch costs; local TCP is often fast enough and operationally simpler.

### 6.2. Bidirectional Connections

Unlike simple one-way pipes, **stream sockets** let both ends read and write concurrently over one connection—fitting:

- **Request/response:** send grading job, await result.
- Control commands plus status updates.
- Multi-record protocols, heartbeats, and error frames.

Bidirectionality introduces protocol questions: **who sends what when, how connections close cleanly, and how responses match concurrent requests**.

### 6.3. Applications Must Close Connections Cleanly

Dropping a Python reference is not a clean shutdown protocol. Sockets need explicit `close` lifecycles, handling pending I/O, connection errors, and protocol-level close notifications before tearing down.

## 7. Python `socket.socketpair` and Byte-Stream Handling

`socket.socketpair` creates a connected socket pair on supporting OSes. Below runs both ends in one process purely to show **stream semantics**; identical sockets work across processes via inherited or passed handles.

```python
import socket


def recv_exact(sock: socket.socket, count: int) -> bytes:
    """Read exactly `count` bytes; raise EOFError if peer closes early."""
    chunks = []
    remaining = count
    while remaining > 0:
        piece = sock.recv(remaining)
        if not piece:
            raise EOFError("Connection closed mid-message")
        chunks.append(piece)
        remaining -= len(piece)
    return b"".join(chunks)


left, right = socket.socketpair()
try:
    left.sendall(b"HELLO")
    print(recv_exact(right, 5))  # b'HELLO'
finally:
    left.close()
    right.close()
```

Because `recv` can return **fewer bytes than requested**, helper loops are mandatory. One `recv(5)` on a stream never guarantees 5 bytes at once.

### 7.1. Why Is `sendall` Convenient?

`send` can return after accepting only part of a buffer; `sendall` loops until the whole buffer enters the socket or an error fails. Still, `sendall` returning **never proves the peer application parsed or saved the data**.

### 7.2. Always Bound Wait Times

Sockets stall indefinitely if peers stop transmitting. Production services enforce **timeouts/deadlines**, task cancellation, connection caps, and disconnect cleanup.

### 7.3. Never Assume Received Bytes Are Valid Text

Sockets carry raw **bytes**, never magically serialized Python objects or valid UTF-8. Receivers must validate:

- Encoding (e.g., UTF-8) and decoding errors.
- Format (JSON, protobuf, CSV...) and protocol version.
- Length bounds and structural depth.
- Required fields, value domains, authorization, and business invariants.

## 8. TCP, UDP, and Transport Guarantee Limits

A remote grading service can communicate over **TCP** or protocols layered atop it. TCP guarantees **ordered, reliable byte delivery while a connection remains healthy**, via flow control and retransmissions at the transport layer.

That **does not guarantee exactly-once business execution**, especially if connections drop or processes crash.

### 8.1. "Sent" Does Not Mean "Processed"

If the sender finishes `sendall` right before the receiver crashes after kernel receipt—prior to DB commit—the sender cannot know whether the **DB transaction committed**.

Applications need **explicit contract responses**:

```text
request_id = "grade-9381"
  → server receives
  → checks permissions, computes grade, commits DB
  → returns status bound to request_id
```

Even when responses drop, the server may have completed the work—requiring **deduplication** on retries.

### 8.2. UDP Preserves Datagram Boundaries Without Ordering Guarantees

UDP fits latency-sensitive or loss-tolerant protocols where applications explicitly decide:

- Whether to retransmit?
- How to detect duplicates?
- Whether to reorder by sequence number?
- How to keep datagrams within MTU/network limits?

**UDP provides no built-in delivery, ordering, or deduplication guarantees** unless an upper-layer protocol implements them.

### 8.3. Local IPC vs. Network IPC Failure Modes

On one host, processes share kernel faults, RAM exhaustion, or host reboots. Across networks, add:

- DNS resolution and routing failures.
- Network partitions and transient drops.
- Variable jitter and retransmissions.
- Certificates, transport encryption, and service auth.
- Skewed clocks and heterogeneous timeouts.

Moving an internal API from Unix sockets to networked TCP involves far more than swapping an address string.

## 9. Message Passing with `multiprocessing.Pipe`

Python's `multiprocessing.Pipe` returns two `Connection` endpoints capable of exchanging picklable objects.

```python
from multiprocessing import Pipe, Process


def child_worker(conn) -> None:
    try:
        job = conn.recv()
        if not isinstance(job, dict) or job.get("kind") != "grade":
            conn.send({"ok": False, "error": "invalid job"})
            return

        completed = job["completed"]
        total = job["total"]
        if (
            type(completed) is not int
            or type(total) is not int
            or not 0 <= completed <= total
            or total == 0
        ):
            conn.send({"ok": False, "error": "invalid progress"})
        else:
            conn.send({"ok": True, "rate": completed / total})
    finally:
        conn.close()


if __name__ == "__main__":
    parent_end, child_end = Pipe()
    worker = Process(target=child_worker, args=(child_end,))
    worker.start()
    child_end.close()  # Parent does not use the child's copy of the endpoint.

    try:
        parent_end.send({"kind": "grade", "completed": 3, "total": 4})
        answer = parent_end.recv()
        print(answer)  # {'ok': True, 'rate': 0.75}
    finally:
        parent_end.close()
        worker.join()

    if worker.exitcode != 0:
        raise RuntimeError("Worker exited abnormally")
```

**Run as a Python script file**; under `spawn` start methods, interactive REPL/notebooks behave differently because workers must import the module cleanly. Production code also handles worker crashes, timeouts, and payload caps.

### 9.1. Differences from Raw Byte Pipes

`Connection.send`/`recv` serializes **Python objects (via `pickle`)** with API-level object boundaries rather than cross-language raw byte streams.

**Never call `Connection.recv` on data from an untrusted peer**: deserializing untrusted pickle bytes permits arbitrary code execution. Restrict `multiprocessing.Pipe` to **trusted same-trust-domain workers** or switch to validated non-pickle protocols.

### 9.2. Both Ends Must Agree on Communication Order

If both parent and child call `recv()` first, both hang forever. Protocols define explicit turns:

```text
Parent: send(job) ──────► Child: recv(job)
Parent: recv(result) ◄── Child: send(result)
```

This is a **control-flow** requirement, not just data typing.

## 10. Process Queues: Producer–Consumer Model

A **queue** decouples **production timing** from **consumption timing** across multiple producers and workers, without eliminating error handling.

```mermaid
flowchart LR
    A["HTTP/API producer"] --> Q["Job queue"]
    B["Batch import producer"] --> Q
    Q --> W1["Worker 1: grading"]
    Q --> W2["Worker 2: grading"]
    W1 --> R["Results store"]
    W2 --> R
```

### 10.1. `multiprocessing.Queue` Example

```python
from multiprocessing import Process, Queue


def sum_worker(queue: Queue) -> None:
    total = 0
    while True:
        item = queue.get()
        if item is None:  # Sentinel signaling end of work stream.
            break
        total += item
    print("Worker total:", total, flush=True)


if __name__ == "__main__":
    queue = Queue()
    process = Process(target=sum_worker, args=(queue,))
    process.start()

    for value in [5, 7, 9]:
        queue.put(value)
    queue.put(None)

    process.join()
    queue.close()
    queue.join_thread()

    if process.exitcode != 0:
        raise RuntimeError("Worker error")
    # Worker total: 21 (print ordering with other outputs varies).
```

This pushes three numbers and a **`None` sentinel** to stop the worker. With multiple workers, send one sentinel per consumer or use an explicit shutdown design.

### 10.2. `multiprocessing.Queue` Is Not a Durable Message Broker

In-memory process queues coordinate workers inside **one app launch**, lacking:

- Persistence across sudden machine/process restarts.
- Transactional DB outbox/acknowledgment guarantees.
- Distributed retry policies.
- Cross-machine authorization.
- Long-term replayable event logs.

**Never treat this pattern as guaranteeing exactly-once execution or crash survival.**

### 10.3. Bounded Queues and Backpressure

Unbounded producer queues grow RAM without limit whenever arrivals exceed service rate. Enforce:

- Item caps or byte budgets.
- Put blocking with timeouts when full.
- Explicit overload errors (`busy / retry later`).
- Controlled shedding of low-priority events where permitted.
- Bounded worker scaling rather than infinite spawning.

`Queue(maxsize=k)` caps count, though exact buffer semantics and `qsize()` vary across OSes—never use `qsize()` for exact synchronization decisions.

## 11. Message Brokers and Delivery Guarantees

A **message broker** sits between processes/hosts managing queues or event streams. Specific features depend on product, config, and failure modes.

Three core delivery labels:

| Guarantee | Practical Meaning | Design Consequence |
| --- | --- | --- |
| **At-most-once** | Does not retry after uncertain failures; may drop | Simpler consumers, unacceptable if loss is forbidden |
| **At-least-once** | Retries on failures/missed ACKs to prevent loss | Consumers must tolerate **duplicates** |
| **Exactly-once** | Bounded within a specific broker/protocol scope | Never automatically makes external emails or third-party calls exactly-once |

### 11.1. Why Do Retries Create Duplicates?

```text
Broker delivers job #9381
    ↓
Worker commits DB update
    ↓
Worker crashes before sending ACK
    ↓
Broker sees missing ACK → redelivers job #9381
```

If the worker blindly increments scores or sends notifications **without deduplication**, redelivery doubles the effect.

### 11.2. Request IDs and Idempotency

Bind each mutation to a unique `job_id`/`request_id`:

```text
job_id = "submission-9381"

If job_id already committed:
    return stored outcome, do not grade/write twice.
Otherwise:
    check permissions and payload
    compute grade
    commit grade + processed marker in one transaction
    send ACK
```

**Idempotency** means repeating an operation preserves final state cleanly without duplicate effects. Define **key scope, retention window, and mismatch handling** if the same ID arrives with a different payload.

### 11.3. Ordering May Hold Only Per Partition or Consumer

Even if a broker preserves order per partition/queue, parallel workers can **finish** out of order. If submissions emit `Created → Updated → Graded`, decide explicitly:

- Is strict ordering required?
- Are `version` or `sequence_number` fields present?
- Are stale messages ignored if received after newer ones?

Never assume a "FIFO queue" guarantees global end-to-end completion order across parallel workers.

## 12. Shared Memory: Accessing One Byte Region Directly

**Shared memory** maps one backing segment into multiple authorized processes so they read/write bytes directly without copying everything through sockets on every step.

Conceptual model:

```text
Process A                         Process B
Virtual space A                   Virtual space B
       │                                 │
       ▼                                 ▼
   Mapping A ────────┐      ┌──────── Mapping B
                     ▼      ▼
               ┌───────────────────┐
               │ Shared backing    │
               │ memory segment    │
               └───────────────────┘
```

**Virtual addresses do not need to match** between A and B. Sharing refers to the OS mapping the same physical segment—never pass raw pointers from A to B expecting B to dereference them directly.

### 12.1. Benefits

- Cuts serialization and copying of giant payloads across same-host processes.
- Lets multiple workers read shared structured datasets or matrices.
- Supports low-latency **ring buffers** and image frames.

### 12.2. Hidden Costs

- Explicit cross-process synchronization and consistency protocols.
- Explicit **binary layout**, alignment, versioning, and endianness.
- Segment creation, naming, and unlink lifecycle management.
- Permissions, untrusted-input safety, and crash recovery.
- Cache coherence, memory ordering, and multi-writer contention.

**Shared memory is NOT automatically lock-free, safe, or faster than message passing.**

## 13. Python `multiprocessing.shared_memory`

Python's standard library provides `multiprocessing.shared_memory` on supported platforms, opening named shared byte buffers across processes.

### 13.1. Two Processes Exchanging a Byte

```python
from multiprocessing import Process, shared_memory


def child_write(name: str) -> None:
    segment = shared_memory.SharedMemory(name=name)
    try:
        segment.buf[0] = 42
    finally:
        segment.close()


if __name__ == "__main__":
    segment = shared_memory.SharedMemory(create=True, size=1)
    try:
        segment.buf[0] = 0
        child = Process(target=child_write, args=(segment.name,))
        child.start()
        child.join()

        if child.exitcode != 0:
            raise RuntimeError("Child process failed to write")
        print(segment.buf[0])  # 42
    finally:
        segment.close()
        segment.unlink()
```

Run as a **script file** so `spawn` imports cleanly under `if __name__ == "__main__"`. `close()` unmaps this process's handle; `unlink()` destroys the shared memory name once no process needs new opens. **Designate one owner for `unlink()`** rather than calling it blindly from every process.

### 13.2. Why `join` Before Reading?

Here the parent reads **only after the child exited cleanly**, establishing an explicit ordering boundary for a single write.

If both processes **read and write while running concurrently**, they need synchronization primitives to prevent torn reads or race conditions.

### 13.3. Shared Bytes Are Not a Shared Python Dict

`segment.buf` exposes raw bytes, not a shared Python `dict`. Storing structured records requires an explicit protocol:

```text
offset 0..3:    payload length
offset 4..N:    serialized payload
version:        reader compatibility tag
lock/sequence:  guarantees record completeness
```

Lengths and payloads must synchronize strictly so readers never read a new length paired with stale payload bytes.

## 14. Synchronization: Sharing Access Rules, Not Just Data

Suppose two processes increment a shared counter:

```text
counter = 0

Process A reads 0
Process B reads 0
Process A writes 1
Process B writes 1

Result = 1, despite two increments.
```

That is a **lost update** race condition. `counter = counter + 1` spans load, add, and store—**never atomic by default** across processes.

### 14.1. Critical Sections

A **critical section** guards shared mutable state against concurrent interference:

```text
lock.acquire()
    read counter
    compute counter + 1
    write counter
lock.release()
```

A **mutex/lock** guarantees mutual exclusion per its contract—provided **every participant touching shared state honors the exact same locking protocol**.

### 14.2. `multiprocessing.Value` and `Lock` Example

```python
from multiprocessing import Lock, Process, Value


def increment_many(counter, lock, times: int) -> None:
    for _ in range(times):
        with lock:
            counter.value += 1


if __name__ == "__main__":
    counter = Value("i", 0)
    lock = Lock()
    workers = [
        Process(target=increment_many, args=(counter, lock, 1_000))
        for _ in range(4)
    ]

    for process in workers:
        process.start()
    for process in workers:
        process.join()
        if process.exitcode != 0:
            raise RuntimeError("A worker failed")

    print(counter.value)  # 4000
```

`Value` shares typed memory across `multiprocessing` processes while `Lock` guards the entire **read–modify–write** cycle. Never assume `+=` on a shared wrapper is atomic without holding a lock across all steps.

### 14.3. Why Doesn't Python's GIL Help Here?

In CPython builds with a **Global Interpreter Lock**, the GIL coordinates threads inside **one interpreter process**. It **is not a cross-process mutex**, never protects `shared_memory`, and never synchronizes databases.

## 15. How Do Mutexes, Semaphores, Condition Variables, and Events Differ?

| Primitive | Primary Role | Illustrative Problem |
| --- | --- | --- |
| **Mutex / Lock** | Exclusive entry into a critical section | Single writer mutating shared memory counter |
| **Counting semaphore** | Limits concurrent resource slots | At most 5 workers using a heavy processor |
| **Condition variable** | Waits for protected state predicates to change | Consumer waiting for non-empty queue |
| **Event** | Signals a state flag across participants | Workers waiting for a start flag |
| **Read–write lock** | Multiple readers vs. exclusive writer per API | Read-heavy shared lookup table |
| **Atomic operations** | Indivisible hardware ops with memory ordering | Simple counters or state flags |

Names and cross-process support vary across `threading`, `multiprocessing`, POSIX, and Windows. Never pass an in-process thread lock across processes expecting cross-process locking.

### 15.1. Condition Variables Always Pair with Predicates

Consumer pattern:

```text
acquire mutex
while queue is empty and not closed:
    condition.wait()  # Atomically releases and reacquires mutex.
if queue has item:
    pop item
if closed and empty:
    exit
release mutex
```

**Always re-check conditions in a `while` loop**, never assuming `notify` means data is still waiting when your thread wakes up (other consumers or spurious wakeups occur).

### 15.2. Semaphores Do Not Define Data Ownership

A 5-permit semaphore limits concurrency to 5 workers, yet all 5 mutating one shared variable concurrently still suffer data races without mutual exclusion.

### 15.3. Atomics Do Not Make Multi-Field Business Logic Transactional

An atomic integer write updates one word cleanly, yet "read balance → check limit → debit balance + write invoice" is never atomic simply because individual stores are atomic.

**Word-level memory atomicity** and **business invariant atomicity** operate at completely different layers.

## 16. Deadlock, Starvation, and Memory Ordering

Safe sharing must preserve **liveness** as well as final state correctness.

### 16.1. Lock-Order Deadlocks

With locks A and B:

```text
Worker 1: holds lock A → waits for lock B
Worker 2: holds lock B → waits for lock A
```

Both stall forever in **deadlock**. Prevent cycles via **strict global lock ordering** (always A before B), paired with timeouts and clean recovery.

### 16.2. Starvation Differs from Deadlock

**Starvation** occurs when one task waits indefinitely while competing tasks keep progressing. **Livelock** occurs when tasks keep reacting and mutating state yet complete zero useful progress.

### 16.3. Memory Ordering and Cache Coherence

Modern multicore CPUs reorder instructions and buffer writes across caches. **Sharing physical RAM** does not guarantee updates across multiple fields become visible in source order without synchronization protocols.

Low-level shared code must use **atomics, memory fences, or mutexes** per language/hardware memory models:

> Never use an unsynchronized plain flag to assert that earlier shared payload bytes are completely written and visible to another process.

### 16.4. Crashing While Holding a Mutex

If a process dies mid-critical section, surviving processes hang unless using **robust mutexes**, owner-death detection, or state recovery protocols. Timeouts alone leave shared structures half-mutated.

Whenever state must survive crashes, use **transactions or recovery logs**, not plain RAM mutexes.

## 17. Ring Buffers in Shared Memory

A classic same-host IPC pattern pairs **one continuous producer with one consumer** over a fixed array using circular read/write positions:

```text
Capacity K = 5 slots (illustrative)

           index 0    1    2    3    4
                ┌────┬────┬────┬────┬────┐
Buffer          │ A  │ B  │ C  │    │    │
                └────┴────┴────┴────┴────┘
                ↑                   ↑
             read_pos           write_pos

Wrapping past array end:
next = (position + 1) % K
```

### 17.1. Clear Invariants

Using monotonically increasing sequence numbers `write_seq` and `read_seq`:

$$
0 \leq \text{write\_seq}-\text{read\_seq} \leq K.
$$

- `write_seq - read_seq = 0`: buffer empty.
- `write_seq - read_seq = K`: buffer full.
- Index `sequence % K` identifies the slot for that sequence number.

Real systems handle integer wraparound carefully with unsigned widths and modular differences.

### 17.2. Publishing Order

Producer:

1. Verify free slot exists.
2. Write **full payload** into slot.
3. Publish updated `write_seq` using proper synchronization/release semantics.

Consumer:

1. Verify published item exists.
2. Read payload safely before slot reuse.
3. Publish updated `read_seq` so the producer can reclaim the slot.

Updating `write_seq` before finishing payload writes lets consumers read **half-written garbage**.

### 17.3. Locks vs. Lock-Free

Mutex + condition/semaphore ring buffers are far easier to verify correct. True lock-free queues require deep analysis of **memory ordering, atomics, single vs. multi-producer/consumer contention, false sharing, wraparound, and ABA/lifetimes**.

Never drop locks prematurely just because "shared memory is fast": debugging rare memory-ordering races dwarfs microbenchmark gains.

### 17.4. When Do Ring Buffers Fit?

High-rate fixed-shape telemetry/media frames with ultra-low latency on one host. For ordinary tasks needing retries or crash durability, standard message queues/brokers are much safer.

## 18. Memory-Mapped Files and Filesystem Sharing

**Memory mapping** maps file pages into virtual address space so processes can access shared file contents via memory loads/stores per OS contracts.

### 18.1. Shared vs. Private Mappings

On POSIX-like systems:

- **`MAP_SHARED`** propagates updates across shared mappings and backing files per OS rules.
- **`MAP_PRIVATE`** triggers copy-on-write on stores; **edits stay private to that mapping**, never visible to peers.

Windows APIs use different names and file-mapping handles; never assume identical flags everywhere.

### 18.2. Files Store Bytes; Mappings Only Expose Views

Memory mapping **never automatically solves**:

- Concurrent multi-writer record safety.
- File resizing/truncation while mapped.
- Multi-byte atomic updates.
- Power-loss durability.

**Cross-process visibility** and **durable storage persistence** remain separate contracts requiring explicit sync (`msync`/`fsync`) and coordination.

### 18.3. Regular Files as Shared Channels

Processes can share JSON states via atomic replacement:

```text
Producer writes full result to temp file
  → flush/fsync if durability needed
  → atomically replace target filename
Consumer opens target filename
  → reads and validates version/contents
```

Write-temp-then-replace avoids half-written reads on the same filesystem. Remember **atomic rename still does not equal power-loss durability** without proper file and directory syncing.

### 18.4. File Locks

**Advisory file locks** (`flock`, `fcntl`) coordinate cooperating processes, without stopping uncooperative code from bypassing locks on many OSes. Always understand per-process vs. per-OFD semantics and network FS caveats before relying on file locks.

## 19. Databases as Cross-Process State Channels

An HTTP server and grading workers often **never send raw memory bytes to each other**, instead coordinating transactionally through a **database** providing durability, constraints, and indexed queries alongside I/O cost.

### 19.1. Job Status Table Example

```sql
CREATE TABLE grading_job (
    job_id VARCHAR(100) PRIMARY KEY,
    learner_id BIGINT NOT NULL,
    submission_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    result_score INTEGER,
    version_no BIGINT NOT NULL DEFAULT 0
);
```

Illustrative schema only; production tables add foreign keys, status constraints, authorization rules, retention, and migrations.

### 19.2. Preventing Lost Updates with Versioning

Two workers read `version_no = 4` simultaneously. **Optimistic concurrency control** checks the version in `WHERE`:

```sql
UPDATE grading_job
SET status = 'GRADED',
    result_score = 85,
    version_no = version_no + 1
WHERE job_id = 'submission-9381'
  AND version_no = 4;
```

If **affected row count is `0`**, another worker updated it first; re-read, retry, or abort cleanly. Never assume an error-free `UPDATE` modified a row without checking affected count.

### 19.3. Multi-Table Updates Need Transaction Boundaries

When grading must commit (1) score, (2) job status, and (3) a completion event together, a **DB transaction** binds updates **inside that database** atomically—without automatically spanning external **message brokers** or email APIs.

### 19.4. Transactional Outbox

Bridging DB commits and brokers cleanly:

```mermaid
flowchart TD
    A["Grading worker"] --> B["DB transaction"]
    B --> C["Update score and status"]
    B --> D["Insert outbox row in same DB"]
    C --> E["Commit"]
    D --> E
    E --> F["Outbox publisher reads unpublished rows"]
    F --> G["Message broker"]
    G --> H["Idempotent consumer"]
```

Outbox eliminates **DB committed yet worker crashed before publishing to broker**. Still, if the publisher crashes right after sending before marking published, it republishes—so consumers remain **idempotent**.

### 19.5. Databases vs. Shared Memory Tradeoffs

| Concern | Shared Memory | Database |
| --- | --- | --- |
| Same-host byte speed | Ideal for ultra-fast shared byte buffers | Suited for structured queryable state |
| Crash survival | Not durable by default | Durable commits and WAL logs per config |
| Concurrent writes | App manages mutexes/atomics/protocols | Transactions, locks, isolation levels |
| Ad-hoc queries | Must build custom indexes | SQL, indexes, tooling |
| Access control | OS segment permissions + protocol | DB + application auth |
| Overhead | Memory layout & sync engineering | I/O, sockets, transaction overhead |

Whenever data needs **persistence and queries across hosts**, use a database rather than inventing custom shared-memory protocols.

## 20. Protocol Design: Schemas, Encoding, Framing, and Validation

OS IPC only delivers bytes per channel rules. **Communicating processes still must agree on meaning.**

### 20.1. Simple Message Envelope

```json
{
  "version": 1,
  "message_id": "evt-9381",
  "type": "LessonCompleted",
  "course_id": 7,
  "lesson_id": 71,
  "learner_id": 101
}
```

Field roles:

- `version`: schema contract version.
- `message_id`: tracing and deduplication key.
- `type`: allowed message discriminator.
- Business IDs: identify domain entities.

Keep **passwords, tokens, and unnecessary PII** out of events.

### 20.2. Binary Encoding and Endianness

Binary protocols must specify explicitly:

- Signedness and bit width.
- **Byte order:** big-endian (network order) vs. little-endian.
- Struct alignment/padding rules.
- Disallowed or out-of-range values.

**Never dump raw C `struct` memory straight onto sockets** assuming remote architectures share ABI padding and endianness.

### 20.3. JSON Framing Example Over TCP Streams

```python
import json
import socket
import struct

MAX_PAYLOAD = 1_000_000


def receive_exact(sock: socket.socket, size: int) -> bytes:
    parts: list[bytes] = []
    while size > 0:
        part = sock.recv(size)
        if not part:
            raise EOFError("Peer closed mid-message")
        parts.append(part)
        size -= len(part)
    return b"".join(parts)


def send_json(sock: socket.socket, payload: dict) -> None:
    encoded = json.dumps(
        payload, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    if len(encoded) > MAX_PAYLOAD:
        raise ValueError("Message too large")
    sock.sendall(struct.pack("!I", len(encoded)) + encoded)


def read_json(sock: socket.socket) -> dict:
    (size,) = struct.unpack("!I", receive_exact(sock, 4))
    if size > MAX_PAYLOAD:
        raise ValueError("Message length exceeds limit")
    data = json.loads(receive_exact(sock, size).decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Payload must be a JSON object")
    return data
```

`"!I"` encodes unsigned 32-bit big-endian network byte order. This covers framing and byte caps—production adds auth, TLS, schema checks, and timeouts.

### 20.4. Testing Framing with `socketpair`

```python
import socket

left, right = socket.socketpair()
try:
    send_json(left, {"version": 1, "type": "Ping"})
    print(read_json(right))
    # {'version': 1, 'type': 'Ping'}
finally:
    left.close()
    right.close()
```

This tests **encoding and framing** in-process; cross-process setups wire handles/sockets separately and avoid filling send buffers synchronously in one thread on tiny tests.

### 20.5. JSON Is Not Automatically Fully Safe

JSON avoids arbitrary code execution like `pickle`, yet malformed domain values still pass syntax checks:

```text
{"version": 1, "type": "LessonCompleted",
 "learner_id": -999999, "lesson_id": "not-an-id"}
```

Validate exact types, numeric ranges, required fields, string lengths, **nesting depth**, and **caller authorization**.

### 20.6. Protocol Evolution

When adding fields:

1. Decide **required vs. optional**.
2. Provide safe defaults or bump schema version.
3. Ensure old consumers handle new messages gracefully during rollouts.
4. Never silently change **the meaning of existing fields**.
5. Roll out consumers and producers in compatible order.

Using JSON does not guarantee sender and receiver expect the exact same schema version.

## 21. Request–Response, Correlation IDs, and Deadlines

Common pattern:

```mermaid
sequenceDiagram
    participant API as API process
    participant Worker as Grading worker
    API->>Worker: GradeRequest(request_id=9381, submission=...)
    Note over Worker: Validate, compute, persist
    Worker-->>API: GradeResponse(request_id=9381, status=...)
```

**Correlation IDs** match responses back to requests when **multiple concurrent calls share one channel**.

### 21.1. Timeout Does Not Mean Server Aborted

If the API hits a 2-second deadline, the worker may **keep grading and commit afterward**. Retrying requires checking:

- Did the request reach the worker?
- If committed while response dropped, how does retry deduplicate?
- Can the client query status by `request_id`?

Never equate "no response received" with "definitely never executed."

### 21.2. Cancellation Is a Protocol

Sending `Cancel(request_id)` asks the worker to stop cleanly at safe checkpoints, release locks, and return final status. If the work **already committed**, cancellation cannot undo history—use explicit **compensating actions** if business rules demand rollback.

### 21.3. Structured Error Codes

Distinguish failures explicitly instead of vague strings:

- `INVALID_REQUEST`: schema/validation error.
- `UNAUTHORIZED` / `FORBIDDEN`: auth failure.
- `NOT_FOUND`: missing entity.
- `BUSY`: overload shedding.
- `TEMPORARY_FAILURE`: retryable per policy.
- `PERMANENT_FAILURE`: do not blindly retry.

Explicit contracts prevent infinite retry loops on malformed requests.

## 22. Publish–Subscribe, Fan-Out, and Consumer Groups

**Work queues** and **publish–subscribe (pub/sub)** serve distinct purposes.

### 22.1. One Job to One Worker

```text
GradeJob #9381
      │
      ▼
 Work queue
      │
  ┌───┴────┐
  ▼        ▼
Worker A  Worker B

Only one competing worker processes the job per queue contract.
```

Under at-least-once delivery, crashes still trigger redelivery—so competing consumers still need idempotency.

### 22.2. One Event to Multiple Consumers

```text
LessonCompleted #9381
       │
       ▼
   Event broker
    ┌──┼────────┐
    ▼  ▼        ▼
 Stats Email   Audit
```

Three independent subsystems receive copies per subscription rules rather than mutating shared globals.

### 22.3. Separating Critical vs. Non-Critical Side Effects

Saving a **grade** must stay durable and transactional; sending an **email notification** can proceed asynchronously downstream so email outages never break grade commits.

### 22.4. Event Logs Differ from Destructive Queues

An **append-only event log** retains ordered events for offset replay across consumers, whereas traditional task queues delete items on ACK. Exact **replay, retention, and offset** features depend on broker choice and configuration.

## 23. Handling Failures: Crashes, Disconnects, Duplicates, and Poison Messages

Every IPC design must handle failure paths explicitly:

| Failure Scenario | What Happens | Mitigation |
| --- | --- | --- |
| Producer dies before sending | No message emitted | Persist intent first (e.g., DB outbox) |
| Producer dies mid-stream | Truncated frame | Length checks, EOF detection, timeouts |
| Consumer dies mid-job | Unfinished or lost per queue rules | Leases, ACKs, bounded retries |
| Consumer dies post-DB commit, pre-ACK | Redelivered duplicate job | Idempotency / unique keys |
| Malformed message | Parser fails repeatedly | Reject/dead-letter cleanly, never infinite-retry |
| Hung worker | Backlog grows, deadlines miss | Health checks, timeouts, controlled restarts |
| Shared-memory writer dies mid-write | Torn record | Commit flags, versioning, recovery |
| Two writers mutate same record | Race / lost update | Locks, atomics, or transactions |

### 23.1. Poison Messages

A bad payload crashing consumers on every retry clogs queues endlessly. Defend with:

- Max retry counts.
- Separating permanent parse errors from transient faults.
- **Dead-letter queues (DLQ)** for quarantine and inspection.
- Alerting and manual/controlled replay workflows.

### 23.2. Heartbeats and Leases

Heartbeats report liveness while **leases** grant temporary ownership of a job until expiry.

Note: **healthy heartbeats do not prove transactions committed**, and lease expiration does not guarantee a slow hung worker won't wake up and write stale data later—use **fencing tokens/versions** to block expired leaseholders.

### 23.3. Clean Shutdown Sequences

1. Stop accepting new work.
2. Drain in-flight work up to deadline (or cancel cleanly).
3. Flush/commit durable state.
4. Close connections, sockets, mappings, and handles.
5. Release unclaimed jobs per queue contract.

Hard `SIGKILL` skips all application cleanup steps.

## 24. Backpressure: When Receivers Lag Behind Senders

If producers enqueue 120 jobs/sec while consumers handle 90 jobs/sec, backlog grows at:

$$
120 - 90 = 30\ \text{jobs/second}.
$$

Over 10 minutes at steady rates:

$$
30\times600 = 18\,000\ \text{pending jobs}.
$$

At ~2 KiB per payload (excluding metadata):

$$
18\,000\times2\ \text{KiB}
=36\,000\ \text{KiB}
\approx35.16\ \text{MiB}.
$$

Real queues also consume index, buffer, and allocator overhead.

### 24.1. Arrival Rate vs. Service Capacity

Let `λ` be average arrival rate, `μ` per-worker service rate, and `c` worker count. Long-run stability requires `λ < cμ` in simple models—necessary yet insufficient alone once burstiness, DB contention, and downstream caps interact.

### 24.2. Little's Law

In steady state:

$$
L=\lambda W,
$$

linking average items in system `L`, throughput `λ`, and residency time `W`. Never apply Little's Law blindly when queues are growing unboundedly out of equilibrium.

### 24.3. Practical Defenses

- **Bounded queues** capping buffered work.
- **Admission control** rejecting/shedding excess load early.
- **Per-tenant rate limiting**.
- **Batching** homogeneous small tasks.
- **Targeted worker scaling** only if DB/CPU/RAM allow.
- **Priority separation** protecting critical traffic.
- **Claim-check pattern:** store huge files externally and pass compact IDs in queues.

**Backpressure** is healthy flow regulation—never mask it with infinite queues.

## 25. IPC Performance: Copies, Syscalls, Context Switches, and Sync

IPC latency decomposes conceptually into:

```text
Serialization / encoding
  + buffer copy or mapping setup
  + kernel/syscall + context switch (if any)
  + queue/socket/lock wait
  + read/copy + deserialization
  + business processing
  + DB / disk / network I/O
```

Stages often overlap asynchronously rather than summing linearly.

### 25.1. Small Messages vs. Large Blobs

| Workload | Common Suitable Choice |
| --- | --- |
| Tiny control commands on same host | Pipe or Unix-domain socket |
| Cross-host request/response | TCP/TLS, HTTP/gRPC |
| Many independent background tasks | Bounded queue/broker |
| Huge images/tensors on same host | Shared memory/`mmap` + metadata control channel |
| Durable queryable shared state | Database |
| Multi-consumer event broadcasts | Pub/sub or event log |

These are starting heuristics, not absolute rankings. Setting up shared memory for 1 KiB commands often costs more than a socket; passing 100 MiB tensors repeatedly favors shared memory once measured.

### 25.2. Cache Contention in Shared Memory

Multiple cores hammering variables sharing a **cache line** incur **cache-line contention** and **false sharing**. Per-worker sharded counters aggregated later scale far better than one hot global counter when business semantics permit.

### 25.3. Meaningful Benchmarks

When comparing pipes, sockets, and shared memory, specify:

- Payload size and message count.
- Producer/consumer concurrency.
- Serialization, compression, and encryption overhead.
- Whether disk durability or app ACKs are included.
- OS, CPU, runtime, and library versions.
- Throughput, mean, p95/p99 latencies, CPU, RAM, and context switches.
- Behavior under backlogs and injected faults.

**Never pit raw in-memory ring-buffer bytes against a replicated, disk-synced broker** and claim the first is "universally faster"—their durability contracts are completely different.

## 26. IPC Security

IPC is a **trust boundary**. Sharing a host or private LAN never makes peers mutually trusted.

### 26.1. Minimum Security Checklist

1. Who can create channels, connect, read, write, and delete?
2. How are peers **authenticated**?
3. What actions is an authenticated peer **authorized** to perform?
4. Are payloads protected from tampering and replay?
5. Are connections, bytes, job counts, and rates capped?
6. Are secrets and PII scoped to minimum exposure?

### 26.2. Unix Sockets and Shared Memory Permissions

Unix-domain socket paths respect filesystem permissions, and OS APIs expose **peer UID/GID/PID credentials**. Shared memory names also carry OS permissions—never use predictable names or world-writable permissions for grades or tokens. Windows secures kernel objects with **access tokens and security descriptors**, rather than POSIX `chmod` bits.

### 26.3. Network IPC

Plain TCP provides zero encryption or identity verification. Across untrusted networks, enforce **TLS**, certificate/key management, and service-level authorization. Transport encryption **never replaces payload validation**.

### 26.4. Untrusted Deserialization

**Strictly avoid `pickle.loads` or pickle-backed IPC from untrusted peers.** Choose schema-enforced JSON or safe binary formats paired with size, depth, type, and authorization checks.

### 26.5. Resource Quotas Are Security Controls

Even authorized peers can trigger denial of service by flooding millions of jobs or stalling sockets. Size caps, timeouts, tenant quotas, and backpressure enforce **resource safety**.

## 27. Application Scenario: Grading Submissions and Updating Progress

Requirements:

- HTTP API accepts submissions.
- Grading burns CPU, so cannot block API handlers.
- Results survive server restarts.
- Learners view only their own progress.
- Client timeouts can trigger duplicate submissions.

### 27.1. Minimal Single-Host Architecture

```mermaid
flowchart LR
    A["API process"] --> B["DB: submission + status"]
    A --> Q["Local bounded queue"]
    Q --> W["Worker process"]
    W --> B
    W --> N["Notification trigger if needed"]
```

A local queue offloads CPU work while the DB stores **durable state**. Because crashing between DB insert and queue enqueue strands a job, pair with a `PENDING` DB scanner or transactional outbox.

### 27.2. Multi-Host, Multi-Worker Architecture

```mermaid
flowchart LR
    A["API cluster"] --> DB["DB: source of truth & idempotency"]
    A --> O["Outbox"]
    O --> P["Publisher"]
    P --> Q["Broker: job queue"]
    Q --> W1["Worker A"]
    Q --> W2["Worker B"]
    W1 --> DB
    W2 --> DB
    DB --> R["Status lookup API"]
```

The broker distributes work, the DB holds **authoritative state** and idempotency keys, and APIs enforce authorization. Shared memory across hosts is obviously inapplicable here.

### 27.3. Meaningful State Machine

```text
PENDING → RUNNING → GRADED
              │
              └── FAILED_RETRYABLE → PENDING (per policy)

Exact names vary by system.
```

Workers verify **`submission_id`, `job_id`, and state versions**, distinguishing explicit user re-grades from network redeliveries.

### 27.4. Handling Large Blobs Cleanly

For large video/code bundles, store blobs in authorized object storage and pass **compact IDs/URIs plus checksum, size, access scope, and version** in the job queue—separating **control plane** messages from **data plane** bytes while managing object lifetimes and signed access cleanly.

## 28. Python Practice: Task Queue with Two Workers

This simulation shows **job dispatch, result collection, and clean worker shutdown** across two worker processes (omitting DB persistence and crash recovery).

```python
from multiprocessing import Process, Queue
from queue import Empty


def grade_worker(jobs: Queue, results: Queue) -> None:
    while True:
        job = jobs.get()
        if job is None:
            return

        job_id, correct, total = job
        if not 0 <= correct <= total or total == 0:
            results.put((job_id, "ERROR", None))
        else:
            results.put((job_id, "OK", correct / total))


if __name__ == "__main__":
    jobs = Queue(maxsize=4)
    results = Queue()
    workers = [
        Process(target=grade_worker, args=(jobs, results))
        for _ in range(2)
    ]

    for worker in workers:
        worker.start()

    tasks = [
        ("sub-71", 3, 4),
        ("sub-72", 5, 5),
        ("sub-73", 0, 0),
        ("sub-74", 2, 3),
    ]

    try:
        for task in tasks:
            jobs.put(task, timeout=5)

        # Two sentinels: each worker receives one stop signal
        # after all jobs are enqueued in producer order.
        for _ in workers:
            jobs.put(None, timeout=5)

        received = {}
        for _ in tasks:
            job_id, status, rate = results.get(timeout=10)
            received[job_id] = (status, rate)

        for worker in workers:
            worker.join(timeout=10)
            if worker.is_alive() or worker.exitcode != 0:
                raise RuntimeError("Worker failed to finish normally")

        for job_id in sorted(received):
            print(job_id, received[job_id])
    finally:
        # Illustrative: real apps need full shutdown/cancel logic on timeout/error.
        jobs.close()
        results.close()
```

Expected logical output (regardless of which worker grabs which task first):

```text
sub-71 ('OK', 0.75)
sub-72 ('OK', 1.0)
sub-73 ('ERROR', None)
sub-74 ('OK', 0.6666666666666666)
```

### 28.1. What This Example Demonstrates

- **Two worker processes** pulling from one work queue.
- **One result queue** returning answers to the parent.
- **Explicit `job_id`** keys making results order-independent.
- **Bounded input queue** and explicit timeouts.
- **Per-worker stop sentinels**.
- Exit code verification before trusting outputs.

### 28.2. What It Omits

This is **not production-hardened fault-tolerant code**:

- If a worker crashes mid-job, the parent times out waiting on `results.get()`.
- Errors during `put`/`get` need worker termination/reaping and pipe drainage.
- `multiprocessing.Queue` uses `pickle`, suited only for same-trust-domain processes.
- Lacks durable storage, ACKs, retries, auth, and deduplication.
- `maxsize` caps count, not byte payload sizes.

Production services define explicitly **when a job is accepted, processed, redelivered, or rejected**.

## 29. Common Pitfalls and Fixes

| Weak Design / Misconception | Why It Breaks | Better Approach |
| --- | --- | --- |
| "Two processes have `counter` so they share its value" | Virtual address spaces are isolated | Use explicit IPC or shared memory |
| "`fork` lets parent/child mutate objects jointly" | COW separates modified pages | Use configured shared regions |
| "Each `send` matches one `recv`" | Byte streams ignore send chunks | Framing and `recv_exact` |
| "`sendall` success proves peer DB committed" | Only local transport acceptance | Protocol response + idempotency |
| "In-memory queues never lose items" | Crashes/restarts wipe RAM | Durable store or persistent broker |
| "Named FIFOs store message history" | Kernel buffers vanish when closed | Use files, DBs, or retained logs |
| "Shared memory needs no locks because it's RAM" | Races, lost updates, reordering | Mutexes/atomics and publish protocols |
| "GIL replaces cross-process locks" | GIL governs threads in one process | Use inter-process synchronization |
| "`qsize()` accurately gates producers" | Non-atomic and unportable | Bounded queues + put timeouts |
| "Every consumer on a work queue gets every job" | Competing consumers split work | Use pub/sub for fan-out |
| "At-least-once brokers never duplicate" | Retries cause redelivery | Idempotency / unique keys |
| "In-order delivery means in-order completion" | Parallel workers finish out of order | Versions/sequence numbers |
| "Mutexes auto-repair crashed shared memory" | Crashes leave torn mutations | Recovery logs or transactions |
| "DBs are slow so put everything in shared memory" | Loses durability, queries, ACID | Match tool to correctness & cost |
| "JSON inputs are inherently trusted" | Wrong types, giant trees, unauthorized IDs | Schema, size/depth caps, authorization |
| "Pickle is a safe general network format" | Deserialization executes arbitrary code | Reject untrusted pickle payloads |
| "TCP encrypts and authenticates peers" | Plain TCP lacks both | TLS + service auth/authz |
| "Infinite queues solve overload" | Unbounded RAM exhaustion | Backpressure / admission control |
| "Fastest raw microbenchmark picks the architecture" | Contracts and durability differ | Compare systems under equal requirements |

## 30. Observing and Diagnosing IPC

### 30.1. What to Monitor

In worker/queue architectures, track:

- **Queue depth** and **oldest queued message age**.
- Arrival, completion, failure, and retry rates.
- **Queue wait latency** and **active processing time**.
- Live worker counts and in-flight jobs.
- Socket/connection counts, connect/read/write errors, timeouts.
- CPU, RAM, FDs, context switches, and throughput.
- Deduplication hits, rejections, and DLQ counts.

### 30.2. Correlated Structured Logs

Illustrative log schema:

```json
{
  "timestamp": "2026-01-01T00:00:00Z",
  "service": "grading-worker",
  "job_id": "submission-9381",
  "event": "job_completed",
  "duration_ms": 41
}
```

Correlation IDs stitch logs across APIs, queues, and workers cleanly without dumping sensitive secrets or PII.

### 30.3. OS Inspection Tools

Illustrative Linux commands:

```bash
# Illustrative commands (not run in this lesson).
ps -ef                  # Running processes.
ss -x                   # Unix-domain sockets.
ss -t                   # TCP sockets.
ipcs                   # System V IPC objects.
```

Tools like `lsof`, tracers, and profilers help inspect FDs, sockets, and mappings where installed. **Note:** POSIX shared memory and runtime-managed queues often do not show in System V `ipcs`.

### 30.4. Failure Symptom Guide

| Symptom | First Hypothesis |
| --- | --- |
| Parent hangs awaiting EOF | Unclosed duplicate pipe write end |
| Truncated JSON on stream | Missing `recv_exact` / framing |
| Under-counted shared counter | Unsynchronized race / lost update |
| Queue depth grows forever | Arrival > service capacity or hung workers |
| High CPU, low throughput | Infinite retry loops, lock contention, tight spins |
| Assignment graded twice | Redelivery lacking idempotency |
| Shared memory leaks post-exit | Missing owner `unlink` lifecycle |
| Timeouts despite live server | Backpressure, lock waits, I/O stalls, tiny deadlines |

## 31. Testing Correctness Beyond the Happy Path

An IPC protocol passing **1 producer, 1 consumer, 1 tiny message** frequently collapses under concurrency or crashes.

### 31.1. Essential Test Categories

1. **Schema:** valid payloads, missing fields, wrong types, unknown versions.
2. **Framing:** split headers, split payloads, oversized lengths.
3. **Ordering:** pipelined consecutive messages and interleaved concurrent requests.
4. **Concurrency:** competing producers and multiple competing consumers.
5. **Races:** thousands of tight concurrent shared read–write iterations.
6. **Crashes:** worker killed pre/post DB commit and pre/post ACK.
7. **Retries:** duplicate `message_id` delivery verifying idempotency.
8. **Overload:** full queues, timeouts, rejection responses.
9. **Shutdown:** socket closes, sentinels, worker joins, handle/memory cleanup.
10. **Security:** unauthorized peers, giant payloads, hostile inputs.

### 31.2. Grading System Invariants

- Each `submission_id` retains exactly one **active official grade** per policy.
- Unauthorized learners never see peers' grades.
- `0 ≤ correct_answers ≤ total_questions` for valid attempts.
- Any committed `GRADED` job remains queryable afterward.
- Redelivering `job_id` never adds bonus points or extra attempts.

Enforce invariants at **authoritative boundaries**: input validation, DB constraints/transactions, memory sync, and integration tests.

### 31.3. Repeat Concurrency Tests

Races depend on timing and load; passing once **proves nothing**. Stress-test with varied timing, race detectors, correlated traces, and state-model checks.

### 31.4. Durability Cannot Be Tested via Clean Exits Alone

Crash guarantees demand fault-injection tests killing processes abruptly, breaking networks, and failing mid-commit/ACK.

## 32. Self-Practice Exercises with Answers

### Exercise 1 — Process or Thread?

Two threads in one process append to a `list`. Separately, two processes import a module defining `items = []`. Which shares the same `list` in memory?

**Answer:** Two sibling threads share objects inside the process address space; two independent processes hold separate address spaces and **do not** automatically share `items`.

### Exercise 2 — `fork` and Copy-on-Write

Parent sets `x=10`, calls `fork`, and child sets `x=50`. Does the parent see `x=50`?

**Answer:** No. Ordinary memory diverges via COW on write; `fork` does not provide shared mutable variables.

### Exercise 3 — Stream Boundaries

Sender sends `b"abc"` then `b"def"` over TCP. Is the first `recv(3)` guaranteed to return `b"abc"` cleanly?

**Answer:** No. `recv` can return fewer bytes or coalesce unpredictably; use `recv_exact` and explicit framing.

### Exercise 4 — Is a FIFO Durable?

A process writes one line to a POSIX FIFO and closes; tomorrow another process opens it hoping to read yesterday's line. Why does this fail?

**Answer:** FIFOs are ephemeral kernel byte pipes, not persistent files/logs. Use files, databases, or durable brokers.

### Exercise 5 — Both Endpoints Waiting

Parent and child both call `conn.recv()` on a `Pipe` without anyone sending. What happens?

**Answer:** Both block indefinitely in deadlock. Define strict send/receive turns and timeouts.

### Exercise 6 — Sentinels

Three workers pull from one queue while the parent puts a single `None` sentinel. Will all three exit cleanly?

**Answer:** No. One sentinel stops at most one worker under single-pull rules; send three sentinels or use an explicit broadcast shutdown event.

### Exercise 7 — Lost Update

Two processes read `counter=7`, both compute `8`, and both write `8`. What goes wrong and how do you fix it?

**Answer:** Lost update (final value `8` instead of `9`). Guard the full read–modify–write cycle with an inter-process lock or hardware atomic increment.

### Exercise 8 — Mutex vs. Semaphore

A 4-permit semaphore limits concurrency. Does it automatically protect a shared `sum_result` variable from races among those 4 workers?

**Answer:** No. All 4 permitted workers still race if updating `sum_result` without mutual exclusion or per-worker partitioning.

### Exercise 9 — Sharing Bytes vs. Sharing Objects

Two processes open `SharedMemory`. Can Process A write a Python object's memory pointer into shared memory for B to dereference?

**Answer:** Never. Virtual addresses and object lifetimes are process-local. Serialize bytes under an explicit binary layout and sync protocol.

### Exercise 10 — Post-Crash Duplicates

A worker commits to DB yet crashes before acking the broker, causing redelivery. Why is idempotency mandatory?

**Answer:** Redelivery would re-apply the update. Unique constraints/transactions keyed by `job_id` skip duplicate mutations safely.

### Exercise 11 — Queue vs. Pub/Sub

`LessonCompleted` must reach both Analytics and Notifications. Does a single competing-consumer work queue deliver every event to both?

**Answer:** No. Use **pub/sub fan-out** or separate queues per subscriber.

### Exercise 12 — Backpressure

Producer submits 50 jobs/sec; consumers process 40 jobs/sec. Ignoring other factors, how large does the backlog grow after 5 minutes?

**Answer:** `(50 - 40) × 300 = 3,000` jobs. Bounded queues and overload shedding prevent unbounded growth.

### Exercise 13 — `mmap` Durability

Two processes immediately observe a shared `mmap` write. Does that prove the bytes survive a power failure?

**Answer:** No. Cross-process RAM visibility differs from flushed durable storage; `msync`/`fsync` contracts still apply.

### Exercise 14 — Dangerous Message Lengths

A receiver reads a 4-byte length claiming 3 GiB and immediately allocates a 3 GiB buffer. What breaks and what is the fix?

**Answer:** Instant memory exhaustion / DoS. Enforce a strict **upper payload limit** before allocating buffers.

### Exercise 15 — TCP and Authentication

Two hosts open a TCP socket. Can you conclude the peer is authorized and traffic is encrypted?

**Answer:** No. Enforce peer authentication, TLS encryption, and application-level authorization.

### Exercise 16 — `multiprocessing.Value`

Why is `counter.value += 1` across two processes unsafe even though `counter` uses shared `Value`?

**Answer:** `+=` splits into separate read, add, and write steps; lock **the entire cycle** explicitly.

### Exercise 17 — DB as Source of Truth

API writes `PENDING` to DB and crashes before pushing to an in-memory local queue. Is the job lost forever, and how do you recover?

**Answer:** Without recovery, yes. Recover via periodic DB scans for stale `PENDING` rows or a **transactional outbox**.

### Exercise 18 — Two-Layer ACKs

TCP `sendall` succeeds, yet the client never sees `GradeResponse`. Can the client assume the grade wasn't saved?

**Answer:** No. The server may have committed before the reply dropped. Query by `request_id` and retry idempotently.

### Exercise 19 — Choosing Mechanisms

Pick initial approaches for:
1. Two same-host programs exchanging short bidirectional commands.
2. Three independent consumers all needing every event.
3. Two same-host image processors passing huge frames without repeated copies.

**Hints:** (1) Unix-domain socket or pipe protocol; (2) pub/sub or fan-out queues; (3) shared memory/`mmap` + control channel with sync (once benchmarks justify complexity).

### Exercise 20 — Deadlock Analysis

Worker A locks `L1` then awaits `L2`; Worker B locks `L2` then awaits `L1`. State one clean fix.

**Answer:** Enforce a global lock order (`L1` always before `L2`), simplify locking, and add timeouts/recovery.

### Exercise 21 — Trust Boundary Violation

A worker parses `pickle.loads` from an external network socket. Is invalid field typing the only risk?

**Answer:** No. Untrusted `pickle` payloads permit arbitrary remote code execution. Switch to safe schema-validated JSON/binary formats with authorization.

### Exercise 22 — Designing the Full Pipeline

A learning platform receives 500 submissions/sec, runs parallel grading workers, stores grades in DB, and prevents double-grading on retries. Outline core components.

**Hints:** Authenticated API assigning unique `submission/job_id`; authoritative DB enforcing unique constraints/idempotency; bounded broker/queue with backpressure; transactional idempotent workers; outbox for downstream alerts; monitoring queue lag/timeouts and crash-recovery tests. Never try spanning shared memory across hosts for tiny metadata.

## 33. IPC Design Checklist

1. **Placement:** same host, different hosts, or different trust zones?
2. **Shape:** small messages, byte streams, structured records, or giant blobs?
3. **Framing:** explicit framing, max sizes, and EOF rules defined?
4. **Contract:** message types, versions, field schemas, and error codes clear?
5. **Permissions:** who creates, connects, reads, writes, and deletes channels?
6. **Auth:** how are peers authenticated and each operation authorized?
7. **Payload safety:** encrypted across networks, no unsafe deserializers (`pickle`), bounded complexity?
8. **Lifetimes:** who owns closing sockets/queues/mappings and unlinking shared memory?
9. **Ordering:** global vs. per-partition/job ordering guarantees?
10. **Synchronization:** do all shared-state readers/writers follow the exact same lock/atomic rules?
11. **Wait conditions:** `while` loop predicate checks, timeouts, and clean wakeups?
12. **Deadlocks:** global lock ordering, cancellation, and recovery?
13. **Crashes:** behavior when peers die mid-send, mid-write, or pre-ACK?
14. **Retries:** stable `request_id`, idempotency, and domain deduplication?
15. **Durability:** must data survive restarts, and which store guarantees it?
16. **Backpressure:** bounded queues/buffers and overload shedding?
17. **Performance:** copies, serialization, lock contention, I/O, and sync measured fairly?
18. **Observability:** correlated logs, queue depths/ages, error counts, latencies?
19. **Testing:** partial reads, duplicates, crashes, starvation, empty inputs, heavy load, shutdown?
20. **Upgrades:** rolling version compatibility across producers/consumers?
21. **Reproducibility:** OS/runtime IPC configs documented across dev/test/prod?
22. **Source of truth:** who owns authoritative progress/grades vs. cached copies?

## 34. Summary

**IPC** lets processes with isolated address spaces **exchange data** or **access shared state** safely. Pipes, FIFOs, and sockets shuttle streams/messages by protocol; queues and brokers coordinate tasks and events; shared memory and `mmap` expose shared byte buffers; files and databases store durable state with locks or transactions.

No single primitive solves everything. **Streams need framing**, **shared memory needs synchronization**, **queues need backpressure**, **retries need idempotency**, **databases need transactions**, and **cross-trust IPC needs auth and resource bounds**. As processes and hosts multiply, clarity around **data ownership, completion milestones, and crash recovery** matters most.

**Takeaway:** Start from your **business contract and failure model**, then choose IPC. Pipes or sockets fit lightweight same-host commands; queues/brokers fit distributed workers and retries; shared memory fits ultra-fast same-host large blobs **when properly synchronized**; transactional databases fit durable, queryable truth. **Correctness, resource bounds, security, and recoverability** matter just as much as raw bytes per second.
