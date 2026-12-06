# Assessing Replication Lag and Data Divergence Across Replicas

During a data incident, two servers returning different values for the same order does not automatically prove either one is corrupted. A read replica may **simply be catching up to the primary**; an event consumer may be waiting to apply changes; or the data may genuinely have **diverged, been miswritten, lost records, or lost consistency** after failover. Acting hastily—promoting a lagging replica, restoring over the primary, dropping replication slots, or forcing a replay—can turn a freshness issue into permanent data loss.

This lesson belongs to the **Data Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. Its goal is to equip on-call teams to detect and classify impact, organize Incident Command, locate where data is delayed or skewed, mitigate safely, verify recovery, communicate honestly, write blameless postmortems, and improve runbooks and drills.

> **Principle:** **Replication lag is a difference in progress**, whereas **data divergence is a difference in data state** after controlling comparison conditions. Never infer "data loss" from a read replica missing a recent write; nor should you infer "data is right" solely because lag equals 0. Identify the **system of record, timeline/LSN or version, consistency guarantees, write window, and business records**.

PostgreSQL examples, SEV codes, figures, and timestamps in this lesson are for training only. Syntax, stats columns, monitoring privileges, and semantics vary across PostgreSQL versions/deployments, managed DBs, MySQL, SQL Server, and CDC/stream systems. In production, use only tools under approved runbooks and permissions; all SQL queries below are **read-only observations**, not repair or failover commands.

## 1. Before Measuring Lag: Know Which Replicas You Are Comparing

### 1.1. Common Replication Models

| Type | What Is Replicated? | Why Can Copies Differ from Source? | What to Verify |
|---|---|---|---|
| **Physical / WAL streaming** | Storage/log-level DB changes, typically within the same cluster and timeline | Slow receive/apply, standby conflicts, disconnects, catching-up replica | LSN, receive/replay progress, role, timeline, replay state |
| **Logical replication / CDC** | Table/row/event changes per publication, filter, or connector | Table filters, differing schemas, transforms, failed events, ordering, checkpoints, slow consumer | Data contract, table/row filters, event IDs, slots/offsets, sink apply |
| **Application-level replication** | Events or commands between microservices/regions | Retries, out-of-order delivery, version conflicts, idempotency, business rules | Entity ID, version vectors/sequences, system of record, merge logic |
| **Read cache / search index / materialized view** | Secondary representations or aggregated outputs | TTL, invalidation, reindexing, refresh cycles, filtered data | Freshness objective, index generation, source keys/versions |
| **Backup / snapshot** | State at a point in time for recovery | By design lacks changes occurring after the snapshot | Timestamp, consistency point, PITR, and restorability |

Do not call every cache or data warehouse a "replica" in the physical replication sense. They can **transform, filter, or aggregate data**. Comparing two copies with different schemas or expected datasets requires a **data contract** first.

### 1.2. Map of Replication and Read Paths

```mermaid
flowchart LR
    C["Client / API"] --> WR["Primary writer / source of truth"]
    WR --> WAL["WAL / commit log"]
    WAL --> RA["Physical standby A"]
    WAL --> RB["Physical standby B"]
    WR --> OUT["Outbox / CDC"]
    OUT --> BUS["Stream / Queue"]
    BUS --> PROJ["Read model / Search / Analytics"]
    C -.->|"Read routing"| RA
    C -.->|"Read routing"| RB
    C -.->|"Read routing"| PROJ
```

From a user perspective, you must know **which node** served the request. If an API returns stale values from standby A after a prior write ACKed on the primary, the symptom may be **read-after-write inconsistency**, not a lost write.

### 1.3. Four Questions to Answer

1. **What is the system of record?** The writable primary, an independent ledger, or an upstream event source?
2. **What consistency level is expected?** Synchronous/asynchronous, strong/eventual, batch, read-your-writes, RPO, or freshness SLO?
3. **Are progress markers comparable?** Same timeline/epoch/shard/partition, same checkpoint definition, same snapshot logic?
4. **What consequence are users experiencing?** Stale reads, missing just-created writes, wrong results, timeouts, lost ACKed commits, or missed deadlines?

Never begin with "resync everything" before answering these four questions.

## 2. Distinguishing Receive Lag, Flush Lag, Replay Lag, and User Freshness

### 2.1. One Commit Passes Multiple Milestones

In physical streaming replication, progress can be viewed as:

```mermaid
flowchart LR
    P["Primary writes WAL / commit"] --> S["WAL sender transmits"]
    S --> R["Standby receives WAL"]
    R --> W["Standby writes WAL"]
    W --> F["Standby flushes WAL"]
    F --> A["Standby replays/applies"]
    A --> V["Read query sees change"]
```

**Receive**, **write**, **flush**, and **replay** have distinct meanings:

- **Receive progress:** how far into the stream the standby has received. Data may still sit in memory buffers.
- **Write progress:** how far WAL has been written per sender feedback—not yet guaranteed durable per contract.
- **Flush progress:** WAL durably flushed to disk up to the reported position, yet **may not be applied for read queries to see**.
- **Replay/apply progress:** how far the standby has applied WAL; on physical hot standbys, this directly governs visibility of new data.
- **Application visibility:** whether actual queries through routing, transaction snapshots, caches, or read models see the new version.

Even once the **replay LSN** catches up, a client holding an old transaction snapshot or an upstream cache may still return stale data. Proving recovery requires checking **outcomes along the user's actual read path**.

### 2.2. Byte Lag Differs from Time Lag

| Measurement | What It Shows | What It Does Not Prove |
|---|---|---|
| **WAL byte gap** between primary and standby on same timeline | Bytes of WAL separating two progress points | Seconds needed to catch up; number of missing business records |
| **Replication time lag** in appropriate stats | Delay for recent commits to hit reporting milestones | Total data age for all tables/tenants under idle conditions |
| **Last replayed transaction timestamp** | Commit timestamp of the latest applied transaction | That "system time minus this timestamp" equals true lag when idle |
| **Queue/CDC backlog age** | Age of unprocessed work or events per contract | Whether consumer data is right once the backlog empties |
| **Read-after-write visibility delay** | Time after source ACK until a specific read route sees the same entity/version | Freshness across any other dataset |

If the primary produces no writes for an hour, the last replayed transaction timestamp may be an hour old even while the replica is **completely caught up**. Never report "one hour of replication lag" solely from that subtraction.

### 2.3. Three User-Level Delay Concepts

- **Propagation delay:** from source commit/ACK until the copy holds the matching state.
- **Visibility delay:** from commit until a query over the proper route, snapshot, and cache can see the value.
- **Business freshness:** whether data used by a workflow still satisfies its required cutoff.

A revenue report refreshing every 30 minutes may be valid by design, yet using that report to confirm a payment just submitted violates the data contract. **Acceptable lag** must always be judged against the **consumer's specific freshness objective**.

## 3. Consistency, Asynchrony, and Failover Risks

### 3.1. Models That Cannot Be Equated

