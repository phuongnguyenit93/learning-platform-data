# Shared Memory and Message Passing: Two Communication Models

A real-world application rarely has only a single thread of execution doing everything. A browser may use multiple processes to separate web pages from the user interface; an image processing system may hand images off to another process; a web server may dispatch requests to worker processes. Processes must exchange data and coordinate work, yet the operating system usually gives each process **its own virtual address space**. Therefore, a variable in process A cannot implicitly be used to directly read the value of a variable with the same name in process B.

**Interprocess communication** (**IPC**) is the set of mechanisms that enable processes to exchange information and coordinate actions. The two foundational models are:

1. **Shared memory:** processes are granted permission to access a commonly mapped data region; they organize reading, writing, and synchronization themselves.
2. **Message passing:** each process keeps its own private state and exchanges information via send and receive operations over a communication channel.

These two models are not strictly mutually exclusive. Many systems use messages to control work and shared memory to transfer large blocks of data. Understanding the nature of both models helps with further study of operating systems, process/thread synchronization, memory, networking, containers, and distributed systems, while also explaining phenomena such as data bottlenecks, race conditions, latency, and failures when a process terminates abruptly.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between processes and threads and explain why processes need IPC.
- Explain how two processes map the same memory region, as well as the roles of mutexes, semaphores, and signaling mechanisms.
- Explain the flow of sending/receiving messages through pipes, sockets, and queues.
- Compare data transfer overhead, synchronization complexity, applicability, and failure scenarios of the two models.
- Run Python examples for `multiprocessing.shared_memory` and `multiprocessing.Queue`, and explain the results.
- Recommend an appropriate communication approach for a specific problem and identify risks regarding consistency, backpressure, and reliability.

## 1. Why Is an Interprocess Communication Mechanism Needed?

### 1.1. Private Address Spaces and Protection Boundaries

A **process** is an execution entity managed by the operating system, associated with resources such as an address space, open files, and execution threads. In an operating system with memory protection, each process typically sees its own virtual address space; the operating system and hardware manage the mapping to physical memory.

Suppose two independent processes contain the code:

```c
int counter = 0;
```

Process A incrementing `counter` to 5 does not cause process B's `counter` variable to automatically change to 5. Even if the two variables happen to have the **same virtual address**, their memory mappings may point to different physical locations. Preventing arbitrary access helps keep one program from corrupting another program's data.

A **thread** differs from a process: threads within the same process typically share an address space and many resources, so they can jointly reference data in the process's memory region. Conversely, two processes that want to share data must use an appropriate operating system mechanism or an intermediary service.

> **Key takeaway:** "Two processes running on the same machine" does not mean "two processes automatically share all variables."

### 1.2. Example Problem: Image Processing Pipeline

Imagine a system consisting of:

- **Producer:** receives images from a camera or reads image files.
- **Consumer:** processes images and returns results.
- **Coordinator:** requests start/stop and monitors progress.

The producer needs to transfer images to the consumer. It can **place pixels into a shared memory region** and then send a signal saying "the image is ready," or **package the image into a message** and send it over an IPC channel. Both approaches accomplish the task, but they differ in where data is stored, who controls access rights, and how the system handles cases where the producer outpaces the consumer.

## 2. Overview of the Two Models

```text
MODEL 1 — SHARED MEMORY               MODEL 2 — MESSAGE PASSING

┌─────────────┐ ┌─────────────┐      ┌─────────────┐   send    ┌─────────────┐
│  Process A  │ │  Process B  │      │  Process A  │ ────────> │  Process B  │
│  read/write │ │  read/write │      │ A's memory  │           │ B's memory  │
└──────┬──────┘ └──────┬──────┘      └─────────────┘ <──────── └─────────────┘
       │               │                              receive/reply
       └───────┬───────┘
               ▼
        ┌─────────────┐
        │ Shared Data │
        │   Region    │
        └─────────────┘
  (requires access synchronization)       (requires agreed message protocol)
```

