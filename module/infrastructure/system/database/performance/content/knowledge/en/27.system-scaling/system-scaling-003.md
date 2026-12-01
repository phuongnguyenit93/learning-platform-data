# Read-After-Write, Consistency, and Application Design Impact

## 1. Why Do Users Save Data and Immediately Read Back the Old Value?

When an application runs on a single database server, the write and read path is usually straightforward: the application sends a statement to the database, the transaction commits, and the next query reads the committed state. As a system scales, data may be replicated to multiple replicas, caches, search indexes, materialized views, or separate read models. These components update at different times.

Therefore, a common scenario occurs where a user updates a shipping address, receives a success response, immediately refreshes the page, and still sees the old address. The write may have committed on the primary while the replica has not yet replayed the log; the read request was routed to a lagging replica; the cache still holds the old entry; or the read model backing the screen has not yet processed the update event.

This phenomenon relates to **read-after-write consistency**, a guarantee about ordering and data visibility after a write. It is one part of the broader consistency problem in scaled systems. Application design must define which user or process must see the newly written result, over what time window, and whether the system should wait, reroute, or accept stale data.

The DATABASE_PERFORMANCE module builds a database performance optimization methodology based on load measurement, execution plans, statistics, and data access mechanisms. In the context of system scaling, understanding consistency helps you choose primary/replica roles, caches, read models, and routing strategies while maintaining suitable latency and throughput. This lesson focuses on read-after-write, consistency levels and properties, the impact of replication lag and caching, and API and application design decisions.

## 2. What Is Read-After-Write?

### 2.1. Definition

Read-after-write (RAW), often called read-your-writes, is the guarantee that after a client writes data and receives a success acknowledgement, subsequent reads by that same client will see the newly written value or a newer value in write order.

Example:

1. A user submits `UPDATE profiles SET display_name = 'Lan' WHERE id = 42`.
2. The database commits the transaction and the API returns success.
3. The user calls `GET /profiles/42`.
4. The result must reflect `display_name = 'Lan'` or a newer update that occurred afterward.

If step 4 reads the old value, the system does not provide read-your-writes on that read path.

### 2.2. Scope of the Guarantee

Read-your-writes is typically scoped to a session, client, user, or business flow. It does not automatically mean every user across the entire system sees the change immediately. Another user may still read from a lagging replica if the system only requires session-level consistency.

The scope must be defined clearly:

- Within the same HTTP request or across subsequent requests?
- Within the same browser session, device, user, or access token?
- Must the guarantee hold across multiple services?
- When requests span multiple regions or shards, how is the consistency token propagated?
- After a user logs out and logs back in, does the guarantee still apply?

Without defining the scope, an application may preserve RAW on one instance yet lose the guarantee when the load balancer routes a request to another instance or replica.

### 2.3. RAW Does Not Mean Global Strong Consistency

Read-your-writes guarantees that a client sees its own updates. It does not necessarily guarantee that all clients see the exact same update order at the exact same instant. Strong consistency or linearizability is a stronger requirement: operations must appear to occur in a single global order consistent with real time.

A system can provide read-your-writes per session while other sessions still read slightly stale data for a period. This can be an appropriate trade-off when the business needs fast responses without global synchronization on every read.

## 3. Common Consistency Levels and Properties

Do not lump every guarantee into a single notion of "eventual" or "strong." The following properties describe different things:

| Property | Guarantee | Example |
|---|---|---|
| Read-your-writes | A client sees its own prior writes | After changing a profile name, the next read shows the new name |
| Monotonic reads | A client never moves backward to a version older than one it has already read | Once order status is seen as SHIPPED, a later read does not revert to PROCESSING |
| Monotonic writes | A client's writes are applied in the order they were issued | A second address update is not applied before the first one |
| Writes-follow-reads / causal order | Writes that depend on previously read data preserve causal order | After reading version 7, the next update applies on top of the appropriate version |
| Eventual consistency | If no new writes arrive and the system keeps running, replicas eventually converge | Replicas or search indexes gradually receive new data |
| Bounded staleness | Read data may be stale, but staleness is bounded by time or version count | A replica does not trail by more than a defined budget |
| Strong consistency / linearizability | Operations are observed in a global order consistent with real time | Any read by any client after an acknowledged write never sees pre-write state |

A system can combine multiple properties. For instance, analytical reads tolerate eventual consistency; a detail screen right after an update requires read-your-writes; and checking a balance to authorize a payment may require stronger consistency.

