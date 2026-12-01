# Identifying Data to Protect and RPO/RTO Requirements

## 1. Why Must You Identify Data Before Choosing a Backup Tool?

A ticketing application uses multiple components:

~~~text
                 +--> MongoDB: booking orders
                 |
Java API --------+--> Redis: session, quota, idempotency
                 |
                 +--> Kafka: payment events
                 |
                 +--> Elasticsearch: search
                 |
                 +--> Object storage: PDF tickets
~~~

After a faulty deployment, MongoDB data is accidentally deleted. The operations team finds the latest snapshot, restores the collection, and announces that the database has been "recovered successfully." However, new orders placed after the snapshot disappear; Redis still holds old idempotency keys; Elasticsearch has already updated newer statuses; PDF tickets for some transactions no longer have matching reference records; and a worker might send confirmation emails a second time.

In this situation, recovering **one database** is different from recovering **a business workflow**. Without accurately identifying which data assets need protection, which dependencies must be restored together, and how much data loss or downtime the business can tolerate, it is very difficult to choose the right backup strategy.

The lesson **"Identifying Data to Protect and RPO/RTO Requirements"** belongs to the **Backup and Recovery** chapter in the **NoSQL Database** module. This is the foundational step before discussing snapshots, point-in-time recovery, incremental backups, restore automation, or disaster recovery.

**Core idea:** start from business consequences and authoritative data boundaries; only then define RPO/RTO levels, failure scenarios, and verifiable backup/recovery mechanisms.

### Learning Objectives

After this lesson, you can:

1. Inventory data to protect by service, tenant, region, and authoritative source.
2. Distinguish primary authoritative data, derived data, caches, logs, CDC, snapshots, and metadata required for recovery.
3. Accurately interpret **Recovery Point Objective (RPO)** and **Recovery Time Objective (RTO)**.
4. Define RPO/RTO per **failure scenario**, rather than assigning a single number to every type of failure.
5. Calculate data-loss bounds from recovery point, replication lag, backup interval, and log continuity.
6. Estimate total RTO from incident detection to when the business serves requests again, including verification and cutover.
7. Design consistent snapshot/restore boundaries when data spans multiple collections, shards, or systems.
8. Distinguish high availability, replication, backup, PITR, and archival retention.
9. Plan according to the characteristics of MongoDB, Cassandra, DynamoDB, Redis, and Elasticsearch/OpenSearch.
10. Build evidence through restore drills, metrics, runbooks, and acceptance criteria.

---

## 2. What Are RPO and RTO?

### 2.1. RPO — How Much Data Loss Is Acceptable?

**RPO (Recovery Point Objective)** is the target for how far back in time the recoverable data state may lag relative to the time of the incident, within a defined failure scenario.

Example:

~~~text
10:00  Backup snapshot
10:10  Customer A places order #101
10:20  Customer B places order #102
10:29  Storage is destroyed
10:40  Restore 10:00 snapshot
~~~

If only the 10:00 snapshot exists, the recovery point lags roughly **29 minutes** behind the incident; commits after 10:00 may be absent from the restored copy.

An organization that declares `RPO <= 5 minutes` while taking hourly snapshot backups with no log replay or supplementary mechanism **does not meet that objective** for a total loss of source data.

RPO is an **objective**, not proof that the live system actually achieves it. You must distinguish:

- **Target RPO:** the maximum acceptable level of data loss.
- **Actual recoverable point:** the latest timestamp/position that can be safely restored.
- **Observed data loss:** the difference between the committed state before the incident and the state after recovery, which may be uneven across shards or systems.

### 2.2. RTO — How Long Does It Take to Restore Service?

**RTO (Recovery Time Objective)** is the maximum target time to restore defined serving capability after an incident.

Example:

~~~text
10:29  Incident begins
10:34  Detection and confirmation
10:49  Select recovery point, provision new environment
11:45  Restore data files
12:10  Replay logs and rebuild indexes
12:24  Verify orders, payments, ACL
12:30  Switch traffic back
~~~

If the start time is measured from the incident at 10:29 and ends when the business actually serves traffic at 12:30, the recovery time is approximately **2 hours 1 minute**. You cannot count only the 56 minutes spent running the restore command.

### 2.3. RPO Is a Data Point; RTO Is Downtime Duration

~~~mermaid
flowchart LR
    RP["Recoverable point"] -->|"RPO gap"| F["Failure at T0"]
    F -->|"RTO duration"| S["Service restored at T1"]
~~~

RPO and RTO are **independent in meaning**, even though the technical mechanisms used to meet them are related.

### 2.4. The Two Objectives Can Differ Across Data Types

- Payments: very tight RPO, requiring strict reconciliation.
- Product catalog with another source of record: can be rebuilt and may tolerate a slight rollback.
- Search index: index loss can be tolerated and regenerated from source, though search RTO may still need to be short.
- Investigation logs: may tolerate a small log-loss gap per policy, but must be retained long enough for auditing.
- Sessions: users can log in again, unless the session holds uncommitted state.

### 2.5. Recovery Time Is Different from Recovery Point

A system can recover in 3 minutes while losing the last 1 hour of writes; or preserve all committed writes within its designed architecture while taking 8 hours to switch traffic. You cannot use a good RTO to conclude that RPO is good.

---

## 3. RPO/RTO Must Have a Clear Scope and Measurement Baseline

A statement like this is insufficient:

> "The database has a 15-minute RPO and a 1-hour RTO."

You must ask:

- Which database, which datasets, which tenant/region?
- For a node crash, operator error, or loss of an entire region?
- Which operations: point reads, order writes, invoice viewing, search?
- Does the clock start at **incident start**, incident detection, or recovery decision?
- Does "recovered" mean node running, API returning 200, or business logic accurate and meeting SLOs?
- Is degraded mode/read-only mode acceptable?
- Does it include schemas, indexes, encryption keys, ACLs, and dependencies?
- Is there a requirement to avoid restoring data that was deleted under policy?

### 3.1. A Measurable Statement

Example of a **proposed** objective, not a universal standard:

> "For a total loss of the primary database in one region, the ordering system must recover committed orders with a time-based data loss of no more than 5 minutes, and be able to accept new orders within 60 minutes from the start of the incident; indeterminate payment states must be reconciled before issuing tickets."

### 3.2. Distinguishing Objectives from Commitments

- **Objective:** desired limit approved by the business.
- **Architecture capability:** level achievable given the mechanisms in place.
- **Tested result:** result of the most recent drill.
- **Observed result:** actual outcome during an incident.
- **Contractual SLA:** if present, a commitment with its own scope and legal terms.

Do not automatically turn an RTO objective into a 100% guaranteed SLA.

### 3.3. RPO Does Not Mean "Lose Exactly N Minutes"

Saying `RPO 5 minutes` means **the maximum time-based data loss permitted by the objective**, not that you will always lose 5 minutes. Recovery may lose almost nothing, or lose more than the objective if backups/logs fail.

---

## 4. Identifying Which Data to Protect: Start from Business Workflows

Do not start with a server list, because a single business workflow can depend on multiple storage systems.

Example ordering workflow:

~~~mermaid
flowchart TD
    API["Order API"] --> O["Orders: authoritative NoSQL"]
    API --> I["Inventory reservation"]
    API --> P["Payment provider"]
    O --> OUT["Transactional outbox"]
    OUT --> K["Event stream / CDC"]
    K --> S["Search read model"]
    K --> A["Analytics"]
    API --> R["Redis session / idempotency"]
    O --> B["Object storage: invoices"]
    AUTH["IAM / KMS / TLS identities"] -. "Required to restore" .-> O
    CFG["Schema, indexes, IaC, config"] -. "Required to restore" .-> O
~~~

A useful inventory must link **data asset -> purpose -> storage location -> authoritative source -> dependencies -> recovery requirement**.

### 4.1. Walk Through the Customer Journey

List operations where missing data causes harm:

- Creating/modifying/canceling orders.
- Reserving inventory.
- Capturing payments and issuing refunds.
- Granting/revoking access permissions.
- Fulfilling deliveries and retrieving documents.
- Preserving audit history.
- Viewing order status.
- Searching and reporting.

### 4.2. Business Commit Boundaries

A system may consider an "order confirmed" only after the database writes and the payment provider reports success. If a snapshot captures only MongoDB without reconciling with the payment provider, recovery may produce a state where **payment was captured without an order**.

### 4.3. Deciding Whether Data Can Be Rebuilt

A search index can be rebuilt from authoritative Orders; however, if an event log contains unique information that Orders does not store, analytics/read models may **no longer be reproducible**.

### 4.4. Practical Rule

Data should only be classified as "rebuildable" if **the source for rebuilding still exists, has sufficient history, has the schema/code, has access permissions, and has the time/capacity to rebuild**.

---

## 5. Six Data Asset Groups Common in NoSQL

| Group | Examples | Protection Level to Evaluate |
|---|---|---|
| **Authoritative transactional data** | Orders, accounts, stock, entitlements | RPO/RTO are typically strict; consistency and reconciliation |
| **Reference/configuration data** | Catalog, price rules, feature flags | Needs versioning/rollback and effective timestamps |
| **Derived projections/indexes** | Search, recommendations, reporting views | Rebuildable if source and pipeline are complete |
| **Ephemeral/operational state** | Cache, rate limits, sessions | Some can be lost; some affect security/transactions |
| **Event/change history** | CDC, outbox, Kafka, audit logs | May be mandatory for replay and legal evidence |
| **Recovery dependencies** | Schema, index DDL, KMS key, IAM, secrets, backup manifest, IaC | Without these, data cannot be decrypted or service restored |

### 5.1. "Cache" Does Not Always Mean Expendable

Redis holding only derived product caches differs from Redis serving as the sole store for sessions, an idempotency ledger, distributed locks, or queues. Classify **by key namespace and semantics**, not by product name.

### 5.2. An Event Log Is Not Automatically a Backup

An event stream with limited retention, lacking a base snapshot, or missing required state changes is insufficient to rebuild authoritative state.

### 5.3. Backing Up Application Configuration Is Also Critical

Having data files without schema migrations, index definitions, collection validation rules, RBAC roles, and KMS keys may physically restore data while leaving the system **unable to serve correctly**.

### 5.4. Separate Business Assets from Infrastructure

