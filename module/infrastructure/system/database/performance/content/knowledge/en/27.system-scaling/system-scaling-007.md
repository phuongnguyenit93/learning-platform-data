# Performance Impact of Distributed Transactions and Distributed Joins

When data is split across multiple nodes, shards, or geographic regions, a single business operation may involve multiple database participants. A distributed transaction must coordinate so changes commit or abort consistently; a distributed join must bring data from multiple nodes to the same processing location or redistribute inputs by the join key. Both incur network, synchronization, serialization, queueing, and error-handling overhead. If a design ignores data placement, even a short query or small transaction can become far slower than an equivalent single-node operation.

This lesson belongs to the **System Scaling** chapter of the **DATABASE_PERFORMANCE** module. The **DATABASE_PERFORMANCE** module teaches a database performance optimization methodology grounded in workload measurement, execution plans, statistics, and data access mechanisms; its lessons cover index design, SQL tuning, identifying transaction contention, I/O and memory bottlenecks, and verifying results after tuning. In distributed systems, optimization must consider participant count, round trips, data volume exchanged, load skew, lock hold duration, and consistency requirements; you cannot look solely at SQL execution time on one node.

## 1. Two Types of Distributed Work to Distinguish

A **distributed transaction** is a transaction that modifies or depends on data across multiple participants and requires a coordination mechanism to guarantee results under chosen semantics. Participants can be multiple shards of the same distributed database, multiple database resources coordinated via XA, or separate service systems with their own business workflows.

A **distributed join** is a join whose inputs reside on two or more different nodes. The query engine must execute the join on nodes holding the data, ship one dataset to another node, or repartition/shuffle inputs by the join key.

| Aspect | Distributed Transaction | Distributed Join |
|---|---|---|
| Goal | Synchronize changes and commit/abort outcome across participants | Combine rows from distributed data sources |
| Primary Costs | Coordination round trips, durable logging, locks/waits, recovery | Data transfer, shuffling, serialization, skew, spills, and stage coordination |
| Resources Held | Transaction state, locks, connections, and log resources | Buffers, network bandwidth, workers, memory, and temporary storage |
| Performance Risks | Long-running transactions, slow participants, in-doubt states | Network amplification, heavy data movement, one node skewed by load |
| Ways to Reduce Cost | Reduce participant count, shorten transactions, colocate data | Colocation, pushdown, early projection/filtering, controlled broadcast |

Both concepts can appear together. For example, a transaction may read data via a distributed join and then update multiple shards; in that case, both distributed query cost and distributed commit cost affect latency.

## 2. Why Are Cross-Node Operations Usually Slower?

A local operation can usually use one node's memory, CPU, and storage. When another node is needed, the system must send messages over the network and wait for replies. Extra time can come from:

- **Round-trip time (RTT):** time to send a request and receive a response across the network.
- **Serialization/deserialization:** converting objects or rows into wire format and decoding them at the receiver.
- **Network transfer:** time to transmit the actual data bytes.
- **Queueing:** waiting for workers, connections, network buffers, or execution slots at the destination node.
- **Coordination:** orchestrating step order, synchronizing state, and merging results.
- **Durability:** writing logs or awaiting durable acknowledgements from storage/replicas.
- **Failure handling:** timeouts, retries, leader changes, unavailable nodes, or transaction recovery.

A simple estimation model for one network stage is:

```text
T_stage ≈ sequential_RTTs × RTT
        + bytes_transferred / effective_bandwidth
        + serialization
        + queueing
        + node_processing
```

This is only an analytical model. Nodes can execute in parallel, packets can stream concurrently, and certain tasks can overlap. In a parallel stage, completion time is typically governed by the slowest participant plus coordination overhead; you cannot always sum every node's time as if they ran sequentially.

### 2.1. RTT Can Matter More Than SQL Statement Count

A simple SQL statement requiring a round trip to another shard can take longer than a complex SQL statement running locally. If a transaction executes multiple sequential reads/writes across services or shards, each sequential RTT adds up.

For example, if RTT between two regions is 40 ms and a flow requires 5 sequential round trips, network waiting alone takes roughly 200 ms before counting processing and logging. If independent calls can run in parallel, total time can drop, though it remains bounded by the slowest participant and shared resources.

### 2.2. Participant Count Impacts Tail Latency

