# The Thread-per-Connection Model and Scalability Limits

## 1. What Is the Thread-per-Connection Model?

A network server often has to serve many clients concurrently. Each client opens a TCP connection, sends requests, waits for responses, and may keep the connection open for multiple exchanges. A straightforward implementation spawns a dedicated execution thread for each connection. This model is commonly called **thread-per-connection**.

The server's main thread listens on a network port and accepts new connections. Whenever `accept()` returns a socket, the server creates a worker thread to handle that socket. The worker can use blocking APIs such as `recv()`, `read()`, or `write()`; while waiting for data, the thread is blocked and the operating system can schedule other threads to run.

Conceptual diagram:

```text
                    Server
                       |
                 accept() loop
                       |
          +------------+------------+
          |            |            |
          v            v            v
       Socket A     Socket B     Socket C
          |            |            |
          v            v            v
       Thread A     Thread B     Thread C
          |            |            |
       handle A     handle B     handle C
          |            |            |
       blocking     blocking     blocking
      read/write   read/write   read/write
```

Each worker typically manages the lifecycle of one connection: reading data, parsing requests, invoking business logic, sending responses, and closing the socket when the session ends. This organization is easy to understand because the processing flow for a single client can be written sequentially like an ordinary program.

However, the number of concurrent connections also becomes roughly the number of threads. As the number of clients grows, the server must manage many thread stacks, kernel structures, sockets, buffers, and application states. This is the primary limitation of the model.

## 2. Execution Flow of a Thread-per-Connection Server

### 2.1. Accept Loop and Worker Creation

The main thread typically performs these steps:

1. Create a listening socket and bind it to an address/port.
2. Call `listen()` to begin accepting connections.
3. Loop calling `accept()`; this operation usually waits when no connection is ready to be accepted.
4. When a client arrives, receive the new socket representing that connection.
5. Create a worker thread and transfer ownership of the socket to the worker.
6. The worker handles the protocol until the connection closes or an error occurs.

The listening socket and connected sockets have distinct roles. The listening socket continues waiting for new connections; each successful `accept()` creates a separate socket for communicating with one client. A worker handling an accepted socket does not prevent subsequent clients from being accepted, provided the accept thread keeps running.

### 2.2. Simple Java Example

This snippet illustrates the idea of creating a platform thread per connection:

```java
import java.io.IOException;
import java.net.ServerSocket;
import java.net.Socket;

public final class ThreadPerConnectionServer {
    public static void main(String[] args) throws IOException {
        try (ServerSocket server = new ServerSocket(8080)) {
            while (!server.isClosed()) {
                Socket client = server.accept();

                Thread worker = new Thread(() -> {
                    try (Socket connection = client) {
                        connection.setSoTimeout(15_000);
                        handleClient(connection);
                    } catch (IOException e) {
                        System.err.println("Connection failed: " + e);
                    }
                });

                worker.start();
            }
        }
    }

    private static void handleClient(Socket client) throws IOException {
        // Read requests per protocol framing,
        // process business logic, and send responses.
    }
}
```

This example intentionally keeps protocol handling skeletal. In a real program, you need to define framing, request size limits, read/write timeouts, error handling, logging, graceful shutdown, and connection limit policies. Each worker must also ensure the socket is closed upon completion.

The snippet spawns threads without bounds. It works to illustrate the model, but if clients open many connections, the server can spawn threads faster than resources permit. Never deploy this prototype to a high-load environment without admission control and monitoring.

### 2.3. Thread-per-Connection vs. Thread-per-Request

Two models are easily confused:

- **Thread-per-connection:** a worker is bound to a connection for most of the connection's lifetime. With HTTP keep-alive or another protocol holding sockets open, the worker may persist even while the client is idle.
- **Thread-per-request:** each request is dispatched to a worker; connections may be managed separately or reused across multiple requests.

With protocols carrying multiple requests over one connection, thread-per-connection can process requests sequentially in the same worker. Thread-per-request can allow more independent processing, but requires managing response ordering, session state, and synchronization on the shared connection.

A server using a thread pool is not necessarily thread-per-connection. A pool has a bounded number of workers and distributes tasks; a worker may process one request and return to the pool, or hold a connection long-term if the protocol is designed that way. Look at the unit of work owned by the worker.

## 3. Why Is This Model Easy to Program?

