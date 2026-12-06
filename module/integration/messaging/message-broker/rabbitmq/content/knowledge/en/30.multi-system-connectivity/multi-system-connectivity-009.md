# Controlling Loops, Bandwidth, and Backlogs Across Multiple Clusters

## 1. When Messages Traverse Multiple RabbitMQ Clusters

An enterprise has three system domains: **A** processes orders, **B** handles payments and inventory, and **C** aggregates analytics. Each domain runs its own RabbitMQ cluster, while events move over WAN via RabbitMQ Shovel, Federation, or a Java/Spring AMQP bridge service.

Initially, the system only forwards `OrderCreated` from A to B. Later, a team adds a B → C flow for analytics; another team adds C → A to sync data back. If exchanges and routing rules are overly broad, the exact same event can cycle endlessly:

```text
RabbitMQ A --forward--> RabbitMQ B
     ^                       |
     |                       v
     +----- RabbitMQ C <-----+

Event E-101: A -> B -> C -> A -> B -> ...
```

Meanwhile, the WAN link may carry less data than publishers generate. Outbound queues accumulate messages waiting to transfer; when the WAN recovers, bridges try to catch up too fast, overloading the destination, triggering retry storms, or hitting disk/memory alarms. You need **three coordinated layers of protection**: loop prevention, rate throttling, and bounded backlog management.

This lesson belongs to the **Multi-System Connectivity** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module covers asynchronous messaging, exchanges, queues, bindings, routing, and Java/Spring AMQP, combined with publisher confirms, consumer acknowledgements, retries, dead-lettering, quorum queues, load limits, security, and cluster operations.

After this lesson, you will be able to:

1. Identify loops caused by routing/Federation/Shovel, application re-emission loops, and retry/DLX loops.
2. Design a **unidirectional forwarding graph**, allowed-destination lists, and `eventId`/`originCluster`/`visitedClusters`/`hopCount` tracking.
3. Understand the limits of header- or hop-count-only loop guards and how they differ from idempotency.
4. Calculate backlog growth rate, storage capacity needed, drain time, and the point where a bridge can no longer catch up.
5. Apply bounded prefetch, concurrency, rate limits, backpressure, durable buffering, bounded retries, and terminal DLQs.
6. Build monitoring, alerting, testing, and runbooks for an A → B → C pipeline.

## 2. The Right Model: Multiple Independent Clusters, Explicit Handoff Boundaries

A RabbitMQ cluster stretched across regions suffers heavily from RTT, network partitions, and quorum voting majority requirements. Multi-system integration should usually be modeled as **independent clusters** with explicit cross-boundary event forwarding, rather than casually running `join_cluster` over a WAN.

```mermaid
flowchart LR
    subgraph A["Cluster A — orders"]
      OA[Order Service] --> EXA{{orders.events.x}}
      EXA --> QA[(orders.export.q)]
    end
    QA --> BA[Bridge A → B]
    BA -->|WAN / TLS| EXB
    subgraph B["Cluster B — fulfillment"]
      EXB{{fulfillment.inbound.x}} --> QB[(fulfillment.inbound.q)]
      QB --> FB[Fulfillment Service]
      FB --> EB{{fulfillment.events.x}}
      EB --> QC[(fulfillment.export.q)]
    end
    QC --> BC[Bridge B → C]
    BC -->|WAN / TLS| EXC
    subgraph C["Cluster C — analytics"]
      EXC{{analytics.inbound.x}} --> QD[(analytics.inbound.q)]
      QD --> AC[Analytics Consumer]
    end
```

In this model:

- Each region owns its brokers, queues, bindings, vhosts, and access permissions.
- **A → B** forwards selected events, never dumping all messages from A into B.
- B processes and **emits a new business event** when appropriate, such as `InventoryReserved`, instead of blindly re-emitting the `OrderCreated` it just received.
- **B → C** forwards only event types C is responsible for handling. There is no implicit C → A path.
- Every bridge defines a contract covering confirmations, network faults, message IDs, backlog, and overload behavior.

The graph of valid routes must be governed as **data architecture**, not ad-hoc rules created independently by separate teams. A directed acyclic graph (*DAG*) makes it straightforward to prove no message returns to its origin; when bidirectional flows are genuinely required, enforce explicit contracts and event-type filters.

## 3. Types of Loops to Distinguish

| Loop Type | Scenario | Symptoms | Controls |
| --- | --- | --- | --- |
| **Cross-cluster routing loop** | A forwards to B, B forwards back to A. | Same `eventId` keeps reappearing in multiple export queues. | Approved routing graph, `visitedClusters`, hop limits. |
| **Federated exchange loop** | Upstream/downstream bindings carry an event across links and back. | Link traffic spikes with no increase in useful business events. | Version-supported hop limits, clean topology/link policies, live testing. |
| **Shovel chain loop** | Two Shovels consume each other's output queues so messages bounce continuously. | Both source/destination queues grow or messages cycle. | Unidirectional per event type, separate export vs. inbound queues, route filtering. |
| **Application re-emission** | Consumer receives `OrderCreated` and republishes `OrderCreated` via "sync" logic without distinguishing new vs. relayed. | Repeated consumer effects; event volume grows per hop. | Distinguish original events from new events; keep event ID on forward; idempotent handlers. |
| **Retry / DLX cycle** | Main queue → retry → main queue endlessly, or DLQ routes back to main. | `x-death`/retries climb while backlog never shrinks. | Retry budget, terminal DLQ, quarantine, controlled manual redrive. |
| **Fan-out amplification** | One event copies onto multiple paths, each emitting more copies. | Exponential message growth without an actual circle. | Destination allowlists, fan-out budgets, hop limits, path observability. |

Not every message "going back to A" is an error. For example, B may need to send **`InventoryReserved`** back to Order Service in A to complete a saga. That is a **distinct new business event**, not unbounded forwarding of `OrderCreated`. Designs must separate **forwarding of the same logical event** from **a new causally related business event**.

### 3.1. Specific Notes on RabbitMQ Federation

Exchange Federation includes path tracking and hop-limiting options like `max-hops` in supported versions. However, **never assume a default `max-hops` value is a silver bullet for every topology**:

- It applies only to paths managed by Federation per version semantics.
- An application or Shovel can **republish** a message without preserving Federation's internal metadata.
- Hop limits do not stop duplicates created with distinct message IDs by applications.
- A multi-link topology can still deliver multiple copies within the allowed hop limit.

Therefore combine topology allowlists, explicit link testing, hop/traffic metrics, and **consumer-side idempotency** rather than enabling the plugin and assuming loops are impossible.

### 3.2. Specific Notes on Shovel

Shovel reads from a source and publishes to a destination. If a Shovel on B consumes from a queue containing messages just delivered by A's Shovel, and publishes back where A's Shovel reads, a loop forms. Shovel **has no built-in awareness of business origin**. Queue/exchange names, routing keys, and destinations must be structured consistently.

Avoid rules like "forward everything entering exchange `events.#` to the next cluster" if bridge-imported events also pass through that exchange. Separate **inbound** and **outbound** resources, use intentional routing keys, and never automatically feed inbound deliveries back into export queues.