Do not simply note "node-03 needs backup." A node may host multiple shards/replicas of different datasets, each with different owners and RPOs.

---

## 6. Building a Data Protection Inventory Table

Example:

| Asset | Authoritative Source | Rebuildable? | Loss Risk | Dependency |
|---|---|---|---|---|
| Orders | MongoDB Orders collection | No, unless from a fuller transaction source | Loss of ACKed orders | Payment, outbox |
| Inventory reservations | NoSQL reservation store | Partially reconcilable | Oversell/double release | Inventory authority |
| Customer consent | Account database | Cannot be inferred from cache | Privacy violation | Audit/change log |
| Search index | Elasticsearch | Yes, when Orders + CDC are complete | Search outage/stale results | Index mappings, backfill |
| Product cache | Redis | Yes, from catalog | Source load spike | TTL/warm-up |
| Idempotency records | Redis or DB | Not always | Duplicate payments/orders | Request IDs, TTL policy |
| Audit events | Immutable event store | No, if sole evidence | Loss of traceability | Retention, integrity |
| PDF invoices | Object storage | Conditionally | Missing official records | Template, source fields |
| Schema/IaC | Version-controlled deployment | Yes, if recoverable version exists | App fails to start | Artifact repository |
| Encryption keys | Managed KMS/HSM | Separate lifecycle, must not be lost | Cannot decrypt backups | IAM/key policy |

### 6.1. Fields to Include in a Real Inventory

- `assetId`, `businessOwner`, `technicalOwner`, `systemOfRecord`.
- Collection/table/keyspace/topic/bucket and region.
- Sensitivity and compliance constraints.
- Retention/deletion/legal hold policy.
- Data growth, logical/physical size.
- Change rate, peak mutations/s.
- Backup frequency, recoverable window, restore destination.
- RPO/RTO objectives per scenario.
- Verification oracle and last successful drill.
- Dependencies and data-consistency boundaries.
- Personnel authorized to approve restore/cutover.

### 6.2. Do Not Put PII in the Inventory

The inventory needs metadata to locate data; it should not contain copies of raw addresses, tokens, or health records.

### 6.3. An Owner Is Mandatory

If no one has the authority to verify whether recovered Orders are correct, a technically successful restore is unlikely to become a business recovery.

---

## 7. Primary Data vs. Derived Data: Concrete Examples

### 7.1. Authoritative Source

If `orders` is the authoritative source for order status, read models must **be governed or rebuilt** from Orders and committed change history.

### 7.2. Materialized View

`orders_by_customer` may store replicated data tailored to a query pattern. If the view is lost while the source + replay are complete, the logical RPO for business data may be near 0, **but the RTO to rebuild the view can still be several hours**.

### 7.3. Cache

Losing a derived cache does not necessarily lose Orders, but if the previous hit rate was 95%, the source may experience a sharp read-volume spike when the cache is empty. Application RTO must account for the cold-start phase.

### 7.4. Offline Client

A mobile app may hold unsynced offline changes. Server backups cannot recover writes that **never reached the server**. Explicitly state that RPO scope covers only writes that reached the acceptance/ACK point per contract.

### 7.5. External Provider

Payment providers, email gateways, and shipping partners are systems outside the database backup boundary. Recovery requires reconciling identifiers and outcomes, not merely replaying stored events.

---

## 8. Failure Types Determine Backup Strategy

| Failure | Data at Risk | Solutions/Tests to Consider |
|---|---|---|
| Single process crash | Unflushed/in-flight state | WAL/journal recovery, retries |
| Loss of one disk/node | Replica copy, local data | Failover, replica health, backup |
| Simultaneous multi-node failure | Quorum/replica groups | Off-cluster backups, alternate site |
| Loss of an Availability Zone | Multiple failure domains simultaneously | Multi-AZ redundancy |
| Loss of an entire region | Primary region and local backups | Cross-region recovery, DNS, IAM, keys |
| Operator runs wrong DELETE | Deleted data and replication may propagate it | PITR, logical recovery, approval |
| Application bug corrupts millions of rows | Logical corruption | Historical restore + data reconciliation |
| Ransomware/compromised credentials | Source and backups may be destroyed together | Immutable/offline copies, separation of duties |
| Replication propagates bad data | Replica is no longer a clean copy | Historical recovery points |
| Bad index mapping | Query/read model | Restore/reindex from source |
| Faulty schema migration | Structure + data compatibility | Schema versions, reversible migrations |
| CDC connector misses logs | Downstream projections become wrong | Replay horizon, resnapshot |
| Lost encryption key | Backups cannot be decrypted | Key custody/rotation/recovery |
| Accidental TTL expiration | Expired data physically deleted | PITR/restore if retention permits |
| Restoring an old backup | Deleted/expired data resurrected | Deletion ledger/revalidation |
| Cloud account locked | Storage exists but is inaccessible | Separate credentials, DR account |

### 8.1. RPO/RTO for Node Crash Differs from Region Loss

A multi-replica cluster can self-recover from a single node failure in tens of seconds without restoring a snapshot. However, losing an entire region may require provisioning a new cluster, switching DNS, restoring KMS/backups, and taking hours.

### 8.2. Replication Does Not Protect Against Logical Errors

If an application executes a bad delete and replication propagates that delete to all replicas, the latest copy is also wrong. You need **recoverable history**, not just multiple identical replicas.

### 8.3. Having a Backup Does Not Guarantee RTO

Having a good snapshot that takes 18 hours to download from archive and rebuild indexes does not meet a 1-hour RTO.

---

## 9. Target RPO: Determine from the Consequence of Lost Data

A Business Impact Analysis (BIA) should ask:

- If one confirmed order is lost, how much money/effort is lost?
- Can it be reconstructed from payment records or emails?
- Is it necessary to contact the user to reconfirm?
- Does losing a permission change create a security vulnerability?
- Is there a risk of **duplicate writes** when customers retry after restore?
- If 15 minutes of audit logs are lost, are any compliance obligations violated?
- Can reconciliation be automated, or is manual review required?
- Does the discrepancy grow linearly over time or systemically?

### 9.1. Illustrative Tiering Table

| Data/Workflow | Illustrative Target RPO | Explanation |
|---|---:|---|
| Confirmed payments | Near 0 or zero committed-state loss required | Loss or duplication creates financial risk |
| ACKed orders | 1 minute | Risk of losing orders promised to customers |
| User permission revocation | Near 0 and must fail closed | Restoring old permissions is a security incident |
| Catalog with ERP source | 30 minutes | Can be resynchronized if ERP remains intact |
| Search projection | Rebuild from source, no business facts lost | Search RTO must still be explicit |
| Derived recommendation cache | No primary-data RPO | Recompute, though warm-up capacity is needed |
| Audit logs | Per retention/compliance, can be very strict | Evidence cannot be easily reconstructed |

These values are a **design exercise**, not recommended baselines for every enterprise.

### 9.2. The Case of RPO = 0

A statement of "RPO = 0" must clarify its scope:

- Every transaction ACKed under which contract?
- Which failure domains are covered?
- Is replication synchronous/quorum or asynchronous?
- What about corruption and malicious deletes?
- Are backups/recovery logs stored in an independent location?
- Can cutover be verified not to lose acknowledged writes?

**An async replica can lag, so it is insufficient to assume RPO 0 upon loss of the primary region.** RPO 0 also does not prove immunity to logical errors replicated to all copies.

---

## 10. Target RTO: Define When the Business Is Operational Again

Not every application needs to return to **100% functionality** immediately.

### 10.1. Recovery Tiering

~~~text
Tier 0: Read critical data, block unsafe writes
Tier 1: Accept new transactions, synchronize with payment/inventory
Tier 2: Search, reporting, recommendations operational
Tier 3: Batch analytics and background jobs catch up
~~~

An RTO must specify **which serving milestone** applies:

- API health green?
- Order details readable?
- Able to accept new orders?
- Able to grant/revoke permissions?
- Search index complete?
- System meeting normal p99/throughput SLOs?
- All historical analytics restored?

### 10.2. RTO Can Be Split by Function

Example targets:

~~~text
Critical order lookup:          30 minutes
New order placement:            60 minutes
Search/recommendations:          4 hours
Batch analytics historical:     24 hours
~~~

### 10.3. RTO Does Not Start When the DBA Types a Command

If a commitment is measured from incident start, it must include detection, triage, decision, provisioning, transfer, validation, and traffic switch. The starting clock must be stated in the contract so RTO is not misleadingly reported as "clean."

### 10.4. Time Needed for Human Approval

A mistaken restore decision can destroy new data. Approval may be necessary, but that time must be budgeted into RTO and supported by on-call/runbook readiness so the target remains achievable.

---

## 11. Formulas for Estimating RPO from Backups and Logs

Suppose:

- Full/incremental snapshots create a recoverable point every \(T_b\) minutes.
- No log/PITR captures writes after the snapshot point.
- Failure occurs at any point within the cycle.

In an ideal model, the **worst-case time gap** can approach \(T_b\), excluding snapshot consistency, backup lag, and upload/verification delay.

### 11.1. Example: Backup Every 30 Minutes

~~~text
09:00 Snapshot recoverable
09:30 Snapshot recoverable
09:59 Source failure
~~~

If the 09:30 snapshot is the latest available, the recovery point gap is nearly 29 minutes. In practice it can be larger if the 09:30 copy has not finished copying/verifying and only 09:00 is available.

### 11.2. PITR Changes the Equation

With a baseline snapshot + a **continuous, durable stream of transaction/change logs**, replay can reach a recovery position close to the incident time, provided that:

- Logs contain all necessary information.
- There are no gaps or corruption.
- Backups and logs share a compatible lineage/cluster state.
- Consistency/commit cuts are well-defined.
- Logs reside in a surviving failure domain.
- The restore tooling supports recovery to a target time/position.

### 11.3. Replication Lag Affects Failover RPO

If region B receives asynchronous replication and lags behind A by 40 seconds, losing A may leave B without the final committed changes. Loss depends on the ACK contract and the data durably persisted at B, not just an "average lag" metric.

### 11.4. Log Retention Is Not Infinite

If connector/storage logs have already cleaned up the range needed for replay, you cannot assume PITR can still recover to every point in time. You must measure the actual recoverable window.

