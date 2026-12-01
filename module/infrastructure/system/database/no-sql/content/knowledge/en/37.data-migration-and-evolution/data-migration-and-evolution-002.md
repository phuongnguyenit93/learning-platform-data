# Migrating Relational Models to Key–Value, Document, Wide-Column, or Graph

A booking application built with Java and a relational database has tables **customers**, **properties**, **bookings**, **booking_items**, **payments**, and **property_tags**. Foreign keys and JOIN queries let the development team navigate from customer to booking, and then to property and payment. As load grows, the application wants to move certain workloads to NoSQL to serve low-latency lookups, display booking timelines, handle high write volume, or query relationship networks.

The question is not: "How do we turn six SQL tables into six NoSQL collections?". The right questions are:

- Along which paths do users actually read and write data?
- Which queries must return within 20 ms and which can be processed asynchronously?
- Which invariants were previously protected by FOREIGN KEY, UNIQUE, CHECK, and transactions?
- Which copies of business data must be updated synchronously, and which copies may lag?
- If a booking changes or is deleted, how many read models and indexes must be updated?
- Can we migrate access paths incrementally while preserving data integrity and rollback capability?

This lesson belongs to **Database NoSQL → Migration and Evolution**, explaining how to translate relational models into four common model families:

1. **Key–value:** optimizes lookups by deterministic keys; other queries require derived indexes/tables or auxiliary structures.
2. **Document:** groups data read and updated together into documents, with deliberate choices between embedding and referencing.
3. **Wide-column:** designs partition keys, clustering columns, and query-driven tables; pays close attention to load distribution and range queries.
4. **Graph:** models entities along with relationships/edges when traversal is the primary query, while controlling depth and fan-out.

This lesson also establishes workflows for **backfill, CDC, parallel comparison, cutover, rollback**, Java 21 examples, tradeoff tables, scenarios where SQL should be retained, and a testing plan.

> **Principle:** Migrating to NoSQL means **redesigning the data model around access patterns and consistency contracts**, not merely translating SQL syntax into driver API calls. Every removed constraint and JOIN must have a clear replacement plan: **key-based lookup, precomputation, materialized views, transactions/conditional writes, reconciliation, or accepting eventual consistency within published bounds**.

> **Scope:** NoSQL is not a single uniform engine. Redis is commonly used for key–value and caching; DynamoDB combines key–value/document with partition/sort keys and secondary indexes; MongoDB represents document stores; Cassandra and HBase are wide-column examples with different semantics; Neo4j is a graph example. Always verify transaction, index, partition, TTL, size limit, and consistency capabilities of the exact version/provider before implementation.

## 1. Starting from the Existing Relational Model

An illustrative schema:

~~~~sql
CREATE TABLE customers (
    customer_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    email VARCHAR(256) NOT NULL,
    display_name VARCHAR(160) NOT NULL,
    UNIQUE (tenant_id, email)
);

CREATE TABLE properties (
    property_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    host_customer_id VARCHAR(64) NOT NULL,
    title VARCHAR(256) NOT NULL,
    city VARCHAR(128) NOT NULL,
    FOREIGN KEY (host_customer_id)
        REFERENCES customers(customer_id)
);

CREATE TABLE bookings (
    booking_id VARCHAR(64) PRIMARY KEY,
    tenant_id VARCHAR(64) NOT NULL,
    customer_id VARCHAR(64) NOT NULL,
    property_id VARCHAR(64) NOT NULL,
    status VARCHAR(32) NOT NULL,
    total_minor BIGINT NOT NULL,
    created_at TIMESTAMP NOT NULL,
    version BIGINT NOT NULL,
    FOREIGN KEY (customer_id)
        REFERENCES customers(customer_id),
    FOREIGN KEY (property_id)
        REFERENCES properties(property_id)
);

CREATE TABLE booking_items (
    booking_id VARCHAR(64) NOT NULL,
    item_no INTEGER NOT NULL,
    description VARCHAR(256) NOT NULL,
    amount_minor BIGINT NOT NULL,
    PRIMARY KEY (booking_id, item_no),
    FOREIGN KEY (booking_id)
        REFERENCES bookings(booking_id)
);

CREATE TABLE payments (
    payment_id VARCHAR(64) PRIMARY KEY,
    booking_id VARCHAR(64) NOT NULL,
    amount_minor BIGINT NOT NULL,
    state VARCHAR(32) NOT NULL,
    provider_operation_id VARCHAR(128),
    FOREIGN KEY (booking_id)
        REFERENCES bookings(booking_id)
);
~~~~

This is only an illustrative schema and does not include all constraints for tenancy, unique booking slots, financials, and timestamp formats. In practice, foreign keys are only safe within the schema/engine boundary, and the application must still enforce identity/tenant authorization.

### 1.1. A Common Query

~~~~sql
SELECT b.booking_id,
       b.status,
       b.total_minor,
       c.display_name,
       p.title,
       p.city
FROM bookings b
JOIN customers c ON c.customer_id = b.customer_id
JOIN properties p ON p.property_id = b.property_id
WHERE b.tenant_id = ?
  AND b.customer_id = ?
ORDER BY b.created_at DESC, b.booking_id DESC
LIMIT 30;
~~~~

If the application always needs a booking list screen for a customer, a **read model** containing the displayed fields can be placed in a per-customer document/table. However, if `customer displayName` and `property title` are duplicated, update rules are needed when a customer renames themselves or a property changes its title.

### 1.2. Invariants Provided by SQL

- Primary key: no two rows share the same `booking_id`.
- Unique constraint: no duplicate email within a tenant per policy.
- Foreign key: booking references valid customer/property records.
- Transaction: groups of updates commit/roll back together per engine/isolation level.
- Check constraint: valid domain values if declared.
- Query optimizer: JOINs and multiple access paths based on indexes.
- Consistency: read/write behavior and isolation according to SQL configuration.

When migrating to NoSQL, **never assume these guarantees exist at the same scope**.

## 2. Inventory Access Paths Instead of Doing One-to-One Table Conversion

Build a table from telemetry and actual requirements:

| Access Path | Example | Dominant Access | Goal |
| --- | --- | --- | --- |
| Booking by ID | GET /bookings/B-91 | Point read | Low p99 |
| Customer bookings | GET /customers/C-2/bookings | By tenant/customer, sorted recent | Cursor pagination |
| Bookings by property/day | Today's room schedule | Partition/range | High read volume |
| Create booking | POST /bookings | Conditional write and inventory invariant | No double-booking |
| Update status | Confirm/cancel | Versioned mutation | No lost updates |
| Payment state | Reconcile webhook | Operation ID/idempotency | No double charges |
| Search properties | City/amenities/text | Text + filters | Eventual freshness allowed |
| Related recommendations | Customer–property–tag graph | Traversal | Bounded fan-out |
| Financial reports | Multi-table summaries | Aggregation/analytical | Can be batch |
| Data deletion | Customer privacy erasure | Multi-source and all replicas | No resurrection |

### 2.1. Each Query Has Additional Operational Metrics

Record:
- Frequency: normal/peak RPS.
- Read/write mix.
- p50/p95/p99 and deadlines.
- Number of items returned.
- Partition/tenant skew.
- Record/document size.
- Mandatory sort/filter/indexes.
- Acceptable freshness: immediate, seconds, or eventual.
- Auth/tenant scope.
- Required transactions and idempotency.
- Retention/TTL/deletion.
- Per-request cost and total capacity.

Choosing a partition key without knowing distributions is a major risk.

### 2.2. Classifying Access Patterns

Four typical questions:
- **Know the exact key?** Key–value is often suitable.
- **Frequently read a cluster of attributes together?** Document may fit.
- **Need many rows per partition + ordering/range?** Wide-column may fit.
- **Need multi-hop relationship exploration and traversal?** Graph may fit.

You do not have to force the entire application into one model. A system can keep SQL as the authoritative source and build NoSQL read models for specific read paths.

## 3. Distinguish Relational Migration from Caches or Projections

Three distinct decisions:

1. **Replace source of truth:** the application writes directly to NoSQL and relies on it to protect invariants.
2. **Add read projection:** SQL remains authoritative; NoSQL receives snapshots/CDC to accelerate reads.
3. **Add cache:** NoSQL/key–value holds derived data that can expire and be regenerated.

### 3.1. Read Models Are Often the Safe Transition Step

Example:
- Booking creation/inventory/payment remain in SQL.
- MongoDB stores booking summaries for the detail screen.
- Cassandra stores `booking_by_customer_day`.
- Search index serves text search.
- Redis caches booking details for a few minutes.
- Graph store uses recommendation snapshots.

You can roll out piece by piece, measure consistency lag, and roll back reads to SQL if a NoSQL projection fails. This is the **Strangler pattern** applied at the access-path level, not a SQL→NoSQL big bang.

### 3.2. Source Migration Carries Higher Risk

When moving writes to NoSQL, you must also move enforcement of:
- Unique booking/slot.
- Atomic inventory decrement.
- Payment idempotency.
- Foreign-reference validity.
- Write ownership and recovery.
- Auditing.
- Tenant authorization.

This is a transactional contract change, not merely swapping a repository implementation.

## 4. Overview Table of the Four Models

