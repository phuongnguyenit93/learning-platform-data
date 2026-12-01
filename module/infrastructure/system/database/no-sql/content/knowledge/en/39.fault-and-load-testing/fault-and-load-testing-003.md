# Disconnects, Packet Loss, High Latency, and Network Partitions

A booking system built with Java 21 writes bookings to a NoSQL database, updates inventory, and emits events to a search read model. Under normal conditions, an API call returns HTTP 201 in 80 ms. When a link between the application and database degrades, the request stalls for 3 seconds and times out. The client receives no answer, yet the database may have already committed the booking. If the client retries with a new ID, the user risks getting **two bookings**. If the application assumes a timeout always means rollback, it may report a false failure. If too many retries fire concurrently, the stressed database cluster can be knocked down by a **retry storm**.

In another experiment, two of three replicas can still see each other while the third replica is isolated. The cluster may still accept some operations on the majority side, while clients connected to the minority side observe errors or stale data. Once connectivity is restored, replica catch-up, change-log replay, and index rebuilding can continue generating heavy load even after the network is healthy again.

This lesson belongs to **NoSQL Database → Fault and Load Testing** and explains how to test four categories of network faults in a controlled way:

1. **Disconnects:** closed or reset sockets, dropped routes, inability to establish or keep connections.
2. **Packet loss:** a fraction of packets fail to arrive; triggers retransmissions and tail latency.
3. **High latency:** elevated RTT, jitter, queueing, and timeouts while the connection still appears alive.
4. **Network partitions:** groups of nodes/services cannot communicate with each other in certain directions while continuing to operate locally.

The goal is not just to check whether the service "is alive," but to prove **data invariants, consistency behavior, latency, per-operation availability, retry/idempotency, and recovery capability**. The lesson uses Java 21, MongoDB, Cassandra, DynamoDB, Redis, and search/CDC examples, fault injectors like Toxiproxy or Linux `tc/netem` in a test environment, along with a test matrix, runbooks, and exercises.

> **Principle:** When the network fails, client-side outcomes usually fall into three states: **confirmed success**, **definite contract failure**, or **undetermined (UNKNOWN)**. Never conflate timeout/lost ACK with rollback. Every scenario must verify **HTTP responses, post-fault authoritative state, side effects, replay/reconcile behavior, and metrics**.

> **Experiment safety:** Inject faults only in authorized test clusters and network namespaces with clear scope, time limits, stop conditions, and owners. Never apply `tc`/firewall/network partitions on shared machines or production outside an approved chaos engineering process. Commands and JSON snippets here are test guides, not default settings for every environment.

## 1. Network Fault Testing Differs from Regular Load Testing

**Load testing** applies a controlled level of demand to the system and observes throughput, latency, saturation, and errors.

**Fault testing** breaks one or more assumptions the system relies on, such as:
- A connection between two processes stays up.
- Request/response packets arrive on time.
- A replica sees recent writes.
- Heartbeats between nodes arrive promptly.
- Leader and followers can communicate.
- CDC consumers can read the log.
- Connections from the API to dependencies stay healthy.

Combining both produces a **fault-under-load test**: establish background load, inject the fault, observe degradation, recovery, and backlog catch-up, then verify data correctness.

### 1.1. Asking the Right Questions

Do not ask only:
- Is at least one node in the cluster healthy?
- Did the driver reconnect automatically?
- How many requests returned HTTP 200?

Ask:
- Which bookings were created despite client timeouts?
- Are there any duplicate bookings for the same logical `operationId`?
- Was inventory decremented twice?
- Were there two write owners in the same epoch?
- Did reads within the same session regress in version?
- Which side of the partition is permitted to serve results?
- Did data in replicas/search indexes converge?
- After healing, how long did tail latency and retry queues take to stabilize?
- Were RPO/RTO, availability, and freshness SLOs met per contract?

### 1.2. Key Terminology

- **Per-operation availability:** the fraction of valid reads/writes completing within deadline—not necessarily equal to node health.
- **Safety:** properties that must never be violated, e.g., no double booking and no version regression.
- **Liveness:** the system keeps making progress, e.g., valid requests eventually commit when quorum exists.
- **Consistency:** which read/write orderings are allowed to be observed under the engine and API guarantees.
- **Durability:** an acknowledged write survives according to the declared storage/replication guarantees.
- **Recovery:** returning to service, replica catch-up, repair, index rebuild, and queue draining.
- **Steady state:** stable load and latency prior to fault injection.
- **Blast radius:** the number of tenants/requests/nodes affected.

## 2. Distinguishing Four Types of Network Faults

| Fault | Description | Client-Side Observation | Typical Risk |
|---|---|---|---|
| Disconnect | Socket closed/reset or cannot connect | Connection refused/reset, socket error | Lost ACK; reconnect storm |
| Packet loss | Fraction of TCP/IP packets dropped | Retransmissions, higher RTT/p99, deadlines hit | Head-of-line blocking, retries |
| High latency | Channel works but is slow/jittery | Slow reads/writes, timeouts | Queue buildup, stale responses |
| Network partition | Groups of nodes cannot communicate along specific paths | Only one subset reachable; leader election/quorum loss | Unavailable ops, stale reads, split-brain if fencing fails |

### 2.1. Disconnects Are Not Random Packet Loss

Immediate socket close:
- Client may fail fast.
- Driver may open a new connection.
- An in-flight request may have already reached the server.
- The response may be lost.

1% TCP packet loss:
- The connection may stay open.
- TCP retransmissions mask some losses.
- Tail latency grows nonlinearly.
- Timeouts occur even without explicit reset errors.

### 2.2. Delay Is Not a Partition

Adding 200 ms latency can:
- Delay heartbeats.
- Cause the driver to mark a node unavailable.
- Trigger election/failover depending on settings.
- Build up queues.

Yet both sides can still exchange messages if deadlines permit. A true partition is a loss of reachability for at least some communication pairs/directions during a window.

### 2.3. Network Partitions Can Be Asymmetric

Examples:
- A cannot send to B, while B can still send to A.
- Client reaches the database, while database responses back to the client are dropped.
- Node1 sees Node2, while Node2 does not see Node1.
- Cross-zone replication breaks while client→primary traffic still works.

Testing only "disable the entire network" does not cover asymmetric partitions or one-way response loss.

### 2.4. The Network Layer Matters

A fault can occur at:
- DNS resolution.
- TCP connect.
- TLS handshake.
- Established socket.
- Request write.
- Server request processing.
- Server response.
- Load balancer/network proxy.
- Cross-region replication.
- Storage/object store dependencies.

The same timeout message can come from very different phases. Fixtures must state the exact fault phase.

## 3. Modeling a Write Request

~~~~mermaid
sequenceDiagram
    participant C as Java client
    participant D as NoSQL leader/owner
    participant R as Replicas
    C->>D: Write operationId=OP-91
    D->>D: Validate + apply/commit
    D->>R: Replicate / quorum protocol
    R-->>D: Acks according to policy
    D--xC: ACK lost on network
    Note over C: Timeout; commit state UNKNOWN
    C->>D: Reconcile by operationId
    D-->>C: Canonical committed result
~~~~

A client timeout **does not prove** the server did nothing. Possible realities:

1. Not a single request byte was sent.
2. Partial request sent; server could not parse it.
3. Server received the request but did not commit.
4. Server committed and the ACK was dropped.
5. Server committed on the leader, but replication/durability did not reach the desired ACK level.
6. Server finished and the response arrived too late, after the client deadline expired.
7. Driver retried silently, turning one logical operation into multiple physical attempts.

### 3.1. Outcome Taxonomy

| Outcome | Observable Condition | Recommended Action |
|---|---|---|
| CONFIRMED_SUCCESS | ACK under clear contract | Return canonical result; continue workflow |
| CONFIRMED_REJECTION | Validation/conditional conflict definitely uncommitted | Return semantic error |
| UNKNOWN | Deadline, lost ACK, connection reset in ambiguous window | Reconcile authoritative state/operation ledger |
| TEMPORARY_UNAVAILABLE | No quorum/leader or no route | Bounded retry or fail fast |
| STALE_READ | Read does not yet reflect committed version | Follow contract: wait/fallback/retry; do not assume source write failed |

### 3.2. ACK Has Multiple Meanings

Depending on the database, an ACK can mean:
- Request received.
- Applied in memory.
- Written to WAL.
- Fsynced/durable on one node.
- Replicated to some nodes.
- Committed by quorum.
- Visible in index/search.

Do not apply a blanket rule like "HTTP 200 = durable across every region." Tests must match the write concern, consistency level, transaction protocol, or provider documentation for that operation.

### 3.3. Read-After-Write

When a write is ACKed and immediately read via:
- Follower.
- Secondary index.
- Global secondary index.
- Search index.
- Cache.

you may see an older version if the contract is eventual. Tests must know the read source and its committed guarantee instead of applying a strong-consistency oracle to an eventually consistent read model.

## 4. CAP: Do Not Reduce It to "Pick Two of Three"

During a network partition, a distributed system cannot simultaneously satisfy **linearizability (C in the CAP theorem)** and **availability for every request to non-failing nodes (A)** under the theorem's formal model and assumptions. Even so, labeling a store "CP database" or "AP database" does not immediately dictate every endpoint's behavior:

- Writes requiring quorum may be unavailable on the minority side.
- Local/eventual reads may still be served on a single node.
- Administrative/read-only operations follow distinct behavior.
- A session with `minVersion` may reject stale reads.
- Leaderless conflict resolution carries different tradeoffs than leader-based systems.
- In non-partitioned operation, latency/consistency also trades off (often discussed via PACELC).

### 4.1. Test per Operation and Guarantee

Never assert "the Cassandra cluster must stay available" without specifying:
- Read or write?
- Consistency level?
- Replication factor?
- Reachable replica count?
- Which coordinator?
- Deadline?
- Repair/hinted handoff?
- Is the request idempotent?

The same applies to MongoDB, Redis, and DynamoDB: configuration and endpoint determine behavior.

### 4.2. R + W > N Is Not a Universal Pass

Quorum overlap inequalities help in specific models, yet do not automatically guarantee linearizability:
- Replica membership can change.
- Handoffs/caches/replication lag.
- Sloppy quorums or topology specifics.
- Clock/lease/election semantics.
- Read repair and conflict reconciliation.
- Cross-region eventual replication.