| Model | Key Property | What Must Be Understood |
|---|---|---|
| **Asynchronous replication** | Primary can ACK before replicas receive/flush/apply | Failing over to a lagging standby can lose primary-ACKed writes |
| **Synchronous replication** | One or more standbys must confirm per commit setting | Know whether waiting on **receive/write, flush, or apply**, quorum rules, and fallback behavior if standbys drop |
| **Eventual consistency** | Once updates stop and faults clear, copies are expected to converge | No promise of immediate visibility for just-created writes; still requires conflict/filter/bug handling |
| **Read-your-writes** | After a client writes successfully, that same client sees the written version | May require routing to primary or version/LSN fencing in read paths |
| **Monotonic reads** | A session never regresses to an older version than already seen | Random routing across replicas with uneven lag can break this guarantee |

Even with synchronous replication enabled at the DB layer, guarantees depend on **actual commit mechanics, transaction semantics, required standby counts, and read routing**. Never assume "sync = every replica is always identical" or "sync = zero data loss under all failure modes."

### 3.2. RPO and RTO Are Different Objectives

- **RPO (Recovery Point Objective):** maximum *acceptable* time-window of data loss during recovery, measured against service commitments. Compare against **ACKed commits** and trustworthy evidence.
- **RTO (Recovery Time Objective):** target duration to restore acceptable service capability, including data correctness per contract.

A standby with tiny lag can still miss **one critical financial transaction**. Conversely, a huge byte gap might hold maintenance WAL and represent zero minutes of business data. **Never convert byte gaps to RPO seconds using a fixed constant.**

### 3.3. Avoiding Split-Brain and Timeline Forks

If the old primary is not fenced when a replica promotes to primary, **two write paths** on diverging timelines can emerge. Comparing LSNs or timestamps alone becomes insufficient:

- Both branches may have accepted distinct transactions.
- Post-fork LSNs **are not a common ordering axis** without verifying timeline history.
- Unreplicated writes on the old primary cannot be "recovered" simply by forcing the new primary onto a higher LSN.
- You must designate the **post-failover system of record**, preserve logs from both sides, and plan authorized reconciliation.

Specifically, **never allow an old primary to rejoin as writable** merely because network connectivity returned. Fencing and rejoining must follow cluster procedures governing write authority and data integrity.

## 4. Measuring Replication Lag on PostgreSQL with Read Queries

Examples assume PostgreSQL exposes the corresponding stats views and the monitoring user holds permissions. Columns and metrics vary by version; consult your runbook and deployed version. Reading metadata can expose hostnames or app names—keep outputs in controlled channels. Values are **instantaneous snapshots**, not substitutes for timestamped time series.

### 4.1. From Primary: Standby Status and WAL Positions

```sql
SELECT
    application_name,
    state,
    sync_state,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn,
    write_lag,
    flush_lag,
    replay_lag
FROM pg_stat_replication
ORDER BY application_name;
```

**Reading the output:**

- `state` and `sync_state` indicate connection status and synchronous-commit role—**they do not prove app reads route to that node**.
- `sent_lsn` is sent progress; `write_lsn` / `flush_lsn` / `replay_lsn` are positions reported back by the standby.
- `write_lag`, `flush_lag`, and `replay_lag` track recent WAL delay across confirmation stages; they may be **NULL** when idle. **NULL does not mean 0 ms.**
- Disconnected replicas may **vanish from the view**. Never report all standbys healthy just because visible rows look good; cross-check node inventory.

You can inspect **estimated WAL byte gaps** up to each reporting standby's replay position on a comparable timeline:

```sql
SELECT
    application_name,
    replay_lsn,
    CASE
        WHEN replay_lsn IS NOT NULL
        THEN pg_wal_lsn_diff(pg_current_wal_lsn(), replay_lsn)
    END AS estimated_replay_gap_bytes
FROM pg_stat_replication
ORDER BY estimated_replay_gap_bytes DESC NULLS LAST;
```

**Limitations:** Send/receive progress updates asynchronously; `pg_current_wal_lsn()` and reported `replay_lsn` are not sampled atomically. Byte gaps are meaningful only on **comparable lineages/timelines** and do not measure business correctness. Values fluctuate heavily under bursty WAL workloads.

### 4.2. On Standby: How Far Has It Received and Replayed?

```sql
SELECT
    pg_is_in_recovery() AS is_standby,
    pg_last_wal_receive_lsn() AS last_received_lsn,
    pg_last_wal_replay_lsn() AS last_replayed_lsn,
    pg_last_xact_replay_timestamp() AS last_replayed_commit_time;
```

If the node is a standby receiving WAL, check the receive–replay delta:

```sql
SELECT
    pg_last_wal_receive_lsn() AS receive_lsn,
    pg_last_wal_replay_lsn() AS replay_lsn,
    CASE
        WHEN pg_last_wal_receive_lsn() IS NOT NULL
         AND pg_last_wal_replay_lsn() IS NOT NULL
        THEN pg_wal_lsn_diff(
            pg_last_wal_receive_lsn(),
            pg_last_wal_replay_lsn()
        )
    END AS received_but_not_replayed_bytes;
```

If `received_but_not_replayed_bytes` is large and growing, look for an **apply/replay** bottleneck. If receive stalls, check **network, sender, or WAL availability** first. However, when the primary is idle or the standby stopped receiving WAL, a single snapshot cannot pinpoint the cause.

**Important warning:** `pg_last_xact_replay_timestamp()` shows the timestamp of the last replayed transaction, **not an accurate lag clock**. When the primary has no new commits, an old timestamp is normal. If node clocks skew, subtracting timestamps creates illusory lag.

### 4.3. On Standby: WAL Receiver Details

```sql
SELECT
    status,
    sender_host,
    latest_end_lsn,
    latest_end_time,
    last_msg_receipt_time
FROM pg_stat_wal_receiver;
```

If zero rows appear, determine whether the **node is not receiving WAL via this mechanism, configured differently, or has an inactive receiver connection**—do not blindly infer primary health. `last_msg_receipt_time` shows recent message receipt, **not how stale user-visible data is**.

### 4.4. On Primary: Replication Slots and WAL Retention Risks

```sql
SELECT
    slot_name,
    slot_type,
    active,
    restart_lsn,
    confirmed_flush_lsn
FROM pg_replication_slots
ORDER BY slot_name;
```

- `restart_lsn` indicates the oldest WAL position the primary may need to retain for that slot.
- `confirmed_flush_lsn` follows logical slot semantics and can be NULL for other slot types.
- Inactive or slow slots **can hold WAL**, creating disk space pressure.
- A slot retaining large WAL does not prove consumer data loss; inspect state, retention, checkpoints, and subscribers/sinks.

**Never drop slots or force checkpoints purely to free disk space** without analyzing replay capability, backups, RPO, and dependent systems. Managed databases or proxies expose different views and require appropriate owners.

### 4.5. Conflict Counters on Hot Standbys

