# Migrating Between Store Types with Explicitly Defined Reconciliation Criteria

## 1. Context: Changing Storage Technology Means Changing Data Contracts

A Java application can persist the same business domain across multiple NoSQL models: **documents** in MongoDB, **key-value** in Redis, **wide-column** in Cassandra, and **graphs** in Neo4j. As load grows or query requirements shift, a team may move a read path from MongoDB to Cassandra, place hot state in Redis, build a graph from document data, or even change the **authoritative write store**.

Such a migration is never just reading every record from source and calling `insert` on target. Two stores differ in keys, partitions, relationships, transactions, expiration, consistency, write ordering, and recoverability. A migration can still report "100% records copied" while:

- An order is written twice on worker retry, or dropped when a checkpoint advances before write success.
- An amount of `1250.50` becomes `1250` due to an improper type conversion.
- A customer–order graph edge links across the wrong tenant.
- A deleted record resurrects because a stale event replays after the snapshot.
- A "latest orders by customer" query returns the wrong order because the Cassandra clustering key does not preserve the old contract.
- Multi-document transactions previously guaranteed by MongoDB lack equivalent guarantees once writes move to a Cassandra table or several Redis keys.

Accordingly, this lesson places **pre-defined reconciliation criteria** at the center. Declare a migration successful only with evidence of completeness, accuracy, business invariants, access control, freshness, and query behavior in the target store; record count is merely one indicator among many.

This lesson belongs to the **Data Evolution** chapter of the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, focusing on Java drivers, document/key-value/wide-column/graph models, query selection, consistency, transactions, scaling, and fault handling when data moves from one store type to another.

### 1.1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **changing the primary write store**, **creating derived read models**, **replacing caches**, and **moving within the same model to another cluster**.
2. Author a **data mapping contract** specifying keys, sources, transformations, intentional lossiness, TTLs, deletions, tenant/ACL rules, and schema versions.
3. Design **reconciliation criteria with an explicit oracle**, separating exact equality from bounded permissible error and measuring coverage.
4. Implement **snapshot/backfill + CDC/outbox replay** pipelines in Java without leaving gaps or overwriting newer versions.
5. Select read/write routing cutover strategies, shadow traffic testing, canaries, rollbacks, and split-brain prevention across stores.
6. Produce acceptance evidence, discrepancy reports, RPO/RTO accounting, and incident classifications during migration.

## 2. First Identify What Is Being Migrated

A request to "migrate MongoDB to Cassandra" can mean four very different things:

| Change Type | Example | Does It Add or Switch the Authoritative Source? | Primary Risks |
|---|---|---|---|
| **Build a read model** | MongoDB is source; Cassandra stores `orders_by_customer` | No: Cassandra is derived | Missing rows, stale reads, wrong mapping |
| **Build a cache** | MongoDB → Redis for `orderStatus` | No, if Redis is strictly a cache | TTL, eviction, stale deletes, cache stampede |
| **Build a graph/search projection** | MongoDB → Neo4j for customer–product relations | No, if all relations derive from source | Wrong edges, cardinality, ACLs, edge-building logic |
| **Switch system of record** | Write orders directly to Cassandra instead of MongoDB | Yes: transfers authority over final state | Transaction guarantees, uniqueness, idempotency, schema, recovery |
| **Same-model cluster migration** | MongoDB cluster A → MongoDB cluster B | Semantics may stay unchanged, while endpoints/lifecycle change | PITR, CDC gaps, sharding/replicas, routing |

**The first question requiring a clear answer:** post-migration, when source and target differ, **which side wins**? If MongoDB is source and Redis is cache, MongoDB wins. If transferring authoritative writes to Cassandra, define a **write-authority cutover point** and disable old writers. If both stores continue accepting authoritative writes concurrently, you need a custom conflict-resolution protocol; it cannot be treated as a simple one-way migration.

### 2.1. Distinguishing Source Data from Projections

A **projection** is data computed from source via a deterministic transform: `projection = f(source, mappingVersion)`. It can be rebuilt if source data, schemas, deletion history, and required events are retained. If Neo4j lets users add relationships directly without writing to the source or event log, that graph holds **independent authoritative data** and is no longer a fully rebuildable projection.

A Redis cache may lack keys without losing orders; Cassandra `orders_by_customer` may omit `shippingAddress` if list screens do not display it. **Not every source field must appear in every derived store.** What is mandatory is that every field **declared in the target contract** is accurately and completely populated for the queries the target serves.

### 2.2. Illustrative Dependency Graph

~~~mermaid
flowchart LR
    API[Java Order Service] --> M[(MongoDB orders: source)]
    M --> O[(Transactional outbox)]
    O --> LOG[Durable change log]
    M --> BF[Backfill / snapshot]
    BF --> C[(Cassandra: orders_by_customer)]
    BF --> R[(Redis: order status)]
    BF --> N[(Neo4j: relation graph)]
    LOG --> C
    LOG --> R
    LOG --> N
    C --> RC[Reconciliation]
    R --> RC
    N --> RC
    M --> RC
    RC --> CUT[Per-use-case read cutover]
~~~

This architecture illustrates **migrating from one store type into multiple read models**. Switching the primary write store additionally requires a writer-cutover phase and dedicated transaction/reconciliation mechanics; this diagram alone does not suffice for that.

## 3. Cross-Store Differences That Can Break Semantics

| Property | MongoDB Document | Redis Key-Value | Cassandra Wide-Column | Neo4j Graph |
|---|---|---|---|---|
| Data model | Nested documents, arrays, collections | Strings/hashes/sets/zsets/streams and other structures | Rows by partition/clustering key | Nodes, relationships, properties |
| Keys/identifiers | `_id`, unique indexes, business keys | Key namespaces, Cluster hash slots | Partition + clustering keys, no arbitrary scans | Internal node IDs and business-key constraints |
| Optimal read path | Indexed filters/aggregations | Key lookups, bounded collections | Partition-scoped queries modeled per access pattern | Graph traversals/patterns by nodes and relationships |
| Transactions | Multi-document transactions on supported topologies | `MULTI/EXEC` lacks general runtime-error rollback; Lua atomic per scope | LWT for conditional writes; logged batches are not general cross-partition ACID | ACID transactions within database |
| Consistency | Read/write concerns and sessions | Replication usually async; failover risks write loss | Tunable consistency level per RF and DC | Routing, bookmarks, transaction visibility |
| Expiration | Async TTL indexes on eligible field types | Key TTL/expire | Cell/row TTL depending on operation and schema | No automatic expiry simply from property expiration |
| Missing data | Absent field differs from `null` by context | Absent key, absent field, empty string | `null`/unset vs. tombstones differ | Missing property vs. missing node/relationship |
| Ordering | Index-backed sort with tie-breakers | Sorted sets by score, stream IDs | Clustering order within partition | Queries need `ORDER BY` when order is required |

**Never search for an "equivalent SQL command" while ignoring domain semantics.** Moving from MongoDB to Cassandra may require designing multiple query-driven tables. Replacing a primary order collection with Redis requires addressing persistence, memory budgets, secondary access, unique constraints, and node-loss recovery. Adopting Neo4j for relationships does not make daily aggregations naturally efficient; another read model may be needed.

### 3.1. Schema and Type Differences

Typical pitfalls:

- MongoDB `ObjectId` vs. text UUID/ULID/CQL UUID: do not transform IDs via random hashes that break referential stability.
- BSON `Decimal128`, `Int32`, `Int64`, and `Date` vs. `decimal`, `bigint`, `timestamp`, and `String` in target: enforce explicit cast and precision rules.
- Dates/`Instant`s must standardize on **UTC** and representation; local-timezone business dates need separate fields.
- Missing fields, explicit `null`, empty lists, and empty strings can carry distinct meanings; do not collapse all into `null` if the domain distinguishes them.
- Nested documents may flatten, split across rows, or become graph edges. This alters record cardinality: **one document can yield multiple rows or edges**.
- Field names, enums, locales, Unicode normalization, rounding, and money must be defined in the mapping, never left to Jackson or driver defaults.

### 3.2. Key and Uniqueness Differences

Suppose a MongoDB collection has a unique index on `(tenantId, orderId)`. Moving to Redis requires namespacing keys by **the key pair** to avoid mixing tenants; Cassandra requires placing that pair in the primary key or an equivalent uniqueness mechanism; Neo4j requires a business-key uniqueness constraint. Never treat Neo4j internal node IDs or Cassandra tokens as new business IDs, as other clients and rebuilds may not preserve them.

When keys embed delimiter-sensitive values, use safe encoding or length-prefixing—e.g., `tenant=<base64url>;order=<base64url>`—to avoid `a:b + c` colliding with `a + b:c`. In Redis Cluster, `{tenant-order}` hash tags govern slot distribution; assigning the same tag to an entire large tenant creates a hot slot.

### 3.3. Transaction Guarantee Differences

Consider a MongoDB transaction updating `Order` and inserting `OutboxEvent` together. Moving to Cassandra, a logged batch does not automatically grant multi-partition ACID isolation; Redis `MULTI/EXEC` does not roll back on runtime errors. To switch primary write stores, choose one of these strategies:

1. Redesign aggregates to fit within atomic/conditional write boundaries supported by the target.
2. Use a **transactional outbox or durable event log** with explicit commit boundaries tailored to the new design.
3. Use stateful workflows with idempotent steps and compensation/reconciliation for distributed flows.
4. Adjust **the product contract** if eventual consistency is genuinely acceptable, with business approval and tests.

No amount of post-hoc reconciliation turns a non-atomic request path into an atomic one. Therefore, **reconciliation criteria must pair with write-path behavioral criteria**, not just post-run data checks.

## 4. Define Reconciliation Criteria Before Writing Copy Code

**Reconciliation** compares the target against an **authoritative oracle** under an explicit contract. For projections, the oracle is typically a fixed source snapshot plus valid post-snapshot mutations transformed through a specific mapping version. When switching write authority, the oracle also includes API-acknowledged transactions, event logs, ledgers, and external systems.

Good criteria have five properties:

- **Measurable:** queries or programs yield quantitative outcomes rather than "looks okay."
- **Scoped:** full dataset or specific `tenant/date/partition`, time boundary, and versions.
- **Ground-truthed:** every mismatch has rules identifying whether source or target is right and how conversions work.
- **Thresholded:** exact, zero tolerance, or bounded lag/error with documented rationale.
- **Actionable on failure:** halt cutover, retry, rebuild partition, manual reconciliation, or abort migration.

### 4.1. Sample Reconciliation Contract

~~~yaml
migration_id: order-readmodel-2026-example
mode: materialized-read-model
source: mongodb.orders
targets:
  - cassandra.orders_by_customer_v2
  - redis.order_status_v2
  - neo4j.order_graph_v2
mapping_version: 2
source_snapshot: S0
source_watermarks:
  p0: 124500
  p1: 95200