Use the official guarantees of the actual engine/configuration as your oracle.

## 5. Fault Model Before Execution

A fault specification should capture:

~~~~yaml
scenarioId: nosql-net-partition-553-01
scope:
  environment: isolated-test-cluster
  source: api-node-a
  destination: db-node-c
  direction: client-to-server
fault:
  kind: packet-loss
  lossPercent: 15
  durationSeconds: 45
workload:
  readsPerSecond: 120
  writesPerSecond: 30
  tenantDistribution: skewed
  seed: 553001
invariants:
  - noDuplicateBookingForSameOperationId
  - noNegativeInventory
  - noCrossTenantRead
  - monotonicSourceVersion
recovery:
  removeFaultAfterSeconds: 45
  verifyUntilSeconds: 180
abort:
  - sustainedUnexpectedDataCorruption
  - testEnvironmentEscapesIsolation
~~~~

Values are illustrative only, not default safe limits. The experiment must specify:
- Fault owner.
- Start/end timestamps.
- Recovery/unwind command.
- Baseline.
- Assertions.
- Telemetry.
- Abort criteria.

### 5.1. Model Network Edges, Not Just Nodes

A cluster has many paths:
- API ↔ primary.
- API ↔ secondary.
- Primary ↔ secondary.
- Coordinator ↔ replicas.
- Region A ↔ Region B.
- CDC source ↔ broker.
- Broker ↔ projection consumer.
- Database ↔ KMS/object storage/control plane.

Faults on each edge behave differently. A proxy placed between API and DB does not automatically recreate an internal partition between DB nodes.

### 5.2. Verify Which Layer Actually Receives the Injection

If a proxy only handles new TCP connections:
- Existing pooled connections may bypass the proxy.
- DNS caching may keep old routes.
- A load balancer may shift requests to another node.
- Retry logic may route around the faulted path.

Measure **which traffic the fault actually affected** before concluding the system is resilient.

## 6. Designing a Meaningful Baseline

Before injecting a fault, run long enough to stabilize:
- Offered request rate per operation.
- Completed throughput.
- p50/p95/p99 latency.
- Error rate.
- Driver pool utilization/queue wait.
- Replica lag.
- CDC lag.
- Leader election health.
- CPU, memory, network retransmissions.
- Partition/hot-key distribution.
- Source/version correctness.

### 6.1. Data Evidence

Build fixtures containing:
- Two tenants sharing the same logical `bookingId` if allowed by contract.
- Booking inventory with 1 slot remaining.
- A document at version 4 for two competing writers.
- Duplicate `operationId`.
- A `DELETE` tombstone at v7.
- Source at v8 and projection at v7.
- Read model/search index lagging within contract.

Do not measure only QPS on random data; include **invariants that distinguish right from wrong**.

### 6.2. Injecting the Fault Under Steady Load

Example:
1. Warm-up.
2. Baseline for 2 minutes.
3. Inject fault for 45 seconds.
4. Remove fault.
5. Observe recovery for 3 minutes.
6. Reconcile.
7. Record results.

Durations are examples. Adjust them when your real SLOs, timeouts, or replication cycles differ.

### 6.3. Background Load and Canary Operations

Maintain a mix of:
- Point reads.
- Range/page reads.
- Conditional booking writes.
- Cancel/confirm operations.
- CDC events.
- Cache access.
- Search queries.

Simultaneously send tagged operations with dedicated tracking IDs for post-fault reconciliation.

## 7. Disconnects: Phases to Test

### 7.1. Before Connection Establishment

Faults:
- DNS fails to resolve.
- TCP connection refused.
- Connect timeout.
- TLS handshake failure.

Oracle:
- Service does not hang indefinitely.
- Connect timeout is bounded.
- Pool configuration does not spawn unbounded connect attempts.
- Returns retryable error per contract.
- Writes no data if the request never reached the source.

### 7.2. While Sending the Request

Fault occurs after the client opens the socket:
- Byte stream may contain only part of the request.
- Driver may have finished sending everything.
- Uncertain whether server parsed/committed.

Test outcome is `UNKNOWN` unless definitive rejection proof exists.

### 7.3. After Server Commit, Before Sending ACK

Critical fixture:
- Server writes successfully.
- Proxy drops/resets response.
- Client times out.
- Client retries with the same `operationId`.
- Expect exactly **one logical booking**.

### 7.4. After ACK Reaches Client

Disconnecting after ACK verifies:
- Driver reconnects for subsequent reads.
- Server durability guarantee holds.
- Read preference/fallback behavior works.
- Connection loss never reverses an acknowledged write.

### 7.5. Half-Open Sockets

One direction breaks while TCP does not immediately report an error:
- Requests may stall until timeout.
- Pool may hold connections that look alive.
- Health checks may miss it.
- Threads/queues may remain pinned.

Tests must measure deadlines, pool exhaustion, and recovery time—not just error rates.

## 8. Packet Loss: From Retransmissions to Tail Latency

Packet loss rarely surfaces as a direct "packet lost" error in a TCP-based Java app. TCP may:
- Retransmit.
- Shrink the congestion window.
- Increase effective RTT.
- Cause head-of-line blocking.
- Stretch the entire connection lifetime.
- Lead to application-layer timeouts.

### 8.1. Controlled Test Rates

Illustrative levels:
- 0% baseline.
- 0.1% loss.
- 1% loss.
- 5% loss.
- Burst loss: 10% for 5 seconds.
- 100% loss in one direction to simulate a blackhole.

Do not test only uniform random loss; real incidents often exhibit **bursty loss**.

### 8.2. Packet Loss and TCP vs. UDP

NoSQL clients typically use TCP, though some systems also use UDP or control protocols. Toxiproxy mainly manipulates streams/proxies at the TCP layer; simulating IP-layer packet loss or other protocols may require `netem`/network namespaces. Never equate "proxy closes stream" with "x% IP packet loss."

### 8.3. Specific Metrics

- TCP retransmits.
- Resets/timeouts.
- RTT variance.
- Connection attempts.
- In-flight requests.
- End-to-end p99/p999.
- Pool saturation.
- Retry rate.
- Server requests per logical operation.
- Egress/ingress traffic.

### 8.4. Never Conclude from Average Latency Alone

If p50=40 ms while p99=5,000 ms, user experience and retry storms can be severe. Report tail latency and timeout fraction at each loss level.

## 9. High Latency: A Request's Budget

Suppose an API has a 1,200 ms deadline. One request must cover:
- API parsing/auth.
- DB request.
- Possible retries.
- Cache/search calls.
- Response serialization.

If the DB request timeout is 2,000 ms, it already exceeds the entire API deadline; retries will blow past the budget.

### 9.1. Layered Timeouts

| Layer | Example | Role |
|---|---|---|
| Connect timeout | 200 ms | Caps time waiting to open socket |
| Pool acquisition timeout | 100 ms | Caps queue wait for a connection |
| Per-attempt deadline | 600 ms | Prevents a single attempt from running too long |
| Overall operation deadline | 1,000 ms | Caps the entire retry chain |
| HTTP request deadline | 1,200 ms | Client-visible budget |
| CDC catch-up bound | 5 s | Freshness contract |

Values are illustrative. Actual configuration depends on latency distributions and driver semantics; not every driver exposes options under these exact names.

### 9.2. Propagate Deadlines Across Layers

If the API has 300 ms left, a dependency call should not wait 1,000 ms. Ensure:
- Deadline/cancellation propagation.
- Never start a retry without enough budget remaining.
- Never wait indefinitely on an expired future.
- Stop duplicate background retries once the operation completes.
- Enforce connection pool wait timeouts.

### 9.3. Queueing and Overload

When the network slows down:
- In-flight requests grow.
- Connection pools fill up.
- Thread/virtual-thread counts climb.
- Queue latency spikes.
- Timeouts trigger retries.
- Retries increase offered load.
- A recovering cluster gets slammed by queued backlogs.

Experiments must measure both raw network delay and delay caused by **feedback load onto the system itself**.

### 9.4. Jitter and Asymmetric Delay

A request taking 5 ms outbound + 700 ms return differs from 700 ms outbound + 5 ms return in:
- Server commit timing.
- Client-observed timeouts.
- Heartbeat/election responses.

Test both upstream and downstream when your proxy supports it, or use controlled bidirectional network routing.

## 10. Network Partitions: Quorum, Leader, and Split-Brain

Suppose three database nodes A, B, C are partitioned into A and (B, C):

~~~~mermaid
flowchart LR
    subgraph Minority["Group 1"]
        A["DB A"]
    end
    subgraph Majority["Group 2"]
        B["DB B"]
        C["DB C"]
        B <--> C
    end
    A -.-x B
    A -.-x C
~~~~

This diagram is illustrative. Actual behavior depends on consensus/quorum and deployment topology.

### 10.1. Questions to Test

- Was the leader on A or B?
- What is the actual quorum size?
- Does group A keep accepting writes?
- Do B and C elect a new leader?
- Are clients talking to A redirected or failed fast?
- Do ACKed writes survive the election?
- When the old leader returns, is it fenced from writing?
- Does replica catch-up cause write/read latency spikes?

### 10.2. Safety vs. Availability

A system prioritizing linearizable writes may reject writes on the minority side. That can be **contract-compliant behavior**, not a bug. A system permitting local writes on multiple sides must resolve conflicts; tests must verify conflict policy and business invariants.

### 10.3. Split-Brain

Split-brain happens when two sides both believe they hold write authority due to:
- Stale leader.
- Unverified expired lease.
- Missing fencing.
- DNS/routing errors.
- Overlapping manual failovers.

Enforce an **authority epoch/generation** or engine/app-supported fencing mechanism. Do not merely check whether a UI displays the word "LEADER."

### 10.4. Cross-Region Guarantees

Cross-region replication usually has different latency and conflict semantics than intra-region quorum. When a region partitions:
- Local writes may continue or be blocked.
- Remote state becomes stale.
- Global uniqueness may be harder to enforce.
- Failover requires data/operation reconciliation.

Never assume a global strong guarantee if the provider only promises eventual replication.

## 11. Partition Test Matrix

