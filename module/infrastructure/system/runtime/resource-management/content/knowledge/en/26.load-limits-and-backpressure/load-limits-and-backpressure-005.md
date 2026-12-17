# Token bucket and burst load control

## 1. Why is burst load control needed?

A service may steadily handle 800 requests per second over long periods yet still become overloaded when receiving 3,000 requests in a very short window. CPU, threads, connection pools, queues, buffers, and memory all take time to serve each request. When many requests arrive simultaneously, waiting work can grow faster than processing capacity.

Without inbound load limits, systems typically react passively: queues lengthen, requests retain objects and buffers longer, connection pools exhaust, latency rises, timeouts appear, and clients retry. Retries can add even more requests right when the service is overloaded. A short burst can turn into prolonged degradation.

Token bucket is a common admission control algorithm for limiting average rate while still permitting controlled bursts. It models a bucket holding tokens:

- Each request must consume one or more tokens before being accepted.
- Tokens are replenished at a configured rate.
- The bucket has finite capacity, capping instantaneous burst volume.
- When tokens are insufficient, the system rejects, delays, or applies an overload policy.

Token buckets help control the volume of work entering the system. They do not inherently increase consumer throughput, replace concurrency limits, or make unbounded queues safe. They must be paired with capacity planning, bounded queues, timeouts, backpressure, and runtime observability.

## 2. How does a token bucket work?

### 2.1. Two core parameters

A token bucket has two parameters:

| Parameter | Symbol | Meaning |
|---|---|---|
| Token refill rate | r | Number of tokens replenished per second |
| Bucket capacity | B | Maximum number of tokens that can accumulate |

For example, an API is configured to refill 100 tokens/second with a maximum bucket capacity of 250 tokens. When the bucket is full, the service can immediately accept a burst of up to 250 unit-token requests. Once depleted, tokens return at 100 tokens/second.

If each request requires one token, this limit means 100 requests/second over the long term while allowing up to 250 accumulated burst requests after an idle period.

### 2.2. Refilling tokens over time

If a bucket currently holds T tokens and Δt seconds have elapsed, the replenished token count is:

\[
T_{\text{new}} = \min(B,\ T + r \times \Delta t)
\]

The bucket never exceeds B. Once full, newly added tokens are not accumulated. Longer idle periods do not create infinite burst credit.

When a request has cost c, it is accepted only if the bucket holds at least c tokens:

\[
T \ge c
\]

After acceptance:

\[
T_{\text{after}} = T - c
\]

If tokens are insufficient, the request must wait or be rejected per policy.

### 2.3. Bounding request volume over a time interval

A token bucket enforces a bound of the form:

\[
A(t,t+\Delta) \le B + r \times \Delta
\]

Where A is the total token cost accepted during interval Δ. The formula states that over any interval, the system can consume at most the maximum burst B plus the tokens refilled during that interval.

This is a bound on tokens, not necessarily raw request counts. If requests have varying costs, total cost is the bounded quantity.

### 2.4. Bucket state over time

The bucket lifecycle can be pictured as:

1. While the system is idle, tokens gradually refill up to B.
2. A burst arrives and rapidly drains tokens.
3. Once the bucket is empty, new requests cannot be accepted immediately.
4. As load subsides, tokens refill.
5. The next burst is accepted only up to the accumulated tokens.

Token buckets permit bursts after idle periods while bounding long-term rates.

## 3. Distinguishing rate limits, concurrency limits, and queue limits

These three limits protect different parts of the runtime.

| Mechanism | What does it limit? | Primary protection |
|---|---|---|
| Rate limit | Token cost accepted per unit of time | Rate at which new work enters |
| Concurrency limit | Operations executing simultaneously | CPU, connections, threads, and active resources |
| Queue limit | Waiting items or total waiting bytes | Memory and wait time |

For example, a token bucket allows 500 requests/second, but each request takes 2 seconds. By Little's Law, the number of requests in the system approximates throughput times processing time—around 1,000 concurrent requests in steady state. Rate limits do not automatically bound in-flight requests.

