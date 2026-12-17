# Thread Pool and Bounded Work Queue

A TCP/UDP server must handle many network events while maintaining stable response times. If a new thread is created for every connection or every datagram, the thread count can grow uncontrollably, consuming stack memory, causing CPU contention, and making the system difficult to stop safely. If only a single thread is used to handle all work, one slow client can tie up the server and force other clients to wait.

A **thread pool** solves the problem of managing worker count by pre-creating a bounded group of threads. A **bounded work queue** limits the number of tasks waiting to be processed by workers. When workers are busy and the queue is full, the server must apply an explicit overload policy: block to apply backpressure, reject connections, drop old datagrams, coalesce state, or return an appropriate error.

A thread pool and bounded queue do not automatically make a server faster. They help bound resources, control the amount of queued work, and keep overload behavior predictable. Choosing the right pool/queue sizes requires measuring processing time, work arrival rate, target latency, and memory limits.

After this lesson, you will be able to:

- Explain thread pools, worker threads, work items, and bounded queues.
- Distinguish the number of running workers from the number of queued tasks.
- Estimate worker count and queue capacity based on load and target wait time.
- Design a producer/consumer setup with backpressure and full-queue handling.
- Build a TCP server that pushes accepted connections into a bounded queue.
- Build a UDP receiver that decouples datagram reception from application processing.
- Choose an appropriate overload policy: block, reject, drop, coalesce, or shed load.
- Gracefully shut down a worker pool and release sockets on errors.
- Monitor queue depth, queue wait, worker utilization, rejections, and latency.
- Distinguish thread pool limits from the listen backlog, socket buffers, and congestion control.

## 1. Why does a server need concurrency?

A server may simultaneously receive data from multiple clients. Each connection or datagram may require parsing, authentication, querying data, calling another API, or logging. If one job must finish completely before the next is picked up, wait times for clients grow whenever an operation is slow.

For example, a TCP server serving three clients:

```text
Client A ---- request ---->
Client B ---- request ---->  Server
Client C ---- request ---->

Single sequential thread:
  A takes 500 ms -> B waits -> C waits

Multiple workers:
  Worker 1 handles A
  Worker 2 handles B
  Worker 3 handles C
```

Concurrency allows multiple tasks to make progress simultaneously. For I/O-bound workloads, a thread can wait on a socket, file, or external service while other workers execute. However, creating threads without limit is not a safe way to scale: every thread consumes resources, and excessive numbers can overload the scheduler, memory, and CPU.

## 2. What components make up a thread pool?

At a minimum, a thread pool has three components:

- **Producer:** receives requests from sockets or other components, then creates work items.
- **Work queue:** stores work items waiting for a worker. A bounded queue has a defined maximum capacity.
- **Worker threads:** pull work items from the queue and execute them. The number of workers is bounded.

```text
                 Producer
          accept() / recvfrom()
                     |
                     v
          +---------------------+
          | Bounded work queue  |
          | capacity = Q        |
          +---------------------+
             |      |      |
             v      v      v
          Worker  Worker  Worker
             1      2       N
             |      |       |
             +------+-------+
                    |
                    v
             Result / response
```

When space is available in the queue, the producer adds work. When a worker pulls a task out, a slot in the queue is freed. When the queue is full, the producer cannot continue adding without applying a specific policy.

### Three numbers to distinguish

Suppose a server has 8 workers and a queue capacity of 64:

- At most 8 work items are actively being executed by workers at the same time.
- At most 64 work items are waiting in the queue.
- The total number of work items accepted by the pool but not yet completed can reach up to 72.

Queue capacity is not the worker count. Increasing the queue does not increase processing speed; it only allows more work to accumulate before rejecting or applying backpressure.

## 3. Why must the queue be bounded?

An unbounded queue can absorb short bursts, but when the work arrival rate exceeds the worker completion rate, the queue grows endlessly. Each work item may hold a payload, peer address, socket, application object, or references to other memory. A large queue therefore increases memory usage and wait times.

For example, a server receives 2,000 requests/second but can only process 1,200 requests/second. Every second the queue grows by an average of about 800 requests if there is no bound or load-shedding mechanism. After some time, the server may run out of memory or latency may rise to the point where requests expire.

A bounded queue places a tangible cap on waiting work. When the queue is full, the server is forced to react rather than silently accumulating more work.

