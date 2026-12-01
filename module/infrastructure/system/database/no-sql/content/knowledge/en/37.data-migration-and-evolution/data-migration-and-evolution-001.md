# Inventorying Data, Queries, Schema, and Application Contracts Before Migration

## 1. Opening Scenario: Data Moved Successfully, Yet the Application Still Fails

A Java system stores orders in MongoDB. The engineering team wants to migrate part of the data to DynamoDB to simplify operations. After copying 50 million documents, they check:

~~~text
Source order count:       50,000,000
Target item count:        50,000,000
Copy job status:          SUCCESS
```

However, when routing some requests to the new system, several issues emerge:

- The admin portal searching orders by `customerId + createdAt` is slow because the target lacks the corresponding access path.
- The `GET /orders` endpoint relying on default sorting no longer returns the same order.
- Some legacy orders store `totalAmount` as a string while others store it as a number; previous mapping rules had inadvertently masked the inconsistency.
- The application uses conditional updates based on `version`, but the new write command was implemented as an unconditional `put`, causing lost updates.
- A legacy worker still connects to MongoDB and continues creating new data after the snapshot.
- The TTL for temporary data was interpreted as physical deletion at the exact expiration second; expired sessions still appear in some read paths.
- A payment reconciliation workflow uses an aggregation query that was omitted from the migration list.
- A batch job writes directly to the collection, bypassing the Java repository; it was overlooked.
- The search index, CDC consumer, and backup job still point to the old source.

**Copying the same number of records does not mean the migration succeeded.** A database does not just hold data. It is also a collection of **actual schemas, access patterns, side effects, consistency expectations, access permissions, and implicit agreements** across many components.

The lesson **"Inventorying Data, Queries, Schema, and Application Contracts Before Migration"** belongs to the chapter **"Migration and Evolution"** in the **Database NoSQL** module. Its focus is building a current-state profile detailed and verifiable enough that another team can design, test, deploy, and roll back the migration without guessing application behavior.

### Learning Objectives

After this lesson, you will be able to:

1. Clearly define the **migration scope** and which system is the authoritative source.
2. Inventory data by collection/table/keyspace/index/tenant/region and by business dependencies.
3. Distinguish between the **declared schema** and the actual schema existing in the data.
4. List all queries/writes originating from APIs, batch jobs, CDC, admin tools, and external integrations.
5. Describe query patterns by key, filter, sort, projection, pagination, cardinality, frequency, and SLO.
6. Document application contracts regarding data types, absent/null, IDs, errors, consistency, transactions, TTL, and idempotency.
7. Identify the impact of key design, partition distribution, hot keys, and secondary indexes when changing NoSQL engines.
8. Establish schema mapping and control type conversion errors, duplicate data, missing relationships, and schema drift.
9. Identify event/CDC consumers, read models, and components that read/write directly outside the primary API.
10. Build an inventory with owners, evidence, and confidence levels; turn unclear areas into blockers/tests.
11. Define acceptance criteria for backfill, dual write, shadow reads, cutover, and rollback.
12. Write Java examples to measure/query catalogs and test critical contracts.

---

## 2. The Right Mindset: Inventorying Means Finding "Existing Contracts"

An **application contract** is the set of conditions that a consumer relies on when using data, regardless of whether those conditions are documented formally.

Example:

~~~text
API GET /orders/{id}
  Input:
    orderId is always a canonical UUID string
  Output:
    404 if not found
    status is one of CREATED | PAID | CANCELLED
  Time:
    p99 under 100 ms under standard payload size
  Consistency:
    after PUT returns 200, subsequent user reads must see the new version
  Security:
    only view orders belonging to the current tenant
~~~

If in the new database reading immediately after writing returns stale data, the response lacks a field, sort order differs, or a query skips tenant checks, the contract can break **even when record counts match completely**.

### 2.1. Four Layers to Inventory

| Layer | Must Answer |
|---|---|
| **Data** | What data exists, where is it, who owns it, and what is the authoritative source? |
| **Queries/mutations** | How are components reading/writing, at what load and SLO? |
| **Schema/semantics** | What are the actual types, structures, constraints, versions, and lifecycles? |
| **Application contract** | What do consumers assume about results, ordering, errors, consistency, transactions, and security? |

### 2.2. Both Current and Target States Are Needed

Clearly label each item:

- **Observed current behavior:** already observed in runtime/data.
- **Declared existing contract:** approved requirement.
- **Target behavior:** desired behavior after migration.
- **Intentional behavior change:** deliberate change requiring approval from accountable owners.
- **Unknown:** insufficient evidence; must not fill in assumed values.

### 2.3. Inventory Before Designing the Target Schema

An `orders_by_customer` model in Cassandra or a GSI in DynamoDB should originate from verified access patterns. Creating a schema based solely on a sample JSON document often makes query paths infeasible or prohibitively expensive.

---

## 3. Pinpoint the Exact Migration Type

Not all changes are alike.

| Change Type | Example | Inventory Priority |
|---|---|---|
| Engine change | MongoDB → DynamoDB | Query/consistency/index/transaction semantics |
| Data model change | Embedded document → multiple tables | Relations, duplicate data, atomic updates |
| Partition/shard key change | `tenantId` → `tenantId#bucket` | Routing, hot partitions, query fan-out |
| Collection/table split | `orders` → order header + items | Invariants and read consistency |
| Source consolidation | Multiple regional stores → one global service | ID collisions, conflicts, residency |
| Region/provider change | Self-hosted → managed region | Latency, encryption, IAM, backup |
| Engine version upgrade | Driver/schema/protocol change | Compatibility, feature defaults |
| Access path change | Scan → query via GSI/index | Filter/sort/pagination semantics |
| CDC/stream change | Oplog/change stream → new events | Ordering, resume tokens, payload format |
| Single-field backfill | `currency`/`schemaVersion` | Missing/null, defaults, and concurrent writes |

### 3.1. Scope Must Be a Concrete List

Document:

~~~text
In scope:
  orders: primary collection
  orders_by_customer: read model
  order outbox and CDC
  Java Order API + nightly reconciliation job

Out of scope:
  accounting ledger (external authority)
  historical invoice archive (read-only)
  search ranking model

Dependencies:
  payment provider, IAM, KMS, Kafka
```

"Out of scope" does not mean ignoring their dependencies. For example, the accounting ledger is not migrated, yet remains a reconciliation source after cutover.

### 3.2. Pin Scope to a Point in Time

The inventory must include `capturedAt`, code revision/driver version, source topology, and traffic window. Data and queries change daily; a report from 3 months ago cannot be treated as current without refreshing.

---

## 4. Start with Data Flow Diagrams, Not Collection Lists

An illustrative business flow:

~~~mermaid
flowchart LR
    UI["Web/Mobile"] --> API["Java Order API"]
    API --> SRC["Order source NoSQL"]
    API --> CACHE["Redis cache"]
    API --> PAY["Payment service"]
    JOB["Nightly reconciliation"] --> SRC
    ADMIN["Support/admin tools"] --> SRC
    SRC --> CDC["Outbox / CDC"]
    CDC --> SEARCH["Search index"]
    CDC --> REPORT["Analytics sink"]
    CDC --> NOTIFY["Email worker"]
    ARCHIVE["Object archive"] <-->|"Invoice references"| SRC
~~~

### 4.1. Record Every Type of Writer

- Synchronous API writes.
- Scheduled batch jobs.
- Data import/backfill scripts.
- Admin/operations consoles.
- Event consumers and CDC replay jobs.
- Mobile/offline synchronization.
- External partners via integrations.
- Scheduled TTL/cleanup jobs.
- Manual support corrections.
- Old app versions still running during rolling deployment.

### 4.2. Record Every Type of Reader

- Point lookup API.
- List/search/filter endpoints.
- Dashboards/reporting.
- Export/ETL.
- Fraud checks.
- Customer support tooling.
- Cache warm-up.
- Monitoring/health probes.
- Audit/compliance retrieval.
- Backup/restore verification.

### 4.3. Do Not Overlook Infrequent Workloads

A query running quarterly to generate tax reports may not appear in 7 days of telemetry. Combine **code search, owners, scheduled jobs, access logs, and runbooks** instead of looking only at current top queries.

### 4.4. Indirect Read Paths

An endpoint may check Redis first, miss, and then query MongoDB. If you only look at cache-hit APM metrics, the database access pattern under peak cache-miss will not be captured accurately.

---

## 5. Data Inventory: Minimum Units and Attributes

An inventory table may include:

| Field | Example | Meaning |
|---|---|---|
| `assetId` | `orders-main` | Stable ID for the migration plan |
| `businessOwner` | Order domain | Who approves invariants/RPO |
| `technicalOwner` | Order platform team | Who implements and operates |
| `systemOfRecord` | MongoDB orders | Authoritative source |
| `storageScope` | cluster, db, collection | Replication boundary |
| `tenantScope` | Multi-tenant | Tenant isolation/checks |
| `region` | Primary + DR region | Residency and failure domain |
| `approxCount` | 50M docs | Backfill estimation |
| `avg/p99DocumentSize` | 1.2/24 KiB | Memory/network estimation |
| `growthRate` | 120 GB/day | Catch-up window |
| `update/deleteRate` | 10k/2k ops/s | CDC and tombstone pressure |
| `retention/TTL` | 365 days | Lifecycle/physical cleanup |
| `dataSensitivity` | PII / financial | Access/encryption/masking |
| `indexes` | tenant+createdAt | Query dependencies |
| `schemaVersions` | v1/v2/v3 | Mapping rules |
| `readers/writers` | API, batch, CDC | Contract owners |
| `backup/RPO/RTO` | Per asset | Recovery/cutover safety |
| `evidence` | Telemetry snapshot + owner | Inventory reliability |

### 5.1. Record Count Is Not Enough for Sizing

A collection of 10 million documents might contain 2 KiB/doc or 2 MiB/doc. Measure size distribution (p50/p95/p99/max); do not multiply count by a single sample.

### 5.2. Understand Duplicate Data

If the same `order` is stored in `orders`, `orders_by_user`, and `orders_by_day`, these may be **three representations of the same fact** and must not be counted as three distinct transactions during reconciliation.

### 5.3. Record Extended Attributes

Fields such as `isArchived`, `deletedAt`, `sourceVersion`, `etag`, and `lastUpdatedAt` can carry critical semantics for retention, conflict resolution, and CDC.

---

## 6. System of Record, Derived Data, and Rebuildable Sources

### 6.1. Authoritative Records

This is where a business decision is committed by contract. For instance, `orders` may be the primary source for order status.

### 6.2. Materialized Projections

`orders_by_customer` or an Elasticsearch index can be rebuilt from the source and change history, **but only when** sufficient history/mappers/schemas/permissions remain available.

### 6.3. Caches and Finite State

Redis may hold product caches, but it can also hold idempotency keys, one-time tokens, or quotas. Never mark all Redis keys as disposable.

### 6.4. External Source of Authority

A payment provider can verify that an amount was captured; a NoSQL backup does not automatically reverse a charge at the provider.

### 6.5. Rules for Marking `rebuildable`

Only mark `true` when you have:

1. The source data still exists.
2. Query/access to the source.
3. Complete historical changes/CDC or a suitable baseline.
4. Mapping code/version.
5. Rebuild time and capacity meeting RTO.
6. An independent validation oracle.
7. A retry/replay process that does not multiply side effects.

---

## 7. Inventorying Declared Schema and Actual Schema

NoSQL documents can be structurally flexible, yet **applications are never schema-less**: code still assumes specific fields, types, and constraints.

### 7.1. Declared Schema

May exist as:

- JSON Schema validation.
- Cassandra CQL table definitions.
- DynamoDB key schema + attribute conventions.
- MongoDB collection validators.
- Java DTOs/POJOs, Jackson annotations.
- Event Avro/Protobuf/JSON Schemas.
- Database index definitions.
- Application-level constraints and migration scripts.

### 7.2. Actual Schema

The data may contain:

~~~json
{"_id":"o-101","totalAmount":120000,"currency":"VND","status":"PAID"}
{"_id":"o-102","totalAmount":"120000","status":"PAID"}
{"_id":"o-103","totalAmount":null,"currency":"VND"}
{"_id":"o-104","items":[],"status":"CREATED"}
{"_id":"o-105","status":"REFUNDED","schemaVersion":1}
```

