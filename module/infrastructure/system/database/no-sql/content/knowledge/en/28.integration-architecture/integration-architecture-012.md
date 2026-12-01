# Evaluating Operational Cost When Adding a Storage Technology

An order management system currently uses MongoDB to store business data. The development team notices that multi-field order search becomes slow as data grows. Someone suggests adding a search engine; another proposes bringing in Redis for caching. An engineer remarks: "The cost of one node is negligible." Meanwhile, the on-call operator asks: "Who updates the data, handles index drift, patches security bugs, recovers after incidents, and takes responsibility when the two databases return different answers?"

That is the core question of this lesson: **adding a storage technology does not just add servers—it adds an operational, integration, and risk lifecycle**. A new database may make queries faster, yet it can also complicate the system, increase engineering cost, lengthen recovery times, and cause data divergence if poorly designed.

This lesson belongs to the **Integration and Architecture** chapter of the **NoSQL Databases** module. We will establish how to evaluate **Total Cost of Ownership (TCO)**, separate direct costs from hidden costs, model integration and synchronization costs, define operational ownership, compare managed vs. self-hosted options, walk through a three-year calculation example, and build a decision matrix alongside a pilot/rollback plan. Examples include MongoDB, Redis, Cassandra, Elasticsearch/OpenSearch, graph, and vector stores, though the reasoning applies to most specialized storage engines.

**Goal:** After this lesson, you will be able to defend a decision to "add now", "not add yet", or "optimize the current technology" using **workload, SLOs, data correctness, incremental cost, team capability, and test evidence**, rather than the appeal of technology alone.

## 1. A New Database Is a System That Requires Ownership

Initial architecture:

~~~text
Order API
    |
    v
MongoDB (source of truth)
~~~

After adding a search engine:

~~~mermaid
flowchart LR
    A["Order API"] --> M["MongoDB - primary source"]
    M --> O["Outbox / CDC"]
    O --> S["Search index"]
    Q["Search API"] --> S
~~~

Potential benefits:

- Better full-text search, keyword analysis, or relevance ranking.
- Offloading heavy read queries from the transactional database.
- Improving search feature p95/p99 latency.
- Easier implementation of facets, filters, autocomplete, or specialized analytics.

New responsibilities:

- The search cluster plus replicas, shards, indexes, and storage.
- The pipeline feeding data from MongoDB into search.
- Backfills and reindexing when adding or modifying mappings.
- Handling late, missing, or duplicate UPDATE/DELETE events.
- Monitoring indexing lag, alerts, and incidents.
- Backups, restores/rebuilds, and access control.
- Upgrading versions, drivers, connectors, and certificates.
- Data cleanup, security, auditing, and compliance.

**If you have not accounted for these items, you have not calculated the cost of owning the solution.**

## 2. Identify the Real Problem Before Picking a Technology

Do not start with "Should we use Redis or Elasticsearch?", start with:

1. Which endpoint is slow, failing, or missing required functionality?
2. How much data currently exists, how fast is it growing, and how long is it retained?
3. What are the **read/write** scales, peaks, and traffic distribution across tenants?
4. Have query plans, indexes, partition keys, and slow-query logs been inspected?
5. Do queries genuinely need full-text search, or merely filtering on a few fields?
6. Is a few seconds of data lag acceptable, or is read-your-writes required?
7. What concrete business value does the new capability create?
8. What are the options for optimizing the current engine?

Example:

~~~text
GET /orders/{id}:
  p99 45 ms, meets SLO.

GET /orders/search:
  p99 2,400 ms, misses SLO.

Search accounts for:
  8% of total requests.

Primary query:
  tenantId + status + createdAt.
~~~

You cannot yet conclude that a search cluster is required. A **compound index**, query rewrite, cursor pagination, or a simple read model inside MongoDB may suffice. Conversely, if the workload requires Vietnamese full-text search, relevance ranking, and complex multi-facet filtering, a dedicated search engine may offer substantial real advantages.

## 3. Lock Down Success Criteria Before Running a PoC

A proposal should define measurable criteria:

| Area | Example Target |
|---|---|
| Latency | Search p99 under 250 ms under a representative workload |
| Throughput | Handles projected peak with headroom |
| Freshness | 99.9% of changes appear in the index within 5 seconds |
| Correctness | Never resurrects DELETEd records due to stale events |
| Security | Tenant isolation, sensitive fields restricted |
| Availability | Search outage does not break CreateOrder by design |
| Recovery | RTO/RPO satisfy product requirements |
| Cost | 36-month incremental TCO fits within budget |
| Operations | Assigned owner, on-call rotation, runbooks, and restore drills |
| Exit | Ability to disable or swap the engine while retaining source data |

These numbers illustrate how to set criteria, not universal recommendations.

**Hitting latency targets while allowing deleted data to reappear is a correctness failure**, not a completed optimization.

## 4. Total Cost of Ownership (TCO)

TCO is the total lifecycle cost of a technology, not merely the purchase or rental invoice.

\[
\begin{aligned}
\operatorname{TCO}(T)={}&C_{\text{setup}}
+\sum_{t=1}^{T}\big(
C_{\text{infrastructure},t}
+C_{\text{people},t}\\
&+C_{\text{licensing},t}
+C_{\text{integration},t}
+C_{\text{risk},t}\big)
+C_{\text{exit}}
\end{aligned}
\]

Where:

- **Setup:** design, PoC, pipeline development, backfill, configuration.
- **Infrastructure:** compute, memory, disk, network, backups, replicas.
- **People:** implementation, operations, on-call, upgrades, training.
- **License/support:** managed service fees, enterprise features/support where applicable.
- **Integration:** connectors, CDC, outbox, migrations, consistency handling.
- **Risk:** quantified downtime and data-corruption risk via an appropriate method; avoid double-counting already included incident costs.
- **Exit:** system migration, data export, pipeline shutdown, code removal, and data erasure.

Not every line item is a **direct cash outlay**. Internal engineering time may represent resource allocation or opportunity cost. Report cost types clearly to avoid double-counting.

## 5. Compare **Incremental Cost**, Not Absolute Cost

Suppose both options must retain MongoDB:

~~~text
Option A:
  MongoDB + index/query optimization.

Option B:
  MongoDB + dedicated search engine + CDC.
~~~

Then:

\[
\Delta\mathrm{TCO} =
\mathrm{TCO}_{B}-\mathrm{TCO}_{A}
\]

If MongoDB currently costs 5,000 USD/month under both options, do not attribute the entire 5,000 USD solely as a cost of Option B.

Conversely, Option B may cause **MongoDB itself to cost more** due to change streams, outbox writes, backups, or backfills; that incremental increase must be counted under B.

**A fair comparison compares two complete architectures serving the same requirements**, including work still needed even if no new technology is added.

## 6. One-Time vs. Recurring Costs

