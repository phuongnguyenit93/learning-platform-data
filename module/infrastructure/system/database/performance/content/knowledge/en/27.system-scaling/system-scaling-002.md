# Read Replicas: Query Routing and Replication Lag

In the **System Scaling** chapter of the **DATABASE_PERFORMANCE** module, read replicas (*read-only replicas*) allow distributing part of the read workload to other nodes, reducing CPU, memory, and I/O pressure on the primary. This pattern is useful when the workload has a high read ratio, reporting queries consume heavy resources, or multiple applications need to read the same dataset. However, replicas typically receive changes from the primary via asynchronous or semi-synchronous replication, so data on a replica can trail behind the primary.

Designing read replicas requires solving three problems simultaneously: which queries are routed to a replica, how much stale data the business can tolerate, and how the application handles a lagging or unavailable replica. If you simply send every `SELECT` statement to a replica, the application may read stale data immediately after a write, fail on locking reads, or observe inconsistent state across multiple statements. Read scaling is only effective when routing follows business semantics, replicas have sufficient log-apply capacity, and the system accurately measures replication lag.

## 1. Primary and Read Replica Architecture

In the common architecture, the primary accepts writes and serves as the authoritative source of changes. Replicas receive logs or change streams from the primary, apply those changes to their local copy of the data, and serve read queries.

```text
                  +----------------------+
                  |   Java/API services  |
                  +----------+-----------+
                             |
                    Query routing layer
                      /             \
             write / strong read   read-only
                    /                 \
          +---------v------+   +------v-------+
          |    PRIMARY     |   | READ ROUTER  |
          | writes + reads |   +------+-------+
          +--------+-------+          |
                   |             +----+----+
             WAL/binlog/log       |         |
                   |          +--v----+ +--v----+
                   +--------->| REPLICA| |REPLICA|
                              |   A   | |   B   |
                              +-------+ +-------+
```

The primary and replicas may reside on the same network zone, separate hosts, different availability zones, or different regions. Placement affects network latency, log transfer cost, fault tolerance, and replication lag.

### 1.1. What Do Replicas Help Scale?

- Distributing independent read queries across multiple nodes.
- Isolating certain reporting workloads or long-running queries from the primary.
- Providing a copy for exports, search indexing, or near-real-time analytics.
- Increasing read availability when one read node fails, provided suitable routing and failover are in place.
- Placing copies closer to users in different geographic regions to reduce network round trips, if the business tolerates replication lag.

Replicas do not automatically increase the primary's write capacity. The primary still has to generate logs and transmit changes; replicas must receive, store, and apply those changes. When write load grows, the replication stream and apply workers also carry heavier load. Adding more replicas also increases network usage, storage, operational cost, and monitoring overhead.

### 1.2. The Primary Can Still Serve Reads

You do not need to offload every read query from the primary. Queries that require the latest data, require locks, read back a just-written result, or participate in a write transaction should continue using the primary. Replicas are suited for queries that can tolerate a defined consistency level.

A practical design typically has three tiers:

1. Writes and reads requiring strong consistency: primary.
2. Routine reads that tolerate bounded staleness: read replicas.
3. Heavy reporting or long analytical queries: a dedicated replica or a separate analytical store, depending on load.

## 2. Replication Mechanisms and Lag

Replicas must recognize committed changes on the primary and apply them in the required order. Exact details depend on the database engine, but the pipeline typically involves sending logs, receiving logs, durable logging, and replay/apply.

### 2.1. Stages of Replication

A replication flow can be broken down into these steps:

1. A transaction commits on the primary and generates log records.
2. Logs are transmitted over the network to the replica.
3. The replica receives and writes the logs to appropriate storage.
4. The replica replays/applies the logs to update data pages or data state.
5. Queries on the replica see the changes once the apply mechanism and the query's snapshot allow visibility of the new version.

Some systems distinguish sent, received, flushed, and replayed log positions. Because of this, "replica lag" is not always a single number. The network might be slow, log writes on the replica might be slow, or the apply worker might be falling behind.

### 2.2. Synchronous vs. Asynchronous Replication