checkpoint_requirement: each_partition_at_or_beyond_barrier
scope:
  tenants: all
  status: active-and-deleted
invariants:
  missing_required_keys: 0
  unexpected_keys: 0
  duplicate_business_keys: 0
  money_mismatch: 0
  forbidden_acl_leak: 0
  deleted_record_resurrection: 0
  wrong_relation_edges: 0
allowed_event_lag_seconds: 30
allowed_aggregate_count_gap: 0
cutover_gate: all_required_checks_pass
fallback: read_from_authoritative_source
~~~

Numbers and names in this manifest are illustrative. `allowed_event_lag_seconds: 30` may suit a dashboard, yet **not** inventory or authorization checks. Not every target stores every record: Redis cache-aside allows missing keys, so `missing_required_keys: 0` applies only to committed prewarmed sets, while general caches need a different definition.

### 4.2. Oracle Matrix by Data Category

| Subject | Oracle | Checks | Acceptable Discrepancy |
|---|---|---|---|
| Authoritative order | Source after valid snapshot+replay | Every `(tenantId, orderId)` has one state/version | **0** errors if API requires exactness |
| Money and currency | Source ledger/record | `totalMinorUnits`, currency, rounding | **0** errors for financial data |
| Cassandra read model | `f(source)` grouped by customer/date | Key coverage, status, sort/paging, group row counts | **0** errors at locked barrier |
| Redis cache-aside | Source on cache hit | Hits return valid or boundedly stale values; misses fall back to source | Keys may be missing; **never** wrong ACL/deleted state |
| Neo4j graph projection | Deterministic relationship set from source | Edge set, cardinality, tenant isolation, ACLs | **0** wrong edges or permission leaks |
| Events/outbox | Durable log + result table | Every required event ID processed, zero gaps | Zero business-impacting gaps |
| Search/vector projection | Mapping/version + source docs | ACLs, IDs, metadata, schema; ranking via dedicated suite | Exact metadata/ACLs; approximate ranking within approved quality bounds |
| Final API | Pre/post-migration API contract | Status codes, error semantics, latency, pagination | Within published SLOs and backward compatibility |

When a transform intentionally drops fields (e.g., keeping only `status` in Redis), **reconcile on the declared projection fields**. Never compare raw source document bytes against cache entries. When switching source of truth and dropping fields not approved for removal, that is **data loss**—block the change or retain another store for those fields.

### 4.3. Separating Four Mismatch Categories

| Category | Illustration | Remediation |
|---|---|---|
| **Missing** | Source has `order-42`; target Cassandra lacks row | Check checkpoints, partition/key mapping, retries/bulk item results |
| **Unexpected** | Source deleted `order-42`, yet graph still has edge | Check tombstones, deletion propagation, historical replay |
| **Value mismatch** | Source `PAID`, target `CREATED` | Check order versions, field mappings, comparators |
| **Duplicate/conflict** | Two target keys represent the same business ID | Check unique keys, canonical encoding, retries/idempotency |

Distinguish **transient migration lag mismatches** from **mismatches at a committed checkpoint**. While backfill runs, missing target records are expected. Once declaring "processed through barrier W1," every key in W1's scope must verify cleanly; never excuse missing records generically as eventual consistency.

## 5. End-to-End Case Study: MongoDB → Cassandra, Redis, Neo4j

Suppose a Java service stores orders in MongoDB:

~~~json
{
  "_id": {"$oid": "6560e3d3d1a37a392cb01324"},
  "tenantId": "shop-01",
  "orderId": "order-42",
  "customerId": "customer-7",
  "status": "PAID",
  "currency": "VND",
  "totalMinorUnits": 125000,
  "createdAt": "2026-11-28T09:30:00Z",
  "updatedAt": "2026-11-28T10:02:00Z",
  "version": 17,
  "deleted": false,
  "lines": [
    {"sku": "P100", "quantity": 2},
    {"sku": "P200", "quantity": 1}
  ]
}
~~~

In this example, `totalMinorUnits` is an **integer amount under an internal currency contract** (an illustrative unit, without assuming ISO currency exponents for every currency). For VND, a product may define one unit as one dong; document per-currency rules and enforce them uniformly from source to target. Integers are preferred when exact integer arithmetic is required.

The team wants to:

- Serve per-customer order lists in Cassandra partitioned by tenant/customer and day, optimized for pagination.
- Use Redis cache-aside for hot order status lookups by `(tenantId, orderId)`.
- Build `Customer` → `Order` → `Product` relationships in Neo4j for relational queries and recommendations.
- Keep MongoDB as the source of truth initially without shifting write authority. All mutations are recorded in source and outbox.

### 5.1. Mapping Contract from Source to Targets

| Source Attribute | Cassandra | Redis | Neo4j |
|---|---|---|---|
| `tenantId`/`orderId` | Primary key components | Safely namespaced key | Business-key constraint on `Order` node |
| `customerId` | Partition key component | Optional if cache doesn't need it | Business key of `Customer` node |
| `createdAt` | Day bucket and clustering sort key | Optional | Property if queries require it |
| `status` | Text column | Hash field `status` | `Order` property `status` |
| `totalMinorUnits`/`currency` | `bigint`/`text` | Optional | Optional total amount on `Order` |
| `version` | `aggregate_version` for comparison | `version` and atomic guard | `version` + ordered updates |
| `deleted` | Remove/tombstone per design | Deleted marker/version ledger | Delete edges, retain guard or deletion ledger |
| `lines[].sku` | Separate detail table if needed | Optional | `CONTAINS_PRODUCT` edges to `Product` |

One source document produces **one row** in `orders_by_customer`, **zero or one cache key** (cache-aside), and **one `Order` node plus multiple relationships**. Therefore, `source_count == neo4j_relationship_count` is a modeling error.

### 5.2. Expected-Count Formulas

Let `S` be the set of source orders at the recovery/snapshot barrier, `A` the set of active orders, `D` the set of deleted orders, and `L(o)` the line items of order `o`.

Under a policy retaining only active orders in the read model:

\[
\text{CassandraOrderRowsExpected}=|A|
\]

\[
\text{Neo4jPlacedByEdgesExpected}=|A|
\]

If each order has one edge per **distinct SKU**, ignoring quantity and collapsing duplicate SKUs:

\[
\text{Neo4jContainsProductEdgesExpected}=
\sum_{o\in A}|\text{distinctSku}(L(o))|
\]

Redis cache-aside has no `ExpectedKeys=|A|` law: the cache may hold a subset `H\subseteq A`. The right criterion is **every cache hit returns a valid version and every miss falls back accurately**, never forcing 100% key population unless an explicit prewarm policy applies.

If the system retains soft-deleted orders via tombstones for audit history, the formulas change. Record **filter rules** in the manifest and never alter counting definitions mid-cutover.

## 6. Detecting and Locking Invariants That Cannot Be Preserved

Before writing Java mappers, inventory guarantees provided solely by the source:

| Source Capability | Question When Changing Store Type | Example Acceptance Criterion |
|---|---|---|
| Multi-document transactions | Does target offer equivalent guarantees? | Order and Outbox never diverge after success response |
| Unique constraints | Does new key prevent duplicates across all writers? | At most one order per `tenant+orderId` |
| Read-after-write | Do read routes observe newly acknowledged commits? | Order details reflect committed status within SLO |
| Pagination/ordering | Does target match sort, tie-breaker, and page tokens? | Zero lost/duplicated rows across pages on fixed snapshot |
| TTL/`expiresAt` | What does expiration time mean? | Migration never extends token/session lifetimes |
| Deletes/erasure | Do backups, CDC, and projections block resurrection? | Zero forbidden records post-cutover |
| ACID isolation | Does target provide equivalent isolation? | Concurrency invariants verified under load |
| Cross-tenant authorization | Does target schema store/filter tenant/ACLs properly? | Zero cross-tenant reads or unauthorized edges |
| Query semantics | Do arrays, regex, null, collation, nested/graph traversals change? | Golden query result sets match API contract |
| Backups/RPO | Does target support comparable recovery? | Measured RPO/RTO meets commitments |

Whenever the answer is **no**, change the design, narrow migration scope, or intentionally revise the product contract. Never declare `PASS` just because the copy job finished.

### 6.1. Easily Overlooked Non-Equivalences

- **MongoDB to Cassandra:** ad-hoc queries on arbitrary document fields do not automatically translate into efficient CQL queries. Design tables per access pattern and bound supported queries.
- **MongoDB to Redis:** nested documents can serialize as JSON strings, yet finding all `status=PAID` orders needs extra indexes/sets or Redis Search; not every `GET` equals a MongoDB query.
- **MongoDB to Neo4j:** embedded arrays may expand into multiple edges. Whether a repeated SKU in `lines` collapses into one edge or stores `lineId` is a business decision.
- **Cassandra to MongoDB:** partition/clustering keys may not encode a global row order; sorting an entire tenant requires new indexes and sort criteria.
- **Redis to durable stores:** if a key expired before the snapshot, its value cannot be reconstructed from Redis unless history exists elsewhere; migration cannot recover unretained data.
- **Neo4j to documents:** serializing graphs to documents may require bounded traversal depth, cycle/many-to-many handling, and preventing infinite loops or oversized documents.

## 7. Normalizing Comparisons: Never Use Cross-Store Byte Equality

A MongoDB `Document`, Cassandra `Row`, Redis hash, and Neo4j `Record` cannot be compared by serialized bytes. Even when business values match, field ordering, encodings, numeric types, timezones, null representations, and escaping differ.

### 7.1. Building a Canonical Domain View

When reconciling orders, map both source and target into a store-independent **canonical representation**:

~~~text
OrderCanonicalV2:
  tenantId: normalized UTF-8 string
  orderId: stable string
  customerId: stable string
  status: one of [CREATED, CONFIRMED, PAID, CANCELED]
  currency: ISO business currency code
  totalMinorUnits: signed 64-bit integer
  createdAt: UTC Instant (millisecond precision in this contract)
  version: positive 64-bit integer
  deleted: boolean
~~~

Specify a **canonicalization rule** for every field:

| Field | Rule | Common Pitfall |
|---|---|---|
| ID | String per business key, tenant-scoped; never auto-lowercase case-sensitive IDs | `AbC` collides with `abc` |
| Decimal/money | Convert precisely per published scale using integer minor units or `BigDecimal` with `RoundingMode.UNNECESSARY` | Using `double` introduces rounding drift |
| Instant | UTC, chosen fixed precision | Microsecond vs. millisecond mismatch; timezone shifts dates |
| Unicode | Enforce NFC if business allows; never blindly trim/lowercase meaningfully | Visually identical strings differ in bytes |
| Enum | Versioned mapping and unknown-value handling | `PAID` defaults silently to `CREATED` |
| Null/missing | Define whether absent differs from null | Replacing deleted field with empty string |
| Collections | Define ordered list vs. set/multiset | Sorting order line items alters line position |
| Derived fields | Recompute using the same mapping version | Comparing derived payloads directly against raw source |