Conversely, a semaphore allows only 100 requests to run concurrently, yet requests may arrive faster and accumulate in a queue ahead of the semaphore. Concurrency limits do not automatically cap acceptance rates or waiting bytes.

A runtime-protective design typically combines:

- Rate limits to control acceptance velocity.
- Concurrency limits to bound operations holding resources.
- Queue capacity and byte budgets to bound waiting work.
- Deadlines to discard expired work.
- Backpressure or rejection to throttle senders.

Do not use one mechanism as a substitute for all the others.

## 4. Choosing refill rate and burst capacity

### 4.1. Determining safe rate from processing capacity

The refill rate r should be based on throughput the service can sustain under committed load conditions, not the highest peak observed during a brief test.

When choosing r, check:

- CPU quota and CPU throttling levels.
- Worker counts and average/tail processing times.
- Connection pools and database capacity.
- Downstream throughput.
- Payload sizes and decoding costs.
- GC pressure, direct memory, and buffer usage.
- Background load from other requests sharing resources.

If a service handles 1,000 requests/second near 100% CPU, setting r = 1,000 leaves no headroom for variance or background work. Set a lower rate to retain margin, then verify under peak load.

### 4.2. Bucket capacity represents allowed burst

B is the maximum token cost consumable instantaneously when full. To allow a burst lasting Tb seconds at an input rate above the refill rate, estimate B from the excess work arriving during that interval.

For example, a producer sends 1,200 requests/second during a burst, while the service aims to sustain 800 requests/second. A 0.5-second burst produces an excess of:

\[
B_{\text{needed}} = (1.200 - 800) \times 0.5 = 200
\]

A bucket capacity of roughly 200 tokens can absorb this excess if rate assumptions hold. Add or subtract headroom based on queue, concurrency, and latency allowances.

### 4.3. Do not choose burst capacity just to avoid all rejections

An oversized bucket lets a burst inject more work into the runtime than workers and queues can handle. Resulting issues include:

- Sudden queue growth.
- Requests waiting past deadlines.
- Buffers and objects held longer.
- Connection pools occupied by admitted requests.
- A large fraction of requests eventually timing out despite passing the rate limiter.

B must match what queues and concurrency limits can absorb instantaneously. Without a queue, burst capacity must fit the number of operations that can start without exhausting resources. With a queue, account for byte budgets and drain times.

### 4.4. Calculation example

A service has a verified steady throughput of 600 requests/second. The team wants to allow a short burst of up to 300 extra requests while capping long-term rate at 600 requests/second.

Illustrative configuration:

- Refill rate r = 600 tokens/second.
- Bucket capacity B = 300 tokens.
- Standard requests consume 1 token each.

When full, the bucket admits 300 requests immediately. Thereafter, tokens refill at 600 tokens/second. Over the next one second, the total envelope of accepted token cost is at most 900 tokens if the bucket started full.

If the service cannot process a 300-request burst without breaching concurrency or queue budgets, lower B or throttle producers with queues/backpressure. A 600/s rate does not imply the service can absorb any 900-request burst in one second without latency spikes.

## 5. Choosing token units and request cost

### 5.1. One request, one token

The simplest approach assigns one token per request. This fits when requests have fairly uniform cost, such as an endpoint performing a single lightweight operation.

However, two requests can differ dramatically in cost. Reading a single record and exporting a huge report should not necessarily consume the same token amount.

### 5.2. Cost-weighted tokens

Costs can be assigned by payload size, endpoint type, or expected work:

| Operation type | Illustrative cost |
|---|---:|
| Small metadata read | 1 token |
| List read of 100 items | 3 tokens |
| 1 MiB payload upload | 8 tokens |
| Large report generation | 20 tokens |

Costs must be calibrated by measuring CPU, I/O, memory, or processing duration. Avoid arbitrary formulas that do not reflect resource consumption.

