# Designing Keys, Consumer Groups, and Message Partitions

Redis Streams stores messages in a data structure attached to a Redis key. Consumer groups add a mechanism for distributing messages and tracking records that have been delivered but not yet acknowledged. As load grows, applications often split one business stream into multiple Streams, called logical partitions.

Three decisions must go together: which Stream key a message belongs to, which groups consumers use, and what rule routes a message to a partition. They determine scalability, ordering scope, failure recovery, and operational cost. This lesson uses an order-event processing system to connect these decisions into a concrete design.

## 1. Processing Model and Units to Distinguish

Suppose the order service emits `OrderCreated`, `OrderPaid`, and `OrderCancelled`. Both the billing service and the analytics service need to read those events.

| Concept | Meaning in Design | Example |
|---|---|---|
| Business stream | Set of events sharing a purpose and data contract | Order lifecycle events |
| Logical partition | A slice of the stream, mapped by the application to one Stream | Partition `p07` |
| Stream key | Physical address of a Redis Stream | `msg:{prod|commerce|orders|v1|p07}:stream` |
| Consumer group | Read progress and delivery ledger of one consumer side on one Stream | `billing-v1` |
| Consumer | Worker identity inside a group | `billing-pod-a-worker-1` |
| Stream message ID | Position of a record within a Stream | `1795900000000-0` |
| Business event ID | Stable identity of an event across resends | `evt-order-815-paid-1` |

Within a group, consumers compete to receive new messages. If there are two groups `billing-v1` and `analytics-v1`, each group can read all retained records at its own pace. A message acknowledged in `billing-v1` does not mark it acknowledged in `analytics-v1`.

Groups with the same name on two Streams are still two independent objects. Redis does not automatically merge them into a global group, does not rebalance partitions, and has no partition-assignment mechanism like some dedicated broker systems.

```mermaid
flowchart LR
    P[Order Producer] --> R[Select partition by orderId]
    R --> S0[Stream p00]
    R --> S1[Stream p01]
    S0 --> B0[Group billing-v1 on p00]
    S1 --> B1[Group billing-v1 on p01]
    S0 --> A0[Group analytics-v1 on p00]
    S1 --> A1[Group analytics-v1 on p01]
    B0 --> W0[Billing workers]
    B1 --> W0
    A0 --> W1[Analytics workers]
    A1 --> W1
```

Redis Pub/Sub fits instant notifications when history or a delivery ledger is not needed. Streams fits better when replay, tracking unfinished work, and consumer recovery are required. However, using Streams does not automatically create a zero-loss guarantee: protection still depends on persistence, replication, producer confirmation timing, and application handling.

## 2. Designing Key Names from Operational Needs

A convention you can use for the example system is:

```text
msg:{<environment>|<domain>|<topic>|<routing-version>|<partition>}:stream
```

Examples:

```text
msg:{prod|commerce|orders|v1|p07}:stream
msg:{prod|commerce|orders|v1|p07}:dlq:billing-v1
msg:{prod|commerce|orders|v1|p07}:dedup:billing-v1:evt-order-815-paid-1
```

Each component plays a distinct role:

- `environment` prevents mixing data across environments if they share a Redis system.
- `domain` and `topic` show ownership and business area, helping locate the right key during investigations.
- `routing-version` identifies the generation of the partitioning rule; it does not necessarily match the payload schema version.
- `partition` identifies the Stream to read, metrics to monitor, and scope to recover.
- Suffixes distinguish the main Stream, error Stream, and auxiliary data.

Do not put tokens, emails, phone numbers, or secret data in key names. Key names frequently appear in logs, monitoring tools, and diagnostic sessions. If using user-supplied IDs, normalize or encode them to prevent delimiters and braces from altering the key-naming convention.

### 2.1. Hash Tags and Multi-Key Operation Scope

In Redis Cluster, a key name is mapped to a hash slot. With a valid hash tag, Redis uses only the portion inside the recognized `{...}` pair to compute the slot. Therefore, the three example keys above share a slot because they share the tag `prod|commerce|orders|v1|p07`.

