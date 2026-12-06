# Testing on a Single Node and Assuming Full Distributed Behavior

A passing test against a single database process only proves behavior in that configuration. It does not prove a Java application behaves correctly when data is replicated, partitioned, primary write roles move, or connections drop mid-operation.

In NoSQL data access, this gap appears across all four models: document with MongoDB, key-value with Redis, wide-column with Cassandra, and graph with Neo4j. Drivers can discover topology, select nodes, route requests, and retry certain operations, yet the application must still define success criteria, handle unknown outcomes, and enforce acceptable consistency bounds.

After this lesson, you should be able to distinguish what a single-node test proves from what it misses, select suitable topologies and fault scenarios, and write pass criteria grounded in business state and explicit consistency guarantees.

## 1. The Mistake Usually Begins With an Overly Broad Conclusion

A team builds a loyalty-points feature. Running locally, the Java app connects directly to one node, increments points, reads them back, and always observes the expected value. The team concludes the driver already handles storage-layer reliability.

In distributed execution, a different sequence can occur:

1. The write node applies the point increment.
2. The response to the app is lost or times out.
3. The app treats the operation as failed and retries.
4. Loyalty points are credited twice.

Another scenario: the app receives a write acknowledgment, yet data has not yet replicated to the node that takes over. After failover, a subsequent read may miss the write. Whether this happens depends on the DBMS, acknowledgment config, storage durability, and failure mode—never something a single-node CRUD pass can settle.

The mistake is not using a single-node test environment. The mistake is extrapolating evidence from that environment to mechanisms that were never exercised.

## 2. What Does a Single Node Test vs. Miss?

| Area | What a Single Node Typically Verifies | What Requires Real Topology or Fault Injection |
|---|---|---|
| Data representation | Java mapping, BSON/JSON, data types, tables, or graphs | Effects of data placement and replication on observed reads |
| Queries | Syntax, filters, parameters, sample outputs | Shard routing, coordinators, read/write node roles |
| Indexes | Index existence, constraint enforcement, local query plans | Data skew, hot spots, cross-partition queries |
| Transactions | Transaction logic in a supported configuration | Leader/primary handoff, retries, ambiguous commit outcomes |
| Connectivity | Credentials, initial connection | Topology rediscovery, advertised addresses, multi-pool behavior, unreachable nodes |
| Consistency | Read-after-write on a single path | Replica reads, quorums, causal sessions, replication lag |
| Performance | Baseline timing and obvious query bugs | Network cost, replication, load distribution, recovery, topology shifts |

Even a single process configured as a one-node replica set or cluster member does not equal a multi-node cluster. It may unlock APIs unavailable in standalone mode, yet it creates zero scenarios where one replica loses contact with another.

Conversely, three containers on one host remain valuable for testing elections and routing. They simply do not fully simulate power faults, availability zones, cross-region latency, or independent hardware contention. Document test-environment value honestly within those bounds.

## 3. Start From the Contract, Not the Node Count

Before spinning up clusters, specify a business flow's requirements in verifiable statements:

- A point-credit request carries a stable `operationId`; resending the same request never credits extra points.
- Once the app returns success, which defined faults must data survive: single-process crash, host loss, or full-zone loss?
- How stale may data appear to users, and on which screens?
- When required consistency cannot be met, does the system return an error, an in-progress status, or stale data?
- From what point is maximum recovery time measured, under what load and network conditions?

Avoid blanket criteria like “all acknowledged writes must survive every fault”. A successful write ack only means what the actual configuration provides. If business demands exceed it, adjust configuration, data model, ack policy, or technology choice.

For instance, a Redis setup using asynchronous replication cannot treat a primary ack as proof data safely reached every failover candidate. Tests should expose gaps between business expectations and actual mechanisms rather than relaxing assertions until every run passes.

### 3.1. Fault Models Must Specify What Broke

“Shut down the database” is too vague. A plan should distinguish at least:

| Fault Class | Example | Question to Answer |
|---|---|---|
| Process | Stop the node accepting writes | Does the driver locate a replacement and does the app recover properly? |
| App–DB network path | Drop responses back to client | How does the app handle ambiguous write outcomes? |
| Inter-node network path | Partition part of the cluster | Which side stays writable/readable and which guarantees hold? |
| Slowness rather than crash | Inject latency, throttle bandwidth | Do timeouts, pools, and queues grow uncontrollably? |
| Topology change | Add node, move shard, swap roles | Do clients update routing and reach newly advertised addresses? |
| Restart | Node leaves cluster and rejoins | How do sync, catch-up, and background load affect live traffic? |

Network faults can be asymmetric: the app can reach a node while that node cannot reach its peers, or requests arrive while replies vanish. Stopping containers alone misses these cases.