In PostgreSQL, read queries on a standby can conflict with WAL application, delaying replay or canceling queries per configuration:

```sql
SELECT
    datname,
    confl_lock,
    confl_snapshot,
    confl_bufferpin,
    confl_deadlock
FROM pg_stat_database_conflicts
WHERE datname = current_database();
```

Cumulative counters require comparing **deltas over matching windows and reset timestamps**—never mistake a large lifetime count for active conflicts. Long reporting queries on standbys, recovery delay settings, and workload create a trade-off between **read stability** and **replica freshness**. Never kill long read queries blindly without assessing business impact.

## 5. Interpreting Lag Correctly: Scenarios Easy to Misread

### 5.1. No New Writes, Yet Replay Timestamp Looks Old

**Observation:** `pg_last_xact_replay_timestamp()` is 11:00 while wall time is 12:00; the primary had zero new business commits since 11:00.

**Do not conclude:** "The replica is exactly one hour behind."

**What to do:** Compare receive/replay LSNs against the primary on the right lineage, check WAL generation, recent message receipts, and test a committed version/transaction. Without new changes, "last commit age" is high while **actual replication lag is zero**.

### 5.2. Large WAL Byte Gap with Unclear Business Impact

**Observation:** A 2 GB gap follows a massive WAL-generating batch; recent checkout transactions are still served from the primary.

**Interpretation:** There is backlog to catch up, yet severity depends on **whether the replica serves critical reads**, whether emergency failover is needed, whether WAL risks eviction before retention, and whether consumers miss freshness objectives.

Never conclude "2 GB equals 20 minutes of data loss." Catch-up time depends on WAL generation rate, network, disk, replay speed, and competing workload.

### 5.3. Lag = 0 Yet Business Outcomes Remain Wrong

This happens when:

- The system of record already holds **wrong values**, and the replica faithfully copied those wrong values.
- Read paths hit **caches** or old transaction snapshots.
- Logical replication uses **filters/transforms** omitting needed entities.
- A newly promoted copy sits on a **different timeline**, making progress incomparable.
- Consumers skipped failed events to drain the backlog.
- Lag metrics cover one subscription/partition while users read another dataset.

Therefore, separate **pipeline caught up** from **business state reconciled**.

### 5.4. Partitions and Regions Have Different Lag

A global average easily masks localized failure. Slice by:

- Replica/node, region/AZ;
- Shard, partition, logical subscription;
- Replicated table/entity or publication;
- Application, tenant, or journey type;
- Peak windows and read-routing paths.

One tenant suffering a total outage reading replica B can be severe even while other replicas look fine. Never infer scope from a single global metric.

## 6. From "Lagging Replica" to "Divergent Data": Classification

### 6.1. Five Discrepancy Types to Identify

| Type | Example | Distinction |
|---|---|---|
| **New writes unseen yet (expected lag)** | Primary holds order version 8; standby replayed to version 7 | Copy has not reached matching progress; can catch up if logs exist |
| **Missing records after catch-up (missing)** | Both verified at same consistency point, yet replica lacks an in-contract order | Investigate filters, copy errors, real data loss, or invalid comparison conditions |
| **Value mismatch after progress aligns (mismatch)** | Same order and version, yet amounts differ | Risk of corruption, differing transforms, local writes, or inconsistent snapshots |
| **Extra/duplicate records (extra/duplicate)** | Consumer replay creates two projections for one event | Idempotency, key mapping, filter/soft-delete, or merge semantics |
| **Post-fork divergence (divergence)** | Old and new primaries both accepted writes after failover | Cannot resolve by "waiting for lag to hit 0"; must reconcile both branches and designate source of truth |

No single label is mandatory. An incident can be **stale** in one shard, **incorrect** in a read model, and risk **loss** post-failover simultaneously.

### 6.2. Data Differences Can Be Completely Legitimate

- Snapshots captured at **two different times**.
- Logical replication intentionally excludes certain tables, columns, or tenants.
- Analytical pipelines convert units, schemas, states, or aggregate rows.
- Approved differing TTL, retention, or deletion policies.
- Open client transactions reading from older isolation snapshots.
- "Committed" data existing only in a business step not yet ACKed per contract.

Before calling something corruption, verify **both datasets are supposed to match under the data contract and at the same consistency point**.

### 6.3. "Not Seen on Replica" Does Not Prove a Lost Write

A typical sequence:

1. Client writes order `ORD-42`; primary ACKs.
2. Client immediately reads from an async standby.
3. Standby has not replayed that commit yet and returns "not found."
4. Moments later the standby catches up and the order appears.

This is **read-after-write inconsistency** if the client contract requires immediate visibility—not proof the primary lost the order. Mitigations include **routing verification reads to the primary**, session stickiness, or waiting for the required progress/version—subject to capacity, permissions, and consistency policy.

### 6.4. Do Not Compare Timestamps When You Need Versions

Two rows sharing the same `updated_at` do not guarantee identical content when timestamps have coarse resolution, clock skew, or same-tick updates. Nor is `MAX(updated_at)` full proof: one fresh row can mask thousands of unsynced older rows.

Prefer **primary keys, transaction/version IDs, commit markers, event sequences, and consistently defined digests**. Digests must run on **identically normalized data**—never checksum two differing schemas and label every mismatch corruption.

## 7. Workflow to Reconcile Two Replicas Without Causing Further Harm

### 7.1. Before Comparing: Lock Down Scope and Consistency Point

Document at minimum:

1. **System of record** and read-only role of the replica; which timeline/epoch holds write authority.
2. **Dataset and data contract:** tables, tenants, keys, filters, columns, deletes/retention, conversions.
3. **Consistency point:** commit LSN, transaction version, event checkpoint, or aligned snapshot time.
4. **Expected set:** ACKed writes required to appear at the consumer at that point.
5. **Verification set:** at-risk tenants, partitions, shards, and windows.
6. **Safe comparison conditions:** consistent snapshots, query throttling, production impact.
7. **Confidence level and unreconciled gaps.**

For **PostgreSQL physical standbys**, testing at a specific WAL point requires verifying the standby is on the **same valid timeline** and has replayed at or past that point, with both sets read under consistent snapshot conditions. Never run two independent queries while the primary keeps writing and blame every delta on corruption.

For **logical replication**, checkpoints/LSNs alone are insufficient if publication filters, initial snapshots, transforms, or apply failures altered the expected dataset.

### 7.2. Multi-Level Comparison Design

- **Level 1 — Coverage:** do both sets cover the expected tenants, partitions, schemas/versions, and time ranges?
- **Level 2 — Count/aggregate:** do valid record counts and totals align? Use only for initial anomaly detection.
- **Level 3 — Key sets:** which IDs appear on one side but are absent on the other?
- **Level 4 — Version/digest:** for identical IDs/versions, do business field contents differ?
- **Level 5 — Business invariants:** do monetary totals, transaction states, tenant constraints, and relational completeness hold?
- **Level 6 — User outcomes:** do queries over the real read route return fresh, accurate results rather than just matching two snapshots?