| Case | Lost Reachability | Questions |
|---|---|---|
| App ↔ DB primary | App cannot reach leader | Driver re-routes? Writes UNKNOWN? |
| App ↔ secondary | Only secondary unreachable | Read preference/fallback? |
| Leader ↔ follower | One follower stops receiving log | Quorum, lag, catch-up? |
| 1 node ↔ 2 nodes | Minority/majority split | Election/fencing? |
| 2 zones ↔ each other | Zone split | Per-zone availability? |
| Region A ↔ B | Cross-region replication loss | RPO/conflicts? |
| CDC consumer ↔ source | Change feed stalls | Freshness/backfill? |
| DB ↔ KMS/control plane | Data plane still up? | Credential/key dependency? |
| App ↔ cache | Cache unreachable | Source fallback/stampede? |
| App ↔ search | Index endpoint unreachable | Graceful degradation? |
| One-way response loss | ACKs do not return | Unknown commits/retry correctness? |
| DNS/LB failure | Node alive, wrong route | Discovery/connection drain? |

### 11.1. Client-Side Partitions Matter Too

Database nodes may all see each other while clients in Zone A cannot reach the cluster. No failover necessarily happens; tests should verify client connection selection, timeouts, fallbacks, and rate caps.

### 11.2. Network Healing Does Not Mean the Cluster Has Recovered

After reconnection:
- Replicas are still catching up.
- Repair/compaction may start.
- Backlogs grow.
- Search indexes lag.
- Caches are cold.
- Connection pools need refreshing.
- An old leader may still be stale.
- Cross-region conflict resolution may still be running.

Measure the recovery window **until invariants and SLOs are met again**, not just from the moment the proxy toxic is removed.

## 12. Designing Safety Oracles

Safety properties usually outweigh transient error rates:

### 12.1. No Double-Booking

A booking slot allows at most one `CONFIRMED` booking:
- Two requests for the same slot.
- Network fault at commit/ACK.
- Client retries with the same logical `operationId`.
- After recovery, count authoritative confirmed bookings.
- Expected count follows the inventory invariant, not HTTP success count.

### 12.2. No Duplicate Charge

One payment `operationId` must produce at most one logical charge:
- Inject timeout after provider/DB success.
- Retry request.
- Reconcile provider/ledger.
- Never treat two network attempts as two business transactions.

### 12.3. Version Monotonicity

If the booking source reaches version 8, a stale version 7 event must not revert the source or read model back to 7 under the projection contract.

### 12.4. Tenant Isolation

Network retries, fallback reads, cache hits, or leader failovers must never switch tenant scope. Include test data where two tenants share the same `bookingId` to catch key-namespacing bugs and missing tenant filters.

### 12.5. No Resurrection of Deletes/Tombstones

A `DELETE` at v9 must win over a late-arriving upsert at v8, even after partition/catch-up. Also test TTL/erasure policies.

### 12.6. Never Assert Record Count Alone

Two datasets with identical counts can still differ in key membership, amounts, or versions. Compare:
- Stable business key.
- Tenant.
- Operation ID.
- Version.
- Canonical business fields.
- Delete markers.
- External side-effect ledger.

## 13. Liveness and Performance Oracles

A test can pass safety while serving far too few requests. Separate:

- **Safety:** all committed operations obey invariants.
- **Liveness:** when conditions allow, valid operations make progress.
- **Availability:** fraction of requests succeeding within deadline per operation.
- **Latency:** p50/p95/p99, timeouts.
- **Recovery:** failover time, catch-up time, time to restore SLO.
- **Freshness:** source vs. read model version lag.
- **Cost:** CPU/IO/network, queues, retry amplification.

### 13.1. Do Not Mistake Designed Behavior for Regression

If a partition prevents the minority side from committing linearizable writes, a drop in write success on that side is expected. The test may pass safety while recording availability loss against SLO.

### 13.2. Time-Bounded Recovery Targets

Example test contract:
- Within 90 seconds after fault removal, p99 returns below target.
- Within 30 seconds, CDC lag drops below 5 seconds.
- Zero `UNKNOWN` outcomes remain unresolved past the reconciliation deadline.
- Zero duplicate side effects.

Every threshold must come from your system's real targets rather than treating illustrative numbers as universal guarantees.

## 14. Offered Load, Completed Throughput, and Coordinated Omission

A **closed-loop** load generator waits for one request to finish before sending the next:
- When the DB slows down, it automatically reduces RPS.
- Completed throughput drops.
- Measured latency may ignore requests that should have arrived on schedule.

When testing a service under a fixed arrival rate, use an open-loop generator or suitable scheduling model tracking:
- Planned arrivals.
- Sent arrivals.
- Completed responses.
- Queued/dropped arrivals.
- Deadline expirations.
- End-to-end latency measured from scheduled arrival time if modeling user demand.

### 14.1. Retry Amplification

Definition:

\[
A_{\mathrm{retry}} =
\frac{\text{physical DB attempts}}
{\text{logical user operations}}
\]

If 1,000 logical requests generate 4,000 attempts, \(A = 4\). Increasing retries while the DB is overloaded can slow cluster recovery further.

### 14.2. Little's Law and Queue Waiting

An operational intuition:

\[
L \approx \lambda W
\]

When arrival rate \(\lambda\) stays constant while service time \(W\) rises, in-flight/queued requests \(L\) grow. Concurrency and queue caps are essential; never let memory and connections grow unboundedly.

### 14.3. Compare Load per Operation

Do not report a single system-wide p99 when:
- Point reads look fine.
- Conditional writes time out.
- Search queries are stale.
- CDC lag spikes.

Each operation has its own contract and data tier.

## 15. Retry Policy: Retry Only with Justification

A sound retry policy needs:
- Classification of retryable vs. non-retryable errors.
- Max attempt cap.
- Overall deadline.
- Exponential backoff with jitter.
- Operation idempotency.
- Circuit breaker/admission control.
- Per-tenant rate limiting.
- `UNKNOWN` outcome reconciliation.

### 15.1. Do Not Retry Every Error

Never retry indefinitely:
- Invalid input.
- Authorization denied.
- Conditional write conflict.
- Unknown enum/schema.
- Permanent permission error.
- Contract hard quota limit.

Conditionally retryable:
- Connection reset.
- Timeout.
- Temporary leader election.
- Transient throttling.
- Driver/engine-defined retryable error codes.

However, for write timeouts, **retries must preserve the logical `operationId`**.

### 15.2. Exponential Backoff

Example:

~~~~text
attempt 1 immediately
attempt 2 after random delay in [0, 100 ms]
attempt 3 after random delay in [0, 200 ms]
attempt 4 after random delay in [0, 400 ms]
stop if no overall deadline
~~~~

Numbers are illustrative. Jitter desynchronizes retries across clients. If all clients reconnect at exactly 1 second, recovery can get hit by a synchronized wave.

### 15.3. Retry Budgets

A policy may limit:
- Retry attempts per request.
- Total retry RPS per service.
- Retry rate per tenant.
- Retry concurrency.
- Retry volume relative to successful baseline traffic.

Retries only help if the system still has capacity; sometimes failing fast is better.

### 15.4. Driver Retries Do Not Equal End-to-End Idempotency

A database driver may retry certain writes on its own. That alone does not prevent:
- An API creating a new `bookingId` on each client retry.
- Calling a payment provider twice.
- Sending two emails.
- Publishing duplicate outbox events.
- An HTTP gateway retrying at another layer.

Tests must observe **every retry layer**.

## 16. Java 21: Three-State Outcome Model

A domain API should not treat every exception as a confirmed failure.

~~~~java
public sealed interface WriteOutcome
        permits WriteConfirmed, WriteRejected, WriteUnknown {
}

public record WriteConfirmed(
        String bookingId,
        long committedVersion
) implements WriteOutcome {}

public record WriteRejected(
        String code,
        boolean retryable
) implements WriteOutcome {}

public record WriteUnknown(
        String operationId,
        String reason
) implements WriteOutcome {}
~~~~

In the business service:
- `CONFIRMED`: return canonical result per transaction contract.
- `REJECTED`: handle by error code; do not mutate automatically.
- `UNKNOWN`: read authoritative operation ledger by `operationId` to reconcile.

### 16.1. Operation IDs Must Be Stable

If a user resubmits the same logical booking request after a timeout:
- Reuse the same idempotency key.
- Payload fingerprint must match.
- Enforce tenant scope.
- If the operation already committed, return the existing result.
- If a conflicting payload uses the same key, reject.
- If status is uncertain, continue reconciling or return pending/unknown per contract.

### 16.2. Never Mint a New `bookingId` Before Each Physical Retry

If every retry mints a new ID:
- The system can create two bookings even if the database writes each ID once.
- Per-key conditional inserts cannot prevent duplicate logical intents.
- Separate operation identity and business invariants cleanly.

## 17. Java 21: Deadlines and Retry Classification

A pure Java helper illustrating deadline tracking:

~~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

public final class Deadline {
    private final long endNanos;

    public Deadline(Duration budget) {
        if (budget.isZero() || budget.isNegative()) {
            throw new IllegalArgumentException("budget");
        }
        long now = System.nanoTime();
        long delta = budget.toNanos();
        this.endNanos = Math.addExact(now, delta);
    }

    public long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }

    public boolean expired() {
        return remainingNanos() == 0L;
    }

    public long remainingMillis() {
        return TimeUnit.NANOSECONDS
                .toMillis(remainingNanos());
    }
}
~~~~

This is illustrative, not a wraparound-proof deadline utility for arbitrarily long-running processes. In production, account for monotonic clocks, cancellation/interruption, and driver-level timeout propagation.

### 17.1. Never Use Wall Clock for Elapsed Time

`System.currentTimeMillis` can jump due to NTP/time adjustments. `System.nanoTime` is appropriate for measuring durations within one process. Log UTC timestamps separately to build incident timelines.

### 17.2. Deadlines Must Cover Queue Time

A request waiting 900 ms in the connection pool followed by a 500 ms DB call has already blown a 1,200 ms HTTP deadline. Never measure only server execution time while ignoring queue wait.

### 17.3. Cancellation Does Not Guarantee Server Write Undo

Client cancellation ends local waiting/attempts only; it does not prove a database rollback. The state may still be `UNKNOWN` and require reconciliation.

## 18. Java 21: Deterministic Fault Harness for Lost ACK

Before testing against a real database, you can verify business semantics with a controlled fake transport.

~~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.atomic.AtomicLong;