### 3.1. Monotonic Reads Differ from Read-Your-Writes

Read-your-writes concerns seeing changes created by the client itself. Monotonic reads state that once a client has observed a version, subsequent reads must not return an older version.

Suppose a user writes nothing, reads order status from replica A, and sees SHIPPED. The next request hits a slower replica B and returns PROCESSING. The system violated monotonic reads even though the user performed no write.

Session affinity or a read-version token can support monotonic reads. Pinning requests to one replica alone may not be enough if that replica can fail over to a node with an older state.

### 3.2. Eventual Consistency Sets No Automatic Deadline

Eventual consistency only states that replicas will converge when new writes stop and propagation/application continues. It does not inherently guarantee new data appears within 100 ms, 1 second, or 1 minute. If a product needs a limit, you must define bounded staleness or a freshness SLO and measure it.

### 3.3. Transaction Isolation Differs from Cross-Replica Consistency

`READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` describe how transactions interact with one another inside a database engine according to engine semantics. They do not automatically ensure that a read request from another replica or cache will see a transaction just committed on the primary.

Conversely, read-your-writes across replicas does not replace isolation. An application still needs proper transaction isolation to avoid lost updates, non-repeatable reads, or write skew under concurrent writes.

## 4. Lifecycle of a Write in a Replica-Enabled System

A primary/replica system has multiple timeline milestones:

~~~text
Client
  |
  | 1. Send write command
  v
Primary database
  |
  | 2. Commit transaction / generate log record
  | 3. Flush log per durability policy
  | 4. Return ACK to client
  |
  +--------------------> Replica receives log
                           |
                           | 5. Write/harden log on replica
                           |
                           | 6. Replay/apply log to readable data
                           v
                      Replica can read new version

Client reads again
  |
  +----> Primary: normally sees the acknowledged commit
  |
  +----> Replica: sees it only after data is replayed/applied
  |
  +----> Cache/read model: depends on invalidation or projection update
~~~

Milestones 2–6 do not necessarily happen simultaneously. In particular, receiving logs, persisting logs durably, and replaying logs are distinct states.

### 4.1. Commit on the Primary

The primary acknowledges the transaction after satisfying its configured durability condition, such as flushing the local WAL/redo log. At that moment, the transaction may be durable on the primary yet not yet transmitted to replicas.

### 4.2. Replica Receives the Log

The replica has received log bytes over the network. The data may still sit in a receive buffer or queue, not necessarily durably persisted and not necessarily queryable as applied data.

### 4.3. Replica Flushes/Hardens the Log

The replica has persisted the log according to its durability level. This protects the log if the node crashes, but in architectures requiring separate replay, readable data on the replica may still not reflect that log.

### 4.4. Replica Replays/Applies the Log

The replica applies changes into readable database state. This is usually the critical milestone for queries on a read replica. If an application checks only replication transport or log receive lag without checking replay/apply lag, it may route reads too early.

### 4.5. Caches and Read Models Are Additional Copies

Even after a replica has replayed changes, application caches, Redis, search indexes, or materialized views may still hold stale data. Read-after-write must account for the entire actual read path, not just database replication.

## 5. Replication Lag and Stale Reads

### 5.1. Causes of Lag

Replication lag can come from:

- Network RTT, packet loss, bandwidth limits, or queues between primary and replica.
- The primary generating WAL/redo faster than the replica can receive it.
- Slow log writes on the replica due to storage latency.
- Slow replay/apply on the replica due to CPU, I/O, or conflicts with read queries.
- Large transactions or DDL generating large bursts of log records.
- A replica being paused, restarted, failed over, or catching up after an outage.
- Read workloads on the replica competing with apply workers.

Lag fluctuates with load. A replica may stay nearly caught up during normal hours yet fall behind during bulk loads or batch jobs.

### 5.2. Distinguishing Transport Lag from Apply Lag

If logs have not reached the replica, the issue lies in send/network/receive. If logs have arrived and flushed but have not replayed, the issue lies in apply. The two types of lag require different remedies.

| Observation | Likely Area to Investigate |
|---|---|
| Send queue growing on primary | Primary or network cannot send fast enough |
| Receive lag growing on replica | Network or receiver bottleneck |
| Logs received but replay LSN/GTID trailing | Apply worker, CPU, I/O, or conflicts |
| Replica query latency rising alongside apply lag | Read workload competing with replication |
| Lag spiking after large transactions | Log burst, large transaction apply, or commit ordering |