If a request's cost exceeds B, it can never be accepted. Handle explicitly: reject, split into manageable chunks, or route to a dedicated limiter/pool for large workloads. Never automatically inflate B when encountering an abnormally large request.

### 5.3. Multi-dimensional concurrent limits

A request can consume multiple resource types. For instance, an upload uses network bandwidth, direct memory, and disk I/O. You can enforce multiple independent budgets:

- Request tokens/second.
- Byte tokens/second.
- CPU work units/second.
- Query cost/second.
- Per-tenant quotas.

A request is admitted only when all mandatory budgets succeed. Acquiring multiple budgets needs consistent rules and timeouts to avoid holding one token type while waiting long for another. If a later step fails, refund earlier reservations per semantics.

With multiple cost types, design a central admission controller to evaluate the full request instead of letting components consume tokens piecemeal.

## 6. Implementing a safe token bucket in Java

### 6.1. Use a monotonic clock

Refill tokens based on elapsed time. Use `System.nanoTime()` to measure elapsed time within the same JVM; never use `System.currentTimeMillis()` because wall clocks can jump.

`nanoTime()` is not a calendar timestamp and has no meaning across processes. Use it strictly for differences between two readings in the same process.

### 6.2. Simple synchronized implementation

The following example uses `synchronized` to protect token count and refill timestamp. Each request calls `tryAcquire(cost)` before starting expensive work.

    final class TokenBucket {
        private final double capacity;
        private final double tokensPerNano;

        private double tokens;
        private long lastRefillNanos;

        TokenBucket(long capacity, double refillTokensPerSecond) {
            if (capacity <= 0 ||
                    capacity > (1L << 53) ||
                    !Double.isFinite(refillTokensPerSecond) ||
                    refillTokensPerSecond <= 0) {
                throw new IllegalArgumentException("invalid bucket config");
            }

            double ratePerNano =
                refillTokensPerSecond / 1_000_000_000.0;
            if (ratePerNano == 0.0) {
                throw new IllegalArgumentException("refill rate is too small");
            }

            this.capacity = capacity;
            this.tokens = capacity;
            this.tokensPerNano = ratePerNano;
            this.lastRefillNanos = System.nanoTime();
        }

        synchronized boolean tryAcquire(long cost) {
            if (cost <= 0) {
                throw new IllegalArgumentException("cost");
            }
            if (cost > capacity) {
                return false;
            }

            refill(System.nanoTime());

            if (tokens < cost) {
                return false;
            }

            tokens -= cost;
            return true;
        }

        private void refill(long nowNanos) {
            long elapsed = nowNanos - lastRefillNanos;
            if (elapsed <= 0) {
                return;
            }

            tokens = Math.min(
                capacity,
                tokens + elapsed * tokensPerNano
            );
            lastRefillNanos = nowNanos;
        }
    }

This is an illustrative single-JVM limiter. `synchronized` makes refilling and deducting tokens atomic across threads. At very high throughput, measure monitor contention before switching to more complex structures.

Token count is stored as a `double` to represent fractional refills between requests. Capacity is capped at `2^53` so all integer token counts are represented exactly in `double`. For different accounting needs or larger scales, use fixed-point integers in smaller units or a proven limiter library.

### 6.3. Choosing initial state

The example initializes the bucket full, permitting bursts immediately at process startup. Some systems start with empty buckets to prevent all new instances from accepting large bursts simultaneously after deploy.

Both policies have different effects:

- **Start full**: serves immediately, but rolling out many replicas can create a large aggregate burst.
- **Start empty**: conservative startup, though initial requests may be rejected or wait for tokens.

Choose based on availability requirements and rollout style. If warm-up is needed, start with lower capacity or refill rate and ramp up on a schedule, strictly bounding duration and maximum values.

### 6.4. Calculating wait time until next tokens

When the bucket lacks tokens, you can estimate the time until cost is covered:

\[
T_{\text{wait}} =
\frac{c - T_{\text{current}}}{r}
\]