| Characteristic | Key–Value | Document | Wide-Column | Graph |
| --- | --- | --- | --- | --- |
| Best access | By key | By document/index | By partition + clustering/range | By node/edge/traversal |
| Data grouping | One value per key | Document with embedded fields | Row/partition and clustering order | Nodes, properties, relationships |
| Traditional JOIN | Usually none | Limited and engine-dependent; do not assume SQL-like | Usually query-driven table design | Traversal replaces JOINs |
| Denormalization | Usually explicit | Embedded/snapshot | Usually multiple query-specific tables | Explicit relationships; duplication still occurs |
| Fan-out risk | Multi-key reads | Reference lookups/large arrays | Cross-partition queries | High-degree traversal |
| Atomic boundary | Depends on engine/key/transaction | Usually strong per document; multi-document depends on engine | Partition/statement/conditional semantics depend on engine | Transaction semantics per DB |
| Secondary indexes | May be minimal/none | Usually available | Unlike SQL, engine-dependent | Indexes to locate start nodes |
| Data migration risk | Key naming, index maintenance | Huge documents, embed decisions | Hot partitions, fan-out, tombstones | Supernodes, relationship direction |
| Typical fit | Sessions/cache/point lookups | Aggregate objects/APIs | Time-ordered events/history per key | Recommendations/relationship exploration |

### 4.1. NoSQL Families Are Not Strictly Isolated Boxes

DynamoDB combines document-shaped items with key-value access. Redis has hashes, sets, sorted sets, and streams. MongoDB has aggregations; HBase and Cassandra are both called wide-column yet differ in data layout, timestamps, and consistency. Choose based on **specific engine and query capabilities**, not marketing labels.

## 5. Migrating to Key–Value: From Primary Keys to Access Keys

A simple key–value model:

~~~~text
booking:{tenantId}:{bookingId}
    -> serialized booking summary

customer:{tenantId}:{customerId}
    -> serialized customer profile

property:{tenantId}:{propertyId}
    -> serialized property summary
~~~~

Example value:

~~~~json
{
  "bookingId":"B-91",
  "tenantId":"T-7",
  "customerId":"C-2",
  "propertyId":"P-15",
  "status":"CONFIRMED",
  "totalMinor":1850000,
  "version":14,
  "updatedAt":"2026-11-14T09:30:00Z"
}
~~~~

Strength: reading by key is crystal clear. However, "fetch the 30 latest bookings of C-2" is no longer solved automatically by a single GET.

### 5.1. Creating a Derived Index by Customer

Options include:
- A key holding a bounded list of booking IDs.
- A Redis sorted set with `createdAt` as score and `bookingId` as member.
- A separate table/collection mapping customer→bookings.
- A search service if queries are complex.

Model:

~~~~text
booking:T-7:B-91 -> booking payload
customerBookings:T-7:C-2 -> ordered [B-91, B-90, ...]
~~~~

The two keys are logically coupled. Creating a new booking must update both the record and the index, introducing **atomicity and cross-copy consistency** concerns.

### 5.2. Distinguishing Values from Materialized Indexes

If the read model is not the source authority:
- The index can be rebuilt from the source.
- Needs version/watermark tracking.
- Can be eventual.
- Must handle deletes/cancellations/TTL.

If the key–value store is the source authority:
- Needs engine-supported transaction/conditional semantics.
- Without multi-key atomicity, needs workflows/outbox/ledger.
- Cannot promise strong read invariants if writing two keys independently.

### 5.3. Key Design

A good key typically has:
- Namespace/module.
- Explicit tenant scope.
- Immutable identity.
- Version format.
- Separator escaping/encoding.
- No raw PII exposed in keys unless necessary.

Do not use emails, phone numbers, or secrets directly as keys when opaque IDs can be used.

### 5.4. Redis Cluster Hash Slots

In Redis Cluster, multi-key operations/scripts/transactions have restrictions when keys reside in different hash slots. Hash tags can co-locate related keys in the same slot when truly required, but placing too many keys of a large tenant into one slot creates a **hot shard**.

Do not use a single hash tag for an entire large tenant merely for multi-key atomicity while ignoring capacity.

### 5.5. Cache-Aside Differs from Source Migration

If SQL remains the source:
1. Read cache.
2. Miss → read SQL.
3. Populate cache with TTL/version.
4. On write → invalidate or update per policy.

A stale cache entry is not source corruption. Source key–value migration demands much higher durability, recoverability, and write-invariant guarantees than cache-aside.

## 6. Natural Keys, UUIDs, and Sharding

A `bookingId` may be generated as:
- Sequential ID.
- Random UUID.
- Time-ordered ID.
- Tenant + business key.

Impacts:
- Range locality.
- Index fragmentation.
- Hot partitions if monotonic keys are range-routed.
- Partition distribution if hashed.
- Queries by tenant/day.
- Debuggability and uniqueness.

### 6.1. Do Not Choose Keys Based Solely on Uniqueness

A unique key does not automatically:
- Distribute evenly.
- Support time-range queries.
- Support reads by customer.
- Avoid hot tenants.

For read models, you may need **one source identity + multiple materialized keys per access pattern**.

### 6.2. Key Encoding

If the key format is:

~~~~text
tenant|customer|booking
~~~~

you must define escaping/canonicalization so separators inside IDs do not cause ambiguity. Avoid naive string concatenation without testing Unicode, empty strings, and unusual values.

### 6.3. Hot Keys

If a booking/status is read 100,000 times/sec:
- A single key can become a bottleneck.
- Cache replicas/sharding/read fan-out may be needed.
- Write invalidation and freshness must be designed.

Hash-based key distribution does not scatter **a single hot key** if one logical key still maps to one partition/owner.

## 7. DynamoDB as a Key–Value/Document Option

Example table:

~~~~text
PK                         SK                    Attributes
TENANT#T7#BOOKING#B91       META                  status, total, version
TENANT#T7#CUSTOMER#C2      BOOKING#20261114#B91   status, propertyTitle, ...
~~~~

This illustrates single-table design, not a mandatory rule. It places items serving related access patterns side by side, but requires weighing:
- Capacity/hot partitions.
- Item size.
- Transaction scope.
- Access patterns via PK/SK.
- GSIs for alternate access paths.
- TTL and Streams.
- Strong vs. eventual reads.

### 7.1. GSIs Are Not Consistent with the Source Key

DynamoDB GSIs update asynchronously and do not support strongly consistent reads in the same way a base table can within a region. If a user creates a booking and immediately queries via a GSI, the item may not appear yet. Do not misdiagnose a GSI propagation delay as a failed source write.

### 7.2. Conditional Writes

To update a version:
- Use a condition on `expectedVersion`.
- On conflict, never overwrite blindly.
- For multi-item invariants, consider transaction APIs within documented limits.
- Use idempotency keys for timeout-after-commit.

### 7.3. Scans Do Not Replace SQL WHERE

A Query API based on PK and an optional sort key is not equivalent to an arbitrary SQL filter. A `FilterExpression` discards items *after* reading them, so the model must design keys around the query first.

## 8. Migrating to Document: Aggregate Boundaries

A document model can combine a booking and its line items:

~~~~json
{
  "_id":"T-7#B-91",
  "tenantId":"T-7",
  "bookingId":"B-91",
  "customerId":"C-2",
  "propertyId":"P-15",
  "status":"CONFIRMED",
  "totalMinor":1850000,
  "currency":"VND",
  "version":14,
  "createdAt":"2026-11-14T09:10:00Z",
  "items":[
    {"itemNo":1,"kind":"NIGHT","amountMinor":1600000},
    {"itemNo":2,"kind":"FEE","amountMinor":250000}
  ],
  "displaySnapshot":{
    "propertyTitle":"Sample Apartment",
    "city":"Da Nang"
  }
}
~~~~

Here **booking + items** form an aggregate if:
- Items are created/updated along the booking's lifecycle.
- The number of items is bounded.
- They are usually read together with the booking.
- Atomic updates within one document are needed per engine semantics.

### 8.1. When to Embed?

Embedding helps when:
- One-to-few relationship.
- Shared lifecycle.
- Commonly read together.
- Bounded cardinality.
- Rarely mutated independently.

For example, booking line items capped at 20 items.

### 8.2. When to Reference?

Keep `customerId` and `propertyId` as references if:
- Customers/properties are shared across millions of bookings.
- Entities have independent lifecycles.
- Data is large or changes frequently.
- You want to avoid update fan-out when a customer changes their name.
- You need a single authoritative source for properties.

Do not embed the full customer profile with PII into every booking.

### 8.3. Snapshot Fields Have Distinct Semantics

Is `displaySnapshot.propertyTitle` the **name at booking time** or the current derived name? The two choices differ:
- Historical snapshot: immutable, must be preserved even if the property is renamed.
- Current projection: must be updated when the property is renamed.

Name them clearly so "duplicate data" is not accidentally mutated.

### 8.4. Never Embed Unbounded Arrays

For example, a customer with millions of bookings. Embedding all of them into one customer document causes:
- Document growth and size limits.
- Write contention.
- Large read amplification.
- Difficult pagination.
- Hot documents.
- Inefficient individual item deletion.

Use a separate `bookings` collection indexed by `tenantId/customerId/createdAt`, or a paged/bucketed read projection.

## 9. Document Collections Are Designed Around Aggregates, Not Individual Tables

One mapping approach:

| SQL entities | Possible document model | Reason |
| --- | --- | --- |
| bookings + booking_items | bookings document + embedded items | Shared lifecycle and atomic boundary |
| customers | customers collection | Reusable, profile changes independently |
| properties | properties collection | Large booking counts, changes independently |
| payments | payments collection/ledger | Audit, independent state, idempotency |
| property_tags | Embedded bounded tags or join-like relation | Depends on cardinality and update frequency |
| booking search summary | bookings index or separate projection | Serves access paths |
| customer booking timeline | Query bookings via compound index | Avoids embedding unbounded lists |