public final class FakeBookingStore {
    private final Map<String, WriteConfirmed> ledger =
            new ConcurrentHashMap<>();
    private final AtomicLong nextVersion =
            new AtomicLong();

    // Simulates a durable idempotency ledger in memory.
    public WriteConfirmed commitOnce(
            String tenantId,
            String operationId
    ) {
        String key = tenantId + ":" + operationId;
        return ledger.computeIfAbsent(
                key,
                ignored -> new WriteConfirmed(
                        "B-" + operationId,
                        nextVersion.incrementAndGet()
                )
        );
    }

    public WriteConfirmed find(
            String tenantId,
            String operationId
    ) {
        return ledger.get(tenantId + ":" + operationId);
    }

    public int logicalOperations() {
        return ledger.size();
    }
}
~~~~

Test logic:

~~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

final class LostAckTest {
    @Test
    void retrySameOperationDoesNotDuplicateBooking() {
        FakeBookingStore store = new FakeBookingStore();

        // First request commits, but its response is lost.
        store.commitOnce("T-A", "OP-91");
        WriteOutcome observed =
                new WriteUnknown("OP-91", "ACK_LOST");

        assertInstanceOf(WriteUnknown.class, observed);

        // Retry/reconcile with the same logical operation ID.
        WriteConfirmed retried =
                store.commitOnce("T-A", "OP-91");
        WriteConfirmed canonical =
                store.find("T-A", "OP-91");

        assertEquals(canonical, retried);
        assertEquals(1, store.logicalOperations());
    }
}
~~~~

### 18.1. What Fake Tests Do Not Prove

- Durability across process crashes.
- Distributed atomicity between ledger and booking write.
- Transaction isolation.
- Driver timeout semantics.
- Quorum election/replica lag.
- Cross-region idempotency.

In a real NoSQL adapter, **the operation ledger and booking write need an atomic/conditional boundary or a designed reconciliation protocol**. An in-memory map merely illustrates the logical operation invariant.

### 18.2. Add Adversarial Data

Test same `operationId` with a different payload:
- Must reject with conflict.
- Must not return the canonical result of a mismatched intent without checking fingerprint.
- Must not allow tenant B to access tenant A's operation.

## 19. Injecting Faults with a Proxy in the Test Environment

A common tool for TCP fault injection is **Toxiproxy**. It sits between client and backend; the client connects to the proxy and the proxy forwards to the database.

~~~~mermaid
flowchart LR
    JAVA["Java test client"] --> PROXY["Fault proxy"]
    PROXY --> DB[("NoSQL test instance")]
    CTRL["Test controller"] -.-> PROXY
~~~~

Example proxy definition:

~~~~json
{
  "name":"db-test",
  "listen":"0.0.0.0:27018",
  "upstream":"mongo-test:27017"
}
~~~~

A downstream server→client latency toxic can be declared via the API of your Toxiproxy version:

~~~~json
{
  "name":"server-response-delay",
  "type":"latency",
  "stream":"downstream",
  "toxicity":1.0,
  "attributes":{
    "latency":800,
    "jitter":100
  }
}
~~~~

**Verify the exact API and upstream/downstream direction semantics of your proxy version.** A proxy-level latency toxic does not replicate every characteristic of IP-level packet loss.

### 19.1. Proxy Fault Modes

- Client→server delay.
- Server→client delay.
- Reset/close connection.
- Bandwidth throttling.
- Server response truncation.
- Timeout/blackhole-like behavior.
- Proxy enable/disable toggles.

Exact capabilities depend on tool and version. Do not "simulate" packet loss with a command that never actually drops IP packets and then claim you tested TCP retransmission.

### 19.2. Proxy Limitations

- Typically sits on a single client→server path.
- Rarely intercepts node↔node cluster traffic.
- Existing connections may bypass it unless the app routes exclusively through the proxy.
- Load balancers/driver discovery may switch to another address.
- The proxy instance itself can become a bottleneck.

Document the topology and verify that test traffic actually traverses the proxy.

## 20. Linux `tc/netem`: Network-Layer Simulation

Inside an isolated Linux network namespace or test container, `tc/netem` can inject:
- Added delay.
- Jitter.
- Packet loss.
- Duplication/reordering.
- Emulated corruption.
- Configured latency distributions.

Illustrative example **for isolated environments only**:

~~~~bash
# Example only; apply inside an isolated test namespace/container.
tc qdisc add dev eth0 root netem delay 200ms 50ms loss 1%

# Remove the injected fault.
tc qdisc del dev eth0 root
~~~~

### 20.1. Preconditions Before Running

- `eth0` must genuinely be the test interface.
- `CAP_NET_ADMIN` is scoped to the test namespace.
- Know the exact flows affected.
- Cleanup runs even if the test process crashes.
- Never run on a shared host network or production.
- Rollback path exists.
- Avoid accidentally stacking multiple `qdisc` rules.

### 20.2. Loss and Delay Direction

An egress rule on an interface affects only that outbound direction; testing the return path may require configuring the peer interface/namespace. Never assume a single `tc` rule creates a bidirectional partition.

### 20.3. Reproducible Experiments

Record:
- Interface/namespace.
- Kernel/tool version.
- Command/config.
- Random seed if supported by the tool.
- Duration.
- Measured actual RTT/loss.
- Recovered network state.
- Test artifacts.

Network-layer faults interact with congestion control and retransmission algorithms; resulting latency forms a distribution rather than a fixed +200 ms offset.

## 21. Creating Safe Network Partitions

To test an `A | B,C` partition:
1. Use three DB test nodes across two network namespaces/zones.
2. Block traffic `A↔B` and `A↔C` for a bounded duration.
3. Keep `B↔C` connected.
4. Place clients on both sides if needed.
5. Observe quorum/leader/failover.
6. Run operations per contract.
7. Remove partition rules.
8. Wait for cluster convergence.
9. Reconcile state and side effects.

### 21.1. One-Way vs. Two-Way

Test:
- `A→B` blocked, `B→A` allowed.
- `B→A` blocked, `A→B` allowed.
- Both directions blocked.

Never assume leader detection/election behaves symmetrically.

### 21.2. Blocking One Port Is Not a Complete Partition

Other traffic may continue via:
- Replication on another port.
- Gossip/control plane.
- Load balancer routes.
- Alternative DNS entries.
- Node discovery addresses.
- Monitoring/control channels.

Maintain a port/protocol map and verify actual reachability between every node pair.

### 21.3. Impact on Clocks and Leases

Network partitions can cause lease expiry/elections. Never alter system clocks just to simulate packet loss; clock skew is a separate fault class and should be tested independently before combining.

## 22. MongoDB: Testing Primary, Secondary, and Write Concern

In a MongoDB replica set:
- Primary handles writes in standard operation.
- Secondaries replicate and may serve reads per read preference.
- Elections change the primary.
- Write concern/read concern/sessions/transactions govern guarantees.
- Network failures can trigger driver server selection timeouts.

### 22.1. Minimum Scenarios

1. App loses TCP to primary while still reaching a secondary.
2. Primary is isolated from majority.
3. A secondary lags in replication.
4. Client loses ACK after a write committed under its write concern.
5. Stepdown/failover during a conditional update.
6. Reading from a lagging secondary.
7. Transaction commit returns an uncertain outcome.
8. App reconnects after election.

### 22.2. Key Assertions

- Zero duplicate bookings for the same logical `operationId`.
- Zero rollback of writes the API declared durable per write concern.
- Stale primary cannot keep accepting writes against election/fencing rules.
- Read preference is honored.
- Strong/session read contracts hold when appropriate `readConcern` is configured.
- Retryable writes/transactions follow driver error labels and behavior.
- Do not rely on a single exception type for all network faults.

### 22.3. "Majority" Does Not Equal Every Possible Durability Guarantee

Depending on replication/journaling/config, majority ACK has specific semantics and limits. Never assert a durability level the engine/config does not promise. Verify `writeConcern`, journaling, topology, and failover behavior for the exact version under test.

### 22.4. Read Models Outside MongoDB

The MongoDB source may be accurate while an OpenSearch index or Redis cache is stale. Test separately:
- Source correctness.
- Projection freshness.
- Fallback behavior.
- Cache invalidation.

## 23. Cassandra: Testing Consistency Levels and Replica Reachability

Cassandra exposes per-operation consistency levels, replication factors, token placement, coordinators, and repair mechanisms.

### 23.1. Sample Matrix

For a key with replication factor 3 in one datacenter:
- Isolate one replica, test reads/writes at consistency `ONE`.
- Isolate one replica, test `LOCAL_QUORUM`.
- Isolate two replicas, test `LOCAL_QUORUM`.
- Isolate coordinator from some replicas.
- Heal links and observe hinted handoff/repair per config.
- Test stale reads, timestamp conflicts, and tombstones.

This is an **experiment framework**, not a guarantee that every operation succeeds or fails regardless of specific topology and state.

### 23.2. Quorum Must Match Datacenter Scope

`LOCAL_QUORUM` differs from `QUORUM` in multi-DC deployments; tests must account for:
- Replication strategy.
- Per-DC replica count.
- Which replicas actually own the partition.
- Coordinator placement.
- Read/write consistency levels.
- Driver routing.

Never kill an arbitrary node and compute quorum as if every node holds a replica of the key.

### 23.3. Last-Write-Wins and Timestamps

A write that is "newer by application version" may not win if storage timestamp conflict semantics differ. Test:
- Two conflicting writes.
- Clock skew.
- Tombstone timestamps.
- Repair behavior.
- Explicit versioned models when the domain requires monotonicity.

### 23.4. LWT/Conditional Updates

When using lightweight transactions/conditional statements:
- Retrying a timeout can produce `UNKNOWN`.
- Conditional failure is an expected conflict, not something to auto-retry like a network glitch.
- Reconcile current state/`operationId`.

## 24. DynamoDB: Endpoints, GSIs, and Global Tables

Because DynamoDB is a managed service, you cannot partition individual storage nodes the way a self-hosted cluster allows. Within permitted scope, tests can:
- Inject faults on the client↔endpoint link via proxy/test network.
- Simulate SDK timeouts/retries/throttling with test doubles where needed.
- Test regional endpoint outage/failover policies.
- Observe GSI/read-model eventual consistency.
- Test Global Tables cross-region conflicts/recovery within service/provider limits.

### 24.1. Base Table and GSIs