When one request waits on multiple participants, the probability that at least one participant responds slowly increases. If a query fans out to dozens of shards and waits for all of them, request p95/p99 latency can be dictated by the slowest shard. This is why you must monitor latency per shard/participant, not just aggregate latency.

## 3. Distributed Transactions and Atomic Commit

When a transaction modifies multiple participants, the system needs a way to decide whether changes commit together or abort together. A common protocol is **Two-Phase Commit (2PC)**. Some systems use variants, other atomic commit protocols, or integrate consensus; do not assume every distributed database implements the exact same mechanism.

### 3.1. Coordinator and Participant Roles

- **Coordinator:** orchestrates the transaction, instructs participants to prepare, and decides commit/abort based on responses.
- **Participant:** node/resource executing its slice of the transaction, preparing for commit, and replying to the coordinator.
- **Transaction identifier:** shared ID allowing nodes to link state belonging to the same transaction.
- **Transaction log:** persists state needed to recover decisions after failures.

### 3.2. The Two Phases of Two-Phase Commit

**Phase 1 — Prepare:**

1. The coordinator sends `PREPARE` requests to participants.
2. Each participant checks whether the transaction can commit.
3. Each participant performs required work, writes a durable prepare record per protocol, and retains necessary resources/locks to commit later.
4. Each participant replies `YES` or `NO`.

**Phase 2 — Commit or Abort:**

1. If all participants reply `YES`, the coordinator durably logs the commit decision and sends `COMMIT`.
2. If any participant replies `NO` or the transaction must abort per policy, the coordinator decides abort and sends `ABORT`.
3. Participants execute the decision, log required state, release resources, and acknowledge completion.

```text
Coordinator                  Participant A        Participant B
     |                              |                    |
     |--------- PREPARE ----------->|                    |
     |--------- PREPARE ------------------------------->|
     |                              |                    |
     |<-------- YES ----------------|                    |
     |<------------------------------- YES -------------|
     |                              |                    |
     |   write COMMIT decision      |                    |
     |--------- COMMIT ----------->|                    |
     |--------- COMMIT ------------------------------->|
     |                              |                    |
     |<-------- ACK ----------------|                    |
     |<------------------------------- ACK -------------|
     |                              |                    |
```

In real implementations, the coordinator can send requests in parallel, exchange additional recovery/status messages, and log details differently. The diagram illustrates only the two logical phases.

### 3.3. Why Does 2PC Increase Latency?

Compared to a single-participant transaction, 2PC adds prepare and commit/abort round trips. Each participant may also have to flush durable logs before responding. Because the coordinator must wait for required participants, a single slow participant stretches the overall transaction.

Cost grows with:

- Number of participants and network topology.
- RTT between coordinator and participants.
- Log flush duration and storage latency at each participant.
- Business processing duration at each node.
- Number of concurrent distributed transactions.
- Lock contention and queueing on participants.

You cannot calculate 2PC latency simply as `2 × RTT`: logging, participant work, waiting on the slowest node, and implementation-specific round trips all contribute. Still, sequential phases and RTTs remain a major component when analyzing cost.

## 4. Lock Duration and In-Doubt States

A participant may have to hold locks or resources until it receives the final decision. If the coordinator or network stalls after prepare, prepared transactions can keep holding locks while waiting.

Consequences:

- Other transactions block on the same rows or resources.
- Blocking chains and lock waits grow.
- Deadlocks or timeouts can rise when many transactions overlap across shards.
- Connections and transaction slots stay occupied longer.
- Throughput drops even when CPU on some nodes is not yet saturated.

If the coordinator fails after participants have prepared but before delivering the final decision, participants can enter an **in-doubt** state. A participant cannot unilaterally guess commit or abort if the protocol requires the coordinator's decision or recovery log. It may have to hold resources until it can query the decision state or recovery completes.

This is one of the fundamental trade-offs of atomic commit: guaranteeing atomicity across multiple resources couples transaction completion to coordination and recovery availability.

### 4.1. Timeouts Do Not Prove a Transaction Aborted

If a client times out waiting for a commit response, the transaction may have:

- Committed while the response was lost.
- Aborted.
- Still been in progress at the coordinator.
- Entered an in-doubt state awaiting recovery.