Co-locating the main Stream and auxiliary data in the same slot helps when an operation must touch multiple keys, such as writing to a DLQ and acknowledging the original message via a transaction or Lua. Keys sharing a slot are a prerequisite for such multi-key operations in Cluster.

Conversely, if every partition uses the tag `{orders}`, all keys land in the same slot. You get multiple Stream names, yet write load concentrates on the same slot and primary node at that time. That is not a way to distribute write load across multiple nodes.

Two different tags can also hash to the same slot. A tag is input to the hash function, not a slot ID, and does not guarantee each partition sits on a separate node. Actual load distribution must be verified in the running Cluster.

### 2.2. TTL Can Delete a Stream's Entire Tracking State

TTL applies to the entire Stream key. When the key expires, all records, consumer groups, and pending entries attached to that Stream are also lost. Therefore, do not set a short TTL on an active Stream just to cap storage.

To bound history, use a trimming policy suited to replay needs and recovery time. TTL is usually better suited for auxiliary data with a clear lifecycle, such as a time-bounded deduplication marker. Even then, the lifetime must cover the period during which the same event can still be replayed.

## 3. Designing Consumer Groups by Business Ownership

A pragmatic rule is one group per independent business process that needs to receive every event within its scope. Deployment instances of the same process share that group to split load.

| Need | Suitable Design | Consequence |
|---|---|---|
| Multiple billing workers sharing work | Same `billing-v1`, different consumers | Each new message is delivered to one consumer in the group |
| Billing and analytics both receiving events | Two independent groups | Independent progress and acknowledgements |
| Replacing a billing pod | Keep the group, change consumer identity | Group history continues to exist |
| Running an independent replay | Dedicated group, explicitly chosen start point | Does not alter the serving group's progress |
| Migrating to a pipeline with new side effects | Clear group and cutover design | Reprocessing may occur if both pipelines run concurrently |

Do not create a new group on every application startup if instances need to share work. Every new group can re-read history and produce extra side effects. Also do not place two services with different responsibilities into the same group if both need to see every event: otherwise they will split messages between each other.

Consumer names should distinguish actual running instances and workers. Two processes sharing a name merge their pending info and operational visibility, making it hard to tell who is processing what. Run-scoped names aid incident diagnosis, but old consumers must be cleaned up in a controlled manner to prevent the list from growing unbounded.

Do not use `XGROUP DELCONSUMER` as an unconditional garbage-collection command. If a consumer still has pending entries, deleting the consumer can leave those pending entries without a normal claim path. Process or transfer ownership of pending entries first, verify, and only then delete consumers no longer needed.

## 4. Choosing a Group's Starting Point Deliberately

Create groups before deploying consumers. Example for one partition:

```redis
XGROUP CREATE msg:{prod|commerce|orders|v1|p07}:stream billing-v1 0 MKSTREAM
XGROUP CREATE msg:{prod|commerce|orders|v1|p07}:stream analytics-v1 $ MKSTREAM
```

- `0` lets the group read from the beginning of the history currently retained in the Stream.
- `$` sets the starting point to the end of the Stream at group creation time; the group will receive records added afterward.
- `MKSTREAM` creates an empty Stream if the key does not exist yet.

Reading from the start does not recover records previously trimmed or lost. Reading from the end is also not a safe default: if a producer already emitted events before the group was created, a group starting at `$` skips that history.

The group name must be created on every partitioned Stream. With 16 partitions and two pipelines, 32 group objects must be managed. Initialization should be idempotently repeatable: distinguish "group already exists" errors from connection, wrong-type, or permission errors. Do not catch all errors and treat initialization as succeeded.

Do not use deleting and recreating a group as a routine recovery mechanism. That action discards current read state and pending entries, potentially causing reprocessing or skipped messages depending on the new start point.

## 5. Normal Delivery Flow and the Pending Entries List

Producer adds an event:

```redis
XADD msg:{prod|commerce|orders|v1|p07}:stream * eventId evt-order-815-paid-1 eventType OrderPaid schemaVersion 1 orderId order-815 occurredAt 2026-11-29T10:15:00Z payload "{\"amount\":420000,\"currency\":\"VND\"}"
```

`*` tells Redis to generate the message ID. Fields like `eventId`, `eventType`, `schemaVersion`, and `orderId` are an application-defined data contract; Redis does not validate them. The example uses `redis-cli` string syntax. A Java client should pass fields and values via the client's API rather than concatenating command strings.

A worker receives new undelivered messages in the group:

```redis
XREADGROUP GROUP billing-v1 billing-pod-a-worker-1 COUNT 20 BLOCK 2000 STREAMS msg:{prod|commerce|orders|v1|p07}:stream >
```

The `>` symbol requests new messages for the group. When delivered in normal mode, the record is added to the group's Pending Entries List, abbreviated PEL, and assigned to the receiving consumer.

After business processing completes:

```redis
XACK msg:{prod|commerce|orders|v1|p07}:stream billing-v1 1795900000000-0
```

The ID in the ack command must come from the actual read result; the ID above only illustrates the format. `XACK` removes the group's pending entry, does not delete the record from the Stream, and does not affect pending entries of other groups.

The flow needs three clear steps:

1. Receive the message ID along with the envelope and payload.
2. Execute or confirm completion of the business side effect.
3. Acknowledge the exact message ID in the right Stream and right group.

If you acknowledge before step 2 and the process dies, the group may lose the chance to retry the unfinished side effect. If step 2 succeeds but the process dies before step 3, the message may be redelivered. Standard design must accept at-least-once delivery and make side effects idempotent.

Avoid `NOACK` for work requiring recovery: skipping pending tracking gives up a critical part of failure redelivery.

## 6. Event ID, Idempotency, and Transaction Boundaries

A Stream message ID works well to identify a record within one Stream. It does not replace a business event ID in every situation. A producer experiencing a timeout can resend the same event with another `XADD *`, creating two message IDs for the same business action.

Therefore, producers should preserve `eventId` across send attempts for the same event. Consumers use an idempotency key tied to the handler, such as the pair `(billing-v1, eventId)`.

If the side effect lives in a relational database, one processing pattern is:

```text
BEGIN DATABASE TRANSACTION
    attempt to insert (handler, eventId) into processed_event table with unique constraint
    if already exists: do not re-apply business change
    if not yet present: apply business update in same transaction
COMMIT
XACK exact Stream, group, and message ID
```

The database's unique constraint and transaction prevent two consumers from applying the same event. If the Redis ack fails after commit, the retry recognizes the event ID is already complete and acknowledges again.

A Redis key created with `SET ... NX EX ...` does not by itself solve atomicity between Redis and an external database. If you mark processed and die before updating the database, work can be missed. If you update first and die before writing the marker, the side effect can repeat.

Similarly, Lua or Redis transactions only cover state inside Redis and must obey Cluster slot limits. They do not turn an external payment API call into part of a Redis transaction. For APIs supporting idempotency keys, pass the event ID or a stable operation ID to that API.

The idempotency marker retention window must cover retries, outages, and allowed replays. If six months of history can be replayed while the deduplication marker lives for only one day, another business mechanism is needed to prevent re-applying completed changes.

## 7. Partitioning by a Stable Business Key

Suppose the requirement is that events for the same order go to the same Stream. Choose `orderId` as the routing key, then compute:

```text
partition = stableHash(orderId) mod partitionCount
```

The hash function, encoding, partition count, and partition formatting must be standardized across all producers. If each service picks its own way, the same `orderId` can land in different Streams.

The Java example below uses SHA-256 to express a deterministic contract independent of process-random seeds:

```java
import java.math.BigInteger;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Locale;

public final class OrderPartitioner {
    private OrderPartitioner() {}

    public static int partitionOf(String orderId, int partitionCount) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("orderId is required");
        }
        if (partitionCount <= 0) {
            throw new IllegalArgumentException("partitionCount must be positive");
        }
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(orderId.getBytes(StandardCharsets.UTF_8));
            return new BigInteger(1, digest)
                    .mod(BigInteger.valueOf(partitionCount))
                    .intValueExact();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 is unavailable", e);
        }
    }

    public static String streamKey(String orderId, int partitionCount) {
        int partition = partitionOf(orderId, partitionCount);
        String partitionName = String.format(Locale.ROOT, "p%02d", partition);
        return "msg:{prod|commerce|orders|v1|" + partitionName + "}:stream";
    }
}
```

The example uses SHA-256 for contract clarity. Another hash function can be chosen if producers agree on the algorithm and share test vectors. Do not casually use `Math.abs(hash) % n`: the minimum integer value can still remain negative after `abs`.

You must also specify whether `orderId` is case-sensitive, Unicode-normalized, and whether valid whitespace is allowed. Only trim or lowercase if the business contract allows it; changing normalization can also change the partition.

### 7.1. Routing Key Choice Determines Hot Spots

| Routing Key | What Stays Together | Main Risk |
|---|---|---|
| `orderId` | All events of one order | One extremely hot order still sits on one partition |
| `customerId` | Events of one customer | A large customer can cause load skew |
| `tenantId` | All events of one tenant | One large tenant can dominate traffic |
| Random ID per event | Relatively even spread | Events of the same entity are split, hard to preserve order |

If you only need per-order ordering, using `tenantId` may pack too much unrelated work into one place. For large tenants, you can hash the pair `(tenantId, orderId)` to spread across orders, and manage tenant quotas at a separate layer.

Creating one Stream per tenant isolates retention policies and ownership, but the number of keys, groups, read loops, and metrics can grow rapidly. That is an operational trade-off to calculate using actual tenant counts and pipeline counts, not a blanket convention for every system.

## 8. Same Partition Does Not Guarantee Completion Order

A Stream orders records by message ID. IDs generated in one Stream do not establish a global order across Streams. `occurredAt` in the payload also does not force Redis to reorder records by business time.

Even within one Stream, a consumer group can deliver two consecutive messages to two different consumers. The consumer receiving the later record may finish first. Retries and pending claims can also bring an older event back after a newer event has already been processed.

Example:

```text
Stream:      OrderCreated(1) -> OrderPaid(2)
Consumer A:  receives (1), processes slowly
Consumer B:  receives (2), finishes before A
```

If the application needs strict per-partition processing order, there must be a mechanism ensuring only one worker has sequential processing rights for that partition at a time. When transferring ownership, resolve pending and in-flight work before continuing with new records. Redis consumer groups alone do not provide this partition exclusivity.

If using leases to coordinate workers, lease expiration does not automatically stop a stalled old worker that wakes up. For sensitive side effects, you may need a fencing token checked by the target system, or business version checks to reject stale updates.

Another option is allowing parallel reads while enforcing per-entity control: events carry `aggregateVersion`, and the consumer only applies the next version, holds or retries early events, and ignores already applied versions. In that case, you need policies for version gaps, wait timeouts, and missing events.

Even a single consumer can break ordering if it submits an entire batch to a thread pool and acknowledges in completion order. The execution model in Java must match the chosen ordering requirement.

## 9. Reading Multiple Partitions on Redis Cluster

A single `XREADGROUP` command can specify multiple Streams, but on Redis Cluster all keys in the same command must share the same slot. Streams using different partition hash tags normally do not satisfy this condition. Putting them all under one tag just to read together defeats the goal of spreading load.

Common designs are:

- Maintain the list of partitions and corresponding Streams in configuration or a coordination layer.
- Read each Stream with its own read loop or assign one worker to manage a set of partitions.
- Use a Cluster-aware Redis client and handle topology changes properly.
- Dedicate appropriate connections for blocking commands; do not use a blocked connection expecting it to serve all other concurrent operations.
- Limit in-flight messages and newly fetched batches according to downstream capacity.