---

## 12. Estimating Data Loss Using Mutation Rate

Suppose an application writes an average of \(r\) **committed events/s**; the actual RPO gap is \(T\) seconds.

The approximate number of events at risk of loss is:

\[
N_{\text{at risk}}\approx rT.
\]

### 12.1. Example

~~~text
Committed orders:             500 orders/s
Recovery point gap:           90 s
~~~

\[
N\approx 500\times90=45\,000\text{ orders}.
\]

45,000 orders is a figure that can have major consequences even though "RPO is only 90 seconds."

### 12.2. Data Volume

If writes generate roughly 6 MiB/s of logical changed bytes:

\[
D_{\text{at risk}}\approx 6\times90=540\text{ MiB}.
\]

However, small byte counts do not guarantee small impact: **a single deleted admin permission that gets resurrected** can be far more severe than 540 MiB of unimportant logs.

### 12.3. Do Not Assume a Uniform Arrival Rate

An incident during peak hours may see 5,000 orders/s rather than 500. BIA must account for peak rates, especially if target RPO is an upper bound.

### 12.4. Event Count Does Not Equal Independent Transaction Count

One order workflow may emit multiple events, or one event may contain multiple operations. To measure business impact, choose the right unit: order/payment/reservation/permission change.

### 12.5. Distinguish ACKed vs. In-Flight

Data for which the client did not receive an ACK may still have committed on the source. During recovery, you must handle **unknown outcomes** and idempotency rather than counting only lost acknowledged transactions.

---

## 13. RTO Is the Sum of the Workflow Chain, Not Just Restore Speed

A model:

\[
T_{\text{recover}}
=
T_{\text{detect}}
+T_{\text{triage}}
+T_{\text{approve}}
+T_{\text{provision}}
+T_{\text{transfer}}
+T_{\text{restore}}
+T_{\text{replay}}
+T_{\text{validate}}
+T_{\text{cutover}}.
\]

This is a **simple sequential model**. Some steps may run in parallel, but dependencies and the critical path must be explicitly accounted for.

### 13.1. Example: 60-Minute RTO

| Phase | Estimate |
|---|---:|
| Detection and triage | 5 minutes |
| Recovery plan decision | 7 minutes |
| Environment/credentials/keys preparation | 8 minutes |
| Backup download and restore | 22 minutes |
| Log replay/metadata rebuild | 8 minutes |
| Data and consistency validation | 6 minutes |
| Cutover, warm-up, smoke test | 4 minutes |
| **Total** | **60 minutes** |

If any single phase slips by 20 minutes, the objective is no longer met even if the restore command itself runs very fast.

### 13.2. Validation Cannot Be Skipped

A database process reporting Ready while restored data diverges from the payment provider, lacks indexes, or lacks KMS access means the system **has not achieved business recovery**.

### 13.3. RTO Must Be Measured at Realistic Scale

Restoring 1 GiB in a test does not prove restoring 20 TiB will finish in the same timeframe. Throughput, network, parallelism, indexes, log replay, deduplication, and data checks all scale differently.

### 13.4. Warm-Up and Goodput

A service opening traffic with a cold cache that overloads the source may not yet meet RTO under business SLOs. Clearly define what throughput and error budget levels constitute "serving."

---

## 14. Calculating Data Transfer Time During Restore

Suppose you need to download \(S\) TiB of backup from object storage at **effective** throughput \(B\) MiB/s.

\[
T_{\text{transfer}}
\approx
\frac{S\times1024\times1024}{B}
\quad\text{seconds, with }S\text{ in TiB}.
\]

### 14.1. Example

A 2 TiB backup at 400 MiB/s effective throughput:

\[
T
=\frac{2\times1024\times1024}{400}
\approx5243\text{ s}
\approx87.4\text{ minutes}.
\]

**Data transfer alone already exceeds a 60-minute RTO**, before counting restore/replay/validation. If source/destination IOPS are throttled, actual bandwidth may be lower.

### 14.2. Compressed Data and Transfer Size

If a backup is well compressed, transferred bytes are smaller than logical storage, but decompression CPU and disk rewrite still must be accounted for. Do not estimate solely from filenames or uncompressed size without measuring.

### 14.3. Parallelism Has Limits

Increasing the number of streams does not automatically increase total throughput if network quotas, object-store limits, volume writes, or CPU are already saturated.

### 14.4. Cold/Archive Tiers Have Retrieval Delays

A low-cost, long-retention backup that takes hours to thaw from archive may suit retention/compliance, but not a short RTO.

---

## 15. High Availability, Replication, and Backup Do Not Replace Each Other

| Mechanism | Primary Goal | Does Not Solve on Its Own |
|---|---|---|
| **Replication** | Maintain serving copies and failover capability | Accidental deletes/bugs can replicate |
| **Quorum/consensus** | Coordinate write acknowledgments/roles per protocol | Clean historical data after logical corruption |
| **Automatic failover** | Reduce downtime when a member fails | RPO 0 if replication is asynchronous |
| **Snapshot backup** | Preserve a past recovery point | Capture writes occurring after the snapshot |
| **Incremental backup** | Reduce storage/copy volume for changes | Restore if baseline/chain is missing |
| **PITR** | Recover near a supported point/position | Log gaps or cross-system inconsistency |
| **Cross-region backup** | Survive regional loss | Immediate serving readiness |
| **Immutable/offline backup** | Reduce risk of backup tampering/deletion | Fast restore if retrieval is too slow |
| **Archive** | Retain long-term history or meet policy | Short RTO for hot data |
| **CDC/event replay** | Rebuild downstream/updates | Data beyond retention or missing history |

### 15.1. A Healthy Replica Is Not a Historical Recovery Point

If an application mistakenly writes `balance=0` and replication immediately propagates that write to all replicas, failover will not bring back the pre-error state.

### 15.2. A Created Backup Does Not Mean a Restorable Backup

You must verify files, manifests, chains, KMS access, version compatibility, network access, and actual restore tests.

### 15.3. HA and DR Are Two Different Goals

High availability for local failures may achieve an RTO of seconds or minutes. Disaster recovery for an entire region may require a longer RTO. The same service should have separate targets and designs for each.

---

## 16. Failure Domains: Backups Must Survive the Target Failure

A failure domain can be:

- Process/container.
- Host/VM.
- Disk or storage volume.
- Rack/AZ/datacenter.
- Region.
- Cloud account/subscription.
- IAM/KMS control plane.
- An administrator with permissions to delete both source and backup.

### 16.1. On-Node Backups Do Not Protect Against Node Loss

A `backup/` directory on the same source volume can help roll back minor application errors, but it offers no protection when the disk fails.

### 16.2. Multi-AZ Replicas Do Not Automatically Protect Against Account Compromise

If the same IAM principal has permission to delete all snapshots and backup repositories, one mistake or attack can wipe out every AZ.

### 16.3. Cross-Region Alone Is Not Enough

A backup stored in another region whose KMS key only exists in the lost region—or whose restore permissions depend on a locked account—can cause RTO to fail.

### 16.4. Principle of Multiple Independent Copies

A **3-2-1**-style strategy or variants with immutable/offline copies can serve as a starting point. More important than the raw count is that copies survive the **modeled failure domains**, have independent keys/identities, and are restore-tested.

---

## 17. Consistency of a Recovery Point: Not Just "Same Timestamp"

A distributed NoSQL system has multiple nodes/shards with ongoing writes.

~~~text
Shard A checkpoint: 10:00:00
Shard B checkpoint: 10:00:05
Shard C checkpoint: 09:59:53
~~~

Taking three arbitrary snapshots and combining them can cause a multi-shard transaction or workflow to recover only **partially**.

### 17.1. Crash-Consistent vs. Application-Consistent

- **Crash-consistent:** state equivalent to a sudden power loss, with appropriate log recovery.
- **Application-consistent:** includes additional coordination to ensure business invariants/transactions within a defined boundary.

Exact names and semantics depend on the engine and backup tool.

### 17.2. A Node-Consistent Snapshot Is Not Cluster-Consistent

A snapshot of a single replica may be valid for local recovery without covering all token ranges/shards or log positions.

### 17.3. Cluster-Wide Restore Requires a Consistent Cut

Some systems offer cluster-scoped point-in-time recovery; others require orchestrating snapshots + commit/log positions; others only support independent table/bucket restores.

### 17.4. Distributed Business Workflows

Even when a MongoDB data snapshot is consistent, an external payment provider or Kafka consumer may have advanced. Recovery requires a reconciliation protocol for cross-system operations.

### 17.5. Do Not Promise "All Systems at the Exact Same Time" Without a Mechanism

Close UTC timestamps do not automatically form an atomic transaction cut across MongoDB, Redis, Kafka, object storage, and a payment provider.

---

## 18. WAL, Oplog, CDC, and the Backup Log Chain

Suppose:

~~~text
Snapshot S at position L100
Log records L101 ... L200 available
Failure after L200
~~~

Recovery can proceed as:

1. Restore snapshot `S`.
2. Verify matching cluster lineage/schema.
3. Replay `L101..L200` **contiguously** per engine protocol.
4. Stop at the target commit point.
5. Verify correctness and cut over.

### 18.1. Log Continuity

If `L156` is missing and the engine requires it, you must not silently skip it and declare recovery up to `L200`. You must detect gaps, checksum errors, or sequence inconsistencies.

### 18.2. Backup Chain

Incremental snapshots may depend on a full baseline and intermediate delta segments. An incremental file marked "backup success" becomes unusable if the baseline is deleted or the decryption key is missing.

### 18.3. Oplog/CDC Retention

A connector offline beyond the source-log horizon may have to resnapshot. PITR backups and CDC streams have different mechanisms for retaining logs/positions; do not conflate them.

### 18.4. Commit Position Differs from Wall-Clock Time

A log/epoch/token/sequence position identifies engine state more accurately than wall-clock time in many situations. Do not manually parse opaque resume tokens to infer timestamps when the driver makes no such guarantee.

### 18.5. Version Compatibility

A backup created with a different engine version/schema may require a supported upgrade/restore path. Do not assume any snapshot works on any release.

---

## 19. Restoring Data Can "Resurrect" Deletes

A customer deletes personal data at 10:30. A backup was taken at 10:00. After a regional incident, the 10:00 snapshot is restored.