## 4. Choosing Topologies Matched to Each NoSQL System

### 4.1. MongoDB: Distinguish Standalone, Replica Set, and Sharded Cluster

A standalone MongoDB works well for document mapping and query tests. It does not demonstrate replica-set behavior and lacks full multi-document transaction capabilities present in transaction-capable deployments.

A single-member replica set lets you test transaction APIs in a supported mode, yet lacks multi-node elections and replication lag across peers. To test primary failover, use multiple voting/data-bearing members, distinguishing data-bearing nodes from arbiters if used.

Key scenarios:

- Primary changes between requests or mid-operation.
- Write concern or read concern cannot be satisfied under injected faults.
- Reads route to a lagging secondary.
- App receives errors or timeouts without knowing whether the write/commit finished.
- Every member address advertised by the cluster is reachable from the app's network.

If production uses sharding, a replica set alone proves nothing about router routing, shard-key skew, scatter-gather queries, or cross-shard transactions. Include sharding tests whenever sharding is in your real architecture or an evaluated risk.

### 4.2. Redis: Standalone, Sentinel, and Cluster Solve Different Problems

Standalone Redis validates commands, types, TTLs, and atomicity within single-instance command/script limits. It has neither Sentinel-orchestrated automatic failover nor Redis Cluster slot sharding.

Sentinel and Cluster are not two names for the same thing:

- With Sentinel, clients must resolve the newly promoted primary after primary–replica failover.
- With Cluster, clients track slot mappings, handle `MOVED`/`ASK` redirects, and obey same-slot constraints for certain multi-key commands.

Single-key tests never catch `CROSSSLOT` errors in multi-key designs. Direct-endpoint tests never prove Sentinel primary rediscovery works.

Also test replication and durability per config. `WAIT` strengthens client-observable replication acks, yet does not make Redis strongly consistent across every failure. Distinguish replication acks, disk fsync durability, and failover survival.

### 4.3. Cassandra: Replication Factor and Consistency Level Work Together

Single-node Cassandra with replication factor 1 never produces replica conflicts or real quorum behavior. Changing consistency-level names in code does not conjure missing replicas.

For example, with replication factor 3 in one datacenter, `LOCAL_QUORUM` requires quorum responses within the local DC. Take one replica down, then take a second down so quorum breaks, and observe the contrast.

Key details:

- The initial contact node may act as coordinator; partition data lives on replicas chosen by partitioning.
- The driver discovers topology, datacenters, and peer addresses—every discovered node must be reachable from the app environment.
- Changing consistency levels shifts availability, latency, and visible data simultaneously.
- Read/write quorum overlap enters consistency reasoning, yet does not make every operation linearizable—especially under concurrent writes and timestamps.
- Lightweight transactions carry separate semantics and serial consistency settings; never infer LWT behavior from ordinary write tests.

For multi-DC deployments, single-DC tests omit cross-region faults and DC-aware routing policies. Claim test coverage strictly for topologies actually executed.

### 4.4. Neo4j: Routing and Causality Need Multiple Servers

In Neo4j, one server suffices for Cypher syntax, result mapping, and graph constraints. Cluster testing must verify the driver routes reads and writes to appropriate roles and refreshes when leadership shifts.

In routing-enabled deployments, `neo4j://` URIs discover routing tables, whereas direct `bolt://` URIs target one server. TLS variants must match actual security setups. A passing direct connection does not guarantee every address in the routing table is reachable.

When a write session commits and a subsequent session needs causal reads, test passing and using bookmarks. Bookmarks do not make reads see arbitrary concurrent writes from unrelated users.

Driver-managed transaction APIs may re-invoke callbacks on retryable errors. Putting emails or payment calls inside callbacks risks duplicating external side effects. Fault tests must observe external side effects, not just final node/relationship counts. Specific cluster topologies also depend on Neo4j version and licensed capabilities.

## 5. Designing Multi-Layered Tests With Clear Purpose

Not every test needs a huge cluster. A practical test pyramid:

1. **In-process logic tests:** `operationId` normalization, outcome classification, business rules, and repository-boundary error handling.
2. **Single-node integration tests:** data mapping, query syntax, indexes, TTLs, authorization, and single-config constraints.
3. **Multi-node topology tests:** cluster discovery, routing, failover, replication, quorums, and shards/slots where used.
4. **Recovery-under-load tests:** impacts on latency, queues, pools, retry counts, and time to return to target service levels.

Test containers spun up by helper libraries do not automatically replicate production topology. Inspect internal settings, process counts, roles, and replication settings instead of assuming from image or fixture names.

Record the exact scope of evidence per layer. For instance: “verified primary step-down in a 3-data-node replica set running on one container host” informs far better than “verified high availability”.

