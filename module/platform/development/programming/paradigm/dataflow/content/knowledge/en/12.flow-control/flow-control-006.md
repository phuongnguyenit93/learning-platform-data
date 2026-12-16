# Distinguishing Backpressure from Rate Limiting and Throttling

## 1. Three commonly confused mechanisms

In **Dataflow Programming**, data flows through actors, operators, and queues. A source may emit data faster than downstream nodes can process. Without throttling, queues grow, memory gets consumed, latency stretches, and eventually the system can overload.

Three terms frequently appear in this problem space: **backpressure**, **rate limiting**, and **throttling**. They are related, yet answer different questions:

- **Backpressure:** downstream informs upstream how much more data it can accept or asks upstream to slow down. The goal is coordinating speeds across components based on current acceptance capacity.
- **Rate limiting:** enforces a policy on how many requests or events are allowed over a time window. The goal may be protecting resources, enforcing quotas, or meeting SLAs.
- **Throttling:** controls excess traffic by delaying, smoothing, queuing, or discarding data. In some APIs, the term refers to a specific operator such as emitting at most one event per interval; exact semantics depend on the library.

For example, a service can sustainably handle 800 requests/second. If a source sends 1,200 requests/second:

- Backpressure can ask the source to send more only when the service has demand or space.
- A rate limiter can permit at most 800 requests/second per quota; excess requests may be rejected or wait.
- A traffic shaper can hold excess requests in a queue and emit steadily at 800 requests/second.

These mechanisms can work together. A well-designed system often combines policy-based rate limits, bounded pending work, and backpressure across boundaries capable of propagating demand.

## 2. Backpressure: downstream regulates upstream

**Backpressure** is a feedback mechanism from the data consumer back to the producer. Instead of letting the producer emit unboundedly into a queue, the consumer signals its capacity to accept work. The producer or intermediate operators adjust emission according to that signal.

In Reactive Streams, the Subscriber requests a number of items via `Subscription.request(n)`. The Publisher may emit at most the number of requested-but-undelivered items. As the Subscriber receives data and retains capacity, it can request more.

```mermaid
sequenceDiagram
    participant S as Subscriber
    participant O as Operator
    participant P as Publisher
    S->>O: request(10)
    O->>P: request(10)
    P->>O: onNext(x1 ... x10)
    O->>S: onNext(x1 ... x10)
    Note over S: Partially done processing
    S->>O: request(5)
    O->>P: request(5)
    P->>O: onNext(x11 ... x15)
    O->>S: onNext(x11 ... x15)
```

Demand in Reactive Streams is an **item count**, not bytes, seconds, or running tasks. Calling `request(10)` permits up to 10 items per the protocol; if each item is huge, the consumer can still run out of memory. To bound bytes, add payload-size policies or application-level weighted demand. The diagram shows simple demand flow; real operators can prefetch and buffer, so requests are not always forwarded 1:1.

### 2.1. Why is backpressure useful?

Suppose a producer emits 1,500 items/second while a consumer processes 1,000 items/second. Without bounds, backlog grows approximately as:

\[
\Delta Q(t)=(1500-1000)t=500t
\]

After 60 seconds, the queue grows by about **30,000 items**. If each item averages 2 KiB, payload backlog alone reaches around 60 MiB, excluding object, queue, and metadata overhead.

Backpressure can reduce data sent into the consumer, keeping queues bounded. However, it only works end-to-end when upstream operators and sources genuinely honor demand.

### 2.2. Backpressure cannot always slow down a physical source

Some sources cannot pause:

- Network cards or sockets receiving incoming traffic.
- Sensor devices emitting on a fixed clock.
- Append-only logs or brokers receiving data from multiple producers.
- Callbacks from a library that does not support demand.

At these boundaries, the application needs a complementary policy: bounded buffers, durable storage, controlled drops, sampling, or connection rejection. Downstream backpressure cannot force a physical device to stop emitting if the device protocol does not support it.

### 2.3. Backpressure and buffers

Backpressure often pairs with buffers to absorb short-term jitter. Yet a buffer only postpones the problem if the producer's average rate still exceeds the consumer's.