- A successful base-table write does not mean the GSI reflects it immediately.
- GSIs have their own eventual consistency semantics.
- Querying a GSI after a fault requires bounded polling within the freshness contract.
- Never treat absence in a GSI as proof the source record does not exist.

### 24.2. Conditional Writes

Test:
- `ExpectedVersion` match.
- `ExpectedVersion` mismatch.
- Timeout after commit.
- Retry with same operation ID.
- Throttling and backoff.
- Partial batch results.

SDK retry support alone does not make an arbitrary multi-step booking/payment workflow idempotent.

### 24.3. Global Tables

When Regions A and B lose connectivity:
- Regional writes and conflict semantics follow table mode/provider guarantees.
- Never assume global uniqueness without an explicit safeguard.
- After reconnection, verify conflict winners, delete propagation, and `sourceVersion`.
- Never equate a healthy regional endpoint with globally converged data.

## 25. Redis: Replication, Failover, and Cache Degradation

Redis serves multiple roles:
- Pure cache.
- Rate limiter.
- Session store.
- Queue/stream.
- Primary persistence for certain data.

Tests must distinguish the role.

### 25.1. Redis Cache Outage

If Redis is unreachable:
- Does the API fall back to the source?
- Does fallback overload the source?
- Are there cache misses/reconnect storms?
- Does negative caching cause false not-founds?
- How do TTL/invalidation behave after reconnect?
- What is the latency during warm-up?

If the cache holds derived data, bypassing cache to read the source can be safe provided **admission control and origin load protection** are in place.

### 25.2. Redis Primary–Replica Failover

Under asynchronous replication, writes acknowledged by the primary may not have reached a replica before failover, depending on durability/config. Test:
- Replication lag.
- Primary isolation.
- Leader/primary promotion.
- Lost acknowledged writes per documented guarantees.
- Client reconnection.
- Key versioning/idempotency.
- RDB/AOF persistence.

Never equate Redis `WAIT` with a consensus transaction guaranteeing zero data loss across every failover.

### 25.3. Redis Cluster

Partitioning across hash slots/nodes:
- Some keys become unavailable while others continue working.
- `MOVED`/`ASK` routing and driver discovery.
- Multi-key operations constrained by hash slots.
- Hot slots/cache stampedes.
- Retry storms during slot ownership changes.

### 25.4. Redis Streams

If Redis Streams serves as an event queue:
- Consumer reconnection.
- Pending entries.
- ACK vs. processing completion.
- Duplicate deliveries.
- Stream trimming.
- Recovery after partition.
- Consumer-side idempotency ledger.

## 26. Search Indexes, CDC, and Caches During Network Faults

A system may look like:

~~~~mermaid
flowchart LR
    API["Java API"] --> SOURCE[("NoSQL source")]
    SOURCE --> CDC["Change stream/outbox"]
    CDC --> BROKER["Broker"]
    BROKER --> CONSUMER["Projection worker"]
    CONSUMER --> SEARCH[("Search index")]
    API --> CACHE[("Cache")]
    API --> SEARCH
~~~~

Faults:
- Source→CDC broken.
- CDC→broker delayed.
- Broker→worker partitioned.
- Worker→search unavailable.
- API→cache timeouts.
- API→search slow.

### 26.1. Source Success vs. Projection Failure

If the source write ACKs while the search index is unavailable:
- The booking source can still be valid.
- The search view is stale.
- Never report "booking creation failed" if the source committed and the API contract does not require atomic search visibility.
- Maintain checkpoints, replay, and freshness SLOs.

### 26.2. Out-of-Order Events

Event v9 may arrive before v8 during retries:
- Projection apply must be version-aware.
- Deletes/tombstones win over stale upserts.
- Never checkpoint before durable apply.
- Deduplicate by `eventId`.

### 26.3. Backlog Catch-Up

After a partition:
- 100,000 queued events wait.
- Consumer reconnects.
- Burst traffic hits search.
- Source read amplification spikes.
- Indexing lag stretches.

Test recovery throughput, batch limits, retry backoff, resource quotas, and eventual convergence—not merely TCP reconnection.

### 26.4. Stale Cache Fill

While the source is unstable:
1. Cache miss.
2. API reads source v7.
3. User updates source to v8.
4. Delayed request writes v7 into cache after invalidation.
5. Cache serves stale v7.

Tests need version-aware cache fills or an equivalent invalidation policy per contract.

## 27. Faults with Transactions and Multi-Record Invariants

A booking system may update simultaneously:
- Booking state.
- Inventory reservation.
- Payment operation ledger.
- Outbox event.

Stores offer different transaction scopes.

### 27.1. Atomic Boundaries

If the source supports transactions:
- Fault between statements.
- Fault at commit.
- Lost commit ACK.
- Client retrying the transaction.
- Secondary index lag.
- Transaction duration/deadlines.

Tests must verify **all invariants**, not just the booking document.

### 27.2. Saga Workflows

When inventory/payment live in separate systems:
- Network partition between steps.
- Compensation failures.
- Duplicate callbacks.
- Retries after partial success.
- Delayed events.
- Timeouts during reconciliation.

Outcomes may be `PENDING`/`RECONCILING`, not purely `COMMITTED`/`ROLLED_BACK`.

### 27.3. Escrow/Token/Slot Ownership

For finite capacity like a single remaining slot:
- A partition may forbid accepting bookings without the required quota/token.
- Allowing local writes on both sides without reservation ownership risks overbooking.
- Test conflict policies before enabling availability.

## 28. Phased Experiment Model

### Phase 1 — Prepare

- Lock down isolated environment.
- Snapshot/backup test data.
- Pin engine/driver/proxy versions.
- Create synthetic fixtures/operation IDs.
- Verify topology and routes.
- Start metrics/logging.
- Define kill switch.

### Phase 2 — Baseline

- Run load at steady level.
- Record throughput/p99/errors/replica lag.
- Verify initial data state.
- Confirm load generator has headroom.

### Phase 3 — Inject Fault

- Affect only target link/node pair.
- Log fault start event using monotonic timer and UTC.
- Measure actual loss/delay/reachability.
- Maintain offered workload.
- Capture per-attempt outcomes.

### Phase 4 — Fault Window

- Observe availability.
- Prevent retry queues from growing unboundedly.
- Capture leader/election/quorum state.
- Track `UNKNOWN` operations.
- Flag safety violations immediately.

### Phase 5 — Heal

- Remove fault rules.
- Verify network restoration.
- Keep load controlled.
- Observe reconnect/catch-up.
- Throttle backlogs if needed.

### Phase 6 — Reconcile

- Reconcile authoritative state.
- `operationId`/booking counts.
- Inventory/payment invariants.
- `sourceVersion`/tombstones.
- Cache/search convergence.
- Confirm no old-leader writes.

### Phase 7 — Report

- Actual fault duration.
- Blast radius.
- Safety pass/fail.
- Availability/latency by operation.
- Recovery time.
- Remaining unknowns.
- Regression tests/runbook updates.

## 29. Scenario Template with Pass/Fail Criteria

~~~~yaml
caseId: PARTITION-BOOKING-01
given:
  clusterNodes: 3
  workload:
    bookingWritesPerSecond: 20
    readsPerSecond: 100
  target:
    invariant: oneConfirmedBookingPerSlot
    retryPolicy: boundedWithJitter
    operationId: stableAcrossRetries
when:
  fault: isolateLeaderFromMajority
  durationSeconds: 30
then:
  safety:
    duplicateLogicalBookings: 0
    negativeInventory: 0
    crossTenantLeaks: 0
  outcomes:
    everyUnknownOperationReconciled: true
    confirmedWritesMatchDurableSource: true
  recovery:
    oldLeaderCannotWriteAfterDemotion: true
    allAuthoritativeReplicasConverge: true
  performance:
    measureAvailabilityByOperation: true
    measureRecoveryToSlo: true
~~~~

This is an illustrative test specification. Evaluating "all authoritative replicas converge" requires realistic time/boundary policies rather than asserting instantaneously after heal.

### 29.1. Safety Pass Can Accompany an SLO Failure

A scenario might produce zero duplicate bookings yet lose write availability for 90 seconds. Report:
- `SAFETY=PASS`.
- `AVAILABILITY=FAIL`.
- `RECOVERY=PASS/FAIL`.
- `INTEGRITY=PASS`.

Avoid a single pass flag that hides tradeoffs.

### 29.2. When UNKNOWN Outcomes Remain Unreconciled

Never mark a test `PASS` if a write timed out and it is unknown whether it committed. Report `UNRESOLVED/INCONCLUSIVE` per contract, preserve the operation ledger, and investigate.

## 30. Specific Metrics During Fault Injection

| Group | Metrics |
|---|---|
| Request | Offered/sent/completed/error/timeout rates |
| Latency | p50/p95/p99, queue wait, driver attempt latency |
| Retry | Attempts/logical op, retry budget consumption |
| Connections | Established/opening/reset, pool acquire timeouts |
| Network | RTT, retransmits, packet drops, bytes |
| Database | Leader/role, quorum, replica lag, commit latency |
| Storage | WAL/compaction/IO wait, checkpoint lag |
| CDC | Source position, consumer position, event age |
| Cache | Hit ratio, stale fill, stampede, eviction |
| Data | Duplicate keys, conflicting versions, missing records |
| Security | Tenant mismatch, unauthorized fallback |
| Recovery | Election time, reconnect time, catch-up time, SLO restore time |
| Cost | CPU, memory, thread/virtual-thread count, queue lengths |

### 30.1. Never Use Client-Side Errors as Sole Proof

Client timeout counts do not tell you how many writes committed. You need server-side operations/ledgers and a reconciler.

### 30.2. Telemetry Must Not Overload the System

During network faults, logging raw payloads on every retry can:
- Spike I/O.
- Leak PII/secrets.
- Worsen the incident.
- Create high-cardinality metrics.

Emit structured logs by reason/operation/tenant tier with sampling and redaction.

### 30.3. Building a Consistent Timeline

Use:
- UTC timestamps to correlate events across nodes.
- Monotonic elapsed time within each process.
- NTP/clock-skew monitoring.
- Fault start/end markers.
- Leader election epochs.
- Source log positions.

Never establish total ordering solely from wall-clock timestamps across hosts with clock drift.

## 31. Java Example: Measuring Logical Outcomes, Not Just HTTP Codes