| Question | Shared Memory | Message Passing |
| --- | --- | --- |
| Where is the data? | In a shared memory region mapped by multiple processes | Primarily in the private spaces of sender/receiver and in the transport channel |
| How is it exchanged? | Reading/writing memory locations according to an agreed data structure | Calling send/receive operations over an IPC channel |
| Where is synchronization? | Coordinated by the parties using locks, semaphores, atomics, signaling, etc. | The channel provides some waiting/buffering mechanisms; the application must still manage ordering and state |
| Large data blocks on the same machine? | Often attractive because copying all data through a channel on each access can be avoided | May incur serialization/copying overhead, depending on the mechanism and system optimizations |
| Can it be used across multiple machines? | Not directly with standard single-OS shared memory | Yes, over network protocols such as TCP and application protocols |
| Typical risks | Race conditions, deadlocks, partially modified shared data, difficult lifecycle management | Disconnections, queue congestion, duplication/reordering, malformed format, or failed message processing |

One should not conclude that "shared memory is always faster" or "message passing is always safer." Performance and safety depend on data size, exchange frequency, synchronization mechanisms, copy counts, error handling, and specific design.

## 3. The Shared Memory Model

### 3.1. Concept and How It Works

The operating system allows two processes to map **the same shared memory object/region** into each process's virtual address space. The two virtual addresses do not need to be identical; what matters is that they map to the same data.

```text
Process A                            Process B
Virtual address: 0x1000              Virtual address: 0x9000
       │                                    │
       ▼                                    ▼
┌───────────────────┐              ┌───────────────────┐
│  mapping in A     │              │  mapping in B     │
└─────────┬─────────┘              └─────────┬─────────┘
          │                                  │
          └──────────────┬───────────────────┘
                         ▼
             Same physical data pages
             managed by the OS
```

Note that this is a conceptual diagram: the addresses are purely illustrative, and a shared region may consist of multiple pages. The hardware and operating system manage the mapping as well as maintaining cache coherence according to the platform. However, **seeing the same data at the memory level does not mean multi-step updates automatically become safe**.

Common workflow:

1. One process **creates or opens a shared memory object**, specifying its size and access permissions.
2. Authorized processes **map/attach** this object into their own address spaces.
3. The parties **agree on the data format**: which field is at which offset, size, meaning, and structure version.
4. The parties read/write data directly in the mapped region, combined with **synchronization mechanisms** as needed.
5. When finished, each process unmaps/closes its handle; the memory object is released according to the rules of the mechanism used.

On Unix-like operating systems, relevant APIs include `mmap` with `MAP_SHARED`, POSIX shared memory via `shm_open` and `mmap`, or System V shared memory. On Windows, there is a corresponding file mapping mechanism. Exact API names, permission rules, and lifecycles vary by platform.

**Shared memory is not a "persistent storage file" by default.** For example, a POSIX shared memory region typically has a different lifecycle and allocation mechanism than a data file on an SSD; for file mappings, whether changes are durably persisted to the device also depends on the operating system's write and synchronization mechanisms.

### 3.2. Concurrent Updates: Race Conditions

Suppose the shared region contains a variable `counter = 0`. Processes A and B both want to increment the variable by 1. Logically, an operation like "`counter += 1`" typically consists of multiple steps: reading the old value, adding, and then writing the new value.

```text
Time          Process A              Process B           Shared counter
────          ─────────              ─────────           ──────────────
1             read 0                                     0
2                                    read 0              0
3             compute 0 + 1                              0
4                                    compute 0 + 1       0
5             write 1                                    1
6                                    write 1             1
```

The result is 1, even though two increments occurred and the expected result is 2. This is a **lost update** caused by a **race condition**: the outcome depends on the execution order between the parties.

Common coordination mechanisms:

| Mechanism | Effect | When to use |
| --- | --- | --- |
| **Mutex** | Allows only one party into a critical section at a time | Protecting shared state updates |
| **Semaphore** | Manages the number of available "permits"/resources; can signal data arrival | Bounded buffers, producer–consumer problems |
| **Condition variable / signaling event** | Lets a waiter sleep until the state has likely changed | Waiting for a queue to have items or free space |
| **Atomic operations and memory ordering** | Provides indivisible operations per platform rules and visibility ordering constraints | Status flags, counters, carefully designed lock-free structures |

A mutex used across **processes** must be created/configured with a mechanism capable of interprocess sharing. A mutex that only works between threads inside a single process is not automatically suitable for IPC. Similarly, `volatile` data cannot replace synchronization and does not guarantee that incrementing a variable is atomic.