| Type | General Commit Acknowledgement | Advantages | Trade-offs |
|---|---|---|---|
| Asynchronous | Primary can acknowledge commit before the replica receives or applies logs | Lower write latency, primary is less coupled to replica network | Replicas can lag; latest committed changes may not exist on the replica if the primary fails |
| Synchronous | Commit waits for one or more replicas to meet the configured acknowledgement condition | Can reduce the risk of losing acknowledged data on failover per configured semantics | Commit latency depends on replica latency and availability |
| Semi-synchronous | Waits for a replica to receive/write logs up to a defined point, not necessarily waiting for apply | Compromise between latency and log protection | Does not mean the replica can already read the new data; semantics depend on the engine |

You must read the exact acknowledgement guarantees of your database product. "Replica has received the log," "has flushed the log," and "has applied the log" are three distinct states. A semi-synchronous mechanism may guarantee that logs reached the replica, while queries on the replica still do not see the transaction because apply has not finished.

### 2.3. Replication Lag

Replication lag is the delay between the committed state on the primary and the state received or applied by the replica. It can be measured by:

- Estimated time between commit time and replay time.
- Log position/LSN/GTID/SCN distance.
- Log bytes waiting to be sent or applied.
- Number of transactions or events remaining in the queue.
- Log generation rate compared to transport and apply rates.

Do not rely on a single time metric for every system. If the primary produces no new transactions, the timestamp of the most recent replay may look old even though the replica is completely caught up. Conversely, a log position metric shows data distance but does not directly express how many seconds a user would wait.

### 2.4. Network Lag vs. Apply Lag

- **Send/transport lag:** the primary generates logs faster than the send rate or network bandwidth is insufficient.
- **Receive/flush lag:** the replica receives logs but has not durably written them as required.
- **Apply/replay lag:** logs have arrived on the replica, but apply workers cannot keep up.
- **Query visibility lag:** logs have been applied, but an active read transaction still holds an older snapshot.

Classifying the right stage helps choose the right remediation. Increasing network bandwidth will not fix apply lag caused by CPU or I/O; adding apply workers will not help if transaction ordering or engine constraints prevent further parallelization.

## 3. Read Consistency on Replicas

Asynchronous replicas can return older data than the primary. This is an architectural property that must be expressed in the application's data contract, not a bug that can be fixed merely by adding retries.

### 3.1. Eventual Consistency

Eventual consistency means that if no new changes arrive and replication continues progressing, replicas will converge to the primary's state. In the interval before convergence, two nodes may return different results.

Example:

1. A user creates an order on the primary.
2. The API returns success.
3. The list page immediately queries a replica.
4. The replica has not yet applied the order creation transaction, so the page does not show the newly created order.

If the UI treats this as a business error, the user may click submit again and create duplicate orders. The application needs a read-your-writes strategy or a status indicator showing synchronization is in progress.

### 3.2. Read-Your-Writes Consistency

Read-your-writes requires users to see at least the changes they themselves just wrote. A simple approach is to keep related reads on the primary for a short window after a write, or until the replica is confirmed to have applied up to that commit position.

A more precise approach is to obtain a commit position token from the primary, then wait for the replica to reach or pass that token before routing read queries to the replica. The token can be an LSN, GTID, commit sequence, or the engine's equivalent mechanism.

Example flow:

```text
Client -> API: update profile
API -> Primary: COMMIT
Primary -> API: commit token T
API -> Replica: wait for replica apply >= T
Replica -> API: caught up to T
API -> Replica: read profile
API -> Client: return fresh data
```

If the replica does not reach the token within the timeout, the application can fall back to the primary or return an appropriate state. Do not wait indefinitely, because a heavily lagging replica can hold requests and exhaust the connection pool.

### 3.3. Monotonic Reads

Monotonic reads require that a client never observe an older state than a state it has already observed. If the first request is routed to replica A (which has applied version 100), the next request should not be routed to replica B (which is only at version 95).

You can achieve this behavior using session/tenant sticky routing, selecting a replica whose replay position is sufficiently fresh, or carrying a consistency token from the prior read. Sticky routing reduces the risk of switching to a slower replica, though it does not guarantee the chosen replica stays current if that replica lags or fails over.

### 3.4. Bounded Staleness

Bounded staleness allows data to be stale by at most a configured threshold, such as 2 seconds or a log position range. The router only selects replicas meeting the threshold; if none qualify, it can route to the primary, wait within a bound, or reject certain non-essential features.