Do not rely solely on a single "replication lag seconds" figure. Some systems compute lag from the timestamp of the last transaction; when the primary has no new writes, time-based metrics can mislead. Inspect log positions, queue sizes, receive/flush/replay progress, and apply status together.

### 5.3. Replica Reads Can Cause Additional Lag

Large analytical queries on a replica can compete for CPU, memory, and I/O with replay processes. Some engines may cancel long read queries to apply changes; other engines may delay replay or let lag accumulate. Measure read workloads and replication together, cap heavy queries, or dedicate a separate replica for analytics.

## 6. Designing the Read Path for Read-Your-Writes

No single strategy fits every application. Common patterns include:

### 6.1. Read from the Primary After Writing

After a successful write, route subsequent reads for that session to the primary. This is straightforward and typically easy to guarantee RAW if using the same primary and an appropriate transaction snapshot.

Advantages:

- No waiting for replicas to catch up.
- Easy to reason about in application code.
- Useful for critical actions immediately post-commit.

Disadvantages:

- Increases read load on the primary.
- Can erode read scale-out benefits.
- Requires tracking which session just wrote and when it can return to replicas.
- On failover, must ensure the new node contains acknowledged transactions per the durability policy.

You can pin a session to the primary for a short window after a write, though a fixed timer does not prove replicas have caught up. To switch back to replicas accurately, use a watermark/token or verify freshness.

### 6.2. Sticky Sessions or Session Affinity

A load balancer or data access layer keeps consecutive requests from the same session on the same node. This can aid session consistency if that node is the primary or holds sufficiently fresh state.

Sticky sessions alone do not guarantee RAW when:

- The session is pinned to a lagging replica.
- The load balancer switches nodes during a restart or failover.
- A client uses multiple devices or multiple sessions.
- A write request passes through service A while a read request passes through service B without shared affinity.

Thus, affinity is a routing mechanism, not an independent proof of consistency.

### 6.3. Wait for the Replica to Reach a Watermark Before Reading

A better read scale-out approach attaches a version token to the write response. The token may be an LSN, GTID, commit sequence, version number, or equivalent watermark. When reading from a replica, the application or data access layer waits until the replica has applied at least that token.

Conceptual flow:

~~~text
1. Write to primary
2. Commit succeeds
3. Obtain token T representing transaction position/version
4. Read from replica R
5. Check applied_watermark(R) >= T
       |
       +-- Yes: read from R
       |
       +-- Not yet: wait within budget or fall back to primary
~~~

Tokens must be scoped to the right cluster, database, shard, or replication stream. Never compare LSNs from two independent clusters or GTIDs from different topologies without explicit mapping rules.

### 6.4. Bounded Wait, Then Fallback

Never wait on a replica indefinitely. Design a wait budget aligned with your SLO:

1. Poll or use a native wait mechanism until the replica reaches the token.
2. Stop waiting when the deadline expires.
3. If the operation is critical, read from the primary or return a retryable status per the API contract.
4. Emit metrics for fallback counts and replica catch-up duration.

Falling back to the primary increases primary load, so limit concurrency and prevent retry storms. If the primary is overloaded, returning a "syncing" status or backing off retries may be safer than pushing all traffic onto the primary.

### 6.5. Session-Consistent Read Models

With CQRS, the command side and query side update asynchronously. After a command succeeds, the API can return an `operationId` or version; the query side returns the updated state once the projection has processed up to that version. While waiting, the UI can display an updating state or temporarily render data from the command response.

Do not pretend a projection is updated when only the command database has committed. Distinguish "command accepted/committed" from "read model caught up."

## 7. Consistency Tokens and Watermarks

### 7.1. What Is a Token?

A consistency token represents a boundary that the read path must reach or surpass. A token can be:

- The LSN/WAL position of a transaction.
- A GTID or GTID set in MySQL.
- A commit sequence/version issued by the database or application layer.
- An event offset or projection sequence in an event-driven system.
- An entity version number.

Tokens should be generated or confirmed after the transaction has committed. Capturing a watermark before commit can produce a token that does not represent the newly written change.

### 7.2. Tokens Must Be Scoped

A token only has meaning within its own ordering stream. In a sharded system, a write to shard A cannot use shard A's LSN to judge whether shard B has caught up. Cross-shard transactions may require a vector token with multiple components or a transaction coordinator mechanism.