This formula is meaningful only when cost does not exceed capacity and no other request consumes tokens in the meantime. The returned value is a hint, not a reservation. Once the wait ends, callers must call `tryAcquire()` again because other threads may have consumed tokens.

In HTTP APIs, return an overload error with an appropriate `Retry-After` rather than blocking request threads. In internal pipelines, schedule a retry after the estimated wait while keeping queues bounded and respecting deadlines.

### 6.5. Never hold locks while executing work

Tokens are consumed only inside a short critical section. Once the limiter admits a request, execute the work outside the `synchronized` block. Never perform database calls, network I/O, callbacks, or payload processing while holding the bucket lock.

Holding the lock throughout request execution serializes all producers and turns the limiter into a bottleneck.

## 7. Rate limiting and backpressure when the bucket is empty

### 7.1. Policies when tokens are insufficient

When `tryAcquire` returns `false`, choose an explicit behavior:

| Policy | Behavior | When suitable |
|---|---|---|
| Reject | Return overload error immediately | Interactive requests needing fast responses |
| Delay/schedule | Place in bounded queue and run later | Background tasks that can wait |
| Block with timeout | Producer waits for tokens | Only where threads can safely block |
| Pause/resume | Pause sender | Brokers or streams supporting demand |
| Drop/sample | Discard a portion of data | Telemetry or non-critical data |
| Spill | Move work to quota-bounded storage | Work needing retention longer than RAM |

No single policy fits all data types. Business commands must not be dropped without acknowledgment and recovery mechanisms. Telemetry may tolerate sampling. Interactive HTTP requests should generally fail fast if no deadline remains to wait.

### 7.2. Backpressure must reach the source

If an internal queue fills up while the ingress layer continues reading sockets or brokers, data piles up in other buffers. Backpressure works only when slowdown signals reach where data is generated or where intake can stop.

Examples:

- Broker: lower prefetch, pause partitions, or limit unacknowledged messages.
- HTTP: limit concurrent uploads, stop reading bodies, or return 429/503 early.
- Reactive stream: request more items only when downstream demand exists.
- File reader: slow down reads or pause.
- Unpausable producer: drop/sample or write to bounded durable storage.

Trace the entire chain of queues and buffers. Never assume a system has backpressure just because one queue uses `put()` or `offer()`.

### 7.3. Never block event loops

If an event loop blocks waiting for tokens, it cannot process socket events or callbacks needed to release resources. This drives latency up across unrelated requests.

In Netty, reactive runtimes, or event-driven servers, prefer rejection or non-blocking scheduling. If waiting is necessary, offload to an appropriate executor and bound waiting task counts.

Virtual threads make blocking easier to manage in some apps, yet request counts, queued bytes, connections, and deadlines still need limits. Many virtual threads waiting indefinitely for tokens still retain request contexts and data.

### 7.4. Retry-After and overload responses

When rejecting, APIs can return:

- HTTP 429 when the client exceeds quotas or rate limits.
- HTTP 503 when the service temporarily cannot accept more load.
- `Retry-After` header when a retry window can be estimated.

Do not give overly short retry times that cause synchronized client retries. With jitter, clients pick a random wait within server guidance. There is no guarantee a request will succeed right when `Retry-After` expires because other requests may consume tokens.

## 8. Combining token buckets with bounded queues and concurrency

### 8.1. Admission before allocating large resources

Rate limits should be checked as early as possible—before allocating large buffers, decoding payloads, or borrowing connections if those steps are unnecessary to determine cost.

Typical flow:

1. Authenticate request and check metadata size.
2. Determine tenant, operation class, and token cost.
3. Check rate budget.
4. Check concurrency slot.
5. Reserve queue/byte budget space if waiting is required.
6. Start processing and allocate resources.
7. Finish work, returning concurrency slots and buffers/connections per lifecycle.

If cost is known only after reading the payload, read bounded chunks and enforce byte budgets during reads. Never materialize the entire body before rate limiting.

### 8.2. Queues are not unbounded burst storage