Thresholds must be chosen per business requirement. An aggregate dashboard might tolerate 30 seconds; a payment status screen may require much fresher data. Do not apply one global threshold to every endpoint.

### 3.5. Strong Consistency and Queries Requiring the Primary

Queries that must read the exact latest state or participate in write decisions should read from the primary, unless the system uses a verified synchronous mechanism and consistency guarantee. Examples:

- Reading a balance immediately after posting a transaction.
- Checking inventory before deducting stock.
- Checking payment status before authorizing shipment.
- Reading newly created data to build an immediate post-commit response.
- `SELECT ... FOR UPDATE` or locking reads.
- Transactions performing read-modify-write across multiple statements.

Reading from the primary does not automatically solve every consistency issue: transaction isolation, snapshots, and update logic still must be correct. However, it avoids adding cross-node replication delay.

## 4. Routing Read and Write Queries

Routing should be based on the business semantics of the operation and transaction characteristics, not merely whether the SQL statement starts with `SELECT` or `UPDATE`.

### 4.1. Basic Routing Rules

| Operation Type | Typical Target | Reason |
|---|---|---|
| INSERT/UPDATE/DELETE/MERGE | Primary | Writes to the authoritative source |
| SELECT needing immediate read-after-write | Primary or token-verified replica | Guarantees read-your-writes |
| Reporting SELECT tolerating stale data | Suitable read replica | Offloads the primary |
| SELECT ... FOR UPDATE | Primary | Requires locks and coordination with writers |
| Mixed read/write transaction | Primary for the entire transaction | Preserves a single transaction context and consistent semantics |
| Admin/DDL queries | Per engine rules, typically primary | Schema and metadata changes require dedicated coordination |
| Long analytical queries | Dedicated replica or analytical store | Isolates resources and scan load |

A `SELECT` statement can invoke a function with side effects, read a temporary table, use an advisory lock, or lock rows. A statement can also depend on session state, transaction isolation, or uncommitted data inside the current transaction. Therefore, a router should not decide the target node by simply parsing SQL keywords.

### 4.2. Application-Layer Routing

The application understands the use case better than a generic SQL proxy. You can explicitly define read/write datasources or annotate service/repository methods according to semantics.

Example structure:

```text
OrderCommandService  -> primaryDataSource
OrderQueryService    -> readDataSource
BalanceService       -> primaryDataSource
AnalyticsService     -> reportingReplica
```

Separating commands and queries at the service layer helps prevent a repository method from accidentally using a replica inside a transaction that needs fresh data. Ensure the transaction manager and connection are chosen before the transaction starts; never switch datasources mid-transaction.

### 4.3. Read-Only Transactions in Java/Spring

`@Transactional(readOnly = true)` expresses read-only intent and can allow the framework/provider to optimize certain behaviors. However, this annotation does not automatically guarantee that queries are routed to a read replica. Routing requires dedicated datasource/router/transaction manager configuration and must be verified via connection metadata or logs.

Illustrative example:

```java
@Service
public class OrderQueryService {
    @Transactional(readOnly = true, transactionManager = "readTransactionManager")
    public OrderView findOrder(long orderId) {
        return orderQueryRepository.findViewById(orderId);
    }
}

@Service
public class OrderCommandService {
    @Transactional(transactionManager = "primaryTransactionManager")
    public void confirmOrder(long orderId) {
        orderCommandRepository.confirm(orderId);
    }
}
```

This is an illustrative structure with two separately configured transaction managers/datasources. Simply adding the name `readTransactionManager` will not magically provide a replica; you need bean wiring, pools, health checks, routing policy, and transaction propagation testing.

### 4.4. Transaction Stickiness

A transaction must use a consistent connection and consistency context. If an initial `SELECT` reads a replica and a subsequent `UPDATE` hits the primary within the same transaction, the application can violate transaction semantics or the framework will forbid switching connections.

Common safe rules are:

- Write-containing transactions: route the entire transaction to the primary.
- Read-only transactions: choose an eligible replica at transaction start and stay on that node for the transaction.
- After committing a write: apply a read-your-writes policy for follow-up requests.

Never switch nodes between statements in the same transaction simply because another replica has lower latency.

## 5. Replica Selection and Load Balancing

When multiple replicas exist, the router must pick a node that is sufficiently fresh, healthy, and has spare capacity. Simple round-robin can distribute request counts evenly yet fail to balance by query duration or resource cost.