At that point, a document that should have been deleted at 10:30 can reappear.

### 19.1. RPO Describes Time Only, Not All Privacy/Security Requirements

If policy mandates that deleted data must not be served again, **restoring an older snapshot requires deletion reconciliation**.

### 19.2. Deletion Ledger

A mechanism can store minimal delete requests/versions reliably enough to reapply deletes that occurred after the snapshot, in accordance with sensitive-data policy. The ledger must be protected, free of unnecessary payload, and have its own recovery RPO/RTO.

### 19.3. Caches/Indexes Also Need Synchronization After Restore

An index built from an old snapshot may contain stale entities; it must be rebuilt or reconciled against the authoritative source and deletion events before opening traffic.

### 19.4. What If Deletion Logs Are Lost?

If delete history has passed its retention window, do not assume replay is sufficient. Authoritative reconciliation/quarantine and a dedicated handling procedure are required.

### 19.5. Legal Hold and Retention

Data deletion requirements, mandatory document retention, or legal holds vary by data type and applicable law. Privacy/legal review is required rather than a single TTL across all assets.

---

## 20. Relationship Between RPO and "ACKed" Writes

Before promising zero loss of committed data, you must know when the engine acknowledges a write.

~~~text
Client sends write
    |
    v
Node receives
    |
    v
WAL/replicas/consensus commit per chosen settings
    |
    v
Client gets ACK
~~~

### 20.1. ACK Contract

An ACK may arrive after a local memory write, a local durable write, multiple replicas, a majority commit, or another protocol depending on engine/configuration. These levels are **not equivalent**.

### 20.2. RPO 0 Requires the Right Scope

If a node ACKs before a write is durable in a surviving failure domain, losing that node can lose the write even though the API returned success.

### 20.3. Unknown Outcome

If a client times out before receiving an ACK while the write committed, recovery may include that write. Clients must not blindly issue duplicate operations assuming failure.

### 20.4. Idempotency and Reconciliation

In payments/ordering, use operation IDs/idempotency keys and reconcile against the source of truth to handle retries/replay, rather than inferring missing data solely from client timeouts.

---

## 21. RPO/RTO of Caches and Ephemeral State

The claim "losing all of Redis is fine" must be tested.

### 21.1. Derived Cache

If Redis stores product pages retrievable from MongoDB, the RPO of **business data** does not depend on Redis. However, losing the cache causes cold-start load and can increase API RTO.

### 21.2. Sessions

Losing sessions may force users to log in again. This can be an acceptable product impact, but it must be documented in the RTO/UX policy.

### 21.3. Rate Limits and Revocation

If a security decision lives only in Redis and is lost on restore, revoked permissions may be reopened or limits misapplied. In that case, it is not harmless ephemeral state.

### 21.4. Idempotency Ledger

If the key protecting `charge(paymentId)` is lost, retries can cause double charges. An appropriate backing authority/retention is needed, not arbitrary Redis snapshots.

### 21.5. Queue/Workflow State

A queue in Redis that is the sole source of pending jobs has its own RPO. If jobs are durably stored in the source/outbox and can be rehydrated, the data inventory should record actual rebuildability.

---

## 22. Metadata and Configuration Also Belong in the Backup Boundary

Restoring data bytes while missing:

- Schema definitions/validation.
- Index definitions.
- Partition keys/sharding configuration.
- User/role/ACL mappings.
- Certificates, secrets references, and IAM policies.
- KMS keys/key versions/rotation records.
- Infrastructure-as-Code and container artifacts.
- CDC mappings, stream offsets, outbox processors.
- Backup manifests and checksums.
- DNS, service endpoints, and runbook credentials.
- Restore tooling/driver versions.
- Data migration history.
- Monitoring/alert/incident configuration.

can render a service unable to run or cause it to run incorrectly.

### 22.1. You Don't Necessarily "Back Up Everything Into One File"

Some configurations already reside in Git/IaC/artifact registries, some in managed KMS/IAM, and some metadata is database-native. What must be protected is **the ability to retrieve the right versions and access permissions**, not recklessly copying private keys.

### 22.2. Encryption Keys Are a Critical Dependency

An encrypted backup cannot be restored if the key is deleted, mistakenly revoked, or lacks `decrypt` permissions in the DR account/region. Keys/permissions in the DR environment and rotation policies must be tested.

### 22.3. Secrets Must Be Protected Separately

Do not export credentials or plaintext private keys into uncontrolled backup zip files. Use a secrets manager/identity policy and auditing.

---

## 23. MongoDB: Snapshots, Oplog, and PITR in Recovery Planning

MongoDB offers replica sets/sharding, oplog, change streams, and multiple backup options depending on deployment mode (self-hosted, managed service, vendor tooling).

### 23.1. A Replica Is Not a Historical Backup

A replica set provides failover and maintains multiple data copies, but an accidental delete can replicate to all members.

### 23.2. Snapshots/Copies Must Be Consistent

Do not arbitrarily copy changing data files and assume they form a valid snapshot. Use a backup/storage snapshot mechanism supported by MongoDB and your deployment, with proper consistency logic and log coverage.

### 23.3. PITR Requires Backups + Oplog History

Recovering to a past point in time may require a baseline snapshot plus oplog/continuous backup according to the solution provided. Replica set oplog retention **does not automatically guarantee** infinite PITR.

### 23.4. Sharded Clusters

Snapshot consistency across multiple shards and config metadata must be supported at cluster scope by the backup solution. Snapshotting individual shards at arbitrary times does not automatically produce a cluster-consistent recovery point.

### 23.5. Indexes and `mongos`

After restore, verify index definitions, sharding metadata, replica set membership, cluster identity, authentication/TLS, and driver routing—not just document counts.

### 23.6. Practical RPO/RTO

Measure which recovery point can be replayed to, collection/cluster restore duration, election/replica sync time, and application canary runtime. Managed providers may impose specific limits or feature options; verify against your deployment and version.

---

## 24. Cassandra: Snapshots, SSTables, and Repair Horizon

Cassandra uses SSTables/commit logs and replication across token/partition ranges.

### 24.1. A Snapshot Does Not Cover All Data in a Simple Way

A `nodetool snapshot` creates a snapshot per Cassandra's semantics; a complete backup requires coordinating **all required token ranges/replicas**, schemas, metadata, and application-state alignment if a broad recovery point is desired.

### 24.2. Incremental Backups

Depending on configuration, incremental backups can save new SSTables; however, this is not automatically equivalent to **every WAL mutation** needed for PITR to an arbitrary second.

### 24.3. Commit Logs and Replay

To achieve an RPO smaller than the snapshot interval, you need a tested solution that retains and reads replayable change history. Do not claim that daily snapshots + RF=3 replication yield RPO 0 against logical corruption.

### 24.4. Tombstones and Zombie Data

A replica offline beyond the safe horizon—after tombstones have been garbage-collected while the replica retains stale data—can create zombie data. Restore/rejoin must follow a **repair/reseed** policy rather than letting an overly stale node rejoin arbitrarily.

### 24.5. Bootstrap/Streaming RTO

A new node may need to stream large amounts of data over the network, compact/repair, and warm caches. `nodetool status UN` is not enough to declare all queries meet SLOs.

### 24.6. Scope by Keyspace/Table

The inventory must record tables, replication strategies, compaction/TTL settings, indexes, roles/permissions, and dependent data models. Do not restore a single table and claim denormalized copies are consistent.

---

## 25. DynamoDB: Managed Backup/PITR and Table Recovery

Amazon DynamoDB provides managed backup/restore features, including on-demand backups and point-in-time recovery according to service capabilities/configuration.

### 25.1. Do Not Assume an `ACTIVE` Table Has PITR Enabled

PITR must be explicitly enabled/configured; the recovery window and earliest/latest restorable times must be retrieved from the service API/console at operation time.

### 25.2. PITR Has a Finite Recovery Window

Point-in-time selection falls within the service's supported window and backup state. Do not promise recovery from 6 months ago if the target point exceeds retention.

### 25.3. Restores Typically Create a New Target Table

In common DynamoDB restore paths, data is restored **to a new table**, rather than silently rewinding the active source table. RTO must include:

- Creating/restoring the table.
- Setting up/verifying GSIs and options that are or are not restored automatically.
- IAM/capacity/autoscaling, streams/TTL, and tags/settings per contract.
- CDC/consumer reconfiguration.
- Application cutover.
- Writes arriving at the source since the selected recovery point.

### 25.4. Global Tables Are Not Equivalent to PITR

Cross-region replication can propagate logical errors; historical backup is a separate mechanism. For DR, verify replicas and restore in the target region per supported features/modes.

### 25.5. DynamoDB Streams

Streams have a short retention period per service contract and should not be treated as infinite historical backups. If downstream rebuilding exceeds retention, backups/exports/source resnapshots are needed.

### 25.6. RPO/RTO and Service Quotas

Managed restores have throughput rates/quotas, table size effects, index builds, configuration steps, and read-traffic warm-up that impact RTO. Do not use restore timings from a small table to promise identical times for a multi-TB table.

---

## 26. Redis: RDB, AOF, and the Question "Can Cache Be Lost?"

### 26.1. RDB Snapshots

RDB provides a recovery point as of the last successful snapshot, depending on policy and storage persistence. Writes between snapshots can be lost on a crash without another mechanism.

### 26.2. AOF

AOF records mutating operations and has fsync policies; there is a trade-off between throughput, latency, and the amount of data at risk on host crash/power loss. Do not promise a fixed RPO without verifying the policy and failure model.

### 26.3. Async Replication

A primary that ACKs a write and then fails before the replica receives the mutation can lose that write after failover. `WAIT` or replica acknowledgment options in Redis do not turn it into a consensus system with guaranteed durable commits.

### 26.4. Derived Cache

If the data is an easily regenerable cache, you may choose not to back up Redis and instead invest in **throttled warm-up**, single-flight coalescing, and source DB protection.

### 26.5. Stateful Redis

If Redis holds unique sessions, quotas, locks, queues, or an idempotency ledger, assign appropriate RPO/RTO targets. Redis persistence/replication RPO may be insufficient for financial side effects; consider placing authority in a durable store.

### 26.6. Cold Start