Tokens should also include database lineage/epoch to prevent invalid comparisons after restores, topology rebuilds, or failovers to a new cluster. A simple design often uses opaque tokens managed by the data access layer rather than letting clients interpret them directly.

### 7.3. Tokens in APIs

An API can return a version in its response:

~~~json
{
  "profileId": 42,
  "displayName": "Lan",
  "consistencyToken": "opaque-version-token"
}
~~~

The client sends the token on the next read, for example via an `X-Read-After-Write` header. The API gateway or data access layer verifies the token and chooses an eligible primary or replica.

Do not put sensitive information inside tokens; never trust client-modified tokens if they can affect routing or data access. You can sign tokens, bound their lifetime, and bind them to user/session/tenant.

### 7.4. Tokens Do Not Replace Authorization

Tokens only control data freshness. Every read must still enforce access permissions, tenant boundaries, and security policies. Never let one user's token grant read access to another user's data.

## 8. Engine-Specific Examples

### 8.1. PostgreSQL Streaming Replication

The primary can obtain the current WAL position after commit using `pg_current_wal_lsn()`. A standby can observe its received and replayed positions via `pg_last_wal_receive_lsn()` and `pg_last_wal_replay_lsn()`.

Example on the primary after the application finishes a transaction:

~~~sql
SELECT pg_current_wal_lsn();
~~~

On the standby, check the replay position:

~~~sql
SELECT
    pg_last_wal_receive_lsn() AS received_lsn,
    pg_last_wal_replay_lsn() AS replayed_lsn;
~~~

The application can compare the replay position with the write's LSN token. PostgreSQL provides `pg_wait_for_replay_lsn(lsn, timeout)` on standbys in supported versions to wait for replay up to an LSN; verify your version and calling context. If the wait times out, the data access layer can fall back to the primary.

Do not rely solely on `pg_last_xact_replay_timestamp()` to measure lag accurately in all cases. When the primary has no new transactions, the timestamp of the last replayed transaction grows older even when the standby is completely caught up. Comparing LSNs and WAL state is generally more useful for a specific write token.

### 8.2. MySQL with GTID Replication

In a GTID topology, GTIDs identify executed transactions. The application or database layer can obtain the relevant GTID information after commit and wait for the replica to execute that GTID set.

MySQL provides `WAIT_FOR_EXECUTED_GTID_SET(gtid_set, timeout)` in supported versions. It returns whether the replica executed the GTID set or timed out. Verify that the GTID set accurately represents the transaction to wait for and matches the active replication topology.

Illustrative example of waiting for a known GTID set on a replica:

~~~sql
SELECT WAIT_FOR_EXECUTED_GTID_SET('source_uuid:1-120', 2);
~~~

The GTID string above only illustrates syntax, not a production value. The application must capture the actual token from the transaction it needs to guarantee; never synthesize GTID ranges by guessing sequence numbers. On timeout, fall back or return a retryable status per policy.

### 8.3. SQL Server Availability Groups

In Always On Availability Groups, synchronous-commit mode waits for a secondary to harden the log before the primary acknowledges commit per configured conditions. However, hardening the log and redoing the log into readable data state are two separate steps. A readable secondary may still have a redo queue.

Therefore, "synchronous commit" does not automatically mean every read query on a secondary sees the committed change immediately. If strict RAW is required, read from the primary or use an appropriate redo-state check. Monitor send queues, redo queues, synchronization state, and availability group waits.

### 8.4. Cache Systems and Search Indexes

Redis caches, Elasticsearch/OpenSearch, search services, or materialized views typically update via events or CDC. They can lag independently of database replicas. A write may commit on the primary and be applied by a replica while the search index has not yet received the event.

If a post-write API reads from a search index, a dedicated indexing token or status is needed. You can return command results directly in the response, poll operation status, or fall back to the database until the search projection catches up.

## 9. Caches Can Break Read-After-Write

### 9.1. Cache-Aside

In cache-aside, the application reads the cache first; on a miss, it reads the database and writes the result into the cache. On update, the application typically commits to the database and invalidates the cache. However, if invalidation lags or fails, read requests can return stale entries.

TTL only caps maximum staleness per configuration; it does not guarantee RAW right after commit. With a 30-second TTL, users can still see stale data during that window.

### 9.2. Race Between Read and Invalidate

A classic race condition:

1. Reader A hits a cache miss and starts reading the old value from the database.
2. Writer B updates the database and commits.
3. Writer B deletes the cache key.
4. Reader A finishes its stale query and writes the old value into the cache after the key was deleted.
5. Subsequent readers receive the stale value.

Simply doing "commit then delete cache" may not suffice when concurrent readers are loading old data. Consider versioned keys, compare-and-set, fencing tokens, controlled write-through, or ordered cache invalidation.

### 9.3. Write-Through and Versioned Caches

Write-through updates the database and cache in a coordinated flow. Without distributed transactions, the two stores can still diverge if one step succeeds and the other fails. A versioned cache can attach the entity version to the key or value; readers reject any cached version lower than the write token.

Another pattern writes an outbox record inside the same database transaction, after which a consumer invalidates/updates the cache. Outbox ensures the event is persisted atomically with the business transaction, though the consumer still runs asynchronously; thus, APIs still need a RAW mechanism while the event is in flight.

### 9.4. Negative Caches and Multi-Layer Caches

Stale values are not the only failure mode. If an earlier request cached a "not found" result, then after creating the record, the negative cache can cause `GET` to keep returning 404. Browser caches, CDNs, API gateways, ORM second-level caches, and in-process caches can also retain stale data.

Map out the entire read path and verify TTL, invalidation, versioning, and bypass behavior at every layer. Deleting a Redis key without clearing per-instance local caches can still leave users seeing stale state.

## 10. Transaction Snapshots and Read-After-Write

Even when reading from the primary, a transaction snapshot opened before another transaction committed can continue seeing the older version depending on isolation level. This is isolation behavior, not replication lag.

Example:

1. Transaction A starts at snapshot/repeatable read and reads a balance.
2. Transaction B updates the balance and commits.
3. Transaction A reads again within the same snapshot.
4. Transaction A may still see the balance from its initial snapshot.

A transaction normally sees its own changes, but not necessarily newer commits from other transactions unless its snapshot refreshes. If an application needs to observe commits from another transaction, it may need a new transaction or a different isolation level.

`READ COMMITTED` typically takes a fresh snapshot per statement in many MVCC engines, though semantics vary across DBMSs. Do not rely on isolation level names alone without checking engine documentation.

When investigating RAW issues, check:

- Does the read request share the same transaction as the write request?
- When was the transaction snapshot created?
- Does the connection pool reset transaction state properly?
- Is the query reading from a replica or cache?
- Is an ORM persistence context or second-level cache returning a stale entity?

## 11. CQRS, Event-Driven Architectures, and Asynchronous Read Models

### 11.1. Command Side vs. Query Side

CQRS separates the write model (command model) from the read model (query model). The command side validates and commits changes; events or CDC update one or more read models. This enables schema optimization and independent read scaling, but introduces synchronization delay.

A command returning success may only confirm the data committed to the command database. Search indexes, dashboards, or query projections may not yet be updated. APIs must communicate state clearly.

### 11.2. Outbox to Avoid Losing Events

If an application commits to the database and then separately publishes a message, failures can cause:

- Database commit succeeds, but message publish fails.
- Message publish succeeds, but the database transaction rolls back.

The transactional outbox writes business data and the event record in the same transaction. A worker reads the outbox and publishes; idempotent consumers process the event. This reduces the risk of lost events, though it does not make projections synchronous.

### 11.3. Projection Versions and Read-Your-Writes

Each event or entity can carry a monotonically increasing version. The query service tracks the processed version. After a command, the API returns the expected version; the client or gateway reads the projection only when `applied_version >= expected_version`.

If the projection has not caught up:

- Return a processing status with an operation ID.
- Use the command response as temporary UI state.
- Read from the authoritative source if business rules require it immediately.
- Poll with backoff or subscribe to notifications when the projection updates.

Avoid overly aggressive polling; it can overload the read model and slow down catch-up further.

## 12. Impact on API Design and User Experience

### 12.1. Separating "Written" from "Visible Everywhere"

APIs should distinguish milestones:

- Request received.
- Command validated.
- Transaction committed.
- Event published.
- Replica/read model/cache updated.

Do not return "fully synced system-wide" if only the primary committed. For asynchronous work, return `202 Accepted` with an operation ID when a command is only queued; if the transaction committed while projections are updating, return an accurate status such as `committed` and `projectionPending`.

### 12.2. Optimistic UI

An application can update the UI right after a user submits an action, before every read model finishes updating. This is optimistic UI. Once the API confirms commit, the UI keeps the new state; on failure, the UI must roll back or show an error state.