A client must not automatically resend a non-idempotent operation merely because no response arrived. Use the platform's transaction status/recovery API, idempotency keys, or business operation identifiers to determine the outcome safely.

### 4.2. Cross-Participant Deadlocks

If transactions lock shards or rows in different orders, they can form a wait cycle. For example, Transaction A locks a row on shard 1 and waits on shard 2; Transaction B locks shard 2 and waits on shard 1. Deadlock detection may pick a victim transaction to roll back.

Reduce risk by:

- Accessing resources in a consistent order when the application controls ordering.
- Keeping transactions short and avoiding external network/API waits while holding locks.
- Minimizing the number of participants locked simultaneously.
- Using bounded retries with backoff/jitter for retryable errors.
- Monitoring deadlock graphs or wait-for graphs per node.

## 5. XA and Transactions Across Multiple Resource Managers

XA is an interface standard enabling a transaction manager to coordinate transactions across resource managers, such as multiple databases or a database and an XA-capable message broker. In the common model, the transaction manager acts as coordinator and resource managers participate in prepare/commit per protocol.

XA can achieve atomic commits across multiple resources, but consider:

- Additional round trips and log writes.
- Connections/resources held for the entire transaction duration.
- Driver and resource manager support and configuration nuances.
- Recovery logs and procedures for handling in-doubt transactions.
- Timeouts, failovers, and behavioral differences across systems.
- Scalability limits as participants and concurrency rise.

Not every database or broker supports XA fully. Verify compatibility, recovery procedures, and version limits before adopting it.

### 5.1. Distributed Database Transactions vs. Sagas

A **saga** splits a business process into multiple local transactions, each committing independently. If a downstream step fails, the system executes compensating actions to bring business state back to an acceptable state.

Sagas do not provide physical atomic rollback like 2PC. A compensation is a new business action that can itself fail or require retries. In return, sagas avoid holding a single database transaction open across multiple services and generally fit long-running workflows or independent services better.

Choose 2PC/XA when true atomic commit is needed across supporting resources and coordination cost is acceptable. Choose sagas when business rules tolerate intermediate states and allow well-defined compensations and idempotency. Never swap 2PC for a saga without re-evaluating consistency requirements and failure semantics.

## 6. Reducing Distributed Transaction Costs

### 6.1. Reduce Participant Count

A transaction updating only one shard usually avoids cross-shard coordination. Modeling data around the business flow's aggregate or partition key keeps rows updated together on the same participant.

For instance, if order creation always updates `orders` and `order_items`, consider partitioning both by `order_id` so related writes colocate. Evaluate customer queries, reporting, and data distribution as well to avoid hotspots or making other queries overly expensive.

### 6.2. Shorten Transactions

- Read/validate required inputs before starting the transaction when semantics permit.
- Never make HTTP calls, send emails, or wait on users while holding a DB transaction open.
- Reduce sequential SQL statements and round trips between participants.
- Update only the rows that actually need changes.
- Use appropriate batching instead of sequential single-row operations when supported by the driver/DB.
- Commit as soon as atomic work finishes.

Do not move operations outside a transaction if doing so introduces race conditions or violates business invariants. Identify clearly which data must be locked or checked atomically.

### 6.3. Reduce Fan-Out and Round Trips

Instead of calling shards sequentially, batch requests or execute independent calls in parallel. Note that parallel fan-out raises concurrent load across nodes and still waits for the slowest participant when complete results are required.

Prefer APIs/queries that send a single batched command, multi-row operation, or set-based SQL rather than row-by-row network loops. Cutting round trips often yields larger gains than micro-optimizing a small SQL expression.

### 6.4. Colocate Coordinator and Participants

Placing the application/coordinator in the same region as the database or using a low-RTT network topology reduces communication time. However, data residency, disaster recovery, security zones, and availability requirements may constrain placement. Never trade away compliance or resilience solely to save a few milliseconds.

### 6.5. Ensure Transaction Recovery and Observability

Monitor coordinator logs, prepared transaction counts, transaction age, participant statuses, and recovery durations. Maintain a documented procedure for resolving in-doubt transactions per platform guidelines; never arbitrarily purge prepared states or kill sessions in ways that break atomic commit decisions.

## 7. Distributed Joins: Where Must Data Meet?