### 9.1. Diagram

~~~~mermaid
flowchart LR
    Customer["customers document"] -->|customerId reference| Booking["bookings aggregate"]
    Property["properties document"] -->|propertyId reference| Booking
    Booking --> Items["embedded items"]
    Booking --> Payment["payments ledger by bookingId"]
    Booking --> Summary["optional read projection"]
~~~~

### 9.2. Single-Document Update Atomicity

MongoDB provides atomicity for single-document updates. If items and total amount belong to the same document, you can conditionally update them together with the version without a distributed transaction. However, transactions spanning bookings + payments + inventory are a different problem.

### 9.3. MongoDB Multi-Document Transactions

MongoDB supports multi-document transactions in suitable configurations. However:
- They carry limits and overhead.
- They do not replace business idempotency.
- They do not span atomically across payment providers or search indexes.
- They should not be used to mask a data model that causes excessive cross-document writes.

Depending on the endpoint, keeping SQL as the source or using a transactional/conditional pattern may be wiser than moving everything to MongoDB.

## 10. Indexes for the Document Model

Example required query:

~~~~javascript
db.bookings.find(
  {tenantId:"T-7", customerId:"C-2"},
  {bookingId:1, status:1, createdAt:1, totalMinor:1}
)
.sort({createdAt:-1, bookingId:-1})
.limit(30)
~~~~

A matching index could be:

~~~~javascript
db.bookings.createIndex({
  tenantId:1,
  customerId:1,
  createdAt:-1,
  bookingId:-1
})
~~~~

### 10.1. Index by Filter and Sort

Never assume every query uses an index optimally. Inspect:
- Equality prefixes.
- Ranges/sorts.
- Index size/write amplification.
- Selectivity.
- Collection growth.
- Actual explain plans.
- Tenant distribution.

### 10.2. SQL Indexes Do Not Translate Mechanically

A relational index on `(customer_id, created_at)` may suggest a compound index, but you still must verify:
- Embedded field paths.
- Multikey array behavior.
- Collation.
- Cursor pagination.
- Query projections.
- Sharding keys.
- Consistency/replica read preferences.

### 10.3. Secondary Index Cost

More indexes mean:
- Slower writes.
- More storage.
- Longer backfill/index builds.
- More complex migration cutover.

Only create indexes for access paths proven necessary by measurement.

## 11. Wide-Column: Query-Driven Table Design

Cassandra/HBase lead to a mindset different from SQL. In Cassandra, efficient queries rely on **partition keys** and **clustering order**, not arbitrary table JOINs.

Set goals:
- Read booking by ID.
- Read customer booking timeline for 30 days.
- Read property bookings by day.

This may require three tables/views:

~~~~text
booking_by_id
    key: tenant_id + booking_id
    values: canonical booking fields

booking_by_customer_day
    partition: tenant_id + customer_id + bucket_day
    clustering: created_at DESC, booking_id
    values: timeline summary

booking_by_property_day
    partition: tenant_id + property_id + bucket_day
    clustering: start_time, booking_id
    values: calendar summary
~~~~

**A booking intentionally appears multiple times.** That is query-path denormalization, not a normalization error.

### 11.1. Illustrative CQL

~~~~sql
CREATE TABLE booking_by_id (
    tenant_id text,
    booking_id text,
    customer_id text,
    property_id text,
    status text,
    total_minor bigint,
    created_at timestamp,
    version bigint,
    PRIMARY KEY ((tenant_id, booking_id))
);

CREATE TABLE booking_by_customer_day (
    tenant_id text,
    customer_id text,
    bucket_day date,
    created_at timestamp,
    booking_id text,
    property_id text,
    status text,
    total_minor bigint,
    version bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_day),
        created_at,
        booking_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    booking_id ASC
);

CREATE TABLE booking_by_property_day (
    tenant_id text,
    property_id text,
    bucket_day date,
    start_time timestamp,
    booking_id text,
    customer_id text,
    status text,
    version bigint,
    PRIMARY KEY (
        (tenant_id, property_id, bucket_day),
        start_time,
        booking_id
    )
) WITH CLUSTERING ORDER BY (
    start_time ASC,
    booking_id ASC
);
~~~~

This is illustrative CQL and omits indexes/repair/TTL/compaction, table options, schema versions, and business authorization. Primary keys and time buckets must be chosen based on actual distributions and workloads.

### 11.2. Timeline Query

~~~~sql
SELECT booking_id, property_id, status,
       total_minor, created_at
FROM booking_by_customer_day
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_day = ?
  AND created_at >= ?
  AND created_at < ?
LIMIT 30;
~~~~

The query explicitly targets **one `bucket_day`**, because a multi-day timeline page must handle:
- Multiple partitions/days.
- Per-bucket cursors or merge ordering.
- Query budgets and fan-out.
- Late-arriving data.
- Stable ordering.

Do not assume a day-partitioned table solves "top 30 across all time" with a single simple query.

## 12. Wide-Column: Partition Keys, Clustering Keys, and Bucketing

### 12.1. Partition Key

The partition key determines how data is distributed and located per engine semantics. It needs:
- Sufficient cardinality.
- Low skew.
- Presence in queries.
- Not overly broad.
- Easy derivation from inputs.
- Preserved tenant isolation.

### 12.2. Clustering Key

Clustering keys sort rows within a partition and support certain range queries. They are not equivalent to a global SQL secondary index. You must understand column order and allowed query predicates.

### 12.3. Time Bucketing

If a customer has millions of bookings, partitioning by `customerId` alone can grow too large. Adding `bucket_day`/`month` or fixed-size buckets manages partition size, but:
- Multi-day queries must fan out.
- Backfill must compute buckets from history.
- Late-arriving events can land in old buckets.
- Not all tenants have the same volume.
- A single day can still become hot.

Choose buckets from measurements, not merely by calendar intuition.

### 12.4. Hot Tenants and Salting

If one tenant generates most of the traffic:
- `tenantId` alone can become a hot partition.
- You can split by entity/day/hashed bucket.
- You must know how queries merge results.
- Uniqueness constraints and update ordering become harder.

Salting spreads writes but increases the reads needed for merging; use it only when measured workloads confirm the need.

### 12.5. Tombstones/TTL

In Cassandra/HBase, deletes/TTL and compaction/repair affect performance and consistency. A full reload migration must not:
- Ignore tombstones.
- Recreate TTLs with incorrect expirations.
- Write stale data with a timestamp outranking a valid delete.
- Accidentally resurrect deleted records.

A deletion ledger and versioned apply are needed.

## 13. Wide-Column Differences Between Cassandra and HBase

| Topic | Cassandra | HBase |
| --- | --- | --- |
| Primary access | Partition key + clustering columns | Row key + column family/qualifier |
| Distribution | Token ring and replica placement across cluster | Region partitioning and region servers |
| Ordering | Clustering order within partition | Lexicographic row-key order, cells by version/timestamp |
| Structure | CQL tables/rows | Column families and cells |
| Consistency | Read/write consistency levels, repair | Row operations and distributed coordination per stack |
| TTL/deletes | Tombstones/compaction/repair | TTL/cell versions/delete markers/compaction |
| Query path | Partition-driven design | Row-key prefix/range design |
| Migration risk | Wide/hot partitions, repair/tombstones | Hot row-key prefixes, region skew, version semantics |

Do not take a Cassandra partition + clustering key design and claim HBase shares the exact same semantics.

### 13.1. Illustrative HBase Row Key

~~~~text
tenantId#customerId#reverseTimestamp#bookingId
~~~~

If designing scans by customer/time:
- Prefix carries tenant/customer.
- Time component has the desired ordering.
- `bookingId` acts as tie-breaker.
- May need a hash/salt prefix to avoid hotspots.
- However, hashing/salting breaks scan locality without a fan-out strategy.

### 13.2. Column Families by Access Pattern

Do not turn every SQL column into an HBase column family. Column families carry storage/compaction overhead; group columns according to lifecycle and access patterns.

### 13.3. Storage Versions vs. App Versions

HBase cell timestamps/versions are not automatically the domain's optimistic booking version. Distinguish:
- Storage cell version.
- Business entity version.
- Event sequence.
- Snapshot boundary.

## 14. Graph: When Relationships Are the Primary Access Path

A many-to-many relational model:

~~~~text
Customer --made--> Booking --for--> Property
Customer --follows--> Host
Property --hasTag--> Tag
Property --locatedIn--> City
Customer --interestedIn--> Tag
~~~~

In SQL, a query like "properties liked by customers with similar interests, in the same city, excluding already booked ones" may require many JOINs. If multi-hop traversal is a core workload, a graph store can be convenient.

### 14.1. Nodes, Labels, Properties, Relationships

Example graph data:

~~~~cypher
CREATE (c:Customer {
    tenantId: 'T-7',
    customerId: 'C-2'
})
CREATE (p:Property {
    tenantId: 'T-7',
    propertyId: 'P-15',
    city: 'Da Nang'
})
CREATE (c)-[:VIEWED {at: datetime()}]->(p)
~~~~

This is sample data, without indexes/constraints, authorization, or uniqueness yet. Do not run directly with real IDs/PII in shared environments.

### 14.2. Relationships Need Explicit Identity and Semantics

A `VIEWED` edge differs from `BOOKED`:
- `VIEWED` can have millions of events.
- `BOOKED` requires authoritative booking identity.
- `FOLLOWS` may require per-pair uniqueness.
- `OWNS` belongs to internal permissions.