RTO is not just the Redis process returning `PONG`: cache hit rate, source DB load, cold miss rate, and business API p99 may still fall short of requirements.

---

## 27. Elasticsearch/OpenSearch: Index Snapshots Are Not Source Data Backups

Elasticsearch/OpenSearch typically stores **read-optimized/index data**. If it is a projection from a NoSQL source, determine whether it can be rebuilt from the source and event history.

### 27.1. Snapshot Repositories

Index snapshots via a repository/managed feature have shard/segment semantics and specific consistency guarantees. Do not copy live node data files as a substitute for the supported mechanism.

### 27.2. Index Mappings/Templates

Restoring a search service requires index settings/mappings, aliases, pipelines, templates, security configurations, and compatibility—not just document bytes.

### 27.3. Search RTO

Reindexing 10 TB can take hours or days depending on cluster size. Even if all business data remains intact in MongoDB, search feature RTO may fail without a search index snapshot.

### 27.4. Replica Shards Are Not Backups

A delete or mapping error on the primary can be mirrored to replicas. Snapshots and versioned templates solve a different problem.

### 27.5. Recovery and Cutover

You can restore to a new target index, verify counts/mappings/query smoke tests, and then switch aliases in a controlled manner rather than overwriting an index actively receiving writes. Tail CDC must be coordinated to avoid missing mutations during rebuilds.

### 27.6. Do Not Attribute Global Transaction Consistency to Search Snapshots

If the source NoSQL database is still accepting writes, a search snapshot may reflect projection lag. You need to know the watermark/CDC position to calculate missing data after restore.

---

## 28. Other Systems and Cross-Cutting Lessons

### 28.1. Couchbase

Protect buckets/collections, data/index services, replication/XDCR settings, vBuckets, and backup metadata according to version/tooling capabilities. Do not treat an XDCR replica in another region as full historical protection against operator error.

### 28.2. Neo4j/Graph

Requires backups suited to the graph store and transaction logs, schemas/indexes, constraints, security, and causal cluster state. Partially restoring a graph can break relationship invariants, requiring application-level validation.

### 28.3. Embedded RocksDB

When a Java app/stream processor uses a RocksDB state store, snapshots/checkpoints must align with input stream offsets and changelogs rather than copying a live directory. Local disk loss can be rebuilt if the changelog is valid and has sufficient retention.

### 28.4. Object Storage

Protect object versions, bucket permissions/lifecycle rules, encryption keys, and delete markers per business contract; if an invoice PDF is the sole source of a document, do not call it a cache.

### 28.5. A General Conclusion

**A backup mechanism only protects assets within its actual coverage**, and a restore is only valid when corresponding metadata, versions, and keys are restored alongside it.

---

## 29. Multi-Source Data Recovery: Snapshots Cannot Be Arbitrarily Mixed

Example:

~~~text
Orders DB:      snapshot at 10:00
Inventory DB:   snapshot at 10:07
Kafka offset:   consumer committed through 10:12
Search index:   snapshot at 09:55
```

If everything is turned back on to accept new orders immediately, you could see:

- An order exists whose reservation expired or no longer exists.
- Reserved inventory exists with no corresponding order.
- A Kafka consumer believes it processed an event whose record is missing from the restored database.
- Search holds stale state.
- Payment was captured while the order DB rolled back.

### 29.1. Identify Authoritative Boundaries

Define the source of truth for each decision. If a payment provider holds transaction IDs, it must participate in post-restore payment reconciliation.

### 29.2. Choose a Strategy

- Coordinated snapshots/cutover where supported by sources.
- Transactional outbox and replay from a consistent checkpoint.
- Idempotent event handlers.
- Rebuilding projections from authoritative state.
- Ledger/version reconciliation when no global snapshot exists.

### 29.3. Do Not Use Kafka Offsets as Global Database Timestamps

Offsets are ordered within a partition, not globally across all partitions or systems. Recovery requires real checkpoint mappings.

### 29.4. Open the Application Only After Safety Gates

If the source is restored while downstream systems still point to old snapshots, temporarily disable side-effecting operations until reconciliation completes.

---

## 30. RPO and RTO by Partition, Shard, and Tenant

A 100-shard cluster does not necessarily recover every shard to the exact same point.

### 30.1. Per-Shard RPO

~~~text
Shard A recoverable through 10:10:00
Shard B recoverable through 10:09:55
Shard C recoverable through 10:08:20
```

If **cluster-wide** data is required at a consistent cut, the shared recovery point may be constrained by the slowest shard and transaction coordination capabilities. Do not infer a cluster-wide recovery point from A's latest timestamp.

### 30.2. Subset RTO

Restoring tenant A first may bring back part of the business service earlier, but routing/isolation is required so incomplete data is not served to tenant B.

### 30.3. Priority Order

Under constrained capacity, the business might prioritize active orders/data from the last 7 days, yet historical data, payment audits, and access permissions still carry their own invariants. Do not arbitrarily discard older data if retention/compliance requires it.

### 30.4. "Partially Restored" Must Be Declared

A system returning HTTP 200 for 30% of tenants while missing 70% must not report `RTO met` for the entire service if the contract requires full coverage.

---

## 31. An RPO/RTO Table by Failure Scenario

| Asset/Workflow | Failure | Illustrative Target RPO | Illustrative Target RTO | Primary Mechanism |
|---|---|---:|---:|---|
| Orders | Single node loss | 0 for committed writes per contract | 5 minutes | Quorum/HA, automatic failover |
| Orders | Region loss | 5 minutes | 60 minutes | Cross-region backup/replication, reconcile |
| Orders | Accidental logical delete | 5 minutes | 90 minutes | PITR/restore + commit reconciliation |
| Product catalog | Region loss | 30 minutes | 4 hours | ERP source + restore |
| Search | Index corruption | Rebuild from Orders | 2 hours | Index snapshot/reindex + CDC |
| Sessions | Cache loss | Session loss acceptable | 15 minutes | Restart + source protection |
| Idempotency | Redis loss | No loss of active keys or alternate authority | 30 minutes | Durable ledger/repair |
| Audit | Accidental backup deletion | Per compliance contract | 24 hours | Immutable offsite archive |
| Analytics | Read model loss | Rebuildable from history | 1 day | Reprocess logs + snapshots |

**All numbers are strictly illustrative.** Each organization must align with business, security/legal, and verify actual technical capability.

### 31.1. Why Is There No Single "Cluster RPO"?

Different datasets carry different criticality, backup modes, and underlying infrastructure. Reporting a single best-case number masks the risk of the weakest asset.

### 31.2. Every Row Needs an Owner

A clean table without an owner to decide and approve trade-offs will not become an operational runbook.

---

## 32. Tiered Data Protection Policy

**Tiers** can be proposed to simplify decision-making:

| Tier | Characteristics | Typical Technical Direction |
|---|---|---|
| **Critical** | Data loss causes severe damage/violations | Durable ACK, cross-domain copies, PITR, frequent drills |
| **Important** | Minor reconciliation possible | Frequent backups, recovery automation |
| **Rebuildable** | Has another authoritative source | Reindex/resnapshot, throughput/capacity plan |
| **Disposable** | Temporary cache, no unique state | No backup if approved; cold-start plan |
| **Compliance archive** | Must be retained with protected integrity | Retention, access audit, immutability, key custody |

### 32.1. Tier Alone Does Not Determine RPO/RTO

An index may be rebuildable while the search service is critical enough to require a 15-minute RTO; conversely, an archive dataset may be critical to retain long-term without needing 15-minute access.

### 32.2. Data Classification Can Change

A Redis namespace might begin as pure cache, and later a development team adds idempotency keys to it; if the inventory is not updated, a "no Redis backup" strategy becomes invalid.

---

## 33. Backup Architecture Aligned with Recovery Objectives

A design may combine:

~~~mermaid
flowchart LR
    DB["Authoritative NoSQL"] --> S["Versioned snapshots"]
    DB --> L["Continuous log / change history"]
    S --> R["Encrypted backup repository"]
    L --> R
    R --> I["Immutable / offsite copy"]
    I --> DR["Recovery environment"]
    R --> DR
    DR --> V["Validation / reconciliation"]
    V --> CO["Controlled cutover"]
    OBS["Monitoring / drills"] -.-> R
    OBS -.-> DR
~~~

### 33.1. Backup Cadence

From RPO you derive the required snapshot/log capture frequency, but you must add backup duration and upload lag; a `cron` job starting at 00:00 does not mean a recoverable snapshot exists at 00:00.

### 33.2. Backup Retention

How many recovery points should be kept? Do you need to recover from logical corruption discovered 2 weeks later? The PITR window must be long enough for detection delay, not just sized for a 5-minute RPO.

### 33.3. Backup Isolation

Separate write/restore/delete permissions where possible; enforce immutable policies/versioning and offsite copies appropriate to the threat model.

### 33.4. Backup Encryption

Encrypt at rest and in transit, and maintain a DR-capable key lifecycle. An unrecoverable encrypted backup can be worse than having no backup.

### 33.5. Recovery Automation

Infrastructure-as-code and restore scripts can reduce RTO, but change gates are required to prevent overwriting live sources or exposing PII in staging.

### 33.6. Testing

The biggest difference between **"having a backup"** and **"having recovery capability"** is a backup that has been restored and verified under representative conditions.

---

## 34. Backup Manifest: Knowing Exactly What Is Inside a Copy

A manifest may contain:

~~~json
{
  "backupId": "orders-2026-11-14T09:00Z",
  "assetId": "orders-prod",
  "engine": "mongodb",
  "scope": "cluster-1",
  "backupType": "full-snapshot",
  "consistencyScope": "cluster-consistent-by-approved-tool",
  "checkpoint": "opaque-source-position",
  "startedAt": "2026-11-14T09:00:00Z",
  "completedAt": "2026-11-14T09:04:31Z",
  "validatedAt": "2026-11-14T09:05:10Z",
  "encryptionKeyReference": "kms://approved-key-version",
  "schemaVersion": "orders-schema-42",
  "artifacts": [
    {"path": "s3://backup-repo/orders/full-001", "checksum": "example"}
  ]
}
~~~

This is an **illustrative** schema, not a manifest automatically exported by MongoDB or AWS.

### 34.1. Key Fields