## 4. Designing an Anti-Loop Routing Contract

A solid contract answers:

1. Who is authorized to originate the event? What are `eventType` and `schemaVersion`?
2. Which clusters and vhosts is this event allowed to traverse?
3. Is each hop **forwarding the same event** or **emitting a new event**?
4. Are `maxHops` and destination/fan-out limits defined?
5. When a loop or route violation is detected, which terminal quarantine receives it and who handles it?
6. Does the bridge preserve `eventId` across retries, or regenerate IDs and break deduplication?

### 4.1. Approved Route Table

| `eventType` | Allowed Origin | Allowed Routes | Max Fan-out | Notes |
| --- | --- | --- | --- | --- |
| `OrderCreated` | A | A → B | 1 | B consumes for processing; never forward raw event back to A. |
| `InventoryReserved` | B | B → A, B → C | 2 | New event with `causationId` pointing to `OrderCreated`. |
| `PaymentCaptured` | B | B → A, B → C | 2 | Both destinations have distinct consumer contracts. |
| `AnalyticsSnapshot` | C | Never leaves C | 0 | Intra-region analytics data; prevents circular re-sync. |

**Max fan-out** in the table is an architectural policy example, not a parameter automatically enforced by RabbitMQ. When `InventoryReserved` targets both A and C, an orchestrator or two isolated pipelines must track delivery to **each target separately**; ACKing because one destination succeeded does not cover the other.

### 4.2. Envelope Carrying Route-Control Metadata

Example:

```json
{
  "eventId": "evt-order-001",
  "eventType": "OrderCreated",
  "schemaVersion": 1,
  "aggregateId": "order-1001",
  "originCluster": "A",
  "visitedClusters": ["A", "B"],
  "hopCount": 1,
  "maxHops": 2,
  "causationId": null,
  "traceId": "trace-61a4",
  "payload": {
    "orderId": "order-1001"
  }
}
```

Field semantics:

- `eventId` identifies **one logical event**. Preserve across retries/forwards; never regenerate for the same event.
- `originCluster` is where it originated, not merely where it was most recently consumed.
- `visitedClusters` records clusters already traversed; verify the target **is not already present** before forwarding.
- `hopCount` counts forwards already taken; must stay within system-enforced `maxHops`.
- `causationId` links a **new event** to the event that triggered it—not a mechanism to disguise same-event forwarding.
- `traceId` supports observability, never serving as a strict deduplication key.

These fields are **application-level metadata**, not automatically injected by RabbitMQ on every Shovel/Federation transfer. If plugins, converters, or bridges strip them, the guard stops working. Verify body/header preservation at every hop. If untrusted senders could forge metadata, authenticate senders, restrict publish permissions, validate schemas, and never authorize sensitive routing solely from self-declared headers.

## 5. Java 17: A Broker-Independent Route Guard

A Java/Spring AMQP bridge should validate routes **before publishing to the next cluster**. The following pure-Java logic can be unit-tested without RabbitMQ. It separates **allowed routes** from **visited path** and **hop budget**.

Create `src/main/java/example/bridge/RouteGuard.java`:

```java
package example.bridge;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class RouteGuard {
    private RouteGuard() {}

    // Server-side policy; never take allowed destinations from the message.
    private static final Map<String, Map<String, Set<String>>> ROUTES = Map.of(
        "OrderCreated", Map.of("A", Set.of("B")),
        "InventoryReserved", Map.of("B", Set.of("A", "C")),
        "PaymentCaptured", Map.of("B", Set.of("A", "C"))
    );

    // Hard deployment cap; do not trust caller-supplied maxHops blindly.
    private static final int HARD_MAX_HOPS = 2;

    public record Envelope(
            String eventId,
            String eventType,
            String originCluster,
            List<String> visitedClusters,
            int maxHops) {

        public Envelope {
            if (eventId == null || eventId.isBlank()
                    || eventType == null || eventType.isBlank()
                    || originCluster == null || originCluster.isBlank()) {
                throw new IllegalArgumentException("missing event metadata");
            }
            Objects.requireNonNull(visitedClusters, "visitedClusters");
            visitedClusters = List.copyOf(visitedClusters);
            if (visitedClusters.isEmpty()
                    || !visitedClusters.get(0).equals(originCluster)
                    || new HashSet<>(visitedClusters).size()
                            != visitedClusters.size()) {
                throw new IllegalArgumentException("invalid event path");
            }
            if (maxHops < 1 || maxHops > HARD_MAX_HOPS) {
                throw new IllegalArgumentException("invalid hop budget");
            }
            if (visitedClusters.size() - 1 > maxHops) {
                throw new IllegalArgumentException("hop budget exceeded");
            }
        }
    }

    public static Envelope forward(
            Envelope event, String currentCluster, String destination) {
        Objects.requireNonNull(event, "event");
        Objects.requireNonNull(currentCluster, "currentCluster");
        Objects.requireNonNull(destination, "destination");

        List<String> path = event.visitedClusters();
        if (!path.get(path.size() - 1).equals(currentCluster)) {
            throw new IllegalArgumentException("wrong current cluster");
        }

        Set<String> allowed = ROUTES.getOrDefault(
                event.eventType(), Map.of()
        ).getOrDefault(currentCluster, Set.of());
        if (!allowed.contains(destination)) {
            throw new IllegalArgumentException("destination not allowed");
        }

        if (path.contains(destination)) {
            throw new IllegalArgumentException("routing cycle detected");
        }

        if (path.size() - 1 >= event.maxHops()) {
            throw new IllegalArgumentException("hop limit reached");
        }

        List<String> nextPath = new ArrayList<>(path);
        nextPath.add(destination);
        return new Envelope(
                event.eventId(), event.eventType(),
                event.originCluster(), nextPath, event.maxHops()
        );
    }
}
```

Usage example:

```java
import example.bridge.RouteGuard;
import java.util.List;

RouteGuard.Envelope order = new RouteGuard.Envelope(
        "evt-101", "OrderCreated", "A", List.of("A"), 2);

RouteGuard.Envelope inB = RouteGuard.forward(order, "A", "B");
// inB.visitedClusters() == ["A", "B"]; eventId stays "evt-101".

// If B attempts to forward OrderCreated back to A,
// ROUTES policy forbids it and the attempt throws.
// RouteGuard.forward(inB, "B", "A"); // IllegalArgumentException
```

**Scope note:** This is a route guard for an application bridge; it **does not automatically protect raw Shovel or Federation**. With pure Shovel/Federation, enforce directional topologies/policies, hop limits, and test plugin metadata behavior directly—you cannot drop this Java class onto a broker and assume every link is guarded.

In production, add:

- Schema/payload-size validation, maximum path length, valid cluster ID lists, and event provenance/authentication.
- Metrics per rejection reason: `route_not_allowed`, `cycle_detected`, `hop_limit`, `invalid_metadata`.
- Terminal quarantine/DLQ with trace info; **never** endlessly requeue route-violating events.
- Allowlists for **event types and destination vhosts/exchanges**, not just cluster names.
- When fanning an event to two destinations, generate **two separate envelopes per path** sharing the logical `eventId` with independent path histories.
- Govern routing policy updates via testing and approval; never treat a message-supplied `destination` field as authorization.