A distributed join must bring rows sharing the same join key to the same execution location. If both tables are compatibly partitioned by the join key, the engine can join locally on each node. Otherwise, it may have to broadcast one side or shuffle/repartition data.

Common strategies:

1. **Colocated/local join:** both sides are compatibly partitioned so matching keys sit on the same node.
2. **Broadcast join:** ship the entire or filtered smaller side to every node holding the larger side.
3. **Shuffle/repartition join:** redistribute both sides by hash of the join key so matching keys land on the same worker.
4. **Gather-to-coordinator:** stream data to a single coordinator node to join; simple but easily becomes a bottleneck.
5. **Semi-join/runtime filtering:** send a compact key set or filter to the large side to prune rows before network transfer/reads.

### 7.1. Colocated Join

Suppose `orders` and `order_items` are both partitioned by `order_id` using the same hash function and bucket count. When joining:

```sql
SELECT o.order_id, i.product_id, i.quantity
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.order_id >= :from_id
  AND o.order_id < :to_id;
```

Rows with the same `order_id` reside on the same shard. Each shard runs its join locally, and the coordinator simply gathers/returns results. This avoids heavy shuffling.

Colocation works only when partitioning is truly compatible and recognized by the optimizer. Different hash functions, partition counts, key types, or partition maps can break colocation even when column names match.

### 7.2. Broadcast Join

If one table is small after filtering, the query engine can broadcast that table to workers holding the larger table. Each worker joins its local partition of the large table against its copy of the small table.

For example, a `regions` dimension table has only a few hundred rows, while `sales_fact` has billions of rows. Broadcasting `regions` can be far cheaper than shuffling the entire fact table.

Broadcasts are not free. If the filtered dimension remains large, worker count is high, or many queries run concurrently, sending and holding many copies consumes substantial network and memory. Check the post-filter size, not just the raw table size.

### 7.3. Shuffle/Repartition Join

If two tables are partitioned by different keys, the engine can hash-partition both inputs by the join key and route buckets to matching workers. All rows with the same join key arrive at the same worker to join.

```text
orders partitions                 order_items partitions
  shard A  shard B                   shard C  shard D
      \      /                          \      /
       hash repartition                  hash repartition
             \                            /
              \                          /
                 workers by order_id
                         |
                      local join
                         |
                    merge results
```

Shuffling can move massive data volumes over the network. If inputs are wide or predicates were not applied before the shuffle, bytes transferred explode. If memory is insufficient, the engine spills intermediate partitions to disk.

### 7.4. Gather to Coordinator

Some plans pull one or both inputs to the coordinator to perform the join. For tiny datasets, this can be reasonable. For large datasets, the coordinator becomes a network, CPU, and memory bottleneck while losing parallelism.

Do not assume gather is always bad. Inspect actual row and byte counts, worker count, alternative shuffle cost, and coordinator capacity.

## 8. Reducing Data Before Distributed Joins

Projection pruning and predicate pushdown have an especially large impact before network exchanges.

### 8.1. Filter Before Shuffling

For example, when querying revenue for one month and a subset of regions:

```sql
SELECT s.region_id, r.region_name, SUM(s.net_amount) AS revenue
FROM sales_fact AS s
JOIN regions AS r
  ON r.region_id = s.region_id
WHERE s.sale_date >= DATE '2026-10-01'
  AND s.sale_date <  DATE '2026-11-01'
  AND s.region_id IN (7, 8, 9)
GROUP BY s.region_id, r.region_name;
```

If the engine partition-prunes by `sale_date`, filters `region_id`, and reads only `region_id`, `net_amount`, and required columns, network exchange volume drops sharply.

### 8.2. Transmit Only Columns Needed for Joins and Output

Avoid `SELECT *` in distributed queries. Every extra column may be serialized, sent over the network, buffered during shuffles, and decoded on remote workers. Pruning projections before exchange cuts both network bytes and memory usage.

### 8.3. Semi-Join Reduction and Bloom Filters

If the dimension side yields a small key set, the engine can push that key set or a Bloom filter down to the fact scan. Fact workers discard non-matching rows before sending data across the network. Because Bloom filters allow false positives, an exact join is still required afterward; they must never produce final output alone.

Effectiveness depends on cardinality, selectivity, filter size, and when the filter becomes ready. If the key set is huge or unselective, building and shipping the filter may not pay off.

