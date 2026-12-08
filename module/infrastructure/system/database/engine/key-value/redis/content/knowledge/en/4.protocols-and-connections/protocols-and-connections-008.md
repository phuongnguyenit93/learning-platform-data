# Reconnects, Retries, and the Risk of Duplicate Command Execution

Redis is commonly used to store caches, counters, session state, coordination locks, and data for asynchronous processing. These applications communicate with Redis over TCP connections (or TLS over TCP), usually through a connection pool or an auto-reconnecting client. Because networks, client processes, and servers can all experience failures, **recovering a connection does not mean knowing for sure whether the previous command ran**.

This document focuses on three decisions that must be kept separate: recovering the transport channel, retrying a request, and ensuring business side effects happen only the intended number of times. This is a core part of building reliable Redis applications alongside understanding data structures, TTLs, replication, and Redis Cluster.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish connection errors, timeout errors, and an **unknown execution outcome** of a Redis command.
- Explain why retrying commands like `INCR`, `LPUSH`, or `XADD` can mutate data multiple times.
- Classify retryable commands by idempotency (repeating the same request without multiplying the intended side effect).
- Design bounded retry mechanisms with backoff and request IDs to prevent duplicate processing.
- Identify the limits of Lua scripts, transactions, Redis Streams, persistence, and failover with respect to this problem.

## 2. Why does a timeout not mean the command failed?

For a regular command, the client sends a request over the Redis Serialization Protocol (RESP), Redis processes the command, and then sends a reply. TCP delivers bytes in order over an active connection, yet does not provide the application with a durable log confirming a business transaction completed.

```mermaid
sequenceDiagram
    participant A as Application
    participant R as Redis
    A->>R: INCR orders:paid
    Note over R: Counter increments from 10 to 11
    R--xA: Reply 11 is lost
    Note over A: Timeout; unsure if command ran
    A->>R: INCR orders:paid (retry)
    Note over R: Counter increments from 11 to 12
    R-->>A: 12
```

The application only wanted to record one successfully paid order, yet one business request incremented the counter twice. Looking solely at the final call, the application sees a successful Redis command and easily misses the extra write.

Failure points where errors can occur:

| Point of failure | What can be known | Consequence when retrying |
| --- | --- | --- |
| Connection could not be established; command never sent | That call never reached Redis | Safe to send after reconnecting, if certain there was no prior transmission |
| Client wrote bytes to socket, then connection dropped | Unsure whether Redis received everything or executed | Must treat the outcome as **unknown** |
| Redis executed; reply lost on return path | Side effect occurred yet client does not know | Resending a non-idempotent command creates the side effect again |
| Client received a success reply | Evidence the command was processed by the responding server | Does not automatically imply data survives all failover scenarios |
| Command was explicitly rejected before execution | Can determine the request was not applied, depending on error type | Can fix root cause and retry, considering any related command sequence |

**Successfully writing bytes to a socket is not confirmation that Redis executed the command.** Likewise, a Future timeout, client-side cancellation, or socket closure does not automatically undo a command running on Redis. Especially with pipelining, a subset of commands in the batch may have executed while the full set of replies never reached the application.

An internal API should distinguish at least three states:

- `SUCCESS`: received a valid success reply matching the request.
- `FAILED`: evidence the request was not applied or was explicitly rejected.
- `UNKNOWN`: insufficient evidence to confirm whether it was applied, e.g., a timeout after the command could have been sent.

Do not turn every `UNKNOWN` into `FAILED`, and do not treat every network exception as grounds for unconditional replay.

## 3. Reconnecting differs from re-executing

**Reconnect** means re-establishing the transport channel or recovering a connection managed by the client. **Retry** means making another attempt to send the business request. A Redis client may support auto-reconnecting without automatically replaying all in-flight commands; other clients queue commands during disconnects or have configurable replay policies depending on version.

Therefore, when using a Java client like Jedis or Lettuce, verify these actual behaviors:

1. Are commands sent while disconnected rejected, queued, or blocked waiting for reconnect?
2. Are commands **awaiting a reply** when a socket drops failed, kept pending, or automatically replayed?
3. Does a timeout only expire the caller's wait, or does it also affect the outbound queue?
4. How does the connection pool detect and replace broken connections?
5. Are retries implemented at the driver layer, inside a framework, or in custom application code?

If the driver, service layer, HTTP gateway, and message consumer all retry independently, a single request's execution attempts can multiply. For example, each layer retrying up to three times can produce far more actual dispatches than expected. You must manage an **end-to-end retry budget**.