**Matching `COUNT`s across two tables never proves matching ID sets:** one side could be missing 10 IDs and carry 10 extra ones.

### 7.3. SQL to Compare Two Safely Exported Snapshots

To avoid assuming PostgreSQL joins two live nodes directly via plain SQL, this example **applies only in an isolated reconciliation environment**, where the data owner supplied two secured snapshots at the **same consistency point** and under the same data contract:

- `primary_snapshot(tenant_id, entity_id, entity_version, value_digest)`;
- `replica_snapshot(tenant_id, entity_id, entity_version, value_digest)`.

`value_digest` is computed using identical data normalization rules without exposing sensitive plaintext in broad channels.

```sql
SELECT
    COALESCE(p.tenant_id, r.tenant_id) AS tenant_id,
    COALESCE(p.entity_id, r.entity_id) AS entity_id,
    CASE
        WHEN p.entity_id IS NULL THEN 'ONLY_ON_REPLICA'
        WHEN r.entity_id IS NULL THEN 'ONLY_ON_PRIMARY'
        WHEN p.entity_version IS DISTINCT FROM r.entity_version
            THEN 'VERSION_MISMATCH'
        WHEN p.value_digest IS DISTINCT FROM r.value_digest
            THEN 'CONTENT_MISMATCH'
        ELSE 'MATCH'
    END AS comparison_result
FROM primary_snapshot AS p
FULL OUTER JOIN replica_snapshot AS r
  ON p.tenant_id = r.tenant_id
 AND p.entity_id = r.entity_id
WHERE COALESCE(p.tenant_id, r.tenant_id) = :tenant_id
ORDER BY entity_id
LIMIT 100;
```

**Limitations:** Assumes `(tenant_id, entity_id)` is unique and non-NULL in both sets. If duplicate keys exist, check them separately first; `FULL OUTER JOIN` can multiply rows. `LIMIT 100` is a display sample only, **not a total mismatch count**. If snapshots do not genuinely share a consistency point, `ONLY_ON_PRIMARY` may simply reflect writes after the replica's snapshot. Digest rules and data permissions must be standardized beforehand.

### 7.4. Counting Discrepancies Without Exposing Raw Data

Inside that same reconciliation environment, aggregate counts by classification instead of pasting millions of IDs into chat. For large datasets:

- Split into **partition/range/hash buckets** by key and compare bucket counts/digests first.
- Expand only mismatched buckets, storing detailed IDs in access-controlled repositories.
- Reconcile **duplicates, soft deletes, and version conflicts** before drawing conclusions.
- Record snapshot points, normalization algorithms, and coverage; use independent checksums if helpful.
- Never trust a short hash blindly: collisions or serialization differences can produce false findings.

## 8. Locating the Lag Bottleneck: Sender, Network, Receiver, or Replay?

### 8.1. Pinpointing the Bottleneck Stage

| Observation | Where to Look Next | Additional Evidence |
|---|---|---|
| Primary WAL keeps growing while `sent_lsn` stalls | Sender, network, or replication link | Sender state, cross-region network, WAL sender capacity |
| WAL sent, yet standby fails to receive/flush | Network, standby disk/I/O, receiver | Receiver messages, bandwidth, disk/I/O, storage space |
| Receive/flush advances, yet replay stalls | Apply/replay, recovery conflicts, standby resources | Receive−replay gap, conflict counters, I/O/CPU, long read queries |
| All LSNs caught up, yet app reads stale data | Routing, transaction snapshots, caches, read models | Serving node, cache freshness, query isolation |
| Logical subscription lagging | CDC connector, schemas, events/filters, consumers/checkpoints | Subscription workers, DLQs, apply errors, publication rules |
| Replica missing from sender view | Disconnected, node down, stale inventory, wrong deployment | Cluster topology, receiver logs, node health |

**Never equate a healthy primary with healthy replication.** The primary can keep ACKing writes while standbys disconnect, silently widening failover/RPO risk.

### 8.2. Common Causes

- Unstable cross-region network with throughput below WAL generation rate.
- Slow standby disk, low capacity, or IOPS bottlenecking replay/apply.
- Long reporting queries on a hot standby triggering recovery conflicts or throttling replay.
- Batches/migrations producing sudden WAL spikes.
- Physical standbys bottlenecked by CPU/memory/storage; logical consumers bottlenecked by transforms, locks, or indexes.
- Schema drift breaking applies, growing dead-letter queues, and stalling checkpoints.
- Lagging replication slots retaining WAL and pressuring the primary.
- Reconnect/backfill catch-up storms post-outage hurting user queries.
- Retention/checkpoint limits too short, purging needed WAL.
- Split-brain, leader-management bugs, or unauthorized local writes on a replica.

Never resize instances, restart nodes, or skip data from a single chart. **Bottleneck location and side effects** must be verified.

### 8.3. Lag Growing Even While the Replica Is Replaying

A replica may replay at **50 MB/s** while the primary generates WAL at **80 MB/s**, meaning the backlog grows roughly 30 MB/s under simplified assumptions. That trend does not converge at current load; evaluate shedding non-critical source load, scaling replica capacity, or shifting routing/workloads per policy.

Conversely, if the primary generates 20 MB/s and the replica replays 50 MB/s, the backlog can shrink, yet **time to catch up** still hinges on load fluctuations, bottlenecks, I/O latency, and replay safety. Never promise an exact ETA without reliable trend data.

## 9. Logical Replication and CDC Specifics Requiring Separate Checks

### 9.1. Why "Event Received" Is Not Enough

A CDC pipeline typically passes through:

```mermaid
flowchart LR
    DB["Source commit"] --> CAP["CDC capture"]
    CAP --> Q["Broker / Queue"]
    Q --> CONS["Consumer receives"]
    CONS --> APPLY["Sink applies successfully"]
    APPLY --> VIEW["User sees result"]
```

An event can reach the broker without being applied; be applied and overwritten by an older event; or see `checkpoint advanced` after skipping a failing event. Therefore measure:

- Capture progress from source logs and remaining log retention;
- Lag by event ID/partition;
- **Last applied source version/transaction ID** at the sink;
- Retries/DLQs, schema errors, and filters;
- Correctness post-transform, merge, and deduplication;
- Read freshness at the final consumer.

### 9.2. Dedicated Pitfalls

- **Initial snapshot incomplete:** some tables populated while others are not.
- **Misconfigured publication/filters:** records legitimately excluded by config look "missing" to consumers.
- **Incompatible schema changes:** consumers reject messages or apply wrong fields.
- **At-least-once delivery:** reprocessing creates duplicates if not idempotent.
- **Out-of-order arrivals:** old events arrive after newer writes; requires sequence/version guards.
- **DDL and data:** logical replication does not automatically sync all DDL/schema changes like physical replication.
- **Slot/backlog retention:** source stays up while WAL no longer holds history for an old replay path.