Optimistic UI improves perceived speed but is not proof of durability. For payments, inventory, or access control, never use optimistic values to trigger sensitive actions before backend confirmation.

### 12.3. Polling, Long Polling, and Notifications

When read models update asynchronously, clients can:

- Poll operation status using exponential backoff and jitter.
- Use long polling or server-sent events/WebSockets for notifications.
- Receive the new version and then execute a `GET` carrying the consistency token.

A notification only signals a likely update; if messages can arrive before a replica or query projection finishes, the client still needs to verify the version or retry reads.

### 12.4. API Idempotency and Retries

Network loss after sending a write can leave the client unsure whether the transaction committed. Blind retries can create duplicate records or double-execute business logic. Use idempotency keys, operation IDs, or version checks to verify whether a write already succeeded.

Read-after-write tokens should bind to a server-confirmed operation ID or version. Never derive tokens from client timestamps, because clocks drift and timestamps do not reflect exact commit order.

## 13. Choosing Consistency by Business Flow

Not every screen needs the same consistency level. Classify them:

| Business Flow | Typical Requirement | Suggested Strategy |
|---|---|---|
| Viewing profile right after update | Read-your-writes | Read primary or use a version token |
| Shopping cart after add/remove item | Read-your-writes and monotonic reads | Session token, cache invalidation/versioning |
| Order status tracking | Monotonic reads, bounded freshness | Version/status sequence, never regress below seen status |
| Inventory check before placing order | Stronger consistency/transactional check | Check and reserve/decrement inventory in authoritative transaction |
| Balance check before fund transfer | Per-account strong consistency | Read/write on authority with transactions and concurrency control |
| Analytics dashboard | Eventual or bounded staleness | Read replica/warehouse with freshness SLO |
| Searching newly created items | Operation-scoped read-your-writes or eventual with status | Wait for index version, return operation status, or fall back |
| Multi-shard aggregate reports | Eventual/bounded staleness usually acceptable | Per-shard watermarks and snapshot timestamp |

These are guidelines, not substitutes for business analysis. For example, a read-only inventory display may tolerate a few seconds of staleness, whereas a checkout decision must re-verify inside an authoritative transaction.

### 13.1. Consistency Budget

A product can define a consistency budget:

- Changes must be immediately visible within the same session.
- Other sessions may lag up to a defined limit.
- Dashboards tolerate a few minutes of lag.
- Financial transactions cannot lose acknowledged updates.

This budget shapes architecture, replication cost, latency, caching, fallback volume, and behavior during network partitions. Product, backend, DBA, and operations teams must align on it.

## 14. Measuring Read-After-Write and Freshness

### 14.1. Commit-to-Visible Latency

Measure the duration from when a commit is acknowledged until the data becomes readable on the actual read path users hit. This metric can be called commit-to-visible latency.

Track p50, p95, p99, and freshness SLO violation rates. Measure separately:

- Primary commit acknowledgement.
- Replica receive/flush/replay/apply lag.
- Cache invalidation/update delay.
- Search/read-model projection delay.
- Token wait duration and fallback count.

### 14.2. Stale Read Rate

Measure the percentage of reads returning a version lower than the client's requested token or lower than a previously observed version. You do not need to log sensitive payloads; record version, source node, timestamp, and an appropriate correlation ID.

### 14.3. Measuring by Read Source

Record whether requests read from the primary, which replica, which cache, or which projection. If p99 rises, determine whether it is caused by replica lag, cache misses, primary fallbacks, or token waits. Cluster-wide aggregates can hide a single lagging replica or shard.

### 14.4. Correlation and Tracing

Attach trace ID, operation ID, shard ID, read source, and consistency token metadata to logs/traces. This lets you correlate a write with subsequent reads and pinpoint which hop has not caught up.

Do not log tokens or queries containing unprotected sensitive data. Bound metric cardinality; never use user IDs or unique tokens as unbounded metric labels.

## 15. Testing Consistency

Tests that write and immediately read from the primary are insufficient if production includes replicas, caches, and multiple services. Test the full path:

1. Write an entity with a new version and receive commit acknowledgement.
2. Read through the normal endpoint without forcing the primary, verifying real routing.
3. Read across multiple instances, multiple replicas, and multiple regions.
4. Read through cache-aside, local caches, CDNs, or search projections.
5. Inject controlled replication lag and verify RAW wait/fallback behavior.
6. Send consecutive writes and verify monotonic writes and monotonic reads.
7. Test a transaction snapshot opened before a write to confirm isolation behavior.
8. Test failover right after an acknowledged write and verify tokens/epochs.
9. Simulate lost commit responses, retry with the same idempotency key, and verify no duplicates.
10. Test timeouts, overload, and network partitions; confirm requests never hang indefinitely.

### 15.1. Example Test with a Lagging Replica

Suppose an API transitions order status from `PROCESSING` to `SHIPPED`. After commit, the response includes version 12. A test intentionally delays apply on a replica:

- A `GET` without a token may read version 11 if the endpoint allows eventual consistency.
- A `GET` carrying token version 12 must wait for the replica, fall back to the primary, or return a retryable status per contract.
- Once the replica applies version 12, `GET` must return version 12 or newer.
- If the client already observed version 13, a subsequent read must not revert to version 12 if the endpoint guarantees monotonic reads.

Tests must assert HTTP status, payload, read source, wait duration, and fallback metrics.

## 16. Common Design Mistakes

- **Writing to the primary and immediately reading from a replica:** the replica may not have replayed the transaction yet.
- **Assuming synchronous replication always means replicas can read the data immediately:** logs may be hardened without replay/apply completing.
- **Using a fixed sleep:** static delays do not prove catch-up; during high lag you still read stale data, and during low lag you waste latency.
- **Measuring only average lag:** p99 or an individual shard/replica can lag much further behind.
- **Ignoring caches:** replicas may be caught up while caches or ORMs still serve old versions.
- **Invalidating only one cache layer:** local caches, CDNs, or negative caches still hold old data.
- **Treating TTL as a RAW guarantee:** TTL only caps cache age per config, not immediately post-write.
- **Pinning sessions to an arbitrary replica:** affinity does not make a lagging replica catch up.
- **Using client timestamps as tokens:** clock skew and commit ordering make timestamps unreliable watermarks.
- **Comparing tokens across shards/clusters:** LSNs or sequences share no global ordering across independent streams.
- **Allowing unbounded primary fallbacks:** replication lag can divert all traffic to the primary and overload it.
- **Confusing isolation with replication consistency:** transaction snapshots can look stale even on the primary; read replicas are a separate layer.
- **Returning "synced" too early:** command commit does not mean search indexes or projections have updated.
- **Retrying non-idempotent writes:** lost commit responses can cause duplicate operations.
- **Not testing failover:** tokens or session affinity may become invalid after topology changes.

## 17. Process for Designing a Read-After-Write Flow

1. **Define business needs:** what data must appear immediately, which client/session gets the guarantee, and maximum tolerable delay.
2. **Map the write path:** command API, primary, commit acknowledgement, outbox/events, and downstream copies.
3. **Map the read path:** caches, read replicas, search indexes, projections, and routing layer.
4. **Define the token:** choose an appropriate LSN/GTID/version/offset scoped to cluster/shard and epoch.
5. **Select read policy:** primary pinning, session affinity, wait-for-watermark, fallback, or processing state.
6. **Set deadlines:** cap token waits and fallbacks; prevent infinite waits or retry storms.
7. **Design caching:** invalidation/versioning, race handling, negative caching, and local caches.
8. **Design the API:** separate committed, projected, and fully visible states; support idempotency and operation IDs.
9. **Measure baseline:** commit-to-visible latency, stale read rate, replication lag, cache delay, and fallback rate.
10. **Test failures:** lag, overload, failover, network partitions, lost commit responses, and cache races.
11. **Roll out gradually:** enable tokens/fallbacks for a slice of traffic, monitoring SLOs and primary load.
12. **Tune:** balance consistency, latency, throughput, cost, and fault tolerance.

## 18. Design Example: Updating a Profile and Reloading Immediately

A profile service uses a primary for writes, two read replicas for reads, and Redis cache-aside. A user changes their display name and reloads the page. If `GET` routes to replica B or Redis still holds the old value, the user sees the old name.

A design providing read-your-writes:

1. `PATCH /profiles/42` writes to the primary and commits.
2. The response returns the updated data along with an opaque consistency token.
3. The API emits cache invalidation/update via an outbox or reliable event mechanism.
4. The follow-up `GET` request includes the token.
5. The data access layer checks the replica replay watermark; if the replica has not reached the token, it waits within its budget.
6. If the budget expires, it reads from the primary or returns a retryable response per SLO.
7. The cache must not serve a version lower than the token; if the cache has not caught up, bypass the cache and read from the appropriate source.
8. Once replicas and caches catch up, subsequent requests return to the scale-out read path.