## 9. Data Skew and One Shard Becoming the Bottleneck

Data skew occurs when keys distribute unevenly. During a hash shuffle, a few popular keys can send far more rows to one worker than to others. Other workers finish early, while the entire stage waits on the overloaded worker.

For example, 30% of orders belong to `tenant_id = 1`, while thousands of other tenants split the rest. Hash partitioning by `tenant_id` produces one partition vastly larger than all others.

Symptoms:

- One worker has dramatically higher input rows/bytes.
- One shuffle partition is huge, runs long, or spills heavily.
- CPU/network spikes on one node while others sit idle.
- A query stage reaches ~99% quickly and stalls on one straggler task.
- p95/p99 spikes despite low average worker time.

Mitigations depending on workload:

- Enable skew handling or adaptive query execution if supported by the engine.
- Split out hot keys, process separately, and merge results preserving exact semantics.
- Salt keys for certain aggregations/joins when exact results can be preserved.
- Choose a better-balanced partition key.
- Broadcast the smaller side if small enough after filtering.
- Maintain statistics and histograms capturing data skew.

Never salt keys casually in many-to-many joins, as it can duplicate records or multiply outputs. Design replication/salting on both sides carefully and verify multiplicity.

## 10. Colocation and Partition Key Design

To minimize distributed joins and transactions, choose partition keys aligned with co-occurring queries and business operations.

Design questions:

- Which tables are frequently joined together?
- Which rows are frequently updated in the same transaction?
- Which key has suitable cardinality and distribution?
- Are there hot tenants or hot keys causing skew?
- How much fan-out do cross-tenant/reporting queries require?
- Can related tables share the same partition map/hash function?
- Will colocation overload one node with too much storage or traffic?

### 10.1. Colocation by Aggregate or Tenant

In multi-tenant systems, partitioning by `tenant_id` places a tenant's data on one shard, keeping intra-tenant queries and transactions local. However, if one mega-tenant dwarfs others, that shard can overheat. Moreover, cross-tenant reporting still needs fan-out or a separate analytical system.

### 10.2. Colocation by Business Key

For orders, `order_id` can colocate `orders` and `order_items` on the same shard. Yet queries by `customer_id` may scatter if one customer's orders span partitions. No partition key optimizes every access pattern; prioritize the primary workload and deliberately design secondary paths for secondary workloads.

### 10.3. Denormalization and Materialized Data

Storing selected dimension attributes inside fact or aggregate tables can eliminate distributed joins on the read path. In return, the system must maintain copies, handle late-arriving updates, and guarantee freshness. Denormalization trades write amplification and consistency complexity for read locality—it does not eliminate cost for free.

## 11. Distributed Transactions Combined with Distributed Joins

A transaction may run a distributed query to locate rows to update and then commit across multiple shards. For example, transferring funds between two accounts on separate shards:

1. Locate source and destination accounts.
2. Check balances and statuses.
3. Debit on the source shard.
4. Credit on the destination shard.
5. Atomically commit across both participants.

If locating accounts fans out across shards, reads already incur network cost. If the transaction then updates two shards, commit coordination adds further overhead. Optimization must examine both the access path locating rows and the transaction protocol committing updates.

Cost-reduction approaches:

- Colocate data frequently updated together when semantics permit.
- Route directly using account ID or tenant ID instead of scatter-gather.
- Cut sequential reads inside the transaction.
- Keep transactions short; avoid external service calls while holding locks.
- Use idempotency keys for requests that may retry after timeouts.
- Offload read models/reporting from the write path if sync lag is acceptable.

Never skip atomicity or invariant checks merely to reduce participant count. For example, a fund transfer cannot update one side and merely hope a background job eventually updates the other if business rules forbid creating or losing money.

## 12. Isolation, Consistency, and Performance

Distributed transactions must preserve the consistency semantics required by the application. Some systems offer cross-shard serializable transactions; others use snapshot isolation or different consistency models; some service-level workflows use eventual consistency.

Factors to understand:

- **Isolation level:** defines how concurrent transactions observe each other's changes.
- **Read consistency:** whether reads belong to a consistent global snapshot.
- **Atomicity:** whether all transaction changes commit or abort together.
- **Durability:** how commits survive failures under configuration.
- **Replication consistency:** whether commits wait on replicas or quorum.
- **Retry semantics:** whether serialization/deadlock/timeout errors can be retried safely.