Never resolve a logical apply incident merely by checking `pg_stat_replication` and claiming subscribers look good. Check dedicated connector/subscription, sink, and business-data telemetry.

### 9.3. When to Re-Seed or Rebuild?

A copy may require rebuilding if replay logs were lost, checkpoints cannot be trusted, or sink corruption is too complex for selective repair. However, re-seeding/rebuilding can:

- Put heavy load on the source;
- Keep the replica offline or stale longer;
- Create duplicates and side effects if replays lack idempotency;
- Overwrite valid updates at the sink;
- Alter replication slots, checkpoints, and retention.

Proceed only with a **verified plan, snapshot/consistency point, system of record, data-preservation rules, and approvals**—never drop and rebuild mid-investigation.

## 10. Assessing User Impact and Incident Severity

### 10.1. Technical Metrics Must Tie to User Journeys

| Observed Metric | Impact Question |
|---|---|
| Replica replay gap growing | Are critical read requests routed to this replica? |
| Read-after-write failures | Can users who just created an order view it to pay or confirm? |
| Dashboard updating slowly | Does the report have a deadline or drive live decisions, or is it scheduled batch? |
| Logical consumer lag growing | Are downstream transactions stalled, partners missing files, or visible values wrong? |
| Failover candidate lagging | If the primary fails, do ACKed writes risk loss beyond RPO? |
| Replica numbers differ from primary | Were comparisons at the same snapshot/data contract? Is billing or authorization wrong? |

Never infer severity from a universal threshold like "30 seconds lag = SEV2." One second of corrupted access permissions can be far worse than a 20-minute lag on a low-priority dashboard.

### 10.2. Four Impact Categories to Track Separately

1. **Availability:** do read/write requests complete on time?
2. **Freshness:** is the copy fresh enough for consumers/journeys?
3. **Correctness/completeness:** at the same consistency point, do records match the source and invariants?
4. **Durability/failover risk:** which ACKed writes are absent on candidates and risk loss if the primary fails?

An incident might cause zero user errors today while **elevating failover data-loss risk**. That drives action priority and coordination; policy severity must separate **confirmed consequences** from **potential risk**.

### 10.3. Avoid Wrong Denominators

Never say "100% of replicas are healthy" when only 2 of 3 remain connected. Never say "0 lost transactions" without checking the ACKed transaction set. Stale-read rates must divide by **eligible read attempts per route/tenant/window**, not total API traffic. For unique users, deduplicate by identity—one user retrying 10 times is not 10 affected users.

## 11. Incident Command: Investigation and Decision Loop

### 11.1. Role Assignment

| Role | Responsibilities |
|---|---|
| **Incident Commander (IC)** | Define impact, severity/priority per policy, coordinate routing/mitigation changes, review gates, and comms |
| **Database/Replication Lead** | Analyze topology, LSNs/timelines, slots/receivers/replay, failover safety, and DB action authority |
| **Application Owner** | Identify which nodes serve reads, caches/snapshots, read-after-write behavior, and user journeys |
| **Data/CDC Owner** | Verify system of record, logical filters, event IDs, completeness, version conflicts, and reconciliation |
| **SRE/Infrastructure** | Network/disk/CPU, capacity, monitoring freshness, cross-region links, and backlogs |
| **Business/Security Owner** | Confirm freshness objectives, business harm, monetary/permission errors, and related obligations |
| **Comms/Scribe** | Timeline, decisions, updates, unknowns, notification channels, and handoffs |

Small teams may combine roles, yet separate **who proposes role/route/failover changes**, **who holds approval authority**, and **who verifies data impact**.

### 11.2. Bridge Investigation Tree

```mermaid
flowchart TD
    A["Users see stale/divergent data"] --> B["Identify source, read route, node, data contract"]
    B --> C{"Do both copies share consistency point and timeline?"}
    C -->|"No"| D["Measure receive/flush/replay lag and snapshot/version"]
    D --> E{"Is replica catching up?"}
    E -->|"No"| F["Locate sender/network/receiver/replay/slot/CDC bottleneck"]
    E -->|"Yes"| G["Check read-after-write and freshness SLO"]
    C -->|"Yes, verified"| H["Compare keys/versions/digests and invariants"]
    H --> I{"Mismatch beyond contract?"}
    I -->|"Yes"| J["Stop spread, preserve evidence, find source of truth, do not merge rashly"]
    I -->|"No"| G
    F --> K["IC selects authorized mitigation, weighs RPO/failover risk"]
    J --> K
    G --> K
    K --> L["Verify user outcome, correctness, backlog, durability"]
    L --> M{"Recovery criteria met?"}
    M -->|"No"| B
    M -->|"Yes"| N["Monitoring/resolved per policy, retain history"]
```

This diagram prioritizes **defining the problem accurately**. If sensitive data risks leaking across tenants or split-brain writes are active, trigger specialized containment and authority **immediately** without waiting for full reconciliation.

### 11.3. Six Decision Steps

**Step 1 — Verify impact:** Who reads where, what entities/versions they see, and how fresh data must be.

**Step 2 — Check topology:** Current primary/candidates, cluster generation/timeline, status of missing replicas.

**Step 3 — Pinpoint lag or mismatch:** Measure WAL/CDC progress, observation gaps, test ID-specific read-after-write, and compare at the same consistency point if corruption is suspected.

**Step 4 — Preserve evidence:** Snapshots/logs/LSNs/timelines, replication slots, transaction IDs, route configs, and decision logs in authorized stores.

**Step 5 — Select mitigation:** Adjust read routing, isolate bad read models, reduce load, or clear bottlenecks; failover/rebuild only after weighing RPO, authority, and recovery plans.

**Step 6 — Verify business outcomes and communicate:** Confirm fresh/accurate data along user paths, check retries/backlogs, note residual impact, and set review checkpoints.

## 12. Mitigating Lag Without Losing or Corrupting Data

### 12.1. Option Matrix

| Situation | Candidate Measures | Must Verify |
|---|---|---|
| Read replica lagging while primary healthy | Temporarily route **consistency-sensitive reads** to primary; keep tolerant reads on suitable replicas | Primary capacity, latency, permissions, no load amplification |
| Replay slowed by long report queries | Defer/limit reporting workloads on standby per runbook | Report impact, conflicts, lag trend, user SLOs |
| Network/receiver interrupted | Restore approved connectivity/config; watch WAL retention | No needed WAL lost; replay resumes safely |
| WAL backlog rising from heavy writes | Shed non-critical writes/batches; scale capacity safely | Deadlines, queue retention, never drop/skip transactions |
| CDC connector schema error | Isolate bad events, fix schema mapping, test idempotent replay | No dropped records; post-apply correctness |
| Read model holds bad values | Stop publishing/routing bad copies; reconcile good source and repair selectively | Protect clean data, ordering/versioning, downstream |
| Failover candidate lagging notably | Weigh candidates and RPO prior to promote; avoid unfenced promotions | Unreplayed ACKed commits, timeline, leader authority |
| Split-brain suspected | Trigger leader fencing, evidence preservation, and security/data owners | Single authorized writer; preserve both branches for reconciliation |