A token bucket can allow burst B. If all requests enter a queue while consumers are busy, the queue must have capacity compatible with B and memory budgets.

Bound queues by:

- Item count.
- Total payload/outstanding bytes.
- Maximum item age.
- Remaining deadline.
- In-flight item count.

When full, reject or propagate backpressure. Never inflate queue capacity just to hide rate-limit rejections.

### 8.3. Concurrency limits protect active resources

A semaphore can bound executing operations:

    Semaphore inFlight = new Semaphore(80);

    if (!inFlight.tryAcquire()) {
        rejectOverloaded();
        return;
    }

    try {
        processRequest();
    } finally {
        inFlight.release();
    }

This is a simple example. In asynchronous code, release the semaphore only when the operation truly finishes, not when the caller stops awaiting the `Future`. If tasks enter an executor, slot ownership must travel with the task and cleanup must run on completion, cancellation, or removal from the queue.

Rate limits and semaphores govern two orthogonal dimensions. Token buckets control work starting over time; semaphores control work holding resources simultaneously.

### 8.4. Deadline checks before starting work

An admitted task may wait long in a queue. When a worker dequeues the task, check its deadline. If expired, skip expensive processing and release payloads/leases. Never treat already-spent tokens as justification to process a stale request.

Depending on policy, consumed tokens may not be refunded if requests are cancelled post-admission. Refunding tokens in all cases can encourage clients to create and cancel requests to evade rate limits. Choose clear, consistent semantics.

## 9. Limits by tenant, user, and globally

### 9.1. Per-client limits

A global bucket protects aggregate capacity but does not stop one tenant from exhausting all tokens. Dedicated buckets can be granted per API key, tenant, user, or endpoint group.

Cap the number of buckets created. Creating an unbounded limiter object per identity without reclamation turns the limiter table into a memory leak. Use evicting caches, quota registries, or group-based limiters.

### 9.2. Global limits and per-tenant limits

A request may need to clear both checks:

- Per-tenant bucket protects fairness.
- Global bucket protects service capacity.

If one limiter accepts and the other rejects, decide whether consumed tokens are refunded. Refunding requires rollback-capable reservations; simple limiters that deduct immediately may lose those tokens. A coordinated admission controller evaluating multiple buckets handles checks and commits more consistently.

Avoid holding one bucket's lock while waiting on another bucket or making network calls. With distributed quotas, design atomic transactions/scripts or accept bounded inaccuracy.

### 9.3. Fairness and starvation

If all tenants share one queue, a noisy tenant can fill slots and byte budgets ahead of others. Apply:

- Separate queues per tenant or priority class.
- Weighted fair queuing.
- Per-tenant concurrency caps.
- Per-tenant byte budgets.
- Round-robin scheduling.
- Admission reserves for critical traffic.

Fairness adds management overhead and can reduce utilization if one tenant leaves its quota unused. Pick isolation levels matching service requirements.

### 9.4. Multiple replicas and global limits

If each instance has its own bucket at rate r across N replicas, theoretical total rate approaches N × r when traffic distributes evenly and all buckets are active. Configuring 500 requests/second per replica across 8 replicas does not equal a system-wide limit of 500 requests/second.

Approaches:

1. Divide global quota across replicas and update as replica count changes.
2. Use a centralized rate limiter or shared atomic store.
3. Partition quotas by tenant/shard.
4. Use a gateway as a centralized admission point.

Local limiters have low latency and zero network dependencies, though aggregate limits scale with replicas. Centralized limiters enforce clearer global quotas while adding a network hop, bottleneck, and availability dependency. Choose based on precision needs and error tolerance.

### 9.5. Distributed token buckets

A distributed bucket must update tokens and timestamps atomically so multiple instances cannot concurrently spend stale token counts. Use atomic scripts in a shared store or a dedicated limiter service.

Define:

- Time source used for refills.
- Handling for clock skew and store failover.
- Timeouts when calling the limiter.
- Behavior when unavailable: fail-open vs. fail-closed.
- Key expiration and idle bucket handling.
- Quota adjustments during replica scaling or config updates.