Relaxing isolation or adopting eventual consistency can reduce waiting in some architectures, yet it can alter business outcomes. Do so only when business rules explicitly accept the resulting anomalies or intermediate states.

### 12.1. Retries and Idempotency

Distributed transactions can time out with ambiguous commit outcomes. Retrying order creation or fund transfers without idempotency risks duplicates or double execution.

A safe handling pattern typically includes:

- A unique idempotency key per business request.
- Server-side storage of processing status and result keyed by that key.
- Retries restricted to classified retryable errors.
- Exponential backoff with jitter.
- Querying transaction/operation status before re-executing when the prior outcome is unknown.

Application-level idempotency does not replace atomic commit; it prevents duplicate execution on retries.

## 13. Measuring Distributed Transaction Costs

Measuring total latency alone is insufficient. Break down phases and participants.

| Group | Metrics | Meaning |
|---|---|---|
| Transaction | Transaction duration, commit latency, abort rate | How long distributed transactions run and how often they fail |
| Coordination | Participant count, prepare duration, decision/commit duration | Which phase drives coordination cost |
| Network | RTT, bytes sent/received, retransmissions, connection waits | Whether the network is the bottleneck |
| Participant | Per-node latency, queues, CPU, I/O, log flush | Which node slows down the transaction |
| Locking | Lock waits, blocking chains, deadlocks, prepared transaction age | How long resources remain held |
| Recovery | In-doubt count/age, recovery duration, coordinator availability | Whether transactions are stuck awaiting decisions or recovery |
| Application | End-to-end p95/p99, timeouts, retries, duplicate requests | What callers experience |

Monitor percentiles and distributions per participant. Average commit latency can mask one chronically slow shard or a subset of transactions touching many participants.

## 14. Measuring Distributed Join Costs

For distributed joins, track:

- Rows and bytes per input before joining.
- Partitions/shards accessed.
- Rows/bytes after filtering and projection pruning.
- Exchange type: local, broadcast, repartition, gather.
- Network bytes and shuffle read/write volume.
- Task/worker duration and skew ratio.
- Peak memory, spill bytes, and temporary I/O.
- Join output rows, duplicates/multiplicity, and aggregation time.
- Remote scan latency and connector pushdown effectiveness.

A query may have low scan time yet massive shuffle volume, or low shuffle bytes yet stall on a single hot partition. Inspect each stage of the distributed execution plan.

### 14.1. Reading Execution Plans

Look for these signals:

- Local/colocated join vs. repartition exchange.
- Broadcast build side and actual build-side size.
- Whether filters/projections execute before exchanges.
- Partition pruning and number of shards read.
- Estimated rows vs. actual rows.
- Skew across tasks/workers.
- Disk spills and memory pressure.
- Gather-to-coordinator and volume collected.

Operator names vary across distributed SQL engines, MPP warehouses, and database shard middleware. Read plans using your specific product's documentation and verify with runtime metrics.

## 15. Example: Joining Two Differently Partitioned Tables

Suppose:

- `orders` has 500 million rows, partitioned by `customer_id`.
- `order_items` has 2 billion rows, partitioned by `order_id`.
- A query joins on `order_id` to compute revenue by product.

Because the tables use different partition keys, rows sharing an `order_id` can sit on different nodes. The engine may need to repartition/shuffle one or both sides by `order_id`.

Query:

```sql
SELECT i.product_id, SUM(i.quantity * i.unit_price) AS revenue
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND o.created_at <  TIMESTAMP '2026-11-01 00:00:00'
GROUP BY i.product_id;
```

Analysis steps:

1. Check whether the date predicate prunes `orders` partitions/files.
2. Check whether `orders` reads only `order_id` and needed columns.
3. Check whether the date filter runs before repartitioning.
4. Check whether `order_items` has indexes, partitioning, or file layout supporting the filtered order IDs.
5. Read the plan to see whether the engine broadcasts, shuffles, or gathers.
6. Measure shuffle bytes, worker skew, spills, and output row counts.
7. Evaluate colocating both tables by `order_id` or maintaining an appropriate read model if this join pattern dominates.