The number of read loops does not have to equal OS thread count if the client uses asynchronous I/O, but you must still account for connections occupied by blocking commands. In Java applications, inspect how the chosen client manages connections, reconnects, timeouts, and command retries.

`COUNT` limits the number of records fetched per read, not the number of tasks allowed to run concurrently. Large batches reduce Redis call overhead but increase pending counts and worker in-memory wait time. When downstream slows down, the application should stop fetching more or slow down reads instead of accumulating in-flight work.

## 10. Pending Recovery and Poison Message Handling

A worker crashing after receiving a message leaves it pending. Subsequent `XREADGROUP ... >` calls do not automatically re-fetch old pending entries. A separate recovery path is required.

Inspect pending overview:

```redis
XPENDING msg:{prod|commerce|orders|v1|p07}:stream billing-v1
```

Inspect specific entries:

```redis
XPENDING msg:{prod|commerce|orders|v1|p07}:stream billing-v1 - + 20
```

With Redis supporting `XAUTOCLAIM` since version 6.2, entries idle long enough can be transferred to a recovering consumer:

```redis
XAUTOCLAIM msg:{prod|commerce|orders|v1|p07}:stream billing-v1 billing-pod-b-worker-1 60000 0-0 COUNT 20
```

`60000` is a 60-second idle threshold in the example, not the right timeout for every system. Choose the threshold based on valid processing time, JVM pauses, network glitches, and downstream timeouts. Too low a threshold can cause a message to be claimed while the old worker is still processing it.

The result includes a cursor to continue scanning. The recovery loop must use the returned cursor and complete the scan according to the command protocol; do not assume one call finds every recoverable pending entry. Result structures vary across Redis versions, so use a client API compatible with the server.

Claiming only changes pending ownership in Redis. It does not cancel an in-progress task on the previous consumer. Hence idempotency remains necessary even with a claim strategy.

For repeatedly failing events, specify:

1. Which transient errors are retried and at what retry intervals.
2. When an error is deemed to require investigation, based on delivery count, event age, and error type.
3. Which data is written to the dead-letter stream: event ID, source Stream and ID, group, error, attempt count, timestamps, and sensitive-data-scrubbed payload.
4. Who is authorized to fix the root cause, replay, and track outcomes.

When moving to a DLQ and then acknowledging the original, the two operations must avoid acknowledging without having saved the failed record. You can use a transaction or script on keys in the same slot to group the Redis operations. However, Redis transactions do not roll back other commands if one command fails at execution time; ensure proper key types, permissions, and result checking before considering the transfer complete.

The DLQ also needs deduplication by event ID or source ID, a retention policy, and a replay path. Placing the DLQ under the same partition hash tag facilitates coordinated operations, while placing DLQ write load on the same slot; include failure load in the partition's capacity budget.

## 11. Partition Count and Rescaling Strategy

There is no single right partition count for all systems. Consider event ingress rate, processing time, ordering requirements, routing-key skew, number of independent groups, and connection limits.

For example, a pipeline receives 8,000 events per second, with each task taking 2 ms on average in a sequentially processing worker. One worker's theoretical capacity is 500 events per second; 16 workers barely hit the average with no headroom for bursts, retries, or slow downstream calls. If each partition is processed sequentially by only one worker, the partition count also caps achievable parallelism.

The calculations above are only rough estimates. Measure with actual payload size distributions, tail latency, real side effects, and intended persistence/replication settings. One partition larger than the rest can become a bottleneck even when total capacity looks sufficient.

Changing `partitionCount` in the modulo formula shifts many routing keys to different partitions. For instance, an older event for an order may remain in `v1/p03`, while a newer event goes to `v2/p11`; two workers could process concurrently and break ordering.

A controlled migration approach is:

1. Create the `v2` key generation along with required groups and consumers.
2. Define the producer cutover boundary; if strict ordering is required, pause or coordinate entity cutover.
3. Drain `v1` data before the boundary, including pending entries and retries per defined policy.
4. Enable processing of the new generation once transition conditions are met.
5. Monitor both generations and decommission `v1` only after the committed recovery window.