### 3.1. Connection-bound state

A new TCP connection does not preserve all state from the old connection. Depending on operational mode, the client or application must re-establish authentication, database selection, client name, and connection-scoped modes such as `READONLY`, client-side caching/tracking, or Pub/Sub subscriptions. Libraries may restore some of these automatically, yet never assume all state recovers automatically.

Specifically:

- `WATCH` monitors keys per connection; disconnecting drops that transaction context.
- `MULTI` and queued commands inside a transaction cannot simply resume on a new connection as if nothing happened.
- Pub/Sub subscribers may need to re-subscribe; messages published during downtime do not automatically reappear.
- Blocking commands like `BLPOP` or `XREADGROUP BLOCK` must be handled according to actual state after reconnecting, avoiding the assumption that the earlier wait had no effect.
- When Redis Cluster topology changes, clients may receive `MOVED` or `ASK` and must route to the appropriate node; this differs from blindly resending a command after an ambiguous timeout.

### 3.2. Distinguishing execution guarantees

| Approach | Meaning at request level | Trade-off |
| --- | --- | --- |
| *At-most-once attempt* | Do not automatically resend a call with an unknown outcome | Avoids one source of duplicates, yet the command may never have been applied |
| *At-least-once delivery/attempt* | Keep resending until acknowledged, while the system remains available | Can execute multiple times |
| *Effectively-once effect* | Allows resending, yet recognizes identical requests and blocks duplicate effects | Requires designing idempotency, retention windows, and data scope appropriately |

Absolute "exactly once" cannot be achieved merely via auto-reconnect or increasing retry counts. The practical target is typically **one business effect per request ID** within a defined scope and operational assumptions.

## 4. Which commands are safe to retry?

Idempotency is about the **effect of executing multiple times**, not merely whether two replies look identical. You must also consider concurrent operations from other clients, TTLs, and business meaning.

| Command / group | Notes when replaying the same request |
| --- | --- |
| `GET`, `HGET`, `EXISTS` | Read-only; does not directly mutate data. Results can differ if data changes between calls |
| `SET k v`, `HSET h f v` | Rewriting the same value usually yields the same final state without concurrent writes; repeated `SET` can still overwrite newer updates |
| `SADD s member` | Adding the same member multiple times creates no duplicates; the returned new-member count can change |
| `INCR`, `DECR`, `INCRBY`, `HINCRBY`, `ZINCRBY` | Each execution advances the counter or score once more; **not idempotent** |
| `LPUSH`, `RPUSH`, `XADD ... *` | Each dispatch can append another list item or stream entry; **not idempotent** |
| `LPOP`, `RPOP`, `BLPOP`, `GETDEL` | Can consume or delete different data on each call; **not idempotent** |
| `EXPIRE k seconds`, `SET k v EX seconds` | Replaying pushes the expiration timestamp further out; should not be viewed as strictly time-idempotent |
| `SET k v NX` | Conditional, aiding deduplication in certain problems; a replay may get a different result, and TTL or deletion changes guarantees |
| `EVAL`, `FCALL`, `MULTI/EXEC` | Not automatically idempotent; depends on internal commands and business checks |

For example, with `SET order:123 status:paid`, overwriting `paid` again might look harmless. Yet if another process already transitioned the status to `refunded`, a late retry could overwrite `refunded` back to `paid`. Here you need **version or valid state-transition conditions**, not just syntactic command idempotency.

A simple rule of thumb: **if a command accumulates, consumes, creates new items, or performs relative time updates, treat it as unsafe to auto-replay by default** until deduplication is in place.

## 5. Example: incrementing an order counter once per request

Suppose a service receives an "order `ord-123` paid" event and uses Redis to increment a counter:

```redis
INCR orders:paid-count
```

If a timeout happens after Redis increments the count, repeating `INCR` increments it a second time. Reading `GET orders:paid-count` after the timeout cannot prove which increment belonged to `ord-123` because other orders may be processed concurrently.

### 5.1. Using a stable request ID and atomic checking

The application needs a `requestId` that remains stable across every retry of the **same business action**, such as `pay:ord-123`. Do not generate a new UUID on each retry, as doing so treats every retry as a brand-new action.

We use two Redis keys:

- `idem:{shop42}:pay:ord-123`: stores the first processing outcome for the request ID.
- `orders:{shop42}:paid-count`: the counter to update.

The Lua script below reads the idempotency marker, increments the counter if unprocessed, and records the result. It executes via `EVAL` or as a Redis Function through the client:

```lua
-- KEYS[1] = idem:{shop42}:pay:ord-123
-- KEYS[2] = orders:{shop42}:paid-count
-- ARGV[1] = 86400 (marker retention time, in seconds)

local ttl = tonumber(ARGV[1])
if not ttl or ttl < 1 or ttl ~= math.floor(ttl) then
    return redis.error_reply('TTL must be a positive integer')
end

local previous = redis.call('GET', KEYS[1])
if previous then
    -- Already processed: return previous result without incrementing counter.
    return {0, previous}
end

local count = redis.call('INCR', KEYS[2])
redis.call('SET', KEYS[1], tostring(count), 'EX', ttl)

-- 1 = newly processed; 0 = request ID already existed.
return {1, tostring(count)}
```

Provided data and keys remain intact on the same primary:

1. On first receipt of `pay:ord-123`, the script sees no idempotency key, increments the counter once, stores the result for 86,400 seconds, and returns `{1, "1"}` (if the counter started at 0).
2. If the first reply is lost, the client resends **the same request ID**. The script finds the existing key and returns `{0, "1"}` without incrementing further.
3. Another payment request must carry a different request ID, allowing it to increment the counter legitimately.

Lua scripts are executed sequentially by Redis relative to other commands, so two concurrent requests using the same idempotency key cannot both pass the `GET` check. This is a major advantage over checking `EXISTS` and then sending `INCR` as two separate commands.

**In Redis Cluster, all keys accessed within a script must reside in the same hash slot**. The key pair above uses the shared hash tag `{shop42}`. Clients must also pass the full key list through `KEYS`; do not dynamically construct unpassed keys inside the script.

### 5.2. Scope of guarantees and real-world limits

The mechanism above provides deduplication **while the idempotency key remains retained** and the required state exists. It should not be described as permanent or unconditionally durable:

- **TTL expiration:** if the same request ID is resent after 24 hours, Redis may treat it as a new request and increment again. Choose retention duration based on retry windows, message replay spans, and business rules; some transactions require durable key storage in a persistent database.
- **Eviction / key deletion:** if the idempotency key is evicted from memory or deleted, duplicate detection is lost. Select memory policies and storage approaches carefully.
- **Failover / data loss:** the primary may have replied successfully while the counter update or idempotency record had not yet replicated to the promoted replica or been durably persisted. Asynchronous replication and persistence settings bound these guarantees. `WAIT` can narrow some data-loss windows, yet it does not turn Redis into a distributed "exactly once" transaction.
- **Runtime errors inside Lua:** script atomicity primarily prevents other clients' commands from interleaving; **it does not automatically roll back prior writes if the script errors partway through**. Validate arguments, data types, overflows, and resource conditions before writing; do not treat Lua as a full rollback transaction.
- **Reusing a request ID with different content:** if `pay:ord-123` is reused for two different business operations, the mechanism skips the second one. Real systems should also record a fingerprint of the operation type, tenant, and key payload fields, returning an error on same-ID payload mismatches.

When orders, payments, or monetary balances must remain exact across failovers and disaster recovery, enforce unique constraints by business ID in a **suitably durable, transactional source of truth**. Redis can serve as a cache, fast processing state, or supplementary deduplication filter.

### 5.3. Common anti-pattern: setting a flag before updating

```text
SET idem:pay:ord-123 1 NX EX 86400
    | if succeeded
    v
INCR orders:paid-count
```

If the application crashes after `SET NX` succeeds yet before `INCR`, retries see the flag already present and **never increment the counter**. Reversing the two commands opens a window to increment twice. That is why marking and mutating must be coordinated atomically within the same data boundary, with clear awareness of failure modes and durability limits.

## 6. Designing retry policies by error category

Do not slap a blanket "retry all exceptions" annotation onto every Redis operation. A useful decision table:

| Situation | Appropriate action |
| --- | --- |
| Unable to connect **before sending** | Retry establishing the connection and send the request, with an attempt cap |
| Timeout / socket drop after transmission became possible | Treat outcome as `UNKNOWN`; only auto-resend if the operation is idempotent or guarded by a deduplicating request ID |
| Redis returns error due to bad arguments, wrong type, or bad command | Fix application/data bug; resending as-is is usually futile |
| Overloaded, connection limit hit, endpoint temporarily unavailable | Backoff with jitter, bounded duration, and bounded pending requests |
| Cluster redirect `MOVED` / `ASK` | Use the client's Cluster routing logic, obeying error semantics and per-command replay policies |
| Needing to re-run a transaction or Lua script after lost reply | Do not auto-replay without evaluating idempotency of the **entire side effect** |