```mermaid
flowchart LR
    P["Producer"] --> Q["Bounded queue"]
    Q --> C["Consumer"]
    C -. "Demand / backpressure" .-> P
    Q -. "Queue full" .-> P
```

When a queue fills, the system must pick a meaningful action:

- **Block/pause:** producer waits or pauses emission.
- **Propagate demand:** stop requesting more data from upstream.
- **Reject:** refuse new data.
- **Drop:** discard items according to a defined policy.
- **Spill:** write data to disk or a broker for later processing.

No single overflow policy fits every application. Dropping old video frames may be acceptable; dropping a financial transaction usually is not.

## 3. Rate limiting: limiting by a time-based policy

A **rate limiter** decides how many operations a client, tenant, API key, or job type may perform within a time interval. Examples:

- At most 100 requests per minute per API key.
- At most 5 verification code sends in 10 minutes per phone number.
- At most 20 report-export jobs per hour per tenant.
- A payment service accepts only 500 commands/second system-wide.

Unlike backpressure, rate limiting is typically driven by **quotas or policy limits**. An idle consumer may still reject requests if the client exhausted its quota. Conversely, an overloaded consumer can exert backpressure even if the client has not reached its quota.

### 3.1. Rate, quota, and burst

Concepts to distinguish:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Rate** | Average rate or operation limit per unit time. | 100 requests/second. |
| **Quota** | Total operations granted over a longer period. | 10,000 requests/day. |
| **Burst** | Volume of operations allowed in quick succession. | Allow up to 20 requests at once at the start of a surge. |
| **Concurrency limit** | Maximum simultaneously running operations. | No more than 32 in-flight requests. |
| **Frequency cap** | How many times an action may repeat in a window. | No more than 3 login attempts in 5 minutes. |

Rate and concurrency are not the same. An API may accept 100 requests/second while each request takes 10 seconds; concurrent requests can reach roughly 1,000 without a concurrency limit.

By Little's Law under stable system conditions:

\[
L=\lambda W
\]

Where `L` is the average number of requests in the system, `\lambda` is average throughput (requests/second), and `W` is average time a request spends in the system (seconds). If `\lambda=100` requests/second and `W=2` seconds, average in-flight requests are roughly 200.

Therefore, setting only a rate limit may not protect connection counts, threads, or memory; an additional concurrency limit may be needed.

## 4. Common rate-limiting algorithms

### 4.1. Fixed window counter

Divides time into fixed windows, such as each minute. Each client key has a counter incremented per request. If the counter exceeds the limit, the request is rejected.

```text
Limit: 5 requests / minute

10:00:00 - 10:00:59  -> at most 5
10:01:00 - 10:01:59  -> at most 5
```

Pros: easy to implement with minimal state. Cons: **boundary burst**—a client can send 5 requests at the end of minute one and 5 right at the start of minute two, yielding 10 requests in a very short span.

### 4.2. Sliding window log

Stores the timestamp of each request within the recent window. On a new request, prune timestamps older than the window and count the remainder.

For example, a limit of 5 requests in 60 seconds accepts a request only if fewer than 5 timestamps exist in the preceding 60 seconds.

Pros: tighter enforcement across a sliding window. Cons: stores many timestamps, increasing memory and update costs at high traffic.

### 4.3. Sliding window counter

Combines counters from the current and previous windows, estimating requests in the sliding window via time weighting. This cuts state compared to storing every timestamp, trading exactness for approximation.

### 4.4. Token bucket

A token bucket maintains a bounded token count:

- Tokens refill steadily at `r` tokens/second.
- The bucket has maximum capacity `B`.
- Each request costs `c` tokens (usually 1).
- A request is accepted if the bucket has enough tokens; `c` tokens are subtracted.
- If tokens are insufficient, the request is rejected or waits until tokens are available.

```mermaid
flowchart LR
    R["Refill r tokens/sec"] --> B["Token bucket<br/>capacity B"]
    Q["Incoming request<br/>cost c"] --> D{"Tokens >= c?"}
    B --> D
    D -->|"Yes"| A["Accept; subtract c"]
    D -->|"No"| X["Reject or wait"]
```