## 6. A Practical Scenario Matrix

| Scenario | How to Induce | What to Observe |
|---|---|---|
| Write node lost before operation | Stop or isolate node prior to send | Errors classified, finite waits, routing recovers |
| Response lost after write | Drop reply path with execution marker | Uncertain results not mislabeled failed; retries do not duplicate effects |
| Role transition under load | Trigger step-down or engine-appropriate fault | Which writes succeeded, definitely failed, or stayed unknown |
| Lagging read replica | Throttle or pause replication in test | Whether data staleness stays within contract |
| Insufficient replica responses | Isolate enough replicas | Proper errors/timeouts; no silent policy downgrade |
| Stale client routing | Shift roles or topology | Driver refreshes endpoints and reaches new addresses |
| Transaction retried | Inject retryable error at controlled point | Callbacks and external side effects do not duplicate |
| Multi-location operations | Intentionally hit distinct keys/partitions/shards | Atomicity boundaries, routing, and latency behave accurately |
| Node rejoins cluster | Restore network or process | Convergence per contract, catch-up load, draining queues |

Not every DBMS exposes identical failure modes or fault-injection hooks. If exact lost-reply timing cannot be controlled, describe it as probabilistic testing with coverage notes rather than claiming deterministic proof of the “applied yet lost ACK” window.

## 7. Timeout Is Not Proof Nothing Happened

A write flow has at least three client-visible outcomes:

```text
SUCCESS   Acknowledgment received per operation contract.
REJECTED  Positive evidence the operation was rejected or never applied
          per concrete error semantics.
UNKNOWN   Insufficient evidence to tell whether the operation applied.
```

Never map every connection exception to `REJECTED`. Timing, operation type, and driver metadata dictate interpretation. Pre-send server-selection timeouts differ from timeouts waiting on a sent write; transaction errors also separate retrying the whole transaction from verifying commit outcomes.

### 7.1. Retries Require a Stable Business Identifier

Suppose points are awarded for an order. `operationId` must be generated before the first attempt and reused across retries. Generating a fresh ID per retry blinds deduplication to repeated attempts.

This Java snippet illustrates a design boundary, not a turnkey cross-DB library API:

```java
record AddPoints(String operationId, String accountId, long amount) {}

enum ApplyState {
    APPLIED,
    ALREADY_APPLIED,
    REJECTED,
    UNKNOWN
}

interface PointsRepository {
    ApplyState applyOnce(AddPoints command);
}
```

`applyOnce` is a contract that must be implemented using store-appropriate mechanics. Recording the operation ID and updating points must not split into two independent steps that can fail mid-way. Implementations may use scoped atomic updates, unique constraints inside transactions, or reconciled workflows; method names alone prove nothing.

Also store enough context to catch identical `operationId` paired with altered payloads. Two requests sharing an ID yet targeting different accounts or point amounts must be flagged rather than blindly returning success.

Essential tests:

- Sending the same command repeatedly—including concurrently—produces one business effect.
- Lost reply followed by retry reconciles cleanly.
- App process crash mid-flow leaves no unrecoverable state.
- If dedupe keys carry TTLs, retention covers the contract's full retry/replay window.

Driver retries and business deduplication cover different scopes. A driver may safely retry protocol-level calls, yet cannot deduplicate an event replayed hours later from a queue or a user resubmitting an HTTP request.

### 7.2. Bounded, Budgeted Retries

Drivers, repositories, services, and queues can all retry. If each layer multiplies attempts independently, a minor blip snowballs request load.

Tests should record actual attempt counts, end-to-end elapsed time, and in-flight operations. Apply an end-to-end request deadline and error-classified retry caps. Mark statements idempotent only when query, data, and engine semantics truly guarantee it—never toggle it globally just to suppress visible errors.

## 8. Consistency Testing Requires an Operation History

“Write, sleep two seconds, read back” only checks quiescent convergence on one run. It misses users seeing stale reads or flipped outcomes during failover.

Log a minimal history per operation:

```text
operationId, clientId, key/partition
start timestamp, end timestamp
operation type, requested value, returned value
outcome: SUCCESS / REJECTED / UNKNOWN
read/write settings, node info if exposed by driver
```

From that history, verify required properties:

- **Read-your-writes in a stream:** did reads following an acknowledged write see it per session, bookmark, or consistency config?
- **Monotonic reads within contract:** did one stream regress from a newer observed state back to an older one?
- **Convergence:** once faults clear, did the system reach expected state within documented conditions and bounds?
- **No duplicate effects:** did repeated executions of a business ID produce only the allowed effect count?
- **Scoped atomicity:** did any intermediate state appear that violates transaction or atomic-op contracts?