Never allow a user to create `OWNS`/`ADMIN_OF` edges via a generic graph endpoint.

### 14.3. Illustrative Traversal Query

~~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
MATCH (c)-[:INTERESTED_IN]->(tag:Tag)
MATCH (p:Property)-[:HAS_TAG]->(tag)
WHERE p.tenantId = $tenantId
RETURN DISTINCT p.propertyId, p.city
LIMIT 20
~~~~

When implementing:
- `tenantId` must come from a trusted principal.
- Verify every node/edge in the traversal belongs to the authorized graph scope.
- Have indexes/constraints to locate start nodes.
- Set depth/fan-out/query timeouts.
- Avoid direct references to personal data inside edges when unnecessary.

### 14.4. Graphs Do Not Replace Relational Transactions for Free

Graph databases have transaction/constraint features depending on the engine. However, if authoritative inventory/payment remains in SQL, the graph should serve only as a read projection, or you need distributed consistency design for cross-store workflows.

## 15. Graph: Supernodes and Unbounded Traversal

A popular City or Tag can connect to millions of Properties. Traversals starting from a supernode and exploring exhaustively can be extremely expensive.

You must control:
- Start node selection.
- Direction/relationship type.
- Depth.
- Fan-out/cardinality.
- Indexes.
- Result limits.
- Time/CPU budgets.
- Graph degree distribution.

### 15.1. Do Not Turn Every Foreign Key Into an Edge

If you only do GET booking by ID, a graph with Customer–Booking–Property edges may be more complex than document/point-read stores. Graphs shine when multi-hop traversal delivers genuine value.

### 15.2. Denormalization in Graphs

Graphs can still store snapshot properties on nodes/edges to avoid extra hops. When a property is renamed:
- Who updates snapshots?
- Is there a version/watermark?
- Which copy is authoritative?
- How much eventual lag is allowed?

Graphs do not escape consistency tradeoffs either.

### 15.3. Sensitive Relationship Data

An edge can reveal:
- Where a customer stayed.
- Who follows whom.
- Business relationships.
- Personal preferences.

Authorization over nodes/edges and traversal outputs must be explicitly designed. Never treat graph traversal as implicit permission to read all relationships.

## 16. From SQL JOINs to NoSQL Strategies

A JOIN can be replaced by:

| Replacement Path | Approach | Tradeoff |
| --- | --- | --- |
| Embed | Embed related fields inside document | Write fan-out or snapshot semantics |
| Reference fetch | Read booking then read customer/property | Network round trips and consistency |
| Materialized view | Precompute booking summary | Storage and CDC lag |
| Multiple query tables | Write `booking_by_id`, `booking_by_customer` | Duplication/reconciliation |
| Graph traversal | Walk relationships | Supernodes/fan-out/query budget |
| Application join | Batch GET multiple keys then merge | N+1 and partial failures |
| Keep SQL | Continue JOINs in source/analytical DB | May not meet all latency/scaling goals |

### 16.1. Avoiding N+1

If a timeline has 30 bookings and each booking calls GET customer + property, that triggers 60+ requests. Mitigations:
- Batch fetching.
- Embed bounded display snapshots.
- Materialized read models.
- Caching with freshness policies.
- Keep SQL JOINs if cheaper and better suited.

### 16.2. Do Not Denormalize Everything

A customer `displayName` changes once a day but has 10 million bookings:
- Fanning out updates to 10 million records just to show the current name can be prohibitively expensive.
- You can fetch the customer profile separately or use snapshot semantics.

Evaluate **read amplification vs. write amplification vs. storage vs. freshness**.

## 17. Migrating Data Constraints

| SQL Guarantee | Question for NoSQL Migration | Viable Implementation |
| --- | --- | --- |
| PRIMARY KEY | At what scope is entity ID unique? | Key design + conditional insert |
| UNIQUE tenant,email | How is global/tenant uniqueness enforced? | Unique-claim item/table, transaction/condition |
| FOREIGN KEY | How to prevent orphan references? | App validation + atomic workflow/reconciliation |
| CHECK | Are business values valid? | Domain validation + DB schema/conditions |
| Atomic transaction | Which writes must commit together? | Engine transaction within scope or workflow design |
| SERIALIZABLE isolation | What is the concurrency invariant? | Version compare-and-set, transaction/lock/escrow |
| ON DELETE CASCADE | How are copies deleted? | Event/outbox, tombstones, idempotent cleanup |
| Referential query JOIN | What replaces read paths? | Embed, reference, materialized view, graph |
| Audit trail | Is history/traceability kept? | Immutable event/operation ledger |

### 17.1. Unique Email

In SQL, `UNIQUE(tenant_id, email)` can be direct. In NoSQL, if migration merely does:
1. Query that email does not exist.
2. Insert new customer.

two concurrent requests can both pass the check. You need:
- Conditional unique-claim item by `tenant + normalizedEmail`.
- Transaction/consistent insert if supported by the engine.
- Conflict responses.
- Race condition tests.
- Rename/delete/release semantics.

Never rely on an eventual secondary index to enforce uniqueness when consistency is not guaranteed.

### 17.2. Booking Inventory

If a property has only one slot left and two guests book simultaneously:
- An index by property does not prevent double-booking on its own.
- You need authoritative inventory reservation/conditional decrement or transactions by design.
- Idempotency operation IDs.
- Timeout-after-commit reconciliation.
- Multi-region conflict policy.

This may be a strong reason to keep the booking write source in SQL even when moving read models to NoSQL.

## 18. Consistency: Where Is Divergence Acceptable?

A summary copy may lag by a few seconds, while a payment ledger cannot.

| Data | Suggested Contract | Reason |
| --- | --- | --- |
| Booking creation authority | No double-booking; durable ACK | Business invariant |
| Booking status on detail API | May require read-your-writes | User just confirmed/cancelled |
| Timeline projection | Eventual with bounded lag | A few seconds acceptable |
| Search index | Eventual | Discovery queries |
| Recommendation graph | Eventual and batch rebuild | Non-critical transaction |
| Financial ledger | Idempotent, authoritative | No double charges |
| Redis cache | Bounded staleness or invalidation | Derived data |

### 18.1. Staleness Must Be Quantified

Do not just write "eventually consistent". Specify:
- Max/target freshness lag.
- Source version inside the projection.
- Checkpoint/watermark.
- Fallback when staleness exceeds threshold.
- SLOs, metrics, and on-call runbooks.

### 18.2. Causal Sessions

If a user just updated a record and reads through a read projection, you can use:
- Session `minVersion`.
- Read-from-authority fallback.
- Wait-until-version-visible with timeout.
- Engine-appropriate sticky read policies.

Do not simply assume a read replica/GSI/search index has caught up immediately.

## 19. Partitioning and Tenant Isolation

A SQL schema can query by `tenantId` using indexes. A NoSQL partition strategy must handle:
- One tenant much larger than others.
- Hot bookings/days.
- Read/write skew.
- Data locality.
- Multi-region placement.
- Authorization.
- Per-tenant operations.
- Retention/erasure.

### 19.1. Partitioning Only by `tenantId` Can Cause Hotspots

If one tenant generates tens of thousands of writes/s, placing everything in one partition/slot can run hot. Splitting options:
- `tenant + customerId`.
- `tenant + propertyId + day`.
- `tenant + bucket`.
- `Hash(key)` per access pattern.

However, the finer you split, the more fan-out "whole-tenant" queries incur. Choose via benchmarks and real distributions.

### 19.2. Cross-Tenant Leakage

Materialized views must include the tenant in:
- Storage keys.
- Query filters.
- Cache namespaces.
- Cursors.
- CDC routing.
- Graph node/edge scopes.
- Authorization tests.

A read model built from a properly tenant-filtered SQL JOIN is still unsafe if the NoSQL projection key omits `tenantId` and IDs collide across tenants.

## 20. ID, Version, and Schema Evolution Design

An entity might carry:

~~~~json
{
  "tenantId":"T-7",
  "bookingId":"B-91",
  "schemaVersion":3,
  "sourceVersion":14,
  "sourceCommitTime":"2026-11-14T09:30:00Z",
  "projectionVersion":2
}
~~~~

Meaning:
- **`bookingId`:** business identity.
- **`schemaVersion`:** payload format.
- **`sourceVersion`:** business/source version used for ordering.
- **`projectionVersion`:** transformer/read-model version.
- **`sourceCommitTime`:** reference timestamp; does not replace total ordering on its own.

### 20.1. Do Not Use `updatedAt` Alone to Pick a Winner

Clock skew and multiple writes within the same millisecond make `updatedAt` insufficient for ordering. Use a version/sequence/commit token with appropriate guarantees.

### 20.2. Schema v1/v2/v3

During migration, there may be:
- Old SQL rows without a property snapshot.
- Document v2 with `totalMinor` as a string.
- Document v3 with `totalMinor` as an integer.
- Old Cassandra read models missing `currency`.

Requirements:
- Versioned mappers.
- Typed conversions.
- Backward/forward compatibility.
- Domain-safe defaults.
- Migration/reindexing.
- Contract tests.

### 20.3. Do Not Force Rewriting All Old Records Immediately

Lazy migration can reduce write spikes, provided:
- Readers understand old schemas.
- Writers conditionally upgrade schemas.
- Indexes/queries remain accurate.
- No lost updates occur.
- Monitoring tracks the ratio of old versions.

## 21. Safe Migration Workflow: Expand–Backfill–Catch-Up–Cutover–Contract