| Item | Type | Example |
|---|---|---|
| Investigation, PoC, benchmarks | One-time (initial) | Testing representative workloads |
| Data model / index design | Initial + ongoing changes | Routing keys, mappings, queries |
| Writing connectors / outbox | Initial + maintenance | Source → projection |
| Backfill / migration | Initial, possibly repeatable | Moving historical data |
| Security review and IaC | Initial + maintenance | IAM, mTLS, secrets |
| Compute / storage / network | Recurring | Cluster, disk, traffic |
| Backup / restore drills | Recurring | Snapshots, recovery |
| Observability / alerts | Recurring | Metrics, logs, tracing |
| Upgrades / patching | Recurring | Versions, CVEs, drivers |
| On-call and incidents | Recurring | On-call hours, investigations |
| Reindexing / reconciliation | Recurring or ad-hoc | Fixing drift, rebuilds |
| Decommission / exit | End of lifecycle | Data deletion, dependency removal |

A PoC running smoothly for a few days does not prove maintenance costs will stay low over three years.

## 7. Frequently Overlooked Infrastructure Items

When budgeting for a new NoSQL engine, check:

- Actual CPU and RAM at peak load.
- SSD/HDD, IOPS, throughput, and volume limits.
- Secondary indexes, metadata, WAL/logs, temporary files.
- Replication factor and multi-zone standbys.
- Snapshots/backup retention and replicated storage size.
- Disk headroom for failover, rolling upgrades, and compaction.
- Cross-zone, cross-region, egress, and private endpoint networking.
- Load balancers/proxies/gateways.
- Logs, metrics, tracing, and their retention windows.
- KMS, secret management, and support/licensing.
- Integration, staging, and disaster recovery environments.

Single-node demo pricing typically omits **multiple replicas, backups, high availability, and realistic data scale**. Required node counts also depend not solely on capacity, but on CPU, I/O, and traffic distribution.

## 8. Replicas Increase Durability, Not Automatically Write Throughput

Suppose:

~~~text
Logical data: 100 GB.
Replication factor: 3.
~~~

The baseline replicated data footprint is:

\[
100\times 3=300\ \mathrm{GB}
\]

This excludes indexes, transaction logs, storage engine overhead, snapshots, or temporary files.

Three replicas do not triple write throughput; many systems still route through a primary/leader or coordinate writes across replicas.

Beyond storage volume, replication adds:

- Replication network traffic.
- CPU to validate and apply changes.
- Additional disk writes.
- Replica lag and repair work.
- Failover and rebalancing duration.

A design spanning three availability zones may also incur cross-zone network transfer fees depending on the environment and contract.

## 9. Headroom So the System Survives Failures

A cluster running continuously at 95% disk/CPU utilization can fail immediately when:

- A node or zone goes down.
- A new replica must be added.
- Compaction or reindexing temporarily spikes disk usage.
- Traffic spikes unexpectedly.
- A rolling upgrade is required.
- Backfill runs concurrently with live updates.

**Headroom is an availability requirement**, not wasted spend.

Distinguish two ways of sizing budgets:

~~~text
Headroom multiplier 1.30:
  required = used × 1.30

Max target utilization 70%:
  required = used / 0.70
~~~

These two formulas are **not equivalent**. For 300 GB needed, the first gives 390 GB; the second gives roughly 428.6 GB.

Use a consistent definition when reviewing estimates.

## 10. Capacity Calculation Example with Realistic Data

Assume the following workload (illustrative only):

~~~text
3,000,000 events/day.
0.8 KB logical data/event.
30-day retention.
60% index/metadata overhead.
Replication factor = 3.
Headroom multiplier = 1.30.
~~~

Using decimal GB conventions and ignoring compression:

\[
3\,000\,000\times 0.8\ \mathrm{KB}=2.4\ \mathrm{GB/day}
\]

\[
D_{\text{logical}}=2.4\times 30=72\ \mathrm{GB}
\]

\[
D_{\text{with replicas}}=72\times 1.6\times 3=345.6\ \mathrm{GB}
\]

\[
D_{\text{planned}}=345.6\times 1.30=449.28\ \mathrm{GB}
\]

This figure is a **planning estimate**, not yet sufficient to size production machines. Measure compression, data distribution, indexes, segments, merges/compaction, I/O, and query load using realistic sample data.

If requiring **maximum 70% disk utilization**, use roughly \(345.6/0.7\approx 493.7\) GB instead of 449.28 GB, and still account for remaining overhead.

## 11. Storage Growth Over Time

If data grows at rate \(g\) per month:

\[
D_m=D_0(1+g)^m
\]

This is an illustrative assumption model, not a guaranteed forecast.

Two distinct cases exist:

**Forever-retained data:**

~~~text
Orders primary store.
Storage accumulates across years.
~~~

**Rolling-retention data:**

~~~text
Search events retained for only 30 days.
Storage primarily depends on the last 30 days of event volume.
~~~

Snapshot, archive, and restore costs also depend on retention. Forecast **records, bytes, query QPS, and write QPS**, not just total record counts.

## 12. Write Amplification When Adding a Read Model

One business write can fan out into multiple physical operations:

~~~text
1. CreateOrder into MongoDB.
2. Write outbox event.
3. Relay reads the event.
4. Sends to broker/connector.
5. Writes to search index.
6. Index replicas replicate the change.
~~~

Thus costs increase not only in the new query engine, but also in the source database, network, and pipeline.

\[
\mathrm{WriteAmplification}=
\frac{\text{physical write work}}{\text{logical business writes}}
\]

Physical work may be measured in bytes, disk operations, or CPU. **Keep units consistent** when comparing.

Read amplification matters too: a search call may fetch IDs and then read MongoDB to verify status or authorization; total I/O exceeds a search-only query.

## 13. Network and Cross-Region Costs

A 1 KB record may traverse:

~~~text
MongoDB -> CDC -> Broker -> Search primary -> Search replicas
                                  |
                                  -> Snapshot/backup
~~~

For multi-region setups, cross-region traffic, data transfer, and backup copies add further cost.

Build a **traffic matrix**:

| Source | Destination | Volume | Traffic Type |
|---|---|---|---|
| Source DB | CDC/relay | Estimated GB/month | Change data |
| Relay | Index | Estimated GB/month | Ingest |
| Index primary | Replicas | Estimated GB/month | Replication |
| Index | Backup | Estimated GB/month | Snapshots |
| App | Index | Estimated GB/month | Queries/results |

Per-GB pricing varies by provider, region, connection type, and contract. Use **verified current pricing/billing**, never assuming all network traffic is free.

## 14. Managed vs. Self-Hosted: Shifting Responsibility, Not Eliminating It

| Criterion | Managed Service | Self-Hosted |
|---|---|---|
| Provisioning | Usually faster | Requires automation |
| Compute pricing | May carry a premium | Raw VMs may cost less |
| Patching | Partially handled by provider | Team holds greater responsibility |
| Backup/restore | Built-in features, still must test | Designed/operated in-house |
| Observability | Baseline metrics included | Mostly custom-integrated |
| Customization | May be restricted | Flexible, heavier burden |
| Incident support | Per actual plan and SLA | Primarily internal team |
| Lock-in | APIs, configuration, pricing | Custom knowledge and infrastructure |