### 12.2. Routing Reads to Primary Can Create a New Bottleneck

Sending all read traffic from multiple replicas onto the primary can overload it, raise commit latency, and widen the outage. Instead:

- Separate **reads requiring fresh writes** from reads tolerating staleness per data contract.
- Scope routing overrides by user, session, or tenant rather than shifting all traffic needlessly.
- Maintain a capacity budget, rate limits, and a rollback plan.
- Monitor DB CPU/I/O, connection pools, locks, p95/p99, and impact on the write path.
- Inform stakeholders clearly when operating in degraded mode.

A workaround cutting user exposure to stale data **does not prove the replica is fixed**.

### 12.3. Never Reduce Lag by Dropping Data

Dangerous actions without planning and authority:

- Dropping slots to free WAL retention and destroying needed replay history.
- Advancing checkpoints/offsets past unapplied messages.
- Re-seeding over a replica without preserving a branch holding valid writes.
- Promoting a standby missing ACKed writes while claiming RPO=0.
- Enabling writes on an old node post-failover without proper fencing/rejoin.
- Running non-idempotent backfills/replays that duplicate transactions or revert states.
- Comparing two mismatched-time snapshots and bulk-fixing false "mismatches."

**Containment** like isolating a read route can occur early under authority; **repair, rebuild, or promotion** are major decisions with heavy trade-offs and approval gates.

## 13. Failing Over When Replicas Lag: A Decision with Data Consequences

### 13.1. What to Know Before Promoting

Evaluate candidates on:

- Current role, **timeline/epoch**, and WAL source.
- **Receive/flush/replay** positions vs. the primary at a comparable consistency point.
- Whether **writes ACKed on the primary have not reached the candidate**, given commit semantics.
- Whether those writes can be recovered from other logs, client journals, outboxes, or partners.
- Whether committed RPO and business impact of the gap are acceptable.
- Whether the old primary is **fenced** to prevent dual writers.
- Whether the candidate has sufficient capacity, credentials, network routes, and dependencies.
- Whether plans exist for evidence preservation, rejoining, rollback, and post-failover reconciliation.

If the primary is completely gone, you cannot always determine every unreplicated commit. State **certainty and write-loss risk explicitly**. Never mask it by reporting "replication lag=0" after switching primaries, as old metrics no longer share the same reference point.

### 13.2. Illustrative Timeline

| Time | Event | Meaning |
|---|---|---|
| **10:00** | Primary commits and ACKs order 101 | Source holds evidence of committed write |
| **10:00:01** | Standby A replayed up to before order 101 | A lacks the new write; at risk if promoted immediately |
| **10:00:02** | Primary loses connectivity yet may still be writing | Must verify role/fencing |
| **10:00:05** | Team proposes promoting A | Must check RPO, missing-log recovery options, and approvals |
| **10:00:20** | Candidate selected per procedure after checks | Do not claim all ACKs exist on candidate before reconciling |
| **Post-failover** | Clients read/write against new primary | Check ACKed transactions, timeline forks, and read-after-write |

Promoting A before it has order 101 means the order may **vanish post-failover** even though the client received an ACK from the old primary. That creates **risk/loss requiring reconciliation**—waiting for A to "replay more" cannot restore absent WAL.

### 13.3. Post-Failover Recovery

- Preserve logs from the old primary, candidate, and leader-election/fencing systems.
- Verify a single valid writer and that clients routed properly.
- Reconcile ACKed transactions in the risk window using independent IDs/sources.
- Distinguish data needing **replay/merge** from data already re-committed on the new primary.
- Handle pending/duplicate transactions and approved monetary/partner adjustments.
- Verify new/rejoined replicas sit on the right timeline and meet the data contract.
- Keep peak severity and an honest decision timeline.

**Never bring an old node back simply by restarting its service** if it holds a divergent WAL branch; rejoining requires proper procedures, backups, and database owner approval.

## 14. Eight Operational Scenarios for Classification Practice

### Scenario A — User Does Not See Just-Created Order on Read Replica

**Observation:** Order creation returns success; the order history page reads standby B and returns "not found" for several seconds.

**Classification:** Likely **read-after-write visibility lag**. Not proof the order was lost.

**Checks:** Order ID on source, read routing, version/commit markers, B's replay progress, and page freshness objectives.

**Mitigation:** Route consistency-sensitive reads via primary or version-fenced paths if capacity and policy permit; review UX.

**Recovery:** Users read back their orders reliably, affected cohorts stop hitting read-your-writes errors, and zero retry duplicates occur.

### Scenario B — Standby Replay Timestamp Looks Old Despite Zero New Transactions

**Observation:** Monitoring alerts "50 minutes lag" by subtracting last replayed commit timestamp from now; the primary is idle.

**Classification:** Likely a **false positive on time lag**.

**Checks:** WAL positions on the same timeline, actual commit counts, and receiver health; separate "last commit age" from replication progress.

**Mitigation:** Fix the metric/alert rule; do not restart the standby just to bump timestamps.

**Recovery:** SLIs measure accurately across idle and active periods, with synthetics confirming visibility.

### Scenario C — Large Batch Generates WAL Faster Than Replay Capacity

**Observation:** Primary produces WAL at 80 MB/s during a batch while standby replays ~50 MB/s; the gap climbs steadily.

**Classification:** **Growing replication backlog**, not automatic data loss.

**Checks:** Per-node receive/flush/replay, disk I/O, network, query conflicts, slot retention, and time remaining before cutoffs.

**Mitigation:** Throttle non-critical batches or adjust resources under authority, ensuring zero log loss.

**Recovery:** Gap shrinks, replicas hit freshness objectives under business load, and users remain unharmed by batch throttling.

### Scenario D — Time-Skewed Primary/Standby Snapshots Create False Mismatch

**Observation:** Exports at 11:00 from primary and 10:58 from standby show 2,000 orders only on the primary.

**Classification:** **Insufficient evidence to conclude corruption.**

**Checks:** Consistency points, commit timestamps, receive/replay LSNs, and data contract alignment; did 2 minutes of valid writes happen between them?

**Mitigation:** Do not run a script syncing 2,000 rows. Pull snapshots at a consistent point/watermark and compare keys/versions.

**Recovery:** Discrepancies resolve as expected lag or genuine mismatch; no clean data is overwritten.

### Scenario E — Logical CDC Checkpoint Advances While Sink Misses Events

**Observation:** Consumer checkpoint rises and dashboard lag=0, yet reconciliation finds missing orders in the index.

**Classification:** Likely a **completeness/correctness issue**, not mere lag.

**Checks:** Publication filters, schema errors, DLQs, offset semantics, event IDs, idempotency, and committed source sets.

**Mitigation:** Prevent uncontrolled event skipping, protect DLQs/logs, fix mappings, and reprocess scoped sets with version guards.