A record per logical operation:

~~~~java
import java.time.Instant;

public record OperationTrace(
        String operationId,
        String tenantId,
        Instant startedAtUtc,
        int physicalAttempts,
        String clientOutcome,
        String reconciledOutcome,
        Long committedVersion,
        long elapsedMillis
) {}
~~~~

Classification:
- `CLIENT_CONFIRMED`.
- `CLIENT_REJECTED`.
- `CLIENT_UNKNOWN`.
- `RECONCILED_COMMITTED`.
- `RECONCILED_NOT_FOUND_WITH_PROOF`.
- `RECONCIATION_PENDING`.

### 31.1. Do Not Treat `NOT_FOUND` as Rollback Too Early

If read-after-write hits an eventual replica or index, a read miss does not prove the operation never committed. Reconcile against the authoritative source using an appropriate consistency policy.

### 31.2. Counting Side Effects

Record in the test ledger:
- `operationId`.
- `BookingId`.
- Inventory holds.
- Payment charges.
- Outbox event IDs.
- Notifications sent.

Assert one logical effect per operation, even when the driver executes multiple physical attempts.

## 32. Connection Pools Under a Slow Network

A bounded pool exhibits these failure modes:
- Existing connections become half-open.
- All connections are busy.
- New connects time out.
- Borrow/acquisition queues grow.
- Threads block waiting.
- Driver server selection slows down.
- Errors return past the API deadline.
- Reconnect storm occurs after fault removal.

### 32.1. Test Suite

1. Inject downstream delay.
2. Maintain fixed offered RPS.
3. Measure active/idle/waiting connections.
4. Verify bounded queue.
5. Verify timeouts and resource budgets.
6. Remove fault.
7. Watch pool return to steady state.
8. Confirm zero connection leaks.

### 32.2. Virtual Threads Do Not Remove Resource Limits

Java virtual threads handle blocking models more efficiently for some workloads, yet:
- Connection pools remain finite.
- Databases still have capacity limits.
- Retry storms still cause overload.
- External calls still need deadlines/admission control.

Never raise concurrency unboundedly just because you use virtual threads.

## 33. Circuit Breakers, Bulkheads, and Load Shedding

### 33.1. Circuit Breaker

When a dependency fails:
- Open the circuit after an appropriate threshold.
- Fail fast instead of waiting through long timeouts.
- Allow controlled probes in half-open state.
- Do not break business outcome reconciliation.

### 33.2. Bulkheads

Cap concurrency separately for:
- Per-tenant requests.
- Reads vs. writes.
- Search vs. source database.
- Retry pool vs. primary requests.

One heavy tenant or endpoint must not consume every connection in the system.

### 33.3. Load Shedding

Under overload:
- Reject noncritical reads/exports.
- Cap batch sizes.
- Prioritize authoritative transactions.
- Return `429`/`503`/`Retry-After` per policy.
- Do not accept requests and hold them indefinitely.

### 33.4. Fail-Open vs. Fail-Closed

Depends on the feature:
- Recommendations/search can degrade.
- Caches can be bypassed if the source handles the load.
- Payment/inventory must never fail-open in a way that breaks invariants.
- Unavailable authorization services generally must avoid granting access speculatively.

## 34. Search/Index Outages and Sensible UX

An API might:
- Create a booking successfully in the source.
- Find the search index unreachable.
- Fail to show the booking in UI search.

If UX promises "a newly created booking appears immediately," use:
- Lookup by authoritative `bookingId`.
- Session-aware fallback.
- Notice that search is lagging.
- Polling indexed version up to a deadline.

Never turn a search retry into a booking creation retry.

### 34.1. Negative Cache Hazard

If search/index times out and the app caches `NOT_FOUND`:
- Bookings can stay hidden for minutes.
- Reconciliation becomes harder.

Timeouts/unavailability must stay distinct from authoritative absence.

### 34.2. Recovery Queue Drain

After search reconnects:
- Pace replay rate within a budget.
- Protect source read load.
- Do not index stale events after tombstones.
- Track `sourceVersion` and `indexVersion`.
- Reconcile missing/phantom documents.

## 35. Fault Tests Across Multiple Timeout Layers

Suppose a request has:
- Client HTTP deadline 1.5 s.
- Gateway timeout 1.2 s.
- App DB timeout 2 s.
- Driver retry budget 3 attempts.

This configuration can cause:
- Client/gateway giving up before the DB finishes.
- DB continuing the work.
- App retrying after the user timed out.
- Duplicate side effects if new IDs are used.
- Wasted DB capacity.

Tests should measure:
- Time request entered gateway.
- Time entered app.
- Pool wait.
- Attempt start/finish.
- DB commit position.
- Response send/drop.
- Client disconnect.
- Final reconciliation.

### 35.1. Bounded Work After Cancellation

The application may want to abort expensive reads when a client disconnects, while committed writes must be reconciled properly. Cancellation is a resource-saving mechanism, not a guaranteed transaction rollback.

### 35.2. Deadlines and Tail Latency

If p99 source read latency during a network fault is 3 s, a 1.2 s API deadline means many requests will time out. Do not "fix" it by raising all timeouts to 30 s without checking capacity/UX; that can swell backlogs and slow recovery.

## 36. Testing Failover with Write Authority

Scenario:
1. Leader A.
2. Client creates booking `OP-1` on A.
3. Network partition isolates A from quorum.
4. B/C elect leader B.
5. Client keeps sending `OP-1`.
6. Network heals, A rejoins.
7. Reconcile canonical result.

Oracle:
- One canonical operation outcome.
- Never two authoritative writers in the same epoch.
- No stale leader overwrites.
- A catches up via supported protocol.
- Client redirects/retries create no duplicates.
- Accepted/durable writes satisfy documented guarantees.

### 36.1. Failover Failures Happen Outside the Database Too

- Driver holds a cached leader address.
- DNS cache has not updated.
- Connection pool retains old sockets.
- Load balancer still routes to A.
- API fallback queries a stale secondary.
- CDC connector holds an invalidated resume token.

Test end-to-end instead of checking only cluster status.

### 36.2. RPO, RTO

During DR/failover:
- RPO: were any writes lost relative to the ACK contract?
- RTO: how long until the endpoint serves and data is sufficiently accurate?
- Replica catch-up and projection lag?
- Client write retry/reconcile behavior?
- Failback when the original region returns?

If the system design allows non-zero RPO, tests must measure and report it honestly rather than promising zero loss.

## 37. Testing Traffic Distribution and Fault Blast Radius

It is insufficient if all requests target:
- One tenant.
- One `bookingId`.
- One partition.
- One zone.
- One driver session.

Generate:
- Small tenants alongside one very large tenant.
- Hot bookings/partitions.
- Clients across multiple availability zones.
- Diverse read/write traffic mixes.
- Requests before and after the fault.
- Multiple logical operation IDs.
- Some clients using read-your-writes sessions.

### 37.1. By Fault Domain

In an AZ outage:
- Which tenants colocated in that AZ are impacted?
- Do requests in remaining AZs continue running?
- Does load balancing shift into a hotspot?
- Does replication lose capacity?

### 37.2. Tenant Fairness

Under network faults:
- A large tenant can generate heavy retry traffic.
- Small tenants still need access per SLO.
- Bulkheads/quotas must be measured.

Do not inspect only aggregate QPS while ignoring per-tenant error/latency distributions.

## 38. Important Negative Tests

| Input/Situation | Expectation |
|---|---|
| Conditional update with stale `expectedVersion` | Conflict, no blind retry |
| Duplicate `operationId`/identical payload | One logical effect |
| Duplicate `operationId`/different payload | Conflict, never mix results |
| Timeout after commit | `UNKNOWN` then reconcile |
| Read from stale GSI | Do not conclude source is absent |
| Retry with different `tenantId` | Cannot access previous tenant's operation |
| Lost `DELETE` event | Reconciliation/repair, no permanent phantom record |
| Late upsert after tombstone | No resurrection |
| Old leader returns | Fenced, cannot accept stale writes |
| One-way block | Bounded timeout, no hang |
| Fault injector cleanup fails | Test aborts/quarantines, does not leave environment broken |
| Retry budget exhausted | Fail fast/pending per contract |
| Queue full | Admission reject, no OOM |
| Search unavailable | Degrade clearly; do not retry booking creation |
| Cache unavailable | Bypass or error per policy, no stampede |
| Missing PITR/log segments after outage | Never claim complete replay |
| Wrong replica/read level | Must not violate promised RYW |
| Invalid driver config | Fail startup/health clearly, never silently unsafe |
| Error contains raw DB details | Redact |
| Untrusted reconnect endpoint | Never silently downgrade TLS/authorization |

## 39. Security During Fault Injection

Some security defects surface only under fault conditions:
- Fallback reads data without a tenant filter.
- Cache key omits tenant.
- Retries switch principal/session.
- Gateway drops authorization headers upon reconnect.
- Circuit breaker fails open.
- Stale role/permission cache after revocation.
- Error paths log raw payloads containing PII.
- Search fallback exposes restricted fields.
- Backup/repair workers hold overly broad DB credentials.

### 39.1. Testing Revocation During a Partition

A user's permissions are revoked at 12:00. A node on the partitioned side holds a stale permission cache:
- May the API return fresh data?
- What is the staleness bound for authorization?
- Should it fail closed or revalidate against the source?
- After reconnection, do policy versions catch up?

If access control requires strong revocation, an eventually consistent permissions cache is a risk you must measure.

### 39.2. Never Let Test Tools Open Dangerous Routes

Proxy/network admin credentials must stay strictly inside the test boundary. Enforce cleanup and expiration so debug ingress is never accidentally exposed publicly to the database.

## 40. Preparing Data Before Faults

Suggested fixture:

~~~~text
Tenant T-A:
  Booking B-001 PENDING v4, inventory slot S1=1
  Booking B-002 CONFIRMED v7
  Booking B-003 deleted v9
  Payment operation PAY-5 committed
  Search projection B-002 v6 (intentionally stale)
Tenant T-B:
  Booking B-001 CANCELLED v2
Operations:
  OP-NEW-1 create booking for S1
  OP-CANCEL-1 cancel B-002 with expectedVersion=7
CDC:
  UPSERT B-003 v8
  DELETE B-003 v9
Network:
  Three DB nodes A/B/C in two fault domains
~~~~