Neither managed nor self-hosted is universally cheaper. Compare **infrastructure + support + security + staffing + recovery time**.

Even a managed database knows nothing about your business invariants, proper shard keys, retry code, or which queries require strong consistency. Those duties remain with the application team.

## 15. Staffing and Opportunity Costs

A new system needs people to:

- Design schemas, partitions, and indexes.
- Build CDC/outbox pipelines and consumers.
- Provision infrastructure, IAM, TLS, and backups.
- Tune throughput and queries.
- Handle on-call incidents and lag checks.
- Patch vulnerabilities, upgrade versions, and run restore drills.
- Reconcile data and handle DELETEs.
- Support product teams using the right semantics.

A simple model:

\[
C_{\text{labor}}=
H_{\text{setup}}\times R
+H_{\text{monthly}}\times R\times M
\]

where \(H\) is hours, \(R\) is the agreed fully loaded rate, and \(M\) is months.

Do not add **full-time annual salary** on top of **billed hours for the same engineer** when both measure the exact same resource.

Opportunity cost includes delayed product features, postponed reliability work, or longer time-to-production for ideas.

## 16. On-Call and Bus Factor

A technology understood by only one engineer creates operational risk:

~~~text
Search index lags 25 minutes.
The engineer who wrote the connector is on vacation.
On-call does not know how to replay events.
Customer support starts receiving complaints.
~~~

Ask:

1. Who are the **primary and secondary on-call** owners?
2. Who holds production access?
3. Are there runbooks for backlog buildup, full disks, failed nodes, and restores?
4. Is appropriate escalation/vendor support in place?
5. Is there a way to temporarily disable search or fall back?
6. Have drills been practiced by someone **other than the original author**?

**Readiness, training, and on-call rotation** carry a real cost even during incident-free months.

## 17. Every Technology Demands Distinct Operational Skills

| Engine / Store Type | Required Knowledge |
|---|---|
| Redis | Eviction, persistence, Cluster, hot keys, memory pressure |
| MongoDB | Indexes, transactions, sharding, replica sets, change streams |
| Cassandra | Partition keys, compaction, repair, tombstones, consistency |
| Search engine | Mappings, shards, relevancy, reindexing, segments |
| Graph database | Traversals, edge cardinality, query planning |
| Vector database | ANN indexes, recall, embeddings, reindexing |
| Object store | Versioning, lifecycle, retention, conditional operations |

Total cost is not just hiring specialists, but also **internal documentation, code reviews, CI compatibility, diagnostic tooling, and support burden** across other teams.

A technology may benchmark brilliantly yet be a poor fit if the organization cannot operate it safely.

## 18. Data Ownership Must Be Clear Before Syncing

Architecture:

~~~text
MongoDB orders
Search index orders_search
Redis cache order_summary
~~~

The contract should state:

~~~text
MongoDB = authoritative source for order status.
Search = rebuildable projection.
Redis = cache governed by TTL/invalidation policy.
~~~

If every service can write business state directly to all three stores, it becomes hard to answer:

- Which copy is correct when values diverge?
- When rebuilding the index, which source takes precedence?
- Where are UPDATEs and DELETEs emitted from?
- Are cross-system transactions needed?
- Who owns investigating discrepancies?

**A clear source of truth lowers synchronization cost**, though it does not eliminate the need for retries, ordering, and data reconciliation.

## 19. Connecting Many Systems Grows Complex Quickly

With \(N\) systems allowed to sync bidirectionally at will, the potential pair count is:

\[
\frac{N(N-1)}{2}
\]

For instance, 4 systems give 6 pairs; 5 systems give 10 pairs. This is **not a mandatory connector count**, only an illustration of potential point-to-point integration complexity.

Directed flows are usually preferred:

~~~mermaid
flowchart LR
    DB["Source of truth"] --> CDC["Outbox / CDC"]
    CDC --> BUS["Relay / Event stream"]
    BUS --> S["Search"]
    BUS --> C["Cache projection"]
    BUS --> A["Analytics"]
~~~

Still, every consumer requires idempotency, versioning, checkpoints, monitoring, and failure handling.

## 20. Dual-Write: Cheap in Demos, Costly Under Failures

An insufficiently safe Java example:

~~~java
void updateOrder(Order order) {
    mongoRepository.save(order);
    searchRepository.index(order);
}
~~~

Failure timeline:

~~~text
MongoDB commits, search times out.
MongoDB commits, process crashes before indexing.
Search update v11 arrives before v10.
Search write finishes but response drops, client retries.
MongoDB rolls back while search keeps stale data.
~~~

Two calls inside one method **do not form a distributed transaction**.

If search is a read model, prefer a **replayable, rebuildable, reconcilable protocol from the source**, such as outbox/CDC with idempotent consumers.

## 21. Outbox/CDC Improves Reliability at a Cost

Pattern:

~~~text
DB atomic unit:
  update order
  append outbox event(OrderUpdated, eventId, revision)
COMMIT

Relay:
  read outbox and publish

Consumer:
  apply to index with version guard
  save checkpoint
~~~

Additional costs:

- Storing outbox/change logs, write amplification.
- Poller, change-stream connector, or broker.
- Retry queues and dead-letter handling.
- Consumer deployment and monitoring.
- Event schema evolution.
- Rebuild/reindexing and recovery.

The relay may emit duplicate events. **An outbox does not guarantee system-wide exactly-once event delivery**; consumers must handle duplicates.

A reliable pipeline generally involves more moving parts than direct writes, yet total costs of **incidents and data drift** can be much lower.

## 22. Event Ordering, Deletes, and Anti-Resurrection

Example:

~~~text
Source order-101:
  rev 11 = PAID
  rev 12 = DELETED

Consumer processes:
  DELETE rev 12
  then stale UPDATE rev 11 arrives late.
~~~

If the consumer blindly runs DELETE then UPSERT, the deleted record can **resurrect** inside the search index.

Projections need versions/tombstones:

~~~text
incomingRevision < currentProjectionRevision
  -> IGNORE_STALE

incomingRevision newer per contract
  -> apply conditionally
~~~

**Comparing versions and applying updates must be atomic or use an equivalent protocol**. When processing DELETEs, if revision metadata is deleted too, consumers need a separate high-watermark to block stale events.

Anti-resurrection guards, duplicate handling, and reconciliation costs belong in the integration plan.

## 23. Consistency and Sync Lag Are a Product Contract

Example:

~~~text
10:00:00 MongoDB receives new order.
10:00:00 API returns success.
10:00:03 Search index sees the new order.
~~~

For 3 seconds, search may not return the newly created order.

Questions to settle:

- Does the UI permit **eventual search**?
- Do users require read-your-writes immediately after creation, or only after a few seconds?
- Can payment/inventory status be stale?
- When permissions are revoked, can search still expose sensitive data?
- Must results be re-validated against the authoritative source?