Fail-open preserves availability but risks overload when the limiter fails. Fail-closed protects quotas but can reject valid traffic. Base the choice on resource criticality and business risk.

## 10. Controlling bursts by bytes and resource cost

### 10.1. Byte-based tokens

For uploads or streaming, one token per request is insufficient when payload sizes vary. Consume tokens per byte:

- Refill rate: allowed bytes/second.
- Bucket capacity: maximum burst bytes.
- Request cost: actual bytes or bytes permitted to read next.

For example, a 20 MiB/second rate and 8 MiB capacity permit up to an 8 MiB byte burst when full, then sustain an average matching the refill rate.

### 10.2. Per-request size limits

Aggregate byte buckets do not replace max item sizes. A single payload larger than bucket capacity can never be admitted if tokens must be acquired all at once. Enforce per-payload limits or split payloads into small chunks.

When reading unknown-length streams, apply byte tokens chunk by chunk and check total bytes. Never read the entire payload into heap before requesting tokens.

### 10.3. Cost by CPU or operation type

Assign distinct costs to operations with differing CPU/I/O profiles. Simple queries carry low cost; large reports carry high cost. Calibrate costs via profiling and measured throughput.

One token does not necessarily equal one millisecond of CPU. Tokens are logical admission units. When workloads change, update the cost model and verify against CPU, latency, memory, and downstream metrics.

## 11. Tuning token buckets in operations

### 11.1. Signs the rate is too high

Rates may exceed safe capacity when:

- CPU or throttling rises alongside queue depth.
- Active connection pools hit max and waiters climb.
- p95/p99 latency climbs steadily.
- Timeouts and retries rise accordingly.
- Consumers fail to drain queues after bursts.
- Buffers/direct memory grow with backlogs.
- Downstreams report overload or elevated errors.

Lower rates or burst capacities can protect the runtime short-term. However, fix root causes such as slow queries, lock contention, insufficient consumer capacity, or downstream bottlenecks.

### 11.2. Signs the rate is too low

Rates may be too low when:

- Buckets are frequently full.
- CPU and connection pools retain ample headroom.
- Queues rarely accumulate backlogs.
- Latency and error rates are steady.
- Many requests are rejected despite available service capacity.

Never raise rates based solely on low CPU. Another dependency might be the bottleneck. Inspect the full pipeline and check database, network, and downstream capacities.

### 11.3. Safe configuration changes

When updating rates or capacities:

- Validate positive values and maximum bounds.
- Never set burst capacity larger than memory/queue budgets can absorb.
- Specify whether buckets start full or retain current state.
- Avoid simultaneous updates across many replicas causing aggregate bursts.
- Log config versions and change timestamps.
- Monitor rejections, latency, saturation, and queue recovery afterward.

If a bucket currently holds more tokens than the new capacity, clamp tokens down to the new capacity. When refill rates change, define the cutover time and avoid minting unexpected tokens.

## 12. Metrics and alerting

### 12.1. Metrics to track

| Metric | Meaning |
|---|---|
| `rate_limit_allowed_total` | Admitted requests |
| `rate_limit_rejected_total` | Requests rejected for lacking tokens |
| `rate_limit_tokens_available` | Current available tokens |
| `rate_limit_refill_rate` | Configured refill rate |
| `rate_limit_capacity` | Bucket capacity |
| `rate_limit_cost` | Request or group cost |
| `rate_limit_wait_seconds` | Time waiting for tokens if queued/scheduled |
| `in_flight_requests` | Executing operations |
| `queue_items` / `queue_bytes` | Waiting work |
| `oldest_queue_age_seconds` | Age of oldest waiting item |
| `retry_after_seconds` | Suggested retry delay |
| `downstream_latency` | Dependency latency |
| `cpu_throttled_seconds` | Time CPU was throttled |
| `connection_pool_waiters` | Requests waiting for connections |