A practical policy should include all of these elements:

1. **Operation classification:** pure read, idempotent write, non-idempotent write, or request-ID guarded operation.
2. **Budgets:** attempt limits and a total request deadline covering connection wait time, not merely a single command timeout.
3. **Exponential backoff + jitter:** reduce synchronized retry spikes when Redis recovers; e.g., randomized waits around 50 ms, 100 ms, 200 ms within the remaining budget.
4. **Load shedding:** bound pending/queued commands and pair with a circuit breaker if needed; never accumulate unbounded queues that flood Redis upon reconnect.
5. **Unknown outcomes:** return an internal status code enabling lookup or reconciliation rather than claiming "definitely unprocessed."
6. **Consistent request ID:** propagate the same ID across HTTP, worker, Redis client, and retry layers.

Java service pseudocode example:

```java
// Pseudocode: redisExecutor and retryPolicy are application-defined APIs.
String requestId = command.getRequestId(); // Generated once at system boundary

for (int attempt = 1; attempt <= 3; attempt++) {
    try {
        return redisExecutor.executeIdempotently(
            requestId, command.getBusinessPayload());
    } catch (ConnectionProblemOrTimeout ex) {
        if (attempt == 3 || retryPolicy.deadlineReached()) {
            return Result.UNKNOWN; // Needs reconciliation via requestId
        }
        retryPolicy.backoffWithJitter(attempt);
    }
}
```

This is **pseudocode**, not a built-in Jedis/Lettuce API. The decisive piece is `executeIdempotently`: that method must implement true duplicate-effect protection. If replaced with a raw `INCR`, the loop can still increment multiple times. In real production code, avoid blocking event-loop or sensitive threads merely to sleep between attempts.

### 6.1. It's not just Redis errors

Suppose the system receives an HTTP request, writes to Redis successfully, and then the HTTP response is lost. The user or gateway may resend the **entire HTTP request**. A rock-solid Redis connection still will not stop duplicate effects. Therefore, request IDs should be assigned at the business boundary (such as a payment event ID or API idempotency key) and propagated across all layers; generating a fresh random ID per Redis call is insufficient.

## 7. Transactions, pipelining, and Lua do not solve retries by themselves

### 7.1. MULTI/EXEC

`MULTI` queues commands into a transaction; `EXEC` tells Redis to run them sequentially without interleaving commands from other clients. If the `EXEC` reply is lost, the client still cannot know for sure whether the transaction was applied. Replaying the entire transaction can increment counters or append items multiple times.

`WATCH` enables optimistic change checks for conditional transactions. When `EXEC` aborts because a watched key changed, the application can re-read state and recompute the transaction. Yet that is a different code path from a timeout where `EXEC` may have already run; the two cases must not be lumped together as "just rerun."

Redis transactions also do not roll back all errors from commands executing inside `EXEC`. When designing retries, examine the outcome of each involved operation and business rule.

### 7.2. Pipelining

Pipelining cuts round trips by sending multiple commands before waiting for replies. It does not turn those commands into an atomic transaction. When a connection drops mid-batch, some commands may have already been processed by Redis while the client missed the replies. Retrying the **entire pipeline** can duplicate a subset of the batch.

A safer approach is attaching IDs to each non-idempotent write or designing batches with ID-based status lookup, rather than equating a network error with the entire batch never running.

### 7.3. Lua script / Redis Function

Lua bundles check-and-update steps into a single execution isolated from other clients. However, if the script itself is resent after having executed, that script can increment a counter a second time unless it checks a request ID. Atomicity and idempotency are **two distinct properties**.

## 8. Redis Streams, queues, and redelivered messages

With Redis Streams, consumer groups track delivered yet un-`XACK`ed entries via the Pending Entries List (PEL). A consumer may:

1. Receive an entry via `XREADGROUP`.
2. Execute business processing successfully.
3. Lose connection before sending or receiving `XACK` confirmation.
4. Later see the entry redelivered from pending or claimed by another consumer.

Thus a consumer can process the **same entry multiple times**, even without Redis creating new stream entries. That is a different duplication source from retrying `XADD *` and creating **multiple new entries**.

Recommended processing flow when avoiding lost work:

```mermaid
flowchart TD
    A[Receive entry from Redis Streams] --> B{Event ID already processed?}
    B -- Yes --> E[XACK if still pending]
    B -- No --> C[Execute business logic with dedup]
    C --> D{Side effect durably confirmed?}
    D -- Yes --> E
    D -- No or unknown --> F[Keep pending for reconciliation or controlled retry]
```