Benefits:

- Caps memory dedicated to waiting work.
- Bounds queueing wait time to a more manageable level.
- Creates a clear overload signal for metrics and logs to record.
- Prevents fast producers from flooding the worker pool indefinitely.
- Enables applying backpressure or load shedding.

A bounded queue does not eliminate overload. It exposes overload at a measurable and actionable point.

## 4. Producer/consumer and backpressure

The producer creates work items; consumers (workers) pull items and process them. Backpressure occurs when the producer's rate must slow down or wait because consumers cannot keep up.

With `queue.Queue(maxsize=Q)` in Python:

- `put(item)` blocks when the queue is full until space opens or it is interrupted by an application mechanism.
- `put(item, timeout=T)` waits at most T seconds and then raises `queue.Full`.
- `put_nowait(item)` does not wait; if full, it raises `queue.Full` immediately.
- `get()` waits when the queue is empty.
- `task_done()` signals that an item has finished processing.
- `join()` waits until every item has had `task_done()` called.

```text
Fast producer                  Slow worker
      |                              |
      v                              v
  put(item) ---> [Q1][Q2][Q3] ---> get()
      |             queue            |
      |                              v
      +-- queue full            done processing
            |
            +--> block / reject / drop / retry
```

Do not call `task_done()` immediately when an item is just pulled from the queue; call it after processing completes or after deciding to discard the item. If `task_done()` is missing, `queue.join()` can block forever. If called more times than items retrieved via `get()`, Python raises `ValueError`.

## 5. Choosing a policy when the queue is full

There is no single overload policy suited for every application. Base your choice on the semantics of the work and data deadlines.

| Policy | Behavior | Suitable when | Risks |
|---|---|---|---|
| Block producer | Wait for space in queue | Producer can slow down without holding resources too long | Can stall the accept/receive loop from serving new work |
| Reject new | Refuse new work item, return error or close connection | New requests can be retried later | Clients must understand errors and retry safely |
| Drop newest | Discard incoming datagram when queue is full | Datagrams are telemetry or replaceable updates | May drop newer data more important than older data |
| Drop oldest | Discard oldest queued item to make room for new item | New state supersedes old state | Unsuitable for transactions requiring complete processing |
| Coalesce | Merge multiple updates into the latest state | Multiple updates for the same key only need the final value | Requires semantically correct merging logic |
| Shed load | Drop low-priority work classes | Multiple service tiers exist | Requires accurate classification and metrics |

### TCP and UDP require different handling

For TCP, the producer is typically the accept loop. If the queue is full, the server can wait briefly to apply backpressure, or reject the accepted socket by closing it. Blocking too long in the accept loop stops the server from accepting new connections; the kernel backlog may fill up.

For UDP, the producer is typically the receive loop. If the queue is full and the receiver stops reading, the socket receive buffer can fill and the kernel will drop datagrams. The application can proactively drop newly arrived datagrams when the queue is full to continue reading subsequent datagrams and record metrics. There is no reliable way to report errors back to individual senders unless the application protocol defines a response.

## 6. Calculating worker count and queue capacity

Worker count and queue capacity should be chosen from measurements, not solely from maximum connection counts.

### 6.1. Average processing capacity

Suppose each worker processes an average of μ work items/second and there are W workers. The approximate theoretical processing capacity is:

\[
\text{service capacity} \approx W \times \mu
\]

If the average work arrival rate is λ, the system can remain stable long-term only when the arrival rate is below the processing capacity with enough headroom for bursts, processing-time variance, and background tasks.

For example, 8 workers each completing an average of 25 requests/second have a theoretical capacity of around 200 requests/second. If incoming traffic is sustained at 240 requests/second, the queue will grow despite having 8 workers. Increasing the queue only delays the moment it fills; you must increase processing capacity, reduce the cost per request, or rate-limit traffic.

### 6.2. Using Little's Law to estimate the queue

Little's Law describes the average relationship between the number of items in a system (L), the arrival rate (\lambda), and the average time spent in the system (W):

\[
L = \lambda W
\]

If a server wants to keep average queue wait time around 100 ms and receives a steady 200 requests/second, the corresponding average number of queued requests is approximately:

\[
Q_{avg} \approx 200 \times 0.1 = 20
\]