Never use unbounded-cardinality request IDs or API keys as metric labels. Group by endpoint class, tenant tier, or limiter name; use logs/traces for granular correlation.

### 12.2. Interpreting rejection rates in context

Rising rejection rates do not automatically indicate misconfiguration. They may signal the limiter is protecting the service from an out-of-capacity burst. Cross-check against:

- CPU and memory headroom.
- Queue depth and queue age.
- Concurrency and pool waiters.
- Latency SLOs.
- Downstream errors.
- Client retries after 429/503.

If rejections rise while runtime headroom is plentiful and latency is steady, rates may be too low or the cost model too punitive. If rejections rise alongside saturation, the limiter is likely doing its job.

### 12.3. Monitoring post-burst recovery

After a burst ends, queues and in-flight work should return to baseline. Measure drain times, tasks expiring in queues, buffer/connection hold times, and token recovery speed.

A system may reject enough requests during a burst yet retain stale tasks in queues. Discard and clean up expired tasks instead of letting consumers waste work on valueless requests.

## 13. Testing token buckets

### 13.1. Basic algorithm tests

Given refill rate r and capacity B, verify:

1. Bucket starts full or empty per policy.
2. Valid-cost requests succeed when tokens suffice.
3. Requests are rejected when tokens are insufficient.
4. Bucket never exceeds capacity after idle periods.
5. Tokens refill according to monotonic time.
6. Costs exceeding capacity are always rejected.
7. Multiple concurrent threads never spend the same token twice.

Use controllable clocks in unit tests to avoid real sleeps. Abstracting clocks or passing current timestamps into refill logic makes tests deterministic.

### 13.2. Testing the burst envelope

Generate traffic across varying time windows and verify total accepted cost does not exceed:

\[
B + r \times \Delta
\]

Measure in token cost, not solely request count when requests carry different weights.

Test both full buckets after idle periods and near-empty buckets right after prior bursts. Verify consecutive bursts do not mint tokens beyond capacity.

### 13.3. Concurrency and multi-instance tests

For local buckets, run multiple threads concurrently calling `tryAcquire` and assert capacity is never breached. Across multiple replicas, verify whether effective total rate scales with instance count as expected.

For distributed limiters, test network timeouts, shared store failovers, key expirations, clock skew, and fail-open/fail-closed configs. Confirm limiter errors never yield negative quotas or duplicated tokens.

### 13.4. Backpressure and cleanup tests

Inject bursts exceeding bucket capacity while slowing down consumers. Verify:

- Rejections or queue waits follow policy.
- Queues stay within item/byte capacities.
- Event loops are not blocked.
- Queued requests past deadline are dropped.
- Buffers, leases, and semaphores are released properly when tasks cancel.
- Retries do not immediately trigger a second burst.
- Queues drain back to baseline once load subsides.

## 14. Common design pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Setting refill rate only, unbounded capacity | Bursts accumulate without bound | Use finite bucket capacity |
| Picking overly large capacity | Queues and in-flight work spike | Size to absorption capacity and latency |
| Treating rate limits as concurrency limits | Many requests still run concurrently | Use semaphores or worker caps |
| Treating queues as complete backpressure | Data piles up in upstream layers | Propagate signals to source |
| Blocking event loops waiting for tokens | Starvation and spreading latency | Reject or schedule non-blockingly |
| Using wall clocks to refill | Clock jumps distort rates | Use monotonic clocks |
| Limiting request counts only | Large payloads consume excess bytes | Byte tokens and max item sizes |
| Per-replica local buckets expecting global rate | Total quota multiplies by replicas | Partition quotas or use shared limiters |
| Unbounded per-tenant buckets | Limiter registry grows indefinitely | Evicting caches or quota registries |
| Immediate retries after 429 | Creates retry storms | `Retry-After`, backoff, and jitter |
| Ignoring deadlines | Tasks wait past expiration for tokens | Track remaining budget and queue age |
| Refunding tokens on all caller cancellations | Can be abused to bypass rate limits | Define explicit admission semantics |
| Holding locks while processing requests | Limiter becomes a bottleneck | Short critical sections, process outside |
| Ignoring queue recovery | Stale backlogs hold resources post-burst | Track drain times and cleanup |