Protecting critical sections with locks prevents concurrent overwrites, but acquiring locks in inconsistent orders can cause **deadlock**: A holds lock X while waiting for lock Y, whereas B holds Y while waiting for X. Overly coarse locks or many processes continuously modifying shared data can also negate performance advantages due to contention and traffic between CPU caches.

### 3.3. Runnable Example: Two Processes Incrementing a Counter in Python

Python 3.8+ provides `multiprocessing.shared_memory`, allowing a named memory region to be created for another process to open. This example uses 8 bytes to store a 64-bit integer and a shared `Lock` to make the read–modify–write operation safe.

Save the code as `shared_counter.py`:

```python
import multiprocessing as mp
import struct
from multiprocessing import shared_memory


def increment(shared_name, lock, repetitions):
    # Each process opens the same memory object on its own.
    segment = shared_memory.SharedMemory(name=shared_name)
    try:
        for _ in range(repetitions):
            with lock:
                old_value = struct.unpack_from("<q", segment.buf, 0)[0]
                struct.pack_into("<q", segment.buf, 0, old_value + 1)
    finally:
        segment.close()


if __name__ == "__main__":
    ctx = mp.get_context("spawn")
    segment = shared_memory.SharedMemory(create=True, size=8)
    lock = ctx.Lock()

    try:
        struct.pack_into("<q", segment.buf, 0, 0)

        workers = [
            ctx.Process(target=increment, args=(segment.name, lock, 1000))
            for _ in range(2)
        ]

        for worker in workers:
            worker.start()
        for worker in workers:
            worker.join()

        if any(worker.exitcode != 0 for worker in workers):
            raise RuntimeError("A child process exited with an error")

        result = struct.unpack_from("<q", segment.buf, 0)[0]
        print("Final value:", result)
    finally:
        segment.close()
        segment.unlink()
```

Run from the terminal with Python 3.8 or later:

```sh
python shared_counter.py
```

Expected output:

```text
Final value: 2000
```

Explanation:

- `SharedMemory(create=True, size=8)` creates exactly eight bytes for shared access.
- `segment.name` is the name/identifier allowing child processes to open the **same data region**, rather than passing all eight bytes on each call.
- `struct.pack_into` and `struct.unpack_from` write/read a 64-bit integer at offset 0. The format `<q` specifies a signed 64-bit integer in little-endian byte order.
- `ctx.Lock()` creates a lock usable by child processes; `with lock` protects all three steps: read–add–write.
- `join()` waits for both processes to finish before reading the result; `close()` closes the current process's handle, and `unlink()` requests deletion of the named object when appropriate.

If you remove `with lock` and use enough iterations, the result **may** be less than 2000; reproducibility depends on how the processes are scheduled. Do not use the result of a single run to conclude that code is race-free. This example is meant to illustrate shared memory and synchronization; it is not a benchmark to compare IPC speeds.

> **Design note:** Do not place object pointers/references inside a shared memory region and assume those pointers are valid in another process. Each process has its own address space. When designing shared structures, you generally need offsets, lengths, explicitly agreed data types, and appropriate synchronization mechanisms.

### 3.4. Using a Shared Buffer for Producer–Consumer

A **ring buffer** with `N` slots is a classic application of shared memory. The producer writes into empty slots; the consumer reads from slots containing data. Two indices, `head` and `tail`, indicate the next read/write positions. If these indices are accessed concurrently without synchronization, the producer may overwrite unread data or the consumer may observe partially written data.

A simple design uses three mechanisms: a semaphore `empty = N`, a semaphore `filled = 0`, and a mutex protecting shared state.

```text
Producer                                 Consumer
────────                                 ────────
wait(empty)      # wait for free slot    wait(filled)    # wait for data
lock(mutex)                              lock(mutex)
  write buffer[tail]                       read buffer[head]
  update tail                              update head
unlock(mutex)                            unlock(mutex)
post(filled)     # signal data ready     post(empty)     # return free slot
```

This is **pseudocode**. A real implementation must use properly initialized interprocess semaphores/mutexes, agree on the buffer layout, and handle failures when a process terminates abnormally. If a condition variable is used instead of semaphores, the condition must be rechecked in a loop upon waking, because a signal does not automatically guarantee the condition still holds.

The mechanism above addresses two distinct questions:

- **Mutual exclusion:** who is allowed to modify shared state at a given moment?
- **Coordination:** when is an item available to read, and when is space available to write?