- Scope: database/table/shard/cluster and region.
- Supported recovery point/log position.
- Backup type and dependencies (base/incremental).
- Consistency method.
- File locations/checksums/sizes.
- Encryption key reference, never the secret key.
- Schema/engine version compatibility.
- Verification result and operator/job ID.
- Retention/immutability expiry.

### 34.2. `completedAt` Is Not the Recovery Point

A snapshot started at 09:00 and completed at 09:04 does not automatically include data committed through 09:04. The recovery point must come from the backup tool's consistency/checkpoint semantics.

### 34.3. A Backup Manifest Does Not Prove Recoverability Without a Restore

Manifests and checksums verify integrity, but they do not test schema compatibility, KMS access, index builds, or end-to-end business correctness.

---

## 35. Measuring Backup "Freshness" Correctly

Let:

- \(t_{\text{now}}\): the current time.
- \(t_{\text{recoverable}}\): the latest timestamp recoverable with a **verified chain**.

The age of the recovery point is:

\[
A=t_{\text{now}}-t_{\text{recoverable}}.
\]

### 35.1. Example

~~~text
Now:                         11:00
Last backup job completed:    10:58
Recoverable source point:     10:30
Log archive latest verified:  10:42
~~~

If the restore tool supports replay up to 10:42 and the chain is intact, the recoverable data point may be 10:42—meaning 18 minutes old. Do not report "backup age 2 minutes" based solely on the last job completion at 10:58.

### 35.2. By Failure Domain

A recovery point on the same node does not survive disk loss. "Recoverable" for region loss must refer to artifacts that exist and are accessible **outside the region**.

### 35.3. By Asset/Shard

If a backup job reports overall success while shard C failed, you cannot use shard A or B's timestamp to represent the entire cluster.

### 35.4. Evaluating RPO During a Drill

Record committed events prior to the fault, the recovered position, and counts of lost/extra operations. Compare the time gap alongside data invariants rather than merely reading timestamps from a manifest.

---

## 36. Java: Computing Recovery Point Age and RPO Budget

A Java 17 example computing age using `Instant`. This tests metric logic and does not replace verifying that the artifact can actually be restored.

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

public final class RecoveryPointBudget {

    public record Assessment(
        Duration age,
        Duration objective,
        boolean objectiveMet
    ) {}

    public static Assessment assess(
            Instant latestVerifiedRecoverablePoint,
            Duration rpoObjective,
            Clock clock) {

        Objects.requireNonNull(latestVerifiedRecoverablePoint);
        Objects.requireNonNull(rpoObjective);
        Objects.requireNonNull(clock);

        if (rpoObjective.isNegative()) {
            throw new IllegalArgumentException(
                "RPO objective cannot be negative"
            );
        }

        Instant now = clock.instant();

        if (latestVerifiedRecoverablePoint.isAfter(now)) {
            throw new IllegalArgumentException(
                "Recovery point is in the future"
            );
        }

        Duration age = Duration.between(
            latestVerifiedRecoverablePoint,
            now
        );

        return new Assessment(
            age,
            rpoObjective,
            age.compareTo(rpoObjective) <= 0
        );
    }
}
~~~

### 36.1. `Clock` Aids Testing

Allows unit tests to use a fixed clock, avoiding reliance on wall-clock time.

### 36.2. Must Select the Recovery Point in the Right Scope

The input parameter must come from a verified inventory/manifest/checkpoint. Selecting the latest snapshot stored on the lost node yields `objectiveMet=true` while falsely reporting recoverability.

### 36.3. Avoid High-Cardinality Metrics

Do not create a Prometheus label by `backupId` for every backup run. Use bounded-cardinality labels such as asset tier, region, failure scenario, and status.

### 36.4. When No Recovery Point Exists

A `null` or missing manifest must never be disguised as `Instant.now()`. Report `UNKNOWN`/`UNRECOVERABLE` and alert.

---

## 37. Java JUnit 5: Checking Backup Age Against RPO

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;

public class RecoveryPointBudgetTest {

    private static final Clock FIXED = Clock.fixed(
        Instant.parse("2026-11-14T11:00:00Z"),
        ZoneOffset.UTC
    );

    @Test
    void freshRecoveryPointMeetsFiveMinuteRpo() {
        var result = RecoveryPointBudget.assess(
            Instant.parse("2026-11-14T10:57:00Z"),
            Duration.ofMinutes(5),
            FIXED
        );
        assertTrue(result.objectiveMet());
        assertEquals(Duration.ofMinutes(3), result.age());
    }

    @Test
    void oldRecoveryPointViolatesRpo() {
        var result = RecoveryPointBudget.assess(
            Instant.parse("2026-11-14T10:42:00Z"),
            Duration.ofMinutes(5),
            FIXED
        );
        assertFalse(result.objectiveMet());
        assertEquals(Duration.ofMinutes(18), result.age());
    }

    @Test
    void futurePointIsInvalid() {
        assertThrows(
            IllegalArgumentException.class,
            () -> RecoveryPointBudget.assess(
                Instant.parse("2026-11-14T11:01:00Z"),
                Duration.ofMinutes(5),
                FIXED
            )
        );
    }
}
~~~

### 37.1. This Is Not a DR Drill

Unit tests only verify the formula. They do not prove that a MongoDB backup still has enough oplog or that a KMS key can decrypt in the DR region.

### 37.2. System-Level Integration

You can fetch the latest verified restorable timestamp from a backup service API, compare it against policy, and emit gauges/alerts; you must still periodically perform **actual restores** to confirm that data is accurate.

---

## 38. Java: Staged RTO Time Model

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Objects;

public final class RecoveryTimeBudget {

    public record Stage(
        String name,
        Duration elapsed
    ) {
        public Stage {
            Objects.requireNonNull(name);
            Objects.requireNonNull(elapsed);
            if (name.isBlank() || elapsed.isNegative()) {
                throw new IllegalArgumentException(
                    "Invalid recovery stage"
                );
            }
        }
    }

    public record Result(
        Duration total,
        Duration target,
        boolean targetMet
    ) {}

    public static Result assessSequential(
            List<Stage> stages,
            Duration target) {
        Objects.requireNonNull(stages);
        Objects.requireNonNull(target);
        if (target.isNegative()) {
            throw new IllegalArgumentException(
                "Negative RTO target"
            );
        }

        Duration sum = Duration.ZERO;
        for (Stage stage : stages) {
            sum = sum.plus(stage.elapsed());
        }

        return new Result(
            sum,
            target,
            sum.compareTo(target) <= 0
        );
    }
}
~~~

### 38.1. Limitations

This is a sequential model. If provisioning runs in parallel with approval or index restore, summing all stages double-counts time. For real DR workflows, use **timeline events/critical path** with clear start and end timestamps.

### 38.2. Example

~~~java
var result = RecoveryTimeBudget.assessSequential(
    List.of(
        new RecoveryTimeBudget.Stage(
            "detect", Duration.ofMinutes(5)),
        new RecoveryTimeBudget.Stage(
            "triage", Duration.ofMinutes(10)),
        new RecoveryTimeBudget.Stage(
            "restore", Duration.ofMinutes(45)),
        new RecoveryTimeBudget.Stage(
            "validate", Duration.ofMinutes(15)),
        new RecoveryTimeBudget.Stage(
            "cutover", Duration.ofMinutes(5))
    ),
    Duration.ofMinutes(60)
);
// total = 80 minutes, targetMet = false.
~~~

`List` in this snippet must have `java.util.List` imported at the call site. In practice, RTO is measured from the incident clock and service eligibility, rather than plugging in estimates and declaring a pass.

---

## 39. Recovery Drill Runbook to Validate RPO/RTO

### Phase A — Safe Preparation

1. Define the dataset scope and failure scenario to test.
2. Approve a staging/DR environment isolated from live traffic.
3. Document business owners, data classifications, and test success criteria.
4. Select the backup sources/restore points to verify.
5. Record expected committed transactions and deletion markers.
6. Verify testers **have no permissions to harm the production source**.
7. Verify KMS/IAM/secret/network access in the recovery region.
8. Estimate disk, transfer bandwidth, compute, and drill cost.

### Phase B — Fault Injection

9. Create canary data with IDs and committed timestamps.
10. Generate `CREATE`, `UPDATE`, `DELETE`, and idempotent business events.
11. Record checkpoint/backup state.
12. Simulate loss of a failure domain in staging.
13. Start the RTO clock from the predefined baseline.

### Phase C — Restore

14. Decide the recovery method and avoid picking the wrong point.
15. Provision the environment using pinned IaC/versions.
16. Restore the snapshot/backup chain.
17. Replay log changes to the supported target point.
18. Configure database authentication, encryption keys, and indexes.
19. Run required recovery/replication/compaction.
20. Rebuild projections from the consistent source/CDC.
21. Reconcile external side effects/payments and deletions.
22. Verify data invariants, source counts/samples/checksums.

### Phase D — Cutover and Measurement

23. Smoke test the application against appropriate endpoints/test tenants.
24. Check p99, goodput, errors, retries, and warm-up.
25. Confirm eligible business operation classes.
26. Stop the RTO clock per the contract's serving milestone.
27. Calculate the actual recoverable gap and affected business operations.
28. Record actual RPO/RTO and variance against targets.

### Phase E — Post-Drill

29. Do not arbitrarily import restored staging data back into production.
30. Clean up resources per approval while retaining valid reports/manifests.
31. Document blockers, manual steps, bottlenecks, and missing artifacts.
32. Update runbooks/capacity/retention and schedule re-testing.

---

## 40. Oracles: How Do You Verify a "Correct" Restore?

A successful `db.ping()` is not enough.

### 40.1. Database Consistency

- Valid engine metadata and schema.
- No missing required shards/partitions.
- No logical corruption/incomplete migrations.
- Key queries return accurate data.
- Indexes and uniqueness/constraints match design.

### 40.2. Business Invariants

- Orders marked paid must reconcile with the payment provider.
- A ticket ID must not be issued twice.
- Inventory reservations must not cause overselling.
- Committed user revocations must not revert to active permissions after restore.
- Processed delete requests must not resurrect data in violation of policy.

### 40.3. Cross-System Consistency

- CDC checkpoints do not skip events.
- Outbox entries do not double-publish non-idempotent side effects.
- Search/analytics reflect the source according to watermark.
- Caches do not serve stale/forbidden state.