A token bucket permits bursts up to roughly `B` tokens when full, while bounding long-term rate to refill rate `r`. For example, `r=10` requests/second and `B=20` allow an initial burst of 20 requests when full; afterward, during idle periods, tokens refill back to the maximum.

Over duration `T`, total accepted requests are bounded approximately by:

\[
N(T)\le B+rT
\]

when each request consumes one token and the bucket does not exceed `B` initially.

### 4.5. Leaky bucket / traffic shaping

A leaky bucket is commonly modeled as a queue drained at a steady rate. Rapidly arriving requests are queued; output emits at a fixed cadence. When the queue is full, new requests must be rejected or dropped per policy.

It fits when you want to **smooth bursts** so downstream receives steadier traffic. Unlike a token bucket, a leaky bucket does not bank burst allowance in the same way.

### 4.6. Quick comparison

| Algorithm | Bursts | Window accuracy | State | Best fit |
| --- | --- | --- | --- | --- |
| Fixed window | Large boundary bursts possible | Low at boundaries | Low | Simple per-minute/hour quotas. |
| Sliding log | Strictly bounded within window | High | High | Sensitive actions needing exact windows. |
| Sliding counter | Approximate | Medium/high | Low | High-traffic APIs needing low state. |
| Token bucket | Yes, up to bucket capacity | Bounds long-term rate and bursts | Low | APIs needing short bursts allowed. |
| Leaky bucket | Smooths output | Steady service rate | Queue + state | Traffic shaping, protecting downstream. |

Names and implementation details can vary across gateways, libraries, and distributed systems. When picking an algorithm, check whether the limit is per second, minute, or sliding window; how much burst is allowed; and how excess requests are handled.

## 5. Frequency limiting

**Frequency limiting** focuses on how many times an action may occur within a time span or an entity's lifecycle. It is often phrased as "at most `N` times in `T`".

This is generally **a specific framing of rate limiting**, emphasizing an action and an actor such as a user, device, or account. It is not a separate throttling protocol equivalent to Reactive Streams backpressure.

Examples:

- A user may send at most 3 password-reset requests in 15 minutes.
- A device may attempt pairing at most 10 times in one hour.
- A tenant may create at most 2 campaigns per day.
- An account may retry a sensitive action once every 30 seconds.

Frequency limits can be implemented with fixed/sliding windows, token buckets, or counters with cooldowns. They usually have an explicit **scope key**: per user, account, device, tenant, phone number, or action type.

Avoid overly broad keys. Limiting verification codes system-wide lets one user exhaust everyone else's quota. Conversely, limiting only by IP may fail when many users share NAT or one user rotates IPs.

### 5.1. Cooldown vs. average rate

A cooldown requires waiting a period after an action:

```text
After sending OTP at 10:00:00,
disallow sending again before 10:00:30.
```

This differs from "at most 2 times in 1 minute". Two requests could be sent 1 second apart and then blocked until the window rolls over; a cooldown measures elapsed time since the latest action. A system may need both.

### 5.2. Multi-dimensional limits

An API can enforce simultaneously:

- 10 requests/second per API key.
- 100 requests/second per tenant.
- 1,000 requests/second service-wide.
- At most 20 concurrent requests per tenant.

Requests must satisfy all relevant quotas. When one quota is exceeded, the system should return the reason and when to retry if known.

## 6. Throttling: delaying, smoothing, or dropping data

In systems literature, **throttling** is often used broadly for slowing traffic down. However, operators named `throttle` in stream libraries can have specific, differing behaviors.

Common patterns:

| Pattern | Behavior | Example |
| --- | --- | --- |
| **Delay / shaping** | Holds items in a queue and emits at an allowed cadence. | Send at most 10 messages/second. |
| **Throttle-first** | Emits the first item, ignoring/dropping subsequent items during a window. | UI reacts only to the first click within 500 ms. |
| **Throttle-latest** | Within a window, retains the latest item; emits it when the window ends. | UI displays only the latest state. |
| **Debounce** | Waits for a quiet period; each new event resets the timer. | Search only after the user stops typing for 300 ms. |
| **Drop on overflow** | Drops items per policy when queue fills. | Drop old video frames to keep latency low. |