When older clients wrote multiple variants, a new DTO might deserialize some of them, whereas a **strict backfill** will fail or silently coerce incorrectly.

### 7.3. Record Type Distribution per Field

Example:

| Field | Observed variants | Migration implication |
|---|---|---|
| `_id` | String/UUID/BSON ObjectId | Canonical ID mapping |
| `totalAmount` | Number/String/Null/Missing | Validation and currency normalization |
| `createdAt` | ISO string/BSON Date/epoch | Timezone and precision |
| `status` | PAID/CANCELLED/REFUNDED/legacy values | Enum compatibility |
| `items` | Array/Null/Missing | List semantics |
| `tenantId` | String/Missing in legacy | Isolation/backfill policy |
| `metadata` | Object/string | Nested map/serializer |
| `version` | Number/Missing | Optimistic locking |

### 7.4. Use Intentional Sampling

Pure random sampling can miss the long tail. Combine:

- Random sampling at an appropriate rate.
- Stratified by tenant/time/schemaVersion.
- Top largest documents.
- Oldest/newest records.
- Known exceptional IDs (using pseudonyms or secure references).
- Dead-letter/parse-error cohorts.
- Data written by legacy app versions.

Do not export raw PII into inventory reports.

---

## 8. Missing, Null, Empty, and Zero Have Four Different Meanings

Example:

~~~json
{}
{"discount":null}
{"discount":0}
{"discount":""}
```

Depending on the domain:

- **Missing:** not written/no information provided.
- **Null:** intentionally unknown/not applicable.
- **Zero:** numeric value equal to 0.
- **Empty string:** blank string, may be considered invalid.
- **Empty array:** valid array with no elements.
- **Expired/deleted marker:** may no longer appear in read paths.

### 8.1. Why Do Migrations Break Meaning?

A mapper might call `getOrDefault("discount", 0)`, turning all missing/null values into 0 and causing pricing logic to treat the customer as having valid discount information.

### 8.2. DynamoDB/MongoDB/Cassandra Differ

DynamoDB has attribute types and attribute existence/non-existence; MongoDB distinguishes field presence from BSON Null; Cassandra has its own row/cell/tombstone semantics. Do not assume the old engine's null/missing equality and filter behavior carry over to the new engine.

### 8.3. How to Define Mappings

Each field requires:

~~~text
sourceType
sourcePresenceRule
targetType
targetPresenceRule
defaultRule
invalidValueRule
precisionRule
lossyTransformationAllowed?
ownerApproval
validationOracle
```

### 8.4. Do Not Add Defaults Silently During Copy

If a default alters business semantics, it requires owner approval and an auditable list of normalized records.

---

## 9. Data Types, Precision, and Units of Measure

### 9.1. Monetary Amounts

Do not convert `BigDecimal` to IEEE 754 `double` merely for serialization convenience when financial precision is required. If the source uses decimal/long minor units, define scale, rounding, and currency explicitly.

### 9.2. Timestamps

Document:

- UTC instant vs. local business time.
- Precision: seconds/milliseconds/microseconds.
- Whether timezone offset is preserved.
- DST ambiguity.
- If legacy inputs are epoch seconds, avoid misinterpreting them as milliseconds.
- Whether event ordering depends on timestamps.

### 9.3. IDs

MongoDB ObjectId/Binary UUID, UUID strings, DynamoDB partition keys, and Cassandra UUID/TIMEUUID are not equivalent in ordering or representation. Canonical mapping and uniqueness tests are required.

### 9.4. Binary/Blob

A document with large binary attachments may need to move to object storage with a stored reference. This changes atomicity, retries, cleanup, and authorization.

### 9.5. Strings

Unicode normalization, collation, case-insensitive comparison, locale sorting, and whitespace handling can vary across engines/indexes/clients.

### 9.6. Booleans/Enums

Legacy `"Y"`, `1`, `true`, and missing values must have conversion rules. Unknown enum values must be handled safely; never silently map everything to a privileged state.

---

## 10. Identity and Key Design: Logical, Physical, and Routing

An application may treat `orderId` as a unique logical key, while the target database may require a **partition key + sort key** to support queries.

Example access patterns:

~~~text
Get order by ID
List orders for tenant + customer, newest first
Find pending orders by merchant + day
Update one order using version predicate
```

An illustrative DynamoDB design could use:

~~~text
Table PK: ORDER#<orderId>
Table SK: METADATA
GSI1PK: CUSTOMER#<tenantId>#<customerId>
GSI1SK: <createdAt>#<orderId>
```

This is one example option, not the optimal choice for every dataset.

### 10.1. Record Key Invariants

- Is the ID globally unique or unique only within a tenant?
- Can the ID change?
- Is the partition key immutable?
- Is there a composite key?
- Could one tenant cause a hot key?
- Are time-range queries needed?
- Are there legacy records missing `tenantId`?
- Does sort order need a tie-breaker?

### 10.2. Key Collision

If two sources both have `_id="123"` belonging to different tenants, merging into one table using a single ID will overwrite records. A namespace/tenant-aware composite identity is required.

### 10.3. Key Skew

A massive `merchantId` chosen as the partition key for all writes can become hot. The inventory needs top-N key distributions and peak writes/s by key/partition cohort.

### 10.4. Server-Generated Keys

If the app relies on server-generated IDs, changing the target key generation strategy can affect idempotency and multi-record creation workflows; a contract is needed for when the ID is generated and returned.

---

## 11. Query Inventory: Operation List, Not Just a Few Sample Queries

Sample profile of a query:

~~~yaml
queryId: Q-ORDERS-002
owner: order-api
sourceEndpoint: GET /v1/customers/{id}/orders
sourceStore: orders-main
operation: LIST
filters:
  - tenantId = currentTenant
  - customerId = inputCustomer
sort:
  - createdAt DESC
  - orderId DESC
projection:
  - id
  - status
  - totalAmount
  - createdAt
pagination:
  type: keyset
  pageSizeP99: 100
consistencyRequirement: "fresh enough for account history"
traffic:
  steadyQps: 120
  peakQps: 1400
latencyTarget:
  p99Millis: 180
evidence:
  - "APM trace group"
  - "Owner-reviewed API contract"
status: OBSERVED_AND_REVIEWED
```

This YAML only illustrates an inventory entry, not a lesson metadata file.

### 11.1. Grouping Queries

- Point GET by primary key.
- Bounded range query.
- Secondary-index lookup.
- Filter + sort + pagination.
- Aggregation/group-by.
- Full-text/geospatial search.
- Batch scan/export.
- Conditional update.
- Multi-record transaction.
- Delete/TTL/soft-delete.
- CDC/outbox polling.
- Administrative/repair queries.

### 11.2. Record Weighted Workload

A query running 10,000 times/sec needs different prioritization from one running 5 times/day, yet a rare tax-reporting query can be a bigger **functional blocker** than a common query.

### 11.3. Record Results and Ordering

Not just `WHERE`, but also default sort, projection, pagination token semantics, limit behavior, NULL matching, duplicate rows, and total count policy.

---

## 12. Where to Discover Queries?

### 12.1. Static Code Inventory

Search repositories/DAOs/query builders, raw query strings, Criteria API, CQL statements, SDK calls, aggregation pipelines, and Redis commands.

### 12.2. Telemetry/Runtime Inventory

APM traces, database profilers/slow logs, driver metrics, index usage stats, query shapes, request throughput, p95/p99, retries.

### 12.3. Jobs and External Integrations

Cron, Airflow/ETL, Spark jobs, BI dashboards, support scripts, import tools, migration workers, serverless functions.

### 12.4. Unknown Clients

If database logs show an account/connection without an owner, do not ignore it. Mark `UNKNOWN_OWNER` and investigate before cutover.

### 12.5. Do Not Infer "No Trace" Means "No Query"

Sampling can skip low-volume operations; slow logs omit fast queries; month-end jobs may not have run within the observation window.

### 12.6. Time-Based Sampling

Document the window:

~~~text
7 days: daily API
30 days: weekly/monthly workloads
90 days or owner-confirmed: quarter-end processes
Peak campaign: burst access patterns
```

No single window guarantees 100% coverage; combine multiple sources of evidence.

---

## 13. Query Shape and Parameters: Do Not Store PII in the Profiler Catalog

Two queries may share the same shape with different parameters:

~~~javascript
db.orders.find({
  tenantId: "<tenant>",
  customerId: "<customer>"
}).sort({ createdAt: -1 }).limit(50);
~~~

Do not put real `tenantId`, emails, addresses, or card numbers into widely shared reports.

### 13.1. Use Fingerprints

Queries can be normalized into:

~~~text
collection=orders
filters=[tenantId:eq,customerId:eq]
sort=[createdAt:desc]
projection=[id,status,totalAmount]
pagination=limit
```

### 13.2. But Shape Does Not Capture Skew

The same query shape for a customer with 2 orders behaves differently from a customer with 3 million orders. Measure **cardinality distribution and heavy cohorts** without exposing identities.

### 13.3. Result Size

Record p50/p95/p99 rows and bytes returned. A query returning 10,000 rows can consume more network/memory than 100 small point reads.

### 13.4. Frequency Is Not Latency

An infrequent query causing a full collection scan during batch hours can saturate I/O and degrade p99 across the entire cluster.

---

## 14. Index Inventory: Which Index Serves Which Contract?

An index may exist for:

- Point lookup.
- Query filter.
- Sort.
- Uniqueness.
- TTL cleanup.
- Full-text search.
- Sparse/partial conditions.
- Geospatial lookup.
- Covering/projection.
- Optimistic concurrency access.

### 14.1. Many-to-Many Relationship

One query may use different indexes depending on parameters/selectivity; one index serves multiple query shapes.

### 14.2. Record Index State

- Definition: field order, sort direction, type.
- Partial/sparse/filter conditions.
- Collation/case rules.
- Uniqueness scope.
- Observed usage metrics.
- Build cost, size, and maintenance write overhead.
- Target access path/GSI/materialized view.
- Backfill/cutover readiness.

### 14.3. Do Not Pick Target Indexes by Source Index Name

A MongoDB compound B-tree index can support prefix filter/sort; a DynamoDB GSI requires key access and has its own eventual consistency semantics; Cassandra CQL cannot arbitrarily filter/sort like MongoDB; Redis key access is completely different. Map the **actual queries**.

### 14.4. Dropping an Index Is a Contract Change

A rarely used index serving emergency investigations or quarter-end exports can still be critical. An owner must sign off on dropping it or provide a replacement.

---

## 15. Inventorying Pagination and Ordering Queries

### 15.1. Offset Pagination

An API using `skip/limit` may have different semantics in the new system; large offsets can be very expensive, and under concurrent inserts/deletes, pages can duplicate or skip records.

### 15.2. Keyset/Cursor Pagination

Requires a stable sort key and a tie-breaker, e.g., `(createdAt, orderId)`; sorting only by `createdAt` produces unstable ordering when multiple records share the same timestamp.

### 15.3. Opaque Cursors

MongoDB cursors, Cassandra paging state, and DynamoDB `LastEvaluatedKey` **are not interchangeable**. Do not continue using opaque paging tokens from the old engine after cutover unless the API has a valid translation/versioning mechanism.

### 15.4. API Contract for `nextPageToken`

If clients may retain tokens for hours or days, you need a lifecycle plan for tokens issued before cutover:

- Are old tokens accepted until expiration?
- Token version/issuer?
- Does the request need to be routed back to the old source?
- What error code is returned if the token is no longer valid?
- Are no-duplicate / no-missing-record guarantees preserved across page transitions?

### 15.5. Count Semantics

Does `totalCount` need to be exact against a consistent snapshot or only approximate? A new engine may not support cheap exact counts for the same query.

---

## 16. Inventorying Read Consistency and Freshness

The contract must describe not just "read eventually consistent", but **which operation needs to see what and after how long**.

### 16.1. Read-Your-Writes

After updating a shipping address and receiving 200, must the user immediately see the new value on subsequent reads?

### 16.2. Monotonic Reads

Someone who has already seen an order as `PAID` should not see it revert to `PENDING` due to reading from a different replica, unless the business allows controlled state rollback.

### 16.3. Strong/Linearizable Operations

An inventory decrement or one-time token redemption may require an atomic conditional check/update; an eventual cache read is insufficient to protect invariants.

### 16.4. Stale-Tolerant Reads

Recommendations/analytics may tolerate delay within an explicit SLO (e.g., 5 minutes), rather than writing a vague "eventual".

### 16.5. Engine Characteristics

- MongoDB has read concerns, read preferences, and session semantics depending on deployment.
- Cassandra has per-operation consistency levels; do not infer from `R+W>N` alone that every query is linearizable.
- DynamoDB base-table reads offer a strongly consistent read option where supported, whereas GSI reads are eventually consistent.
- Redis Cluster failover with async replication does not by default preserve every write acknowledged on the old primary.
- Elasticsearch search/index refresh introduces its own near-real-time visibility delay.

### 16.6. Seeing a New Record on Target Does Not Prove Consistency

Test across multiple clients, concurrent writes, failovers, and reads from different replicas.

---

## 17. Inventorying Write Commands: Atomicity Contracts

A table:

| Operation | Pre-write condition | Effect | Required atomicity |
|---|---|---|---|
| Create order | Request ID does not exist | Create order and outbox | No duplicates created |
| Reserve inventory | Available >= quantity | Decrement available, increment reserved | Atomic per product/partition by design |
| Update order status | Version = expected | Transition state, increment version | Compare-and-set |
| Cancel order | Order not shipped | Change status + release reservation | Transaction/saga/reconciliation |
| Delete personal data | Authorized deletion | Tombstone/delete + downstream | No resurrection after restore |
| Batch import | New source event ID | Upsert many records | Idempotent replay |

### 17.1. `upsert` Can Be Dangerous

On the source, `updateOne` only modifies field A; on the target, a `PutItem` replacing the whole item can accidentally wipe out fields omitted from the payload.

### 17.2. Atomic Update Operators Differ

MongoDB `$inc` and `$set`, Cassandra conditional/LWT, and DynamoDB `UpdateExpression`/`ConditionExpression` have different semantics. Do not port commands by translating operator names while dropping read-modify-write logic.

### 17.3. Idempotency

Retries after timeouts may resend an already-committed write. Stable operation/request IDs and duplicate-detection rules are required.

### 17.4. Optimistic Locking

If the source checks `version=7` before changing it to 8, the target must preserve an equivalent condition. Unconditional overwrites cause lost updates.

### 17.5. Batch Atomicity

A "batch write" may simply be multiple writes sent in one request with no all-or-nothing guarantee. Document transaction contracts and partial failure handling separately.

---

## 18. Multi-Record Transactions and Business Invariants

Example invariant:

\[
\text{available}+\text{reserved}+\text{sold}=\text{totalStock}
\]

Moving from a multi-document transaction to multiple independent writes can temporarily or permanently break invariants if a process crashes.

### 18.1. Check Exact Transaction Boundaries

- One item/document?
- One partition?
- Multiple items in the same partition?
- Multiple collections/tables?
- Cross-service with payment?
- Client-side saga/outbox?

### 18.2. Target Need Not Mimic Everything Identically If Approved

You can shift to a reservation ledger, conditional writes, transactional APIs, sagas, and idempotent compensation. However, this is a **design change**, not just a data copy; it requires owners and contract tests.

### 18.3. Do Not Allow "Indefinitely Temporarily Wrong"

If eventual reconciliation is chosen, there must be bounded lag, a conflict strategy, and a mechanism to detect broken invariants.

### 18.4. Record Failover Behavior

If a write outcome is unknown during a primary failover, will the application query a request ledger, perform an idempotent retry, or send a compensating action? These decisions must be clarified before migration.

---

## 19. Schema Versioning, Backward Compatibility, and Rolling Deployment

In many systems, old and new app versions run concurrently:

~~~text
App v1 reads:
  status, total

App v2 reads:
  status, totalAmount, currency

Writer v2 begins writing:
  schemaVersion=2
```

If app v1 does not understand `totalAmount`, it can crash during a rolling rollout.

### 19.1. Expand–Migrate–Contract

A general approach:

1. **Expand:** readers are compatible with both old and new schemas; writers include versions if needed.
2. **Migrate:** backfill data, with metrics alerting on parse/mapping failures.
3. **Switch:** cut over reads/writes once safety gates pass.
4. **Contract:** remove old schema/code/indexes only when no dependent consumers remain.

### 19.2. Forward/Backward Compatibility

- **Backward compatible reader:** new code can read old data.
- **Forward compatible reader:** old code does not break when encountering new fields within the designed scope.
- **Writer compatibility:** new writers do not break old consumers.

### 19.3. Unknown Enums

If an old client encounters `REFUNDED_PARTIALLY`, it must not silently treat it as `PAID` if that alters permissions or financial outcomes. An explicit unknown-state policy is required.

### 19.4. Rollback Window

If a new writer starts producing data unreadable by the old binary, rolling back code without a downgrade migration will fail. The inventory must document **bidirectional readability** or mark the point where direct rollback is no longer possible.

---

## 20. TTL, Soft Delete, Hard Delete, and Retention

### 20.1. TTL Does Not Mean Deletion to the Exact Second

Many engines run cleanup asynchronously. If business rules require a token to expire at 10:00, the application must check the expiry field upon use rather than relying solely on physical cleanup.

### 20.2. Soft Delete

A record with `deletedAt != null` still exists in the database; legacy queries may filter it out by default. If a target query forgets that filter, users see deleted data again.

### 20.3. Tombstones

Cassandra uses tombstones with repair/GC semantics; MongoDB soft delete or DynamoDB TTL does not automatically behave like Cassandra tombstones. Do not map the word "delete" while ignoring lifecycle semantics.

### 20.4. GDPR/Privacy/Retention

Data deleted from the primary may still reside in backups, CDC, archives, or search indexes per policy. Migration must preserve deletion correctness and compliance scope, and avoid replicating data past retention.

### 20.5. Legal Hold

Datasets with retention exceptions must be flagged; do not apply a new TTL across all records if legal hold or financial recordkeeping applies.

### 20.6. Old Restores

Migrations often involve rollback/restore; an old backup can resurrect revoked permissions or deleted PII. A deletion ledger/reconciliation policy is needed.

---

## 21. CDC, Outbox, and Events: Also an Application Contract

Some consumers do not read the database directly but consume events instead.

~~~text
Order write
  -> source NoSQL
  -> CDC/outbox
  -> Kafka/event stream
  -> search projector
  -> notification worker
  -> audit sink
```

### 21.1. Inventory Event Schemas

- Topic/stream/collection name.
- Event key/partitioning.
- Payload schema/version.
- Change type: insert/update/delete.
- Before/after images.
- Stable event ID and source version.
- Ordering guarantees.
- Retry/duplicate/redelivery behavior.
- Dead-letter queue.
- Retention/compaction/tombstone behavior.
- Consumer checkpoint/resume token.
- Data sensitivity.
- Consumer owner.

### 21.2. Ordering Does Not Transfer Automatically Across Engines

MongoDB Change Streams, DynamoDB Streams, Kafka partitions, and Cassandra CDC have their own ordering scopes. Do not use commit timestamps as a global order unless the protocol guarantees it.

### 21.3. Exactly-Once Cannot Be Inferred from the Connector

If a consumer receives duplicate events after retries, it must be idempotent using event ID/source version. A transactional outbox can protect atomicity between a business record and event emission intent within a supported storage boundary.

### 21.4. Delete Events

In some systems, deletes carry a tombstone/null payload or a TTL-generated stream event. Downstream consumers must understand this and avoid resurrecting records from late-arriving events.

### 21.5. Rebootstrap

If a consumer falls behind log retention or its resume token expires, you need a resnapshot + change tailing with an appropriate watermark/cutover. Never skip changes and report synchronization success.

---

## 22. Security Contracts Are Part of Migration

Checklist items:

- Authentication: password/token/mTLS/IAM.
- Roles and read/write permissions per collection/table/index.
- Tenant isolation.
- Field-level access/redaction.
- Data residency/region.
- Encryption at rest and TLS in transit.
- KMS keys, truststores, secrets rotation.
- Audit trail and privileged operations.
- Data masking in staging.
- Retention and deletion requests.
- Backup/restore access boundaries.
- Log/trace data exposure.

### 22.1. Queries Missing a Tenant Filter

If the source uses a separate database per tenant, but the target consolidates tenants into one table, a point lookup by `orderId` without tenant authorization can create cross-tenant data exposure.

### 22.2. Security Is Not Just Database ACLs

An app account has permission to read the table, while the API layer must enforce record ownership per tenant. Changing keys/indexes can expose filter bugs.

### 22.3. Do Not Put Production PII Into Test Environments Arbitrarily

Use synthetic data or approved masking. A successful migration test is not worth a data leak.

### 22.4. Security Rollback

If switching to a new role model, rolling back might leave the old app with overly broad permissions or missing required permissions. Document mappings and test the rollback direction too.

---

## 23. Error, Retry, and Timeout Contracts

Example API responses:

~~~text
404: Order does not exist
409: Conflict/version mismatch
429: Rate limited
503: Dependency temporarily unavailable
504: Timeout, write outcome may be unknown
```

### 23.1. Engine Errors Are Not Equivalent to API Errors

A `ConditionalCheckFailed` in the target may map to 409, not 500. A `ProvisionedThroughputExceeded` may require bounded retries/backoff and report 429/503 depending on the contract.

### 23.2. Timeout Does Not Prove Write Failure