### 5.1. Common Strategies

- **Round-robin:** distributes sequentially; easy to implement but ignores lag and load.
- **Least connections:** picks the node with the fewest active connections; does not reflect query duration or cost.
- **Weighted routing:** assigns weights by CPU, memory, I/O, and node capacity.
- **Latency-aware:** prefers nodes with low latency and short queues.
- **Lag-aware:** selects only replicas whose replay/apply lag is below threshold.
- **Region-aware:** selects replicas near the client to cut network round trips, with consistency controls.

Criteria can be combined: filter out unhealthy replicas or those exceeding lag thresholds first, then pick among the remaining pool by load/latency. If no node qualifies, the fallback policy must be explicit.

### 5.2. Avoid Balancing Solely by Connection Count

A 30-second reporting query and a 5 ms point lookup both occupy one connection, yet their resource costs are vastly different. Least-connections can choose the wrong node if it ignores active queries, CPU, I/O, and queues. Cap long queries and segregate workload groups when necessary.

### 5.3. Health Checks and Circuit Breakers

A replica should be removed from the read pool when:

- It is unreachable or fails health checks.
- It is not in a read-serving state.
- Lag exceeds the workload's threshold.
- CPU, I/O, or connection pools are overloaded.
- It is undergoing recovery, resync, or failover.

The router needs a circuit breaker to avoid repeatedly sending requests to a failing node. When a replica returns, re-admit it to the pool only after verifying its role, replication state, lag, and serving readiness. Overly aggressive health checks also generate load; use sensible intervals and timeouts.

## 6. Measuring Replication Lag Properly

A single lag number can hide which stage is bottlenecked. Measure both log distance and apply rate, and observe trends over time.

### 6.1. PostgreSQL Streaming Replication

On the primary, `pg_stat_replication` provides log send state and write/flush/replay positions for each standby. Example:

```sql
SELECT application_name,
       state,
       sync_state,
       sent_lsn,
       write_lsn,
       flush_lsn,
       replay_lsn,
       write_lag,
       flush_lag,
       replay_lag
FROM pg_stat_replication;
```

Time-based lag columns reflect recently observed lag according to PostgreSQL semantics; when the system is idle, values may be `NULL` or may not represent a continuous time gap. Cross-check LSNs, WAL generation rate, and standby state.

On the replica:

```sql
SELECT pg_is_in_recovery() AS is_replica,
       pg_last_wal_receive_lsn() AS received_lsn,
       pg_last_wal_replay_lsn() AS replayed_lsn,
       pg_last_xact_replay_timestamp() AS last_replayed_commit;
```

`pg_last_xact_replay_timestamp()` reports the commit timestamp of the last replayed transaction; if the primary has no new transactions, this value grows older even when the replica is completely caught up. Do not rely solely on `now() - pg_last_xact_replay_timestamp()` to conclude a replica is lagging. Compare WAL positions and check whether the primary is generating WAL.

### 6.2. MySQL Replication

On MySQL 8.0.22 and later, `SHOW REPLICA STATUS` is the current syntax replacing the older `SHOW SLAVE STATUS`:

```sql
SHOW REPLICA STATUS\G
```

Fields to inspect depending on configuration include:

- `Replica_IO_Running` and `Replica_SQL_Running` or the corresponding receiver/applier status.
- `Seconds_Behind_Source` as an estimated time indicator, not an exact guarantee in all scenarios.
- `Retrieved_Gtid_Set` and `Executed_Gtid_Set` when using GTIDs.
- Receiver and applier error codes/messages.
- Relay logs and worker status when using parallel replication.

When using GTIDs, you can compare received and executed transaction sets. For read-your-writes, the application can capture the committed GTID and use a wait function such as `WAIT_FOR_EXECUTED_GTID_SET()` on the replica with a bounded timeout, per your version's semantics. On timeout, fall back to the primary or return an appropriate state.

### 6.3. SQL Server Availability Groups

With Always On Availability Groups, you can inspect database replica states and related queues:

```sql
SELECT DB_NAME(database_id) AS database_name,
       is_local,
       synchronization_state_desc,
       synchronization_health_desc,
       log_send_queue_size,
       log_send_rate,
       redo_queue_size,
       redo_rate
FROM sys.dm_hadr_database_replica_states;
```