If only one month out of several years is selected, early filtering cuts how much of `orders` must shuffle. However, if `order_items` cannot filter correspondingly and still shuffles billions of rows, evaluate semi-join reduction or changing partitioning. Changing the partition key can accelerate this join while making customer-scoped queries costlier; evaluate the overall workload.

## 16. Example: Cross-Shard Fund Transfer Transaction

Suppose accounts A and B reside on two different shards. Business rules require debiting A and crediting B inside one atomic transaction.

A 2PC flow might run:

1. Route each account to its shard.
2. Start transactions on both participants.
3. Check balances and apply updates on both sides.
4. Coordinator asks both participants to prepare.
5. After receiving all `YES` replies, coordinator logs commit and sends commit.
6. Both participants finalize and release locks.

Optimizing the path:

- Route by account ID rather than broadcasting to locate accounts.
- Read and validate required fields in as few round trips as possible.
- Use conditional updates to protect balance invariants while preserving proper transaction semantics.
- Keep external API calls or long waits out of the transaction.
- Use idempotency keys to handle client timeouts and retries.
- Track prepare/commit durations, lock waits, and in-doubt states.

If the business tolerates an in-progress transfer state and compensations, a saga is another architectural option. However, sagas do not provide immediate 2PC atomicity and require careful ledger, intermediate-state, and compensation design.

## 17. Architectural Strategies to Reduce Distributed Overhead

### 17.1. Data Locality Before Adding Hardware

Placing co-accessed data on the same shard eliminates many round trips and shuffles. Before adding network bandwidth or nodes, examine whether partition keys, colocation, or routing can improve locality.

### 17.2. Separating OLTP and Analytical Workloads

System-wide reporting queries can fan out across shards and contend with short transactions. Read replicas, CDC pipelines, warehouses, or materialized read models can offload analytics to dedicated systems. In return, data may lag behind the source and pipelines require lag, completeness, and recovery monitoring.

### 17.3. Deliberate Denormalization

Storing commonly used dimension attributes or aggregates alongside fact data reduces distributed joins. Clearly define the source of truth, update mechanism, late-event handling, and repair procedures. Denormalization increases write amplification and consistency work.

### 17.4. Reducing Service Calls Inside Transactions

Move network calls, emails, file uploads, or user waits outside DB transactions wherever possible. The transactional outbox pattern writes events in the same local transaction and publishes asynchronously; consumers must be idempotent and delivery monitored. An outbox does not make a multi-database transaction atomic, yet it reliably couples local state changes with event emission.

### 17.5. Bounding Fan-Out

A request fanning out to all shards scales cost with node count and tail latency. Use routing keys, partition pruning, pre-aggregation, appropriate caching, or read models. When all shards must be queried, enforce timeouts, concurrency caps, and backpressure to prevent cascading overload.

## 18. Common Mistakes

- **Treating distributed transactions as just multiple SQL statements:** ignores prepare/commit, logging, coordination, and recovery.
- **Assuming a timeout means the transaction aborted:** commit outcome may be unknown or the reply lost.
- **Retrying non-idempotent operations:** can create duplicate transactions or records.
- **Holding transactions open during external API calls:** keeps locks and participant resources held too long.
- **Adding participants unchecked:** increases coordination overhead and the likelihood of hitting a slow node.
- **Confusing sagas with 2PC:** sagas have intermediate states and compensations, not cross-service physical atomic rollback.
- **Assuming matching column names mean tables are colocated:** requires compatible partitioning functions/maps.
- **Broadcasting large tables:** causes network amplification and memory pressure on every worker.
- **Shuffling all data before filtering:** inflates bytes transferred and disk spills.
- **Ignoring data skew:** one hot worker can dictate the entire stage's latency.
- **Gathering all data to the coordinator:** creates a single bottleneck and destroys parallelism.
- **Changing a partition key to optimize one join alone:** can make other queries and transactions far costlier.
- **Weakening isolation for speed without checking business rules:** risks breaking invariants and consistency.
- **Watching only average latency:** hides p95/p99 spikes and the slowest participant.
- **Reading only local SQL plans:** misses exchanges, network bytes, participant waits, and recovery overhead.

## 19. Self-Check Exercises

### Exercise 1: Calculating RTT Cost

A distributed transaction requires three sequential round trips between coordinator and participants. Average RTT is 25 ms, excluding processing and log writes.