The server may commit while the response is lost. Migration must preserve operation IDs, idempotency, and a way to look up the outcome.

### 23.3. Retry Budget

If the target throttles, unbounded retries will cause a retry storm. Document max attempts, deadline, jitter/backoff, and when not to retry.

### 23.4. Pagination/Partial Results

A scan may return results page by page; timing out midway does not mean the whole query is atomic. The API must specify resume tokens and failure handling.

### 23.5. Exception Types

If Java code catches old-driver exceptions in many places, changing drivers can cause retry/circuit-breaker logic to be bypassed. The inventory must list exception mappings in repository adapters and handlers.

---

## 24. Latency, Throughput, and Cost Contracts

Before migration, record baselines per operation:

| Operation | Peak QPS | p99 target | Typical/result size | Criticality |
|---|---:|---:|---|---|
| Get order by ID | 10k/s | 80 ms | 2 KiB | Critical |
| List customer orders | 2k/s | 180 ms | 50 rows | High |
| Reserve inventory | 5k/s | 100 ms | Conditional write | Critical |
| Export daily settlement | 2/day | 30 min batch | Millions rows | High |
| Search orders | 700/s | 400 ms | 20 hits | Medium |
| Reconcile payment | 1/day | 1 hour | Aggregations | Critical completeness |

Numbers in the table are illustrative assumptions, not benchmarks.

### 24.1. Separate Peak from Average

An endpoint averaging 100 QPS but hitting 20k QPS during promotions can trigger hot-key throttling on the target.

### 24.2. Read/Write Amplification

An API that previously needed 1 DB request may need 5 concurrent writes after denormalization. Measure target operation count and read/write capacity costs, not just per-call latency.

### 24.3. Data Egress and Backfill

Cross-region migration incurs network egress costs and throughput limits, in addition to dual-write, CDC, and index backfill.

### 24.4. p99 Is Not Server Execution Time

Client pool wait, retries, TLS, network, serialization, and fanout all contribute. Instrument both logical requests and driver attempts.

### 24.5. Set Measurable Acceptance Gates

Do not write "good performance". Specify p95/p99, error rate, throttling, saturation, TTL/index lag, consistency tests, and maximum approved cost.

---

## 25. Scoping the Inventory by Time and Organization

### 25.1. By System

Source database, app repositories, stream processors, jobs, admin tools, runtime telemetry.

### 25.2. By Time

- Peak.
- Off-peak hours.
- End-of-day/week/month.
- Promotion campaigns.
- Retention/TTL expiry cycles.
- Replication/failover/backup windows.
- Quarterly compliance/export tasks.

### 25.3. By Data Cohorts

- Active/historical.
- Soft-deleted.
- Expired/near-expiry.
- Legacy schema versions.
- Hot and cold tenants.
- Large documents/partitions.
- Known outliers.
- Security-sensitive entities.

### 25.4. By Actor

- API clients.
- Internal background workers.
- Support operators.
- External partners.
- Unknown service accounts.
- Disaster recovery/backup tooling.

### 25.5. Every Inventory Entry Needs Evidence and Confidence

Example:

~~~text
Q-042:
  source=APM+code-review
  observed=2026-11-01..2026-11-14
  ownerReviewed=yes
  confidence=HIGH

Q-043:
  source=quarterly-report-owner
  runtimeObserved=no
  confidence=MEDIUM
  action=run controlled replay before cutover
```

Do not treat MEDIUM/UNKNOWN as "done" if the contract is critical.

---

## 26. Data Contract Catalog Template

Each asset can be represented in version-controlled YAML:

~~~yaml
assetId: orders-main
owner:
  business: order-domain
  engineering: order-platform
source:
  engine: MongoDB
  clusterAlias: prod-orders
  database: commerce
  collection: orders
  region: region-a
authority: PRIMARY_SOURCE_OF_TRUTH
scope:
  tenants: all
  excludedCohorts:
    - legal-hold-reviewed-separately
schema:
  currentVersions: [1, 2, 3]
  idRule: tenantId + orderId
  nullableFields:
    - couponCode
  schemaDriftObserved: true
workload:
  peakReadsPerSecond: 12000
  peakWritesPerSecond: 7000
  targetMaxLagSeconds: 5
retention:
  defaultDays: 365
  deletePropagationRequired: true
security:
  sensitivity: RESTRICTED
  tenantIsolationRequired: true
migration:
  targetAssetId: orders-v2
  backfillSourceVersion: pending
  cutover: not-approved
  rollbackWindowHours: 48
  unknowns:
    - "legacy records without tenantId"
  ownersApproved: false
~~~

### 26.1. Templates Do Not Replace Measured Data

Anyone filling in `peakWritesPerSecond: 7000` must cite the source and time range. If evidence is lacking, mark it as an assumed estimate.

### 26.2. Keep the Catalog as a Versioned Artifact

Changing a query/schema/feature flag must update the catalog or create a migration delta. A static file approved once and forgotten is insufficient to protect cutover.

### 26.3. Do Not Store Secrets/Raw PII

The catalog stores only references/metadata. Secret values, tokens, and personal data must not go into Git or reports.

---

## 27. Query Contract Catalog Template

~~~yaml
queryId: Q-CUSTOMER-ORDER-LIST
consumer: order-web-api
operation: LIST
logicalEntity: Order
source:
  engine: MongoDB
  collection: orders
parameters:
  - name: tenantId
    type: string
    required: true
  - name: customerId
    type: string
    required: true
filter:
  - tenantId EQ
  - customerId EQ
sort:
  - createdAt DESC
  - orderId DESC
pageSizeMax: 100
resultContract:
  stableOrdering: true
  noCrossTenantRecords: true
  nullHandling: preserve
  paginationTokenCompatibility: "versioned"
consistency:
  readYourWritesRequired: true
failureSemantics:
  notFoundStatus: 404
  timeoutHandling: bounded-retry
observability:
  metricName: nosql.client.operation
  peakQpsObserved: 1400
  resultBytesP99: 102400
target:
  tableOrIndex: orders_by_customer
  gap: "GSI freshness and read-your-writes"
validation:
  owner: order-platform
  contractTests: pending
~~~

A query entry should clearly state **what definitely remains unresolved**, not just the target mapping. If `readYourWritesRequired` is true while the target GSI is eventual, that is a design blocker needing a solution, not an optional field to ignore.

---

## 28. Source → Target Matrix per Operation

MongoDB → DynamoDB example:

| Operation | Source behavior | Target candidate | Gap to decide |
|---|---|---|---|
| GET by ID | `_id` lookup | `GetItem` PK | ID+tenant key mapping |
| List by customer/date | Compound index filter/sort | Query GSI | GSI eventual, tie-breaker |
| Increment counter | `$inc` atomic | UpdateExpression ADD/SET | Bounds/conditions |
| CAS version | Filter `{id,version}` + `$inc` | ConditionExpression | Missing version cases |
| Multi-document update | Transaction | Transaction API or redesign | Transaction limits/cost |
| Aggregation by month | Aggregation pipeline | Materialized report / analytics | Not a direct Query equivalent |
| Delete expired sessions | TTL index | DynamoDB TTL + app expiry check | Physical cleanup asynchronous |
| Stream changes | Change Streams | DynamoDB Streams/outbox | Payload, order, retention |
| Scan export | Bounded cursor | Parallel Scan/export | Consistency, throttle, resumability |

This is an **investigation table**, not an automated conversion guide.

### 28.1. Do Not Assign `1 source query = 1 target query`

An aggregation query may need a precomputed view, event stream, or external analytics. Conversely, several source queries may be consolidated on the target via a new access pattern.

### 28.2. Consistency Gaps Are Design Blockers

If the source has a multi-doc transaction and the target candidate cannot guarantee the invariant within the chosen API/partition limits, you must **redesign the workflow**, not merely swap drivers.

### 28.3. Measure Extra Writes for Indexes/Read Models

An order-creation API may need to update multiple materialized views. Cost and failure handling change; the mutation inventory must cover all derived writes.

---

## 29. Cassandra: Keyspaces, Partition/Clustering Keys, and Queries

Cassandra uses a data model heavily dependent on access patterns.

Example:

~~~sql
CREATE TABLE orders_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    order_id uuid,
    status text,
    amount_minor bigint,
    PRIMARY KEY (
        (tenant_id, customer_id),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id ASC
);
~~~

### 29.1. What to Inventory

- Keyspace/table and replication strategy per DC.
- Partition key/clustering columns.
- Partition size p50/p99/top outliers.
- Query shapes and `ALLOW FILTERING`/secondary index usage.
- TTL/default TTL and tombstones.
- Consistency levels per read/write.
- LWT/conditional updates.
- Batch semantics.
- Materialized views/indexes/SAI depending on installation.
- Repair/compaction strategy.
- CQL schema/migrations and Java driver mapping.

### 29.2. Do Not Treat Cassandra as Relational SQL

A query like `WHERE status='PAID' ORDER BY created_at DESC` across the entire dataset may not fit an existing base table. It usually requires a query-driven table/read model or external search/analytics.

### 29.3. Account for Partition Growth

If using `(tenantId,customerId)` and one customer has millions of orders, partition size can become problematic. The migration inventory needs distributions and buckets, not just averages.

### 29.4. Consistency Is Not "Preserved" by Name Alone

`LOCAL_QUORUM`, `ONE`, LWT, and counters each have distinct semantics; map them to concrete business contracts.

---

## 30. MongoDB: Document Shape, Aggregation, and Index Semantics

A MongoDB source might use:

~~~javascript
db.orders.find(
  {
    tenantId: "<tenant>",
    customerId: "<customer>",
    deletedAt: { $exists: false }
  },
  {
    _id: 1,
    status: 1,
    totalAmount: 1,
    createdAt: 1
  }
).sort({ createdAt: -1, _id: -1 }).limit(100);
~~~

### 30.1. Inspect the Entire Pipeline

An aggregation with `$lookup`, `$group`, `$unwind`, `$facet`, `$sort`, `$merge`, or computed fields does not necessarily translate directly to a target NoSQL store. Record the source query shape and output contract.

### 30.2. Index Definitions

Compound, partial, TTL, collation, unique, and text/geospatial indexes can be invisible application dependencies. Record index sizes/usage and target replacements.

### 30.3. BSON Types

ObjectId, Decimal128, Date, Binary, and null/missing require mapping. Do not serialize BSON ObjectId to a string and implicitly assume ordering/time semantics remain identical.

### 30.4. Write Concerns and Sessions

Note transactions, read concerns, retryable writes, read preferences, and causal/session semantics used by the application.

### 30.5. Change Streams

Resume tokens and event payloads need a versioning/discovery/retention plan. You cannot simply copy a MongoDB token to a target stream.

---

## 31. DynamoDB: Keys, GSIs, and Item Constraints

A migration to/from DynamoDB must inventory:

- Table key schema and item attributes.
- GSIs/LSIs, projected attributes, and access patterns.
- ConditionExpressions/transaction APIs.
- Per-item/transaction/operation size limits per service version.
- Read consistency (base table vs. GSIs).
- RCU/WCU or on-demand traffic behavior.
- Hot partition/key distribution.
- TTL attribute semantics.
- Streams, event views, retention.
- PITR/backup/restore behavior.
- IAM policies, encryption keys, and region/account.
- SDK retries/throttling.

### 31.1. Do Not Turn Filter Expressions Into Primary Access Paths

If a target query reads a huge number of items from a partition and then filters `status='PAID'`, consumed capacity can spike even when output is only a few records.

### 31.2. GSIs Do Not Automatically Match Base Read Freshness

A GSI has asynchronous propagation; if the contract requires read-your-writes, you need an alternate read path, session cache, read-through authority, or an intentional contract change.

### 31.3. Data Model vs. Item Size

A large MongoDB document converted directly into a DynamoDB item can exceed supported item size limits. Inventory p99/max item sizes and design splitting/object storage.

### 31.4. Target-Specific Cost

Queries and writes are billed by throughput/items/indexes; the inventory must be thorough enough to model costs and test peaks.

---

## 32. Redis: Key Patterns, TTL, and Atomic Scripts

If the source or target involves Redis, do not just count keys.

### 32.1. Key Namespace

~~~text
session:<user>
cart:<tenant>:<user>
idempotency:<operationId>
ratelimit:<tenant>:<window>
catalog:<sku>
~~~

### 32.2. Data Structures

Strings, hashes, lists, sets, sorted sets, streams, probabilistic structures, or modules have distinct APIs and semantics.

### 32.3. TTL

Measure TTL distribution and the proportion of keys without TTL. An expired key may be cleaned up asynchronously. Migration must preserve *logical expiration time*, rather than copying remaining TTL and creating an incorrect new expiry.

### 32.4. Atomicity

Lua scripts/transactions/`SET NX`, locks, counters, and compare logic can be contract-critical. Never replace `SET NX` with separate GET and SET commands.

### 32.5. Redis Cluster

Hash slots, key tags, multi-key command constraints, MOVED/ASK redirects, and replication/failover affect correctness when changing topology.

### 32.6. Role of Redis

If it is purely a derived cache, you may choose to rebuild instead of transferring data. If it holds idempotency/queue authority, the same strategy cannot be applied.

---

## 33. Elasticsearch/OpenSearch: Mappings and Search Semantics

A search index is more than just documents:

- Analyzer/tokenizer/normalizer.
- Mapping: text vs. keyword, numeric/date.
- Nested vs. object fields.
- Collation/fuzzy scoring.
- Sorting/missing values.
- Synonyms and language rules.
- Ingest pipelines.
- Aliases/data streams/rollover/ILM.
- Refresh visibility and index lag.
- Search query DSL.
- Pagination (`search_after`, PIT context, or other).
- Replicas/shard placement.
- Security/document-level restrictions.

### 33.1. Search Ordering Can Differ

If relevance scoring/analyzers change, the same keyword may return results in a different order. "Identical data" does not guarantee the search API contract is met.

### 33.2. Counts and Deleted Docs

Segment cleanup is asynchronous; byte counts/index doc counts and query results must be verified semantically, not by using filesystem size as the sole oracle.

### 33.3. Aliases and Zero-Downtime Cutover

Inventory alias consumers and query endpoints, not only concrete index names. Switching an alias can serve as a cutover point, provided CDC ingestion and read consistency are safeguarded accordingly.

---

## 34. Inventorying Relationships and Denormalization

NoSQL commonly stores duplicated data to optimize queries:

~~~text
orders/{orderId}
orders_by_customer/{customerId}/{createdAt}/{orderId}
orders_by_merchant/{merchantId}/{createdAt}/{orderId}
```