### 3.1. Sequential Control Flow

Inside a worker, processing logic can be written in natural order:

1. Read header.
2. Read payload.
3. Validate authentication info.
4. Call business service.
5. Write response.
6. Wait for the next request or close the connection.

Programmers can use local variables and a dedicated call stack for each connection. There is no need to manually manage a single state machine for thousands of sockets as in a pure event loop.

### 3.2. Blocking I/O Is Logically Simple

When a worker calls `read()` or `recv()` on a blocking socket and no data is available yet, the call waits. When data arrives, the worker resumes right after the waiting statement. Code is easy to read, and exceptions can be handled with the language's standard mechanisms.

A blocked thread does not continuously occupy a CPU core while waiting. The operating system puts the thread into a sleeping/waiting state and can run other threads. Costs still remain in memory, thread management structures, sockets, and wakeup/scheduling overhead when I/O becomes ready.

### 3.3. Per-Connection State Isolation

Each worker has its own stack and local variables. This makes it easy to store protocol state for a client without placing everything into a shared state-machine structure.

However, workers often share caches, connection pools, counters, configuration, and business data. Those shared areas still require synchronization via mutexes, locks, atomics, or suitable mechanisms. Thread-per-connection does not automatically eliminate race conditions.

## 4. Key Scalability Limits

### 4.1. Per-Thread Memory

Each OS thread requires kernel management structures and a stack region for call frames, local variables, return addresses, and execution state. With N connections, the model may require roughly N threads, so thread overhead grows with connection count.

A stack typically has a reserved size, and only a fraction of pages are committed or touched during execution, depending on the operating system and runtime. Therefore, you should not multiply the thread count by the configured stack size and treat the result as actual guaranteed RAM usage. Nonetheless, reservations still consume virtual address space, and each thread incurs costs for structures, guard pages, kernel stacks, or metadata depending on the platform.

Beyond the stack, each connection may hold:

- Sockets and kernel management structures.
- TCP send/receive buffers; actual sizes can vary with the operating system and autotuning algorithms.
- TLS state if using HTTPS or encrypted protocols.
- Application buffers, parser state, and session data.
- Timers, deadlines, statistics, and related objects.

Thus, total memory grows with both connection count and per-connection state. Even an idle connection can retain a worker thread and all these resources.

### 4.2. Scheduling and Context Switching

The operating system must track runnable, blocked, and sleeping thread states. When many threads are runnable, the scheduler must allocate CPU time, save and restore state, maintain scheduling structures, and perform context switches.

Two cases must be distinguished:

- Many threads waiting on I/O: they do not continuously burn CPU like busy-loop threads, yet they still consume resources and incur wakeup overhead.
- Many threads runnable simultaneously: they contend for CPU. If runnable threads far exceed available cores, the scheduler must preempt and rotate more frequently, increasing overhead and potentially degrading cache locality.

Therefore, "having many threads" does not automatically mean the CPU is overloaded. The impact depends on how many threads are actually runnable, wakeup frequency, processing duration, and resource contention.

### 4.3. Thread Creation and Teardown

Creating and terminating threads incurs costs for allocation, stack initialization, runtime/kernel registration, and resource cleanup. If connections arrive and depart at a high rate, spawning a new thread per connection can become a substantial cost.

Some runtimes reuse workers via a thread pool; some support lightweight/virtual threads to reduce per-task overhead. However, thread pools and virtual threads are different implementation choices; do not assume they share identical limits or semantics.

### 4.4. File Descriptor and Socket Limits

Each accepted TCP connection typically needs a socket handle or file descriptor in the process. Processes and operating systems impose limits on descriptors, sockets, and network resources.

On Linux, limits may involve `RLIMIT_NOFILE`, system-wide file descriptor limits, and other resource caps. On Windows, handles and sockets are likewise subject to system and resource limits. Raising configuration limits does not create more RAM, CPU, or bandwidth; it only lifts one specific cap.

Also distinguish established inbound connections from the ephemeral port range of outbound connections. A server can accept many connections on the same listening address/port because each connection is distinguished by the two-ended address/port tuple and protocol. Ephemeral ports are typically a more prominent concern for large numbers of outbound connections from the same source address to the same destination, depending on network topology and NAT.

### 4.5. Accept Queue and Connection Acceptance Capacity