A roadmap:

~~~~mermaid
flowchart TD
    INV["Inventory access patterns + invariants"] --> MODEL["Design NoSQL projections/models"]
    MODEL --> EXPAND["Deploy additive schema and events"]
    EXPAND --> SNAP["Consistent snapshot / backfill"]
    SNAP --> CDC["CDC catch-up with versions/tombstones"]
    CDC --> SHADOW["Shadow reads + reconciliation"]
    SHADOW --> GATE{"Correctness, performance, lag pass?"}
    GATE -->|No| FIX["Repair mapping / replay / backfill"]
    FIX --> SHADOW
    GATE -->|Yes| CANARY["Route small read traffic"]
    CANARY --> CUT["Expand traffic, monitor"]
    CUT --> CONTRACT["Retire old read path only after rollback window"]
~~~~

### 21.1. Expand

First add:
- Source version.
- Stable entity IDs.
- Outbox/event IDs if not present.
- Read model schemas/keys.
- CDC connectors.
- Metrics and health checks.
- Backfill writer.

Do not remove SQL columns/tables immediately.

### 21.2. Backfill

Capture a consistent snapshot or read the source at a documented boundary:
- Partition/batch scanning.
- Avoid overloading the source with heavy scans.
- Preserve data types/schemas/TTLs.
- Record progress/checkpoints.
- Idempotent writes.
- Prevent overwriting newer events.

### 21.3. Catch-Up

Replay changes from an appropriate point:
- Per-key event ordering/sequence.
- Deduplication.
- Apply deletes.
- Version guards.
- Quarantine malformed events.
- Track consumer lag.
- Never skip missing segments.

### 21.4. Shadow / Read Compare

The application still serves SQL results. In parallel:
- Query the NoSQL projection on selected traffic.
- Compare canonical business fields.
- Measure query latency/cost.
- Log mismatches without exposing PII.
- Cause no side effects.

### 21.5. Canary and Cutover

- Route a small percentage of read traffic to NoSQL.
- Retain a budgeted fallback with alerts.
- Monitor p99/errors/freshness.
- Ramp up gradually.
- Retire the old read path per plan only after stability is confirmed.

### 21.6. Source-of-Truth Cutover

If moving writes entirely to NoSQL, also prepare:
- Single-writer authority/fencing.
- Idempotency.
- Cutover epoch/lease.
- Transaction/invariant tests.
- Dual-write/backout semantics.
- Handling of unknown writes.
- Bidirectional reconciliation.
- Failback plan once the new source has received writes.

## 22. Snapshot + CDC: Avoiding Gaps and Overwriting Newer Data

A common migration disaster:

~~~~text
T1 backfill reads booking v10
T2 source commits booking v11
T3 CDC applies v11 to NoSQL
T4 backfill writes v10 to NoSQL
=> projection regresses to v10
~~~~

### 22.1. Version-Aware Apply Rules

An apply operation must evaluate:
- Entity key.
- `sourceVersion`.
- Delete/tombstone flag.
- Event ID.
- Projection/schema version.
- Conditional update.

If the target already holds v11, backfill v10 must not overwrite it.

### 22.2. Snapshot/CDC Window

A sound flow:
1. Establish snapshot boundary H.
2. Start CDC from a position early enough not to miss events.
3. Run consistent backfill up to H.
4. Apply CDC idempotently after H.
5. Verify catch-up up to watermark W.
6. Cut over when lag and drift are within budget.

Exact details depend on DB/CDC connectors: not every `SELECT` pagination is snapshot-consistent, and not every CDC token can replay from H.

### 22.3. Do Not Rely Solely on Event Arrival Order

Events across multiple partitions/shards may arrive out of order:
- Version-aware comparison.
- Per-key ordering.
- Partition/epoch semantics.
- Causal/dependency handling where needed.
- Idempotent processing.
- Dead-letter queues with replay policies.

Do not combine offsets from multiple partitions into a single global order.

### 22.4. Deletes Are First-Class Events

An older backfill can resurrect a `DELETE`d record. Maintain tombstones/watermarks long enough and enforce apply logic that blocks stale UPSERTs.

## 23. Dual-Write: Why Is It Dangerous?

An API attempting to write to both SQL and NoSQL:

~~~~text
write SQL success
write NoSQL timeout
HTTP response?
~~~~

Or the reverse:
- NoSQL succeeds.
- SQL rolls back.
- Retries cause duplicates.

Without a reliable distributed transaction across two stores, direct dual-write introduces drift.

### 23.1. Transactional Outbox

One approach:
- Inside the SQL transaction, update the source + write an outbox event.
- A worker publishes events from the outbox/CDC.
- The NoSQL consumer applies idempotently.
- Eventual read model with lag monitoring.

Advantage: when the SQL transaction commits, both the record and the emission intent exist together. Tradeoff: delivery is typically at-least-once, requiring deduplication/versioning and lacking instant consistency.

### 23.2. When True Dual-Write Is Required

If business requirements demand shifting write authority:
- Have a migration state machine and single-writer rule.
- Record `operationId`.
- Preflight comparisons.
- Throttling.
- Shadow validation.
- Unknown commit reconciliation.
- Rollback policy.
- Never run two concurrent free-form writers without conflict resolution.

### 23.3. Do Not Use "Exactly-Once" Casually

At-least-once CDC + idempotent writes can achieve **effectively-once business outcomes** given proper ledgers/transactions, yet network retries, external side effects, and retention still require explicit handling.

## 24. Java 21: Defining Storage-Independent Domain Models

Separating domain types from SQL DTOs and NoSQL DTOs makes migrations easier to test.

~~~~java
import java.time.Instant;
import java.util.List;

public record BookingId(String tenantId, String bookingId) {
    public BookingId {
        if (tenantId == null || tenantId.isBlank()
                || bookingId == null || bookingId.isBlank()) {
            throw new IllegalArgumentException("missing identity");
        }
    }
}

public enum BookingStatus {
    PENDING, CONFIRMED, CANCELLED
}

public record BookingItem(
        int itemNo,
        String description,
        long amountMinor
) {}

public record BookingAggregate(
        BookingId id,
        String customerId,
        String propertyId,
        BookingStatus status,
        long totalMinor,
        long version,
        Instant createdAt,
        List<BookingItem> items
) {
    public BookingAggregate {
        if (id == null || status == null ||
                createdAt == null || version < 0 ||
                totalMinor < 0 || items == null) {
            throw new IllegalArgumentException("invalid booking");
        }
        items = List.copyOf(items);
    }
}
~~~~

### 24.1. Do Not Confuse Domain Models with Persistence Entities

You may have:
- `SqlBookingRow`.
- `MongoBookingDocument`.
- `CassandraBookingByCustomerRow`.
- `RedisBookingValue`.
- `GraphBookingNode`.
- `BookingAggregate` domain object.

Mappers between them must:
- Preserve ID/tenant.
- Preserve monetary amounts in integer minor units.
- Preserve UTC instants.
- Preserve version.
- Distinguish null from missing.
- Validate enums/schemas.
- Clearly distinguish snapshot vs. current fields.

### 24.2. A Mapping May Intentionally Drop Information

A read summary only needs status/propertyTitle/createdAt, not full payment PII. That is an **intentional projection**, not a bug. Response equivalence must compare the business fields promised by the API, rather than demanding raw JSON identical to SQL.

## 25. Java 21: Mappers to Document and KV Values

Typed mapping form:

~~~~java
import java.time.Instant;
import java.util.List;

public record BookingDocumentV3(
        String tenantId,
        String bookingId,
        String customerId,
        String propertyId,
        String status,
        long totalMinor,
        long sourceVersion,
        Instant createdAt,
        List<BookingItem> items
) {}

public final class BookingMappings {
    private BookingMappings() {}

    public static BookingDocumentV3 document(
            BookingAggregate source
    ) {
        return new BookingDocumentV3(
                source.id().tenantId(),
                source.id().bookingId(),
                source.customerId(),
                source.propertyId(),
                source.status().name(),
                source.totalMinor(),
                source.version(),
                source.createdAt(),
                source.items()
        );
    }

    public static String bookingKey(BookingId id) {
        // Example only: production must encode delimiters,
        // validate identifiers, and avoid raw sensitive values.
        return "booking:" + id.tenantId() +
                ":" + id.bookingId();
    }
}
~~~~

Avoid generic `BeanUtils` copying between SQL entities and NoSQL documents when fields carry different meanings, such as `passwordHash`, `deletedAt`, `internalScore`, or `version`.

### 25.1. Mapper Tests

- Round-trip quantities/decimals.
- ISO timestamps/timezones.
- Legacy nullable fields.
- Unknown enums.
- UTF-8/Unicode identifiers.
- Array/item sizes.
- Transaction metadata.
- Deletes/tombstones.
- Snapshot vs. current property titles.

### 25.2. Serialization Versioning

When changing schemas:
- Use `schemaVersion`.
- Maintain readers for old versions during the migration window.
- Do not blindly treat new fields as optional if invariants require them.
- Never convert integer minor-unit money to `double`.
- Account for rolling upgrades across pods/workers.

## 26. Java: Idempotent Version-Aware Projection Apply

A conceptual interface:

~~~~java
public record BookingChanged(
        String eventId,
        BookingId id,
        long sourceVersion,
        boolean deleted,
        BookingDocumentV3 document
) {}

public enum ApplyResult {
    APPLIED,
    ALREADY_CURRENT,
    SKIPPED_STALE,
    RETRYABLE_FAILURE,
    QUARANTINED
}