### 34.1. Dependency Relationships

- What children does the primary entity have?
- One-to-many or many-to-many?
- Is data embedded or referenced?
- Are there orphan records?
- How does the application implement cascading deletes?
- How many projections does a parent update fan out to?
- Is there event sourcing/a ledger behind it?

### 34.2. Do Not Copy the Same Record Multiple Times and Miscount

A single fact can be denormalized across 3 tables; the inventory needs lineage and dedup identifiers.

### 34.3. Where Does Referential Integrity Live?

You cannot assume the target database has equivalent foreign keys. If invariants are enforced by the application/consumers, document and test them.

### 34.4. Splitting/Merging Models

Splitting one document into multiple items can alter atomicity and partial-read behavior. Does the API contract require returning all children at the same version?

---

## 35. Historical Data: Do Not Measure Only Active Data

Easily overlooked cohorts:

- Orders from 5 years ago.
- Records lacking `schemaVersion`.
- IDs generated by legacy systems.
- Soft-deleted/archived records.
- Legal hold records.
- Oversized documents.
- Null/missing `tenantId`.
- Unicode/emoji/language-specific text.
- Unusual timezones or DST.
- Retry duplicates.
- Out-of-order CDC events.
- Tombstones not yet cleaned up.
- Manually corrected records.

### 35.1. Sample by Age

Mapping results for records written yesterday may look fine, while data created three application versions ago behaves completely differently.

### 35.2. Quarantine Instead of Silently Dropping

When encountering a malformed record, log an immutable reference, error code, and owning handler. Never skip it and report backfill complete because the job processed 100%.

### 35.3. Pre-Backfill Remediation May Be Needed

Sometimes fixing schema drift in the source via a controlled process is better than writing dozens of unclear conversion branches. However, weigh audit/rollback needs and do not alter business facts without approval.

---

## 36. Data Quality Profiling

For each asset:

| Check Type | Example | Oracle |
|---|---|---|
| Completeness | `tenantId` missing | Rate and safe list |
| Type conformity | `totalAmount` numeric/decimal | Lossless mapping |
| Uniqueness | `(tenantId,orderId)` | No collisions |
| Valid values | `status` in enum set | Legacy values have policy |
| Referential integrity | Order → customer/invoice | No unapproved orphans |
| Temporal consistency | `updatedAt >= createdAt` | Exceptions explained |
| Business invariant | `paidAmount <= authorizedAmount` | Finance owner approved |
| Freshness | CDC lag | Target SLA |
| Delete correctness | `deletedAt`/tombstone | No resurrection |
| Security | Cross-tenant references | No data leaks |
| Size constraints | Max item/document size | No dropped records due to limits |
| Encoding | UTF-8, binary, timezone | Reversible/approved loss |

### 36.1. When Is `0 Errors` Required?

For payments/idempotency/tenant isolation, zero unreviewed violations may be mandatory. For rebuildable cache data, the business may accept an error budget. Decisions must follow the contract, not be invented by a migration script.

### 36.2. Checksums Require Canonicalization

If source BSON and target JSON have different representations, hashing raw bytes will mismatch even when semantically equivalent. Use a canonical logical representation with clearly defined fields/types/sorting/numbers/timestamps.

### 36.3. Counts Are Not Enough

Two sets of 50 million records differing by one million IDs still have matching counts. You need ID coverage, canonical content checks, stratified samples, and business invariants.

---

## 37. Java Contracts: DTOs, Repositories, and Driver Behavior

A Spring/Java application may have these layers:

~~~text
HTTP Controller
     |
Service / Domain
     |
Repository interface
     |