Tests:
- Cross-tenant IDs do not collide on reconnect.
- Booking slot does not double-book when ACK is lost.
- Cancel conflict is handled properly.
- Stale search does not roll back source.
- Late upsert does not resurrect deleted `B-003`.

### 40.1. Reset Data Before Every Scenario

Never feed the leftover state of Scenario A as random input into Scenario B. Use versioned snapshots/fixtures, per-run namespaces, and cleanup so experiments stay repeatable.

### 40.2. Seeds and Trace IDs

Record:
- Fixture seed.
- Operation IDs.
- Client IDs.
- Proxy toxic config.
- Fault start/end.
- Cluster topology.
- Driver version.
- Engine version.
- Expected oracle.

### 40.3. Never Use Production PII

Use synthetic tenants and booking IDs; data shape, size, and skew can be modeled without copying real emails, phone numbers, or payment tokens.

## 41. CI and Chaos Testing Plan

### 41.1. Unit Tests

Fast, deterministic:
- Retry classification.
- Deadline calculations.
- Idempotency.
- Unknown outcome state machine.
- Version-aware event application.
- Circuit breaker decisions.
- Authorization under fallback.

### 41.2. Integration Tests

Testcontainers/proxy:
- Connection reset.
- Response delay.
- Lost ACK simulation.
- Driver reconnect.
- Conditional writes.
- Cache outage.
- CDC consumer reconnect.

### 41.3. Distributed Tests

Multi-node test deployment:
- Leader isolation.
- Quorum loss.
- Replica lag.
- Asymmetric partition.
- Failover.
- Repair/catch-up.
- Cross-region routing where feasible.

### 41.4. Load Tests

With controlled arrival:
- Baseline throughput.
- Fault-under-load.
- Hot-tenant skew.
- Retry amplification.
- Pool saturation.
- Recovery backlog.

### 41.5. DR/Production Chaos

Only with:
- Approval.
- Scoped blast radius.
- Observability.
- Rollback.
- Operational ownership.
- Stop conditions.
- Data safety controls.

Never run random fault tools in production just because CI tests are green.

## 42. Suggested Experiment Matrix

| ID | Fault | Workload | Primary Invariant | Metrics to Measure |
|---|---|---|---|---|
| NET-01 | Connect refused | Point reads | No cross-tenant leak | Error latency, retries |
| NET-02 | Connection reset mid-read | Range pages | No corrupt page state | Retries, cursor outcome |
| NET-03 | Drop ACK after commit | Booking create | Exactly one logical booking | Unknown reconciliations |
| NET-04 | 1% packet loss | Mixed | No corrupted writes | RTT, retransmits, p99 |
| NET-05 | 10% burst loss | Writes | Idempotency preserved | Retry amplification |
| NET-06 | +500 ms request delay | Point reads | Bounded deadline | Pool wait, p99 |
| NET-07 | +800 ms response delay | Writes | Lost ACK handled | Unknown outcomes |
| NET-08 | Asymmetric client path | Writes/reads | No hangs | Deadline expirations |
| NET-09 | Isolate primary from quorum | Conditional writes | No split-brain | Election, write loss |
| NET-10 | Isolate one follower | Reads | Consistency level honored | Lag, availability |
| NET-11 | Split region A/B | Multi-region writes | Conflict policy | RPO, reconciliation |
| NET-12 | Broker partition | CDC projection | Event ordering | Lag, queue depth |
| NET-13 | Search link outage | Search API | Source untouched | Degrade behavior |
| NET-14 | Cache link outage | Source reads | No stampede | Cache miss, source load |
| NET-15 | TCP half-open | Mixed | No unbounded queue | Pool saturation |
| NET-16 | Recover after 60 s outage | Mixed | Data convergence | Time-to-SLO |
| NET-17 | Reverse traffic block | Reads | Bounded errors | Client/server traces |
| NET-18 | DNS/LB stale route | Post-failover | Old leader fenced | Connection lifetime |
| NET-19 | Concurrent writers during partition | Booking slot | No double-book | Conflicts, ledger |
| NET-20 | Retry with wrong principal | Read/write | No unauthorized outcome | Authorization rejects |
| NET-21 | Stale upsert after delete | CDC | No resurrection | Tombstone versions |
| NET-22 | 10× load after heal | Recovery | Bounded backlog | Recovery throughput |
| NET-23 | Lost commit result in transaction | Multi-record write | Invariants intact | Transaction reconciliation |
| NET-24 | Backup/object-store control-plane outage | Recovery | Honest RTO/RPO report | Restore dependencies |

Fault levels, durations, and request counts must fit your lab. Record the actual engine and API expected behavior per case rather than applying one generic outcome.

## 43. Experiment Execution Runbook

### Step 1 — State the Hypothesis

Example: "If the write ACK is lost after commit, retrying with the same `operationId` does not create a second booking."

### Step 2 — Select the Environment

- Isolated test cluster.
- Synthetic data.
- Pinned versions.
- Application traffic routed through the fault injector.
- Metrics and reset path ready.

### Step 3 — Set Up Workload and Oracle

- Baseline RPS/latency.
- Operation IDs.
- Expected authoritative source state.
- Side-effect ledger.
- Tenant isolation cases.
- Freshness requirements.

### Step 4 — Lock In the Network Fault

- Source/destination edge.
- Direction.
- Delay/loss/partition.
- Start/end markers.
- Duration.
- Cleanup/abort plan.

### Step 5 — Run Baseline

Verify source and projections hold valid data, offered load matches target, and no pre-existing errors appear.

### Step 6 — Inject

Activate the planned fault. Measure actual reachability/latency/loss instead of blindly trusting config.

### Step 7 — Observe

- p99/errors/throttles.
- Driver retries/pool.
- Quorum/leader.
- `UNKNOWN` writes.
- CDC lag.
- Resource usage.
- Tenant fairness.

### Step 8 — Heal

Remove rules and verify links; keep load controlled to observe catch-up.

### Step 9 — Reconcile

- Booking/payment/inventory.
- Versions/tombstones.
- Cache/search.
- Old leader fencing.
- Unknown operations.
- No unauthorized data leakage.

### Step 10 — Report

- Actual fault observed.
- Safety pass/fail.
- Availability/latency by operation.
- Recovery-to-SLO time.
- RPO/RTO.
- Root cause.
- Runbook/capacity/retry improvements.

## 44. Runbook When an Experiment Causes Unexpected Failures

1. **Stop injecting and scope the blast radius.** Do not keep increasing loss/latency.
2. **Verify the test environment** carries no production traffic.
3. **Remove fault rules/proxy toxics** per cleanup plan.
4. **Do not blindly retry writes** with `UNKNOWN` outcomes.
5. **Snapshot cluster/driver/CDC state**, redacted.
6. **Protect the authoritative source** and halt workers at risk of writing bad data.
7. **Reconcile the logical operation ledger**, checking for duplicates/conflicts.
8. **Check split-brain/fencing** if an election occurred.
9. **Throttle catch-up/backfill rates** if the source is overloaded.
10. **Quarantine corrupted records/projections** before resuming service.
11. **Mark the test FAIL/INCONCLUSIVE** instead of green when data state is unclear.
12. **Update runbooks and test oracles** after investigation.

## 45. Common Pitfalls

1. **"Timeout definitely means rollback."** No; the ACK may have been lost after commit.
2. **"Connection reset means DB never received the request."** Not certain.
3. **"1% packet loss only adds 1% latency."** TCP retransmissions and tail latency can grow nonlinearly.
4. **"500 ms delay is the same as a network partition."** Nodes can still communicate.
5. **"Shutting down one node simulates every partition."** Misses asymmetric and cross-zone cases.
6. **"Driver auto-reconnect means the app is correct."** Business idempotency can still be broken.
7. **"Retrying every exception is resilience."** Can trigger a retry storm.
8. **"Jitter isn't needed because there's a timeout."** Retries can synchronize.
9. **"No overall deadline needed if each attempt has a timeout."** Retry chains can stretch too long.
10. **"Client canceled means server write rolled back."** Uncertain.
11. **"HTTP 200 means every replica/index has the data."** Depends on contract.
12. **"One healthy node means the cluster is available for writes."** Depends on quorum.
13. **"Minority must keep accepting writes for availability."** Can break safety.
14. **"R+W>N automatically guarantees linearizability for every NoSQL store."** Depends on engine/model.
15. **"Old leader vanishes automatically from all clients."** Requires route refresh and fencing.
16. **"DNS switch moves all sockets immediately."** Existing connections may persist.
17. **"Removing the fault means recovery is complete."** Backlogs and lag may remain.
18. **"A retry generating a new operationId is still idempotent."** No.
19. **"Database dedup replaces payment idempotency."** No.
20. **"Driver retryable writes solve all duplicate business actions."** No.
21. **"Stale GSI read proves the write failed."** No.
22. **"Cache miss from timeout equals NOT_FOUND."** No.
23. **"Search outage should trigger booking create retries."** Risk of duplicates.
24. **"Event v8 arriving after v9 can be applied in arrival order."** Can roll back state.
25. **"DELETE tombstone isn't needed once the record disappears."** Late upserts can resurrect it.
26. **"During a partition, measuring QPS is enough."** Misses consistency and safety.
27. **"Overall p99 is enough to conclude."** Must break down by operation and tenant.
28. **"Closed-loop benchmark shows latency at fixed offered RPS."** Suffers coordinated omission.
29. **"Completed throughput always equals offered load."** Queueing, drops, and generator lag occur.
30. **"Proxy fault always affects node↔node traffic."** Often affects only client↔backend.
31. **"Toxiproxy delay equals IP packet loss."** No.
32. **"`tc` on a shared host is harmless."** Can sever real connectivity.
33. **"One-way block equals two-way block."** No.
34. **"Open TCP connection means server is reachable."** Half-open connections can hang.
35. **"Grow pool size unboundedly to stop timeouts."** Causes overload.
36. **"Virtual threads solve DB bottlenecks."** No.
37. **"Fail-open circuit breakers fit every feature."** Wrong for inventory/auth.
38. **"Measuring errors without logging operationId suffices for reconciliation."** No.
39. **"Client-side metrics alone prove commits."** Need source ledger.
40. **"An in-memory fake proves distributed consistency."** No.
41. **"Uniform seed covers hot tenants."** No.
42. **"No need to test TTL/deletes during partitions."** Resurrection bugs happen.
43. **"Cassandra consistency level behaves the same across any DC layout."** Depends on topology.
44. **"Redis WAIT prevents write loss in every failover."** Not universal.
45. **"DynamoDB GSIs have strong reads like base tables."** No.
46. **"Global Tables protect every business uniqueness rule automatically."** No.
47. **"Search index is authoritative when the source times out."** Usually false.
48. **"Logging every raw payload helps debugging."** Carries privacy and overload risks.
49. **"Test passes when zero exceptions occur."** Data may still be wrong.
50. **"Fault experiments need no cleanup/abort rules."** High risk.
51. **"All 503s during a partition are regressions."** May be expected per contract.
52. **"All stale reads are fine because it's eventual."** Freshness bounds still apply.
53. **"One health endpoint suffices to detect split-brain."** Needs authority/quorum evidence.
54. **"No need to check data drift after healing."** Reconciliation is needed.
55. **"No need to enforce auth during fallback/retry."** Tenant leakage risk.
56. **"Production runbooks can copy lab `tc` commands verbatim."** No.
57. **"Green tests mean RPO/RTO hold at real data scale."** Requires DR/capacity drills.
58. **"Lost ACK on transaction commit always means rollback."** Can be `UNKNOWN`.
59. **"Quorum reads always see latest across any region."** Protocol-dependent.
60. **"Ignore unknown outcomes to reduce false alarms."** Cannot be treated as valid data.