Using only locks without signaling can force the consumer to poll continuously in a loop (**busy waiting**), wasting CPU. Using only signaling without protecting shared data can still leave race conditions exposed.

## 4. The Message Passing Model

### 4.1. Concept: Sending Information Through a Channel

In message passing, process A packages a request or data and sends it over an IPC channel; process B receives and interprets the message. The two processes do not need to manipulate the same application-level memory region themselves.

```mermaid
sequenceDiagram
    participant P as Producer
    participant C as IPC Channel
    participant W as Worker
    P->>C: send(job_id, payload)
    C->>W: deliver(job_id, payload)
    W->>W: Process request
    W->>C: send(job_id, result)
    C->>P: deliver(job_id, result)
```

In practice, many channels operate as a **byte stream**, without automatically preserving boundaries between individual messages. The application may need to encode lengths itself and split messages upon receipt. Channels that provide message queues may preserve message boundaries, but you still need to specify ordering, maximum sizes, timeouts, what happens if the receiver stops, and error handling.

### 4.2. Common IPC Mechanisms

| Mechanism | Data Exchanged | Typical Scope | Notable Characteristics |
| --- | --- | --- | --- |
| **Anonymous pipe** | Byte stream | Related processes capable of passing/holding the appropriate pipe ends | Typically unidirectional; useful for connecting one program's output to another's input |
| **Named pipe / FIFO** | Byte stream | Processes on the same machine via a channel name | Can be opened by name; read/write operations follow blocking/EOF rules |
| **Unix domain socket** | Byte stream or datagram depending on socket type | Processes on the same machine on Unix systems | Bidirectional communication and can leverage OS permission mechanisms |
| **TCP socket** | Ordered, reliable byte stream within a connection while active | Same machine or across machines | Application handles message framing; must handle dropped connections and timeouts |
| **UDP socket** | Datagram | Same machine or across machines | Preserves packet boundaries; by default does not guarantee delivery, ordering, or exactly-once receipt |
| **Message queue** | Messages or serialized objects | Within one machine or via an intermediary service | May support buffering, priorities, acknowledgment protocols; specific guarantees depend on implementation |

Shell pipeline example:

```sh
printf 'alpha\nbeta\ngamma\n' | grep beta
```

The `|` symbol creates a pipeline: the standard output of `printf` goes into the standard input of `grep`. The operating system sets up a byte transport channel between the processes; the two programs do not need to share C or Python variables to communicate.

**Distinguish "socket" from "message":** TCP guarantees the byte order of a connection stream, but one `send` does not necessarily correspond to exactly one `recv`; `recv` may return fewer bytes than requested or multiple fragments from previous sends. The application needs *framing* (such as a length prefix) to determine the boundary of each message.

### 4.3. Runnable Example: Sending Messages via `multiprocessing.Queue`

Python's `multiprocessing.Queue` lets processes exchange objects over a channel with appropriate buffering. During transfer, objects are typically **serialized**; the receiving process obtains an equivalent copy rather than sharing a reference to a mutable object on the sender's side.

Save as `message_queue.py`:

```python
import multiprocessing as mp


def producer(queue, producer_id):
    for number in range(3):
        queue.put(("DATA", producer_id, number))
    queue.put(("DONE", producer_id, None))


if __name__ == "__main__":
    ctx = mp.get_context("spawn")
    queue = ctx.Queue(maxsize=2)

    workers = [
        ctx.Process(target=producer, args=(queue, producer_id))
        for producer_id in (1, 2)
    ]

    for worker in workers:
        worker.start()

    done_count = 0
    data_count = 0

    while done_count < len(workers):
        kind, sender, value = queue.get()
        if kind == "DONE":
            done_count += 1
        else:
            print(f"Received from P{sender}: {value}")
            data_count += 1

    for worker in workers:
        worker.join()

    if any(worker.exitcode != 0 for worker in workers):
        raise RuntimeError("A producer exited with an error")

    print("Data message count:", data_count)
    queue.close()
    queue.join_thread()
```

Run:

```sh
python message_queue.py
```

Output may look like:

```text
Received from P1: 0
Received from P2: 0
Received from P1: 1
Received from P2: 1
Received from P2: 2
Received from P1: 2
Data message count: 6
```