public interface BookingProjectionRepository {
    // Must atomically compare sourceVersion and update/tombstone
    // using guarantees of the chosen storage engine.
    ApplyResult applyIfNewer(BookingChanged event);
}
~~~~

Consumer:

~~~~java
public final class BookingProjectionConsumer {
    private final BookingProjectionRepository repository;

    public BookingProjectionConsumer(
            BookingProjectionRepository repository
    ) {
        this.repository = repository;
    }

    public ApplyResult onEvent(BookingChanged event) {
        if (event == null || event.id() == null
                || event.sourceVersion() < 0
                || event.eventId() == null) {
            return ApplyResult.QUARANTINED;
        }

        if (!event.deleted() && event.document() == null) {
            return ApplyResult.QUARANTINED;
        }

        return repository.applyIfNewer(event);
    }
}
~~~~

### 26.1. The Hard Part Lives in the Concrete Adapter

Each engine differs in:
- Atomic conditional updates.
- Transaction boundaries.
- Secondary index/GSI lag.
- Retry/timeout semantics.
- TTL/deletion behavior.
- Conflict errors.

An interface does not magically create atomicity. The adapter must genuinely implement the version guard using mechanisms supported by the engine, or rely on explicit event/ledger ownership.

### 26.2. Do Not Update Checkpoints Before Durable Apply

A consumer must only checkpoint/ACK an event after the target has durably applied it per contract. Checkpointing earlier risks losing events on crash. Crashing after commit but before ACK causes redelivery, so apply must be idempotent.

### 26.3. Delete Tombstones

A delete event at v15 must block a late-arriving v14 UPSERT. If a record is physically removed without retaining a watermark, old backfill/replay can resurrect the projection.

## 27. Conditional Data Migration Under Continuous Writes

A large backfill typically requires:
- Consistent read boundaries or streaming snapshots.
- Chunking by key/range/token.
- Max concurrency and source query budgets.
- Retries/backoff.
- Resumable checkpoints.
- Version guards.
- Dead-letter/quarantine handling.
- Per-bucket reconciliation.
- Per-tenant quotas.
- Data retention controls.
- Operation-specific metrics.

### 27.1. Offset Pagination Can Be Wrong

Scanning SQL with `OFFSET` while rows are inserted/deleted can:
- Skip rows.
- Read duplicates.
- Incur high cost.

Keyset pagination or snapshot-consistent scanning is safer, provided it relies on a unique stable sort key and proper database isolation semantics.

### 27.2. CDC Does Not Replace Snapshots

CDC normally records changes from a starting point; it does not pre-populate all prior records. Backfill is required unless the log retains full history and supports replay per contract.

### 27.3. Snapshots Do Not Replace CDC

A backfill finishing after hours is immediately stale if the source continues taking writes. You need CDC tailing or a managed maintenance freeze/cutover.

### 27.4. Source Load Protection

Do not run backfill scans at maximum speed if they push production SQL p99 past SLO. Apply adaptive throughput, rate caps, partition scheduling, and off-peak policies.

## 28. Reconciling Two Models: Correct State, Not Just Matching Counts

A trustworthy migration must verify:
- **Membership:** every expected entity exists.
- **Value:** business fields match.
- **Version:** target has not regressed.
- **Delete/TTL:** deleted records do not resurrect.
- **Type:** integers/decimals/dates/nulls/enums match.
- **Reference:** ID/tenant mappings are valid.
- **Query result:** pages, sorting, and filters satisfy the contract.
- **Invariants:** no double-bookings, no duplicate payments.
- **Access control:** no cross-tenant leaks.
- **Freshness:** lag stays within allowed bounds.

### 28.1. Reconciliation Table

| Key | SQL sourceVersion | NoSQL version | Conclusion |
| --- | ---: | ---: | --- |
| B-91 | 14 | 14 | Compare canonical fields further |
| B-92 | 8 | 7 | Target lag or missing event |
| B-93 | Deleted v12 | 11 visible | Risk of resurrection |
| B-94 | 5 | Absent | Missing on target |
| B-95 | 6 | 7 | Potential anomaly; check lineage |

Do not assume v7 is newer/correct over v6 merely because the number is higher; the target version may have come from a separate lineage.

### 28.2. Canonicalization Before Hashing

When computing content digests:
- Deterministically order fields/arrays.
- Preserve null vs. missing.
- Normalize numeric types/scales.
- Normalize UTC timestamps.
- Normalize Unicode per contract.
- Exclude metadata outside business equivalence.
- Include schema/projection version when needed.

Raw JSON hashes of a SQL DTO and MongoDB BSON can differ solely due to serialization order or type tags. A canonical business representation is required.

### 28.3. Bucketed Checksums

For large datasets, split by tenant/hash bucket:
- Count keys.
- Hash key sets.
- Hash canonical values.
- Reconcile mismatched buckets.
- Isolate keys for repair.

Never compare counts alone and declare data valid.

### 28.4. Compare at the Same Boundary

If SQL source is at v15 while target reads v14, that may be normal eventual lag. Query against a consistent snapshot/watermark or apply a freshness grace window rather than reporting false errors from reads taken at different instants.

## 29. Shadow Reads and Contract Equivalence

A booking read request:
1. Return the result from the SQL authority.
2. Execute an asynchronous budgeted NoSQL shadow read.
3. Compare fields promised by the endpoint.
4. Record mismatch types/categories.
5. Never alter the user response.
6. Never push production latency beyond limits.

### 29.1. Do Not Compare Raw JSON Byte-for-Byte

SQL may return `displayName` from the current `customers` table; the NoSQL summary may store a snapshot `displayName`. Different outputs **can both be correct** if the contract defines them differently. Align response semantics before shadow comparing.

### 29.2. Mismatch Categories

- `MISSING_TARGET`.
- `PHANTOM_TARGET`.
- `STALE_VERSION`.
- `WRONG_VALUE`.
- `WRONG_TYPE`.
- `WRONG_TENANT`.
- `SORT_ORDER_DIFF`.
- `PAGINATION_DIFF`.
- `DELETED_RESURRECTION`.
- `AUTHORIZATION_DIFF`.
- `EXPECTED_EVENTUAL_LAG`.

### 29.3. Sampling

Under heavy traffic:
- Shadow a controlled percentage.
- Include hot tenants/edge cases.
- Do not sample only successful reads.
- Separate timeouts/errors.
- Avoid overloading the source or new projection.

## 30. Access-Path Cutover Strategy

A safe cutover may progress as:
1. Configure feature flag for the read model.
2. Internal/testing tenants.
3. 1% reads.
4. 5%.
5. 25%.
6. 50%.
7. 100%.
8. Retain SQL fallback for a defined window.
9. Contract/remove the old path only after rollback is no longer needed.

Percentages are illustrative. Stop/go gates must rely on metrics and business invariants.

### 30.1. Example Gates

- Backfill complete at snapshot H.
- CDC lag p99 within threshold.
- Zero unresolved critical mismatches.
- Zero cross-tenant leakage.
- Query p99/deadlines passing.
- Database cost within budget.
- Replication/backup/restore tested.
- On-call runbooks ready.

### 30.2. Rolling Back Reads

If the NoSQL read model is wrong:
- Route reads back to SQL if SQL is still authoritative and has sufficient capacity.
- Continue or pause CDC per incident policy.
- Quarantine the bad projection.
- Repair/rebuild and shadow-compare again.

### 30.3. Rolling Back Writes Is Harder

Once NoSQL becomes authoritative and accepts new writes, the old SQL source is stale. "Flipping the flag back to SQL" can lose data. You need reverse-CDC/reconciliation, single-writer fencing, conflict resolution, and a failback plan.

## 31. Denormalization Cost Formula

Suppose a booking is stored in $k=3$ read models. Each source write generates updates to three models.

It is not strictly 1 source write → 3 physical writes due to batching/indexing/retries, yet minimum write amplification generally scales with the number of projections.

An approximation:

\[
W_{\mathrm{total}}\approx W_{\mathrm{source}}+
\sum_{i=1}^{k} W_{\mathrm{projection},i}+
W_{\mathrm{index}}+W_{\mathrm{retry}}
\]

Account for:
- Storage bytes and index bytes.
- Read amplification.
- Write amplification.
- Replica costs.
- CDC broker retention.
- Backfill/repair costs.
- Recovery and monitoring costs.
- Data deletion costs.

### 31.1. How Expensive Is a Snapshot Field?

If `property title` is duplicated across 10 million booking summaries, a title change has two semantics:
- Snapshot-at-booking: no update (fewer writes, but not the current title).
- Current title: update millions of records or read property separately.

State the business semantics explicitly before choosing.

### 31.2. Data Transfer Costs

If the app fetches 30 bookings and each item holds 100 KB of embedded data, one page transfers 3 MB even if the UI displays only 1 KB/booking. Narrow projections or document splitting work better.

### 31.3. Do Not Optimize for Read Latency Alone

A 10 ms read p99 paired with 20-hour backfill/reconciliation/repair and weak write correctness is not the optimal tradeoff for every system.

## 32. Capacity Planning by Model

### 32.1. Key–Value

- Key size and value size.
- Hot keys.
- Cache hit ratio.
- Eviction/TTL.
- Connection throughput.
- Memory overhead/replication.
- Multi-key index updates.

### 32.2. Document

- Document growth.
- Index count/selectivity.
- Read/write amplification.
- Shard key distribution.
- Large arrays.
- Query planner and aggregations.
- Replica read lag.

### 32.3. Wide-Column