When clients connect faster than the server can accept and process them, incoming connections can wait in the TCP/listening socket queue. The backlog parameter and kernel limits affect the ability to absorb connection bursts.

Backlog is not a limit on total established connections. It primarily relates to connections waiting to be accepted or in handshake states, with details depending on the operating system. If the accept loop is blocked by heavy work or slow thread creation, the queue can fill up and clients experience timeouts or connection errors.

A common design keeps the accept loop short: accept the socket, perform basic checks, enforce limits, and hand off processing to an appropriate worker.

### 4.6. Slow Clients and Idle Connections

A client can open a connection yet send data very slowly, send headers byte by byte, or keep a connection inactive for a long time. With thread-per-connection, the corresponding worker may remain stuck in a blocking read the entire time.

This is a significant risk for public-facing servers. A small number of slow clients can tie up many workers while producing little useful work. Mitigations include:

- Read and write timeouts.
- Overall deadlines for a request or protocol phase.
- Time limits for receiving headers and body.
- Payload size limits.
- Connection limits per IP or identity where appropriate.
- Rate limiting and early rejection mechanisms.
- Tracking idle connections and closing sessions that violate policy.

Per-operation read timeouts are not always equivalent to a full-request deadline. A client can send one byte just before each timeout to keep the connection alive; an overall deadline bounds the maximum duration of the entire phase.

### 4.7. Lock Contention and Shared Resources

When many workers concurrently access caches, session structures, counters, or connection pools, locks can become bottlenecks. One worker holding a lock too long can stall many others, even though they are handling completely different connections.

Avoid holding locks while waiting on I/O or calling remote services. Contention can be reduced through sharding, appropriate data structures, shrinking critical sections, or offloading operations to queues.

## 5. Relationship Between Connections, Arrival Rate, and Lifetime

Concurrent connections do not depend solely on requests per second. When connections are long-lived, the connection count can be large even if each client sends little data.

By Little's Law, in steady state:

\[
L = \lambda W
\]

Where:

- L is the average number of items or tasks in the system.
- \(\lambda\) is the average arrival rate.
- W is the average time an item stays in the system.

If a server sustains an average of 2,000 new connections per second and each connection lasts an average of 10 seconds, the average concurrent connections can be around 20,000, assuming steady state and quantities measured over the same scope.

With thread-per-connection, this figure is close to the number of worker threads that must be maintained. If keep-alive connections live long while spending most of their time idle, workers persist even when processing no requests.

Measure all of the following:

- New connection open rate.
- Connection lifetime.
- Concurrent connection count.
- Requests per connection.
- Processing time vs. I/O wait time.
- Proportion of idle connections or slow clients.

You cannot infer the required thread count from requests/second alone without knowing connection lifetimes and reuse patterns.

## 6. Limits by Workload Type

### 6.1. I/O-Bound Workloads

With I/O-bound workloads, workers spend much of their time waiting on networks, disks, or other services. Thread-per-connection keeps handler code simple and lets many workers wait independently.

However, if there are tens of thousands of long-lived connections, dedicating an OS thread to each connection can make memory and thread-management costs substantial. Idle clients still hold workers; large thread counts can increase startup, teardown, and resource pressure.

### 6.2. CPU-Bound Workloads

With CPU-bound workloads, workers perform heavy computation with little I/O waiting. Having far more runnable threads than CPU cores typically does not increase throughput; they merely compete for CPU time and increase context switching.

A thread pool with a worker count close to CPU capacity is usually better suited for computation. Network send/receive steps can be separated from heavy CPU processing so connection workers are not tied up during long computations.

### 6.3. Mixed Workloads

Many servers both wait on I/O and execute CPU work. If a thread-per-connection worker both holds a socket and performs heavy computation, other connections still have their own workers, but the number of runnable threads can climb high.

A common architecture is:

- An I/O layer accepts connections and reads/writes data.
- A bounded worker pool handles CPU-bound tasks.
- A bounded queue connects the two layers.
- Results are routed back to the original connection or request.
- Timeouts and cancellation prevent holding resources after the client has left.

## 7. Alternative and Complementary Approaches

### 7.1. Thread Pools

A thread pool pre-creates a bounded number of workers and reuses them across many tasks. When work arrives, a task is placed in a queue; an idle worker picks up the next task.

Advantages:

- Bounds worker thread count and continuous creation/destruction overhead.
- Reuses workers, reducing overhead for short tasks.
- Controls parallelism according to CPU and resources.
- Simplifies queuing, concurrency limits, and backpressure.

Limitations:

- If a worker blocks on a long-lived connection, it cannot handle other tasks while waiting.
- Unbounded queues can accumulate work and drive up latency.
- Requires handling fairness, timeouts, cancellation, and worker errors.
- Too small a pool yields low throughput; too large a pool reintroduces oversubscription.

A thread pool fits well when units of work have bounded duration, such as individual requests or background tasks. A small pool used to dedicate a worker per long-lived connection can still exhaust workers when connections exceed pool size.

### 7.2. Event-Driven I/O

The event-driven model uses one or more event loops to monitor many sockets. Sockets are usually placed in non-blocking mode. The event loop waits for the operating system to notify which sockets can be read/written or which I/O requests have completed, then processes the ready work.

Common APIs:

- `select()` and `poll()`: monitor descriptor sets.
- `epoll` on Linux: tracks events across many descriptors via registration.
- `kqueue` on BSD/macOS: event interface for sockets and other sources.
- I/O completion ports (IOCP) on Windows: I/O completion notification model.
- `io_uring` on Linux: submission/completion queue interface for various async operations.

Event-driven servers can manage many connections with fewer OS threads because one event loop serves many sockets. However, it requires explicit state-machine design, handling partial reads/writes, cancellation, backpressure, and asynchronous error handling.

An event loop does not have to be a single thread for the entire server. A server can run multiple event loops across multiple cores, with each loop owning a subset of connections.

### 7.3. Asynchronous I/O and async/await

Asynchronous I/O lets a program initiate an operation and continue other work before the result is ready. When the operation finishes, the runtime or operating system notifies the program to resume.

`async/await` syntax makes logic flow easier to read, though it does not mean every async function maps to an OS thread. A runtime can save coroutine/task state and multiplex many tasks onto a pool of worker threads.

Truly asynchronous I/O requires support from the runtime, operating system, or an underlying mechanism. Calling a blocking function directly inside an event loop can still stall the event loop and delay many other connections.

### 7.4. Lightweight Threads, Virtual Threads, and Goroutines

Some runtimes provide execution units lighter than OS threads:

- Java virtual threads are scheduled by the runtime onto a smaller number of platform threads in many cases.
- Go goroutines are lightweight execution units multiplexed onto OS threads by the runtime.
- Coroutines in many languages save continuation state and yield when awaiting asynchronously.

These models allow writing near-sequential code while reducing the number of OS threads required. However, blocking native calls, long locks, pinning, or CPU-bound tasks can still impair multiplexing; understand the behavior of the runtime in use.

### 7.5. Hybrid Architectures

A server can combine approaches:

- An event loop or async runtime manages sockets and connections.
- A bounded worker pool handles CPU-bound computation.
- Bounded queues pass tasks between the two layers.
- Dedicated blocking workers handle legacy libraries or operations without async support.
- Connection limits, deadlines, and backpressure span end to end.

Hybrid architectures use the right model for each kind of work. In return, they require clear management of context, cancellation, and asynchronous results.

## 8. Model Comparison Table

| Criterion | Thread-per-connection | Thread pool / thread-per-request | Event-driven / async |
|---|---|---|---|
| Execution unit | One worker bound to each connection | Reusable workers for tasks | Event loop or task/coroutine |
| How I/O waits | Usually blocking | Blocking or async depending on design | Usually non-blocking or completion-based |
| OS thread count | Grows roughly with connections | Bounded by pool size | Can be much smaller than connection count |
| Code simplicity | Easy sequential style | Relatively simple for bounded tasks | Requires managing state and callbacks/tasks |
| Idle connections | Still holds a worker | May not hold a worker if connection state is separated | Can keep state without dedicating an OS thread |
| CPU-bound load | Easy to oversubscribe if many workers are runnable | Easy to bound parallelism | Often needs a separate worker pool |
| Main risks | Thread/memory exhaustion, slow clients | Pool starvation, queue growth | Blocking the event loop, complex state/cancellation |
| Best suited for | Moderate scale, blocking protocols, bounded connection lifetimes | Bounded-duration tasks needing controlled parallelism | High concurrent connections, heavy I/O waiting |