The interleaving order between the two producers is **not fixed**. For a single producer, the items that producer places into the queue are received in their corresponding order in this example; one should not extrapolate from this that every message queue system promises the same global ordering.

Note the technical details:

1. `queue.put(...)` sends a message; `queue.get()` receives a message. Data is not shared as a common variable that can be arbitrarily mutated.
2. `maxsize=2` demonstrates bounded buffering: if the receiver does not pull data quickly enough, `put` can wait until space is available. This is a form of **backpressure**.
3. `("DONE", producer_id, None)` is a completion signal defined by a **custom protocol**. The queue alone does not tell the application when "all work is finished."
4. `get()` can block indefinitely if the consumer waits for a message that the producer never sends. In production systems, you need timeouts, policies for handling failed producers, and safe cancellation/shutdown mechanisms.
5. `multiprocessing.Queue` typically uses Python's serialization mechanism (pickle). Only receive data from trusted sources; for data crossing a trust boundary, use authenticated formats/protocols with proper input validation.

The two Python examples illustrate **two different communication styles** (updating a shared counter and sending a stream of messages). They are not a comparative performance benchmark.

## 5. Synchronization, Ordering, and State: The Core Differences

### 5.1. Shared Memory: Same Data Does Not Mean Same State View

With shared memory, a producer might write a structure containing `width`, `height`, and `pixels`. If the consumer reads when the producer is only halfway through writing, the consumer could observe the new `width` paired with old `pixels`. A **data publication** rule is required:

1. The producer writes the complete contents into a free/protected slot.
2. The producer performs the required synchronization steps and then signals that the data is ready.
3. The consumer waits for the signal, acquires access, and reads the complete version.
4. The consumer signals that it is done so the producer can reuse the memory region.

Mutexes, semaphores, and atomics with appropriate *memory ordering* rules establish the observation ordering of data. Simply setting a flag `ready = true` with an ordinary write is not always a correct synchronization protocol.

If a process holding a lock terminates mid-operation, other parties may become stuck or observe incomplete data. A system requiring high fault tolerance may need lock mechanisms supporting dead-owner detection, valid version markers, write-ahead logs, or recovery strategies for shared structures.

### 5.2. Message Passing: The Protocol Defines Message Meaning

A queue helps developers avoid concurrent mutations to the same data array, yet many challenges remain the application's responsibility:

- **Ordering:** two producers sending almost simultaneously do not implicitly have a "correct" business order; sequence numbering, partitioning, or a coordinator is needed when ordering matters.
- **Queue bounds:** a producer faster than the consumer causes messages to pile up; if unbounded, RAM or storage can be exhausted.
- **Failures and retries:** when a process sends a message and fails before receiving an acknowledgment, it may not know whether the receiver processed it or not.
- **Duplicates:** retries by the application or broker can cause the receiver to process a single request multiple times.
- **Message versioning:** producers and consumers not deployed simultaneously must agree on data schemas and compatibility.

Therefore, **putting data into a queue does not automatically guarantee "exactly-once processing."** In distributed systems, a common design uses a `message_id`, safe repeatable operations (*idempotent*), or persisted processing state to prevent duplicate side effects. Delivery/processing guarantees depend explicitly on the chosen system and protocol.

### 5.3. Blocking and Non-blocking

Both models must determine when a process has to wait:

- `read` from a pipe/socket may block waiting for data; `write` or `send` may block when the buffer is full.
- `queue.put` may wait if a bounded queue is out of space; `queue.get` waits when no message is available.
- With shared memory, direct reads/writes do not automatically wait for "data ready"; the program must explicitly use semaphores, condition variables, or other synchronization mechanisms.

**Non-blocking** does not mean ignoring errors and spinning in a CPU-burning loop. I/O systems typically combine non-blocking operations with readiness notifications, an event loop, or tools like `select`/`poll` depending on the platform.

## 6. Practical Costs: When Is Each Model More Effective?

A data transfer can incur several types of overhead: context switches, system calls, byte copying, serialization/deserialization, cache synchronization, lock contention, and waiting time for data.