`log_send_queue_size` reflects logs waiting to be sent; `redo_queue_size` reflects logs received by the secondary waiting for redo. Read these alongside synchronization state, health, transport rate, and redo rate to distinguish network/send lag from apply lag. Permissions to query DMVs and certain columns depend on the SQL Server version.

### 6.4. Oracle Data Guard

Oracle Data Guard provides views and metrics to observe transport/apply lag, such as `V$DATAGUARD_STATS`, `V$ARCHIVE_DEST_STATUS`, and managed standby process views depending on architecture. You can query:

```sql
SELECT name, value, unit, time_computed, datum_time
FROM v$dataguard_stats
WHERE name IN ('transport lag', 'apply lag');
```

Check `time_computed` and `datum_time` alongside the lag value to verify freshness. Metric names and visibility depend on Data Guard configuration, role, and version.

### 6.5. Alerting on Trends and Business Thresholds

Set alerts across multiple dimensions:

- Time lag exceeding threshold.
- Log position distance steadily growing.
- Apply rate falling below log generation rate.
- Send queue or redo queue growing over consecutive windows.
- Replica disconnected from receiving logs or apply worker errored.
- Replica lag driving up read-your-writes timeouts.

A brief spike does not necessarily require immediately ejecting a replica; steadily growing lag or inability to catch up is the dangerous signal. Thresholds should differ across dashboards, search, and near-consistent queries.

## 7. Read-Your-Writes with Consistency Tokens

When the primary commits a transaction, the application can obtain a token representing the committed log position. Before reading from a replica, the router checks whether the replica has applied up to that token.

### 7.1. PostgreSQL: Waiting for Replay to an LSN

After committing on the primary, the application can obtain an appropriate LSN via a token-returning mechanism from the primary. On the replica, compare against `pg_last_wal_replay_lsn()`:

```sql
SELECT pg_last_wal_replay_lsn() >= :required_lsn AS caught_up;
```

If the result is `true`, the replica has replayed up to or beyond the required position in WAL order. The application can poll with backoff and a short timeout; upon timeout, fall back to the primary. Ensure the token retrieved from the primary represents the committed transaction and is passed in valid LSN format.

Do not casually use `pg_current_wal_lsn()` as the transaction's token if other transactions occur between commit and fetching the LSN; the token could be higher than needed, causing longer waits. Some drivers/applications can retrieve commit LSNs via dedicated mechanisms or record tokens from transactions in a verified way.

### 7.2. MySQL: GTID Wait

With GTID replication, the application can store the GTID set associated with a commit on the source. The replica waits until `Executed_Gtid_Set` includes the required set. `WAIT_FOR_EXECUTED_GTID_SET(gtid_set, timeout)` returns a result defined by the version; handle timeouts and errors explicitly.

### 7.3. Tokens in APIs

Tokens can be stored in the user session or returned to the client as metadata. When the client sends the next request, the application forwards the token to the router. Tokens must be signed or protected if passing through untrusted clients; never allow clients to specify arbitrary log positions to induce long waits or unauthorized access.

If a client switches regions or replicas, the router selects only a node that has reached the token. If no node qualifies, fall back to the primary. Do not force every request to wait on a token when the business case does not need read-your-writes; doing so turns the replica into a new wait point and erases latency gains.

## 8. Scenarios Requiring Primary Reads

Certain cases should route to the primary by default:

- Post-write reads within the same use case needing immediate results.
- Checks on inventory, quotas, permissions, or state used to authorize a subsequent write.
- Transactions containing locking operations such as `FOR UPDATE`, `NOWAIT`, or `SKIP LOCKED` per engine semantics.
- Read-modify-write transactions or multi-statement transactions relying on a shared snapshot/connection.
- Queries using temporary tables, session variables, advisory locks, or session state existing only on the primary.
- Queries invoking functions/procedures with side effects or reading data not replicated by the replica mechanism.
- DDL, migrations, and administrative tasks requiring schema changes.
- Queries requiring the latest data per the business contract.

Not every `SELECT` is read-only in the sense of being safe to route. A `SELECT` can invoke a stored procedure/function, lock rows, or rely on session context. Classify at the use-case layer and enforce read-only privileges on replicas.