If every search result requires verification at the source, query and network costs rise. If unverified, proper guards are needed so search projections do not become an authorization bypass.

**Never benchmark query latency while ignoring staleness and correctness.**

## 24. Deletion Lifecycle Scales with Data Copies

A single deletion request may need to touch:

~~~text
Primary store
Search index
Redis cache
Analytics read model
Object attachments
Backups/snapshots
Offline clients if any
~~~

You must:

1. Define scope: hide, soft delete, purge, or erasure.
2. Record the delete operation and version.
3. Emit DELETE events reliably.
4. Ensure consumers act idempotently and never resurrect via stale UPDATEs.
5. Track deletion propagation lag.
6. Verify access is properly revoked.
7. Enforce retention/purge policies at each store.

Copying data into another index makes **data governance harder**. Index **the minimal set of fields needed for queries**, avoiding unnecessary PII in the new store.

## 25. Backups and Recoverability

Ask:

- Is the new system the sole source of data, or can it be rebuilt?
- If a rebuild takes 12 hours, is that acceptable to the business?
- Are snapshots needed for faster recovery?
- Do snapshots contain sensitive data, and how long are they kept?
- Has a restore been tested independently of the system's author?
- Can connectors replay events occurring after the snapshot?
- Do post-restore reindexes verify DELETEs and versions?

**Rebuildable does not mean meeting RTO.** Being able to reconstruct logic within a day helps little if search can only be down for one hour.

## 26. RPO/RTO and Disaster Recovery

- **RPO:** maximum acceptable data/change loss after an outage.
- **RTO:** target time to restore the service.

Example:

~~~text
MongoDB primary orders:
  Strict RPO, 30-minute RTO.

Search read model:
  rebuildable from source and logs
  target RTO 4 hours.
~~~

Achieving a 4-hour search RTO may require snapshots, parallel reindexing, spare capacity headroom, and sufficiently long event-log retention.

If the business accepts search being temporarily unavailable with a source fallback, DR cost can drop. However, that fallback path must be load-tested—not just drawn on a diagram.

## 27. Availability of the New Dependency

A request requiring both MongoDB and search to succeed inherits the failure modes of both.

Under an **independence assumption** where each system has 99.9% availability:

\[
A_{\text{joint}}=0.999\times 0.999=0.998001
\]

roughly **99.8001%** for a path requiring both under this simplified model.

This is not a production prediction: failures may be correlated, retries/fallbacks exist, and SLAs are rarely independent.

The lesson is **keep secondary dependencies off the critical write path unless business rules mandate them**:

~~~text
CreateOrder:
  commit source -> return success
  index async
~~~

This protects the critical path better while requiring management of indexing lag.

## 28. Blast Radius and Fallbacks

Redis going down can send every cache miss straight to MongoDB, overloading the source. Search going down can cause API threads to retry endlessly, exhausting pools and connections.

Put in place:

- Timeouts and deadline propagation.
- Bounded retries, backoff, and jitter.
- Circuit breakers and bulkhead isolation.
- Rate limiting and load shedding.
- Cache stampede prevention.
- Degraded modes / fallbacks.
- Queues/backpressure so CDC never overloads the source.

Adding technology without failure isolation can **turn a secondary outage into a primary business outage**.

## 29. Observability for the New Data Path

| Metric | Question Answered |
|---|---|
| Search p95/p99 | Does UX meet targets? |
| Indexing lag p99 | How stale is the data? |
| Changelog/outbox backlog | Is it stuck or unable to catch up? |
| Dead-letter count | Which events are failing? |
| Source/index version mismatch | Is data drifting? |
| Delete propagation lag | Are deletes taking effect? |
| Heap/CPU/IO/disk watermark | Is the cluster nearing saturation? |
| Cache hit/miss ratio | Is the cache paying off? |
| Fallback rate | Is the new dependency unstable? |
| Replica health/recovery time | Do failovers/rebuilds meet SLOs? |
| Cost per indexed event/query | Does unit economics hold? |

Never put high-cardinality identifiers like `orderId` into metric labels. Use controlled logs/tracing, sampling, or aggregated metrics.

**Adding alerts also introduces ongoing tuning to prevent alert fatigue** plus writing runbooks so on-call responders know how to act.

## 30. Integration Tests Must Cover Failure Histories

Key scenarios:

~~~text
Primary DB commits, index fails.
Event v12 arrives before v11.
DELETE arrives before stale UPDATE.
Consumer crashes after apply before checkpoint.
Snapshot restored with missing changelog segment.
Reindex running alongside live writes.
One node drops during peak traffic.
Network partition between source and index.
~~~

Test:

- Contracts and schema versions.
- Idempotency, ordering, and conflict handling.
- Failure injection.
- Backfills/reindexing and partial successes.
- Restore drills.
- Load/soak tests.
- Authorization and deletion propagation.

Never declare "production-ready" just because happy-path integration tests are green.

## 31. Reconciliation Is Real Operational Work

An index can drift from the source due to missing events, mapping mismatches, consumer crashes, or out-of-order updates.

A reconciliation job:

~~~text
Select batch of order IDs/versions from source.
Read IDs/versions from search.
Compare missing, stale, and extra records.
Idempotently reindex/repair differences.
Emit metrics and audit logs.
~~~

If the source and index lack a shared version/identity field, proving which record needs repair is hard.

Reconciliation can impose heavy load on the source, so enforce **partition/range slicing, throttling, and checkpoints**. If automated recovery fails after a multi-day pipeline outage, support and incident costs can dwarf node rental bills.

## 32. Backfills and Reindexing Are Resource-Intensive Phases

Suppose 200 million orders must be indexed before a feature launches.

Process:

1. Select a source snapshot/change cursor.
2. Scan in rate-limited partitions.
3. Transform into the index schema.
4. Bulk write while checking partial failures.
5. Catch up changes occurring after the snapshot.
6. Verify records/versions, especially DELETEs.
7. Canary and cut over traffic.
8. Keep a rollback path if verification fails.

Never allow a backfill to overload the source serving live transactions.

When index mappings change, you may need to build **a new index alongside the old one**, demanding temporary storage and compute. That cost is easily missed when measuring only steady-state ingestion.

## 33. Upgrades and Dependency Management

A Java service integrating multiple stores may track:

~~~text
Java runtime
MongoDB driver
Search Java client
CDC connector
Broker client
Search engine server version
TLS/auth libraries
~~~

Upgrading one component can impact mappings, serialization, query DSLs, wire protocols, certificates, snapshots, and consumer schemas.

Account for:

- Compatibility tests in CI.
- Production-like staging.
- Rolling upgrades and rollbacks.
- Release monitoring.
- CVE patching windows.
- Ongoing maintenance and LTS boundaries.

An unmaintained technology introduces **security risk**; deferring upgrades does not make the cost vanish.