MongoDB-specific adapter
```

A clean migration can add a target adapter, yet it will not automatically preserve the contract if the new adapter returns different values.

### 37.1. Inventory DTO Assumptions

- Required fields.
- Jackson serialization aliases.
- Default values.
- Unknown enum handling.
- BigDecimal/Instant mapping.
- Bean validation rules.
- Null and missing semantics.
- Immutable records/builders.
- UUID and binary encodings.

### 37.2. Inventory Repository Semantics

- Not found: `Optional.empty`, null, or exception.
- Writes: ack/conditional conflict/error mapping.
- Read consistency.
- Pagination behavior.
- Timeout and retry.
- Transaction boundaries.
- Soft-delete filtering.
- Tenant isolation.

### 37.3. Test with the Same Interface Contract

An effective practice is running **one suite of contract tests** against both the source adapter and the target adapter. Any differences in results must be classified as an intentional change or a blocker.

### 37.4. Do Not Depend on Driver Exceptions in the Business Layer

Map driver errors to domain errors with clear semantics; otherwise controllers may return 500 instead of 409 after migration.

---

## 38. Java: Modeling `QueryContract` for Inventorying

The following Java 17 example **defines metadata about an access pattern**. It does not execute queries and does not prove the target satisfies the contract; its purpose is to provide a structure for review.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Objects;
import java.util.Set;

public record QueryContract(
    String queryId,
    String consumer,
    Operation operation,
    String assetId,
    List<String> filterFields,
    List<String> sortFields,
    Set<String> projectedFields,
    boolean tenantBound,
    boolean readYourWritesRequired,
    Duration p99Target,
    int maxPageSize
) {
    public enum Operation {
        POINT_READ, LIST, SEARCH,
        CONDITIONAL_WRITE, DELETE, AGGREGATE
    }

    public QueryContract {
        Objects.requireNonNull(queryId);
        Objects.requireNonNull(consumer);
        Objects.requireNonNull(operation);
        Objects.requireNonNull(assetId);
        filterFields = List.copyOf(filterFields);
        sortFields = List.copyOf(sortFields);
        projectedFields = Set.copyOf(projectedFields);
        Objects.requireNonNull(p99Target);

        if (queryId.isBlank() || assetId.isBlank()) {
            throw new IllegalArgumentException(
                "Query ID and asset must be nonblank"
            );
        }
        if (p99Target.isNegative() || p99Target.isZero()) {
            throw new IllegalArgumentException(
                "Latency objective must be positive"
            );
        }
        if (maxPageSize < 0) {
            throw new IllegalArgumentException(
                "Page size cannot be negative"
            );
        }
    }
}
~~~

### 38.1. Do Not Treat This Record as Complete

Real contracts also include correctness, pagination tokens, errors, durability, consistency, filter operators, SLO measurement windows, and dependencies. The structure above can be extended or backed by a full YAML schema.

### 38.2. `tenantBound=true` Is a Claim That Needs Testing

An owner stating from code/config that an endpoint is tenant-bound does not prove there are no cross-tenant leaks; negative security tests are required.

### 38.3. Stable Query Names

A stable `queryId` links telemetry, owner approvals, migration designs, and validation reports, even as implementations switch drivers.

---

## 39. Java Micrometer: Measuring Query Shapes Without Leaking Data

Instrumenting at the repository boundary helps inventory workloads.

~~~java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.Objects;
import java.util.function.Supplier;

public final class RepositoryQueryMetrics {

    private final MeterRegistry registry;

    public RepositoryQueryMetrics(MeterRegistry registry) {
        this.registry = Objects.requireNonNull(registry);
    }

    public <T> T observe(
            String boundedQueryId,
            String engine,
            Supplier<T> action) {

        String id = boundedId(boundedQueryId);
        String store = boundedEngine(engine);

        Timer timer = Timer.builder(
                "nosql.repository.query.latency")
            .tag("query_id", id)
            .tag("engine", store)
            .register(registry);

        return timer.record(action);
    }

    private String boundedId(String id) {
        return switch (id) {
            case "Q-GET-ORDER" -> "Q-GET-ORDER";
            case "Q-LIST-ORDERS" -> "Q-LIST-ORDERS";
            case "Q-RESERVE" -> "Q-RESERVE";
            default -> "OTHER";
        };
    }

    private String boundedEngine(String engine) {
        return switch (engine) {
            case "mongo" -> "mongo";
            case "dynamo" -> "dynamo";
            case "cassandra" -> "cassandra";
            default -> "other";
        };
    }
}
~~~

### 39.1. Use Only Bounded Labels

Do not attach `customerId`, `orderId`, raw query strings, or arbitrary tenant IDs as tags. High-cardinality metrics can overload monitoring systems and leak sensitive information.

### 39.2. Measure the Proper Scope for Synchronous vs. Async

`Timer.record(action)` times synchronous execution. For async SDKs returning `CompletionStage`, measure **until the stage completes**, not merely until the future is returned.

### 39.3. Add Attempts and Outcomes

In production, measure success/conflict/not-found/throttle/timeout, retry attempts, result bytes, pool wait, and client/server latency. A single p99 metric is not enough to pinpoint migration regressions.

### 39.4. APM Sampling Bias

If trace sampling is low, do not use trace counts as total query frequency. Metric counters are more reliable for throughput, while tracing is for root-cause analysis.

---

## 40. Java: Contract Tests for Null/Missing and Versioned Writes

Example defining an interface with explicit semantics:

~~~java
import java.math.BigDecimal;
import java.util.Optional;

public interface OrderRepository {
    Optional<Order> findByTenantAndId(
        String tenantId,
        String orderId
    );

    boolean updateAmountIfVersionMatches(
        String tenantId,
        String orderId,
        long expectedVersion,
        BigDecimal newAmount
    );

    record Order(
        String tenantId,
        String orderId,
        BigDecimal amount,
        long version
    ) {}
}
~~~

A shared test suite for both source and target adapters:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.math.BigDecimal;
import java.util.function.Supplier;
import org.junit.jupiter.api.Test;

public abstract class OrderRepositoryContractTest {

    protected abstract OrderRepository repository();
    protected abstract void seed(
        OrderRepository.Order order
    );

    @Test
    void wrongTenantCannotReadAnotherTenantsOrder() {
        seed(new OrderRepository.Order(
            "tenant-A", "o-1",
            new BigDecimal("100.00"), 2
        ));

        assertTrue(
            repository().findByTenantAndId(
                "tenant-B", "o-1"
            ).isEmpty()
        );
    }

    @Test
    void updateRejectsStaleVersion() {
        seed(new OrderRepository.Order(
            "tenant-A", "o-2",
            new BigDecimal("100.00"), 2
        ));

        boolean updated =
            repository().updateAmountIfVersionMatches(
                "tenant-A",
                "o-2",
                1,
                new BigDecimal("200.00")
            );

        assertFalse(updated);
        assertEquals(
            new BigDecimal("100.00"),
            repository().findByTenantAndId(
                "tenant-A", "o-2"
            ).orElseThrow().amount()
        );
    }
}
~~~

### 40.1. Test Fixtures Must Be Isolated

Tests require dedicated test containers/namespaces and clean state resets. Never seed using real production orders.

### 40.2. Contracts Are Essential but Not Sufficient

These unit/integration tests do not cover concurrent races, network partitions, failovers, or consistency anomalies. Add chaos/integration scenarios as required.

### 40.3. Do Not Compare `BigDecimal` Without a Scale Policy

`new BigDecimal("100.00")` and `new BigDecimal("100.0")` have the same numeric value, yet `equals` differs due to scale. The domain contract must define canonical scale before reconciling source and target.

### 40.4. Unknown/Timeout

The adapter must distinguish deterministic conflicts from **unknown outcomes** to prevent retries from duplicating transactions.

---

## 41. Java: Comparing Canonical Records Instead of Raw JSON

A migration might convert BSON Decimal128 to Java BigDecimal, altering field ordering and type encoding.

An illustrative canonicalization helper:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

public record CanonicalOrder(
    String tenantId,
    String orderId,
    long amountMinor,
    String currency,
    String status,
    Instant updatedAt,
    boolean deleted
) {
    public CanonicalOrder {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(currency);
        Objects.requireNonNull(status);
        Objects.requireNonNull(updatedAt);
    }

    public static long toMinorUnits(
            BigDecimal amount,
            int fractionalDigits) {
        return amount.movePointRight(
                fractionalDigits)
            .longValueExact();
    }
}
~~~

### 41.1. Canonicalize Only According to the Domain Contract

If currencies have different scales, use an approved ISO currency/minor-unit mapping; never assume every currency has two decimal places.

### 41.2. Guard Against Overflow

`longValueExact()` detects values that overflow or contain invalid fractional digits after scaling—far better than silent truncation.

### 41.3. Do Not Ignore Fields Missing from the Canonical View

A canonical projection for an order endpoint does not prove archive/audit copies were migrated. Each asset/query needs its own oracle.

### 41.4. Full Comparison Can Be Resource-Intensive

With billions of records, design snapshot-consistent sampling, keyed hashes, partition-based reconciliation, and mismatch escalation; do not force everything into the Java heap.

---

## 42. Inventorying by Schema Versions and Mapping Rules

A migration mapping table:

| Source version | Source field | Target field | Rule | Lossless? |
|---|---|---|---|---|
| v1 | `amount` String | `amountMinor` Number | Parse + scale per currency | Conditional |
| v2 | `totalAmount` Decimal | `amountMinor` Number | Multiply exact | Conditional |
| v3 | `amountMinor` Long | `amountMinor` Number | Exact copy | Usually yes |
| v1 | missing `tenantId` | `tenantId` | Resolve from validated legacy owner mapping | Only with sufficient evidence |
| all | `updatedAt` Date | `updatedAt` ISO instant | Normalize to UTC | If precision is preserved |
| all | `deletedAt` optional | `deleted` Bool + timestamp | Preserve deletion semantics | Requires policy |

### 42.1. Clarify Source/Version Rules

If `schemaVersion` is absent, it might be v1 or bad data—do not assume. Document how to identify the cohort by fields, timestamps, or source application.

### 42.2. Unmappable Fields Must Have a Status

- `QUARANTINED`.
- `REQUIRES_OWNER_DECISION`.
- `SKIPPED_WITH_APPROVAL`.
- `REBUILT_FROM_AUTHORITY`.
- `LOSSY_MAPPING_APPROVED`.

### 42.3. Record the Mapper Version

Initial backfill running mapper v4 and a CDC consumer rollout running mapper v5 may produce different outputs. Mapper/contract versions must be pinned and recorded in checkpoints.

---

## 43. Backfill, Dual-Write, and CDC Require Inventorying Beyond Data

An online migration typically needs to copy historical data **and** catch up with ongoing changes.

~~~mermaid
flowchart TD
    SRC["Source of truth"] --> SNAP["Snapshot/backfill"]
    SRC --> CDC["CDC/transactional outbox"]
    SNAP --> TGT["Target store"]
    CDC --> MAPPER["Idempotent mapper"]
    MAPPER --> TGT
    TGT --> DIFF["Shadow read / reconciliation"]
    DIFF --> GATE["Cutover decision"]
~~~

### 43.1. Backfill Watermark

Record the snapshot position/time using a mechanism supported by the engine. Simply noting "job started at 10:00" is insufficient to determine which events must be replayed after the snapshot.

### 43.2. Ordering

If a CDC update for version 7 reaches the target before backfill writes version 5, backfill must not overwrite version 7. Use version-guarded conditional writes or an equivalent protocol.

### 43.3. Duplicate Delivery

CDC may redeliver events. Mapping/target writes require idempotency via stable event IDs/source positions and versions.

### 43.4. Deletes

Backfill from an older snapshot might re-insert a deleted record. Delete/tombstone propagation and version ordering must be verified.

### 43.5. Dual-Write

An application writing to both source and target can succeed on one side and fail on the other. This is distributed partial failure; design retry/reconciliation/outbox mechanisms rather than assuming two writes form a global transaction.

### 43.6. Shadow Reads

Reading both source and target to compare logical results is valuable, but watch out for source lag, consistency, permissions, costs, and avoid serving shadow results to users before validation.

---

## 44. Client Version and Feature Flag Contracts

A rollout state might look like:

~~~text
v1 applications: 70% traffic
v2 applications: 30% traffic
Migration worker: backfilling
CDC: tailing source writes
Source remains authoritative
Target reads: shadow only
```

### 44.1. How Many Writers Actually Exist?

If app v1 still writes to MongoDB while v2 writes directly to the target, the two sources can diverge. Count service versions, CronJobs, regional deployments, and old mobile SDKs.

### 44.2. Feature Flags Must Have Owners

Flags:

- `read_source`.
- `shadow_read_target`.
- `dual_write`.
- `read_target`.
- `write_target`.
- `fallback_read_source`.

Need clear semantics, per-tenant/cohort states, rollback capability, and auditing.

### 44.3. Rollback Is Not a Simple Flag Flip

Once the target becomes the primary write authority, the source may have lagged behind. Reverting to the source without reverse synchronization will lose new data.

### 44.4. Point of No Return

Document `pointOfNoReturn`: when the source is decommissioned, the old schema is removed, the target writes non-backward-compatible data, or replay history is no longer sufficient. Approval is required before crossing this threshold.

---

## 45. Validation: Three Layers

### 45.1. Structural Validation

- Count by entity/cohort.
- ID coverage/uniqueness.
- Required fields/types.
- Index definitions.
- Schema version distribution.
- Retention/TTL/deleted markers.
- Shard/key distribution.

### 45.2. Behavioral/Contract Validation

- Identical expected API results.
- Filter/sort/pagination.
- Not found vs. conflict vs. timeout.
- CAS/conditional writes.
- Read-your-writes/freshness.
- Security/tenant isolation.
- Idempotency after retries.
- Transaction invariants.
- CDC/event payload semantics.

### 45.3. Operational Validation

- p95/p99 latency/goodput.
- Throttling/driver attempts.
- Capacity/partition skew.
- Disk/compaction/GSI maintenance.
- Backup/PITR/restore.
- Runbooks/restart/failover.
- Monitoring/alerts.
- Cost controls.

### 45.4. Count Equality Is Only One Test

Two datasets with equal counts can still break business logic if IDs differ, amounts are rounded, or delete flags are inverted.

### 45.5. Acceptance Must Have an Error Budget and Owner

Example:

~~~text
Order amounts mismatch: 0 unreviewed
Cross-tenant result: 0
Stale version accepted: 0
Missing business-critical ID: 0
Shadow-read mismatch allowed: only approved eventual-lag window
p99 regression: <= agreed percentage under representative load
```

Thresholds must be approved by owners, not hardcoded arbitrarily in scripts.

---

## 46. Reconciling Counts Under Concurrent Writes

If both source and target are actively receiving writes, comparing counts at "now" can differ due to replication/backfill lag rather than data loss.

### 46.1. Use a Consistent Watermark

Pick a contracted snapshot position and source-change checkpoint. Compare source and target at the **same logical cut**, or reconcile after catch-up.

### 46.2. Partition-Aware Reconciliation

Reconcile by tenant/date/range to pinpoint mismatched regions instead of relying on a single cluster-wide count.

### 46.3. Classify Mismatches

- Target behind: has not caught up yet.
- Mapping bug: wrong type/field.
- Duplicate ID.
- Delete not propagated.
- Source record changed during sampling.
- Inconsistent read preference.
- Failed upsert/condition.
- Wrong key/tenant mapping.
- Event gap beyond retention.

### 46.4. Do Not Fix Mismatches by Blind Overwrite

If the target has a newer version and the source snapshot is older, overwriting can destroy valid data. Version/tombstone logic and forensic tracing are required.

---

## 47. Query Conversion Checklist by Category

### 47.1. Point Reads

- Key mapping, uniqueness.
- Tenant authorization.
- Missing/not-found.
- Read consistency.
- Payload type/size.
- Response cache/ETag.

### 47.2. List/Range

- Filter/index.
- Sort/tie-breaker.
- Pagination token.
- Timezone/collation.
- Maximum result size.
- Query cost and throttling.

### 47.3. Search/Aggregation

- Full-text/analyzer.
- Facets/group-by.
- Exact/approx counts.
- Cross-entity joins.
- Materialized projections.
- Lag/rebuild RTO.

### 47.4. Writes

- Create/upsert semantics.
- Conditional/version checks.
- TTL/soft-delete.
- Partial mutation.
- Multi-record atomicity.
- Idempotency/unknown outcome.

### 47.5. System Integrations

- CDC resume.
- Outbox.
- Batch export.
- Backup/restore.
- Admin tools.
- Monitoring and audit.

Any category lacking a migration mapping/validation owner must be marked **uncovered**, never assumed "unimportant".

---

## 48. A Complete Inventory Profile for an API

Example: `PATCH /orders/{id}/shipping-address`.

### 48.1. Business Invariants

- Only the order owner or authorized staff may modify it.
- Modifiable only before `SHIPPED`.
- `order.version` increments by exactly one after a successful mutation.
- Must not lose `paymentInfo` or `items` during partial updates.
- `OrderAddressChanged` event is emitted idempotently.
- A timed-out request must not emit duplicate events causing external side effects.

### 48.2. Source Behavior

~~~text
Lookup by tenantId + orderId
Check status != SHIPPED
Atomic conditional update version
Write outbox in transaction if supported
Return new version and updated shipping address
```

### 48.3. Target Requirements

- Tenant-scoped key lookup.
- Atomic condition on status/version.
- Partial update preserving other attributes.
- Outbox/stream reliability.
- RYW or authoritative subsequent read.
- Identical response fields/error mappings.
- Concurrency race handling.

### 48.4. Mandatory Tests

- Update with matching version succeeds.
- Update with stale version returns conflict.
- Shipped order is rejected.
- Another tenant cannot read/modify.
- Concurrent updates allow only one operation matching the precondition.
- Timeout after commit + retry does not duplicate side effects.
- CDC event redelivery does not produce duplicate side effects.
- Target failover does not regress state in violation of the contract.
- Rolled-back app version can still read the new schema within the declared window.

---

## 49. Risk Register: Which Gaps to Prioritize?

| Risk | Signal | Impact | Priority |
|---|---|---|---|
| Unknown direct writer | Service account with no owner | Lost mutations | Critical |
| Missing tenant key | Legacy records lack tenant identifier | Cross-tenant exposure | Critical |
| Broken CAS | Target uses unconditional PUT | Lost update/oversell | Critical |
| Incompatible read consistency | GSI lag vs. RYW contract | Stale state | High |
| Snapshot/CDC gap | Backfill and stream lack aligned cut | Missing/duplicate data | Critical |
| Index query not supported | Aggregation lacks target design | Feature outage | High |
| Wrong null mapping | Missing = 0 | Incorrect business calculation | High |
| Duplicate IDs | Merged namespaces | Record overwrites | Critical |
| Cold search index | Rebuild takes too long | RTO violation | High |
| Incompatible pagination token | Long-lived clients hold tokens | API errors | Medium/High |
| Unknown stale client | Old app still uses source | Divergence | High |
| Missing rollback path | Target becomes authority | Prolonged outage | High |
| Backup not portable | KMS/schema incompatible | Cannot restore | Critical |
| Privacy deletion lost | Tombstone not migrated | Deleted PII exposed | Critical |
| HOT partition | One merchant write-heavy | Throttle/p99 regression | High |
| Unsupported large item | One document exceeds item cap | Data loss/quarantine | High |

### 49.1. Prioritization Is Not Based on Probability Alone

Low-probability risks that cause data loss, tenant leaks, or double charges may require **blocking cutover**.

### 49.2. Every Risk Needs an Owner and Exit Criterion

Do not accept "we'll handle it later" for critical impacts without a mitigation, test, and approver.

### 49.3. Use `UNKNOWN` as a Formal Status

Lack of evidence is not `PASS`; this is crucial when the migration exceeds current observability.

---

## 50. Inventory Exit Gates

Requirements may include:

1. Business-critical assets have owners and a defined source of truth.
2. Current readers/writers are inventoried via code + telemetry + owner review.
3. Batch/quarterly/admin accesses are confirmed or marked as blockers.
4. Schema versions/field types are profiled across cohorts.
5. IDs, time/money types, null/missing, and TTL semantics have explicit mappings.
6. Query shapes have target access paths or open design gaps.
7. Index/projection dependencies are documented.
8. Concurrency, CAS, transactions, idempotency, and failure semantics are tested/designed.
9. Read consistency/freshness contracts are approved.
10. Security/tenant/data residency policies are preserved.
11. CDC/events/consumer checkpoints and replay horizons are verified.
12. Dataset size/growth/throughput and backfill duration have estimates.
13. Rollout/coexistence/backward compatibility/rollback are documented.
14. Acceptance tests and observation metrics have owners.
15. Critical unknowns are not ignored; each has an investigation plan or formal risk acceptance.

### 50.1. Exit Gate Is Not Final Code QA

It means **we understand the current state well enough to design and evaluate the migration plan**, not that the target implementation has passed every test.

### 50.2. Do Not Manually Inventory 100% of Data

Automate sampling/profiling; focus on high-risk invariants and the long tail. Never skip critical groups lacking evidence.

---

## 51. Practical Runbook: From Scope to Approved Inventory

### Phase A — Scope and Ownership

1. Document source/target, migration type, and in-scope business workflows.
2. List failure domains, data residency, and tenant scope.
3. Assign business and engineering owners to each asset.
4. Identify source authority and derived systems.
5. List dependencies: auth/KMS/backup/CDC/search/payment.

### Phase B — Data Profiling

6. Capture logical/physical size, count, and growth.
7. Profile field types/presence, `schemaVersion`, and outliers.
8. Profile IDs, uniqueness, and tenant isolation.
9. Check TTL/soft-delete/archival/legal hold.
10. Inspect malformed/legacy records and remediation owners.

### Phase C — Query/Mutation Discovery

11. Inspect API code, repositories, and query builders.
12. Review APM/driver/database query shape metrics.
13. Find batch, admin, ETL, and external clients.
14. Record filters/sorts/projections/pagination/aggregations.
15. Measure QPS, p99, result sizes, and scan/index usage.
16. Document write CAS/transaction/idempotency/error semantics.

### Phase D — Compatibility Mapping

17. Map source queries to target access paths.
18. Document schema conversions and data loss risks.
19. Verify downstream event/CDC contracts.
20. Verify app version coexistence.
21. Check target limitations, capacity, and expected cost.
22. Record blockers/tests/owners for each gap.

### Phase E — Review and Baseline Freeze

23. Review with domain owners/SRE/security/data teams.
24. Define contract tests and acceptance metrics.
25. Snapshot inventory artifact version + timestamp.
26. Finalize rules for refreshing the inventory before cutover.
27. Approve proceeding to pilot if critical unknowns are resolved.

---

## 52. Matrix of 36 Pre-Cutover Test Scenarios

| ID | Scenario | What Must Be Proven |
|---|---|---|
| M01 | Legacy record missing `schemaVersion` | Mapping identifies and handles it in a controlled manner |
| M02 | `totalAmount` String/Decimal/Null | No precision loss / no silent semantic shift |
| M03 | Duplicate `_id` across tenants | No overwrite / cross-tenant leak |
| M04 | Missing `tenantId` in legacy data | No data leak; quarantined/resolved |
| M05 | Null vs. absent attribute | API/filter preserves meaning |
| M06 | Empty array vs. absent children | Response/invariant correct |
| M07 | Timestamp timezone/DST | Sort/range accurate |
| M08 | Source ObjectId → target key | Uniqueness/canonical mapping |
| M09 | Max document/item size | Oversized handled, no silent drop |
| M10 | Hot tenant 20× peak | Partition distribution and throttling |
| M11 | Compound-index sort query | Target access path + stable order |
| M12 | Pagination token across cutover | Clear contract: translate/expire/route |
| M13 | Full-text search query | Analyzer/relevance/filters reviewed |
| M14 | Rare monthly aggregation | Query not dropped due to missing telemetry |
| M15 | Conditional update stale version | Conflict, no lost update |
| M16 | Two concurrent reservations | No oversell |
| M17 | Partial update nested object | Out-of-scope fields not lost |
| M18 | Multi-record transaction failure | Business invariant/saga valid |
| M19 | Client timeout after commit | Idempotent retry/unknown outcome |
| M20 | CDC redelivery duplicate | Target state does not multiply side effects |
| M21 | Backfill old version after new CDC | Version guard prevents overwrite |
| M22 | Delete arrives before old insert | Tombstone/version protects delete |
| M23 | CDC source log retention exceeded | Rebootstrap instead of skipping |
| M24 | Dual-write partial failure | Reconciliation and alerts |
| M25 | Shadow read under eventual lag | Mismatches classified by lag |
| M26 | Tenant filter accidentally omitted | Security test blocks cross-tenant access |
| M27 | Permissions/roles migrated | Least privilege still enforced |
| M28 | GDPR delete during backfill | Not resurrected on target |
| M29 | Old app version reads new schema | Compatibility within rollback window |
| M30 | New app version writes new-only field | Point-of-no-return defined |
| M31 | Source continues writes after cutover | No divergent authority created |
| M32 | Target hot partition during burst | SLO and cost guards |
| M33 | Target backup missing KMS key | Restore drill detects issue |
| M34 | Failover/region loss during dual-write | Recovery consistency meets contract |
| M35 | Unknown direct batch/admin writer | Inventory gate blocks cutover |
| M36 | Counts equal but IDs differ | Reconciliation detects mismatch |

Only induce failure modes in approved staging/isolated environments or under production-safe rollout programs; never intentionally corrupt data or disrupt production clusters to test an inventory.

---

## 53. Exercise 1 — Inventorying Data for an E-Commerce Application

A system consists of:

~~~text
MongoDB:
  orders, customers, products
Redis:
  cart_cache, session_state, idempotency
Kafka:
  order_events, payment_events
Elasticsearch:
  orders_search
Object storage:
  invoices
```

Tasks:

1. Identify the source of truth for each business fact.
2. Classify authoritative/derived/ephemeral and unknown.
3. List read/write owners.
4. Inventory size/growth/retention.
5. Flag PII/security/tenant constraints.
6. List indexes, schema versions, and CDC/backup dependencies.
7. Pick 5 critical unknowns that must be resolved before migration.

---

## 54. Exercise 2 — Creating a Query Catalog from Source Code and Telemetry

An API has endpoints:

~~~text
GET  /orders/{id}
GET  /customers/{id}/orders?from=&to=&page=
PATCH /orders/{id}/status
POST /orders/{id}/refund
GET  /reports/monthly
```

Requirements:

1. List query/mutation shapes.
2. Document inputs/filters/sorts/projections/pagination/expected errors.
3. Specify required consistency, transactions, and idempotency.
4. Measure QPS/p99/result size per operation.
5. List source indexes and required target access paths.
6. Distinguish daily queries from the infrequent monthly report.
7. Design owner review/evidence fields.
8. Identify at least one query without a direct mapping.