Do not `XACK` before the business effect is reliably recorded if dropping tasks is unacceptable. At the same time, when the effect succeeded yet `XACK` failed, deduplication must still recognize the redelivered read.

Redis Pub/Sub has different semantics: messages are normally not retained for absent subscribers. Reconnecting and re-subscribing does not recover missed messages. If you need history, pending tracking, and reprocessing, consider Streams or a queue system with matching guarantees.

## 9. Operations, observability, and troubleshooting

During widespread connection failures, the goal is knowing **what was retried, why, and whether the same request caused multiple effects**.

Track these metrics and traces:

| Observation | Purpose |
| --- | --- |
| Reconnects, timeouts, refused connections | Detect network, pool, or Redis instability |
| Retry rate by command type and cause | Spot overly broad retry policies or retry storms |
| Pending commands, client queue depth, latency | Identify load accumulation during disconnects |
| Request ID repeat hits (`dedupe hit`) | Quantify duplicate requests and deduplication effectiveness |
| `UNKNOWN` outcome counts and reconciliation lag | Monitor requests with unresolved outcomes |
| Redis `INFO clients`, `INFO stats`, and related metrics | Correlate connection pressure, rejected connections, and server activity |
| Request ID traces in logs/tracing | Correlate HTTP retries, consumer retries, and Redis calls of one business operation |

Request IDs have very high cardinality: include them in logs/traces under appropriate data-protection policies, and **do not** put every request ID into metric labels where it will explode cardinality. Avoid running `MONITOR` continuously in production Redis due to overhead and exposure of command payloads; prefer metrics and selective tracing.

Diagnostic procedure when detecting abnormal counter inflation:

1. Identify the business ID, timestamp, affected keys, and expected value from the source of truth.
2. Correlate timeout logs, reconnects, per-layer retry counts, and executions sharing the same ID.
3. Audit idempotency mechanics: was the ID preserved, was TTL long enough, and could eviction or failover have dropped the key?
4. Determine whether the error stayed confined to Redis metrics or propagated into real effects such as emails, charges, or orders.
5. Correct numbers with controlled actions and fix retry/idempotency logic; do not blindly replay a batch of corrective commands before reconciling.

## 10. Scenario exercises

**Scenario A — View counter.** Every view calls `INCR view:article:42`. Network drops after Redis incremented. If approximate analytics are acceptable, a simple policy with quantified error bounds works. If exact per-event counting is required, an event ID or source of truth is needed for deduplication. Clearly state the accuracy level the product actually requires.

**Scenario B — Seat reservation.** The system calls `DECR available:seat:show7`, times out, and retries. Two decrements could reserve two seats. Propose a design using a booking ID, checking seat availability and booking state inside an appropriate atomic boundary; relying solely on `DECR` and retries is insufficient.

**Scenario C — Streams consumer.** A worker writes its result to a database and crashes before `XACK`. Another worker claims the entry and reruns it. Point out where to place a unique constraint on event ID in the database, when to `XACK`, and how to handle a database commit succeeding without the application receiving confirmation.

**Scenario D — Cache read.** `GET session:123` times out. Reads are normally safe to retry, yet if the session mutates between two reads, results can differ. Explain why "safe to retry" does not mean "the read result is guaranteed unchanged."

## 11. Checklist before shipping retries to production

- [ ] Identified which commands can cause duplicate side effects and where the business source of truth lives.
- [ ] Separated timeouts/network failures from cases with certain proof a command never ran.
- [ ] Verified actual reconnect, queuing, and retry behavior of the exact Redis client version in use.
- [ ] Non-idempotent operations carry stable request IDs, duplicate-handling rules, and checks for same-ID different-payload mismatches.
- [ ] Idempotency retention covers the retry window; eviction, persistence, replication, and failover have been evaluated.
- [ ] Scripts and multi-key operations obey Redis Cluster slot rules; post-write script errors are accounted for.
- [ ] Retries enforce deadlines, attempt caps, jittered backoff, and client-side load limits.
- [ ] System records `UNKNOWN`, monitors dedupe hits, and has a reconciliation path when needed.
- [ ] Tested the **"Redis executed yet reply was lost"** scenario, not only disconnecting prior to sending.

The key principle is that a Redis request may have **already produced side effects even when the client receives an error**. Therefore, reconnecting restores communication capability; retrying decides whether to send the request again; and business correctness relies on idempotency design, atomic boundaries, and reconciliation capability.
