# Producer Blocking, Source Throttling, and In-Flight Task Limits

In a dataflow pipeline, incoming data rates can exceed the processing speed of downstream nodes. If the producer keeps emitting while the consumer cannot keep up, data accumulates in queues, batches, executors, or join state. Memory grows, latency stretches, and eventually the system may reject requests or exhaust resources.

Three throttling mechanisms are commonly combined:

- **Producer blocking:** the producer must wait when a buffer is full or downstream is not ready to accept more data.
- **Source rate control (rate limiting):** limits the rate at which data is created or emitted, e.g., at most 500 events per second.
- **In-flight / concurrency limit:** allows at most `N` tasks to be running or awaiting completion at one time.

These three mechanisms address three different dimensions. A bounded queue caps waiting data; a rate limit caps arrival rate; a concurrency limit caps work currently occupying resources. Relying on just one mechanism may not suffice to protect the entire pipeline.

This lesson belongs to the **Flow Control** chapter of the `DATAFLOW_PROGRAMMING` module. It focuses on keeping load within serving capacity using bounded queues, backpressure, rate limiting, semaphores, Reactive Streams, and policies for when sources cannot wait.

## 1. Why throttle the source?

Suppose a source emits 1,000 events/second, while a processing node completes only 700 events/second. Without throttling or dropping data, backlog grows on average at:

```text
backlog growth = arrival rate - service rate
               = 1,000 - 700
               = 300 events/second
```

With an initially empty queue of capacity 600 events, approximate time to fill is:

```text
time to fill = 600 / 300 = 2 seconds
```

This is a steady-rate model, excluding bursts, payload sizes, or other queues. It demonstrates that a finite queue only **absorbs rate differences for a limited duration**. If arrival rate continues to exceed processing rate, the queue will fill and the system must take action.

```mermaid
flowchart LR
    P["Producer<br/>1,000/s"] --> Q["Bounded queue<br/>capacity 600"]
    Q --> C["Consumer<br/>700/s"]
    Q -->|Full| B["Producer waits"]
    B -.->|"Flow control"| P
```

If the producer can wait, pressure propagates backward. If the producer cannot wait, another strategy is needed, such as a durable broker, writing to disk, downsampling, or rejecting new data.

## 2. Distinguishing the three throttling mechanisms

| Mechanism | What does it limit? | Example | Question to answer |
|---|---|---|---|
| **Producer blocking** | Amount of data waiting in a buffer | `queue.put(event)` waits when queue is full | Can the producer pause safely? |
| **Rate limiting** | Number of items emitted per unit of time | At most 500 requests/second | How fast is the source allowed to emit? |
| **Concurrency limiting** | Number of tasks running or awaiting completion | At most 32 in-flight requests | How much work may hold resources concurrently? |

For example, a service allows at most 500 requests/second and at most 40 requests concurrently in progress. These two limits are independent:

- If each request completes in 10 ms, 40 slots can sustain 500 requests/second.
- If latency rises to 500 ms, 40 slots become the throughput bottleneck before reaching 500 requests/second.
- If requests arrive in bursts, a rate limiter may permit a burst within a short window; the concurrency limit still protects simultaneous request count.

Do not confuse **worker count** with **in-flight limit**. Having 8 workers does not mean only 8 tasks exist; an executor may hold thousands more pending tasks in its queue. Conversely, a limit of 16 in-flight does not mean all 16 tasks are actively running; some may be waiting on workers or I/O.

## 3. Blocking the producer with a bounded queue

A bounded queue has a finite capacity. When full, a send operation can:

- Block the producer until the consumer drains some data.
- Wait up to a timeout and then return a failure result.
- Return `false` immediately so the application decides whether to retry, reject, or durably store.

With Java's `BlockingQueue`:

| API | Behavior when queue is full | Use when |
|---|---|---|
| `put(item)` | Blocks until space opens or thread is interrupted | The producer can wait |
| `offer(item)` | Returns `false` immediately if no space | You want to decide explicitly on overload |
| `offer(item, timeout, unit)` | Waits up to a deadline, then returns `false` | You want a clear deadline |
| `add(item)` | Throws an exception if unable to insert | Rarely suited for normal flow control |

```mermaid
sequenceDiagram
    participant P as Producer
    participant Q as Bounded queue
    participant C as Consumer
    P->>Q: put(event 1)
    Q-->>P: Accepted
    P->>Q: put(event 2)
    Q-->>P: Accepted
    Note over Q: Queue full
    P->>Q: put(event 3)
    Note over P: Producer waits
    C->>Q: take()
    Q-->>P: Space available
    Q-->>P: put(event 3) completes
```

When the producer is blocked, it stops adding backlog to that queue. However, check whether data is accumulating elsewhere: socket buffers, broker client queues, executors, callbacks, or upstream memory.

### 3.1. Java example: producer waiting for consumer

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class ProducerBlockingDemo {
    record Event(int id, boolean end) {
        static Event data(int id) {
            return new Event(id, false);
        }

        static Event stop() {
            return new Event(-1, true);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        // Queue holds at most 4 waiting events.
        BlockingQueue<Event> queue = new ArrayBlockingQueue<>(4);

        Thread producer = new Thread(() -> {
            try {
                for (int id = 1; id <= 12; id++) {
                    queue.put(Event.data(id));
                    System.out.println("Produced " + id);
                }
                queue.put(Event.stop());
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "producer");

        Thread consumer = new Thread(() -> {
            try {
                while (true) {
                    Event event = queue.take();
                    if (event.end()) {
                        break;
                    }
                    System.out.println("Consumed " + event.id());
                    Thread.sleep(150); // Simulate slow processing.
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
            }
        }, "consumer");

        producer.start();
        consumer.start();
        producer.join();
        consumer.join();
    }
}
```

Save as `ProducerBlockingDemo.java`, compile with `javac ProducerBlockingDemo.java`, and run `java ProducerBlockingDemo` (Java 17 or later). The interleaving of producer and consumer logs may differ on each run.

The queue never holds more than four waiting events. Once four items are queued, the producer must wait for the consumer to call `take()`. Memory also includes the event the producer is preparing and the event the consumer is processing; queue capacity is not the limit on total objects in the entire program.

### 3.2. When must you NOT block the producer?

Do not call `put()` or long blocking operations on a thread that is itself needed for downstream progress, such as:

- An event loop receiving and dispatching callbacks.
- A scheduler thread needed to fire timers or completions.
- A UI thread.
- The sole thread reading a socket if blocking it stops receiving signals required to drain the queue.
- A worker in a small pool when the consumer or queue-draining task also needs that same pool.

If you block the wrong coordination thread, the pipeline can stall. In those cases, use asynchronous demand, `offer` with a timeout, a durable queue, or admission control rather than blocking there.

## 4. Throttling the source with rate limiting

A rate limiter enforces an emission rate limit independent of current queue occupancy. For instance, a source may emit at most 100 events/second, or at most 10,000 requests per minute.

### 4.1. Fixed window

Divides time into fixed intervals, e.g., at most 100 requests per second. Simple to implement, but can allow boundary bursts: 100 requests right at the end of one second and 100 right at the start of the next.

### 4.2. Sliding window

Tracks request counts over the most recent sliding interval. Controls time-based limits more tightly, but requires storing timestamps or bucketed counters.

### 4.3. Token bucket

A token bucket has a maximum capacity of `B` tokens. Tokens replenish at rate `r` tokens/second. Each event requires one or more tokens; if insufficient tokens are available, the producer must wait or be rejected.

```mermaid
flowchart LR
    R["Refill<br/>r tokens/s"] --> T["Token bucket<br/>capacity B"]
    T --> D{"Tokens available?"}
    D -->|Yes| A["Allow emission"]
    D -->|No| W["Wait or reject"]
    A --> P["Producer"]
```

A token bucket permits bursts up to accumulated tokens while controlling the long-term average rate. For example, a bucket with capacity 20 and refill 10 tokens/second can allow a burst of 20 events when full, after which sustained rate is capped by the refill rate.

### 4.4. Leaky bucket

A leaky bucket processes work at a fixed or near-fixed output rate. Fast-arriving requests are queued; output is smoothed. If the queue is full, requests must wait or be rejected.

| Algorithm | Characteristics | Trade-offs |
|---|---|---|
| Fixed window | Simple, easy to count | Boundary bursts |
| Sliding window | More accurate limit over sliding interval | More state required |
| Token bucket | Allows bounded bursts, controls average rate | Must manage tokens and clock |
| Leaky bucket | Smooths output rate | Can increase queue wait time |

Rate limiters should sit at appropriate boundaries: per producer, tenant, API, partition, or event type. A single global limit can let one high-volume tenant exhaust quota for everyone else; per-tenant quotas isolate load but require managing total capacity.

## 5. Limiting in-flight tasks

A task can hold threads, memory, connections, or external service requests. Concurrency limits ensure at most `N` tasks are in-flight.

In Java, `Semaphore` is a straightforward mechanism:

- `acquire()` takes a permit; if none is available, the thread waits.
- `release()` returns the permit when the task finishes.
- The permit count defines how many tasks may be in-flight.

```mermaid
flowchart LR
    P["Task producer"] --> S["Semaphore<br/>N permits"]
    S -->|Permit| W["Worker / I/O"]
    W -->|Complete| S
    S -.->|"No permits left: wait"| P
```

Hold the permit for the entire duration the task occupies resources. If you submit to an executor and release the permit immediately, the limit covers only submission time rather than actual execution.

### 5.1. Java example: bounding in-flight tasks

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.Semaphore;

public class InFlightLimitDemo {
    static void process(int eventId) {
        try {
            Thread.sleep(100); // Simulate blocking I/O.
            System.out.println("Processed " + eventId);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Task interrupted", ex);
        }
    }

    public static void main(String[] args) throws InterruptedException {
        ExecutorService ioPool = Executors.newFixedThreadPool(8);
        Semaphore inFlight = new Semaphore(16);

        try {
            for (int id = 1; id <= 100; id++) {
                inFlight.acquire(); // Block producer when 16 tasks are in-flight.

                final int eventId = id;
                try {
                    CompletableFuture
                            .runAsync(() -> process(eventId), ioPool)
                            .whenComplete((ignored, error) -> {
                                if (error != null) {
                                    System.err.println(
                                            "Failed " + eventId + ": " + error);
                                }
                                inFlight.release();
                            });
                } catch (RejectedExecutionException rejected) {
                    // Release permit immediately if submission fails.
                    inFlight.release();
                    throw rejected;
                }
            }
        } finally {
            inFlight.acquire(16); // Wait for all permits to return.
            ioPool.shutdown();
        }
    }
}
```

Save as `InFlightLimitDemo.java`, run `javac InFlightLimitDemo.java` and `java InFlightLimitDemo` (Java 17 or later).

In this example, at most 16 tasks are submitted and not yet completed. Because the pool has only 8 workers, some tasks sit in the executor queue; the semaphore still bounds the total of running plus queued tasks. Without the semaphore, `newFixedThreadPool` could accumulate huge numbers of pending tasks in its queue.

The example calls `acquire()` on the submitting thread to demonstrate producer blocking. If the submitting thread is an event loop, that pattern is unsuitable; an asynchronous mechanism or separate dispatcher is needed. Real applications must handle interruption and shutdown explicitly, and ensure permits are not leaked if tasks are cancelled before completion callbacks run.

## 6. Using Little's Law to estimate concurrency

In a stable system, Little's Law states:

```text
L = λ × W
```

Where:

- `L`: average number of tasks in the system (in-flight).
- `λ`: actual throughput, tasks completed per second.
- `W`: average time a task spends in the system, in seconds.

For example, a service handles 200 requests/second and each takes an average of 0.25 seconds:

```text
L = 200 × 0.25 = 50 in-flight requests
```

If you want to keep in-flight capped at 40, the system cannot simultaneously sustain 200/s throughput and 250 ms latency in steady state. You must lower arrival rate, reduce latency, or add appropriate capacity.

This relation helps when sizing semaphore permits or concurrency limits. However, averages can hide tail latency; monitor P95/P99 and leave headroom for variance.

## 7. Combining bounded queues, rate limits, and concurrency limits

These three mechanisms belong at different boundaries:

```mermaid
flowchart LR
    S["External source"] --> R["Rate limiter"]
    R --> Q["Bounded input queue"]
    Q --> C["Concurrency limiter"]
    C --> W["Workers"]
    W --> D["Downstream"]
    D -.->|"Completion / demand"| C
    Q -.->|"Queue full"| R
    R -.->|"Reduce emission"| S
```

- **Rate limiter** controls how fast producers emit into the pipeline.
- **Bounded queue** absorbs bursts within a memory budget.
- **Concurrency limiter** protects downstream and occupied resources.
- **Completion/demand** indicates when additional work can be accepted.

Example configuration:

| Component | Sample limit | Purpose |
|---|---:|---|
| Rate limiter | 500 events/s | Keep average rate below source/sink allowance |
| Input queue | 1,000 events | Absorb short bursts |
| Worker pool | 8 workers | Limit concurrently executing tasks |
| In-flight semaphore | 16 tasks | Bound both running and waiting tasks |
| Downstream connection pool | 12 connections | Avoid exceeding DB/API capacity |

These numbers are examples only. If the semaphore permits 16 tasks while the connection pool has only 12 connections, some tasks will still wait for connections. You can align concurrency near downstream limits or use timeouts and a dedicated pool for acquiring connections.

**Do not stack multiple unbounded queues in sequence.** An executor queue, an HTTP client queue, and a broker buffer can all accumulate simultaneously. Compute a total budget and monitor data age at each boundary.

## 8. Reactive Streams: demand instead of blocking callbacks

Reactive Streams uses demand signals so consumers tell publishers how many items they can accept. In Java, `Flow.Subscription.request(n)` grants permission to receive up to `n` previously unrequested items.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Publisher
    S->>P: subscribe
    P->>S: onSubscribe(subscription)
    S->>P: request(2)
    P->>S: onNext(A)
    P->>S: onNext(B)
    Note over P: Demand exhausted
    S->>P: request(1)
    P->>S: onNext(C)
```

Unlike `queue.put()`, the subscriber does not block a thread waiting for space. It simply requests more when capacity is available. A compliant publisher must not emit `onNext` beyond remaining demand.

A subscriber processing items sequentially can request the next one after finishing:

```java
import java.util.concurrent.Flow;

public class OneAtATimeSubscriber
        implements Flow.Subscriber<String> {
    private Flow.Subscription subscription;

    @Override
    public void onSubscribe(Flow.Subscription subscription) {
        this.subscription = subscription;
        subscription.request(1);
    }

    @Override
    public void onNext(String item) {
        process(item);
        subscription.request(1);
    }

    private void process(String item) {
        System.out.println("Processed " + item);
    }

    @Override
    public void onError(Throwable error) {
        System.err.println("Stream failed: " + error.getMessage());
    }

    @Override
    public void onComplete() {
        System.out.println("Stream completed");
    }
}
```

This illustrates one-at-a-time demand. If `process(item)` blocks for long, `onNext` can tie up the emitting thread; in event-driven systems, offload work carefully and only request more when an execution slot is genuinely free.

`request(n)` counts **items of type `T`**, not bytes. If `T` is a batch of 100 records, `request(10)` can permit 10 batches, i.e., up to 1,000 records when batches are full. Bound both batch size and byte size when payloads vary.

## 9. What if the source cannot be blocked?

Not every source can pause emission:

- Physical sensors may keep producing measurements.
- External webhooks may keep sending requests.
- Brokers may keep receiving messages from other producers.
- OS or device logs may not support pausing.
- A multicast source may serve multiple subscribers at different speeds.

When the source cannot block, choose a policy at the ingress boundary:

| Policy | How it works | Appropriate when |
|---|---|---|
| **Durable buffering** | Write to broker/log/disk before processing | Data loss is unacceptable |
| **Reject** | Return error / quota exceeded so caller retries | Caller can handle responses and retry |
| **Retry with backoff** | Wait with exponential backoff and jitter | Transient errors, source supports retry |
| **Load shedding** | Discard part of the load by rule | Controlled data loss is acceptable |
| **Sampling** | Sample by ratio or interval | High-frequency telemetry/metrics |
| **Coalescing/latest-only** | Merge updates or keep only newest state | Only current state matters |
| **Partition/quota** | Isolate sources or tenants | One source must not consume all capacity |

If zero data loss is required, durable buffering needs capacity, retention, and near-full alerts. Disks and brokers are still finite; when limits are reached, there must be a rejection or expansion policy rather than assuming infinite storage.

## 10. Producer blocking can deadlock if placed wrongly

Producer blocking is a valid form of backpressure, but only safe when the blocked thread is not needed for the consumer or its dependencies to make progress.

Dangerous example:

1. An event loop receives an event and calls `queue.put()`.
2. The queue is full, so the event loop blocks.
3. The consumer needs a callback or completion scheduled on that same event loop.
4. The event loop cannot run the callback because it is waiting for queue space.
5. The queue never drains.

This is a wait cycle induced by scheduler design. Avoid it by:

- Never blocking an event loop; use asynchronous demand or `offer` with a timeout.
- Running consumers on a separate executor with suitable capacity.
- Avoiding shared single-worker dependencies between producers and consumers if producers can hold the worker while waiting.
- Propagating cancellation/timeouts when downstream cannot proceed.
- Using durable queues or rejecting when sources cannot wait.

Similarly, never block UI threads, scheduler threads, or the sole thread handling protocol control frames.

## 11. Choosing overflow policies and fairness

When a queue is full, the system needs a defined behavior:

| Behavior | Result | Risks |
|---|---|---|
| Block | Producer waits | Can hold threads or deadlock if misplaced |
| Timed offer | Waits until deadline | Must handle expiration |
| Reject | Refuses new events | Caller must retry or handle errors |
| Drop newest | Discards new event | Loss of recent data |
| Drop oldest | Discards old event | Loss of history or ordering |
| Latest-only | Retains only latest state | Unsuitable for audit/event logs |
| Spill to disk | Moves excess to storage | Adds I/O, requires retention and replay |

With multiple tenants or producers, a shared queue can be monopolized by one source. Use separate queues, per-tenant quotas, weighted fair scheduling, or dedicated rate limits. Define fairness by event count, bytes, or processing cost; one 5 MB event does not equal one 1 KB event.

## 12. Retries, timeouts, and circuit breakers

When downstream is slow, unbounded retries amplify load. Many producers retrying immediately can trigger a retry storm.

Combine:

- **Timeouts:** bound waiting time for queues, connections, and downstream calls.
- **Exponential backoff:** increase the delay between retries.
- **Jitter:** add bounded randomness so clients do not retry in lockstep.
- **Retry budget:** cap retry count or total retry duration.
- **Circuit breaker:** temporarily stop calling a failing dependency.
- **Idempotency:** protect side effects when requests are resent.
- **Dead-letter/quarantine:** retain unprocessable data for investigation.

A caller-side timeout does not prove the server aborted the operation. If the server committed before the response was lost, the caller may retry; sinks need idempotency keys or transactions to prevent duplicate effects.

## 13. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Unbounded queue between two nodes | Backlog grows until memory runs out | Bounded queues and flow control |
| Limiting only worker count | Executor queue can still grow unboundedly | Limit pending/in-flight work |
| Using rate limits without concurrency limits | Slow requests accumulate and consume resources | Combine rate and concurrency limits |
| Blocking an event loop with `put()` | Callbacks needed to drain the queue cannot run | Asynchronous demand or separate executor |
| Calling `request(n)` then offloading to an unbounded queue | Pressure moves into a hidden queue | Grant demand based on real downstream slots |
| Releasing a semaphore right after submit | Does not limit actual task execution duration | Release upon completion/cancellation |
| Immediate, infinite retries | Retry storm, load amplification | Backoff, jitter, budget, and circuit breaker |
| Using drop on critical business data | Lost transactions/events | Durable buffering or reject/retry |
| Measuring only queue depth | Unknown how long items waited or how many bytes | Measure queue age, bytes, and in-flight work |
| Scaling workers without checking the sink | Increases contention and downstream queues | Scale at the bottleneck, evaluate end-to-end capacity |

## 14. Flow control design workflow

When adding an edge or node to a pipeline, answer:

1. **Can the source wait?** If yes, which thread blocks and could it stall a dependency?
2. **What is the maximum rate?** Is a global rate limit or per-tenant/partition limit needed?
3. **How many tasks may be in-flight?** Bound both running and waiting tasks.
4. **How much may the queue hold?** Consider count, bytes, and data age.
5. **What happens when full?** Block, timed wait, reject, durable spill, drop, or coalesce?
6. **How far back does demand propagate?** Are there hidden queues or adapters ignoring backpressure?
7. **What capacity does downstream have?** Connection pools, API quotas, database throughput, and CPU.
8. **Are retries and cancellations safe?** Are idempotency and timeouts in place?
9. **What is measured and alerted on?** Arrival/service rates, queue depth/age, in-flight work, rejections, dropped events, and latency.

A sound flow-control configuration protects **the entire path**, not just a single isolated queue.

## 15. Applied exercise

A pipeline receives 1,200 events/second. A processing node can complete 900 events/second. The input queue has a capacity of 3,000 events. Each event averages 2 KiB of payload. The node has 10 workers and wants to cap in-flight tasks at 20.

**Questions:**

1. Without throttling, by how many events/second does the backlog grow?
2. Roughly how long until an empty queue fills if rates remain steady?
3. Roughly how many MiB of payload does the full queue occupy, excluding overhead?
4. Does a queue capacity of 3,000 mean at most 3,000 events exist in the entire system?
5. Does an in-flight limit of 20 mean 20 tasks run concurrently?
6. If the source can wait, which mechanisms can propagate backpressure?
7. If the source cannot wait and events must not be lost, what should be done?
8. If the node runs on an event loop, should it call `queue.put()` when the queue is full?

**Suggested answers:**

1. \(1,200 - 900 = 300\) events/second.
2. \(3,000 / 300 = 10\) seconds.
3. \(3,000 \times 2\ \text{KiB} = 6,000\ \text{KiB} \approx 5.86\ \text{MiB}\) of payload.
4. No. Events are also being created by producers, processed by consumers, or held in executor queues, network buffers, retry queues, and other buffers.
5. No. At most 20 tasks are running **plus** awaiting completion; a 10-worker pool runs at most 10 tasks at a time.
6. A bounded queue with `put()`, demand `request(n)`, or source pause/resume mechanisms.
7. Write to a durable broker/log or bounded storage with retention; monitor lag, and reject/throttle when storage nears capacity.
8. No. Blocking the event loop can stop essential callbacks from running; use asynchronous demand, timed offers, or offload work to a separate bounded executor.

### Key takeaways

**Producer blocking caps waiting data, rate limiting caps emission rate, and concurrency limiting caps in-flight tasks.** Combine all three according to each node's and downstream's capacity to keep pipelines stable. Blocking the right thread propagates backpressure; blocking an event loop or a worker needed by a dependency can cause starvation/deadlock. If the source cannot wait, choose durable buffering, reject/retry, or data-reduction policies matching business requirements.