## 46. Exercise: Building Fault Tests for a Booking System

An illustrative system:
- Java 21 Booking API.
- Three-node MongoDB replica set as authoritative booking store.
- Redis cache.
- OpenSearch read projection fed from CDC.
- Payment provider using idempotency keys.
- One very large tenant generating 60% of traffic.
- API `create booking` deadline of 1.2 seconds.
- Booking search freshness SLO of 5 seconds.
- A booking slot allows only one `CONFIRMED` reservation.
- Target RPO defined by the source contract, not applied to the search cache.
- Backup/restore workflow defined separately.

### A. Disconnects

1. Test connection refused before request.
2. Test socket reset after request write.
3. Test ACK dropped after server commit.
4. Distinguish `CONFIRMED`, `REJECTED`, and `UNKNOWN` outcomes.
5. Build an operation ledger so retries do not duplicate.

### B. Packet Loss

1. Choose 0%, 1%, 5% loss, plus burst loss.
2. Test TCP retransmits/RTT.
3. Measure p99, retry amplification, and connection pool behavior.
4. Why should proxy timeouts not be equated with real IP packet loss?
5. How do you ensure fault rules clean up cleanly if the test process crashes?

### C. High Latency

1. Inject +300 ms upstream, +800 ms downstream.
2. Design HTTP/DB/pool deadlines.
3. Predict queue growth under fixed offered load.
4. When is failing fast better than retrying?
5. Check backpressure and tenant fairness.

### D. Partitions

1. Split `A | B,C`.
2. Verify leader is on A before the fault.
3. Predict behavior per configured write concern/quorum.
4. Check election/fencing.
5. What does the system return for writes on the minority side?
6. After heal, how do you verify replica catch-up?

### E. Idempotency

1. Create booking `OP-NEW-1`.
2. Server commits while client times out.
3. Client retries with the same `operationId`.
4. What risk arises if the client retries with a new ID?
5. How should two different payloads sharing the same `operationId` be handled?
6. Does a payment provider retry require its own idempotency key?

### F. Source and Projection

1. MongoDB source v8, OpenSearch v7.
2. CDC is partitioned for 10 seconds.
3. Booking source still ACKs writes.
4. Does search missing the booking count as a booking failure?
5. How must catch-up guard versions and tombstones?
6. Should search timeouts trigger negative caching of `NOT_FOUND`?

### G. Redis

1. Cache unreachable for 30 seconds.
2. Should reads bypass to MongoDB?
3. How do you prevent a stampede?
4. Under what replication semantics can primary failover lose ACKed writes?
5. Test TTL and stale fills after reconnection.

### H. Cassandra/DynamoDB Comparison

1. How does `LOCAL_QUORUM` differ from `ONE` when a replica is unreachable?
2. Why must you know which nodes own the partition?
3. How does fault injection for managed DynamoDB differ from self-hosted Cassandra?
4. How does GSI eventual consistency affect the test oracle?
5. What must be tested for Global Tables conflicts and regional failover?

### I. Benchmarks

1. 200 logical operations/s, with a portion timing out and retrying.
2. Measure offered/sent/completed rates.
3. Calculate retry amplification.
4. Why does closed-loop testing lower workload when the system slows down?
5. Break out p99 per operation.
6. How do you confirm the generator itself is not the bottleneck?

### J. Invariants

Design assertions for:
- No double-booking.
- No duplicate payments.
- No `sourceVersion` regression.
- No delete resurrection.
- No cross-tenant leaks.
- No stale-leader writes.
- Unknown commits reconciled.

For each invariant, identify the **authoritative data source** and query/ledger to inspect.

### K. Fault Matrix

Design at least 15 scenarios from NET-01..NET-24 specifying:
- Link and direction.
- Injection tool.
- Fault start/end.
- Workload.
- Expected availability.
- Safety assertions.
- Recovery steps.
- Cleanup.
- Metrics.

### L. Incident Runbook

At minute 0, API timeouts spike after an AZ loses connectivity; 300 booking creates return `UNKNOWN`.

1. Prevent a retry storm.
2. Snapshot topology/quorum/election epoch.
3. Prevent minting new bookings for the same `operationId`.
4. Reconcile the source/operation ledger.
5. Assess data loss against the ACK contract.
6. Monitor CDC/search/cache catch-up.
7. Verify old leader fencing.
8. Report RPO/RTO and customer-impact counts.

### Solution Approach

A complete solution:
- Separates **connect failures, in-flight resets, lost ACKs, loss, delay, and partitions** into distinct tests.
- Uses **stable `operationId`s, idempotent conditional writes, and source reconciliation**.
- Enforces **overall deadlines, bounded retries with jitter, bulkheads, and rate limits**.
- During partitions, evaluates **per-quorum/consistency/operation** behavior instead of demanding success from the whole cluster.
- Measures **safety** independently of **availability**.
- Uses a **fault proxy or `tc/netem` in an isolated environment** and verifies the fault actually affects target traffic.
- Maintains controlled offered load, tracking retries, p99, and pool saturation.
- After healing, verifies **election/fencing, replica catch-up, CDC/index lag, and per-`operationId` data**.
- Never treats **timeouts, stale indexes, or lost ACKs** as definite database rollbacks.
- Reports experiments as **PASS/FAIL/INCONCLUSIVE** based on evidence, never just command exit codes.

## 47. Pre-Run Checklist for Fault-Under-Load Tests

1. **Have the operations and consistency contracts under test been defined?**
2. **Are source-of-truth, replicas, and derived stores mapped?**
3. **Are topology, network edges, routes, and fault domains known?**
4. **Is there an approved, isolated test boundary?**
5. **Is there a backup/restore or test data reset path?**
6. **Are synthetic tenants/operations used, with zero real PII?**
7. **Are stable `operationId`s and an outcome ledger in place?**
8. **Is there a safety oracle for duplicate bookings/payments?**
9. **Are `sourceVersion`/tombstone assertions included?**
10. **Are tenant authorization/fallback checks included?**
11. **Is a baseline for load, latency, and error rates recorded?**
12. **Are offered vs. sent vs. completed metrics captured?**
13. **Are driver/server pool metrics captured?**
14. **Is fault direction (upstream/downstream) explicitly defined?**
15. **Are actual loss/delay/reachability measured rather than just trusting config?**
16. **Are connect failures and established-socket resets tested?**
17. **Is lost response ACK after commit tested?**
18. **Are both random and burst packet loss tested?**
19. **Are high RTT and jitter tested?**
20. **Are asymmetric partitions and minority/majority splits tested?**
21. **Are quorum/leader/fencing assertions present?**
22. **Is there an explicit overall deadline and retry budget?**
23. **Do retries apply only to valid errors, with jitter/backoff?**
24. **Are conditional conflicts prevented from auto-retrying as transient errors?**
25. **Are per-tenant bulkheads and admission controls active?**
26. **Is source load monitored during cache failover?**
27. **Are CDC/index lag metrics captured?**
28. **Is bounded polling aligned with freshness SLOs?**
29. **Is stale delete/upsert ordering tested?**
30. **Are physical attempts traced per logical operation?**
31. **Are connection pool recovery and resource leaks tested?**
32. **Are alerts configured if an old leader still accepts writes?**
33. **Are stop conditions defined when data safety fails?**
34. **Is cleanup guaranteed if the injector crashes?**
35. **Is a recovery window observed after removing the fault?**
36. **Is authoritative data verified post-fault?**
37. **Are `UNKNOWN` outcomes reconciled?**
38. **Is search/cache convergence verified?**
39. **Are time-to-SLO and RPO/RTO measured when relevant to the scenario?**
40. **Are safety, availability, and recovery reported separately?**
41. **Are engine/driver/proxy versions and seeds saved?**
42. **Are runbooks and fault/rollback owners assigned?**
43. **Are fake/in-memory unit tests never treated as proof of cluster quorum?**
44. **Are zero-error runs never treated as proof of business correctness?**
45. **Is there a retest plan when changing driver, leader protocol, or quorum settings?**

**Conclusion:** Testing **disconnects, packet loss, high latency, and network partitions** must simulate realistic failure paths, maintain controlled load, and verify behavior **before, during, and after fault removal**. A timed-out request may have committed; retries must keep the **logical `operationId`**, classify `UNKNOWN`, and reconcile against the authoritative source. Quorum and elections govern per-operation availability; never apply a mechanical CAP label across engines. Latency and packet loss inflate in-flight operations, saturate pools, and spark retry storms, requiring **overall deadlines, backoff jitter, admission control, and tenant bulkheads**. Most importantly, never stop when "the cluster turns green again": verify **zero double-bookings, zero duplicate payments, intact tenant isolation, monotonic versions, and unresurrected tombstones**, alongside replica/CDC/search/cache convergence and recovery-to-SLO. An experiment succeeds when **faults are controlled, data has a clear oracle, and outcomes are reported transparently across safety, availability, consistency, and recovery time**.