## 9. Pagination and Multi-Query Reads on Replicas

If a single page executes multiple queries, those queries might be routed to replicas at different replay levels. Results can be inconsistent: the first query sees an order, while the next query does not yet see that order's line items.

Mitigations:

- Keep an entire read transaction on the same replica.
- Use an appropriate transaction snapshot if a single consistent view is required.
- Pick a replica that has already reached the consistency token before starting the transaction.
- Use a single consistent query/projection instead of multiple independent queries where suitable.
- Route to the primary if the business requires the latest data or the transaction writes.

Do not switch replicas between statements in a single transaction. Even on the same replica, the isolation level still determines whether statements share the same snapshot.

### 9.1. Keyset Pagination

Keyset pagination avoids the cost of large offsets, yet it does not automatically guarantee cross-page consistency if each page hits a different replica or replay advances while paging. Use a stable cursor, and attach a consistency token or pin to the same replica/session if users require a monotonic view.

If the next page is routed to a replica with an older state, previously seen rows may reappear or newly inserted rows may be skipped depending on predicates and ordering. Design cursors with a unique tie-breaker and choose an appropriate replica policy.

## 10. Impact of Long-Running Queries on Replicas

Read replicas are not completely isolated from apply activity. A long-running query may hold a snapshot open while replication needs to apply changes conflicting with the data being read.

### 10.1. PostgreSQL Hot Standby Conflicts

On a PostgreSQL hot standby, WAL replay may need to perform cleanup or structural changes while a running query on the standby still needs older row versions. Depending on `max_standby_streaming_delay`, `max_standby_archive_delay`, and `hot_standby_feedback`, the system may delay apply or cancel the query to avoid prolonged lag.

`hot_standby_feedback` can reduce certain query cancellations caused by primary cleanup, but it can force the primary to retain dead tuples longer and increase bloat. Do not enable it solely because queries on a replica are being canceled; weigh the reverse impact on the primary as well.

### 10.2. Long Queries and Apply Lag

An analytical query scanning large volumes of data consumes CPU, memory, and I/O on the replica, slowing down apply workers. As apply lag grows, every query needing fresher data is impacted. You can isolate a dedicated reporting replica, enforce query runtime limits, reduce parallelism, or offload heavy analytics to a dedicated data warehouse.

### 10.3. Long Snapshots and Transactions

Long-running read transactions hold old snapshots open on the replica. This can cause replay conflicts or tie up resources longer. Avoid opening transactions before calling external services; cap query timeouts; split reports into batches when semantics allow; and monitor query cancellations alongside lag.

## 11. Capacity Planning for Read Replicas

You cannot assume adding one replica increases read throughput by exactly 100%. Every replica has CPU, memory, I/O, network, and apply throughput limits. Routers, connection pools, and workload skew also matter.

### 11.1. Estimating Read Load

Classify queries by resource profile:

- Point lookups and short queries: sensitive to latency and connection overhead.
- Range scans: consume IOPS and throughput proportional to data volume.
- Joins/aggregates: consume CPU, memory, and temp I/O.
- Long reports: hold snapshots and can compete with apply.
- Exports: consume network bandwidth and heavy sequential reads.

Measure invocation counts, concurrency, p95/p99 latency, CPU time, logical/physical reads, and rows returned per group. Do not look only at aggregate QPS, because one heavy report can consume as many resources as thousands of point lookups.

### 11.2. Sizing Replica Count

Rough sizing can divide read workload by the sustainable capacity of a single replica, while adding headroom for apply work and bursts. For example, if the read load requires 1,200 work units/sec and one replica meets SLO at 500 work units/sec while applying logs, at least three replicas is the theoretical minimum. In practice, run distributed load tests because requests are uneven and routers can create hot nodes.

Do not run replicas near saturation. Reserve headroom to absorb single-replica failover, long queries, and replication spikes. If losing one replica pushes the remaining nodes past SLO, your normal replica count is insufficient for availability requirements.

### 11.3. Workload-Dedicated Replicas

You can separate:

- API replicas for short, low-latency queries.
- Reporting replicas for scans, aggregates, and long queries.
- Geographic replicas for users far from the primary.
- Backup or export replicas when tooling and topology support them.

Separating workloads prevents a report from spiking API p99 on the same node. In return, each replica requires its own capacity, monitoring, patching, backup policy, and routing rules.