This is an average estimate, not the optimal capacity. Queue capacity must account for bursts, processing time distribution, deadlines, and headroom. A queue capacity that is too large can allow requests to wait longer than the application's deadline.

### 6.3. Do not use a queue to mask a slow service

If the arrival rate consistently exceeds processing capacity, the queue will inevitably fill. Possible solutions include:

- Increasing the worker count if CPU, memory, and dependencies allow.
- Reducing processing time via caching, batching, or I/O optimization.
- Rate-limiting or enforcing per-client quotas.
- Dropping or coalescing stale work that no longer has value.
- Separating slow work types into a dedicated pool so they do not block fast requests.
- Scaling out across additional processes or instances if the architecture allows.

## 7. TCP server with a bounded queue in Python

The following example creates a listening socket, a bounded queue, and a fixed group of workers. The accept loop receives connections and puts `(conn, peer)` into the queue. If the queue stays full after a short wait, the server closes the accepted socket and logs the overload event.

Create `tcp_pool_server.py`:

```python
import queue
import socket
import threading

HOST = "127.0.0.1"
PORT = 50000
WORKER_COUNT = 4
QUEUE_CAPACITY = 32
ACCEPT_ENQUEUE_TIMEOUT = 0.05
CLIENT_IDLE_TIMEOUT = 15.0

ConnectionJob = tuple[socket.socket, tuple[str, int]]
jobs: queue.Queue[ConnectionJob | None] = queue.Queue(
    maxsize=QUEUE_CAPACITY
)


def handle_client(conn: socket.socket, peer: tuple[str, int]) -> None:
    with conn:
        conn.settimeout(CLIENT_IDLE_TIMEOUT)
        print(f"worker handling {peer}")

        while True:
            try:
                data = conn.recv(4096)
            except socket.timeout:
                print(f"idle timeout: {peer}")
                return

            if not data:
                return

            # Demo protocol: echo the received bytes.
            conn.sendall(data)


def worker_loop() -> None:
    while True:
        job = jobs.get()
        try:
            if job is None:
                return

            conn, peer = job
            try:
                handle_client(conn, peer)
            except OSError as exc:
                print(f"connection error from {peer}: {exc}")
        finally:
            jobs.task_done()


def main() -> None:
    workers = [
        threading.Thread(target=worker_loop, name=f"tcp-worker-{i}")
        for i in range(WORKER_COUNT)
    ]

    for thread in workers:
        thread.start()

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            listener.bind((HOST, PORT))
            listener.listen(128)
            listener.settimeout(1.0)
            print(f"listening on {HOST}:{PORT}")

            while True:
                try:
                    conn, peer = listener.accept()
                except socket.timeout:
                    continue

                try:
                    jobs.put(
                        (conn, peer),
                        timeout=ACCEPT_ENQUEUE_TIMEOUT,
                    )
                except queue.Full:
                    # Do not leak a connection that could not enter the pool.
                    conn.close()
                    print(f"overloaded: rejected {peer}")

    except KeyboardInterrupt:
        print("stopping accept loop")
    finally:
        # Wait for accepted jobs to finish before asking workers to exit.
        jobs.join()

        for _ in workers:
            jobs.put(None)

        jobs.join()
        for thread in workers:
            thread.join()


if __name__ == "__main__":
    main()
```

### Key points in the example

- Worker count is fixed at `WORKER_COUNT`.
- `queue.Queue(maxsize=QUEUE_CAPACITY)` caps the number of waiting accepted connections.
- The accept loop waits at most `ACCEPT_ENQUEUE_TIMEOUT` when the queue is full.
- If the queue remains full, the accepted socket is closed immediately to avoid leaking FDs.
- The worker closes the socket via `with conn`, even if `recv()` or `sendall()` fails.
- `task_done()` is in `finally`, so every `get()` is balanced.
- On shutdown, the server waits for accepted jobs to finish and then enqueues `None` sentinels for workers to exit.

This is a simple lab example. In a production server, you need a clear mechanism to stop the accept loop, timeouts/deadlines for entire requests, structured logs/metrics, and a policy for closing active connections on shutdown. `CLIENT_IDLE_TIMEOUT` only limits the wait time of a single read; it does not set an overall deadline for the entire session.

### Running the test

```bash
python tcp_pool_server.py
```

From another terminal, you can use a Python client or `nc`/`ncat` if available:

```bash
nc 127.0.0.1 50000
```