## 34. Security and Data Minimization

Every new store introduces its own endpoints, IAM, credentials, encryption, and auditing.

An order document might contain:

~~~json
{
  "orderId": "order-101",
  "tenantId": "shop-a",
  "status": "PAID",
  "shippingAddress": "...",
  "phone": "...",
  "internalNote": "..."
}
~~~

If the index only searches by ID, status, and timestamp, there is no need to copy sensitive fields:

~~~json
{
  "orderId": "order-101",
  "tenantId": "shop-a",
  "status": "PAID",
  "createdAt": "2026-11-14T09:00:00Z"
}
~~~

Data minimization reduces **storage, network transfer, incident exposure, and deletion scope**.

Never let search leak another tenant's documents because a query omitted a tenant filter. Access permissions must be enforced against trustworthy source/policy checks.

## 35. Compliance Across Multiple Data Copies

Meeting encryption/audit controls in MongoDB does not mean a new search cluster inherits those controls automatically.

Verify:

- Data classification and data residency.
- Encryption at rest and in transit.
- Tenant-scoped RBAC/ACLs.
- Secret rotation and least privilege.
- Audit logs and export controls.
- Retention, backups, and data erasure.
- Subprocessor/vendor agreements if applicable.
- Security incident response procedures.

**Multiplying copies of sensitive data increases governance cost**, even when raw byte size seems modest.

## 36. Cost Attribution and Monthly Reporting

Where the platform supports cost tags:

~~~yaml
application: orders
environment: production
component: search-index
owner: order-platform
costCenter: commerce
~~~

Track:

- Compute vs. storage vs. network vs. backup.
- Cost per query / per indexed event.
- Data growth.
- Idle vs. peak utilization.
- Spikes during reindexing/restores.
- Anomalies and budget alerts.
- Cost to serve a tenant/workload, where meaningfully measurable.

Never divide the whole account bill evenly to declare an engine cheap; allocate incremental costs rigorously.

## 37. Three-Year TCO Example: Option A vs. Option B

The figures below are **illustrative educational assumptions**, not quotes from any cloud provider.

**Option A:** optimize MongoDB (indexes, pagination, compact read model in the same engine).

**Option B:** keep MongoDB and add a dedicated search cluster plus outbox/CDC, monitoring, HA, backups, and on-call.

Comparison horizon: 36 months, assumed fully loaded engineering rate of 50 USD/hour.

### Initial Costs for Option B

| Item | Hours | Rate/hour | Cost |
|---|---:|---:|---:|
| Investigation, architecture, PoC | 100 | 50 USD | 5,000 USD |
| Outbox/CDC and integration | 240 | 50 USD | 12,000 USD |
| Security, DR, runbooks | 80 | 50 USD | 4,000 USD |
| Migration/backfill | 120 | 50 USD | 6,000 USD |
| **Total** | **540** | | **27,000 USD** |

### Recurring Costs for Option B

| Item | USD/month |
|---|---:|
| Compute/storage | 1,600 |
| Backup/network | 400 |
| Observability/license/support | 300 |
| Ops: 28 hours × 50 USD | 1,400 |
| Expected incident work: 6 hours × 50 USD | 300 |
| **Total** | **4,000** |

\[
\mathrm{TCO}_{B,\text{base}}
=27\,000+36\times 4\,000=171\,000\ \mathrm{USD}
\]

Applying a **15% scenario reserve** on top of base (a budget buffer only, not yet incurred spend):

\[
171\,000\times 1.15=196\,650\ \mathrm{USD}
\]

Assume Option A has:

~~~text
Setup: 8,000 USD.
Monthly incremental cost: 1,700 USD.
~~~

\[
\mathrm{TCO}_{A}=8\,000+36\times 1\,700
=69\,200\ \mathrm{USD}
\]

Difference between Option B (with scenario reserve) and Option A (base):

\[
196\,650-69\,200=127\,450\ \mathrm{USD}
\]

**127,450 USD is neither "expensive" nor "cheap" on its own.** It is the modeled incremental cost to weigh against value, risk, and benefits across both options—noting clearly that Option A has not applied the same reserve.

Do not add a second "incident work" buffer on top if 300 USD/month already represents the same cost; define risk reserves cleanly to avoid double counting.

## 38. Business Value and Break-Even

Suppose Option B is projected to generate **210,000 USD in incremental value** over Option A across three years, based on an unvalidated hypothesis.

\[
\operatorname{NetBenefit}_{B-A}
\approx 210\,000-127\,450
=82\,550\ \mathrm{USD}
\]

This is only meaningful if:

- Value is **incremental over Option A**, not total search-feature revenue.
- Figures are validated via experiments, usage data, or cost avoidance.
- Conversion gains and productivity gains are not double-counted.
- Downtime and data-issue risks are factored in.
- Growth, pricing, and benefit timing are modeled realistically.

Express break-even as **measurable thresholds**, such as how much conversion lift or query workload makes Option B outperform Option A.

If Option B only pays off under overly optimistic assumptions, reconsider the choice or run a pilot to narrow uncertainty.

## 39. Discounted Cash Flows and NPV

For multi-year decisions, you can use:

\[
\operatorname{NPV}
=-C_0+\sum_{t=1}^{T}
\frac{B_t-C_t}{(1+r)^t}
\]

Where \(C_0\) is setup cost, \(B_t\) is incremental benefit in period \(t\), \(C_t\) is cost in period \(t\), and \(r\) is the discount rate **in the same time unit**.

If modeling monthly periods, convert annual rates to monthly rates using consistent financial conventions.

Do not treat NPV as exact to the last dollar when assumptions around adoption, cloud pricing, staffing, and growth remain highly uncertain.

## 40. Sensitivity Analysis and Three Scenarios

| Variable | Optimistic | Base | Pessimistic |
|---|---|---|---|
| Data growth | Slow | On forecast | Doubled |
| Index overhead | Low | Per benchmark | Surges |
| Ops hours | Low | Normal | Frequent incidents |
| Reindex frequency | Rare | Periodic | Continuous |
| Business adoption | High | Projected | Low |
| Query SLO | Healthy headroom | Barely met | Missed |

Identify which variables swing TCO the most and **design the PoC to reduce that uncertainty**.

For instance, if index size dominates cost, prioritize benchmarking real data and real mappings. If staffing/operations dominate, test operational tasks and verify on-call readiness.

## 41. Downtime and Data-Corruption Risk

A simple quantification model:

\[
\operatorname{ExpectedLoss}
=\sum_i P_i\times I_i
\]

where \(P_i\) is the probability of incident type \(i\) and \(I_i\) is the impact magnitude.

Common risks:

- Search outage lowers conversion.
- Stale index displays wrong order statuses.
- Unpropagated DELETE leaks removed data.
- Backfill slows down CreateOrder.
- Vendor outages or pricing hikes.
- Failure to restore within RTO.

Probability estimates often lack historical data and remain assumptions. Requirements like **zero cross-tenant data leakage** are hard constraints—never "offset" by high performance scores or small expected loss numbers.