**Recovery:** Key sets and invariants match the system of record; read models hit freshness objectives and user queries succeed.

### Scenario F — Failover Candidate Has Small Lag Yet Misses Critical Transaction

**Observation:** Candidate trails the primary by just a few commits, yet one commit is a large ACKed payment.

**Classification:** **High durability/failover risk** despite small technical lag.

**Checks:** Commit semantics, LSN/timeline, transaction IDs, independent payment sources, log recoverability, and RPO.

**Mitigation:** Make the failover decision with proper authority and documented trade-offs; never promote on a byte threshold alone.

**Recovery:** Target transactions reconciled, pending/lost/duplicate cases handled, single valid writer, and accurate data on the new serving path.

### Scenario G — Old Primary Keeps Writing After Replica Promotion

**Observation:** Both nodes accept writes from parts of the app due to a network partition; records carry divergent versions.

**Classification:** **Split-brain / data divergence** risking data destruction, not normal replication lag.

**Checks:** Leaders/epochs/fencing, routing, timelines, transaction sets on each branch, and business outcomes.

**Mitigation:** Trigger dual-writer prevention under authority and preserve evidence on both sides; never force blind one-way syncing.

**Recovery:** Designate system of record, execute controlled merge/correction, verify invariants, and stabilize a single write path.

### Scenario H — Long Reporting Query Blocks Standby Replay

**Observation:** A massive query holds a snapshot on the hot standby; WAL keeps arriving, replay lag climbs, and other reads see stale data.

**Classification:** **Replay contention / standby conflict** impacting freshness.

**Checks:** Receive−replay gap, recovery conflict counters, query duration, standby settings, and reporting needs.

**Mitigation:** Report owner/DBA consider shifting workloads or managing queries per policy; never kill queries blindly without knowing impact.

**Recovery:** Reports have a safe path, replica catches up, and per-tenant read SLIs pass.

## 15. Communicating When Unsure Whether a Copy Is "Stale" or "Wrong"

### 15.1. Avoid Assertions Exceeding Evidence

| Premature Claim | Substantiated Phrasing |
|---|---|
| "Customer data is lost" when replica misses order | "A read path is returning data slower than the source; we are reconciling confirmed write states" |
| "Lag is 0 so data is right" | "Replication progress has caught up per current metrics; we are verifying business values and completeness" |
| "Lost 10 minutes of data" from last replay timestamp | "Last replayed commit timestamp is 10 minutes ago; cannot conclude a data gap before checking new commits" |
| "Failover is 100% safe, only a few bytes behind" | "Checking ACKed commits and candidate RPO prior to failover decision" |
| "Recovered after promote" before reconciliation | "New primary is serving; verifying transaction consistency and residual post-failover impact" |
| "Two copies diverged" from mismatched-time snapshots | "Current comparison does not share a consistency point; gathering equivalent evidence before concluding" |

### 15.2. Incident Update Template

> **14:20 ICT — East region read replica freshness degraded**
>
> **Confirmed:** Order history read API routes to standby B; a subset of primary-ACKed orders has not appeared on this read path during 14:12–14:18. B's receive/replay progress trails the primary; shared lineage is under verification.
>
> **Unknowns:** Whether any ACKed commits are absent from the system of record; whether API caches contribute to staleness; impact of upcoming batches.
>
> **Mitigation:** Restricted consistency-critical reads to verified routes while watching capacity; standby not promoted or rebuilt.
>
> **Workstreams:** DBA checking sender/receiver/replay and WAL retention; app owner verifying routing; data owner reconciling order IDs; IC assessing severity by real impact.
>
> **Next update:** After commit-milestone reconciliation and end-to-end freshness measurement across affected cohorts.

External updates must focus on **which features show unrefreshed data and expected next update time**, without claiming data loss prematurely. When money, sensitive data, or improper access apply, external notices require authorized approval per process.

## 16. Runbook and Evidence Record Templates

### 16.1. Illustrative Incident Record YAML

This is a **learning sample**, not a production schema or active policy:

```yaml
incident_id: INC-REPLICATION-EXAMPLE
module: DEVOPS_INCIDENT_MANAGEMENT
state: investigating

classification:
  severity_current: "Per organization policy"
  confidence: medium
  peak_severity: "Retained post-decision per policy"

data_contract:
  source_of_truth: primary-transaction-db
  consumer: orders-read-api
  freshness_objective: "Per business requirement"
  read_your_writes_required: true

topology:
  primary: "primary-a"
  replica_under_review: "standby-b"
  replication_type: physical_streaming
  source_timeline: "Verifying"
  target_timeline: "Verifying"
  read_route: "East region orders history"

lag_evidence:
  observed_at: "14:20 ICT"
  primary_wal_position: "Evidence reference"
  standby_receive_lsn: "Evidence reference"
  standby_flush_lsn: "Evidence reference"
  standby_replay_lsn: "Evidence reference"
  byte_gap: "Measured if same timeline and sufficient samples"
  replay_timestamp: "Not used alone to calculate lag"
  receiver_health: "Verifying"
  telemetry_freshness: "Requires dashboard cross-check"

consistency:
  comparison_point: "Insufficient criteria to conclude"
  confirmed_stale_entities: 42
  confirmed_missing_after_catchup: unknown
  confirmed_content_mismatch: unknown
  source_acknowledged_transactions: "Reconciling"
  failover_rpo_risk: "Assessing"

response:
  incident_commander: ic-oncall
  replication_owner: db-oncall
  application_owner: orders-oncall
  data_owner: orders-data-owner
  mitigation: "Route consistency-critical reads over verified path"
  promotion_authorized: false
  rebuild_authorized: false
  next_review: "After verifying timeline and consistency point"

recovery_gates:
  user_reads_fresh: pending
  snapshots_comparable: pending
  entity_versions_reconciled: pending
  wal_or_cdc_backlog_safe: pending
  failover_risk_assessed: pending
  residual_work_owned: pending
```

Never put passwords, tokens, or raw customer data in widely shared records. Real incidents require timezone-aware absolute timestamps, evidence IDs, approvals, and exact metric definitions.

### 16.2. Investigation Pseudocode

```text
impact = measure_user_reads_and_business_deadlines()
topology = identify_primary_replicas_routes_and_timelines()

if not topology.has_comparable_lineage:
    record_unknown_lag_comparison()
    escalate_to_database_owner_before_failover()

lag = observe_sender_receiver_flush_replay_and_cdc_progress()

if lag.is_increasing:
    locate_sender_network_receiver_or_apply_bottleneck()
    protect_wal_retention_and_replication_evidence()

if business_values_differ:
    establish_source_of_truth_and_consistency_point()
    compare_keys_versions_digests_and_business_invariants()

    if difference_explained_by_expected_lag:
        mitigate_read_visibility_per_contract()
    else:
        preserve_both_snapshots_and_investigate_divergence()
        do_not_merge_or_rebuild_without_authorization()

if failover_considered:
    verify_fencing_timelines_acknowledged_commits_and_rpo()
    request_authorized_decision_with_tradeoffs()

verify_user_outcome_correctness_freshness_and_stability()
record_current_and_peak_severity_by_policy()
update_communication_owners_and_next_review()
```