## 15. Illustrative scenario

An API handles report generation requests. During peak hours, a group of clients sends thousands of requests nearly simultaneously. The service can steadily sustain roughly 300 report tasks per second. Each task holds a database connection during querying and allocates buffers to aggregate results.

The initial setup had no admission control. Requests went straight into an executor queue. When bursts arrived, the queue grew rapidly, workers held connections long, the pool ran dry, and requests timed out. Client retries drove queue growth further.

The team measured service capacity under healthy load and configured:

- Target refill rate: 240 tokens/second.
- Bucket capacity: 60 tokens.
- Standard reports: 1 token each.
- Large reports: 4 tokens.
- Max concurrency: 40 tasks.
- Queue bounded by item count and total bytes.
- Request deadline: 2 seconds.

When a burst hits, the bucket allows up to 60 token cost immediately. Excess requests receive overload responses with `Retry-After`. Admitted requests then compete for concurrency slots; if unavailable, they wait in a bounded queue only while deadline remains. Expired requests in the queue are dropped and their payloads released.

The team monitors available tokens, rejection rates, in-flight counts, pool waiters, queue age, and database latency. If CPU and database show headroom yet rejections run high, they re-evaluate refill rates. If queue age and pool waiters climb, they lower rates or optimize queries before raising capacity.

After testing, the service holds target latency across committed bursts, the pool is no longer tied up by thousands of waiting requests, and queues drain to baseline after load subsides. These numbers are illustrative; tune them to your actual workload, replica count, and memory budget.

## 16. Pre-deployment checklist

- [ ] Safe throughput measured across the entire dependency chain.
- [ ] Refill rate chosen at or below verified capacity with adequate headroom.
- [ ] Bucket capacity sized to burst duration and queue/concurrency absorption.
- [ ] Token costs defined by request, bytes, or operation type.
- [ ] Costs exceeding bucket capacity rejected or routed to a separate pipeline.
- [ ] Monotonic clock used for refills.
- [ ] Token updates protected atomically across threads.
- [ ] Critical sections kept short; no I/O under locks.
- [ ] Rate limits paired with concurrency limits and bounded queues.
- [ ] Queues bounded by item count, bytes, and age.
- [ ] Backpressure propagated to controllable sources.
- [ ] Event loops never blocked waiting for tokens.
- [ ] Deadlines checked before waiting or starting work.
- [ ] Post-admission caller cancellation semantics defined.
- [ ] Appropriate per-tenant and global quotas configured.
- [ ] Impact of replica counts on total rate accounted for.
- [ ] Fail-open/fail-closed behavior decided for distributed limiters.
- [ ] Appropriate 429/503 and `Retry-After` returned on overload.
- [ ] Tokens, rejections, queues, in-flight, latency, and saturation monitored.
- [ ] Tested for bursts, concurrency, multi-instance behavior, limiter failures, and cleanup.

## 17. Conclusion

Token buckets limit the rate at which work is accepted over time while permitting bounded bursts after idle intervals. Refill rate governs long-term speed; bucket capacity governs instantaneous burst size. Token costs can reflect request counts, bytes, or resource consumption.

When implementing:

1. Measure safe throughput before picking a refill rate.
2. Size bucket capacity to bursts that queues, workers, and memory budgets can absorb.
3. Match token costs to work size or type.
4. Combine rate limits with concurrency limits, bounded queues, and deadlines.
5. Propagate backpressure to sources instead of letting data pile up elsewhere.
6. Manage local vs. global quotas based on replicas, tenants, and availability needs.
7. Monitor rejections, queue recovery, resource usage, and post-burst retries.

A token bucket is an admission control mechanism. It works best when downstream limits are equally bounded and every accepted request has clear completion, timeout, and cleanup paths.