### 5.1. Unit Testing the Guard

Create `src/test/java/example/bridge/RouteGuardTest.java` with JUnit Jupiter:

```java
package example.bridge;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.List;
import org.junit.jupiter.api.Test;

class RouteGuardTest {
    @Test
    void forwardsAllowedRouteWithoutChangingEventId() {
        var event = new RouteGuard.Envelope(
                "evt-101", "OrderCreated", "A", List.of("A"), 2);

        var forwarded = RouteGuard.forward(event, "A", "B");
        assertEquals("evt-101", forwarded.eventId());
        assertEquals(List.of("A", "B"), forwarded.visitedClusters());
    }

    @Test
    void rejectsUnapprovedReturnRoute() {
        var event = new RouteGuard.Envelope(
                "evt-101", "OrderCreated",
                "A", List.of("A", "B"), 2);
        assertThrows(IllegalArgumentException.class,
                () -> RouteGuard.forward(event, "B", "A"));
    }

    @Test
    void rejectsMalformedPathWithRepeatedCluster() {
        assertThrows(IllegalArgumentException.class,
                () -> new RouteGuard.Envelope(
                        "evt-101", "OrderCreated", "A",
                        List.of("A", "B", "A"), 2));
    }
}
```

This unit test verifies routing logic only, not AMQP, publish confirms, or real broker exchanges/bindings. Separate integration tests must prove messages traverse the **right clusters, vhosts, and queues** and survive serialization with metadata intact.

## 6. Idempotency Is Not the Same as Loop Prevention

The two protections solve different problems:

| Layer | Question | Tools |
| --- | --- | --- |
| **Loop prevention** | Is an event being forwarded back where it already went or outside allowed routes? | Routing DAG, allowlists, visited paths, max hops, no-export inbound queues. |
| **Deduplication/idempotency** | If the same event reaches a consumer multiple times, does business side-effect logic execute only once? | `eventId` + unique constraint/processed-event store/transaction. |

For instance, A → B succeeds, yet the bridge crashes before ACKing the source message. On restart, the bridge resends the event to B even with **no routing loop**. Consumer B still must be idempotent. Conversely, consumer B can block duplicate DB side effects while a misconfigured bridge spins thousands of duplicate messages in circles, exhausting bandwidth and memory.

**Consumer B transaction pattern:**

```text
BEGIN DATABASE TRANSACTION
  INSERT processed_event(consumer, event_id) VALUES ('inventory', 'evt-101')
    with unique constraint (consumer, event_id)
  If new row insert succeeded:
      apply inventory or order state update
  If key already existed:
      skip already-applied side effect
COMMIT
ACK message
```

This is pseudocode. The database and business side effect must share an appropriate transaction boundary. **ACK after commit** prevents losing results; the **unique constraint** handles redelivery if ACK fails. Never rely solely on an in-memory set of event IDs if deduplication must survive restarts.

### When Must `eventId` Change?

- **Forwarding the same event:** keep `eventId` unchanged; update only hop/path metadata.
- **Retrying the same delivery:** keep `eventId` and logical request ID unchanged.
- **Emitting a new business event:** generate a new `eventId` and set `causationId` to the triggering event.
- **Redriving from DLQ:** preserve logical ID when reprocessing the **same event**; log `redriveAttempt`/audit separately rather than silently minting a brand-new event.

This distinction avoids both false duplicates and accidentally bypassing deduplication by generating fresh IDs whenever a message crosses a WAN.

## 7. Bandwidth and Backlog: Calculate Using Net Rate

**Backlog** is the number of messages sitting at source/bridge not yet delivered and confirmed under completion criteria. For forecasting, use:

- `λ` (*lambda*): arrival rate of new messages needing forwarding, in events/second.
- `μ` (*mu*): **successful** forwarding rate to destination, in events/second.
- `Q(t)`: backlog at time `t`.
- `S`: average payload size; add overhead to estimate disk usage.
- `D`: duration of outage or degraded link.

In an average-rate approximation:

```text
When μ < λ:  Q(t + Δt) ≈ Q(t) + (λ - μ) × Δt
When μ = 0:  Q(t + D)  ≈ Q(t) + λ × D
When μ > λ:  backlog drain rate ≈ μ - λ
Drain time ≈ Q / (μ - λ)  (when μ > λ)
```

These formulas assume relatively steady rates over the window, no TTL/dropped messages, no fan-out, and a destination keeping up. In production, watch bursts, retries, payload size distributions, replication, disk I/O, and fluctuations in `μ`.

### 7.1. Three-Hour WAN Outage Example

Assume:

- Source rate: `750 events/second`.
- WAN unable to forward for `3 hours`.
- Average payload: `1.5 KB` (decimal KB).
- After recovery, bridge forwards at most `1,200 events/second` **successfully**.
- Source continues producing `750 events/second` during drain.

```text
Outage backlog = 750 × 3 × 3,600
               = 8,100,000 events

Raw payload size = 8,100,000 × 1.5 KB
                 = 12,150,000 KB ≈ 12.15 GB

Net drain rate = 1,200 - 750 = 450 events/second
Drain time ≈ 8,100,000 / 450
           = 18,000 seconds = 5 hours
```

This means **a 3-hour WAN outage leaves data delayed for another 5 hours** until backlog drains, even after the bridge reconnects. A dashboard reporting only "bridge connected" hides that lag.

If the bridge only forwards `700 events/second` while the source generates `750`, backlog grows by **50 events/second** even after WAN recovery. Raising timeouts cannot fix the math of **μ < λ**.

### 7.2. Remember to Add Overhead and Replication

`12.15 GB` is **raw payload** only. Actual broker storage must also cover:

1. Message metadata and RabbitMQ storage formats.
2. Log/segment/index overhead depending on queue type and version.
3. Actual quorum queue or stream replica count.
4. Temporary in-flight messages, staging files, and filesystem overhead.
5. Headroom to avoid disk alarms and support recovery/rebalance.
6. DLQ/quarantine data, duplicates, and backlogs on **every fan-out branch**.

Do not use `payload GB × 3` as a rigid formula for every quorum queue; replication, compression/overhead, and RabbitMQ storage vary by config. Benchmark with real message size distributions and measure disk usage in a lab.

### 7.3. How Fan-out and Loops Amplify Volume

If one event fans out to `f` destinations per hop, an unconstrained topology grows copies exponentially:

```text
Copies per tier (illustrative): 1, f, f², f³, ...
Total across H hops: 1 + f + f² + ... + f^H
```

For example, fan-out = 3 across 4 hops yields a theoretical upper bound of `1 + 3 + 9 + 27 + 81 = 121` copies for **one** source event. This is an illustrative model, not an automatic RabbitMQ behavior; real routes filter or block paths while retries can add more copies.

Setting a **hop limit without controlling fan-out** still explodes volume. Setting a fan-out limit while letting an event return to origin still creates a time-based loop. Control both together.

## 8. Throttling, Prefetch, and In-Flight Message Counts

A bridge can overwhelm both sides if it fetches tens of thousands of messages, issues unconfirmed publishes recklessly, and retries all at once. Typical control knobs:

| Component | Control | Role |
| --- | --- | --- |
| Source consumer | `basic.qos`/Spring listener prefetch. | Caps unacked in-flight deliveries per scope supported by broker/client. |
| Bridge worker | Thread/connection/channel count, bounded internal queues. | Bounds concurrency and bridge RAM usage. |
| Destination publisher | Max in-flight confirms, channel lifecycle. | Prevents sending faster than destination confirms and stores. |
| Rate limiter | Token bucket or throttling by events/sec and bytes/sec. | Caps total pressure on WAN and destination broker. |
| Retry controller | Backoff, jitter, circuit breaker, and retry budget. | Prevents retry storms when destination fails. |
| Source/destination broker | Flow control, memory/disk alarms, queue limits. | Protects broker health; **not** a substitute for capacity design. |
| Destination consumer | Prefetch, concurrency, DB connection pool. | Keeps processing rate `μ` **real**, not just broker-publish speed. |

### 8.1. Bounded In-Flight Budget

Example targets for bridge A → B:

```text
bridge_worker_count = 4
prefetch_per_worker = 50
max_unacked_source_deliveries ≈ 4 × 50 = 200

max_outstanding_destination_confirms = 200
destination_publish_rate_limit = 1,000 events/s
destination_bytes_rate_limit = 5 MB/s
retry_backoff = 1s -> 2s -> 4s -> ... with jitter and cap
```

These are **illustrative test targets**, not RabbitMQ defaults. In real apps, check prefetch scope (per-consumer vs. per-channel), multi-channel usage, and aggregate totals across all worker replicas.

A practical rule: **unacked source deliveries count as unhanded-off work in progress**. Once a worker holds a delivery awaiting destination confirmation, it consumes part of the in-flight budget. Fetching unbounded more messages merely shifts backlog from broker queues into bridge RAM/connection state, complicating failover.

### 8.2. Rate Limiting by Message Count and Bytes

Capping at `1,000 messages/second` alone fails when message sizes vary from a few hundred bytes to several megabytes. Enforce **both limits**:

```text
if tokens_messages < 1 or tokens_bytes < serialized_size:
    delay new delivery/publish until tokens replenished
else:
    consume 1 message token + serialized_size byte tokens
    publish using bounded in-flight confirmation budget
```

This token bucket is pseudocode. Across multiple bridge replicas, a per-JVM limiter **does not cap aggregate traffic**. Divide budgets per replica, coordinate externally, or use infrastructure policies keeping total rate inside agreed limits.

Never use fixed `Thread.sleep` inside every consumer thread to throttle WAN traffic; it blocks threads needlessly and adapts poorly to shifting latency. Use measurable rate limiters/backpressure with bounded deadlines.

### 8.3. Fair Sharing Across Multiple Flows

If one bridge carries events across tenants or priority classes, one tenant with a massive backlog can starve everyone else. Consider:

- Separate queues/routes for priority tiers with distinct SLOs.
- Weighted fair sharing or per-tenant/per-routing-key rate budgets.
- Ensuring critical events (e.g., order cancellation) never queue behind low-priority analytics backlogs.
- Not just toggling queue priority while forgetting multi-consumer effects, retries, and broker delivery fairness.

Bandwidth caps must reflect **destination DB/consumer capacity**, because broker B can ingest publishes quickly while Inventory Service updates records slowly. Measuring only publish speed to exchange B merely moves the backlog without draining it.

## 9. Queue Limits, TTL, and Backlog Durability

During WAN cuts, messages may wait in outbound queues for hours. That requires an explicit storage strategy—not just flipping `durable` on and forgetting it.

### 9.1. Choosing Queue Types and Durability by Risk

| Scenario | Design Approach | What to Verify |
| --- | --- | --- |
| Business events must survive infrastructure faults within assumptions | Durable topology, persistent publishes, confirms, suitably replicated buffer. | Confirm/ACK boundaries, permissions, replica availability, storage. |
| Analytics events can expire | TTL/retention policies and controlled shedding. | Data loss approved by business owner; never misapplied to critical events. |
| Outbound queue outgrows capacity | Bounded backlog + alerts + rejection/backpressure policies. | Source publishers handle rejects and retain events (outbox/degraded mode). |
| Poison/schema-mismatch messages | Terminal DLQ/quarantine with clear retention/review policy. | No infinite retry/requeue loops. |
| Shovel transfer | Choose `ack-mode`/confirms per version docs and durability needs. | Destination receives and confirms before source ACK per mode. |
| Application bridge | Durable outbox/queue and consumer manual ACK after delivery criteria. | Crash windows, duplicates, no premature ACK. |

Quorum queues survive node failures via majority, yet do not replace capacity planning. When large backlogs persist across replicas, **storage replication multiplies disk and I/O costs**. Account for free disk per node, read/write throughput, leader/follower health, and disk alarm thresholds.

### 9.2. Example Queue Limits via Broker Policy

Illustrative policy for test vhost `orders`:

```bash
# Run on test broker; size capacity and verify against your RabbitMQ version.
rabbitmqctl set_policy -p orders --apply-to queues --priority 10 \
  bridge-outbound '^orders\.export\.q$' \
  '{"max-length":1000000,"overflow":"reject-publish"}'
```

Intended behavior: once the queue hits the message cap, the broker **attempts to reject excess publishes** per `reject-publish` semantics for that queue type/version. Producers using publisher confirms must inspect actual NACKs/errors and handle them; never commit an upstream business transaction just because `convertAndSend` did not throw immediately. Under concurrent publishes, actual queue depth can slightly vary around the limit; never use `max-length` as an exact message audit counter.

**Warning:** in section 7's 8.1-million-event example, a **1 million** cap is far too small to survive a 3-hour outage. At that point you must:

1. **Increase capacity reasonably** if infrastructure and SLAs allow; or
2. **Throttle/pause upstream ingestion** using a durable outbox or alternate storage; or
3. Shed data **only if business owners approved it with proper alerting and tracing**.

Never casually pick `drop-head` when all events must be preserved: older messages silently disappear from the backlog. Never set TTL too short so events expire **before the bridge finishes draining**.

If policies conflict with client-declared `x-arguments`, check **user policy/operator policy precedence and queue-type rules** for your RabbitMQ version. Never try redeclaring an existing queue with different arguments expecting RabbitMQ to update it silently; you will hit `PRECONDITION_FAILED`.

### 9.3. TTL Must Cover Both Outage and Catch-Up Time

Suppose the WAN drops for 3 hours and draining takes 5 hours. An event enqueued when the outage starts can wait at the source **up to 8 hours** before forwarding—before even counting destination downtime, retries, maintenance, or downstream queues.

A 4-hour TTL on the outbound queue would expire messages before they reach the destination. Without proper dead-lettering/retention, they vanish on expiration. For critical events, design around **estimated max acceptable age, capacity, and retention**, rather than picking an arbitrary huge TTL number.

Some messages have genuine business deadlines: a stale "display price update" may become useless and safe to discard, whereas a "payment captured" event must be processed or reconciled and cannot share that TTL policy.

### 9.4. A DLQ Is Also a Bounded Queue