Enter data and observe the server echo. To test overload, open multiple clients and keep some connections idle; once active connections and the waiting queue reach the limit, the server will close new connections that cannot enter the queue.

## 8. UDP receiver with a bounded work queue

A UDP receiver typically has a fast datagram-reading loop that hands payloads off to workers for parsing or processing. If workers process directly inside the receive loop, one time-consuming datagram can block the receiver from reading subsequent datagrams.

Architecture:

```text
UDP socket
    |
    v
recvfrom() loop
    |
    v
Bounded queue
    |          queue full -> drop + metric
    |
    +-------> Worker 1
    +-------> Worker 2
    +-------> Worker N
```

Example:

```python
import queue
import socket
import threading

HOST = "127.0.0.1"
PORT = 50001
MAX_DATAGRAM = 1200
WORKER_COUNT = 4
QUEUE_CAPACITY = 256

jobs: queue.Queue[tuple[bytes, tuple[str, int]]] = queue.Queue(
    maxsize=QUEUE_CAPACITY
)
stop = threading.Event()
drop_count = 0
drop_lock = threading.Lock()


def process_datagram(data: bytes, peer: tuple[str, int]) -> None:
    # Replace with bounded parsing/processing work.
    print(f"processing {len(data)} bytes from {peer}")


def worker_loop() -> None:
    while True:
        try:
            data, peer = jobs.get(timeout=0.5)
        except queue.Empty:
            if stop.is_set():
                return
            continue

        try:
            process_datagram(data, peer)
        except Exception as exc:
            print(f"processing failed for {peer}: {exc}")
        finally:
            jobs.task_done()


def main() -> None:
    global drop_count

    workers = [
        threading.Thread(target=worker_loop, name=f"udp-worker-{i}")
        for i in range(WORKER_COUNT)
    ]
    for thread in workers:
        thread.start()

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.bind((HOST, PORT))
            sock.settimeout(0.5)
            print(f"UDP receiver on {HOST}:{PORT}")

            while not stop.is_set():
                try:
                    data, peer = sock.recvfrom(MAX_DATAGRAM)
                except socket.timeout:
                    continue

                try:
                    jobs.put_nowait((data, peer))
                except queue.Full:
                    with drop_lock:
                        drop_count += 1

    except KeyboardInterrupt:
        print("stopping UDP receiver")
    finally:
        stop.set()
        jobs.join()
        for thread in workers:
            thread.join()
        print(f"application queue drops: {drop_count}")


if __name__ == "__main__":
    main()
```

This example intentionally uses `put_nowait()`: if the queue is full, the receiver continues reading the next datagram and drops the newly received datagram. This can fit telemetry or replaceable state. For messages requiring reliability, do not silently drop; the protocol needs ACK/retry or a different processing path.

A limitation of the example: `process_datagram()` must have a bounded processing time. If a worker hangs indefinitely, `jobs.join()` during shutdown can also wait forever. Real systems need timeouts, cancellation, or a way to isolate non-terminating work.

### Sharing a UDP socket across workers

In the example, workers only process the payload. If workers need to send responses, you can pass a socket reference to workers and call `sendto()`; however, ownership and shared data access must be clearly designed. For complex logic, workers can build responses and place them into an outbound queue drained by a dedicated sender loop.

## 9. Not every ThreadPoolExecutor has a bounded queue

Python's `concurrent.futures.ThreadPoolExecutor` is convenient for managing workers, but the standard API does not provide a `max_queue_size` parameter for the work queue. Do not assume that setting `max_workers=8` means only 8 or a finite number of tasks are waiting.

When using `ThreadPoolExecutor`, enforce a cap on running plus queued tasks using a semaphore or a controlled submission wrapper. Example:

```python
from concurrent.futures import ThreadPoolExecutor
from threading import BoundedSemaphore

WORKERS = 8
MAX_IN_FLIGHT = 40  # Includes running tasks and queued tasks

executor = ThreadPoolExecutor(max_workers=WORKERS)
slots = BoundedSemaphore(MAX_IN_FLIGHT)


def submit_bounded(fn, *args, timeout=0.05, **kwargs):
    if not slots.acquire(timeout=timeout):
        raise RuntimeError("work capacity exhausted")

    try:
        future = executor.submit(fn, *args, **kwargs)
    except BaseException:
        slots.release()
        raise

    future.add_done_callback(lambda _future: slots.release())
    return future
```