| Criterion | Shared Memory | Message Passing |
| --- | --- | --- |
| **Large data sizes** | Can transfer access rights to a data block without resending every byte; useful for images/video or large payloads on one host | Sending the entire payload directly can incur copying/serialization overhead; some mechanisms optimize for zero-copy transfer |
| **Small, discrete messages** | Requires designing buffers, state, and signaling | Often simpler to express "do task X with parameter Y" |
| **Frequency and contention** | Heavy shared access can hit locks, cache line contention, or *false sharing* | Messages can be batched or workers can own private state, though queues can also become bottlenecks |
| **Debuggability** | Requires inspecting when data was modified, who holds locks, and whether memory is consistent | Messages are generally easier units to log, number, and trace |
| **Communication scope** | Typically within the same machine/OS; sharing across machines requires different specialized models | Suitable channels can scale across networks and distributed systems |
| **When one party fails** | Shared data may be left partially modified, with locks or references needing cleanup | Sent messages may remain, be lost, or wait for processing depending on the system; retry/ack strategies are needed |
| **Data protection** | Requires proper mapping permissions and control over who can modify the shared region | Requires channel permissions, sender authentication, content validation, and resource limits |

Several important observations about performance:

- **Not all message passing performs multiple copies.** Kernels, libraries, and protocols may use copy-reduction mechanisms; actual cost depends on the transport path.
- **Shared memory is not always "zero-cost."** Creation/mapping involves the OS; page faults, mutexes, cache coherence, and cross-core contention can still be substantial.
- **A CPU core at 100% busy is not necessarily doing useful data processing.** Tight flag-polling loops or lock contention can saturate CPU with low throughput.
- **Latency and throughput are two distinct metrics.** An approach optimized for sending megabytes at once may not be optimal for millions of tiny messages.

When evaluating performance, measure on the actual workload: payload size, producer/consumer counts, frequency, latency distribution, CPU, memory, copy traffic, and wait times. Compare on the same hardware under identical conditions; avoid turning two illustrative code snippets into benchmark conclusions.

## 7. Combining Both Models: Control Messages, Shared Memory for Data

Consider a producer generating 4K frames and a worker analyzing images on the same machine. Sending the entire image inside every message can create unnecessary overhead. Instead:

1. The system creates a **shared memory region** divided into slots large enough to hold frames.
2. The producer claims a free slot, writes the image, and completes synchronization/data publication.
3. The producer sends a **small message**: `frame_id`, memory region identifier, `offset`, `length`, format, version.
4. The worker receives the message, validates the length, and reads the image from the corresponding slot.
5. The worker sends an acknowledgment message indicating processing is complete; only then does the system allow that slot to be reused.

```mermaid
sequenceDiagram
    participant P as Producer
    participant M as Shared memory
    participant Q as IPC Queue
    participant W as Worker
    P->>M: Write frame #42 into slot 3
    P->>Q: FRAME_READY(42, slot=3)
    Q->>W: FRAME_READY(42, slot=3)
    W->>M: Read frame #42
    W->>Q: FRAME_DONE(42, slot=3)
    Q->>P: FRAME_DONE(42, slot=3)
    P->>M: Allow reuse of slot 3
```

This hybrid design requires **slot ownership** rules. If the producer overwrites slot 3 before the worker finishes reading, the message may still look "valid" while the data no longer belongs to frame #42. Therefore, slot states, version numbers, or a free-slot return mechanism are required, along with handling the case where a worker crashes and never sends `FRAME_DONE`.

This also bridges into distributed systems design: when the producer and consumer reside on **two different machines**, one cannot simply send a host's shared memory region name and expect the other host to read it. The system must send the payload over the network or use a shared storage/data infrastructure with its own rules.

## 8. Robust IPC Design: Questions You Must Answer

When building an IPC channel, specify at minimum:

1. **Who owns the data?** Who is allowed to write, who only reads, and when can it be freed or reused?
2. **What is the format?** Are version, size, data types, byte order, and payload limits defined? Never exchange raw pointers between processes.
3. **What is the unit of synchronization?** A byte, a record, a frame, a transaction, or the whole memory region? Does the "ready" signal happen strictly after the data is complete?
4. **Are buffers bounded?** When the consumer is slow, does the producer wait, drop data, spill to disk, or scale up consumers?
5. **What if the other side dies?** How are timeouts/EOF/exit codes detected? Are held locks or shared memory objects left uncleaned?
6. **What are the access permissions?** Are socket/queue channels or memory regions restricted to the proper processes? Are authentication and input validation in place?
7. **What level of reliability is required?** Can messages be lost? Can duplicates be processed? Is ordering required per sender or per business key?
8. **How is the system observed?** Are `message_id`, queue depth, wait times, retry rates, and process states logged?