### 11.4. Impact on the Primary

Adding replicas can raise CPU/network usage on the primary due to log shipping, managing replication connections, and retaining required WAL/binlogs. Under some mechanisms, a lagging replica or replication slot can force the primary to retain logs for a long time, consuming storage. Monitor send queues, retained WAL/binlogs, and free space on the primary.

## 12. Failover and Replica Role Management

A read replica can be promoted to primary during an incident, but only if it was configured and operated as a failover candidate. Not every read replica is fresh enough or sized adequately to take over the full write workload.

### 12.1. Promotion and Fencing

Failover must prevent the old primary from continuing to accept writes after the new node is promoted. If two nodes accept writes concurrently, split-brain and divergent data can occur. Quorum/leader election, fencing, or endpoint management is required to ensure only one primary holds write authority.

### 12.2. Evaluating Eligible Replicas

Before promoting, check:

- How far the replica has received and applied logs.
- Whether acknowledged transactions on the primary are missing on the replica.
- Whether the replica is running long queries or experiencing lag.
- Whether storage, CPU, memory, and connection limits suffice for combined write + read load.
- Whether downstream replicas and CDC must be reconfigured after promotion.

In asynchronous replication, failover can lose transactions not yet received/applied by the replica; your RPO must reflect that. Synchronous replication can reduce RPO but introduces latency/availability trade-offs.

### 12.3. Post-Failover

After promotion, the router must refresh roles and connection pools, stop sending writes to the old primary, verify the new replication topology, and monitor backlogs. When the old node returns, never automatically re-admit it to the read pool before proper resync or rejoin.

## 13. Security and Enforcing Read-Only Guarantees

Read replicas still hold sensitive data identical to the primary. Apply equivalent authentication, authorization, encryption in transit/at rest, auditing, and network segmentation.

Measures:

- Use read-only database accounts for replica-reading applications.
- Do not grant unnecessary DDL/DML privileges.
- Restrict network access by service and environment.
- Protect consistency tokens and routing metadata if sent through clients.
- Audit sensitive data exposure in logs/traces and query parameters.
- Apply retention and backup policies appropriate to the replica's role.

Database-level read-only permissions are a critical safeguard. If the router misclassifies a write query or a function with side effects, the database must reject it rather than allowing out-of-band data modification off the primary.

## 14. Read Routing Implementation Process

1. **Measure the workload:** determine read/write ratio, query mix, concurrency, p95/p99 latency, and heavy queries.
2. **Define consistency requirements:** read-your-writes, monotonic reads, bounded staleness, or strong reads.
3. **Choose the replication mechanism:** physical/logical or suitable HA features, synchronous/asynchronous aligned with RPO and latency.
4. **Provision replicas:** configure CPU, memory, storage, network, and read-only privileges.
5. **Measure apply capacity:** verify log generation rate versus transport/replay capacity.
6. **Design routing policy:** classify use cases, transactions, and fallback behavior.
7. **Configure connection pools:** separate primary/replica pools, connection limits, and health checks.
8. **Test stale data behavior:** intentionally inject lag, verify API behavior and read-your-writes.
9. **Test failures:** replica down, lag exceeding threshold, failover, and reconnects.
10. **Canary routing:** shift a small percentage of eligible queries to replicas and observe before expanding.
11. **Mixed benchmark:** measure primary, replicas, apply lag, query latency, and network simultaneously.
12. **Continuous operations:** alert on lag, queues, apply rate, errors, and capacity.

### 14.1. Sample Routing Decision Table

| Use Case | Routing | Consistency Policy |
|---|---|---|
| Create order and return result | Primary | Read-after-write on primary |
| Immediately view newly created order | Primary or token wait on replica | Read-your-writes |
| General order listing | Read replica | Bounded staleness if business allows |
| Revenue dashboard | Reporting replica | Eventual consistency, display `data_as_of` |
| Check inventory before deducting | Primary | Strong read inside write transaction |
| Long historical report | Dedicated replica | Snapshot and runtime cap |
| `SELECT FOR UPDATE` | Primary | Locking semantics |
| Post-failover queries | Role- and health-verified node | Enforce consistency/fencing policy |

## 15. Example: Handling Read-After-Write in Java