Throttle-first, throttle-latest, and debounce are typically used to tame UI events or coalescable signals. They are **not equivalent** to API quota rate limiters. For instance, debounce may emit nothing at all if events keep arriving without a quiet gap.

### 6.1. Choosing behavior by data type

- **Real-time video:** if the goal is the newest frame and low latency, dropping old frames when queued is viable.
- **Telemetry:** sampling or window aggregation can work, provided you specify which metrics tolerate sample loss.
- **Payments:** never drop commands merely for overload; use durable queues, clear rejection responses, or retry/idempotency mechanisms.
- **Search-as-you-type:** debounce prevents firing a request on every keystroke.
- **Public APIs:** rate limiters typically return quota errors on excess; if smoothing is desired, gateways can queue within limits.

## 7. Direct comparison of the three mechanisms

| Criterion | Backpressure | Rate limiting | Throttling |
| --- | --- | --- | --- |
| **Core question** | How much more can the consumer accept? | How much is a client/tenant allowed over time? | When too fast, how do we delay or shed data? |
| **Control signal** | Demand/capacity from downstream. | Quota, tokens, counters, or policy. | Timers, queues, schedulers, or overflow policies. |
| **Upstream feedback** | Can propagate backward through the graph. | Usually accept/reject/delay; may not slow the source. | May slow or drop; implementation-dependent. |
| **Unit of limit** | Requested items, bytes, or system-defined capacity. | Requests/time, quotas, or actions/time. | Events/time, emission cadence, or queue size. |
| **When consumer is idle** | Can request more data. | Quota can still block if exhausted. | Timer/policy still applies. |
| **When consumer is overloaded** | Reduces demand or stops requesting. | Can reject new requests per quota. | May queue, delay, or drop. |
| **Common goals** | Protect memory and coordinate processing speeds. | Fairness, quotas, abuse prevention, service protection. | Smooth bursts, reduce event frequency, or bound latency. |

A helpful mnemonic:

- Backpressure throttles based on **current acceptance capacity**.
- Rate limiting throttles based on **count-over-time policy**.
- Throttling governs **how traffic exceeding the allowed cadence is handled**.

## 8. Combining backpressure, rate limits, and concurrency limits in a pipeline

An API pipeline can be structured as follows:

```mermaid
flowchart LR
    client["Client"] --> gateway["Rate limiter<br/>quota per API key"]
    gateway --> ingress["Bounded ingress queue"]
    ingress --> workers["Worker pool<br/>concurrency limit"]
    workers --> stream["Reactive pipeline<br/>backpressure"]
    stream --> db["Database"]
    db -. "Demand / capacity" .-> stream
    stream -. "Queue pressure" .-> workers
```

Role of each layer:

1. **Rate limiter at the gateway:** prevents one client from consuming excessive quota or exceeding contracted service tiers.
2. **Bounded ingress queue:** absorbs short bursts; when full, the gateway must reject or spill to durable storage.
3. **Worker pool:** bounds concurrent tasks so threads, connections, or memory are not exhausted.
4. **Reactive pipeline:** uses demand to regulate items pushed through operators.
5. **Database:** a slow downstream reduces demand; the pipeline must not keep pushing into unbounded buffers.

These layers do not replace each other. The rate limiter enforces quotas without knowing exact database queue depth. Backpressure reflects acceptance capacity without enforcing fair quotas across API keys. Concurrency limits protect in-flight work without capping total requests per hour.

## 9. Java 17 example: bounded queue creating backpressure via blocking

The JDK provides `BlockingQueue`. With a bounded queue:

- `put(value)` waits if the queue is full.
- `take()` waits if the queue is empty.

This is a **blocking form of backpressure**: the producer blocks when the consumer falls behind. It is not the Reactive Streams protocol, yet clearly shows how downstream capacity regulates upstream.

Java 17+ code, saved as `BoundedQueueBackpressureDemo.java`:

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;

public class BoundedQueueBackpressureDemo {
    private static final int STOP = -1;