There is no fixed connection threshold where thread-per-connection is guaranteed to fail. Actual capacity depends on the runtime, stack configuration, RAM, OS limits, workload, connection lifetime, and latency requirements. Benchmark in a production-like environment instead of choosing an architecture based on a generic rule of thumb.

## 9. Backpressure and Overload Control

### 9.1. Why Is Backpressure Needed?

If a server accepts connections rapidly while workers or downstream services process slowly, the number of workers and pending requests can grow unboundedly. The server then holds more sockets, threads, buffers, and state without increasing completion throughput.

**Backpressure** is the mechanism of slowing down, limiting, or rejecting work when downstream layers cannot accept more. In thread-per-connection, measures can include:

- Limiting concurrent connections.
- Limiting active workers.
- Using a semaphore or admission controller before creating threads.
- Rejecting new connections or closing early when thresholds are exceeded.
- Bounding task queues and in-flight requests per connection.
- Rate limiting by IP, tenant, or identity.
- Using timeouts and deadlines to reclaim resources held too long.

### 9.2. Why Are Unbounded Queues Dangerous?

If every connection is accepted and pushed into an unbounded queue, the server merely shifts overload from the socket layer to the queue layer. Wait times rise, memory fills up, and users receive delayed responses.

Bounded queues push pressure back onto the producer or client. When full, the system can reject, throttle, or apply priority policies. This is usually far easier to control than continuing to accept work until resources are exhausted.

### 9.3. Per-Layer Limits

A system can set separate limits for:

- Accepted TCP connections.
- Connections currently performing TLS handshakes.
- Requests reading their bodies.
- Requests executing business logic.
- CPU tasks in the worker pool.
- Connections to databases or downstream dependencies.
- Response queues waiting to write to sockets.

Limits must be coordinated. For example, allowing 50,000 connections but only 100 concurrent requests can fit keep-alive connections; however, if each request ties up a worker thread for the entire connection lifetime, the worker limit becomes the bottleneck.

## 10. Rough Capacity Calculation Example

Suppose a server has 8 CPU cores, receives 1,000 new connections per second, and each connection lasts an average of 20 seconds. By Little's Law, the average concurrent connections can be roughly:

\[
L = 1.000 \times 20 = 20.000
\]

With thread-per-connection, the server may need around 20,000 worker threads in steady state if every connection holds a thread. This figure does not yet account for traffic spikes, connections mid-handshake, internal connections, or background threads.

If each worker keeps an average of 32 KiB of actually touched stack memory plus 20 KiB of application state, that portion of memory alone is roughly:

\[
20.000 \times (32 + 20)\text{ KiB}
\approx 1.016\text{ MiB}
\]

This is only an illustrative calculation under specific assumptions, not a total RAM estimate for a runtime. You must still account for kernel structures, reserved stack space, socket buffers, TLS state, heap, caches, allocators, and other components. Stack reservation also does not mean the entire reserved region consumes physical RAM.

If the server uses an event loop with 8 loop threads, the number of OS threads managing sockets can be substantially lower, yet each connection still requires state, buffers, and kernel resources. Event-driven designs reduce thread-per-connection overhead; they do not make connections free.

## 11. Measuring and Identifying Bottlenecks

When inspecting a thread-per-connection server, measure metrics across application, runtime, and OS layers:

| Category | Metrics to Track | Meaning |
|---|---|---|
| Connections | Active, idle, new connections/s, connection duration | Understand connection scale and lifecycle |
| Threads | Thread count, runnable/blocked, thread creation rate | Detect thread growth and CPU contention |
| CPU | User/system CPU, context switches, run queue | Distinguish compute load from scheduling overhead |
| Memory | RSS, virtual size, stack usage, heap, socket memory | Detect per-connection cost and leaks |
| Socket/OS | File descriptor usage, accept queue, retransmission, socket errors | Find kernel or network limits |
| Latency | p50/p95/p99, time-to-first-byte, request duration | Detect tail latency and slow clients |
| Overload | Queue depth, rejected connections, timeout, rate-limit count | Evaluate backpressure |

Example interpretations:

- Thread count grows alongside active connections while most threads are blocked: the model is holding many workers for waiting connections.
- High CPU, many runnable threads, and rising context switches: possible oversubscription or contention.
- RSS grows nearly linearly with active connections: examine touched stack, socket buffers, and application state.
- p99 climbs while queue depth rises: consumers or dependencies may not be keeping up.
- Accept queue fills and connection timeouts increase: the accept loop or connection handling capacity may be the bottleneck.

Never conclude from a single metric alone. For example, many blocked threads can be normal in an I/O-bound server; correlate connection count, memory pressure, latency, and completion rate.

## 12. Common Design Mistakes

### 12.1. Unbounded Thread Creation

Spawning a thread for every incoming connection without limits. Under a traffic spike, the server can exhaust memory or hit thread limits before it has a chance to fail gracefully.

The solution is to limit connections/workers, reject early under overload, use pools, or pick an appropriate multiplexing model.

### 12.2. Omitting Client Timeouts

A client can hold a worker forever by failing to send a complete request or failing to read the response. Per-phase timeouts, overall deadlines, size limits, and idle policies are essential.

### 12.3. Holding Locks During Blocking I/O

If a worker acquires a mutex and then calls `read()` or waits on a remote service, other workers needing that mutex are blocked even though they have nothing to do with the waiting socket. Prepare data under the lock, release the lock before waiting on I/O, and update state afterward in a short critical section.

### 12.4. Unbounded CPU Work

A request may trigger compression, encryption, complex queries, or image processing. If all connection workers run heavy computations concurrently, CPU can become oversubscribed and other I/O operations slow down too. Offloading CPU work to a bounded pool controls parallelism.

### 12.5. Improper Socket Closure Lifecycle

If a worker exits without closing its socket, descriptors and buffers can leak. Conversely, closing a socket while another task is still using it can cause errors or data loss. Socket ownership and closure points must be clearly defined, especially when passing sockets across threads or async tasks.

### 12.6. Assuming One Connection Equals One Request

With HTTP keep-alive or persistent protocols, one connection can carry many requests. Workers must frame messages properly and manage state across multiple requests. If the protocol allows pipelining or parallel execution over one connection, response ordering and socket write synchronization must be defined.

## 13. When Should You Use Thread-per-Connection?

This model is typically suitable when:

- Concurrent connections are moderate and predictable.
- Connections have bounded lifetimes and do not hold idle workers for long periods.
- The protocol uses blocking I/O and sequential processing reduces complexity.
- Each connection maintains isolated state with relatively light logic.
- The runtime and operating system have sufficient thread resources.
- Connection limits, timeouts, monitoring, and overload policies are in place.

Consider another model when:

- There are very many concurrent connections, mostly idle or waiting on the network.
- Clients can hold connections open long-term or send data very slowly.
- Stack costs, thread metadata, and OS limits become bottlenecks.
- The system needs strict bounds on CPU-bound worker concurrency.
- The runtime already provides an event loop, async I/O, or suitable lightweight threads.

A practical path is to start with thread-per-connection to keep code simple, measure real load, and move selected layers to thread pools or event-driven I/O when operational metrics reveal limits. Neither adopt a complex architecture purely for a rumored connection number, nor stick with a simple model once metrics show it has hit its ceiling.

## 14. Connection to Computer Systems Foundations

The thread-per-connection model demonstrates how multiple foundational components interact:

- **Processes and threads:** each connection has its own worker, stack, scheduling state, and lifecycle.
- **Operating systems:** the scheduler manages runnable/blocked threads; the socket API and kernel buffers coordinate I/O.
- **CPU:** core count bounds CPU-bound parallelism; context switches and cache locality affect performance.
- **Memory:** stacks, heaps, socket buffers, and TLS state create per-connection cost.
- **Networking:** TCP keep-alive, timeouts, retransmissions, and connection lifetimes affect how many workers must be retained.
- **Synchronization:** lock contention and race conditions arise when workers share data.
- **Virtualization/containers:** CPU, RAM, file descriptor, and PID/thread limits inside containers may be lower than host limits.
- **System observability:** metrics for threads, connections, queues, latency, and memory pinpoint bottlenecks before changing architecture.

When evaluating a server, start with these questions: what resources does each connection hold over its lifetime, how many connections exist concurrently, how much time do workers spend waiting on I/O versus running CPU, and what happens when clients are slow or load spikes? Answering those tells you whether thread-per-connection remains appropriate or whether you need a thread pool, event loop, async runtime, or hybrid architecture.