Never rely on wall-clock timestamps across machines without accounting for clock skew to establish global order. Centralized recorders, client monotonic clocks, and invocation-return intervals support sounder reasoning. Checking strong properties like linearizability requires formal state models and history checkers; comparing final values alone does not suffice.

Never discard `UNKNOWN` outcomes from the history. An unknown operation may have mutated state; checkers and reconciliation must allow for that possibility.

## 9. Verifying the Java Application's Own Configuration

A healthy cluster does not guarantee the app reaches it properly. Many bugs only surface when clients discover peer addresses or shift routes.

### 9.1. Contact Points Are Not the Full Topology

An app may connect to a seed node while failing to reach member addresses advertised by the server. This commonly happens when containers advertise internal DNS names to apps outside the container network, or when hostnames, TLS certs, and ports differ from actual client routes.

Run clients from network positions matching target deployments and verify all discovered peer addresses connect cleanly. A health check opening TCP solely to a seed node is insufficient.

### 9.2. Connection Pools and Client Lifecycles

Many drivers keep pools per host or per routed endpoint; actual socket counts need not equal one pool limit multiplied naively. Opening a new client per request causes connection explosions during failover—especially alongside retries.

Monitor at least pool acquisition waits, in-flight requests, open connections, and server resource limits. Load tests must use the same client lifecycle as production, typically reusing long-lived client/driver objects built for sharing.

### 9.3. Timeouts Must Form a Cohesive Policy

Connect timeouts, server-selection timeouts, pool-borrow timeouts, operation timeouts, and service-level request deadlines serve distinct purposes. Do not set them all to one number assuming requests always finish within that number.

Measure end-to-end durations and check cancellation handling where supported. An expired application request deadline does not prove the database cancelled or rolled back the server-side operation—another reason for `UNKNOWN` classification and reconciliation.

## 10. Controlled Fault Injection and Recovery

Each test run should follow four explicit phases:

1. **Baseline:** verify healthy cluster, seeded data, right config, and steady load.
2. **During fault:** inject the defined fault, maintain or drive load, and record histories and metrics.
3. **Fault removal:** restore processes or network with verifiable actions.
4. **Post-recovery:** confirm business state, data parity, topology, and resource pools return to target bounds.

Do not end a test the instant the first operation succeeds again. Replica catch-up, repair, or backlog draining can sustain elevated latency and queues. Conversely, do not wait indefinitely hoping a flawed system “eventually” heals.

Use bounded conditional polling with diagnostics rather than long fixed `Thread.sleep` calls. For example, wait until “driver observes the new writable node and a contract probe succeeds”—not merely “container status is running”.

In reports, include reproducible facts: server/driver versions, topology, write ack settings, read policies, replication factor, dataset scale, load, injected faults, and observation points. Repeating runs with varied timing exposes more failure windows, yet repetition never replaces properly modeled scenarios.

## 11. Evaluating Results Without False Confidence

A solid report states concrete specifics:

> Under the stated topology and config, stopping one writable node under test load caused the app to locate a new write route within the target bound; zero duplicate point credits occurred per `operationId`; unknown-outcome writes reconciled cleanly. Results do not cover full-zone loss or asymmetric partitions.

Avoid these conclusions:

- “Single-node CRUD passed, so the system is fault-tolerant.”
- “Three containers equal three availability zones.”
- “The driver retries automatically, so every write is safe.”
- “Timeout means not written, just retry.”
- “Final post-recovery state matched, so zero stale reads occurred.”
- “A zero-error stress test proved strong consistency.”

Pass criteria must cover failure modes too. When quorum is unreachable or no eligible host responds before deadline, failing cleanly with an error may be the right behavior. Silently downgrading consistency, double-crediting money, or hanging requests indefinitely to avoid returning errors causes worse harm.

## 12. Practice Exercise

Pick one Java business flow and one of the module's four stores—for example, order placement with MongoDB, loyalty points with Redis, device state updates with Cassandra, or follow relationships with Neo4j.

1. Write a contract specifying write acks, read visibility, retries, and unknown outcomes.
2. Run a single-node test and document precisely which properties it covered.
3. Stand up a topology matching the roles your target deployment needs; verify the client discovers and reaches all required addresses.
4. Choose two faults: one forcing a serving-route change and one capable of creating unknown operation outcomes.
5. Record operation histories, check a business invariant, and measure recovery time under explicit criteria.
6. Restore the environment, reconcile data, and document uncovered failure modes.

Deliverables are a repeatable test script, a verifiable contract, and a report scoping evidence bounds. The core skill is knowing exactly how far current tests justify conclusions—then adding the right topology and faults to test remaining promises.