## 42. Hard Gates Before Weighted Scoring

Separate criteria clearly:

**Hard gates:**

- Data residency/compliance.
- Authorization and tenant isolation.
- Minimum recoverability.
- Business correctness.
- Mandatory security support and ownership.

**Optimization criteria:**

- Latency and throughput.
- Developer ergonomics.
- Specialized features.
- TCO and portability.

A technology with stellar p99 latency that fails data residency **is disqualified**, regardless of a high total score.

## 43. Weighted Decision Matrix

Once hard gates pass:

| Criterion | Example Weight | A: Optimize Current | B: New Store |
|---|---:|---:|---:|
| Query SLO | 25% | 3/5 | 5/5 |
| Specialized features | 20% | 2/5 | 5/5 |
| Incremental TCO | 20% | 5/5 | 2/5 |
| Ops readiness | 15% | 5/5 | 2/5 |
| Recovery/consistency | 10% | 4/5 | 3/5 |
| Exit/portability | 10% | 4/5 | 2/5 |

Scores and weights are illustrative only. They clarify trade-offs rather than replacing benchmarks and risk reviews.

If Ops readiness scores low, you may improve it via hiring or training; **those improvement costs must enter the TCO**.

## 44. Compare at Least Two Alternatives

Typical alternatives:

1. Optimize queries/indexes/partitions in the existing engine.
2. Build a read model inside the same database engine.
3. Add a cache with TTL/invalidation.
4. Add a dedicated search/index engine.
5. Redesign schemas/shard keys and query patterns.
6. Use a managed feature or managed specialized service.
7. Adjust UX, filter scopes, or precomputation.

Benchmark on **the exact same dataset/workload** and correctness bar. Never pit a finely tuned Option B against an Option A missing obvious indexes.

## 45. When Does a Redis Cache Pay Off?

Redis fits well when:

- Repeated read traffic is high and cache hit ratio is meaningful.
- Data is cacheable and tolerates TTL/staleness.
- Controlled fallbacks exist if Redis goes down.
- The cache is never used as authoritative state requiring strong consistency.

Hidden costs:

- Cache invalidation.
- Cold-start warming.
- Eviction and hot keys.
- Memory headroom.
- Cache stampedes upon TTL expiration.
- Extra network hops.
- Data duplication and encryption/ACLs.

If you are only caching an infrequent query, operational cost can easily exceed resource savings.

## 46. When Does a Dedicated Search Engine Pay Off?

Typically justified when:

- Full-text search, ranking, stemming, facets, or autocomplete are required.
- Diverse query shapes fail SLOs on the transactional source.
- Product value from search is proven.
- An eventual read model or justified consistency workaround is acceptable.

Specific costs:

- Index mappings and shard/replica sizing.
- Search relevancy testing.
- Index rebuilds and shadow aliases.
- CDC, ordering, and DELETE handling.
- Heap/disk pressure and segment merges.
- Query client/DSL lock-in.

If queries mostly filter by **tenantId + status + createdAt**, a MongoDB compound index may be cheaper and far simpler to run.

## 47. When Does Cassandra / a Wide-Column Store Fit?

Workloads with massive time-series events, heavy writes, and predictable partition-key lookups can fit Cassandra well.

However, operational costs include:

- Query-driven data modeling.
- Partition/bucket design.
- Repairs, compaction, and tombstones.
- Consistency levels and LWT semantics.
- Multi-datacenter replication.
- Query constraints and intentional data duplication.
- Dedicated on-call expertise.

Do not adopt Cassandra merely for "fast writes" if actual volume is modest or the team frequently needs ad-hoc joins and cross-partition queries.

## 48. Graph and Vector Stores Carry Their Own TCO

Graph stores:

- Edge/node synchronization.
- Traversal planning and high-degree ("supernode") handling.
- Relationship deletion and uniqueness.
- Capacity sizing and query diagnostics.

Vector stores:

- Embedding generation/inference costs.
- Re-embedding whenever models change.
- ANN recall vs. latency trade-offs.
- Index lifecycles and rebuilds.
- Metadata filtering and tenant isolation.
- Erasure of personal data and corresponding embeddings.

**Model inference or graph materialization costs can surpass the storage bill.** Evaluate the entire pipeline, not merely price per GB inside the engine.

## 49. The TCO of Organizational Complexity

An organization might adopt:

~~~text
MongoDB for orders.
Redis for cache.
Cassandra for events.
Search engine for search.
Vector store for recommendations.
Graph store for relationships.
~~~

Each individual pick may seem logical, yet combined they create:

- Multiple IAM/security models.
- Multiple backup and restore playbooks.
- Multiple client libraries/drivers.
- Multiple upgrade tracks.
- Multiple connectors and change schemas.
- Multiple billing/vendor support contracts.

This is **technology sprawl**. Fewer technologies is not always better, yet any store serving a narrow slice must deliver enough value to outweigh added organizational complexity.

## 50. Architecture Decision Record (ADR)

An ADR can follow this structure:

~~~markdown
# ADR-012: Add a Search Store for Orders

## Context
- Query problems and baseline p99
- Data volume, retention, and forecast
- Business requirements

## Options Considered
- A: Optimize MongoDB
- B: MongoDB + Search
- C: Redis cache / read model

## Hard Constraints
- Tenant isolation, privacy, RTO/RPO
- Freshness, correctness, authorization

## Evidence
- Query plans, benchmarks, PoC
- Backfill/rebuild and failure tests
- 36-month incremental TCO

## Decision
- Selected option and rationale
- Rejected options and rationale

## Consequences and Ownership
- Source of truth, on-call, SLOs
- CDC, deletes, reconciliation
- Rollback/exit plan, review date
~~~

An ADR is not technology marketing—it is **a record documenting assumptions, evidence, and accepted trade-offs**.

## 51. A Proof of Concept Must Measure More Than Query Speed

A useful PoC should measure:

1. Query p50/p95/p99 on realistic data shapes.
2. Throughput at peak and projected growth.
3. Ingest/index lag for create/update/delete.
4. Physical index size, CPU, RAM, I/O, and network.
5. Backfill and reindex duration.
6. Failover during node loss.
7. Consumer restarts, redeliveries, and out-of-order events.
8. Restore/rebuild against RTO.
9. Cost per indexed event and per query.
10. Whether on-call can diagnose simulated failures independently.

A one-hour PoC cannot measure GC/compaction overhead, rolling upgrades, long retention, or degraded-cluster costs. Run **soak tests** whenever those risks matter.

## 52. Controlled Pilot and Rollout

~~~mermaid
flowchart TD
    A["Measure baseline & requirements"] --> B["PoC with representative data"]
    B --> C["TCO + Ops/Security review"]
    C --> D["Shadow indexing"]
    D --> E["Reconciliation + fault tests"]
    E --> F["Canary slice of read traffic"]
    F --> G["Compare SLOs, cost, correctness"]
    G --> H{"Pass gates?"}
    H -->|"Yes"| I["Ramp up traffic gradually"]
    H -->|"No"| J["Rollback / redesign"]