### 40.4. Security/Recovery Constraints

- KMS keys and IAM policies are accurate.
- Sensitive data is restored only into authorized environments.
- Audit logs and access controls are functioning.
- Backup repositories are not exposed.

### 40.5. User-Visible SLOs

- Critical read/write operations succeed.
- Error rate is below threshold.
- p95/p99 latency is acceptable.
- Throughput is sufficient.
- No remaining maintenance debt blocks serving.

---

## 41. Monitoring: More Than Just "Backup Job Success"

| Metric | Meaning | Warning Sign |
|---|---|---|
| `last_backup_success` | Whether the latest job completed | Backup pipeline failing |
| `latest_verified_recoverable_point` | Point actually restorable | RPO budget exceeded |
| `backup_validation_age` | Time since backup was last verified | Undetected checksum/chain errors |
| `backup_bytes` | Backup footprint/growth | Capacity/cost |
| `backup_duration` | Time to create artifact | Slower than backup cadence |
| `log_archival_lag` | Uncopied change history | PITR gap |
| `backup_replication_lag` | Stale offsite copy | Region-loss RPO exposure |
| `restore_test_last_success` | Whether a drill ran recently | Recovery capability unverified |
| `restore_test_total_duration` | Measured RTO | RTO missed |
| `restore_test_data_loss_gap` | Observed RPO | RPO missed |
| `restore_data_validation_failures` | Broken data invariant | Unsafe recovery |
| `kms_access_failures` | Unable to decrypt | DR blocked |
| `restore_transfer_mibps` | Effective throughput | RTO exceeded |
| `replication_lag_by_shard` | Failover RPO exposure | One shard lagging far behind |
| `cdc_resume_gap` | Incomplete replay | Stale projection |
| `deletion_reconcile_pending` | Delete requests unapplied after restore | Privacy/security risk |

Metric names are **contract suggestions**, not a claim that all exporters already expose these exact strings.

### 41.1. Label Scope

Use asset tier/region/failure scenario rather than unbounded labels like individual document IDs or backup object paths.

### 41.2. Alert Against Objectives

An alert can compare *latest verified recoverable point age* against 80% of the RPO budget to leave time to remediate before breach. Separate policies are needed for different scenarios.

### 41.3. Untested Backups

"100% backup success for 30 days" can still be meaningless without a successful restore test using current schemas and keys.

---

## 42. Allocating Data Protection Cost by RPO/RTO

The faster the required recovery and the lower the tolerable data loss, the more you typically need:

- Simultaneous redundancy across multiple failure domains.
- Replication/consensus or durable transaction log capture.
- High snapshot/PITR frequency.
- Storage copies and backup retention.
- Pre-provisioned DR environments.
- Automation, operational staffing, and drills.
- Strong monitoring/alerting.
- Extra network/disk headroom.
- Security isolation, immutability, and key custody.

### 42.1. Do Not Conclude "RPO=0 Is Always Best"

RPO 0 for a given failure type can be very expensive or infeasible with the current architecture. If the business can reconstruct 10 minutes of lost data, another trade-off approved by the owner may be chosen.

### 42.2. Cost of Missed Objectives

Compare engineering costs against expected losses from lost data or downtime—including reputation, legal compliance, security, and manual reconciliation.

### 42.3. Do Not Use a Cost-Only Number

For payments/permissions, a single missing record can have nonlinear consequences. Classify risk/criticality before choosing minimum backup levels.

---

## 43. Recovery Testing Matrix: 32 Scenarios

| ID | Scenario | Primary Oracle |
|---|---|---|
| R01 | Single node crash in healthy cluster | HA serves properly; acknowledged writes preserved per contract |
| R02 | Total data volume loss on one node | Replica rebuild/restore within measured RPO/RTO |
| R03 | Loss of one AZ | Remaining nodes have sufficient roles/quorum/capacity |
| R04 | Loss of source region | Cross-region artifacts accessible; cutover succeeds |
| R05 | Accidental collection/table delete | PITR prior to error, reconcile subsequent writes |
| R06 | Application bug corrupts 1M documents | Logical corruption detected and isolated |
| R07 | Backup job fails 3 times | Freshness alert fires before RPO breach |
| R08 | Baseline snapshot deleted | Restore chain fails closed, reports unrecoverable |
| R09 | Incremental segment missing | Does not report PITR success |
| R10 | Change log archive delayed 40 minutes | Actual recoverable point reflects the lag |
| R11 | KMS key lacks permissions in DR region | Test reports blocker instead of false startup |
| R12 | Truststore/secret differs after restore | Security/driver handshake verified |
| R13 | Backup repository deleted by compromised principal | Immutable/offsite copy remains usable |
| R14 | Restore time doubles due to slow network | RTO violation clearly visible in report |
| R15 | 1 GB backup restores fast, 10 TB restores slowly | Capacity sizing from representative dataset |
| R16 | Inconsistent MongoDB sharded snapshot | No cutover without a consistent point |
| R17 | Cassandra node offline past repair/tombstone horizon | No zombie data, proper reseed |
| R18 | DynamoDB PITR requires new target table | IAM/index/config/cutover included in RTO |
| R19 | Redis derived cache completely lost | Backend avoids stampede |
| R20 | Redis idempotency keys lost | No double charge/double order |
| R21 | Elasticsearch index lost | Reindex/snapshot restore and alias cutover succeed |
| R22 | CDC consumer checkpoint past log retention | Rebootstrap rather than skipping changes |
| R23 | Kafka offset newer than restored DB state | No skipped business events |
| R24 | External payment captured but order lost | Reconciliation avoids double charge |
| R25 | Old snapshot restored after user deletion | Delete ledger prevents resurrection |
| R26 | One shard has older recovery point than others | Do not claim cluster RPO from best shard |
| R27 | Backup encrypted with retired key | Key lifecycle/recoverability verified |
| R28 | Old app version cannot read restored schema | Schema/artifact compatibility verified |
| R29 | Restore while source still accepts writes | Conflict/cutover protocol accurate |
| R30 | Recovery environment lacks capacity | Test reports RTO/capacity blocker |
| R31 | Offsite backup exists but IAM account locked | Break-glass/DR access tested |
| R32 | Simulated full blackout + cold start | End-to-end SLO/consistency met at RTO endpoint |

Do not intentionally destroy production data, KMS keys, backups, or regions to run tests. Use staging/DR environments and approved chaos procedures.

---

## 44. Incident Recovery Decision Runbook

### Step 1 — Stabilize the System

- Block/throttle writes causing corruption.
- Preserve logs/evidence per policy.
- Do not blindly continue replication/cutover into corrupted data.
- Identify the owner and severity level.

### Step 2 — Identify the Failure Mode

- Node failure or logical corruption?
- Does the source still hold clean authoritative state?
- Do replicas have a clean copy, or did the error replicate?
- Which dataset is affected and since what time?
- What are the approved RPO/RTO targets for this scenario?

### Step 3 — Select the Recovery Point

- List available verified backups/log chains.
- Determine earliest/latest restorable timestamps.
- Compare expected data loss against the RPO budget.
- Select a checkpoint prior to logical error if needed.
- Do not pick the latest point if it already contains corruption.

### Step 4 — Choose the Restore Method

- Automatic failover if only node failure and state is valid.
- PITR/snapshot restore if rolling back history is needed.
- Rebuild projections if the authoritative source is intact.
- Replay logs if history is complete.
- Manual reconciliation if cross-system side effects occurred.

### Step 5 — Execute Under Control

- Use the right environment, permissions, and keys.
- Restore into an isolated target whenever possible.
- Do not overwrite an unverified source.
- Track transfer, restore, replay, and validation times.

### Step 6 — Data Correctness Gates

- Verify key business invariants.
- Check for missing/duplicate acknowledged transactions.
- Verify deletions and permission revocations.
- Reconcile payment/fulfillment/external providers.
- Rebuild search/cache/outbox/CDC checkpoints properly.

### Step 7 — Cutover and Measure

- Run canaries.
- Shift traffic according to plan.
- Measure errors, p99, goodput, and freshness.
- Stop the RTO clock per contract.
- Record actual RPO and any unresolved exceptions.

### Step 8 — Post-Incident

- Gather root causes, gaps, time lost, and costs.
- Update backup retention, monitoring, and automation.
- Add restore drills to the recurring cadence.
- Record formal risk acceptance if objectives were not met.

---

## 45. Exercise 1 — Classify Data to Protect

A system comprises:

~~~text
MongoDB: orders, customer_profiles
Redis: product_cache, user_sessions, idempotency_keys
Kafka: order_created, payment_captured, order_deleted
Elasticsearch: orders_search
Object storage: invoice PDFs
KMS: encryption keys
Git/IaC: schema/index definitions
```

Build an inventory for each asset:

1. Owner.
2. System of record.
3. Primary or derived data?
4. Can it be rebuilt, from where, and in how long?
5. What happens if 30 minutes of it are lost?
6. Any PII/compliance obligations?
7. Dependencies that must be restored together.
8. Illustrative target RPO/RTO for node loss and region loss.

**Hint:** `idempotency_keys` should not automatically be treated as disposable simply because they live in Redis.

---

## 46. Exercise 2 — Calculate RPO Data Loss

A source writes:

~~~text
Average committed orders: 250/s
Peak committed orders:    1,200/s
Latest verified point:    10:45:00
Source failed at:         10:47:30
~~~

1. What is the actual time gap?
2. Estimate affected orders at average and peak rates.
3. If target RPO is 60 seconds, is it met?
4. If the offsite backup is only recoverable up to 10:40, what is the region-loss RPO?
5. If the payment provider captured many orders after that point, what is the reconciliation plan?
6. When clients time out, why cannot affected order counts be inferred purely from the rate?

Hint: 150-second gap; 37,500 orders average; 180,000 orders peak in the simple model.

---

## 47. Exercise 3 — RTO and Effective Throughput

A 3 TiB backup needs to be restored from a remote repository:

~~~text
Effective transfer:       500 MiB/s
Provisioning:             15 minutes
Restore/replay:           35 minutes
Validation:               20 minutes
Cutover/warm-up:          10 minutes
RTO target:               120 minutes
```