This pseudocode executes no production actions; "lag=0" never auto-triggers promotion or resolution.

## 17. Recovery Verification Gates and Data Protection

### 17.1. Six Criteria to Verify

| Gate | Required Evidence |
|---|---|
| **G1 — Topology and write authority** | Single valid writer, clear nodes/routes/timelines; old node properly fenced/rejoined if failover occurred |
| **G2 — Replication progress** | Receive/flush/replay or CDC/apply caught up to target milestone; no unmanageable growing backlog |
| **G3 — User freshness** | Previously failing cohorts read accurate versions on time per data contract; read-after-write met if required |
| **G4 — Correctness/completeness** | Key sets, versions, and invariants reconciled at same consistency point; zero unmanaged mismatches |
| **G5 — Durability/RPO** | ACKed commits in incident window reconciled, or loss/duplicates handled via owner-approved decision |
| **G6 — Stability and handoff** | Capacity, WAL retention, slots, network, replay/CDC, and residual tasks owned, with re-escalation triggers and consistent comms |

Not every incident requires rebuilding replicas before closing; organizations may spin off long-term remediation into separate work. Yet **remaining impacts, data risks, and ownership** must be documented—never declare "replication healthy" purely because live progress looks good.

### 17.2. Conditions to Re-Evaluate Severity

- **Escalate** upon discovering loss of ACKed commits, split-brain, mis-scoped permissions, wider blast radius, or RPO risk exceeding policy tolerance.
- **Hold** when lag metrics drop without proving users see accurate data, or pending transactions await reconciliation.
- **Lower current impact / move to monitoring** once read paths and data are verified per policy—not just after restarts.
- **Preserve peak severity** in incident history if required, even after service normalizes.

### 17.3. Re-Escalation Triggers

- Replicas fall behind again under batch or peak traffic.
- WAL retention/slots threaten primary disk space or replayability.
- Read-after-write breaks again in any region/tenant.
- CDC DLQs or version conflicts climb despite low lag metrics.
- Failover/rejoin introduces a second writer or fresh divergence.
- Telemetry loses freshness/coverage, removing proof of safety.
- RPO/transaction reconciliation reveals lost or duplicate transactions.

## 18. Drills, Blameless Postmortems, and Runbook Improvements

### 18.1. Five Drills

**Drill A — Old Replay Timestamp:** Primary has zero writes for an hour; alert claims "60 minutes lag." Separate last-commit age from true replay gap, check LSNs, and fix alert logic.

**Drill B — Read-Your-Writes Failure:** User creates an order, yet replica returns "not found." Identify source, read route, version fencing, and mitigations that avoid overloading the primary.

**Drill C — Failover Missing Commits:** Primary drops; candidate lacks some ACKed WAL. Assess RPO, fencing, lineage, and missing-transaction handling without making unsubstantiated "zero loss" claims.

**Drill D — Logical Consumer Lag 0 Yet Bad Data:** Replay skipped schema-incompatible events. Detect via key/version reconciliation, protect DLQs, and repair safely.

**Drill E — Dual Primaries Post-Partition:** Two regions accepted separate writes before reconnecting. Trigger split-brain controls, preserve both branches, and propose owner-approved reconciliation.

### 18.2. Postmortem Questions

- Did lag alerts separate **byte progress, replay timestamps, user freshness, and business correctness**?
- Why wasn't it clear which replica a read route hit?
- Were the **system of record, consistency points, and failover decision authorities** clearly defined?
- Did physical/logical replication run on aligned timelines or verified filters/transforms?
- Were slots, WAL retention, receiver health, replay conflicts, and catch-up trends monitored?
- Were **read-your-writes**, monotonic reads, and business freshness tested per region/tenant?
- Why did data reconciliation run only after users reported bad values?
- Could promote/rebuild/replay steps overwrite clean data or introduce duplicates?
- Does the system have rehearsed **writer fencing and rejoin procedures**?
- Did responders understand the limits of `pg_last_xact_replay_timestamp()` and `NULL` metrics?
- Did the postmortem log **detection, decision, and communication delays**, plus organizational factors slowing response?

Outputs must assign **owners, deadlines, and acceptance criteria**: per-replica/partition dashboards, freshness SLIs, transaction-ID lookups, topology inventories, standby conflict monitoring, WAL retention guardrails, safe failover simulations, reconciliation tooling, and incident runbooks. The goal is fixing the system, not blaming responders with hindsight.

## 19. Checklist for Replication Lag and Data Divergence Response

- [ ] Identified **system of record, replication type, primary/standbys, read routes, and disconnected nodes**.
- [ ] Distinguished **physical streaming, logical/CDC, and projections/caches** per data contract.
- [ ] Recorded **lag across receive/write/flush/replay** or capture/apply—not a single timestamp.
- [ ] Compared bytes/LSNs **only on matching valid lineages/timelines**; avoided mechanical byte-to-second conversion.
- [ ] Did not treat an old **last replayed commit timestamp** as lag when the primary was idle.
- [ ] Checked telemetry freshness, `NULL`s, receiver connections, and replicas missing from dashboards.
- [ ] Sliced by **node, region, tenant, shard/partition, subscription, and user journey**.
- [ ] Measured **read-after-write visibility**, freshness objectives, and business impact—not just DB metrics.
- [ ] Established a **consistency point and equivalent snapshots** before claiming two copies diverged.
- [ ] Reconciled **key sets, entity versions, digests, and business invariants**—never COUNT alone.
- [ ] Distinguished **expected lag, missing, wrong values, duplicates, and split-brain divergence**.
- [ ] Checked **WAL retention, replication slots, sender/receiver/replay conflicts, CDC/DLQs, and checkpoints**.
- [ ] Never dropped slots, skipped offsets, rebuilt, or promoted without data impact review and approval.
- [ ] During failover, checked **ACKed commits, candidate progress, fencing, RPO/RTO, timelines, and transaction reconciliation**.
- [ ] When routing reads to primary, checked **capacity and exact scope needing strong consistency**.
- [ ] Assigned owners for **IC, DBA, app owner, data owner, business/security, and comms**.
- [ ] Updates separate **confirmed facts, substantiated risks, and unknowns**, with update times.
- [ ] Post-mitigation verified **freshness, correctness, completeness, durability, and stability** on user paths.
- [ ] Assigned owners/deadlines for residual work, re-escalation triggers, and blameless postmortem.

**Remember:** Assessing replication is never just reading one "lag" number. Establish the **system of record, commit point, transport/apply progress, comparison snapshots, and user journeys**. A lagging replica can catch up; a diverged copy cannot be cured by waiting longer. Sound decisions preserve logs and clean data, avoid rash failovers/replays, and confirm users not only **see fresh data**, but **see accurate data**.