The semaphore here bounds the total number of submitted but unfinished tasks. When a task completes, the callback releases a slot. If a slot cannot be acquired within the allowed time, the caller must apply the overload policy.

This is a minimal pattern; during shutdown, stop accepting new tasks before calling `executor.shutdown(wait=True)`. Do not call `submit_bounded()` after the executor has shut down. If callbacks or submission code hold complex state, encapsulate them in a class with explicit lifecycle management and metrics.

## 10. Worker count: I/O-bound vs. CPU-bound

The appropriate worker count depends on the type of work:

- **I/O-bound:** workers often wait on sockets, databases, or files. More workers than CPU cores may be needed, yet they must still be bounded by connection counts, memory, database connection pools, and latency.
- **CPU-bound:** workers continuously compute. In standard CPython, the GIL restricts parallel execution of Python bytecode within a single process; adding threads does not necessarily increase CPU throughput. Consider a process pool, native extensions that release the GIL, or separating workloads.
- **Mixed workload:** a request both waits on I/O and parses/computes. Measure each phase and prevent long CPU work from consuming all workers serving I/O.

There is no universal formula "workers = cores × multiplier". Start with a moderate worker count, measure CPU, context switches, queue wait, service time, memory, and tail latency, and tune from there.

## 11. One pool or multiple pools?

If all work shares a single queue, slow requests can occupy workers and force fast requests to wait. This is a form of application-layer head-of-line blocking.

You can separate pools by work type:

- Pool for socket reception/reading.
- Pool for CPU processing or payload decoding.
- Pool for external service/database calls.
- Pool for background logging or storage.

Separating pools bounds resources per work type, but it also introduces extra queues and handoff mechanisms. If a downstream pool fills up, the upstream producer still needs backpressure or an overload policy; otherwise, queues between pools merely relocate where work accumulates.

Do not create a dedicated thread pool for every tiny function. Queue handoff, context switching, and synchronization overhead can outweigh the work performed.

## 12. Backpressure vs. flow control and congestion control

Three related mechanisms protect different resources:

| Mechanism | Scope | What does it regulate? |
|---|---|---|
| Application backpressure | Inside the application | Producer generates work items at the rate consumers can handle |
| TCP flow control | TCP between two endpoints | Sender does not exceed the peer's receive window |
| TCP congestion control | TCP and the network path | Sender adjusts rate based on network congestion signals |

A bounded queue in the server is application-layer backpressure. The TCP receive window does not know whether the application's internal queue is full, unless the application reads the socket slowly so the kernel receive buffer fills and the advertised window shrinks. Congestion control reacts to network conditions and does not directly regulate the worker count inside a process.

UDP has no TCP receive window. If a UDP receiver reads the socket slowly, the kernel receive buffer can fill and datagrams get dropped before the application sees them. A full application queue is a different drop point and needs separate metrics to distinguish.

## 13. Queue capacity and latency

A large queue can increase the wait time before a worker begins processing. Suppose each worker processes a request in 20 ms on average. With 4 workers, approximate theoretical capacity is 200 requests/second if work is uniform with no overhead. If 80 requests are queued, they may have to wait through multiple processing rounds before starting; requests at the tail of the queue may miss their deadlines before execution even begins.

Therefore, queue capacity should be tied to deadlines:

- Interactive requests needing a response within 100 ms should not sit in a queue for several seconds.
- Newer state datagrams can supersede older ones; keeping thousands of stale states is usually unhelpful.
- Batch jobs can tolerate longer queues if storage and completion-time limits are bounded.
- Transactions requiring reliability should be durably persisted or acknowledged with clear semantics, not held only in an in-memory RAM queue.

A bounded queue caps the item count, but it does not by itself guarantee bounded wait time if processing time is unbounded. Timeouts/deadlines are needed on both queue wait and handlers.

## 14. Practical overload policies

### Block with timeout

The producer waits briefly for space in the queue. If space opens, it enqueues; if the timeout expires, it rejects/drops. This is a balanced choice when you want backpressure without stalling the producer indefinitely.

### Reject and TCP response

With TCP, the server can close accepted connections when the queue is full. If the protocol already has framing and the state permits, the server can send an overload message before closing. Do not send arbitrary responses before confirming the client has sent a complete request or the protocol allows it.