### 7.2. Canonical Hashes for Large-Scale Reconciliation

Across tens of millions of records, transferring every field over the network can be expensive. You can compute a **canonical hash** over contract fields grouped by partition. However:

1. Hashes **do not replace missing/unexpected key checks**: two sets with matching counts can hold different IDs.
2. Hashes must run over an **unambiguous encoding** (length-prefixed, fixed field order, explicit null markers).
3. When hashing multi-record lists, sort by canonical key and hash each record, or use a deterministic Merkle/hierarchical hash. Unordered hashes over datasets with duplicates can create false matches.
4. On mismatch, **drill down** to individual business keys and fields using an independent comparator rather than stopping at "partition checksum differs."
5. Never log raw PII, payment details, secrets, or full documents in reports; use pseudonymized keys, aggregates, and synthetic test data.

### 7.3. Scope and Point-in-Time Boundaries

Comparing source at 10:00 against a target caught up to 10:03 inevitably yields transient mismatches. Establish a **shared watermark**:

~~~text
source snapshot S0 at W0
target backfill from S0
target replays events W0..W1
source oracle computed at corresponding state W1
=> compare f(source@W1) against target@W1
~~~

If the source cannot query exact historical state at `W1`, briefly pause writes to lock a barrier, use a consistent snapshot, or replay event logs in a test harness to reconstruct the `W1` oracle. **Reading live source at `W2 > W1` is not a valid oracle for target at `W1`.** Reconciliation criteria must explain why both reads represent the same change set.

## 8. Planning Migrations with Acceptance-Gated Phases

A migration can fail at any stage: extraction, type conversion, table/constraint creation, copying, delta application, comparison, routing switch, or rollback. A sound plan never bundles everything into an uncheckpointed `migrateAll()`.

| Phase | Objective | Required Exit Evidence |
|---|---|---|
| 0. Inventory | Identify authoritative source, read/write flows, all consumers, backups, compliance | Dependency map, flow owners, baseline metrics |
| 1. Contract | Define mappings, schema versions, keys, queries, and reconciliation criteria | Manifest with oracle, thresholds, mismatch handling |
| 2. Prototype | Stand up target; validate queries and correctness on synthetic data | Golden tests, benchmark metrics, restore test |
| 3. Capture | Begin retaining change logs at/before snapshot watermark | Zero gaps between snapshot and log |
| 4. Backfill | Create isolated target generation; copy source by page/partition | Durable progress, target writes ACKed |
| 5. Catch-up | Replay valid changes from `W0` to `W1` | Per-partition checkpoints reach barrier; no unresolved mandatory events |
| 6. Reconcile | Compare expected from source against actual target | Count/key/value/version/ACL/query gates pass |
| 7. Shadow/canary | Exercise Java queries on target under control | Result and latency parity on representative use cases |
| 8. Cutover | Switch read routing or write authority per approved plan | No split-brain writers; API/SLOs and invariants pass |
| 9. Soak/rollback window | Monitor lag, mismatches, and new mutations | No regressions; rollback/fallback remains safe |
| 10. Retire | Decommission legacy data/consumers when obsolete | Acceptance sign-off, backup/retention compliance |

### 8.1. Minimal Migration Manifest

~~~yaml
migration_id: order-read-v2
type: read-projection
source_of_truth: mongo-orders
target: cassandra-orders-by-customer-v2
source_schema_version: 7
target_schema_version: 2
mapping_version: 4
generation: G42
unique_business_key: [tenantId, orderId]
snapshot_boundary: W0
capture_source: durable-outbox
source_event_retention_verified: true
checks:
  exact_keyset: true
  exact_version_and_money: true
  acl_violations_allowed: 0
  stale_delete_allowed: 0
  query_parity_cases: 120
  count_mismatch_allowed: 0
decision:
  cutover_requires: all_mandatory_checks_pass
  on_failure: keep_old_route_and_reconcile
~~~

`query_parity_cases: 120` illustrates prepared test cases for a hypothetical project; meaningful coverage stratifies by tenant, partition size, legacy shapes, timezone edges, nulls, deletions, and boundary queries. There is no universal magic number of 120.

### 8.2. Decisions to Lock Before the First Backfill

- **Which source wins** on mismatch, and who holds authority to verify?
- When to **freeze writes, continue writing, or transfer writer authority**?
- Are change events sourced from **CDC, outbox, or another log**, with sufficient retention?
- Must deleted or retention-expired records transfer to target?
- Can API contracts still be honored when **fields are absent in target**?
- If one target fails, may other targets still be exposed, and for which use cases?
- If routing cutover fails, is **rolling back the route** safe given newly written updates?

Answer these before benchmarking copy speed, because a fast pipeline does not fix broken transaction guarantees or missing oracles.

## 9. Protecting Snapshot and Change-Log Boundaries

When the source keeps accepting writes during backfill, combine a consistent snapshot with durably captured changes. This is where **"copy finished, yet mid-run records went missing"** typically originates.

### 9.1. Simple Model: Freeze Writes

If the dataset is small or a write downtime window is acceptable:

1. Stop or lock **all producers/writers** capable of modifying source and drain in-flight requests.
2. Wait for active transactions to finish or resolve unknown commits.
3. Establish source snapshot at **W0**, export, and backfill.
4. Reconcile source and target at `W0` and run shadow reads.
5. Switch routes; reopen writes strictly on the designated writer.

The advantage is a trivial point-in-time oracle. The trade-off is that freeze time can breach RTO or write SLOs; if copying takes hours, this is untenable.

### 9.2. Continuous Model: Snapshot + CDC/Outbox

~~~mermaid
sequenceDiagram
    participant S as MongoDB source
    participant L as Durable outbox/event log
    participant B as Java backfill worker
    participant T as Target generation G42
    participant V as Reconciler
    Note over S,L: Lock W0 and verify log retention from W0
    S->>L: New mutations after W0
    B->>S: Read snapshot S0 by page
    B->>T: Write snapshot with business version
    L-->>B: Replay potentially overlapping events from W0
    B->>T: Apply-if-newer and tombstones
    Note over L,B: Lock barrier W1 per partition
    B->>L: ACK/checkpoint after target write succeeds
    B->>V: Signal target processed through W1
    V->>S: Fetch oracle matching W1
    V->>T: Verify keys, values, versions, ACLs, and queries
    V-->>B: PASS or mismatch details
~~~

**Exact ordering:** change capture must cover every mutation **after the snapshot point**, even while services keep writing or workers start up. With MongoDB Change Streams, understand **resume tokens**, oplog retention, and token alignment with snapshots. Resume tokens do not live forever and can become invalid across certain cluster restores/rebuilds; verify rather than assuming tokens transfer across environments.

With outbox, write business records and outbox events in **the same MongoDB transaction** when topology supports it. Relays can duplicate publishes if crashes occur after publish and before checkpointing, so consumers must be idempotent.

### 9.3. Choosing Watermarks and Reconciling Per Partition

A log partitioned into `p0`, `p1`, `p2` maintains three independent checkpoints:

~~~yaml
snapshot: S0
start_offsets:
  p0: 1000
  p1: 2500
  p2: 470
barrier_offsets:
  p0: 1999
  p1: 2800
  p2: 800
acknowledged_target_offsets:
  p0: 2001
  p1: 2800
  p2: 800
backfill_complete: true
ready_for_reconciliation: true
~~~

Offsets in the example assume inclusive "processed through offset" semantics. When log semantics differ, the manifest must redefine them clearly: **next-to-read offset** differs from **last-acked offset**. Never take a global maximum across partitions to declare catch-up complete.

Without a **continuous** event history from `W0` to `W1`, the catch-up gate must FAIL. Remediation includes taking a fresh snapshot under a brief write pause, recovering logs from backup, or re-reconciling under another consistency boundary. An increasing `processed_total` counter does not prove zero gaps.

### 9.4. Unstable Snapshots and Key Changes

Scanning a live collection by `_id` over several hours **does not produce a globally consistent snapshot**: a document may update after the cursor passes it, or delete before the cursor reaches it. That is tolerable only with complete change logs and version guards on every sink; otherwise use engine-supported snapshots or freeze writes.

Harder still is **changing a target partition key**, such as an order changing `customerId`. A status-update event lacks enough info to delete the old row in Cassandra. Events must carry **both old key and new key**, or consumers must look up the old row from a reliable source. Simply inserting the new row leaves the record under both old and new customers.

## 10. Designing Verifiable Mappings and Java Code

Separate three layers:

1. **Source adapter:** uses MongoDB Java Driver to read documents, cursors/Change Streams, or outbox entries.
2. **Pure mapper/domain model:** normalizes types, validates records, and computes target projections.
3. **Target adapter + reconciler:** reads/writes Redis/Cassandra/Neo4j via respective drivers and converts back to canonical views for comparison.

The pure mapper must not depend on `MongoCollection`, `CqlSession`, or `org.neo4j.driver.Record` at the domain layer, because unit tests and driver upgrades must test the exact same mapping rules.

### 10.1. Strongly Typed Java Domain Model

Java 17+ example:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record OrderKey(String tenantId, String orderId) {
    OrderKey {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(orderId);
        if (tenantId.isBlank() || orderId.isBlank()) {
            throw new IllegalArgumentException("Blank business key");
        }
    }
}

record OrderLine(String sku, int quantity) {
    OrderLine {
        Objects.requireNonNull(sku);
        if (sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order line");
        }
    }
}

record CanonicalOrder(
        OrderKey key,
        String customerId,
        String status,
        String currency,
        long totalMinorUnits,
        Instant createdAt,
        long version,
        boolean deleted,
        List<OrderLine> lines) {
    CanonicalOrder {
        Objects.requireNonNull(key);
        Objects.requireNonNull(createdAt);
        Objects.requireNonNull(lines);
        if (version < 1) throw new IllegalArgumentException("Invalid version");
        lines = List.copyOf(lines);
    }
}
~~~

This is the **full canonical order** for mapping and reconciliation. A Cassandra view may store a smaller field subset; you do not have to read `lines` from Cassandra if that API does not use them. Simply define `expectedCassandraProjection(CanonicalOrder)` and `actualCassandraProjection(Row)` under the same contract.

### 10.2. Parsing MongoDB Without Swallowing Numeric Type Errors

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.bson.Document;

final class MongoOrderMapper {
    static CanonicalOrder fromDocument(Document d) {
        String tenantId = requiredText(d, "tenantId");
        String orderId = requiredText(d, "orderId");
        String customer = requiredText(d, "customerId");
        String status = requiredText(d, "status");
        String currency = requiredText(d, "currency");
        long total = exactLong(d, "totalMinorUnits");
        long version = exactLong(d, "version");

        Date created = d.getDate("createdAt");
        if (created == null) {
            throw new IllegalArgumentException("Missing createdAt");
        }
        List<OrderLine> lines = new ArrayList<>();
        List<Document> sourceLines = d.getList("lines", Document.class);
        if (sourceLines != null) {
            for (Document item : sourceLines) {
                lines.add(new OrderLine(
                    requiredText(item, "sku"),
                    Math.toIntExact(exactLong(item, "quantity"))));
            }
        }
        return new CanonicalOrder(
            new OrderKey(tenantId, orderId),
            customer, status, currency, total, created.toInstant(),
            version, Boolean.TRUE.equals(d.getBoolean("deleted")), lines);
    }