### Two Diagnostic Scenarios

**Scenario 1 – dashboard metrics are occasionally abnormally low**

Two processes increment a counter in shared memory without locking. The final value can be lower than the total number of increments. Inspect the read–modify–write section, choose an appropriate atomic or mutex, and verify with multi-process tests. Adding more RAM will not fix lost-update bugs.

**Scenario 2 – the producer still accepts requests, but processing gets progressively slower**

The producer enqueues faster than the consumer processes. Queue depth and wait times steadily climb; if the queue is unbounded, memory can be exhausted. Measure ingress/egress rates, consider queue bounds, backpressure, batching, or adding consumers. Simply increasing timeouts may prolong symptoms without resolving the bottleneck.

## 9. Self-Check Exercises and Suggested Answers

### Exercise 1: Process or Thread?

An application has two threads accessing an array on the heap, and another application running as a separate process also wants to read that array. Which case shares the array by default?

**Hint:** Two threads in the same process typically share the heap. Another process has its own address space and needs IPC, such as creating a shared memory region or receiving data via messages. Passing a pointer to another process does not automatically make that pointer valid.

### Exercise 2: Why Is a Mutex Insufficient for a Bounded Queue?

A producer and consumer using shared memory share a mutex to protect an array, but do not signal each other when the queue is empty or full. What are they missing?

**Hint:** A mutex only guarantees mutually exclusive access. You also need mechanisms to signal "data available" and "space available," such as two semaphores `filled` and `empty`, along with proper checking/signaling rules.

### Exercise 3: Does One Send Equal One Receive?

A client calls `send` twice, each time with 100 bytes over TCP. The server calls `recv(200)`. Is the server guaranteed to receive all 200 bytes on the first call and receive them as two exact 100-byte segments?

**Hint:** No. TCP is a byte stream; the application must read in a loop until the full protocol length is received, handle mid-stream disconnections, and frame messages if needed.

### Exercise 4: Choosing IPC for Three Requirements

1. Sending a `START_JOB` message of a few dozen bytes between two processes on the same machine.
2. Transferring video frames of several megabytes, hundreds of times per second, between two processes on the same machine.
3. Calling a text-processing service on another server.

**Hint:** (1) Pipe/socket/queue is usually simple and suitable; (2) evaluate shared memory combined with signaling messages and frame ownership, and measure actual performance; (3) network communication such as TCP with an appropriate application protocol is needed. These are suggested choices, not the only possible answers.

### Exercise 5: Failure After Successful Send

Process A sends a debit request to process B, but times out before seeing a response. Should it unconditionally resend the exact same request?

**Hint:** It cannot know whether B never processed it or processed it and the response was lost. You must design a `request_id`/idempotency key, persisted processing state, or transactional mechanism so retries do not debit twice. This is a problem of **business semantics in message processing**, which cannot be solved merely by using a queue.

## 10. Terminology and Mental Model

| Term | Explanation |
| --- | --- |
| **IPC** | Mechanisms for exchanging information and coordinating between processes |
| **Address space** | Virtual address space seen by a process |
| **Shared memory** | Data object/region that multiple processes can map together |
| **Message passing** | Exchanging data via send/receive operations over a channel |
| **Race condition** | Outcome depends on uncontrolled execution ordering |
| **Mutex / critical section** | Mutual exclusion lock / code section requiring protection from concurrent access |
| **Semaphore** | Synchronization counter allowing waiting/signaling on resources or events |
| **Atomic / memory ordering** | Indivisible operation / rules for visibility order and data publication |
| **Serialization / framing** | Encoding data for transmission / identifying message boundaries in a byte stream |
| **Backpressure** | Mechanism for throttling the sender when the receiver cannot keep up |
| **Deadlock** | Parties waiting on one another and making no progress |
| **Idempotency** | Property where re-executing a request does not alter business outcomes beyond one valid execution |

To choose an IPC model, trace **where data lives → who owns the data → who can modify it → when data is ready → what happens if one party fails**. With shared memory, the focus is on shared data and access synchronization; with message passing, the focus is on the send/receive protocol, queues, and communication error handling. Together, both perspectives explain performance, synchronization, and reliability issues in modern computer systems.