- Partition width.
- Clustering range size.
- Hot partitions.
- Compaction/tombstones.
- Read repair.
- SSTable I/O.
- Cross-bucket fan-out.
- TTL churn.

### 32.4. Graph

- Node/edge counts.
- Degree distribution.
- Supernodes.
- Traversal depth.
- Path cardinality.
- Indexes for start nodes.
- Memory/page cache.
- Multi-hop p99.

Never use a 100k RPS point-GET benchmark to claim a graph traversal or wide-column range scan will achieve the same throughput.

## 33. Java Load Testing During Migration: Measure the Generator Too

A test needs:
- Planned vs. sent vs. completed requests.
- Per-operation p99.
- Errors/timeouts.
- Read-after-write freshness.
- Projection lag.
- Connection-pool waits.
- Driver retries.
- GC/CPU.
- Hot key/partition distribution.
- Generator scheduler lag.

If the load generator slows down when the target is overloaded, a closed-loop benchmark lowers offered RPS and produces overly optimistic p99 numbers. To test fixed-arrival capacity, measure scheduled arrivals and dropped/missed attempts, not just completed successes.

### 33.1. Simulate Realistic Query Mixes

Example:
- 50% booking point reads.
- 20% customer timeline reads.
- 10% property calendar reads.
- 10% new booking writes.
- 5% cancel/confirm.
- 5% search/graph.

Ratios are illustrative only; base them on telemetry and actual peak distributions.

### 33.2. Hot Tenants

If 5% of tenants generate 90% of traffic, a uniform random tenant ID benchmark hides hot partitions. Test with Zipfian/skewed distributions and realistic entity sizes.

### 33.3. Per-Path Latency

Never report a single aggregate p99 across all operations and declare migration success. Report p99 per endpoint, tenant tier, key size, query shape, and consistency mode.

## 34. Retries, Timeouts, and Unknown Commits

Shifting write authority to NoSQL can alter error/retry semantics:
- Driver timeouts do not prove a write failed to commit.
- Conditional conflicts differ from transient network errors.
- One physical request can be delivered multiple times.
- Event consumers can replay the same event.
- Multi-region failovers can change the write owner.

### 34.1. Idempotency Keys

Each business operation has:
- Logical `operationId`.
- Auth tenant/resource ID.
- Expected version.
- Payload fingerprint.
- Canonical result.
- Commit state/ledger.

Never generate a fresh `operationId` on every retry if you want to prevent duplicate bookings/payments.

### 34.2. Do Not Retry When a Condition Fails

A version conflict may mean another user just updated the record; reread/reconcile rather than dropping the guard and overwriting.

### 34.3. Cross-Store Side Effects

A SQL transaction cannot commit atomically alongside:
- MongoDB writes.
- Cassandra materialized table updates.
- Redis caches.
- Search indexes.
- Payment providers.

Use sagas/outbox/compensation depending on the task. Do not call it a distributed transaction without a coordinator and guarantees.

## 35. Deletes, Privacy, and Data Retention

A SQL delete may require:
- Deleting the source document.
- Deleting KV indexes.
- Deleting wide-column views.
- Deleting graph nodes/edges per policy.
- Invalidating caches.
- Deleting from search indexes.
- Retaining tombstones/watermarks to block stale event replays.
- Executing privacy erasure.
- Applying backup retention/deletion workflows.

### 35.1. Do Not Just Emit DELETE and Forget

If consumer A is offline past retention:
- It may miss the delete event.
- An older backfill can restore the record.
- The target still retains PII.

Reconcile from the current source state and a proper erasure ledger.

### 35.2. TTLs Can Differ

A source record TTL=30 days, Redis key TTL=5 minutes, and Cassandra column TTL=7 days have different semantics. Do not treat TTL as 1:1 replicated data; define absolute expiry and retention policies.

### 35.3. Graph Deletes

Deleting a customer from a graph affects edges to properties/tags; define:
- Detach/delete rules.
- Boundaries of customer-owned edges.
- Guarding against accidentally deleting shared nodes.
- Audit/erasure compliance.

## 36. Migration Security

A backfill/CDC pipeline often holds broad read access:
- Production SQL data.
- NoSQL destinations.
- PII.
- Cross-tenant data.
- Credentials.
- Backups.

Requirements:
- Least-privilege service accounts.
- Namespace/tenant-scoped IAM/ACL where feasible.
- Encryption.
- Secrets in a vault, never in logs.
- Bounded access.
- Audited exports.
- Retention policies for staging data.
- Redaction during shadow comparisons.
- Never publish raw CDC payloads.

### 36.1. Multi-Tenant Key Isolation

When designing Redis keys, MongoDB filters, Cassandra partitions, and graph traversals, always derive tenant scope from a **trusted principal/context**, never solely from an untrusted request body.

### 36.2. Sensitive Fields

Do not copy customer emails/payment tokens into every read projection if the UI does not need them. Data minimization shrinks the blast radius if a projection is misconfigured or compromised.

### 36.3. Search/Graph Inference

Even without returning private fields, sorting, counts, and traversals can leak information about others. Field/edge authorization is part of the design.

## 37. Why Do Many Migrations Fail?

1. Turning every SQL table into a collection without measuring access patterns.
2. Removing JOINs only to introduce N+1 network reads.
3. Embedding unbounded arrays inside documents.
4. Duplicating data without owners or versions.
5. Choosing partition keys based solely on uniqueness.
6. Failing to measure hot tenants.
7. Treating GSIs/search indexes as strongly consistent sources.
8. Dropping unique constraints without building conditional claims.
9. Writing to multiple NoSQL tables assuming SQL-like transaction atomicity.
10. Direct dual-writes without an outbox/ledger.
11. Backfill overwriting newer events.
12. Failing to replay DELETEs.
13. Omitting `sourceVersion`.
14. Comparing only row counts.
15. Ignoring data types/decimal precision.
16. Failing to test null vs. missing.
17. Skipping cross-tenant authorization tests.
18. Misusing TTLs for retention.
19. Failing to control query costs.
20. Planning read rollback while neglecting write rollback.
21. Calculating RPO/RTO from replication instead of backups.
22. Skipping DR restore drills.
23. Forcing every use case into one NoSQL model.
24. Evaluating graphs solely by SQL JOIN count.
25. Abandoning SQL even when transactional/analytical workloads still fit SQL best.

## 38. Phased Migration Runbook

### Step 1 — Survey Data and Workloads

- ERD/DDL.
- FK/unique/check/transaction invariants.
- Query inventory.
- RPS/p99.
- Tenant skew.
- Cardinality/document sizes.
- TTL/retention.
- Data ownership.
- Security/privacy.

### Step 2 — Choose Models per Access Pattern

- KV for point GETs/caches.
- Document for aggregates.
- Wide-column for time-series/timelines.
- Graph for relationships.
- Retain SQL for workflows without an alternative invariant guard.

Document ADRs and tradeoffs.

### Step 3 — Design Keys, Schemas, Indexes, Edges

- Tenant scope.
- Key naming.
- Partition/clustering keys.
- Document boundaries.
- Graph degree/traversal bounds.
- `schemaVersion`/`sourceVersion`.
- Tombstones.
- Index and query budgets.

### Step 4 — Design Consistency and Write Ownership

- Authority per entity.
- Source commit semantics.
- Outbox/CDC.
- Conditional writes.
- Idempotency.
- Retry/`UNKNOWN` handling.
- Reconciliation.
- Multi-region conflict policy.

### Step 5 — Build Pipeline

- Capture snapshot H.
- Chunked backfill.
- CDC from a safe boundary.
- Version-aware apply.
- Checkpoints after durable apply.
- DLQ/repair.
- Metrics.
- Source load limits.

### Step 6 — Verify Data

- Membership.
- Typed canonical digests.
- Versions.
- Deletes.
- Auth/tenant isolation.
- Business invariants.
- Pagination/sorting.
- Read freshness.
- Performance and cost.

### Step 7 — Shadow/Canary

- Compare SQL vs. NoSQL.
- Account for expected eventual lag.
- 1%→100% reads per gates.
- Rollback flags.
- On-call monitoring.

### Step 8 — Shift Source Writes If Needed

- Single-writer authority.
- Fencing.
- Idempotency ledger.
- Transaction/conditional policy.
- Reverse sync/failback.
- DR backup restore.

### Step 9 — Contract and Post-Check

- Remove old code/DB access only after the rollback window elapses.
- Update diagrams/runbooks.
- Decide retention/staging deletion.
- Compare actual cost and SLOs.
- Postmortem mismatches and fixes.

## 39. Required Test Matrix

| Scenario | Verification |
| --- | --- |
| Booking point read | Key/doc/row matches source |
| Customer timeline | Sort/cursor has no missing or duplicate items |
| Property calendar | Range per bucket accurate |
| Booking + items | Aggregate boundaries correct |
| Customer rename | Snapshot vs. current semantics clear |
| Concurrent bookings | No double-booking |
| Duplicate create requests | Idempotency enforced |
| Timeout-after-commit | `UNKNOWN` reconciled |
| Read-after-write | Meets freshness contract |
| Secondary index lag | Not misread as missing source |
| CDC duplicate event | Applies one logical effect |
| CDC out-of-order | Version guard prevents rollback |
| Backfill races | v10 does not overwrite v11 |
| Delete events | No resurrection |
| Expired TTL | Data does not reappear |
| Legacy schema | V1/V2/V3 compatible |
| Large customer | No unbounded document/partition |
| Hot tenant | NoSQL p99 and throttles within budget |
| Graph supernode | Traversal bounded |
| Cross-tenant query | Zero out-of-scope data |
| Failover | Fencing and checkpoints hold |
| Backup/restore | RPO/RTO measured |
| Partial projection loss | Rebuild/reconcile works |
| Slow generator | Offered vs. sent measured accurately |
| Old SQL rollback path | No lost writes after source cutover |