**Question:** what is the minimum network wait under the simple model? If three participants are called in parallel during one phase, should you sum all three RTTs?

**Suggested answer:** three sequential round trips correspond to roughly 75 ms of network wait. If three participants are called in parallel, you do not sum their RTTs as if sequential; phase duration is typically governed by the slowest reply plus processing/queueing. Inspect the actual protocol and topology.

### Exercise 2: In-Doubt Transaction

Two participants replied `YES` to prepare. The coordinator loses connectivity before sending the final decision.

**Question:** can the client conclude the transaction aborted and retry immediately?

**Suggested answer:** no. The transaction may be in-doubt; participants may still hold resources awaiting recovery. Query status using the protocol/platform API and use idempotency keys to avoid duplicate execution.

### Exercise 3: Choosing a Join Strategy

A massive fact table joins with a dimension table that shrinks to 2 MB after filtering. The engine can broadcast the dimension to 40 workers.

**Question:** why might broadcast make sense, and what should you verify?

**Suggested answer:** shipping a small dataset to workers can be cheaper than shuffling a huge fact table. Check serialized size, worker count, per-worker memory, concurrent query count, and the actual plan. If the dimension is larger than expected or broadcast repeats heavily, cost can escalate.

### Exercise 4: Colocation

`orders` is partitioned by `customer_id`, while `order_items` is partitioned by `order_id`. Queries frequently join both tables on `order_id`.

**Question:** why might a shuffle be needed, and what options should be evaluated?

**Suggested answer:** sharing `order_id` does not guarantee rows reside on the same shard because partition keys differ. You can evaluate repartitioning by `order_id`, changing colocation for related tables, or building a read model. Also assess customer-scoped queries and data distribution.

### Exercise 5: Data Skew

A distributed join runs across 64 workers. 63 workers finish in 10 seconds; one worker takes 90 seconds and spills heavily to disk.

**Question:** what should you investigate?

**Suggested answer:** inspect key distribution, hot keys, input rows/bytes per task, partition sizes, hash distribution, and statistics. Try skew handling, controlled salting, broadcast, or isolating hot keys. Verify multiplicity so results are not duplicated.

### Exercise 6: Pooling and Long Transactions

An application uses a 200-connection pool, yet many transactions hold connections while calling a 2-second HTTP service. Pool acquisition p99 climbs sharply.

**Question:** will raising the pool size to 500 fix the root cause?

**Suggested answer:** not necessarily; the root cause is connections and transactions being held far longer than DB work requires. Shorten transactions, move HTTP calls outside lock-holding scopes, consider outbox/sagas if appropriate, and re-measure pool hold time alongside DB contention.

### Distributed Transaction and Join Optimization Checklist

- [ ] Distinguished distributed transactions from distributed joins and checked whether both occur together.
- [ ] Identified coordinator, participants, shards/regions, and transaction protocol.
- [ ] Measured RTT, sequential round trips, bytes transferred, and log write durations.
- [ ] Measured participant counts, prepare/commit durations, and per-node latency.
- [ ] Monitored lock durations, blocking, deadlocks, and in-doubt transactions.
- [ ] Defined retry semantics, idempotency, and recovery procedures.
- [ ] Inspected join plans: colocated, broadcast, shuffle/repartition, or gather.
- [ ] Filtered early and projected only required columns before network exchanges.
- [ ] Measured shuffle bytes, worker skew, peak memory, and disk spills.
- [ ] Evaluated partition keys, colocation, tenant skew, and hotspots.
- [ ] Verified consistency/isolation and correctness before reducing coordination.
- [ ] Evaluated read models, denormalization, outbox, or sagas against business needs.
- [ ] Compared p50/p95/p99 latency, throughput, errors, and resource usage before/after.
- [ ] Tested failovers, timeouts, retries, and recovery in an appropriate environment.

Distributed transactions pay costs in coordination, round trips, logging, and resource hold times; distributed joins pay costs in data movement, shuffling, networking, and skew handling. Reduce costs by colocating related data, minimizing participants, filtering and projecting before exchanges, keeping transactions short, and controlling retries. Every change must preserve atomicity, isolation, NULL, duplicate, and business semantics; validate via distributed execution plans, participant metrics, network bytes, lock waits, p95/p99 latency, and failure testing before deployment.