For a profile screen, brief primary fallback may be reasonable. For an analytics dashboard, tokens may be unnecessary and bounded staleness acceptable. Both read paths can coexist if the API expresses clear consistency contracts.

## 19. Operations Checklist

### Before Release

- [ ] Defined whether RAW applies per user, session, device, or operation.
- [ ] Classified business flows requiring strong, session, bounded, or eventual consistency.
- [ ] Identified primary ACK milestones and replica apply milestones.
- [ ] Audited caches, ORMs, CDNs, search indexes, and read models across the full read path.
- [ ] Generated tokens post-commit with clear cluster/shard/epoch scope.
- [ ] Implemented timeouts, fallbacks, and concurrency limits.
- [ ] Supported idempotency keys or status lookups for write retries.
- [ ] Tested transaction snapshots and connection/session behavior.

### In Operations

- [ ] Monitor commit-to-visible latency p50/p95/p99.
- [ ] Monitor send/receive/flush/replay/apply lag per replica and shard.
- [ ] Monitor cache invalidation delay and projection lag.
- [ ] Monitor stale read rate, token waits, and fallback rate.
- [ ] Monitor primary load when fallbacks spike.
- [ ] Monitor timeouts, retries, error rates, and pending operations.

### After Incident or Failover

- [ ] Verify the new primary/replica holds acknowledged transactions per durability policy.
- [ ] Verify tokens/epochs remain valid after topology changes.
- [ ] Verify caches and read models are invalidated or caught up.
- [ ] Confirm monotonic/read-your-writes guarantees are intact.
- [ ] Reconcile operations with ambiguous commit outcomes.

## 20. Self-Check Exercises

**Exercise 1.** A user updates their email successfully and immediately calls `GET` from a read replica, receiving the old email. What causes could explain this?

*Hint:* The replica has not received or replayed the log yet, the read was routed to another replica, a cache holds the old value, or an ORM persistence context or transaction snapshot is stale.

**Exercise 2.** Does read-your-writes require every user to see the change immediately?

*Hint:* No. RAW is usually a per-client/session guarantee. Global strong consistency is a stronger requirement.

**Exercise 3.** Why does synchronous commit in a SQL Server Availability Group not guarantee a readable secondary sees the data immediately?

*Hint:* The secondary may have hardened the log while redo/apply is not yet complete. Reading data requires the applied state.

**Exercise 4.** Why is a fixed 500 ms sleep after commit not a reliable RAW solution?

*Hint:* Lag fluctuates with load and incidents. 500 ms can be too short during high lag and unnecessarily slow when replicas are already caught up. Use watermarks and deadlines.

**Exercise 5.** An API returns an LSN token from shard A and asks shard B to wait for that LSN. What is wrong?

*Hint:* An LSN is only ordered within its corresponding cluster/shard WAL stream; LSNs cannot be compared directly across independent streams.

**Exercise 6.** The database replica is caught up, yet `GET` still returns stale data. What do you inspect?

*Hint:* Redis, local caches, CDNs, ORM second-level caches, negative caches, read models/search indexes, and transaction snapshots.

**Exercise 7.** A client times out during commit and retries the order creation command. How do you avoid creating duplicate orders?

*Hint:* An idempotency key/operation ID stored atomically with the transaction; look up existing outcomes before re-executing.

## 21. Optimization Takeaways

Read-after-write ensures a client sees its own changes after a write is acknowledged. It is distinct from global strong consistency, monotonic reads, and transaction isolation. In scaled systems, a write can pass through primary commit, log transport, replica log flush/hardening, replay/apply, cache invalidation, and read model updates; these milestones are not simultaneous.

Application design must choose the post-write read source explicitly: primary, session affinity, watermark-verified replica, versioned cache, or version-aligned read model. Tokens must represent exact ordering within the right cluster/shard; waits need bounded deadlines and capped fallbacks. Caches, ORMs, and transaction snapshots can all cause read-after-write to return stale data even after the primary commits.

Define consistency contracts by business flow, measure commit-to-visible latency and stale read rates, track transport/apply/cache lag, and test failovers and retries. The goal is to uphold required consistency per flow while keeping latency, throughput, and scalability within operational bounds.