A DLQ holding failed events keeps growing while a network or schema stays broken. It needs:

- Adequate capacity, replication, and access controls.
- TTL/retention matching data sensitivity and reconciliation needs.
- Alerts on new dead-lettered events or oldest-age breaches.
- Controlled, rate-limited batch redrive preserving logical `eventId`.
- Controls preventing the DLQ from auto-feeding straight back into the main queue endlessly.

Dead-lettering is not automatically durable in **every** queue/version configuration if the target DLX/DLQ is unavailable; check dead-letter reliability options supported by your queue type.

## 10. Retries Must Classify Errors and Have a Stopping Point

Bridge errors can stem from **transient WAN outages**, overloaded broker B, wrong permissions, bad routing keys, or unparseable payloads. Retrying every error with one formula wastes resources without helping recovery.

| Error Class | Examples | Recommended Handling |
| --- | --- | --- |
| **Transient network** | TCP timeout, transient DNS error, unexpected TLS drop. | Jittered reconnect/backoff, pause forwarding, keep durable source backlog. |
| **Destination overload** | Resource alarms, slow confirms, rising destination consumer lag. | Throttle publish rate/concurrency, trip circuit breaker, wait for recovery. |
| **Permission/config** | Wrong user/vhost, missing `write`, destination exchange missing. | Alert on config error, stop bad route; do not tight-loop retry forever. |
| **Unroutable** | Exchange exists without matching queue binding. | Inspect mandatory returns/alternate exchange; never mark delivered if contract requires a queue. |
| **Poison/schema** | Bad payload version, invalid event metadata, loop detected. | Terminal quarantine/DLQ with reason recorded; never requeue forever. |
| **Unknown outcome** | Broker B may have received it, yet confirm was lost. | Retry **with same logical event ID**; destination idempotent. |

### 10.1. Jittered Backoff and Budgets

```text
attempt 1: try sending while worker is healthy
attempt 2: wait ~1 second + jitter
attempt 3: wait ~2 seconds + jitter
attempt 4: wait ~4 seconds + jitter
...
max backoff: e.g., 60 seconds, capped by error policy

If destination errors persist:
  open circuit / reduce concurrency
  stop fetching more from source queue or move to durable delay mechanism
  keep messages in durable source/bridge store per policy
  alert operator with cause, backlog, and deadline
```

These timings/attempts are examples to tune, not RabbitMQ defaults. Enforce a **retry budget** tied to business deadlines and resource limits, distinguishing unrecoverable config errors from recoverable network glitches.

### 10.2. Avoid Hot Requeues

A consumer calling `basicNack(deliveryTag, false, true)` immediately whenever the destination is offline triggers continuous redelivery of the exact same message. Across multiple workers, CPU and internal network traffic spike while **zero additional messages succeed**.

Appropriate patterns depending on architecture:

- Pause/scale down consumers when the circuit opens so messages remain **ready** on the source queue.
- Use delayed retry with properly designed policies and dead-letter topology, with explicit attempt counts and caps.
- If holding unacked messages for a long time, check timeouts, connection lifecycles, prefetch, and redelivery on disconnect.
- For poison messages, **reject without requeue** into a terminal DLQ/quarantine instead of returning them to the main queue.

Never confuse **Spring Retry attempts within a single delivery** with broker redeliveries or `x-death` dead-letter counts. Track attempt budgets across all layers consistently.

### 10.3. Shovel Acknowledgement Modes and Failure Windows

In RabbitMQ versions supporting Shovel ACK modes, `on-confirm` makes Shovel wait for destination publish confirmation before ACKing the source. Check your **actual config/plugin version**, as other modes have different safety semantics.

Even with destination confirmation before source ACK:

```mermaid
sequenceDiagram
    participant Q as Source queue A
    participant S as Shovel/Bridge
    participant B as Destination broker B
    Q->>S: E-101 delivery
    S->>B: Publish E-101
    B-->>S: Confirm accepted
    Note over S: Crash before ACKing source
    S-xQ: ACK never arrives
    Q->>S: Redelivery E-101
    S->>B: Republish E-101
    Note over B: Consumer must deduplicate
```

Two brokers **do not share a single atomic AMQP transaction**. Hence the practical model is at-least-once with idempotency, never end-to-end exactly-once.

## 11. Multi-Destination Bridges: Do Not ACK One Target and Forget Another

Suppose `PaymentCaptured` must reach **A** to complete the order and **C** for reporting. Two destinations represent two separate delivery obligations.

Anti-pattern:

```text
1. Read PaymentCaptured from B's export queue.
2. Publish to A; receive confirm success.
3. ACK source message on B.
4. Publish to C; hit WAN timeout and process crashes.

Result: message was ACKed on B even though it never reached C.
```

If the business contract requires **both A and C to receive it**, ACKing at step 3 is premature. Use one of these designs:

| Option | How It Works | Pros and Limitations |
| --- | --- | --- |
| **One export queue per destination** | Routing creates separate copies for bridge B→A and B→C; each queue ACKs independently. | Easy per-target backlog visibility; requires verifying routing/bindings and storage capacity. |
| **Per-destination outbox ledger** | In one local transaction, insert `(eventId, destination, status)` per target; workers deliver independently. | Easy retries/recovery; adds DB/outbox operations and idempotency needs. |
| **Wait for all destinations** | Worker holds message until all publishes meet delivery criteria, then ACKs source. | Simpler logic, yet one failing target blocks all targets and risks replaying already-succeeded ones. |

With an outbox ledger, the condition to ACK the inbound queue becomes **every delivery obligation is durably recorded in the local DB**, rather than blocking the listener on WAN calls to two places. Separate workers then deliver to A/B/C under independent rate budgets. This still requires a clean transaction boundary between receiving and recording the ledger, plus idempotency on redelivery if the ACK is lost.

### Per-Destination Ledger Illustration

```text
bridge_delivery_ledger
----------------------------------------------------
event_id  | destination | status    | attempt_count
----------------------------------------------------
evt-701   | A           | DELIVERED | 1
evt-701   | C           | PENDING   | 4
evt-702   | A           | PENDING   | 0
evt-702   | C           | PENDING   | 0

Unique key = (event_id, destination)
```

**Do not count `evt-701` as fully delivered everywhere just because row A says `DELIVERED`.** Monitoring must reveal C is still pending. If C succeeds yet its confirm is lost, retries reuse the same `eventId` and destination, and C deduplicates.

## 12. Loop Prevention Must Not Introduce Security Holes

Metadata like `originCluster`, `visitedClusters`, `hopCount`, and `routeVersion` helps check routes, yet it is written by senders/forwarders. If an untrusted publisher sets `visitedClusters=[]` or `originCluster="A"`, a guard trusting headers blindly can be bypassed.

Use defense in depth:

1. **Authentication and authorization:** source bridge only reads granted queues, destination bridge only writes granted exchanges; avoid shared admin accounts.
2. **Server-side routing graph:** manage allowlists inside deployments/code with versioning/auditing—never take destination sets from payloads.
3. **Provenance checks:** separate authenticated connection identity from self-asserted origin fields in payloads. Across organizations, consider message signatures and verification workflows.
4. **Schema validation:** cap envelope size, visited-list length, valid route names, and required headers; reject/quarantine malformed events.
5. **Transport security:** TLS between bridges and brokers, hostname verification, and secret protection on both clusters.
6. **Vhost and topology ownership:** independent clusters A and B may use identical exchange names while still requiring exact vhost, binding, and permission checks.
7. **Data minimization:** forward only fields actually needed; avoid leaking PII/secrets into unauthorized regions.

Never share the Erlang cookie across independent clusters just to forward events. Shovel/application bridges connect as **AMQP clients** under each broker's auth/permissions; the Erlang cookie belongs to node distribution/CLI administration.

### Can an Event Be Forwarded?

```mermaid
flowchart TD
    M[Receive message at bridge] --> V{Valid schema / identity?}
    V -->|No| Q[Quarantine: invalid metadata]
    V -->|Yes| R{eventType + current → target in allowlist?}
    R -->|No| Q2[Quarantine: route not allowed]
    R -->|Yes| H{target already in visitedClusters?}
    H -->|Yes| Q3[Quarantine: loop detected]
    H -->|No| L{hopCount reached maxHops?}
    L -->|Yes| Q4[Quarantine: hop budget]
    L -->|No| P[Append path and publish to destination]
    P --> C{Confirm + routing contract met?}
    C -->|Not yet / transient error| RET[Bounded retry/backoff or pause]
    C -->|Yes| ACK[ACK source per delivery contract]
```

In this flow, **quarantine** must be a durable step confirmed per policy before ACKing or rejecting the original delivery; if publishing to quarantine fails and you still ACK the source, events are lost. Never implement quarantine as a volatile in-memory list.

## 13. Monitoring: Catch Loops, Bottlenecks, and Backlogs Early

A single viewpoint misses problems. Track three metric groups:

### 13.1. Ingress, Egress, and Amplification Ratios

| Metric | Meaning | Red Flag |
| --- | --- | --- |
| `bridge_ingress_events_total` | Deliveries received by bridge (including redeliveries). | Sudden jump without producer publish growth. |
| `bridge_egress_publishes_total` | Total publishes sent to destinations. | Publish ratio exceeds expected fan-out. |
| `bridge_unique_event_ids_total` | Distinct logical events per observation window/dedup store. | Deliveries climb while unique IDs stay flat. |
| `bridge_rejected_routes_total{reason}` | Events blocked for loop/hop/allowlist/schema. | Spikes after routing/definition rollouts. |
| `bridge_forward_attempts_total` | Send attempts per event/destination. | Retry storm during WAN/destination faults. |
| `bridge_destination_confirms_total{result}` | Accepted/NACK/unknown outcomes. | Rising confirm latency, NACKs, or timeouts. |
| `bridge_fanout_destinations_total` | Destination count per event type or route. | Unapproved destination branch appears. |

These `bridge_*` names are **example application metrics**, not built-in RabbitMQ metric names. With Prometheus, never put raw `eventId` in a metric label: unbounded IDs explode cardinality. Keep individual IDs in structured logs/traces and access-controlled ledgers; put only bounded values like `route`, `eventType`, `reason`, and `destination` in metric labels.

**Traffic amplification factor** can be estimated as successful publishes divided by unique source events in the same window after accounting for legitimate fan-out/retries. Do not use one global threshold across all routes: `PaymentCaptured` legitimately targets two destinations while `OrderCreated` targets one.

### 13.2. Backlogs and Data Freshness

| Indicator | Purpose | Notes |
| --- | --- | --- |
| Source `messages_ready` | Messages awaiting bridge delivery. | Excludes `unacked`; incomplete backlog picture on its own. |
| Source `messages_unacknowledged` | Delivered but unACKed messages. | Rises with excessive prefetch or slow confirms. |
| Destination queue depth | Received at destination, waiting for consumers. | Backlog may simply have moved from A to B. |
| **Oldest pending event age** | Maximum age of unfinished events per contract. | Reflects stale data better than queue depth alone. |
| End-to-end processing latency | From event creation to destination business commit. | Needs synchronized clocks, tracing, percentiles/SLIs. |
| WAN bytes/sec and RTT | Bandwidth consumption and path delay. | Measure p95/p99 and packet loss, not just averages. |
| Publisher confirm p95/p99 | Destination publish acceptance latency. | Affected by cluster B disk/quorum/storage. |
| Destination consumer throughput | Real consumption capacity. | If below ingress, destination backlog keeps growing. |
| Memory/disk alarms | Are brokers hitting resource limits? | Blocks publishers and triggers cascading backlogs. |

Illustrative alert rules:

```text
ALERT: bridge_route_rejections{reason="cycle_detected"} > 0
ALERT: source_oldest_event_age_seconds > business_SLA
ALERT: backlog_growth_rate > 0 for sustained_window
ALERT: destination_confirm_timeout_rate > threshold
ALERT: broker_disk_free_margin < configured_safety_margin
ALERT: bridge_destination_unavailable for > allowed_outage
```

Thresholds must match **business SLAs, retry budgets, and storage headroom**. Loop alerts should include route version and event type for triage, without attaching credentials or sensitive payloads.

### 13.3. Evaluate Per Route and Per Destination

A bridge may forward A → B cleanly while B → C stalls. A single aggregate "90% success" dashboard hides that every event bound for C is delayed. Monitor `(route, destination, eventType)` and per-destination pending ledger counts rather than collapsing the whole cluster into one `messages_ready` gauge.

## 14. Runbook When Loops or Runaway Backlogs Occur

### 14.1. Scenario A — Events Cycling Across Clusters

For example, `eventId = evt-101` keeps reappearing across A/B/C; `bridge_ingress_events_total` climbs rapidly while unique event counts remain flat.

**Priority steps:**

1. **Pinpoint the exact route:** collect `eventId`, `eventType`, ingress/egress exchanges, routing keys, bridge worker, cluster/vhost, and route config version. Look beyond whichever queue happens to be filling last.
2. **Isolate and pause the bad route** on the specific bridge/Shovel/Federation link using version-supported controls; avoid shutting down the entire RabbitMQ cluster if healthy routes still work.
3. **Stop new amplification:** remove the cyclic route or disable one link deliberately; never run `purge_queue` in production just to hide symptoms.
4. **Preserve investigation evidence:** capture non-sensitive metadata, logs, and queue counts without leaking payloads/credentials.
5. **Find root cause:** cyclic exchange binding, retry DLX looping back to source, bidirectional Shovels, overly broad Federation policy, or application re-emitting the same logical event.
6. **Fix the contract:** update allowlists, isolate inbound/export queues, enforce hop/fan-out caps, and preserve event IDs/paths.
7. **Verify in test:** inject an event with a fresh ID, prove it never returns to origin, and confirm return events use a distinct `causationId`.
8. **Recover under rate limits:** re-enable the route at low rate while watching rejected routes, duplicate rates, queue depths, and end-to-end results.
9. **Reconcile:** verify downstream idempotency/side effects; handle quarantine, redrive, or duplicate cleanup under approved procedures.