An API updates a shipping address and then returns the order details. If the read query is routed to a replica, the response could contain the old address. A simple approach is to run both write and read in the same transaction on the primary:

```java
@Transactional(transactionManager = "primaryTransactionManager")
public OrderView updateShippingAddress(long orderId, Address address) {
    orderCommandRepository.updateAddress(orderId, address);
    return orderQueryRepository.findViewById(orderId);
}
```

If the architecture needs to read from a replica after commit, you can return a consistency token and wait for a replica to reach it before reading. Pseudocode:

```java
CommitToken token = primaryWriter.updateAndCommit(orderId, address);

Replica replica = replicaRouter.chooseReplicaAtLeast(token);
if (replica == null) {
    return primaryReader.findViewById(orderId);
}

return replicaReader.findViewById(replica, orderId);
```

`CommitToken` and `chooseReplicaAtLeast` are application abstractions, not standard JDBC or Spring APIs. Retrieving tokens, checking replay progress, and managing timeouts must be implemented for your specific database engine. If you cannot confirm the replica has caught up, falling back to the primary keeps semantics clear.

Do not rely solely on `ThreadLocal` to remember "this request just wrote" if the application uses async execution, reactive pipelines, or multiple threads. Consistency context must be propagated safely per request/transaction and cleared cleanly at lifecycle boundaries.

## 16. Common Mistakes

- **Sending every SELECT to a replica:** ignores locking reads, side-effecting functions, session state, and read-after-write.
- **Assuming replicas are always fresh:** asynchronous replication exhibits lag even under normal operation.
- **Monitoring only `Seconds_Behind_Source` or replay timestamps:** these metrics may not fully reflect log/apply distance.
- **Round-robin balancing without lag awareness:** clients can alternate between seeing newer and older states.
- **Switching replicas mid-transaction:** breaks consistency context or violates transaction semantics.
- **Using `@Transactional(readOnly=true)` assuming automatic routing:** the annotation alone does not configure replica datasources.
- **Using replicas for pre-write checks:** decisions may rely on stale data and introduce race conditions.
- **Running long reports on API replicas:** heavy queries can drive up apply lag and p99 latency.
- **Adding replicas without measuring the primary:** the primary still bears log shipping and WAL/binlog retention overhead.
- **Omitting timeouts on consistency waits:** requests can hold connections indefinitely when replicas lag.
- **Lacking explicit fallback behavior:** when replicas go down, read requests can fail en masse or unexpectedly overwhelm the primary.
- **Not testing failover/fencing:** risks split-brain or losing unreplicated transactions.
- **Granting write privileges to read applications:** misrouting can mutate data on the wrong node role.

## 17. Read Replica Design and Operations Checklist

- [ ] Defined query mix, read/write ratio, and scaling goals.
- [ ] Classified which queries require primary, API replicas, and reporting replicas.
- [ ] Documented read-your-writes, monotonic reads, bounded staleness, and strong-read requirements.
- [ ] Understood commit semantics of synchronous/asynchronous/semi-synchronous replication.
- [ ] Measured send, receive/flush, and apply/replay lag separately.
- [ ] Tracked lag metrics by log position/GTID/SCN alongside time and trends.
- [ ] Designed a router selecting replicas by health, lag, load, and region.
- [ ] Kept each transaction on a single node without switching datasources mid-transaction.
- [ ] Implemented timeouts and primary fallback when consistency tokens are not met.
- [ ] Capped long queries and monitored hot standby conflicts and apply lag.
- [ ] Sized CPU, memory, I/O, network, and connections for each replica.
- [ ] Accounted for replica impact on the primary, retained logs, and replication bandwidth.
- [ ] Used read-only accounts and enforced privileges on replicas.
- [ ] Tested lag injection, replica downtime, failover, fencing, and resync.
- [ ] Benchmarked mixed workloads and verified SLOs before and after routing.
- [ ] Built dashboards/alerts for lag, queues, apply rate, errors, and capacity.

Read replicas scale read capacity by distributing queries across nodes receiving data copies from the primary. Benefits are realized only when queries are routed by semantics, replicas have enough log-apply capacity, and the application explicitly handles tolerable staleness. Measuring transport/apply lag separately, using consistency tokens for read-your-writes when needed, pinning transactions to one node, and testing fallback/failover will scale read load while protecting application correctness.