    public static void main(String[] args) throws InterruptedException {
        BlockingQueue<Integer> queue = new ArrayBlockingQueue<>(2);

        Thread producer = new Thread(() -> {
            try {
                for (int i = 1; i <= 6; i++) {
                    queue.put(i); // Wait if queue already holds 2 items.
                    System.out.println("produced " + i
                            + ", queueSize=" + queue.size());
                }
                queue.put(STOP);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "producer");

        Thread consumer = new Thread(() -> {
            try {
                while (true) {
                    int value = queue.take(); // Wait if queue is empty.
                    if (value == STOP) {
                        break;
                    }
                    System.out.println("consumed " + value);
                    Thread.sleep(250); // Simulate slow consumer processing.
                }
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "consumer");

        consumer.start();
        producer.start();
        producer.join();
        consumer.join();
    }
}
```

The queue holds at most 2 items. When the producer outruns the consumer, `put` must wait until the consumer removes items. Consequently, the producer cannot keep pushing unbounded data into RAM.

**Limitation:** if a physical source cannot block, the receiving thread may not be allowed to wait; switch to a durable queue/broker or an overflow policy. A blocking queue also provides no per-user quotas, requests/second limits, or Reactive Streams cancellation.

## 10. Java 17 example: token bucket rate limiter

The following example implements a simple token bucket using the monotonic clock `System.nanoTime()`:

- The bucket starts full with `capacity` tokens.
- Tokens refill at `tokensPerSecond`.
- `tryAcquire` returns immediately indicating whether proceeding is allowed.
- `acquire` waits until a token is available.

```java
import java.util.concurrent.TimeUnit;

public final class TokenBucket {
    private final double capacity;
    private final double tokensPerNano;
    private double tokens;
    private long lastRefillNanos;

    public TokenBucket(double capacity, double tokensPerSecond) {
        if (!Double.isFinite(capacity) || !Double.isFinite(tokensPerSecond)
                || capacity < 1 || tokensPerSecond <= 0) {
            throw new IllegalArgumentException("Invalid bucket settings");
        }
        this.capacity = capacity;
        this.tokensPerNano = tokensPerSecond / 1_000_000_000.0;
        this.tokens = capacity;
        this.lastRefillNanos = System.nanoTime();
    }

    private void refill() {
        long now = System.nanoTime();
        long elapsed = now - lastRefillNanos;
        if (elapsed > 0) {
            tokens = Math.min(
                    capacity, tokens + elapsed * tokensPerNano);
            lastRefillNanos = now;
        }
    }

    public synchronized boolean tryAcquire() {
        refill();
        if (tokens < 1.0) {
            return false;
        }
        tokens -= 1.0;
        return true;
    }

    public synchronized void acquire() throws InterruptedException {
        while (true) {
            refill();
            if (tokens >= 1.0) {
                tokens -= 1.0;
                return;
            }

            long waitNanos = (long) Math.ceil(
                    (1.0 - tokens) / tokensPerNano);
            TimeUnit.NANOSECONDS.timedWait(
                    this, Math.max(1L, waitNanos));
        }
    }

    public static void main(String[] args) throws InterruptedException {
        TokenBucket limiter = new TokenBucket(5, 2);

        // Bucket starts full: up to 5 requests can pass immediately.
        for (int i = 1; i <= 7; i++) {
            if (limiter.tryAcquire()) {
                System.out.println("accepted request " + i);
            } else {
                System.out.println("limited request " + i);
            }
        }

        // acquire() waits until one token refills.
        limiter.acquire();
        System.out.println("accepted after waiting");
    }
}
```

With capacity 5 and refill 2 tokens/second, a full bucket allows an initial burst of up to 5 requests. Once tokens are exhausted, it takes an average of ~0.5 seconds for another token to become available. Exact timing depends on the scheduler and execution timing, so do not test the demo by asserting exact output timestamps.

**Demo limitations:** this is an in-JVM limiter synchronized via monitor, limiting only one request type with cost 1. Across multiple instances, separate per-instance buckets multiply the total allowed quota by instance count. To enforce cluster-wide quotas, use shared state or allocate quotas across instances with a consistent protocol.

## 11. Rate limiting in distributed systems

When running multiple replicas, local rate limiters cannot enforce a system-wide quota on their own. For example, if each replica permits 100 requests/second across 10 replicas, total allowed traffic can approach 1,000 requests/second.

Implementation patterns:

- **Centralized gateway:** all requests pass through a single quota-enforcement tier. Easy to manage policies, though the gateway must scale and stay highly available.
- **Shared counter/store:** replicas update quotas in Redis or shared storage using atomic operations/scripts. Must account for latency and consistency.
- **Pre-allocated quotas:** a coordinator grants slices of quota to each replica; reduces round-trips, though idle replicas may waste unused quota.
- **Hierarchical limits:** local, per-tenant, and global limits layered in order.

### 11.1. Atomicity and race conditions

A buggy implementation often does:

1. Read counter.
2. Check if counter is below limit.
3. Increment counter.

If two requests read `99` when the limit is `100`, both may be accepted and push the counter to `101`. Check-and-update must execute as an atomic operation or suitable transaction.

### 11.2. Clocks and time windows

System wall clocks across machines can drift. Within one JVM, `System.nanoTime()` works well for measuring elapsed intervals because it is unaffected by calendar clock adjustments; it is not a cross-machine timestamp. Distributed time-window limiters need consistent time sources and window-rounding rules.

### 11.3. Retries and Retry-After

When an API rejects for quota, the response can provide:

- An appropriate status code, typically HTTP `429` for rate limiting.
- A `Retry-After` header if a retry time can be estimated.
- Remaining quota and reset time per API policy.

Clients must not retry immediately in a tight loop upon receiving `429`. Use exponential backoff with jitter and respect `Retry-After`. Retries must be bounded and carry idempotency keys if requests cause side effects.

## 12. Choosing an overflow policy: block, queue, reject, or drop?

When downstream cannot keep up, how data is handled depends on criticality and replayability.

| Policy | Behavior | Pros | Risks |
| --- | --- | --- | --- |
| **Block** | Producer waits for queue space. | Preserves data in pausable flows. | Can tie up threads or stall other upstream paths. |
| **Bounded queue** | Buffers bursts within finite capacity. | Clear memory bounds. | Still needs a policy when full. |
| **Reject** | Returns error to producer/client. | Clear feedback, avoids hoarding extra work. | Caller must handle retries or errors. |
| **Drop oldest** | Evicts old data to keep new data. | Preserves freshest state, low latency. | Loss of history. |
| **Drop latest** | Discards newly arriving item when full. | Preserves previously queued data. | May lose important fresh updates. |
| **Sample/aggregate** | Reduces item count by sampling or rolling up. | Lowers load while keeping trends. | Loses detail; must match semantics. |
| **Spill to disk/broker** | Persists data for later processing. | Absorbs longer bursts and enables replay. | Increases latency, storage, and operations. |

Do not default to dropping as a way to "solve" overload. For transactions, data may need durable persistence or explicit rejection so the client retries. For high-frequency telemetry, aggregation may be preferable to keeping every sample.

## 13. Metrics to observe

A flow-control system must monitor **rates**, **acceptance capacity**, and **limit-breach actions**.

| Metric | Meaning | Signs to watch |
| --- | --- | --- |
| Input rate | Items/requests arriving per second. | Sudden spikes or exceeding capacity. |
| Output/processing rate | Items completed per second. | Sustained gap below input. |
| Queue depth | Number of waiting items. | Steady climb near capacity. |
| Queue age | Age of the oldest waiting item. | Rising latency even when queue is not full. |
| Demand / outstanding requests | Items downstream still permits. | Demand stuck at 0 for long periods. |
| In-flight concurrency | Currently running tasks. | Continuously hitting the cap. |
| Rate-limit accepted/rejected | Accepted vs. rejected requests. | Abnormal rise in rejection rate. |
| Throttle delay/drop | Delayed or discarded items. | Rising drops can degrade data quality. |
| Retry count | Client/worker retry attempts. | Retry storms can worsen overload. |

Break down metrics by tenant, route, partition, or consumer group when diagnosing skew. Avoid high-cardinality IDs in metric labels if your monitoring stack cannot handle exploding time-series counts.

## 14. Workflow for selecting throttling mechanisms

### Step 1 — Identify what needs protection

Is it CPU, memory, database connections, a tenant's request share, an API's SLA, or display latency? Each goal may require a distinct limit.

### Step 2 — Determine whether the source can pause

If upstream supports demand or pause/resume, backpressure is the natural choice. If the source cannot stop, use bounded buffers, brokers, drop/sampling, or rejection.

### Step 3 — Define time-based quotas

If operations per client/tenant must be bounded, pick a rate limiter and suitable window/token-bucket algorithm. Specify average rate, burst, long-term quota, and key scope.

### Step 4 — Define action on excess

Decide between waiting, rejecting, dropping, spilling, or failing. If waiting, queues must have bounds and timeouts; if rejecting, responses should guide callers on when to retry.

### Step 5 — Bound concurrency separately

Estimate processing duration and in-flight work. Set caps on threads, connections, and active tasks to protect resources even when request rates are within limits.

### Step 6 — Test bursts and downstream degradation

Test normal load, short bursts, sustained bursts, slow consumers, full queues, failing limiter stores, and simultaneous retries. Measure latency, queue age, memory, and reject/drop rates.

### Step 7 — Verify multi-replica behavior

Determine whether quotas are local or cluster-wide; verify atomicity, clocks, failover, quota allocation, and behavior when the shared store is unreachable.

## 15. Self-assessment exercises

**Exercise A — Distinguishing mechanisms.** A consumer handles only 500 events/second. Upstream supports demand. A tenant has a quota of 200 requests/second. Which mechanisms should be used?

**Hint:** Use backpressure to coordinate consumer/upstream speeds; use a rate limiter to enforce the tenant's quota. The two mechanisms address two separate limits.

**Exercise B — Calculating backlog.** A producer emits 2,400 messages/second; a consumer handles 1,900 messages/second. Without throttling, how much does the backlog grow after 2 minutes?

**Hint:** Difference is 500 messages/second; in 120 seconds backlog grows by roughly 60,000 messages, assuming steady rates and no drops or scaling.

**Exercise C — Token bucket.** A bucket has capacity 30 tokens and refills at 6 tokens/second. When full, at most how many cost-1 requests can be accepted immediately? Once depleted, how long until 12 more tokens are available?

**Hint:** Initial burst up to 30 requests; needs `12 / 6 = 2` seconds to refill 12 tokens, assuming no other requests consume tokens.

**Exercise D — Frequency limit.** An OTP service allows at most 3 sends in 10 minutes and a 30-second cooldown after each send. Do the two rules overlap?

**Hint:** No. Cooldown bounds the gap between consecutive sends; quota bounds the total count within the window. Both may be needed.

**Exercise E — Queue overflow.** A payment pipeline uses a queue of capacity 1,000. When full, should it drop-oldest to keep the newest transaction?

**Hint:** Usually transactions must not be silently dropped. Explicitly reject or write to a durable queue, with idempotency/retries and client feedback.

**Exercise F — Multiple replicas.** Each of 5 replicas has a local limiter of 100 requests/second. If traffic distributes evenly, what total rate can be reached?

**Hint:** Roughly 500 requests/second; local limiters do not enforce a cluster-wide quota of 100 requests/second. A shared limiter or quota partitioning is needed.

## 16. Key takeaways

**Backpressure** reflects downstream acceptance capacity and can propagate demand backward through a pipeline. **Rate limiting** enforces time-based request/event quotas, typically per client, tenant, or API. **Frequency limiting** expresses a quota for an action within a specific window or cooldown. **Throttling** describes delaying, smoothing, or dropping excess traffic; exact behavior depends on the operator.

To build a stable pipeline, combine mechanisms by goal: backpressure to coordinate speeds, bounded queues to cap memory, rate limiters to enforce quotas, concurrency limits to bound in-flight work, and overflow policies to decide whether data waits, is rejected, persists durably, or is dropped. No single mechanism replaces all the others.