~~~

During **shadow indexing**, the new store ingests data without yet deciding user-visible results. You can compare records, revisions, DELETE propagation, and latency against the source.

Ramp traffic only after verifying correctness and recoverability—never based on query p99 alone.

## 53. Rollback Is More Than a Feature Flag

Switching read traffic back may rely on a feature flag, yet post-rollback still leaves:

- In-flight outbox/CDC events still being emitted.
- Ingestion and backfill jobs.
- Billed nodes, volumes, and snapshots.
- Credentials and network policies.
- Monitoring, alerts, and on-call noise.
- Indexed data needing policy-compliant purging.
- New source indexes or schema changes.

Rollback plan:

1. Safely switch traffic back to source/fallback.
2. Pause the pipeline in a controlled manner.
3. Verify primary business paths are unaffected.
4. Retain state briefly for investigation if needed, or proceed to decommission.
5. Purge data and revoke secrets per procedure.
6. Confirm billing stops.

Never delete a cluster assuming it is "just a cache" without verifying it holds no authoritative data.

## 54. An Exit Plan Should Exist from Day One

A technology may need to be retired due to price hikes, skill gaps, unmet workload forecasts, or vendor support changes.

An exit plan should specify:

- Whether the authoritative source remains complete for rebuilding.
- Available export/backup formats and portability.
- Sufficient business-level API abstractions.
- Ability to run two read models in parallel for comparison.
- Cutover, rollback, and verification steps.
- Deletion, retention, and credential revocation.
- How connectors are removed and billing terminated.

**Lock-in does not come solely from vendors.** Query DSLs, data models, team skills, and bespoke pipelines also create switching costs.

## 55. Right-Sized Abstractions Reduce Exit Cost

An overly generic interface:

~~~java
interface Database {
    Object execute(String arbitraryQuery);
}
~~~

hides crucial differences in transactions, consistency, routing, and query semantics.

Modeling business intent works better:

~~~java
public interface OrderSearch {
    SearchPage searchOrders(
        OrderSearchCriteria criteria,
        SearchCursor cursor
    );
}

public interface OrderRepository {
    Order findAuthoritativeById(
        TenantId tenantId,
        OrderId orderId
    );
}
~~~

These two interfaces separate **the search read model** from **the transactional data source**. If you swap search engines, a new adapter can keep the business API intact while freshness and consistency contracts are re-verified.

## 56. Data and Artifacts to Bring into Design Review

| Input | Source | Approver |
|---|---|---|
| Workload QPS/peak | Production metrics | Backend |
| Query shapes/plans | Slow queries / explain | DBA |
| Dataset/retention | Data profiling | Data owner |
| Index bytes/CPU | Benchmarks | Platform |
| Cloud pricing | Verified billing/quotes | FinOps |
| Setup/ops hours | Task estimates/on-call | Engineering lead |
| Security gates | Threat model/review | Security |
| DR/RPO/RTO | Recovery tests | SRE |
| Value assumptions | Product experiments | Product |
| Exit/decommission | ADR/runbooks | Architecture |

Every assumption should cite **units, source, confidence level, owner, and review date**. Never use region-less pricing or laptop benchmarks to lock down production cost estimates.

## 57. When Should You **Hold Off** on Adding a Technology?

- Current baseline metrics and query plans have not been measured.
- Apparent gains come only from a tiny demo.
- No owner or on-call rotation is defined.
- Data authority and DELETE paths remain unclear.
- No method exists to rebuild within RTO.
- Security or data residency requirements fail.
- TCO rises sharply while business value remains unproven.
- The PoC skipped failure and restore tests.
- Optimizing the current engine is visibly much cheaper.

**"Not adding yet" can be a strong decision**, especially paired with clear revisit triggers such as hitting a QPS threshold or a confirmed product requirement the current engine cannot meet.

## 58. When Should You Accept the Additional Cost?

- The workload has genuinely specialized needs backed by benchmarks.
- Incremental business benefit is measurable.
- The current system misses SLOs even after reasonable optimization.
- Source of truth, replay/rebuild, and consistency contracts are defined.
- Security and DR pass all hard requirements.
- Clear operators and on-call coverage exist.
- Incremental TCO and scenario ranges stay acceptable.
- Pilot, rollback, and exit plans are ready.

Good decisions do not minimize **the number of databases** or maximize **single-query speed**—they optimize the whole system around goals, constraints, and real operational capacity.

## 59. Common Misconceptions

| Misconception | Why It Is Wrong | Sounder Reasoning |
|---|---|---|
| "One $100/month node is enough." | Misses HA, backups, network, staging | Model production topology TCO |
| "Open-source means free." | Ops, support, and patching still cost money | License + infrastructure + people |
| "Managed means no SRE work needed." | App, queries, and data semantics remain team-owned | Shared responsibility |
| "Replicas multiply write throughput." | Writes still coordinate via primary/quorum per engine | Benchmark reads/writes separately |
| "Payload bytes equal required storage." | Indexes, replicas, logs, overhead, headroom | Capacity model and testing |
| "A fast single-query PoC is enough." | Misses real data, failures, and recovery | Representative PoC |
| "A dual-write Java method is atomic." | Two independent commits | Outbox / transaction boundaries |
| "Event buses never duplicate deliveries." | Retries and redeliveries happen | Idempotent consumers |
| "Search can be rebuilt, so no DR is needed." | Rebuilding may exceed RTO | Test recovery durations |
| "Source DELETE means search deleted it too." | Lag, missed events, stale updates | Tombstones / version guards |
| "The cloud bill is the entire TCO." | On-call, dev work, security, migrations | Incremental lifecycle costs |
| "All MongoDB cost belongs to the search project." | MongoDB exists in the baseline too | Differential TCO |
| "Redis always cuts costs." | Invalidation and fallback can be costly | Hit ratio and stampede risk |
| "Data copies mean multiple sources of truth." | Authority follows write ownership | Explicit authority / projections |
| "Lowering p99 is sufficient." | May increase corruption or cost | SLO + correctness + TCO |
| "With zero incidents, on-call costs zero." | Training, drills, and readiness cost time | Recurring ops cost |
| "Current price × 36 is an exact forecast." | Growth, pricing, and risks shift | Sensitivity / scenarios |
| "Two 99.9% systems keep API at 99.9%." | Requiring both multiplies failure paths | Dependency modeling |
| "Optimizing the source DB costs nothing." | Engineering time still exists | Price Option A honestly |
| "A feature flag equals a full rollback." | Pipelines, data, secrets, billing linger | Complete rollback plan |
| "An ADR just records the winner." | Loses assumptions and rejected options | Evidence and decision triggers |
| "Lock-in is only about vendors." | Query DSLs, schemas, skills bind too | Exit / portability |
| "A high total score offsets a security gap." | Hard gates are non-negotiable | Filter before scoring |