1. Calculate ideal transfer time.
2. Calculate sequential total.
3. Is a 120-minute RTO feasible?
4. If switching to a compressed backup of only 1 TiB, what is the next bottleneck?
5. If two restore streams are used but shared disk quota does not increase, what is the effect?
6. Name at least four ways to shorten the critical path **without** skipping validation.

---

## 48. Exercise 4 — Inconsistent Snapshots

A cluster has two shards:

~~~text
Shard A snapshot: 10:00
Shard B snapshot: 10:03
Cross-shard workflow moves quota from A to B at 10:02
```

1. What is the risk when restoring both snapshots together?
2. Do close timestamps guarantee consistency?
3. What kind of backup/transaction checkpoint protocol is needed?
4. Without a global consistent cut, how can ledger reconciliation be used?
5. Which business invariants must be checked?
6. Should writes be opened before quota reconciliation?

---

## 49. Exercise 5 — DynamoDB PITR and Cutover

A DynamoDB table has PITR enabled and needs to recover data from before an accidental delete.

Design the steps to:

1. Determine earliest/latest restorable points.
2. Restore to a target table.
3. Verify indexes, TTL, Streams, capacity, IAM, and tags.
4. Handle writes that arrived at the source table after the selected point.
5. Reconfigure CDC consumers.
6. Test queries/conditional writes/idempotency.
7. Switch endpoint/configuration traffic.
8. Limit stale GSI reads.
9. Check actual RPO/RTO.
10. Ensure user deletions are not restored in violation of policy.

---

## 50. Exercise 6 — Is Redis "Just a Cache"?

A Redis cluster contains:

~~~text
products:*          Cache derived
sessions:*          User sessions
idempotency:*       Charge request IDs
locks:*             Distributed lock tokens
ratelimit:*         Abuse prevention counters
```

1. Which namespaces can be lost without losing business facts?
2. Which namespaces need an authoritative backing store or backup?
3. If Redis is lost, how does cold-cache load on MongoDB increase?
4. Do AOF/replicas guarantee RPO 0?
5. How do locks and fencing tokens affect correctness after restore?
6. Classify security/accountability failure modes.
7. Write an RTO/UX contract for session loss.
8. Plan a rate-limited warm-up.

---

## 51. Exercise 7 — Building an RPO/RTO Dashboard

Design a minimal dashboard containing:

- Latest verified recovery point by asset/region.
- Age vs. target RPO.
- Backup job successes/failures.
- Incremental/log archival lag.
- Last restore drill timestamp.
- Measured RTO per scenario.
- Restore throughput, bytes, and time.
- KMS/permission errors.
- Offsite replica availability.
- Recovery chain completeness.
- Reconciliation/deletion exceptions.
- Business owner/runbook link.

Identify which metrics are **gauges**, **counters**, or **duration histograms**, and explain why "last backup job finished" is not the recoverable point timestamp.

---

## 52. Exercise 8 — Drafting a Recovery Contract and Drill

An organization chooses:

~~~text
Critical order writes:
  Region-loss RPO <= 5 minutes
  Region-loss RTO <= 60 minutes

Search:
  Can rebuild, RTO <= 4 hours

Audit:
  No loss of required compliance evidence
  Access within 24 hours
```

Draft a recovery contract containing:

1. Failure scenario and start/end clocks.
2. Data assets/cross-system boundaries.
3. Durability/ACK assumptions.
4. Backup/PITR/replication mechanisms.
5. Offsite/immutable copies.
6. KMS/IAM recovery.
7. Snapshot+logs recovery point verification.
8. Restore resource sizing.
9. Reconciliation for payments and deletions.
10. Canary/cutover gates.
11. Measured RPO/RTO acceptance.
12. Ownership, escalations, and review cadence.

From there, design one tabletop drill and one technical restore drill. Propose which metrics prove objectives are met and which steps could fail.

---

## 53. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Having a backup means we have DR." | It must be restorable, accurate, and within RTO |
| "A replica is a backup." | Logical errors/deletes can replicate |
| "RPO and RTO are the same." | RPO is data loss; RTO is recovery time |
| "Backing up every 30 minutes guarantees a 30-minute RPO." | Jobs can fail, and recovery points and upload lag differ |
| "A backup job ending at 10:00 means data up to 10:00." | Requires a checkpoint/consistent recovery position |
| "The latest backup is always best." | It may already contain corruption |
| "PITR automatically covers every shard/system." | Scope/consistency varies by tool |
| "CDC is always enough to rebuild." | Subject to retention, gaps, and schema/version constraints |
| "A Kafka offset is a global timestamp." | Ordering is per partition and per contract |
| "RPO 0 only requires async replication." | ACK/cross-domain durability must be sufficient |
| "RTO is just the restore command." | Also includes detect, triage, provision, validate, cutover |
| "Database ping succeeding = business recovered." | Requires integrity, dependencies, SLOs |
| "Search is derived so it needs no RTO." | Large rebuilds may exceed allowable downtime |
| "Redis is always disposable." | Idempotency/sessions/queues may be critical state |
| "Having a snapshot means encryption keys aren't needed." | Without keys, backups may be useless |
| "DynamoDB PITR rewinds the active table." | Recovery typically creates a new target table |
| "Mongo replicas protect against accidental DELETE." | Deletes can propagate across the entire replica set |
| "A Cassandra snapshot on one node covers the cluster." | Requires all token ranges/metadata/consistency |
| "Elasticsearch replica shards provide recovery history." | Replicas do not preserve pre-corruption state |
| "Same-AZ backups survive losing the entire AZ." | Failure domains must be separated |
| "Cross-region copy means account compromise can't destroy it." | Needs isolation/immutability/permissions |
| "An immutable backup definitely restores fast." | RTO still includes transfer/provision/replay |
| "A data catalog is enough; no need to inventory keys/ACLs." | Recovery depends on configs and permissions |
| "5-minute RPO means only a few bytes lost." | Peak commit rates and per-event value matter |
| "All shards share the same latest point." | Lag and consistent-cut limits may exist |
| "Restoring an old snapshot doesn't affect user deletions." | Can resurrect PII/permissions |
| "Full backup succeeded, so incremental chains don't need checking." | Missing segments cause PITR to fail |
| "RTO is met if 20% of tenants can access." | Serving scope must be clearly defined |
| "DR drills cost too much; we can just test the backup API." | Without testing restores, risk remains unknown |
| "One 1 GiB restore proves 10 TiB." | Transfer and build times scale differently |
| "Only DBAs need to set RPO/RTO." | Business/security/legal must own risk decisions |
| "Just add more replication to meet every objective." | Must measure failover, corruption, backup, and recovery |

---

## 54. Pre-Deployment RPO/RTO Decision Checklist

- [ ] Listed business workflows and operations with side effects.
- [ ] Built a data asset inventory with owners and sources of truth.
- [ ] Classified authoritative, derived, ephemeral, logs, archives, and dependencies.
- [ ] Identified which data cannot be rebuilt and why.
- [ ] Defined separate RPO/RTO for node, AZ, region, and logical corruption where needed.
- [ ] Each objective has clear start/end clocks and operation scope.
- [ ] Calculated transactions/value at risk during peak RPO gaps.
- [ ] Understood the source's ACK/write concern/consistency contract.
- [ ] Backup mechanism covers all required shards/partitions/token ranges.
- [ ] Known whether backups have crash-consistent or application-consistent boundaries.
- [ ] Snapshot/restore has checkpoints aligned with WAL/oplog/CDC.
- [ ] Verified log chains have no gaps and retention is sufficient.
- [ ] Offsite/immutable copies match the failure model.
- [ ] KMS/keys/IAM/secrets and schema/IaC have a DR path.
- [ ] RTO accounts for provisioning, transfer, restore, replay, validation, and cutover.
- [ ] Tested restoring a dataset of representative size.
- [ ] Tracked measured recovery point age and last successful restore drill.
- [ ] Planned search/index/cache RTO and warm-up.
- [ ] Have mechanisms to prevent/alert on duplicate side-effect replay.
- [ ] Have reconciliation with payment/inventory/external systems.
- [ ] Backup restores do not resurrect user deletions or revoked permissions.
- [ ] RPO/RTO validated against the worst shard/region in scope.
- [ ] Owner has approved objectives and accepted residual risk.
- [ ] Escalation path exists when objectives are infeasible on current infrastructure.
- [ ] Runbooks match engine/version and isolate the restore environment.
- [ ] Production data is never harmed when running backup/restore tests.
- [ ] Metrics measure actual recoverability, not just backup job success.
- [ ] Protection plans are updated after every topology/index/retention change.
- [ ] Scheduled tabletop and technical restore drills.
- [ ] Success reported against both data correctness and user-visible SLOs.

---

## 55. Summary

**NoSQL backup and recovery starts with a business decision: which data must be preserved and what level of data loss or downtime is acceptable.** Once those decisions are clear, engineering teams have a sound basis for selecting snapshots, PITR, replication, offsite copies, and recovery automation.

Ten principles to remember:

1. **RPO is the recoverable data point; RTO is the time to return to a defined serving state.** They do not substitute for one another.
2. **Do not start with servers.** Build the inventory from workflows, data authority, dependencies, and side effects.
3. **Classify data by true rebuildability.** Caches, indexes, and event logs can be critical depending on semantics.
4. **RPO/RTO depend on the failure scenario and operation class.** A node crash differs from a region loss or logical deletion.
5. **Replication serves availability; backup/PITR serves recoverable history.** No single technique protects against every failure.
6. **Point-in-time backups must be consistent within scope.** Shards/systems may sit at different commit positions.
7. **Measure RPO from the latest verified recoverable point**, not from when a job reports completion.
8. **Measure RTO end-to-end**, including detection, preparation, data transfer, replay, business verification, and cutover.
9. **Restoring old data can introduce new errors**: double payments, stale permissions, resurrected deleted data, or consumers skipping events.
10. **Recovery capability is only trustworthy when rehearsed** with datasets, failure domains, access permissions, and SLOs representative of production reality.

**Key takeaway: "Before asking 'how many hours apart should backups run?', ask 'when data is lost, what cannot be lost, how far back can we afford to roll back, and how soon can customers use the service accurately again?'. RPO and RTO are the measurable answers to those last two questions."**