---

## 55. Exercise 3 — Mapping Schema Drift

Sample data:

~~~json
{"_id":"1","amount":"100.20","currency":"USD","schemaVersion":1}
{"_id":"2","totalAmount":100.2,"currency":"USD","schemaVersion":2}
{"_id":"3","amountMinor":10020,"currency":"USD","schemaVersion":3}
{"_id":"4","totalAmount":null,"currency":"USD"}
```

1. Create a mapping to `amountMinor`.
2. Which records can be mapped losslessly under approved rules?
3. Which records must be quarantined?
4. Why not use binary floating-point for monetary calculations?
5. Write tests for missing/null/string/overflow.
6. How should absent `schemaVersion` be handled?
7. Record the audit trail for data remediation.

---

## 56. Exercise 4 — Translating a MongoDB List Query to DynamoDB

Source:

~~~javascript
db.orders.find(
  { tenantId: "t", customerId: "c" }
).sort({ createdAt: -1, _id: -1 }).limit(50);
~~~

1. Propose a partition/sort key or GSI.
2. Handle multiple orders with the same `createdAt`.
3. Does the target query satisfy read-your-writes?
4. How are old pagination tokens converted?
5. Can a very large customer cause a hot partition?
6. What is the consumed capacity when adding a `status` filter?
7. Write contract tests for sort, tenant isolation, and lag.
8. State when a separate materialized view is needed.

---

## 57. Exercise 5 — Concurrent Writes and Migration

An order is continuously updated:

~~~text
Backfill reads version 7
CDC reads update version 9
CDC writes v9 to target
Backfill later writes v7 to target
```

Tasks:

1. Explain how a lost update occurs with unconditional upserts.
2. Design a version-guarded write.
3. Handle duplicate CDC delivery.
4. Handle a delete event v10 followed by backfill insert v7.
5. When is tombstone retention critical?
6. If the source lacks a version field, what ordering source must be identified?
7. Define a reconciliation oracle against the latest source version.

---

## 58. Exercise 6 — Detecting Unknown Writers

Telemetry detects account `legacy-reporting` writing to the source collection 10 times a month, yet no source repository writes that way.

1. Why can't this be ignored just because the write rate is low?
2. How do you safely use database access logs/audits?
3. How do you find the owner and schedule?
4. If the job runs only at month-end, should cutover be delayed?
5. How do you protect the target from a write gap?
6. What is the policy if no owner can be found?
7. Create a checklist confirming the writer has been retired or migrated.

---

## 59. Exercise 7 — Comparing Two Java Adapters

You have `OrderRepository` with a MongoDB adapter and a target NoSQL adapter.

Design tests for:

1. `findByTenantAndId` not-found semantics.
2. Tenant isolation.
3. Conditional version updates.
4. Monetary precision.
5. Null/missing handling.
6. Stable pagination sorting.
7. Timeout/retry/idempotency.
8. Multi-record invariants.
9. Consistency after write.
10. Failure when target is throttled.
11. Backup/recovery consistency.
12. Result metrics for go/no-go decisions.

---

## 60. Exercise 8 — Migration Readiness Review

A system has 300 million records, 12 Java services, 5 batch jobs, and 18 CDC consumers. Inventoried so far:

~~~text
Collections inventoried:         100%
Query shapes observed:            82%
Schema versions sampled:          v2, v3 only
Direct writers identified:        10/12
Target conditional writes:        untested
CDC deletion handling:           not implemented
Shadow-read mismatch:             0.1%
Rollback plan:                    not documented
```

1. Is it ready to go live? Why or why not?
2. List the critical blockers.
3. Prioritize the order of investigating gaps.
4. When might a 0.1% mismatch be acceptable?
5. What missing contract tests must be added?
6. Write an owner-assigned go/no-go decision.
7. Plan how to refresh the inventory after fixes.
8. Identify the point-of-no-return and rollback window.

---

## 61. Common Misconceptions

| Misconception | Reality |
|---|---|
| "Copying matching counts means we're done." | ID/content/contract/correctness verification is required |
| "Document NoSQL has no schema." | Schema lives in data, code, and validation |
| "A 100-record sample is representative." | Cohorts/long-tail/types/outliers are needed |
| "Only the main API writes data." | Batch/admin/CDC/legacy clients can write directly |
| "Infrequent queries can be skipped." | They may be critical monthly/compliance flows |
| "Old indexes carry over by name to the target." | Queries/access patterns dictate indexes |
| "DynamoDB GSI works like MongoDB secondary index." | Consistency/key model/cost differ |
| "Cassandra supports arbitrary WHERE/ORDER BY." | Partition/clustering/access patterns dictate queries |
| "Missing and null mean the same thing." | They can carry distinct business meanings |
| "Double is good enough for money." | Exact precision/scale is required |
| "UUID/ObjectId/String convert losslessly everywhere." | Representation/uniqueness contracts are needed |
| "TTL deletes at the exact expiration instant." | Physical cleanup is typically asynchronous |
| "Soft delete is just an ordinary field." | Query/privacy/recovery semantics matter |
| "One collection equals one authoritative entity." | There may be multiple denormalized projections |
| "Replicas mean backups aren't needed during migration." | Logical corruption/cutover still requires recovery |
| "Non-zero shadow-read diffs always mean a bug." | Could be lag/consistency; must be classified |
| "Backfill and CDC can upsert in any order." | Older backfill can overwrite newer versions |
| "Dual write is an atomic transaction." | Two stores suffer partial failures |
| "Event streams are infinite backups." | Retention/ordering/gaps are bounded |
| "Source writes stopped because the new flag is on." | Old writers/jobs may still exist |
| "Read-your-writes holds on every secondary index." | Must check engine/consistency semantics |
| "Passing one failover query proves all partitions." | Key/replica/zone coverage is needed |
| "Pagination tokens are reusable across DB drivers." | They are usually opaque and incompatible |
| "A timeout means the write failed." | The write outcome may be unknown |
| "More retries are always safer." | Retry storms and duplicate side effects |
| "A CAS is just GET followed by SET." | Not atomic under concurrent writes |
| "If the new schema is readable, the old app can read it too." | Rolling rollback compatibility differs |
| "Rollback is just flipping a feature flag." | New target writes may not have synced back to source |
| "A search index is rebuildable so it needs no RTO." | Rebuilding can take a very long time |
| "Not seeing a query in APM means it doesn't exist." | Sampling/schedules/low frequency hide queries |
| "Dropping PII fields on target suffices for privacy." | CDC, backups, indexes, and logs are also involved |
| "A short benchmark is representative." | Hot keys, steady state, and maintenance show up later |
| "Managed NoSQL needs no capacity model." | Quotas/partitions/GSIs/costs still matter |
| "An unknown owner doesn't affect cutover." | It is a migration blocker to resolve |
| "Adding defaults for missing fields is always safe." | It can alter data meaning |
| "Java tests mean cluster semantics are verified." | Proper integration/failover/chaos tests are needed |

---

## 62. Pre-Migration Inventory Checklist

- [ ] Document source/target and migration rationale.
- [ ] Define scope and out-of-scope components with dependencies.
- [ ] Have data flow diagrams and business workflows.
- [ ] Identify the authoritative source for each business fact.
- [ ] Classify derived/cache/event/audit/recovery dependencies.
- [ ] Assign owners to every dataset, query, and consumer.
- [ ] Inventory all required tables/collections/indexes/keyspaces/topics/buckets.
- [ ] Document regions/DCs/tenants/failure domains and data sensitivity.
- [ ] Profile counts, logical/physical bytes, growth, and size distribution.
- [ ] Profile schema versions and missing/null/type distributions.
- [ ] Handle money/time/ID/Unicode/binary fields with explicit contracts.
- [ ] Have a plan for malformed/legacy/oversized records.
- [ ] Verify unique keys and duplicate/collision risks.
- [ ] Measure hot keys/partition skew and expected peak throughput.
- [ ] List all readers and writers including batch/admin/legacy clients.
- [ ] Query catalog includes filters/sorts/projections/pagination and result contracts.
- [ ] Aggregation/search/geospatial/reporting queries evaluated separately.
- [ ] Document index definitions/usage, target replacements, and build plans.
- [ ] Read freshness/read-your-writes/consistency requirements approved.
- [ ] Mutations have CAS/version/transaction/idempotency policies.
- [ ] Not-found/conflict/throttle/timeout and retry contracts documented.
- [ ] TTL/soft-delete/tombstone/legal hold have lifecycle mappings.
- [ ] Event/CDC stream schemas, ordering, checkpoints, and retention documented.
- [ ] Tenant security/ACL/PII/deletion policies have tests.
- [ ] Source→target query/mutation matrix covers all critical operations.
- [ ] Target item size/partition/index/transaction limits verified.
- [ ] Target throughput/cost/headroom model established.
- [ ] Telemetry and monitoring cover peak/seasonal jobs.
- [ ] App version compatibility/feature flags verified.
- [ ] Backfill snapshot position and CDC catch-up ordering designed.
- [ ] Shadow reads have comparison oracle/allowed lag.
- [ ] Dual-write partial failure has reconciliation.
- [ ] Acceptance metrics have owners and clear thresholds.
- [ ] Backups/PITR and rollback window verified.
- [ ] Point of no return described and approved.
- [ ] Critical unknowns and risks are not falsely marked PASS.
- [ ] Inventory is versioned with timestamps/evidence and reviewing owners.
- [ ] Hold a go/no-go gate when evidence is insufficient.
- [ ] Never copy raw production PII into catalogs or test logs.
- [ ] Never silently weaken access controls/consistency/durability just to ease migration.

---

## 63. Summary

**Pre-migration NoSQL inventorying is the practice of discovering everything the application relies on, not just tallying collections and records.** A new system can hold the exact same document count and still fail due to different index/query shapes, conflated null/missing semantics, lost write atomicity, late-arriving backfill overwriting newer data, or legacy consumers continuing to write to the old source.

Key takeaways:

1. **Start with business workflows and data authority**, then finalize the list of collections/tables/indexes.
2. **Actual schemas must be measured**, including legacy versions, data types, missing/null fields, sizes, and malformed data.
3. **Every query and mutation needs an explicit contract** covering filters, sorts, pagination, SLOs, consistency, transactions, and errors.
4. **Do not overlook clients bypassing the primary API**, such as batch jobs, admin tools, CDC, and integrations.
5. **Choose target access paths from the query catalog**, rather than copying source index names or query syntax verbatim.
6. **Protect write invariants** with CAS, conditional updates, idempotency, and reconciliation; dual-write is not atomic on its own.
7. **Backfill and CDC must coordinate via snapshot positions/version ordering**, including deletes and duplicate deliveries.
8. **Distinguish source-of-truth data from derived projections**; rebuildable stores require sufficient source data, history, and time.
9. **Preserve or intentionally evolve application contracts**, especially tenant isolation, privacy deletions, and read freshness.
10. **Go/no-go decisions must rely on evidence and owner-approved exit gates**, not a standalone `COPY SUCCESS` or `COUNT MATCHED`.

**Key takeaway to remember: "Before moving a single document, know who created it, who reads it, who modifies it, which schemas and indexes make it work, what must always remain true after every operation, and who has the authority to confirm that behavior still holds on the new system."**