    private static String requiredText(Document d, String field) {
        Object value = d.get(field);
        if (!(value instanceof String s) || s.isBlank()) {
            throw new IllegalArgumentException("Invalid " + field);
        }
        return s;
    }

    private static long exactLong(Document d, String field) {
        Object value = d.get(field);
        if (value instanceof Byte || value instanceof Short ||
            value instanceof Integer || value instanceof Long) {
            return ((Number) value).longValue();
        }
        throw new IllegalArgumentException("Invalid exact integer " + field);
    }
}
~~~

This code expects the source to already standardize `totalMinorUnits`, BSON `Date` for `createdAt`, and integer types supported by `exactLong` for `version` and `quantity`. It **intentionally rejects `Float`/`Double`**, because casting floating-point monetary fields straight to `long` can silently lose precision. For `Decimal128`, use `BigDecimal` and `setScale(..., RoundingMode.UNNECESSARY)`/`longValueExact()` per the currency contract. Never coerce dirty data into defaults and report migration `PASS`.

### 10.3. Memory-Bounded Scan, Checkpoint After Sink ACK

Example using the MongoDB Sync Driver, assuming `_id` is an `ObjectId` and the source stays stable during scan or continuous change capture compensates:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.types.ObjectId;

interface TargetWriter {
    // Returns once all mandatory targets ACK the valid write.
    void applyIdempotent(CanonicalOrder order);
}

interface BackfillCheckpoint {
    ObjectId completedAfterId(String migrationId);
    void saveAfterAck(String migrationId, ObjectId id);
}

final class MongoToNoSqlBackfill {
    private final MongoCollection<Document> source;
    private final TargetWriter target;
    private final BackfillCheckpoint checkpoint;

    MongoToNoSqlBackfill(
            MongoCollection<Document> source,
            TargetWriter target,
            BackfillCheckpoint checkpoint) {
        this.source = source;
        this.target = target;
        this.checkpoint = checkpoint;
    }

    void run(String migrationId) {
        ObjectId last = checkpoint.completedAfterId(migrationId);
        while (true) {
            var predicate = last == null
                    ? new Document()
                    : Filters.gt("_id", last);
            var page = source.find(predicate)
                    .sort(Sorts.ascending("_id"))
                    .batchSize(500)
                    .limit(500);

            int processed = 0;
            try (MongoCursor<Document> cursor = page.iterator()) {
                while (cursor.hasNext()) {
                    Document doc = cursor.next();
                    ObjectId current = doc.getObjectId("_id");
                    CanonicalOrder order = MongoOrderMapper.fromDocument(doc);

                    target.applyIdempotent(order);      // ACK first
                    checkpoint.saveAfterAck(migrationId, current);
                    last = current;
                    processed++;
                }
            }
            if (processed == 0) break;
        }
    }
}
~~~

This example demonstrates **a single sequential backfill stream**, not a complete production migration platform. Mandatory constraints:

- Save checkpoints **after sink ACK**. Crashing between ACK and checkpoint causes replay, so sinks must be idempotent.
- If targets span three independent stores, maintain **separate checkpoints per store** or have a coordinator advance only after **all three** ACK; never advance a shared checkpoint while one target remains unwritten.
- Never use growing `skip`/`limit` on mutating datasets because inserts/deletes shift pages; stable ID keyset pagination checkpoints cleanly.
- If sharding workers across tenants/ID ranges, record each worker's range in the manifest so there are neither gaps nor overlapping ownership.
- On a live source, an `_id` scan cursor **does not** yield snapshot consistency by itself; pair with change capture from a valid boundary plus version/deletion guards.
- At large scale, checkpoint per batch while inspecting per-item ACKs, ensuring mid-batch failures never drop records.

## 11. Cassandra: From Documents to Query-Driven Read Models

Suppose an API requires `GET /customers/{customerId}/orders?day=...`. A Cassandra table can group by customer/day and sort newest orders first:

~~~sql
CREATE TABLE orders_by_customer_v2 (
    tenant_id text,
    customer_id text,
    day_bucket date,
    created_at timestamp,
    order_id text,
    status text,
    currency text,
    total_minor_units bigint,
    aggregate_version bigint,
    deleted boolean,
    PRIMARY KEY (
        (tenant_id, customer_id, day_bucket),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
~~~

**Decide upfront:** can `created_at` and `customer_id` change? If so, moving a row to a new partition/clustering key must simultaneously **delete/invalidate the old row** per contract semantics. Most order APIs treat `createdAt` as immutable, whereas `customerId` can change on account merges; events must carry the old customer key.

### 11.1. Mapping Alone Does Not Enforce Version Ordering

A regular Cassandra `INSERT`/upsert does not know that a higher `aggregate_version` means newer data. Cell-level write timestamps and last-write-wins semantics can allow late older events to overwrite newer events.

If a source event writes version 17 (`PAID`) and a worker later receives version 16 (`CONFIRMED`), a bare `INSERT` of version 16 with a fresher write timestamp corrupts the row.

Options:

1. **Block direct writes to the live serving generation** and build a new generation from a locked snapshot plus per-aggregate ordered replay. Cut over routing only after catch-up/validation.
2. **Single ordered writer per aggregate** combined with a durable last-processed-version check; older events are discarded and delta events with gaps are never applied blindly.
3. **Conditional writes/LWT** using `INSERT IF NOT EXISTS` or `UPDATE ... IF aggregate_version < incoming` on the row. Accept concurrency overhead and design tombstones/retention accordingly.
4. Derive deterministic timestamps from business versions **only when monotonicity, cell range, overflow, TTL, and delete behavior are thoroughly verified**. Never assume `version == microsecond timestamp`.

When a logical order moves from customer A's partition to B's, deleting row A and inserting row B lack an arbitrary multi-partition ACID transaction. If APIs require observing strictly one row at every instant, add coordination, read gates, transition states, or redesign the access pattern. Post-hoc reconciliation cannot replace real-time invariants.

### 11.2. PreparedStatement Writes from Java

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.time.LocalDate;
import java.time.ZoneOffset;

final class CassandraOrderWriter {
    private final CqlSession session;
    private final PreparedStatement upsert;

    CassandraOrderWriter(CqlSession session) {
        this.session = session;
        this.upsert = session.prepare("""
            INSERT INTO orders_by_customer_v2 (
                tenant_id, customer_id, day_bucket, created_at,
                order_id, status, currency, total_minor_units,
                aggregate_version, deleted
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """);
    }

    void writeForSnapshot(CanonicalOrder order) {
        LocalDate day = order.createdAt()
                .atZone(ZoneOffset.UTC).toLocalDate();
        session.execute(upsert.bind(
            order.key().tenantId(),
            order.customerId(),
            day,
            order.createdAt(),
            order.key().orderId(),
            order.status(),
            order.currency(),
            order.totalMinorUnits(),
            order.version(),
            order.deleted()));
    }
}
~~~

**Scope of example:** `writeForSnapshot` is strictly for **a stable snapshot on an isolated target receiving no concurrent writes**. It has **no** stale-update guard, CDC coordination, or CL settings. Never invoke this plain upsert to handle replay overlapping with backfill on a live table and assume it is safe. Production writers must lock down consistency levels, timeouts, retries, idempotency, and result verification.

### 11.3. Cassandra-Specific Verification Suite

- Partition keys distribute evenly and cover real access patterns without oversized partitions.
- Clustering order plus `orderId` tie-breaker matches the API, especially when two orders share `createdAt`.
- Query parity per tenant/customer/day, including pagination, date ranges, and status filters if supported by API.
- Versions and deletions are never overwritten by stale events; no stale row remains under an old customer after ownership transfers.
- Consistency levels/quorum, retries, and post-cutover timeouts satisfy SLOs; test on real clusters when fault tolerance matters.
- Never accidentally use Cassandra `TTL` to purge business data ahead of retention; backup/snapshot and tombstone policies match migration needs.

## 12. Redis: Moving State to Cache with TTL and Version Guards

Redis excels at key lookups, yet **cache-aside does not require every key to be present**. Therefore split Redis reconciliation into two parts:

- **Cache hit correctness:** returned values match source within committed version/lag bounds; never leak across tenants or expose deleted records.
- **Cache operation correctness:** misses fall back to source, cache writes apply valid TTLs, and Redis errors never fabricate business data or break critical APIs.

### 12.1. Namespaces and Hash Tags

A versioned key convention:

~~~text
order-status:G42:{shop-01|order-42}
  status: PAID
  version: 17
  deleted: 0
  updatedAtUtc: 2026-11-28T10:02:00Z
~~~

In Redis Cluster, the `{...}` segment is the hash tag; identical tags map to the same slot. Encode `tenant`/`orderId` to avoid `|` ambiguity; assigning one tag to an entire large tenant creates a hot slot. Keys should also carry a **generation** so older consumers cannot corrupt newer-generation data.

### 12.2. Version-Guarded Script on a Single Key

~~~lua
-- KEYS[1] target Redis hash
-- ARGV[1] incoming aggregate version, ARGV[2] status,
-- ARGV[3] deleted ("1" or "0")
local version = tonumber(ARGV[1])
if not version or version < 1 then
  return redis.error_reply("INVALID_VERSION")
end

local oldVersion = tonumber(
  redis.call("HGET", KEYS[1], "version") or "0")
if version <= oldVersion then
  return 0
end

redis.call("HSET", KEYS[1], "version", version)
if ARGV[3] == "1" then
  redis.call("HDEL", KEYS[1], "status")
  redis.call("HSET", KEYS[1], "deleted", "1")
else
  redis.call("HSET", KEYS[1],
      "status", ARGV[2], "deleted", "0")
end
return 1
~~~

This illustrates checking **a single key** on one Redis instance/shard, not a system-wide transaction. Production code must validate `ARGV[3]`, version formatting, numeric bounds, and expire/tombstone rules; if versions exceed Lua number precision, change comparison formats or mechanisms. Lua scripts execute atomically on Redis, but do not turn asynchronous replication into synchronous durability.

**TTL pitfall:** if the hash stores both `version` and expiration state, a stale replay after expiration can write back wrong status because the version guard expired too. Retain a deletion/version ledger long enough, apply generation epochs, or ensure stale events cannot reach the new target. If status has a `businessExpiresAt`, compute TTL from **actual load time**, never resetting a full TTL on nearly expired items.

### 12.3. Correctness Criteria for Redis

| Check | Oracle | Pass Condition |
|---|---|---|
| Key namespace | Canonical `tenant+orderId` | Two tenants sharing `orderId` never collide |
| Hit value | Canonical status and version | Within acceptable lag/staleness bounds |
| Miss fallback | MongoDB source | Returns accurate data without creating duplicates |
| `DELETE` | Deletion ledger / source | Never returns deleted data |
| TTL | Business expiration vs. cache eviction policy | Never extends business validity |
| Cache memory | Memory limits / eviction policy | Misses do not overload Redis or source |
| Failover | Topology and matching client config | Never claim async-replicated acknowledged writes are durable |

When migrating caches, do not try to push `cache_keys/source_orders` to 100%; that is usually the wrong target and risks OOM if prewarming all records.

## 13. Neo4j: Converting Documents into Reconcilable Graphs

Suppose each order belongs to a customer and contains SKUs. Converting MongoDB documents to Neo4j requires deciding:

- Does an `Order` node correspond to `tenantId+orderId` or a global `orderId`?
- Is there one `Product` node per catalog SKU or per product line?
- Are two lines with the same SKU represented as **one edge with summed quantity** or **two `LineItem` nodes**?
- When an order is deleted, which edges are deleted and how long are tombstones retained?
- Are access-control relationships rebuilt under the new version?

Without answers, **edge counts have no unique expected value**.

### 13.1. Constraints and Idempotent Operations

In Neo4j 5, define constraints on business keys:

~~~cypher
CREATE CONSTRAINT order_v2_unique IF NOT EXISTS
FOR (o:OrderProjectionV2)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;

CREATE CONSTRAINT customer_v2_unique IF NOT EXISTS
FOR (c:CustomerProjectionV2)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;
~~~

When backfilling a non-deleted order:

~~~cypher
MERGE (o:OrderProjectionV2 {
  tenantId: $tenantId, orderId: $orderId
})
ON CREATE SET o.version = -1
WITH o
WHERE o.version < $version
SET o.status = $status, o.version = $version, o.deleted = false
WITH o
MERGE (c:CustomerProjectionV2 {
  tenantId: $tenantId, customerId: $customerId
})
MERGE (o)-[:PLACED_BY]->(c);
~~~

This Cypher **illustrates version-guard logic** for a coordinated single writer; it does not automatically guarantee serializable compare-and-set under multiple concurrent writers hitting one node. Parallel pipelines require per-aggregate serialization, locking/transactions, or contention-safe version control. `MERGE` paired with uniqueness constraints avoids certain duplicate nodes, but does not replace full relationship verification.

### 13.2. Graph Migration Is More Than Counting Nodes

Neo4j reconciliation must verify:

1. The `OrderProjectionV2` set by business key, version, and deleted state matches `f(source)`.
2. Every order has the exact designed `PLACED_BY` edge count, with the customer belonging to the same tenant.
3. The `CONTAINS_PRODUCT` set matches the published distinct-SKU or line-item mapping.
4. Zero business-orphan edges, cross-tenant edges, or revoked relationships exist.
5. Depth-bounded traversals, ACL filters, and pagination return results matching the API contract.
6. Post-cutover, the Java driver uses routing, bookmarks/causal reads as needed, and idempotent transaction retries.

If the target graph becomes the **new authoritative write store**, relationships added directly in Neo4j post-cutover need dedicated auditing and backups. MongoDB can no longer serve as the sole oracle for all graph edits.

### 13.3. Comparing Edge Sets, Not Just Totals

Suppose source contains two orders:

~~~text
shop-01/o1 -> customer c1
shop-01/o2 -> customer c2
~~~

A graph contains two edges:

~~~text
shop-01/o1 -> customer c2
shop-01/o2 -> customer c1
~~~

**Total edge count is still 2**, yet every relationship is wrong. Reconcile **tuple sets**:

~~~text
(tenantId, sourceOrderId, relationshipType, targetEntityId)
~~~

For edges carrying critical properties such as quantity or role, include canonical properties in the tuple/hash; for multi-version edges, include version/`validFrom` or validity windows per contract. Never issue unbounded graph queries dumping entire datasets into the JVM; shard by tenant/ID and stream with backpressure.

## 14. Building a Java Reconciler to Turn Criteria into Test Outcomes

Reconciliation needs a **driver-independent comparator**. For each target, produce two streams: **expected** computed from source `CanonicalOrder` at barrier `W1` via the approved mapping version; **actual** read from target and normalized to the same schema. For example, a Cassandra read model containing only `customerId`, `status`, `currency`, `totalMinorUnits`, and `version` does not need `lines` compared against it.

### 14.1. Comparator for an In-Memory Partition

~~~java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

record OrderListView(
        OrderKey key,
        String customerId,
        String status,
        String currency,
        long totalMinorUnits,
        long version) {}

record ReconciliationDiff(
        OrderKey key,
        String reason,
        OrderListView expected,
        OrderListView actual) {}

final class OrderListReconciler {
    static OrderListView project(CanonicalOrder o) {
        if (o.deleted()) {
            throw new IllegalArgumentException(
                "Deleted order is excluded from this read model");
        }
        return new OrderListView(
            o.key(), o.customerId(), o.status(), o.currency(),
            o.totalMinorUnits(), o.version());
    }

    static List<ReconciliationDiff> compare(
            Map<OrderKey, OrderListView> expected,
            Map<OrderKey, OrderListView> actual) {

        Set<OrderKey> keys = new HashSet<>(expected.keySet());
        keys.addAll(actual.keySet());

        List<OrderKey> sorted = keys.stream()
            .sorted(Comparator.comparing(OrderKey::tenantId)
                .thenComparing(OrderKey::orderId))
            .toList();

        List<ReconciliationDiff> diffs = new ArrayList<>();
        for (OrderKey key : sorted) {
            OrderListView e = expected.get(key);
            OrderListView a = actual.get(key);
            if (e == null) {
                diffs.add(new ReconciliationDiff(
                    key, "UNEXPECTED_TARGET_KEY", null, a));
            } else if (a == null) {
                diffs.add(new ReconciliationDiff(
                    key, "MISSING_TARGET_KEY", e, null));
            } else if (!e.equals(a)) {
                diffs.add(new ReconciliationDiff(
                    key, "VALUE_OR_VERSION_MISMATCH", e, a));
            }
        }
        return List.copyOf(diffs);
    }
}
~~~

This illustrative code assumes input `Map`s have already been checked for **zero duplicate keys**. If two target rows share one `OrderKey`, inserting directly into a `Map` overwrites and hides duplicates. Adapters must track multiplicity and raise `DUPLICATE_BUSINESS_KEY` before building maps. In Cassandra, an order can exist in **two different partitions** if `customerId` changed; scan target keys across partitions rather than querying only the new customer.

For large datasets, holding millions of rows in `Map`s exhausts heap. Use one of:

- **Sorted streaming merge join:** both expected and actual streams sorted by business key and compared record-by-record.
- **Partition manifests:** compare counts and canonical hashes per tenant/day/range, drilling into differing partitions.
- **External sort:** spill sorted chunks to bounded temporary storage, then merge.
- **Stratified runtime sampling**, paired with **full key-set reconciliation** before cutover in domains requiring exactness.

Never rely solely on total row counts as an oracle: one missing record and one unexpected record cancel out in the sum.

### 14.2. Testing an Intentional Mismatch

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Map;
import org.junit.jupiter.api.Test;

class OrderListReconcilerTest {
    @Test
    void reportsChangedValueEvenWhenKeyCountMatches() {
        OrderKey key = new OrderKey("shop-01", "order-42");
        OrderListView expected = new OrderListView(
            key, "customer-7", "PAID", "VND", 125000L, 17L);
        OrderListView wrong = new OrderListView(
            key, "customer-7", "CREATED", "VND", 125000L, 16L);

        var diffs = OrderListReconciler.compare(
            Map.of(key, expected), Map.of(key, wrong));

        assertEquals(1, diffs.size());
        assertEquals("VALUE_OR_VERSION_MISMATCH", diffs.get(0).reason());
    }
}
~~~

This is a **comparator unit test**; it does not prove snapshots, CDC, or Cassandra transactions/consistency. Add driver integration tests against real nodes/clusters covering retries, timeouts, locking, and deleted records.

### 14.3. Quantitative Metrics and Interpreting Results

Let E and A be the expected and actual **business key** sets within the same scope/barrier:

\[
\text{missing}=|E\setminus A|,\quad
\text{unexpected}=|A\setminus E|
\]

Within the intersection, count keys with differing values or versions as **valueMismatch**. Coverage is defined as:

\[
\text{coverage}=
\begin{cases}
1,& |E|=0 \text{ and } |A|=0\\
\frac{|E\cap A|}{|E|},& |E|>0.
\end{cases}
\]

High coverage helps report progress, yet never replaces exactness criteria for orders, payments, permissions, and deletions. For projections that intentionally omit deleted records, define E using the **filtered projection** from source, not raw source totals.

### 14.4. When Is Error Tolerance Acceptable?

Bounded tolerance may apply to statistical aggregations or approximate vector search, provided **thresholds, units, and measurement windows** are explicitly published:

~~~yaml
checks:
  order_total_minor_units:
    comparison: exact
    allowed_mismatch: 0
  dashboard_conversion_rate:
    comparison: absolute_error
    max_error: 0.001
    window: same_event_time_day_utc
  acl_and_erasure:
    comparison: exact
    allowed_mismatch: 0
~~~

Never apply percentage error tolerances to monetary totals just because the system-wide error ratio looks small. If an API does not promise order, compare result sets; if it includes pagination/sorting, verify **ordering**, tie-breakers, and page tokens.

## 15. Idempotency, Version Guards, Checkpoints, and Unknown Outcomes

Migration workers may re-read records or events multiple times after restarts. **At-least-once + idempotent apply** is the practical semantics across heterogeneous stores; never assume exactly-once across MongoDB, Redis, Cassandra, and Neo4j.

### 15.1. Minimum Metadata per Change: ID, Version, and Log Position

~~~json
{
  "eventId": "evt-9dc3",
  "aggregateType": "Order",
  "tenantId": "shop-01",
  "orderId": "order-42",
  "aggregateVersion": 18,
  "schemaVersion": 4,
  "operation": "ORDER_CANCELED",
  "sourceCommitRef": "outbox-sequence-9842",
  "occurredAt": "2026-11-28T10:04:00Z"
}
~~~

`eventId` identifies replays of the same event; `aggregateVersion` defines order within one order; `sourceCommitRef`/offset supports log checkpointing. Never compare offsets on partition A against partition B to infer global order.

If a v18 event lacks fields needed to populate target, a consumer may fetch full state from source—recognizing the source may already be at v21; **reading full v21 state is not equivalent to replaying v18 state**.

### 15.2. Version and Gap Handling Matrix

Suppose an order's current version at target is 20:

| Incoming | Status | Full-State Event | Delta Event |
|---|---|---|---|
| v19 | Older | Ignore if guard is durable | Ignore/reconcile per rule |
| v20 same `eventId` | Duplicate | No state change | Do not re-apply effect |
| v20 different `eventId`, different payload | Conflict | Quarantine, reconcile against source | Quarantine; do not guess |
| v21 | Consecutive | Apply if valid | Apply if preconditions hold |
| v23 | Missing v21/v22 | Can apply v23 full state if contract permits, recording gap | Never apply delta blindly; request replay/repair |

For `DELETE`, retain versions/tombstones or deletion ledgers longer than any stale snapshot/event could arrive. Physically deleting both the record and version guard lets a stale v19 event resurrect an order deleted at v22.

### 15.3. Tying Checkpoints to Per-Target ACKs

~~~text
Read v21 event @ partition 2 / offset 1560
    -> Validate schema, tenant, version, delete
    -> Apply to Cassandra / Redis / Neo4j G42
    -> ACK or verify outcome on timeout
    -> Mark each target processed
    -> Commit respective checkpoint only after ACK
~~~

If Cassandra ACKs while Redis times out, do not advance Redis's checkpoint. Store receipts per `(eventId, target)` pair or use a coordinator awaiting all mandatory targets. With bulk APIs that have partial failures, inspect **each item** before committing batch ACKs.

A timeout does not prove a write failed. Retrying counter increments, event appends, or relationship creations without idempotency duplicates effects. Use unique business keys, version guards, read-after-error checks, and bounded retries with backoff/deadlines.

Schema-invalid events can route to a controlled DLQ, but cannot be silently dropped if required for target correctness. Before cutover, prove **no mandatory events remain missing**; an increasing `processed_total` metric is not proof of convergence.

### 15.4. Handling Schema Evolution

A source snapshot may be at schema version 3 while CDC emits version 4 events. Mappers must know:

1. How to upcast legacy records to the new canonical model version.
2. Whether added, removed, or renamed fields have domain-valid defaults.
3. Whether monetary rounding, timezones, enums, and null/missing semantics stay preserved.
4. Whether older events still deserialize after Java driver/serializer updates.
5. Whether the target schema can capture irreversible data.

Store **mapping version alongside every migration generation**. When projection behavior changes materially, build a new generation and re-reconcile rather than hot-editing a running mapper without updating manifests/checkpoints.

## 16. When Is It Safe to Switch the Authoritative Write Store?

Building derived read models and **switching the source of truth** carry vastly different risk. Moving writes from MongoDB to Cassandra or Neo4j requires ensuring only **one write path decides final state** per aggregate at any moment, unless intentionally engineering a multi-writer conflict-resolution architecture.

### 16.1. Fenced Writer Cutover

~~~mermaid
flowchart TD
    A[MongoDB is source of truth]
    B[Backfill new target generation]
    C[Replay CDC and reconcile]
    D{Target meets write contract?}
    D -- Not yet --> X[Keep old writer, fix design]
    D -- Ready --> E[Gate writes, drain in-flight transactions]
    E --> F[Lock barrier W1, catch up and validate]
    F --> G[Switch fenced writer epoch]
    G --> H[Only new target accepts writes]
    H --> I[Canary, monitor, reconcile]
    A --> B --> C --> D
~~~

A **writer epoch/fencing token** prevents stale services from writing post-cutover. However, fencing must be enforced at the authoritative write point; changing a config value that an old process might ignore is **not enough** to prevent split-brain.

~~~text
writerEpoch=42: only MongoDB writer permitted to write
lock W1, drain in-flight transactions and ACK/outbox
writerEpoch=43: only Cassandra writer permitted to write
late writer holding epoch=42: rejected by fence
~~~

If the target cannot enforce epoch checks within an atomic write boundary, shut down all old writers completely or use an equally strong coordinator before enabling the new writer. Never rely solely on TTL locks without fencing.

### 16.2. Why Naive Dual-Write Causes Divergence

~~~text
Java API -> write MongoDB OK
         -> write Cassandra TIMEOUT
         -> return 200 or 500?
~~~

A timeout does not tell whether Cassandra committed. Returning success leaves one side potentially missing data; returning failure causes client retries that may re-run the command at source. Writing directly to two stores without a shared transaction creates unknown outcomes and conflicts.

Viable conditional architectures:

1. **Single source writer + outbox/CDC:** MongoDB decides state, target follows; transfer write authority only after catch-up and reconciliation.
2. **Idempotent command log:** each command has a stable ID stored in one authoritative log, then applied sequentially to projections.
3. **Workflow/saga:** tracks steps, retries, and business compensations with a ledger for reconciliation.
4. **Receipt-backed dual-write:** only when all outcomes and divergence repairs are fully designed, tested, and anchored to a clear authority.

Never expect a nightly reconciliation job to supply atomicity for daytime request transactions.

### 16.3. Re-Testing the Write Path After Changing Store Types

Once Cassandra becomes the order source of truth, redesign and re-test:

- Uniqueness of `tenantId+orderId` across concurrent Java workers, retries, and timeouts.
- Atomicity or workflow replacements for `Order + Outbox` mutations.
- Conditional state transitions and concurrency control; evaluate LWT cost and scope.
- API queries formerly served by MongoDB that Cassandra cannot support natively, such as arbitrary multi-field filters.
- Backup/restore, replication factors, consistency levels, compaction/tombstones, fault tolerance, and RPO/RTO.
- Rebuilding Redis/Neo4j from the new source plus a replayable change log.

**Cassandra logged batches do not replace MongoDB multi-document transactions with isolation.** If business logic still relies on that guarantee, the target is not ready to become the primary store under the current contract.

## 17. Verifiable Shadow Reads, Canaries, and Cutover

After backfill, catch-up, and reconciliation pass, route **shadow reads** to the target before serving real user responses from it.

### 17.1. Side-Effect-Free Shadow Reads

A Java request fetching order lists:

~~~text
Production response -> current MongoDB route
Shadow read         -> Cassandra generation G42
Normalize           -> shared OrderListView contract
Compare             -> keyset, version, fields, sort/page, latency
Report              -> pseudonymized diff, zero PII exposure
Return              -> production response only
~~~

Shadow reads require isolated timeouts, concurrency quotas, and rate limits; never inflate primary p99 or mutate data. Where eventual consistency is allowed, compare at matching barriers or defined lag bounds; comparing live reads from arbitrary instants yields false positives.

### 17.2. Per-Use-Case Canaries

| Phase | Scope | Promotion Criteria |
|---|---|---|
| Shadow | 0% responses served from target | Query parity, lag, and latency measured; no forbidden data |
| Small canary | Selected tenant/request cohort with fallback | Zero mandatory mismatches; errors/p99 within SLO |
| Wide canary | Expand tenant/region cohorts stepwise | DLQ, checkpoints, versions, and memory stable |
| Full read cutover | Target serves primary requests | Reconciliation passed; rollback route ready |
| Soak | Observe full daily/weekly load cycles | Zero regressions on updates, `DELETE`, ACLs, and rare queries |

Ensure **request affinity** or embed generation in pagination tokens: a user paging across two stores can observe duplicates or gaps due to incompatible page tokens. If APIs promise read-your-writes, test session consistency/bookmarks/consistency levels rather than isolated `GET`s.

### 17.3. Generation Routing via Java Repository

~~~java
enum ReadGeneration { LEGACY, V2 }

interface OrderListRepository {
    List<OrderListView> findByCustomer(
        String tenantId,
        String customerId,
        String pageToken,
        int limit);
}

// Capture route snapshot at request start to avoid mixing versions.
ReadGeneration generation = routeProvider.forTenant(tenantId);
OrderListRepository repo =
        generation == ReadGeneration.V2
            ? cassandraOrderListRepository
            : mongoOrderListRepository;

return repo.findByCustomer(
        tenantId, customerId, pageToken, requestedLimit);
~~~

This illustrates part of a service method where `routeProvider` and repositories are project components, not built-in Java SDK classes. Page tokens should encode **generation and mapping version**, since Cassandra paging states cannot act directly as MongoDB cursors or vice versa. For clients holding pre-cutover tokens, either honor the old route through the end of pagination, translate tokens deterministically, or return an error asking the client to restart pagination.

### 17.4. Rollback Is Safe Only When Data Was Not Left Behind

If MongoDB remains source and Cassandra is merely a projection, read routes can revert to MongoDB as long as it has capacity and verified data. Once **writers** switched to Cassandra, you cannot simply re-enable MongoDB from an old snapshot: every write after `W1` would disappear on the reverted path.

Writer rollback requires:

- A durable log/command ledger from the moment write authority transferred.
- Reverse catch-up or reverse migration for new data, complete with conflict rules.
- A fresh barrier, two-way reconciliation, and handling of unknown commit outcomes.
- Fencing the current writer before re-enabling the old writer.
- Auditing deleted data, permissions, and external side effects.

If safe rollback cannot be proven, retain the new writer and **roll forward**, or pause writes to remediate. Rolling back a buggy read path is no reason to discard business transactions already committed for customers.

## 18. Measuring Performance Alongside Correctness

Suppose migrating **12 million orders** at an effective backfill throughput of **4,000 orders/second**:

\[
T_{\mathrm{ideal}}=\frac{12\,000\,000}{4\,000}
=3\,000\text{ seconds}=50\text{ minutes}
\]

This is only ideal backfill duration, excluding snapshots, validation, index builds, CDC catch-up, mismatch repair, shadow testing, and cutover. One order can fan out into many graph edges, so target writes exceed source document counts.

### 18.1. Resource Limits

| Resource | What to Bound | Consequence if Ignored |
|---|---|---|
| JVM heap | Page/batch sizes, un-ACKed objects, in-flight queues | `OutOfMemoryError`, long GC pauses |
| MongoDB | Cursors, connection pools, read IOPS, p99 | Source stalls while still serving users |
| Cassandra | Request concurrency, partition size, CL, compaction | Hot partitions, timeouts, unstable writes |
| Redis | Memory, eviction, network, key TTLs | Cache storms, lost version guards |
| Neo4j | Transaction size, node degree, contention, heap | Lock contention, memory spikes |
| CDC log | Time/byte retention, consumer lag | `W0` ages out before catch-up finishes |
| Reconciler | Sorted join memory, temp storage | JVM overload or incomplete checks |

Backfills should use **bounded** concurrency, sized batches, and backpressure; never spawn unbounded `CompletableFuture`s and wait at the end. Parallelize by tenant or key ranges only when workers own separate checkpoints and never race on the same aggregate.

### 18.2. Progress and Correctness Metrics

~~~text
migration_source_read_total
migration_mapped_total
migration_target_write_acked_total{target,generation}
migration_target_write_failed_total{target,reason}
migration_checkpoint_lag_records{partition,target}
migration_expected_key_total{target,scope}
migration_missing_key_total{target,scope}
migration_unexpected_key_total{target,scope}
migration_value_mismatch_total{target,field}
migration_duplicate_key_total{target}
migration_forbidden_deleted_record_total{target}
migration_acl_violation_total{target}
migration_shadow_query_mismatch_total{query_family}
migration_canary_error_rate
migration_canary_p99_latency_seconds
~~~

Never treat bytes read as ACKed records, or written records as reconciled records. Keep metric labels low-cardinality (`target`, `generation`, `environment`, partition group); never put `orderId`, emails, tokens, or sensitive payloads in labels.

### 18.3. RPO/RTO and Availability by Migration Type

- For **read projection migrations**, key targets are migration lag, cutover time, and API freshness; source RPO still relies on the authoritative store's backups/CDC.
- For **writer migrations**, explicitly define write-downtime windows, preservation of ACKed transactions, and failover recoverability.
- For **rollbacks**, measure time to return to a safe state; quickly flipping back to an old route missing newer writes does not meet requirements.

Copy-job runtime is not total migration time. Reports must include validation, canaries, routing cutover, and post-cutover reconciliation.

## 19. Protecting Personal Data, Access Controls, and Deletion Policies

A migration can pass every count and throughput check yet fail catastrophically by leaking permissions or resurrecting erased data. Across heterogeneous NoSQL stores, tenants/ACLs work differently:

- MongoDB filters `tenantId` in queries with service authorization checks.
- Cassandra partition keys hold `tenantId`, yet **having `tenantId` in the key is not authorization by itself**.
- Redis uses tenant namespaces; applications must prevent reading another tenant's keys.
- Neo4j may store direct access edges or graph projections; sensitive relational data requires checking both nodes and edges.

### 19.1. Never Treat Key Prefixes as Security Proof

A URI or key containing `tenantId` does not prove the requester is authorized for that tenant. Before and after migration, services must enforce authorization from **authenticated user context**. Shadow and reconciliation queries require scoped read privileges and must never expose cross-tenant data even if a mapping script errs.

Example bug to catch:

~~~text
source:
  tenant shop-01 / order-42 -> customer-7
  tenant shop-02 / order-42 -> customer-9

wrong target:
  Redis key order-42 -> PAID
  Neo4j Order(orderId=42) -> customer-9

correct target:
  every business key includes tenantId + orderId
  graph relationships never cross tenants unless domain permits
~~~

Reconciliation must enforce **zero cross-tenant violations** as a hard gate, never accepting a small percentage of permission leaks.

### 19.2. Special Care for Deletions and TTLs

Suppose source snapshot `S0` contains a customer who requests deletion at `W0+1`, while a slow backfill writes the old document after the `DELETE` event. Without target versions/tombstones, deleted data reappears.

Required safeguards:

1. `DELETE`/tombstone carries business key, version, and valid timestamp.
2. Projections block lower versions from recreating records; retain deletion ledgers past the replay horizon.
3. When restoring/migrating from older backups, reapply effective deletions from the authoritative source.
4. TTLs in Redis, Cassandra, or MongoDB do not replace business erasure policies; rebuilds must never extend session or expiration lifetimes.
5. Search systems, indexes, backups, logs, and read graphs must all be verified separately before exposure.

If a derived store cannot prove `DELETE`/ACL revocations were applied, **do not enable its read endpoint** even if most other records match.

### 19.3. Preserving Evidence Without Leaking Data

In migration logs and metrics:

- Never log full documents, payment cards, secrets, access tokens, or sensitive PII.
- Record `migrationId`, `generation`, `scope`, `partition`, `checkpoint`, field names, and error codes.
- When tracking specific business keys is mandatory, use pseudonymized IDs or an access-controlled, retention-bounded evidence store.
- Separate compliance audit logs from short-lived operational logs; restrict download access to mismatch reports.
- Audit privileges of backfill and reconciler service accounts, since they often hold broader read scopes than normal APIs.

## 20. Migration and Fault-Injection Test Matrix

Never declare a migration `PASS` merely because one small dataset run succeeded once. Test the moments where distributed stores report uncertain outcomes and mappings risk losing semantics.

| ID | Fixture / Condition | Action | Oracle and Expected Result |
|---|---|---|---|
| M01 | Source has 100,000 orders and 2 tenants sharing `orderId` | Backfill to Cassandra | Each `tenant/orderId` lands in the right partition with zero tenant mixing |
| M02 | Source has 20,000 records, two with identical values but different IDs | Map and deduplicate | Never collapse valid distinct records solely due to matching content hashes |
| M03 | `Decimal128` money fields per business scale | Convert to integer minor units | Every conversion is exact or raises validation error; zero silent rounding |
| M04 | Source has missing, `null`, empty string | Map to target | Preserve distinctions per contract; never invent wrong defaults |
| M05 | Single order with two lines of the same SKU | Build Neo4j edges | Edge count matches chosen distinct-SKU or line-item-ID rule |
| M06 | Two orders with identical `createdAt` | Paginated Cassandra query | `orderId` tie-breaker is stable; zero skipped/duplicated rows |
| M07 | Source snapshot `W0`, v11/v12 mutations after `W0` | Backfill + replay CDC | Target converges to exact `W1` state with zero gaps |
| M08 | Event v17 arrives before event v16 | Out-of-order replay | v17 is never overwritten by v16 |
| M09 | Consumer receives duplicate `eventId` | Replay and retry | No duplicated rows, counters, or edges |
| M10 | Event v23 arrives while v22 is missing | Attempt delta operation | Halt/quarantine/repair gap; never apply delta blindly |
| M11 | `DELETE` v22 arrives before backfill v20 | Slow backfill writes | Deleted record is never resurrected |
| M12 | Cache value expires TTL before replay | Emit stale event | Guard/epoch blocks stale status from returning |
| M13 | Cassandra partition key `customerId` updates | Move order to new customer | Zero rows remain under old customer once final state settles |
| M14 | MongoDB transaction commits, relay publishes late | Reconnect and replay outbox | Zero lost events, zero duplicate side effects |
| M15 | Sink ACKs, worker crashes before checkpoint | Restart from old checkpoint | Idempotent replay; zero lost or duplicated records |
| M16 | Sink times out after partial batch write | Retry or reconcile | Inspect per-item outcomes and repair missing subset |
| M17 | CDC log retention insufficient from `W0` | Await catch-up | Gate `FAIL`; never expose target missing history |
| M18 | Graph and source match node/edge counts with wrong links | Reconcile tuple set | Detects wrong relationships despite matching counts |
| M19 | Source API needs ad-hoc query unmodeled on Cassandra | Query parity test | Contract fails or approved feature restriction documented before cutover |
| M20 | Neo4j nodes share `orderId` across two tenants | Intentional `MERGE` omitting `tenantId` | Test catches cross-tenant collision; migration `FAIL`s |
| M21 | Multi-document MongoDB transaction | Move writer to target lacking guarantee | Concurrency/atomicity test fails, blocking writer cutover |
| M22 | Canary 5% live traffic | Route by tenant | Query parity, error rate/p99, and ACLs meet thresholds |
| M23 | Roll back read route after 1 hour | Source continues taking writes | Fallback route reads fresh source with zero lost ACKed data |
| M24 | Roll back writer after many new transactions | Try enabling uncaught-up old writer | Gate rejects; prevents split-brain or lost writes |
| M25 | Old v1 and new v4 schema events | Replay from `W0` | Compatible mapping or reasoned quarantine; zero silent defaults |
| M26 | Source has PII deleted after snapshot | Migrate from old backup | Deletion suppression enforced across all targets before exposure |
| M27 | High source load, Cassandra compaction, Redis eviction | Rate-limited backfill | Zero OOM, source SLO intact, checkpoints advance |
| M28 | Migration job loses power and restarts | Resume from checkpoint | Accurate progress, zero lost or duplicated writes |

### 20.1. Testing with Synthetic Datasets

Build datasets intentionally packed with edge cases:

- Multiple tenants sharing `orderId` and `customerId`, Unicode/delimiter-bearing IDs.
- Amounts near `long` bounds, `Decimal128` exceeding scale, negatives if refunds are supported.
- Dates near UTC midnight, varied timezones, identical timestamps, mutable `createdAt` (if domain permits).
- Documents with missing fields, `null`, empty arrays, and duplicate SKUs.
- Records with `deleted=true`, high-version tombstones, and late-arriving stale events.
- Large documents/high-degree nodes, high-order-count customers, and hot partitions.
- Retried events, DLQs, duplicate `eventId`s, and differing payloads at identical versions.

Never use sensitive production data in CI without proper de-identification and access controls.

### 20.2. Separating Unit, Integration, and Fault Tests

| Test Layer | Best Used to Verify | Cannot Prove Alone |
|---|---|---|
| Unit | Pure mappers, canonical equality, key encoding, tolerances | CQL/Redis/Neo4j semantics and durability |
| Single-node integration | Java drivers, schemas, prepared queries, basic transactions/TTLs | Replication/failover and quorum behavior |
| Multi-node integration | Redis Cluster/Sentinel, Cassandra CL/RF, Neo4j routing, MongoDB replica sets | All production failures and external backups |
| Fault injection | Timeouts, post-ACK crashes, log loss, primary step-downs, recovery | Data invariants if reading logs without reconciling |
| Canary/shadow | Query parity and latency under real workloads | Correctness of every record if sampling only |
| Recovery drill | Backup/restore, rebuilds, RPO/RTO, cutover/rollback | Unrehearsed failure modes |

A unit test mocking Redis `HSET` or Cassandra `INSERT` validates mapper logic while missing TTLs, timestamps, and consistency. Invariants tied to storage engines must be tested against real engines in isolated test environments.

## 21. Operational Runbook and Decision Gates

A runbook should be clear enough for another team to reproduce the migration from the manifest and test results without guessing implementation intent.

| Step | Action | Required Evidence to Archive |
|---|---|---|
| 01. Identify owners | Identify source of truth, read/write paths, dependencies | Service–database diagram, owner contacts |
| 02. Lock contract | Mapping version, business keys, sorting, null/TTL/DELETE, ACLs, transactions | Migration manifest with reconciliation criteria |
| 03. Verify backups | Snapshots and logs sufficient; permissions/KMS/schemas compatible | Isolated restore drill and checksums |
| 04. Provision target | Create tables/indexes/constraints and generation | Schema migration ID, capacity baseline |
| 05. Capture changes | Retain durable CDC/outbox starting before `W0` | Watermark, retention horizon |
| 06. Backfill | Bounded keyset/partition scan and target writes | Checkpoints, write ACKs, per-item errors |
| 07. Catch-up | Replay valid events to barrier `W1` | Per-partition offsets, resolved DLQ/gaps |
| 08. Reconcile | Compare keysets/fields/versions/counts/edges/TTLs/ACLs | Per-scope mismatch reports and thresholds |
| 09. Shadow reads | Compare live queries while keeping old response | Parity, latency, error metrics |
| 10. Canary | Shift routes by tenant/use case | SLOs met, rollback route available |
| 11. Writer cutover (if applicable) | Fence old writer, transfer authority at barrier | Writer epoch, commit checks, API tests |
| 12. Soak & follow-up | Monitor lag, stale records, new updates/deletes | RPO/RTO records and post-cutover errors |
| 13. Retire | Clean up old data when eligible without losing evidence | Approvals/retention, deletion policy |

### 21.1. Sample Acceptance Report

~~~yaml
migration_id: order-read-v2
generation: G42
mapping_version: 4
source_snapshot: S0
target_barrier: W1
checks:
  expected_required_keys: 100000
  actual_required_keys: 100000
  missing: 0
  unexpected: 0
  duplicate_business_keys: 0
  wrong_money: 0
  stale_version: 0
  forbidden_deleted_records: 0
  acl_violations: 0
  wrong_graph_edges: 0
  query_parity_failed: 0
  required_partitions_caught_up: true
cutover:
  mode: read_projection
  state: READY
  rollback: authoritative_mongodb
observability:
  latency_slo: PASSED
  canary_error_slo: PASSED
~~~

This is illustrative data, not a real test run. Production reports must include **timestamps**, **tenant/partition scope**, **expected-calculation logic**, **hash/ID manifests**, **logs/alerts**, and test artifacts so reviewers can verify numbers. If zero mismatches rests solely on a small sample, never report it as full data reconciliation.

### 21.2. Cutover Blocking Conditions

**Mandatory halt** if any of the following hold:

- Authoritative source is unclear or transaction-semantic differences remain unresolved.
- Missing CDC/outbox segments between snapshot and barrier.
- Broken business keys or unapproved lossy mappings.
- Cross-tenant access, privacy-deletion resurrection, or ACL mismatches.
- Unknown outcomes prevent proving business writes committed exactly once.
- Missing/duplicate/stale records exceed target thresholds.
- Java query parity fails on mandatory APIs or target breaches canary SLOs.
- Rollback plan fails to preserve writes occurring after writer cutover.

If a read-only analytics view is intentionally eventual, only that subset may cut over under approved lag/correctness bounds; never relax thresholds on orders, payments, or authorization simply to force a full cutover.

## 22. Common Pitfalls When Migrating Store Types

| Pitfall | Why It Fails | Fix |
|---|---|---|
| Comparing only document and row totals | Missing and unexpected records can cancel out | Compare keysets, values/versions, and query-level parity |
| Treating Cassandra as MongoDB with different syntax | Query and transaction models differ | Design tables per access pattern; test required guarantees |
| Equating Redis cache count with source count | Cache-aside is not required to be complete | Verify hit correctness and miss fallback |
| Replacing `ObjectId` with unmapped new IDs | Breaks links to events and graphs | Maintain stable business IDs and reversible ID mappings |
| Hashing raw driver JSON bytes directly | Field order, encoding, and precision differ | Versioned canonical schema, encoding, and comparator |
| Ignoring `null` vs. missing | Fabricates values or drops fields erroneously | Canonicalization rules and golden test cases |
| Storing money as `double` then rounding | Financial rounding errors | `BigDecimal` or integer minor units with exact conversion |
| Starting CDC too late after snapshot | Creates unrecoverable gaps on retry | Lock `W0` and retain logs starting before the boundary |
| Scanning live source and treating it as a snapshot | Updates/deletes slip past the cursor | Consistent snapshots or continuous logs with version guards |
| Issuing Cassandra upserts for out-of-order events | Newer write timestamps overwrite newer versions | Conditional/ordered writers and conflict handling |
| Using internal Neo4j node IDs as business keys | Unstable across rebuilds | Business keys and uniqueness constraints |
| Counting graph edges alone | Edges can connect wrong customers/tenants | Compare canonical tuple sets and properties |
| Setting overly short TTLs on Redis version guards | Stale events can resurrect records | Deletion/version ledgers or generation isolation |
| Saving checkpoints before sink ACKs | Crashes drop unwritten events | Save after ACK; idempotent replay |
| Ignoring bulk per-item failures | Targets miss subset of data despite batch return | Inspect per-item outcomes and reconcile |
| Direct dual-writing to two DBs without receipts | Unknown outcomes and diverged state | Single authority + CDC/outbox or compensation protocol |
| Reverting writer to old source post-cutover | Loses writes made on the new target | Reverse catch-up, new barriers, and fencing |
| Swapping page tokens between two drivers | Token and sort semantics differ | Generation-tagged tokens and compatible adapters |
| Shadow reads causing side effects | Doubles mutations or overloads primary | Read-only, isolated quotas and timeouts |
| Declaring 100% accuracy from sampling | Misses rare or permission-impacting bugs | Full keyset reconciliation when exactness is required |
| Logging unredacted PII in mismatch reports | Data leaks inside migration artifacts | Pseudonymize, enforce RBAC, retention, and redaction |

## 23. Self-Assessment Labs

### Lab A — Document to Wide-Column: Query and Data Correctness

**Context:** MongoDB holds 1 million orders; the application needs per-tenant/customer/day order lists in Cassandra.

**Requirements:**

1. Define Cassandra primary key/clustering order and tie-breaker for stable daily pagination.
2. Write the canonical mapper and rules for `ObjectId`/businessId, money, timestamps, nulls, and `deleted`.
3. Backfill by page with post-ACK checkpoints; add a per-partition CDC/outbox worker.
4. Exercise receiving version 17 followed by version 16, and `customerId` changing partitions.
5. Reconcile expected vs. actual across keysets, versions, money, and customer/day query results.

**Pass criteria:** zero missing/duplicate/stale orders at `W1`; query parity, CL, and latency meet chosen SLOs.

### Lab B — Document to Redis: Cache Does Not Equal Source of Truth

**Context:** Hot order statuses are cached in Redis while MongoDB remains authoritative.

**Requirements:** define tenant-scoped generation keys, write version-guard/tombstone logic, miss fallback, and TTLs; simulate cache-value expiration and stale event replay.

**Pass criteria:** every hit returns an allowed state; misses serve accurately; `DELETE` never resurrects; cache key count is not required to match total source records.

### Lab C — Document to Graph: Reconciling by Relationship Sets

**Context:** Each order has a customer and SKU list; Neo4j models `PLACED_BY` and `CONTAINS_PRODUCT` edges.

**Requirements:** decide whether duplicate SKUs create one or multiple edges, add business-key constraints, write idempotent queries, generate expected tuple sets from source, and compare against the graph.

**Pass criteria:** edge counts match **and** every edge links the right business keys/tenants; zero orphan edges, ACL errors, or resurrected deletes.

### Lab D — Switching Primary Write Store with Stop Gates

**Context:** The team wants to retire MongoDB and write orders directly to Cassandra.

**Requirements:** list invariants previously backed by MongoDB transactions/unique constraints, design replacements or state stop reasons; define writer epochs, outbox/command logs, unknown outcomes, rollback, and RPO/RTO measurement.

**Pass criteria:** all write-path criteria verified by concurrency/fault tests; never two concurrent authoritative writers; never declare completion from data copy alone.

### Lab E — Mismatch Drill and Cutover Decision

Create a source of 50,000 keys. Intentionally:

- Drop 3 keys, add 2 keys absent from source, and alter the monetary amount on 1 key.
- Link one Neo4j edge to the wrong customer.
- Retain a deleted record in Redis after source deletion.
- Block one CDC partition from reaching `W1`.

**Requirements:** run the reconciler, generate a report of missing/unexpected/value mismatches/ACLs/deletions, and make a cutover decision. Under an exact contract, the outcome must be **BLOCKED**; fix issues and re-reconcile until passing. Explain why total counts or `processed_total` alone cannot replace this decision gate.

## 24. Migration Completion Checklist

- [ ] Clearly distinguished source-of-truth migration, read models, caches, and graph/search projections.
- [ ] Domain owners confirmed the authoritative store whenever source and target differ.
- [ ] Mapping version, business keys, schemas, types, null/missing, currency, timezones, and TTLs defined.
- [ ] Query/API contracts, transactions, concurrency, unique keys, and retention compared across stores.
- [ ] Snapshot `W0` and change logs from `W0` proven continuous with zero unexplained gaps.
- [ ] Backfill uses bounded batches/partitions with durable post-sink-ACK checkpoints.
- [ ] Bulk partial failures and unknown outcomes handled idempotently.
- [ ] Every target enforces version guards/tombstones or a proven equivalent sync policy.
- [ ] Schema evolution and legacy event versions handled.
- [ ] Expected/actual normalized under identical contracts and identical time/barriers.
- [ ] Reconciled keysets, values, money, versions, duplicates, deletes, ACLs, and relationships.
- [ ] Query parity verified across filters, sorts, pagination, tie-breakers, limits, and performance.
- [ ] Cassandra partitions/clustering/LWT/timestamps verified against real access patterns.
- [ ] Redis cache semantics/TTL/miss fallback and memory verified.
- [ ] Neo4j relationship tuples, tenant constraints, cardinality, and deletions verified.
- [ ] DLQ events or log gaps resolved per business criticality.
- [ ] Shadow/canary used quota-bounded read-only traffic; error rates and p99 meet SLOs.
- [ ] For writer cutovers, fencing/epochs tested against split-brain.
- [ ] Rollback/forward-fix tested to preserve new writes and prevent resurrecting deleted data.
- [ ] Acceptance report contains `migrationId`, scope, `W0`/`W1`, generation, mapping version, and real metrics.
- [ ] Backups, change logs, audits, and old data retained/cleaned per controlled retention schedules.

## 25. Conclusion and References

When moving from documents to key-value, wide-column, or graph stores, data often changes **representation, keys, and read/write guarantees**. Each target must be specified by a verifiable projection or new source contract. A consistent workflow is **identify authoritative source → define mapping and oracle → lock snapshot/logs → backfill → replay → reconcile → shadow/canary → cut over → monitor and safe rollback**.

The core requirement to declare a migration successful is **proving a set of invariants via checks aligned to the exact data timestamp**, not a script finishing cleanly. A "100% records copied" metric does not prove money, permissions, deletion states, relationships, or transactions remain intact. Conversely, intentional differences (such as cache misses or approximate vector ranking) can be valid when scope and thresholds are documented upfront.

Official documentation to consult for your deployed engine and driver versions:

- MongoDB Manual — Data Model, Transactions, Change Streams, Indexes: https://www.mongodb.com/docs/manual/
- Redis Documentation — Keys, Expiration, Lua Scripting, Streams, Cluster: https://redis.io/docs/latest/
- Apache Cassandra Documentation — Data Modeling, Consistency, CQL, LWT, Tombstones: https://cassandra.apache.org/doc/
- Neo4j Cypher Manual and Java Driver Manual — Constraints, MERGE, Transactions, Routing: https://neo4j.com/docs/
- Testcontainers for Java — Integration testing environments with real databases: https://java.testcontainers.org/