### 39.1. Fault Injection

- Kill CDC consumer between apply and checkpoint.
- Lose log segments past retention.
- NoSQL write timeouts.
- Network partitions.
- GSI lag.
- Redis evictions.
- Cassandra compaction spikes.
- Hot shards.
- High-degree graph expansions.
- Schema version mismatches.
- Database failovers.
- Duplicate events after restart.

Every fault test needs:
- Expected behavior.
- Invariant.
- Logs/metrics.
- Quarantine policy.
- Recovery test.
- Pass/fail criteria.

## 40. Exercise: Choosing Models for a Booking Platform

A platform has:
- 3 million customers.
- 80,000 properties.
- 120 million bookings.
- One tenant accounts for 35% of traffic.
- 80% of reads are booking detail/timeline.
- 10% of writes are booking create/cancel.
- 10% are search and recommendations.
- Booking detail p99 deadline under 100 ms.
- Search may be stale by up to 10 seconds.
- Payments must never double-charge.
- Booking items average 3, max 20.
- Users can view bookings for 5 years.
- Personal data erasure is required.
- SQL is the initial source.

### A. Model Selection

1. Use KV or document for booking detail?
2. Should a 5-year timeline be embedded inside customer?
3. How should wide-column buckets be designed for large customers?
4. Which queries fit a graph store?
5. Should payment authority leave SQL immediately?

### B. Aggregates and Indexes

Using `bookings + booking_items`:
1. When to embed?
2. When to reference?
3. What compound filter/sort index is needed?
4. Why shouldn't the full customer profile be embedded?
5. What does snapshotting `property title` mean?

### C. Partitions and Hot Tenants

1. Why can `tenantId` alone run hot?
2. What are the tradeoffs of partitioning by `tenant+customer+month`?
3. How to handle a customer with 5 million bookings?
4. How to query across buckets?
5. Which distributions must be measured before picking keys?

### D. Business Constraints

1. How to migrate `UNIQUE(tenant, email)`?
2. How to prevent double-booking?
3. How should payment retries use `operationId`?
4. What workflow replaces `ON DELETE CASCADE`?
5. How does an outbox differ from direct dual-write?

### E. Backfill/CDC

Scenario:
- Backfill reads B-91 v10.
- CDC applies B-91 v11.
- Backfill arrives late.

1. What happens on a blind overwrite?
2. Design a version guard.
3. When should the CDC checkpoint be persisted?
4. How to handle a delete v12 arriving before an upsert v11?
5. What to do if CDC retention expires before catch-up?

### F. Verification

1. Do equal row counts prove no keys are missing?
2. What belongs in a canonical digest?
3. Are null and missing handled identically?
4. If SQL is v15, NoSQL is v14, and allowed lag is 10 seconds, how should it be reported?
5. How to test for cross-tenant leakage?

### G. Cutover

1. Choose canary phases.
2. Define stop/go gates.
3. What is needed for read rollback?
4. How does write rollback differ?
5. How to fence the old writer when changing authority?

### H. Graph

A `Tag:POPULAR` links 50 million properties/views:
1. Why does it become a supernode?
2. How should traversals be bounded?
3. How are indexes used to locate start nodes?
4. Should every `VIEWED` event be stored as an edge forever?
5. How must sensitive relationships be protected?

### I. Cost Estimation

Booking source takes 2,000 writes/s with three projections:
1. Write amplification?
2. CDC broker/consumer throughput?
3. What fan-out occurs when a property changes its title?
4. RPO/RTO if the source fails?
5. Why doesn't a low query p99 alone prove migration success?

### J. Test Design

Design at least 15 tests:
- Point reads.
- Customer timeline pagination.
- Wrong tenant keys.
- Concurrent writes.
- Conditional version conflicts.
- Duplicate `operationId`.
- Backfill races.
- CDC duplicates/out-of-order.
- Tombstones.
- TTL expiry.
- Large customers.
- Hot partitions.
- Graph supernodes.
- Schema v1/v3.
- GSI lag.
- Retry timeouts.
- Multi-region failovers.
- Restoring projections.
- SQL fallback.
- Authorization.

### K. ADR

Write an Architecture Decision Record covering:
- Context/workload.
- Which model for which query.
- Why not replace every table.
- Data owners/invariants.
- Consistency SLOs.
- Partition and index design.
- Migration stages.
- Rollback/failback.
- Operational costs/risks.
- Success criteria.

### L. Critique

A colleague says:

> "NoSQL is more flexible than SQL, so let's just create a collection per table. For JOINs we'll make multiple GET calls. Duplicate data can be updated later—no need for `sourceVersion`. Let's move both payments and bookings in one shot to keep things simple. Once backfill finishes, flip 100% traffic; if anything breaks, toggle the flag back to SQL. Since Redis, DynamoDB, and MongoDB are all NoSQL, they share the same consistency model."

Critique this based on:
- Access patterns.
- N+1.
- Denormalization/CDC.
- Source authority.
- Transactions/invariants.
- Version guards/deletes.
- GSI/index freshness.
- Source write failback.
- Cutover stages.
- Engine-specific semantics.

### Solution Outline

A sound approach:
1. Keep SQL authoritative initially for bookings and payments.
2. Create a document booking summary with bounded embedded items.
3. Use a key–value cache for point reads by `tenant+bookingId`.
4. Use a wide-column timeline by `tenant+customer+bucket`, measuring hot tenants.
5. Use a graph read projection only where recommendation traversals require it.
6. Use snapshot + CDC/outbox with `sourceVersion`, tombstones, and idempotent apply.
7. Reconcile by keys, values, types, and versions—not counts alone.
8. Run shadow reads and canary rollouts before shifting reads.
9. Explicitly define search/graph eventual freshness.
10. Move source writes only after uniqueness, transactions, idempotency, and DR are designed and proven.

## 41. Pre-Sign-Off Migration Checklist

1. **Have SQL schemas, FKs, unique/check constraints, and transactions been inventoried?**
2. **Have workloads been measured by access pattern, p99, and distribution?**
3. **Has source authority been identified per entity/field?**
4. **Is there an explicit decision to keep SQL for suitable workflows?**
5. **Do KV keys include tenant namespaces and immutable IDs?**
6. **Is there a multi-key index consistency plan if using KV?**
7. **Are document aggregate boundaries aligned with lifecycles?**
8. **Have unbounded arrays and unnecessary PII been excluded from embedding?**
9. **Are indexes created for document filters/sorts?**
10. **Have wide-column partition keys been evaluated against real distributions?**
11. **Are bucketing and cross-bucket pagination designed?**
12. **Are tombstone/TTL/compaction behaviors understood per engine?**
13. **Are graph start-node indexes and traversal bounds defined?**
14. **Are supernodes and sensitive relationships handled?**
15. **Is there a mapping for SQL unique/FK/check constraints?**
16. **Is there a plan to protect inventory/payment invariants?**
17. **Are idempotency and `UNKNOWN` commit handling implemented?**
18. **Are `schemaVersion` and `sourceVersion` present?**
19. **Is there a consistent source snapshot/CDC boundary?**
20. **Does backfill apply avoid overwriting newer versions?**
21. **Do deletes/tombstones prevent resurrection?**
22. **Are CDC checkpoints written only after durable target apply?**
23. **Have CDC retention and gap recovery been rehearsed?**
24. **Is there an outbox or explicit write strategy avoiding blind dual-writes?**
25. **Are typed Java mappers used instead of arbitrary field copying?**
26. **Are canonical hashes and membership reconciliation in place?**
27. **Does shadow comparison check proper business semantics?**
28. **Are pagination/sort/filter/query authorization tested?**
29. **Have hot tenant/skew load tests been executed?**
30. **Are query timeouts, source protection, and rate budgets configured?**
31. **Is there a freshness lag SLO for projections?**
32. **Are canary routing and read rollback ready?**
33. **Are source write cutover/fencing/failback planned if needed?**
34. **Are backups/restore and RPO/RTO established for NoSQL?**
35. **Is privacy erasure propagated across all projections?**
36. **Are external side effects prevented from duplicating on replay?**
37. **Is there a multi-region conflict/placement policy?**
38. **Is observability in place for drift, lag, p99, and source cost?**
39. **Are there runbooks to repair/rebuild each read model?**
40. **Is the SQL path retired only after invariants and the rollback window pass?**

**Conclusion:** Migrating a relational model to NoSQL has no "one table equals one collection" formula. For **key–value**, design keys and derived indexes around point reads while accounting for multi-key costs. For **document**, group attributes sharing a lifecycle into bounded aggregates, distinguishing embedded snapshots from references that must stay current. For **wide-column**, design partitions, clustering keys, and buckets from concrete queries and real load distributions, replacing JOINs with reconciled read models. For **graph**, model relationships when traversal is genuinely the primary need, and bound degree, depth, and access control. Across every model, **migrate or preserve the transactional and authorization invariants SQL once enforced**; use snapshot + CDC/outbox, version-aware apply, deletes/tombstones, shadow comparison, canaries, and planned rollback/failback. A migration succeeds only when **data is accurate, the application preserves its business contracts, performance/cost hit targets, and the system recovers cleanly from faults**.