Consistent hashing or a virtual-bucket mapping table can reduce how many routing keys move, but still requires a data and ownership migration procedure. They do not automatically resolve messages still in flight on old partitions.

## 12. Retaining Data to Match Group Pace

Stream limits must account for the slowest protected group, maximum outage duration, and replay window. An example of approximate length bounding:

```redis
XADD msg:{prod|commerce|orders|v1|p07}:stream MAXLEN ~ 1000000 * eventId evt-order-816-created-1 eventType OrderCreated orderId order-816
```

`MAXLEN ~` allows approximate trimming for better efficiency, and is not an exact byte limit. One million small records and one million records with large payloads use vastly different amounts of memory.

Trimming can delete payloads of records still pending or not yet read by a slow group. The PEL and Stream history are two separate pieces of state; having a pending entry does not guarantee the original payload still exists. Consumers and recovery loops must handle missing payloads while emitting an operational signal because recovery capability has been impacted.

The policy should answer: if a pipeline stops for 12 hours, will enough data remain to catch up; if a backlog outlasts the retention window, where will the system re-fetch events from. Systems needing long-term history may require an event store or source of truth outside Redis.

Do not call `XDEL` after every `XACK` if other groups still need the record. One group finishing does not imply all groups are done. Data cleanup is the responsibility of the agreed retention policy.

## 13. Observability by Partition and by Group

The following commands provide different views:

```redis
XINFO STREAM msg:{prod|commerce|orders|v1|p07}:stream
XINFO GROUPS msg:{prod|commerce|orders|v1|p07}:stream
XINFO CONSUMERS msg:{prod|commerce|orders|v1|p07}:stream billing-v1
XPENDING msg:{prod|commerce|orders|v1|p07}:stream billing-v1
```

Metrics to correlate:

| Metric | What to Understand | Investigation Direction |
|---|---|---|
| Write rate per partition | Is ingress evenly distributed? | Hot routing key or wrong algorithm |
| Undelivered group backlog | Are consumers keeping up with ingress? | Worker capacity, read errors, downtime |
| Pending count | How many records are delivered but unacked? | In-flight work, dead workers, ack failures |
| Oldest pending age | Is any job stuck too long? | Downstream hang, missing claim loop, poison message |
| Ack and retry rate | Is useful progress being made? | Retry storm or missing idempotency |
| Business latency | How long does an event take to apply side effects? | Pre-processing queuing and processing time |
| Memory and command cost | Can Redis sustain expected load? | Large payloads, long retention, too many groups/consumers |

Group lag in `XINFO GROUPS` may be uncomputable in certain states or read-position configurations. Do not treat every missing value as zero backlog. `XLEN` is also not the remaining work of a group: it counts records retained in the Stream, including already-processed ones.

Auto-generated message IDs reflect Redis insertion time per Stream mechanics, while `occurredAt` reflects producer-declared business time. Choose clear measurement anchors and account for clock skew when measuring cross-service latency.

## 14. Design Self-Verification Scenarios

Before putting the pipeline into service, use these scenarios to verify design consistency:

- Two workers in the same group receive a set of messages: total new records are split between them rather than each worker receiving all of them.
- Two independent groups operate concurrently: acknowledging in one group does not drop work in the other.
- A worker is stopped after business update but before `XACK`: another worker recovers it without applying the side effect a second time.
- A valid task runs longer than the claim threshold: the system stays safe under overlapping execution.
- One tenant or order accounts for most traffic: per-partition metrics expose the hot spot.
- Redis Cluster moves a slot: the client reconnects to the right place without changing routing keys or creating unintended Stream generations.
- A group stalls for a long time while the Stream continues trimming: the system detects missing data and follows the defined recovery procedure.
- Partition count changes: events for the same entity are not applied out of order during migration.

A complete design must specify the key convention, routing key, hash contract, partition count, group names, starting positions, concurrency limits, idempotency, claiming, DLQ, and retention. When those decisions align, Redis Streams provides a clear, recoverable, and scalable message-processing foundation within defined bounds.