### Drop UDP datagrams

With UDP, dropping new datagrams when the queue is full is a simple option for telemetry or replaceable snapshots. Increment a drop counter and monitor the drop rate; do not generate large responses for every dropped datagram.

### Drop oldest or coalesce

For keyed state updates, store only the latest value per client/entity instead of queuing every update. For example, if a worker has not yet processed player A's position, a new update can replace the old update. This reduces stale work but requires ensuring non-replaceable events are not lost.

### Priority-based load shedding

Under overload, keep important requests and drop low-priority requests. Classification must rely on authenticated permissions and application semantics, not unverified priority labels self-declared by clients.

## 15. Graceful shutdown and worker error handling

A pool needs a clear shutdown sequence:

1. Stop accepting new work.
2. Decide whether to drain the current queue or cancel unstarted items.
3. Allow workers to complete in-flight work within a deadline.
4. Send stop signals (sentinels) or use the pool's shutdown mechanism.
5. Join workers and verify threads have exited.
6. Close sockets, database connections, and shared resources.

In the `queue.Queue` pattern, a sentinel is typically a special value like `None`. With N workers, send N sentinels so each worker can receive one stop signal. Every sentinel pulled from the queue must also call `task_done()` for `join()` to complete.

If the queue is full when trying to send sentinels, wait for the queue to drain or use another shutdown strategy. Never omit `task_done()` or call `join()` without a path for workers to keep processing; otherwise shutdown can deadlock.

Workers should catch errors at work-item boundaries so one failing request does not unexpectedly kill the thread. However, do not swallow every exception; log errors, increment metrics, and distinguish recoverable errors from errors indicating the process is in an unsafe state.

## 16. Avoiding holding socket resources in the queue too long

With TCP, a queue holding accepted sockets keeps a file descriptor and kernel socket object per waiting connection. If the queue fills or workers process slowly, waiting socket counts grow. Enforce queue limits, read timeouts, and rejection policies.

With UDP, the queue typically holds byte payloads and peer addresses. This avoids holding a separate socket per sender, but payloads still consume memory. Cap datagram size, queue capacity, and payload copies created during parsing.

Do not place large objects or references to entire sessions into the queue if workers only need a few small fields. Work items should contain the minimum data required for processing.

## 17. Observability and metrics for a thread pool

Measuring only thread count is insufficient. A pool can have enough threads while queue wait is high, or workers may be stuck on an external dependency.

Metrics to consider:

| Metric | Meaning | Signs to watch for |
|---|---|---|
| Active workers | Number of workers currently processing | Constantly at max may indicate pool saturation |
| Queue depth | Number of waiting work items | Continuous growth shows producer outpacing consumers |
| Queue wait time | Time from enqueue to worker start | High P95/P99 shows latency accumulating before processing |
| Service time | Time a worker spends processing one item | Increases may indicate slow dependencies or CPU |
| Rejected/dropped | Number of items not admitted | Increases signal overload or overly tight configuration |
| Completed rate | Items finished per second | Compare with arrival rate to see if backlog is shrinking |
| Worker errors | Processing errors by type | Spikes can trigger retries and generate extra load |
| Shutdown duration | Time taken to stop the pool | Unusually long duration may indicate handlers lack deadlines |

Track percentile latency (P50/P95/P99), not just averages. A small number of requests waiting very long can be hidden by a low average.

### Structured logging

Work-item logs should include request ID or connection ID, peer, enqueue time, worker start time, outcome, and reject/drop reason. Avoid logging full sensitive payloads. With UDP, sequence numbers help correlate application-layer loss; with TCP, log connection lifecycles and request framing.

## 18. Common design mistakes

- **Spawning a new thread per request:** thread count grows with load, easily exhausting memory and overloading the scheduler.
- **Using an unbounded queue:** overload turns into unbounded memory growth and latency.
- **Increasing queue size to fix throughput:** a larger queue only delays filling up; it does not raise service capacity.
- **Blocking the accept loop too long:** the server stops accepting new connections and the listen backlog can fill.
- **Dropping UDP without metrics:** the application loses data without knowing the internal queue is the drop point.
- **Keeping sockets on failed enqueue:** accepted connections leak FDs.
- **Missing `task_done()`:** `queue.join()` can block forever.
- **Sending too few sentinels:** some workers never exit.
- **Missing handler deadlines:** shutdown and queue wait can stall on non-terminating tasks.
- **Sharing one pool for long CPU work and short I/O:** CPU work can occupy all workers and starve interactive requests.
- **Treating a bounded queue as congestion control:** internal queues do not regulate network load or the TCP congestion window.
- **Retrying on overload without backoff:** retry storms fill the queue even faster.