## 60. Practice Exercises

### Exercise 1 — Diagnose Before Adding a Database

The Search API p99 is 2.4 seconds while 92% of other endpoints meet their SLOs. List five measurements or checks to perform before concluding a search engine is necessary.

### Exercise 2 — Incremental Cost

MongoDB currently costs 5,000 USD/month under every option. Option A optimizes indexes for an extra 700 USD/month. Option B adds search at 2,500 USD/month and increases MongoDB spend by 300 USD/month. Calculate the monthly recurring cost difference (B − A) and explain why you do not attribute all 5,000 USD solely to B.

### Exercise 3 — TCO

Setup: 200 hours × 60 USD/hour; infra: 1,000 USD/month; ops: 20 hours/month × 60 USD/hour; horizon: 24 months. Calculate TCO and distinguish cash outlay from allocated engineering capacity.

### Exercise 4 — Capacity Model

2 million events/day, 1 KB/event, 45-day retention, 50% index overhead, replication factor 3, headroom multiplier 1.25. Estimate capacity in decimal GB and list uncounted overheads.

### Exercise 5 — Headroom

Size after replica and index overhead is 600 GB. Calculate capacity using a 1.3 multiplier versus a 70% target disk utilization cap. Explain the difference.

### Exercise 6 — Correctness and Search Freshness

Product requires newly created orders to be searchable within 1 second, while CDC lag p99 is 5 seconds. Propose options and the cost of each.

### Exercise 7 — Out-of-Order DELETE

The source deleted `order-101` at rev 12; the consumer receives Delete rev 12 followed by Update rev 11. Design a guard preventing resurrection and state where revision metadata is stored.

### Exercise 8 — Transactional Outbox

A service writes to MongoDB then crashes before indexing. Design an outbox/CDC pipeline, relay retries, idempotent consumer, and backlog dashboard; list components adding cost.

### Exercise 9 — Backfilling 200 Million Records

Design snapshot cursors, rate limiting, live event catch-up, reconciliation, canarying, and rollback without pushing `CreateOrder` past its SLO.

### Exercise 10 — Cache Hit Ratio

An API serves 100,000 reads/minute with an expected 85% cache hit ratio. Estimate avoided source reads under an ideal model and list factors that could yield worse results.

### Exercise 11 — Redis Outage

When Redis loses connectivity, all requests fall back to MongoDB. Design circuit breakers, TTL jitter, request coalescing, and load shedding to prevent cascading outages.

### Exercise 12 — Managed vs. Self-Hosted

Managed costs 2,000 USD/month and saves 30 ops hours; self-hosted costs 1,100 USD/month and requires 30 extra hours at 60 USD/hour. Perform a simple comparison and list non-monetary risks.

### Exercise 13 — On-Call Readiness

Backend wants to add Cassandra, while the platform team has zero Cassandra experience. Write a training, support, repair drill, runbook, and go-live gate plan.

### Exercise 14 — RTO

A search index rebuild takes 10 hours, while the business SLO allows only 2 hours of downtime. Propose snapshot/restore, parallel rebuild, or degraded modes along with costs.

### Exercise 15 — Availability

Two independent 99.9% dependencies are both required in a single request. Compute the joint availability model and explain the assumption's limitations.

### Exercise 16 — Security

A team wants to index the full order document including phone numbers and street addresses. Design data minimization, tenant isolation, encryption, access auditing, and deletion policies.

### Exercise 17 — Network Costs

Draw a traffic matrix covering source, CDC, broker, search primary, replicas, backups, and app clients. Distinguish logical data size from physical network traffic.

### Exercise 18 — Opportunity Cost

Three engineers spend six weeks integrating search instead of building a revenue-generating feature. Show how to present opportunity cost without double-counting salaries.

### Exercise 19 — Sensitivity Analysis

Build three scenarios varying storage/index overhead, growth, incidents, and adoption; identify the variable driving the largest TCO swing and the test required to bound it.

### Exercise 20 — ADR

Write an ADR comparing MongoDB indexes, Redis cache, and a new search engine; include hard gates, workload, incremental TCO, risks, decision, owner, review date, and exit plan.

### Exercise 21 — Vector Store

The team proposes a vector DB for recommendations without measuring recall/latency, embedding costs, or re-embedding effort. Design a PoC and cost model.

### Exercise 22 — Reindexing

A new search mapping requires building a parallel index while disk space barely fits the old index. Design temporary capacity provisioning, backfill, version checks, cutover, and cleanup.

### Exercise 23 — Tenant Fairness

A single tenant generates 70% of indexing writes. Design rate limits, resource isolation, budget attribution, and protections for smaller tenants.

### Exercise 24 — Reconciliation

The source holds 1 million records; the index is missing 500 and still holds 30 DELETEd records. Design reconciliation, idempotent repair, and source load throttling.

### Exercise 25 — Rollback

After three months, the search engine misses requirements. Write a plan to return traffic to MongoDB, stop the pipeline, erase data, revoke secrets, shut down billing, and update the ADR.

### Exercise 26 — Business Value

Option B adds 120,000 USD in incremental TCO over three years; product estimates 180,000 USD in value. What evidence will you require before approving?

### Exercise 27 — Fault Injection

Create a test plan for source outage, CDC crash, out-of-order DELETE, search disk full, reindexing during live traffic, and backup restore. Specify invariants, metrics, and rollback triggers.

### Exercise 28 — Comprehensive Design Review

A system runs MongoDB, Redis, and an object store; the team wants to add a search cluster and a message broker solely to serve 5% of read traffic. Prepare a proposal covering:

1. Baseline and alternatives.
2. Data model and source authority.
3. Query SLOs, freshness, and security.
4. Integration/CDC/outbox/inbox.
5. Capacity, replication, network, and backups.
6. 36-month TCO across three scenarios.
7. Business benefit and hard constraints.
8. On-call, runbooks, and restore drills.
9. PoC/pilot/canary/rollback gates.
10. Exit plan and revisit date.

Do not answer solely with **search node rental prices**: the hard part lies in **moving data into and out of the new technology, recoverability, and who owns things when incidents happen**.

---

**Conclusion:** Adding a storage technology to a NoSQL architecture is a **product, engineering, and operational** decision—not simply picking the engine with the best benchmark. Compare **incremental TCO** across alternatives under identical workloads and SLOs, accounting fully for **setup, replication, index/storage overhead, networking, staffing/on-call, security, CDC/outbox, migrations/reindexing, backup/DR, risk, and exit**. Every new data copy needs explicit **source of truth, freshness, idempotency, access control, delete propagation, and reconciliation**. A sound decision rests on **workload evidence, hard gates, an ADR, multi-scenario TCO, a pilot, runbooks, a rollback plan, and a scheduled review date**. Add a new technology only when **its measurable value exceeds incremental cost**, risks are bounded, and the team can genuinely operate and recover it safely throughout its lifecycle.