**Never treat `purge queue` as the default loop fix.** Purging deletes valid unprocessed events without fixing the underlying topology. If loop-infected messages genuinely must be cleared, scope strictly by source/route with backups/evidence, approvals, and a replay plan.

### 14.2. Scenario B — WAN Down, Backlog Growing Without Loops

1. Confirm the **source cluster is healthy**: queue leaders/quorum, memory/disk alarms, confirms, app publish health.
2. Classify the destination fault: network/TLS/DNS, auth/vhost, destination unavailable, or overload.
3. Put the bridge into **pause/backoff**; prevent hot retries and extra unacked fetches.
4. Calculate current `λ`, `μ`, `Q`, and **time until disk/retention exhaustion**.
5. Alert business owners as oldest event age nears SLA; trigger degraded mode or throttle ingress if needed.
6. Once the network recovers, ramp bridge rate gradually; watch confirm p95/p99, consumer B throughput, and DB load.
7. Compare successful forwarding rate against new event generation rate; ensure `μ > λ` to drain backlog.
8. Watch idempotency and DLQs during catch-up; keep reconciling until backlog/freshness meet targets.

Announcing "WAN reconnected" does not close the incident while stale backlogs still breach age SLAs.

### 14.3. Scenario C — Destination B Accepts Publishes, Yet Consumer B Lags

This is a **downstream bottleneck**, not necessarily a bridge issue. Signs: strong destination confirms and bridge throughput while queue B climbs. Actions:

- Inspect consumer concurrency, prefetch, DB connection pools, transactions, external APIs, and poison messages.
- Throttle bridge/producers if destination backlog nears budget limits.
- Check whether scaling consumer B is safe; non-idempotent side effects or ordering constraints may limit concurrency.
- Avoid simply adding more Shovel workers: that just dumps more traffic into queue B without adding consumer throughput.

### 14.4. Incident Decision Summary Table

| Primary Symptom | Priority Action | Do Not Do |
| --- | --- | --- |
| Deliveries multiply exponentially; same event ID returns to origin | Stop cyclic route, keep evidence, fix allowlist. | Purge all queues or throw hardware at "absorbing loop traffic." |
| Source backlog climbs, WAN down | Pause/backoff, protect durable buffer, compute time to disk limit. | Infinite hot requeues or ACKing source before destination confirms. |
| Source backlog shrinks, destination backlog climbs | Throttle B ingress, inspect consumer DB/CPU. | Crank up bridge speed just to keep source queue empty. |
| TTL expiring before catch-up finishes | Trigger retention/archival/degraded-mode plan. | Silently drop mandatory business events. |
| Destination confirm timeouts | Treat outcome as "unknown," retry same event ID, dedup at destination. | Mint new IDs or declare prior attempt definitely failed. |
| Quarantine rises from invalid route metadata | Investigate contract/schema/tampering and recent deployments. | Disable the guard to "unblock traffic." |

## 15. Three-Cluster Lab Test Matrix

Spin up **three separate brokers/clusters** with isolated vhosts and synthetic data; never deliberately trigger loops, cut WANs, or fill queues in production or shared environments. Reset queues and policies before every test case, giving every event a distinct `eventId`.

| Case | Trigger | Verification Criteria |
| --- | --- | --- |
| **T1 — Valid route A→B** | Publish `OrderCreated` from A with bridge A→B active. | One logical event ID reaches B; path `[A,B]`; neither reaches C nor returns to A. |
| **T2 — Forced loop B→A** | Add test rule for same event B→A through route guard. | Rejected/quarantined with `route_not_allowed` or `cycle_detected`; never forwarded. |
| **T3 — Federation loop** | In test clusters, create potentially cyclic links per plugin version. | Hop/loop controls behave per docs; verify no infinite growth or surprises. |
| **T4 — Bidirectional Shovel** | Wire two export queues into a loop in test. | Loop detected via metrics/IDs; bad link disabled without losing valid messages. |
| **T5 — Hop limit** | Inject an event whose path already reached budget. | Bridge refuses another hop; records rejection reason and preserves evidence. |
| **T6 — Valid fan-out** | `PaymentCaptured` from B to A and C. | Each destination tracks delivery separately; never ACK C's obligation just because A succeeded. |
| **T7 — Tampered metadata** | Payload with forged `originCluster`, repeated path, or missing fields. | Schema/provenance guard rejects it; never routes by forged headers. |
| **T8 — Duplicate on lost confirm** | Destination accepts publish; link cuts before bridge receives confirm. | Retry occurs, yet B executes business side effect once per `eventId`. |
| **T9 — WAN outage** | Block bridge→B in test for a bounded window. | Source retains backlog per policy; worker avoids hot retries; lag metric alerts. |
| **T10 — WAN recovery** | Restore path with `μ > λ`. | Backlog shrinks steadily; oldest event age returns within threshold. |
| **T11 — Insufficient throughput** | Cap bridge at `μ < λ`. | Backlog grows at net rate; capacity alert triggers. |
| **T12 — Slow destination** | Throttle consumer B below bridge publish rate. | Queue B grows; downstream bottleneck identified; bridge throttled. |
| **T13 — Hard queue limit** | Set low `max-length` with `reject-publish` on test queue. | Producer receives reject/error confirm; message not falsely accepted. |
| **T14 — Poison message** | Send malformed schema or hop-exceeded message. | Terminal quarantine records event ID and reason; no DLX/requeue loop. |
| **T15 — Secret/permission error** | Revoke test bridge write permission on B. | Route halts, auth alert fires, source not ACKed as succeeded. |
| **T16 — Multi-node/worker restart** | Restart bridge while holding unacked deliveries. | Bounded retries, `eventId` preserved, destination idempotency holds. |

### What to Measure and Report

For each case, record:

1. `eventId`, event type, route, and test config version.
2. Input rate, successful forward rate, bytes/sec, and retry counts.
3. Queue ready/unacked, oldest event age, destination lag, publisher confirm outcomes.
4. Route guard decisions and rejection/quarantine reasons.
5. Destination business outcomes, including any duplicate side effects.
6. Recovery/drain duration and alerts triggered.

**Never rely on `Thread.sleep(5000)` as the primary test assertion.** Use Awaitility or bounded-deadline callbacks/latches/futures awaiting exact event arrival or backlog targets. Every fault/loop simulation needs timeouts and cleanup so no worker or connection leaks after tests finish.

## 16. Calculation and Design Exercises

### Exercise A — Draw Routes, Find Cycles

Given links: A→B, B→C, C→A, B→A, and A→C:

1. Draw the directed graph and identify every cycle capable of replaying the same `eventId`.
2. Define route allowlists for `OrderCreated`, `InventoryReserved`, and `AnalyticsSnapshot`.
3. Specify `maxHops` and `fanOutBudget` per event type and propose quarantine rules.
4. Explain why a new `InventoryReserved` event from B to A is not a duplicate of `OrderCreated` from A to B.

### Exercise B — Three-Hour Backlog Forecast

With `λ = 750 events/s`, a `3-hour` WAN outage, and `1.5 KB` payload:

1. Calculate accumulated backlog count and raw payload size.
2. Calculate drain times when `μ = 900`, `1,200`, and `1,500 events/s` while `λ` remains constant.
3. Explain what happens if `μ = 700`.
4. Build a capacity plan covering replication overhead, disk headroom, DLQ, retries, and oldest-age alerts.
5. Propose policies if an export queue only has capacity for 20 minutes of traffic.

### Exercise C — Verifying Failure Windows

In the lab, configure a bridge from A to B confirming destination before ACKing source. Deliberately stop the bridge **after destination accepts** yet **before ACKing source**. Prove the event can redeliver, then enforce unique constraints/idempotency on B and verify only one business side effect occurs.

### Exercise D — Responsible Fan-out Design

`PaymentCaptured` must reach A and C. Compare:

- Two independent export queues.
- One bridge waiting for both publisher confirms before ACKing source.
- An outbox ledger tracking state per `(eventId, destination)`.

Pick the solution for this requirement: **C may be offline for 12 hours while A must receive events within 30 seconds**. Explain why a slow destination should not stall other destinations when the business contract permits independent processing.

## 17. Multi-Cluster Deployment Checklist

### Loop Prevention and Message Amplification

- [ ] Every event type has an **authorized origin**, approved destinations, and a contract owner.
- [ ] Routing graph audited so no same-event forwarding creates unintended cycles.
- [ ] Inbound exchanges/queues and outbound export queues strictly separated by role.
- [ ] Bridges preserve logical `eventId` on forward/retry; new business events use `causationId` instead of reusing old IDs.
- [ ] Hop/fan-out limits enforced wherever controllable, not assumed solely from plugin defaults.
- [ ] `visitedClusters`, `originCluster`, and schema verified intact across serialization and every hop.
- [ ] Untrusted metadata cannot override route allowlists or server-side policy.
- [ ] Route-violating events go to durable quarantine—no hot requeues or cyclic DLXs.
- [ ] Destination idempotency is durable, not merely an in-memory cache.

### Bandwidth, Backlogs, and Load Limits

- [ ] Measured actual `λ`, `μ`, payload size distribution, and destination counts.
- [ ] Estimated backlog across WAN outages and destination restarts per business SLO.
- [ ] Storage sized for replication, message metadata, disk headroom, and DLQ.
- [ ] `μ > λ` verified for draining backlog; drain speed measured after recovery.
- [ ] Prefetch, worker concurrency, outstanding confirms, and internal queues/buffers are all **bounded**.
- [ ] Rate limits applied **by messages and bytes**, capping aggregate traffic across all bridge replicas.
- [ ] Fairness evaluated across event classes and critical tenants.
- [ ] TTL, `max-length`, and overflow policies match data-retention rules; publishers handle rejects/NACKs.
- [ ] Degraded mode and authority to throttle/pause upstream ingest defined when storage nears limits.
- [ ] Strategy in place to prevent retry storms and size catch-up capacity after outages.

### Delivery, Confirmations, and Security

- [ ] Defined **source ACK** conditions after destination handoff; never ACK one target while other delivery obligations remain unpersisted.
- [ ] Publisher confirms, mandatory returns, and routing checks follow contract; confirm ACK is never equated with consumer completion.
- [ ] Retries preserve logical `eventId` and distinguish transient, config, poison, and unknown outcomes.
- [ ] Terminal DLQ/quarantine, batch redrive, and appropriate monitoring permissions exist.
- [ ] Each cluster owns separate vhosts, users, permissions, and topology, scoping read/write per route.
- [ ] WAN connections enforce TLS/hostname verification per policy; zero secrets in URIs/logs/Git.
- [ ] Never confuse Erlang cookie or cluster membership with AMQP bridge authentication.
- [ ] Audit trail tracks edits to Shovel/Federation definitions, routing policies, and bridge code.

### Monitoring and Incident Response

- [ ] Track per-route ingress, successful egress, retries, unique IDs, and rejections.
- [ ] Track source ready/unacked, destination backlog, oldest event age, and end-to-end freshness.
- [ ] Metrics never put individual `eventId` values into Prometheus labels causing unbounded cardinality.
- [ ] Alerts configured for loops, backlog growth rate, disk alarms, timeouts, downstream lag, and queue age.
- [ ] Runbooks isolate **faulty routes** first rather than reflexively purging all queues.
- [ ] Simulated WAN outages, recovery, lost confirms, duplicates, poison messages, policy caps, and restarts in test.
- [ ] Tested rolling back routing changes without disrupting other valid routes.

## 18. Self-Assessment Questions

1. Why can an event loop through A → B → C → A even when each team only added a seemingly valid link?
2. What problem does a directed acyclic routing graph solve? When business events flow both ways, what must be distinguished?
3. How do `eventId`, `originCluster`, `visitedClusters`, and `hopCount` split responsibilities?
4. Why does capping `maxHops` not automatically prevent all fan-out amplification?
5. Can you rely solely on a `visitedClusters` header from an untrusted publisher to authorize routing?
6. Does Federation's `max-hops` guarantee preventing loops if applications or Shovels republish messages?
7. Under what topology setup can Shovel A→B and Shovel B→A create a loop?
8. Why can an idempotent consumer never replace eliminating cross-cluster routing loops?
9. When must `eventId` stay unchanged, and when should a new event ID with `causationId` be generated?
10. If the source produces 750 events/s while the bridge successfully forwards 700 events/s, how does backlog change in one hour?
11. With an 8.1 million message backlog and a net drain rate of 450 events/s, how long does catching up take?
12. Why is 12.15 GB of raw payloads not the total disk capacity required for an outbound quorum queue?
13. How does `max-length` with `overflow=reject-publish` affect publishers, and why are confirms/error handling required?
14. Is a 4-hour TTL suitable when combined outage + catch-up takes 8 hours?
15. Why should a bridge avoid holding thousands of unacked deliveries while the WAN is offline?
16. What do prefetch, concurrent workers, max in-flight confirms, and rate limits control together?
17. Is a rate cap in events/s enough when payload sizes vary widely?
18. Why does a reconnected bridge link not guarantee system B currently holds fresh data?
19. When broker B received an event yet the confirm was lost, why can retries create duplicates even without a loop?
20. If an event targets both A and C, why can ACKing source after A succeeds lose C's delivery obligation?
21. Name three signals distinguishing a loop, a WAN outage, and a bottlenecked destination consumer.
22. Why does `messages_ready = 0` at the source not prove events were processed cleanly at the destination?
23. Should `eventId` be attached as a label on every Prometheus metric? Why or why not?
24. When a loop is detected, why shouldn't you immediately purge all queues?
25. What evidence is needed before declaring the A → B → C pipeline fully recovered?

**Completion criteria:** learners design multi-cluster RabbitMQ connectivity **without replay loops**, enforcing routing allowlists, hop/fan-out budgets, and idempotency; quantify `λ`, `μ`, backlogs, disk/retention, and drain times; configure prefetch, rate limits, retry/backpressure, and terminal DLQs to match business requirements; and monitor and test lost-confirm windows, WAN outages, queue overflows, duplicates, and downstream bottlenecks. Success must be verified by **messages reaching the right destinations, accurate business effects, and data age within SLA**, never merely by a "connected" bridge indicator.