## 19. Lab exercises

1. **Create a bounded pool:** run the sample TCP server with 2 workers and queue capacity 4. Open multiple clients, keep several connections idle, and observe when the server starts rejecting.
2. **Compare queue capacities:** test capacities 4, 16, and 64 under the same load. Record queue wait, P95 latency, memory, and rejected connection count.
3. **Test backpressure:** replace `put(timeout=...)` with blocking `put()`. Observe the accept loop and listen backlog when the queue is full. Restore the timeout afterward.
4. **UDP bounded queue:** run the sample receiver with artificially slow workers in a controlled way. Increase the datagram rate in the lab and observe the application queue drop counter.
5. **Test drop policies:** compare drop-newest with coalesce latest-state for update messages carrying sequence numbers. Identify which policy suits snapshots and which must not be used for transactions.
6. **Measure worker counts:** test 1, 2, 4, and 8 workers for an I/O-bound workload in the lab. Compare throughput, CPU, queue depth, and P95 latency.
7. **Test shutdown:** send Ctrl+C while clients are active. Observe queue drain, sentinels, and worker joins. Add a non-terminating handler to see why timeouts/deadlines are needed.
8. **Read metrics:** record arrival rate, completion rate, queue depth, rejected count, and service time. Identify cases where the queue grows continuously even with constant worker count.

Only generate load on machines or networks you control. Use small client counts and bitrates, set timeouts, and stop tests once sufficient data is collected; do not intentionally exhaust resources on user-facing services.

## 20. Mastery check

Before moving on to the next concurrency/I/O topic, answer these questions for yourself:

- [ ] How do producer, work queue, and workers fit together in a thread pool?
- [ ] How does worker count differ from queue capacity?
- [ ] Why is an unbounded queue dangerous when the arrival rate exceeds the service rate?
- [ ] At what point does a bounded queue apply backpressure?
- [ ] When the queue is full, what types of data suit blocking, rejecting, dropping, and coalescing?
- [ ] Why do TCP accept loops and UDP receive loops need different overload policies?
- [ ] How does Little's Law help estimate average queue size?
- [ ] Why does increasing queue size not solve sustained overload?
- [ ] How does thread pool suitability differ between I/O-bound and CPU-bound work?
- [ ] Why does `ThreadPoolExecutor(max_workers=N)` not guarantee a bounded submission queue?
- [ ] How do `task_done()`, `join()`, and sentinels coordinate during shutdown?
- [ ] Which metrics distinguish worker saturation from slow dependencies?
- [ ] How does application backpressure differ from TCP flow control and congestion control?

You have mastered this topic when you can design a pool with bounded workers and queues, pick overload policies matching data semantics, shut down the pool safely, and use metrics to tell when a server needs load shedding or more processing capacity.

## Key terms to remember

| Term | Meaning |
|---|---|
| Thread pool | A bounded group of threads used to execute multiple work items |
| Worker | A thread that pulls work items from the queue and processes them |
| Producer | Component that creates and puts work items into the queue |
| Work queue | Storage for tasks waiting for a worker |
| Bounded queue | A queue with a defined maximum capacity |
| Backpressure | Mechanism that slows down producers when consumers cannot keep up |
| Queue depth | Number of work items currently waiting in the queue |
| Queue wait time | Time an item spends in the queue before being processed |
| Service time | Time a worker takes to execute a work item |
| Load shedding | Proactively dropping work when the system is overloaded |
| Coalescing | Merging multiple replaceable updates into the latest state |
| Little's Law | Average relationship L = λW between item count, arrival rate, and time in the system |
| Sentinel | Special value telling a worker to exit its loop |
| Graceful shutdown | Stopping new work intake, draining/closing existing work, and terminating workers orderly |
| `queue.Full` | Python exception raised when adding to a full bounded queue without waiting |
| `task_done()` | Signals an item has finished processing to balance the queue counter |
| `queue.join()` | Waits until all items have been marked done |
