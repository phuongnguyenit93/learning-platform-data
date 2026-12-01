# Comparing Models, Indexes, Transactions, and Consistency Scope When Selecting NoSQL

## 1. Opening Problem: One Application, Four Different Questions

Suppose a Java development team needs to choose a storage system for a multi-tenant booking service. The data consists of:

```text
Customer
  id, tenantId, name, contactPreferences

Property
  id, tenantId, city, amenities, geoLocation

Booking
  id, tenantId, customerId, propertyId
  startDate, endDate, status, totalAmount

Availability
  propertyId, date, remainingUnits

Payment
  id, tenantId, bookingId, status
```

Critical queries:

1. View a booking by ID.
2. List a customer's bookings newest first.
3. Search properties by city, available dates, price range, and amenities.
4. Ensure **no overselling of available rooms** when multiple users book concurrently.
5. After payment succeeds, reading the booking back must show the updated status.
6. Full-text and map search with acceptable latency.
7. Run aggregate reports by region and month.

One person proposes a document database because the data has nested JSON. Another proposes wide-column because billions of bookings are expected. Another wants a graph database because Customer, Booking, and Property have relationships. Another picks a search engine because the search UI needs filtering and ranking.

**Every opinion has some merit, yet none is sufficient to make the decision.**

Choosing NoSQL requires examining four axes together:

- **Data model:** unit of storage, ownership, partition/shard key, relationships, and denormalization level.
- **Indexes and queries:** which queries are supported efficiently, and which require scans, replication, or building read models.
- **Transactions and invariants:** which operations need atomicity/conditional writes, and whether scope is one document, one partition, or multiple shards.
- **Consistency scope:** what is guaranteed across client, key, partition, transaction, session, replica, region, and application after an ACK.

An engine that handles key lookups very well **does not necessarily** allow arbitrary filtering at low cost. An engine with transactions **does not mean** all its search/secondary index queries update instantaneously. A system with quorums **is not automatically linearizable for every operation**.

> **Select NoSQL by matching each query requirement and business invariant to a concrete mechanism, within the scope supported by the engine/version/deployment and measured under a representative workload.**

## 2. Learning Objectives

After this lesson, you should be able to:

1. Identify access patterns, latency/throughput limits, and data invariants before choosing a model.
2. Distinguish key-value, document, wide-column, graph, search, time-series, and vector stores by **actual query capability**.
3. Understand primary keys, composite/clustering keys, secondary indexes, inverted indexes, graph adjacency, and ANN/vector indexes.
4. Compare index costs across writes, storage, updates, maintenance, and distribution across shards/regions.
5. Distinguish **single-operation atomicity**, **multi-operation transactions**, **conditional writes**, **isolation**, and **durability**.
6. Describe consistency scope: single key/document, partition, multi-key, transaction, session, cluster, and cross-region.
7. Correctly interpret read-after-write, linearizable, causal, eventual, bounded-staleness, and quorum guarantees.
8. Build a list of non-negotiable requirements (*hard gates*) and a weighted *trade-off scorecard*.
9. Design experiments using Java 17, synthetic datasets, and verifiable operation histories.
10. Choose between a **single primary engine** and a **polyglot architecture** with read models/CDC, recognizing cross-system consistency costs.

## 3. Why Is "Which NoSQL Is Best?" an Underspecified Question?

A database does not exist in isolation from its workload. A more meaningful question is:

> "With 50 million bookings, 95% of queries by tenant and customer, 4% location search, 1% inventory updates, a zero-oversell rule, and p99 under 200 ms for critical operations, which model minimizes overall risk best?"

Five factors can change the answer:

| Factor | Example Impact |
|---|---|
| **Access patterns** | Lookup by ID differs from scanning an entire city |
| **Data shape** | Nested JSON, dense edge graphs, time series, or vectors |
| **Update patterns** | Append-only differs from frequent updates/deletes |
| **Invariants** | No double-selling rooms, no double-charging |
| **Deployment/SLO** | Single-region, multi-AZ, multi-region active-active, cost/latency |

Even two versions or deployments of the same product can differ in indexing, transactions, consistency, TTL, or quotas. A brand name is a **candidate**; actual capability is a **verification condition**.

## 4. Collecting the Access Pattern Inventory

An input table:

| ID | Operation | Filter/Sort | Expected Load | SLO | Correctness |
|---|---|---|---|---|---|
| Q1 | Get booking | `tenantId,bookingId` | 8,000/s | p99 ≤80 ms | Correct tenant, current data |
| Q2 | List bookings | `tenantId,customerId`, newest→oldest | 2,000/s | p99 ≤150 ms | Stable pagination |
| Q3 | Search properties | city, dates, price, amenities | 400/s | p99 ≤300 ms | Freshness ≤60s |
| Q4 | Reserve one unit | `propertyId,date` | 700/s | p99 ≤200 ms | No oversell |
| Q5 | Payment status | `bookingId` | 900/s | p99 ≤120 ms | Never falsely report paid |
| Q6 | Monthly report | time range, region group | 1/hour | a few minutes | Snapshot/report semantics |

**All figures are hypothetical for learning.** Real projects must derive query ratios, update frequencies, peak/cold workloads, data sizes, and growth from proper measurements.

### Questions to Ask for Each Operation

- Which **key** does it start from?
- Can the partition be bounded?
- Does it fetch one record, a range, top-K, or a traversal?
- Are there sorts, filters, joins, aggregates, or geo/FTS/vector predicates?
- Must results read the just-written state or can they be stale?
- How many records/partitions must be updated atomically?
- If a network timeout occurs after a write, how are duplicate effects prevented?
- Must tenant/security scope be enforced inside the index/query?

An index that looks fast on 10,000 records may not fit the cardinality, hotspots, and skew at 100 million records.

## 5. Classifying Requirements into Hard Gates and Preferences

Not all criteria can trade off against each other.

**Hard gate:** a candidate must satisfy it, or else it is rejected or requires adding another authority/component.

```text
G1: Reserve capacity must not oversell.
G2: Every query must enforce tenant isolation.
G3: Committed payment status must survive agreed failures.
G4: Recovery/cutover must meet regulatory and RPO rules.
```

**Preferences/trade-offs:** can be scored from empirical results:

```text
P1: p99 list-booking read latency
P2: search relevance / geo filtering
P3: write throughput and index cost
P4: operation simplicity / team familiarity
P5: total cost and portability
```

A candidate with half the p99 latency that **has no reliable way to prevent overselling** must not win via speed points.

### Decision Structure

```text
Business invariant / security / durability
                    |
                    v
            HARD-GATE FILTER
                    |
                    v
      Feasible candidate designs
                    |
                    v
    Benchmark + operational evidence
                    |
                    v
      Weighted trade-off analysis
                    |
                    v
       Design review and decision
```

A "candidate design" can consist of a database + outbox + search index + cache, not just a single standalone engine.

## 6. Data Modeling Is More Than JSON Formatting

Consider a booking:

```json
{
  "bookingId": "B1001",
  "tenantId": "T01",
  "customerId": "C007",
  "propertyId": "P003",
  "status": "CONFIRMED",
  "startDate": "2026-12-01",
  "endDate": "2026-12-03",
  "totalMinor": 450000
}
```

This is a JSON object, yet it can still be stored as:

- A `booking` document in a document database.
- An item with a partition key and sort key in a key-value/wide-column table.
- Multiple relational rows with constraints.
- A booking node + customer/property edges in a graph database.
- A search document in an inverted-index engine.
- Event history in an append-only log.

**The wire shape of data does not dictate the right storage model.** The choice comes from queries, update boundaries, partitioning, and required correctness.

## 7. Key-Value: Optimal When the Key Is Known

A key-value model:

```text
Key:
  BOOKING#T01#B1001

Value:
  {status,customerId,propertyId,dates,totalMinor,...}
```

### Strengths

- Direct key lookup is usually straightforward.
- Great for session state, configuration, hot entity lookups, caches, and key-based state machines.
- Can be distributed relatively cleanly via hashing/partitioning.
- Some systems support atomic/conditional mutations on a single key/item.

### Limitations

- Querying "all bookings for a customer, sorted by date" requires designing a **separate index or key space**.
- Arbitrary filters inside the JSON value are not automatically indexed.
- Range scans and cross-key transactions depend on the product.
- One hot key can cap throughput regardless of how many nodes the cluster has.

### When to Choose

Suitable when most of the workload is `get/put/delete/CAS by known key` and secondary queries have well-defined models.

### When Insufficient

If the product must let users combine arbitrary filters freely, pure key-value can lead to many copied tables/indexes that are hard to sync and costly to update.

## 8. Document: Aggregates and Nested Fields

Example:

```json
{
  "_id": "B1001",
  "tenantId": "T01",
  "customer": {
    "id": "C007",
    "nameSnapshot": "Synthetic User"
  },
  "property": {
    "id": "P003",
    "nameSnapshot": "Apartment Demo"
  },
  "items": [
    {"date": "2026-12-01", "units": 1},
    {"date": "2026-12-02", "units": 1}
  ],
  "status": "CONFIRMED"
}
```

### Strengths

- Represents a natural aggregate for a booking along with embedded items.
- Reading the whole aggregate needs no multi-table joins.
- Some engines allow atomic single-document updates and indexes on nested fields/arrays.
- Schemas can evolve more flexibly when payloads vary.

### Limitations

- Embedded customer data can go stale when profiles change.
- Large arrays can bloat documents, make updates expensive, or hit item-size limits.
- Updating multiple documents/shards requires transactions or alternative workflows.
- Secondary indexes incur write amplification, cardinality impacts, and multikey/array limits.

### Aggregate Boundary Modeling

If a booking transitions state alongside all its line items and rules require atomicity, keeping them in one document simplifies the design. However, **inventory shared across many bookings** cannot be safely stuffed into each booking assuming independent updates preserve the invariant.

## 9. Wide-Column: Partition Key and Clustering Order

A table partitioned by tenant and customer:

```sql
CREATE TABLE bookings_by_customer (
    tenant_id text,
    customer_id text,
    created_at timestamp,
    booking_id text,
    status text,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, customer_id),
        created_at, booking_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    booking_id DESC
);
```

This is an illustrative CQL model; syntax support/limits depend on version.

### Strengths

- Query Q2 by partition key and clustering order has a clear read path.
- Multiple query-specific tables can be designed to avoid fan-out.
- Well suited for large datasets, known access patterns, and write-heavy workloads.

### Limitations

- Supporting `get booking by ID` may require a separate `bookings_by_id` table.
- A very large customer can create an oversized/hot partition; bucketing/splitting is needed.
- Denormalized representations must be maintained on updates/deletes.
- Arbitrary cross-partition filtering can be expensive or unsuitable.
- Atomicity/transaction semantics differ from document or SQL databases, depending on the engine.

### Rule

Design **partition keys from queries** and verify cardinality, skew, query latency, and partition size; never pick wide-column merely because of "lots of data".

## 10. Graph: Querying by Relationships and Paths

Model:

```text
(Customer C007)
      |
      | MADE
      v
(Booking B1001) --FOR--> (Property P003)
      |
      +--PAID_BY--> (Payment M004)
```

### Strengths

- Multi-step traversals and complex relationship patterns.
- Fraud networks, path-based recommendations, access graphs, social relationships.
- Models edges with explicit properties and identities.
- Some graph engines provide ACID transactions within supported scopes.

### Limitations

- Not every graph DB is as optimized for time-series aggregates or full-text/vector search as specialized engines.
- High-degree nodes or deep traversals can generate massive fan-out.
- Cross-partition graph traversals and distributed transactions depend on implementation.
- Denormalized query/report projections may still be needed.

### Do Not Infer "Has Relationships" Means "Must Use Graph"

Nearly all applications have relationships between entities. Graphs provide an advantage when **depth/link-pattern traversal** is central to the workload, not merely because foreign keys exist.

## 11. Search Engine: Inverted Index, Relevance, and Geo

A search document:

```json
{
  "propertyId": "P003",
  "tenantId": "T01",
  "city": "Da Nang",
  "title": "Synthetic Apartment",
  "amenities": ["wifi", "parking"],
  "priceMinor": 225000,
  "location": {"lat": 16.06, "lon": 108.22},
  "sourceRevision": 42
}
```

### Strengths

- Full-text search, text analyzers, relevance scoring.
- Multi-field filtering, facets/aggregations, and geo queries.
- Search indexes are typically optimized for top-K retrieval, not just key lookups.

### Limitations

- Index refresh/CDC lag means search can be stale after source writes.
- Bulk index APIs typically return per-item results rather than acting as an all-or-nothing transaction.
- The search index is **derived data** when another store is the authority.
- Updates/deletes, mapping changes, and index rebuilds carry real costs.

### Common Choice

If the booking source must guarantee zero overselling, a search engine usually fits best as a **search read model**, not by default as the sole authority for inventory invariants.

## 12. Time-Series and Vector: Two Specialized Models

### Time-Series

```text
key:   device/property/metric
time:  eventTime
value: temperature, requests, occupancy, price
```

Primary requirements: time-ordered ingestion, retention/TTL, downsampling, window aggregations, late events. **Transaction scope and consistency for historical updates** must be verified; append optimization does not imply arbitrary relational update support.

### Vector/ANN

```text
documentId -> embedding [0.12, -0.31, ...]
query vector -> approximate nearest neighbors
```

Criteria: embedding model/version, dimensionality, recall@k, latency, metadata filters, index build/refresh, delete propagation. **ANN recall** is an independent quality axis: approximate nearest neighbors do not match exact queries for every vector.

### Can Be Combined

A product may use document/SQL as authority, search for full-text/geo, and a vector index for semantic discovery. Then **sync pipelines and data freshness** become part of the decision, not a minor side cost.

## 13. Conceptual Comparison Table of Models

| Model | Typical Query Path | Strengths | Mandatory Verification Questions |
|---|---|---|---|
| Key-value | By known key | Simplicity, direct lookup | Secondary queries and atomic scope? |
| Document | By ID, indexed fields, nested JSON | Aggregates, schema flexibility | Multikey indexes, multi-doc transactions? |
| Wide-column | Partition key + clustering range | Predictable high-scale queries | Hot partitions, duplicate tables? |
| Graph | Path/traversal/relationship | Multi-hop relationships | Traversal partitioning, transaction scope? |
| Search | Full-text/filters/geo/top-K | Ranking and search facets | Refresh lag, source-of-truth? |
| Time-series | By entity + time window | Ingest, retention, rollups | Late corrections, cardinality? |
| Vector | Similarity + metadata filter | Semantic retrieval | Recall, filter correctness, freshness? |

These are **typically suited workloads**, not a allow/deny list. A modern engine may support multiple index types and APIs; examine **maturity, limits, deployment, and measured workload**, never pick solely on a "multi-model" label.

## 14. Model Decisions Must Include Physical Access Paths

An operation:

```text
List bookings for customer C007, newest first, page size 20.
```

Several ways to implement it:

**Model A — Document DB secondary index**

```text
Bookings collection
  index: (tenantId, customerId, createdAt DESC, bookingId DESC)
  |
  v
Fetch 20 matching documents
```

**Model B — Wide-column query table**

```text
bookings_by_customer partition (T01,C007)
  clustering key (createdAt DESC, bookingId DESC)
  |
  v
Read first 20 clustering rows
```

**Model C — Key-value read model**

```text
CUSTOMER_BOOKINGS#T01#C007
  -> list of booking IDs with sort metadata
  -> batch-get individual booking values
```

All three can satisfy Q2, yet:

- A increases index maintenance cost whenever bookings change.
- B may duplicate state across tables.
- C requires list-maintenance logic, size bounds, and ordering.

Evaluation cannot stop at "there is a way to query it." Measure **read cost, write amplification, failure windows, pagination stability, and consistency conditions**.

## 15. Primary Key: Mandatory Condition for Exact Identity

A single key:

```text
bookingId = B1001
```

In a multi-tenant system, a complete key may be:

```text
tenantId + bookingId = (T01,B1001)
```

### Questions to Ask

- Is uniqueness global or per-tenant?
- Are IDs generated by a trusted authority?
- What is the hash/partition key?
- Does the key support range scans/sorting?
- Can entity delete/recreate reuse an ID and reset versions?

### Tenant Isolation

If lookups by `bookingId` omit tenant scope in routing/queries/authorization, there is a risk of accidentally reading another tenant's booking. A well-designed key **supports** scoping, yet never replaces authz policies checking identity and permissions.

### Do Not Assume a Field Named `id` Is Globally Unique

Unique constraints and shard keys can interact depending on the engine. If business rules require globally unique emails or booking numbers, check the **actual scope of the constraint** and key-change workflows.

## 16. Composite Indexes and Sort/Filter Rules

Suppose Q2:

```sql
SELECT * FROM bookings
WHERE tenantId = ?
  AND customerId = ?
  AND status = ?
ORDER BY createdAt DESC, bookingId DESC
LIMIT 20;
```

Candidate index one:

```text
(tenantId, customerId, status, createdAt DESC, bookingId DESC)
```

Another candidate index:

```text
(tenantId, customerId, createdAt DESC, bookingId DESC)
```

### Trade-off

The first index helps queries with a `status` equality predicate. Yet if most queries **do not filter by status**, sort/range efficiency can change depending on the engine's left-prefix/planner capabilities.

The second index serves all bookings for a customer, though status filtering may still have to filter after scanning matching records.

**Column order, sort direction, cardinality, and predicate type have real impact**, not merely whether a field appears in an index.

### Portability Limits

Rules for left-prefix, multikey, skip scan, covering, and index intersection vary across MongoDB, other document DBs, SQL, and search engines. Never take one planner's rule and extrapolate it to all NoSQL engines.

## 17. Index Selectivity and Cardinality

Suppose:

```text
total bookings = 100,000,000
tenant T01     =  10,000,000
status PAID    =  60,000,000
customer C007  =         30
```

An index on `status` alone has low selectivity for `PAID`. An index with `tenantId+customerId` narrows results down to a few dozen records.

### Yet Do Not Look Only at Averages

A "super customer" with 500,000 bookings can make an index/partition hot. A popular city holding 70% of properties creates load skew.

Required statistics:

- Distinct values/cardinality.
- Top-K hot keys and distribution tail.
- Records per tenant, customer, and partition.
- Query selectivity at peak.
- Sort/limit behavior.
- Rows scanned vs rows returned.
- Memory/disk cache hit rates.

### Predicate Pushdown

If a query filters after fetching 1 million records, latency and cost look completely different from index pushdown returning 20 rows. Inspect the engine's execution plan/explain or scan/read-unit metrics.

## 18. Secondary Indexes Are Not "Free Tables"

A write changing `status`, `price`, and `city` can require updating multiple indexes:

```text
Application write booking
   |
   +--> primary document/item
   +--> customer+date index
   +--> tenant+status index
   +--> search projection
   +--> analytics CDC event
```

Costs may include:

- Write amplification.
- Storage for index entries.
- Index builds/rebuilds.
- Compaction/merge/refresh.
- Network and cross-AZ replication.
- CDC processing, retries, and duplicate events.
- Additional consistency boundaries to monitor.

### Simple Estimation

If each logical write generates \(I\) index mutations on average and \(P\) projection updates:

\[
W_{\mathrm{physical}}\approx
W_{\mathrm{logical}}\times(1+I+P)
\]

This is only a **conceptual model**; one index mutation may involve multiple physical writes/replicas, while systems may batch/compact. Do not use this formula as an exact IOPS forecast without benchmarking.

## 19. Covering Indexes, Projections, and Extra Record Reads

A query only needs:

```text
bookingId, createdAt, status
```

If the index already holds all required fields, the planner can avoid fetching the base document in engines supporting **covering/index-only queries**.

However:

- Included/stored fields increase index size.
- Covering indexes containing sensitive fields require matching access controls.
- Certain conditional updates may not yet be visible in asynchronous indexes.
- Returning the right fields from a stale version can still violate RYW.

### Benchmark

Compare:

1. No secondary index.
2. Composite index with sort fields.
3. Covering index/primary-key read model.

Measure p50/p95/p99, entries scanned, bytes returned, storage footprint, and update throughput. Only add indexes when benefits to **real queries and SLOs** justify the cost.

## 20. GSI, Local Secondary Indexes, and Global Indexes: The Word "Index" Is Not Enough

Two indexes both supporting email lookups can differ in:

- Synchronous vs asynchronous updates relative to the source write?
- Does the index live on the same partition/leader?
- Can strong read concerns be applied on the index?
- What is observed when building an index during live writes?
- Can it return old state or missing records after an ACK?

### DynamoDB Example

Strongly consistent reads on a base table/LSI where supported do not mean a **GSI** supports strongly consistent reads. GSIs are updated asynchronously and do not support the base table's strong-read option.

### Elasticsearch Example

The Index API may ACK while search queries do not yet see the update before refresh. That is **search visibility semantics**, distinct from a document GET by ID.

### Lesson

An index is a **read path with its own consistency contract**. When proposing an index to serve a query, also specify **freshness and rollback/repair behavior**.

## 21. Inverted Indexes, Analyzers, and Search Quality

For property search:

```text
Query: "apartment near beach with parking"
```

An exact-keyword index and an inverted text index with analyzers/stemming/synonyms have different semantics:

- Keyword filters return exact token/value matches.
- Full-text search analyzes words and scores relevance.
- Geo filters and polygon searches require appropriate geometry support.
- Synonym/analyzer changes may require reindexing.

### Do Not Silently Trade Off Correctness

A search engine returning the top 20 text matches while **missing the tenant filter** is a severe bug. A vector search returning semantically close results while omitting booked-room filters is also a business defect.

### Metrics to Measure

- Precision/recall/relevance on test queries.
- Filter correctness.
- Geo boundary correctness.
- p95/p99 with realistic sorts/facets.
- Indexing throughput and refresh lag.
- Cost of rebuild, alias cutover, and rollback.

## 22. ANN Vector Indexes and Metadata Filter Conditions

Suppose:

```text
Find 10 semantically similar properties
WHERE tenantId = T01
  AND city = Da Nang
  AND price <= budget
```

An ANN algorithm returns approximate top-K results. If the engine applies metadata filters **after** ANN rather than during candidate selection, results may contain fewer than K items or suffer poor recall under narrow filters.

### Must Clarify

- Pre-filter, post-filter, or in-traversal filtering?
- Approximation error and recall@k?
- Are newly updated vectors immediately search-visible?
- When do source deletes/TTLs propagate to the vector index?
- Can similarity scores across different model versions be compared directly?

### Engine Selection

Do not just score "has vector search = 1". Benchmark **hybrid filters + ANN recall + indexing freshness + operational cost** with synthetic/authorized data.

## 23. Graph Indexing and Traversal Fan-Out

Graph query:

```cypher
MATCH (c:Customer {id: $customerId})-[:MADE]->(b:Booking)
      -[:FOR]->(p:Property)
WHERE p.city = $city
RETURN b, p
LIMIT 20
```

A starting index on `Customer(id)` locates the starting node, yet traversal thereafter depends on:

- Customer degree.
- Number of edges per hop.
- Filter pushdown.
- Cross-partition/network hops.
- Graph engine planner and traversal depth.

### Anti-Pattern

A graph with 1 billion edges where every query is merely `get booking by ID` fails to leverage graph strengths. Conversely, 8-hop relational/document joins over a massive fraud graph can be complex or expensive.

### Test

Benchmark traversal p95/p99 with **high-degree nodes and realistic path distributions**. Do not test only on a small, uniform-degree graph.

## 24. Hot Partitions and Shard Keys: Fast Indexes Are Not Enough

Suppose partitioning by `tenantId`:

```text
Tenant small 1..1000:  100 requests/s total
Tenant giant T_BIG:  9000 requests/s
```

A hot tenant can concentrate all load onto a single partition, even in a 100-node cluster.

### Options

- Composite partition key adding bucket/day/hash when access patterns allow.
- Isolate the hot tenant or hot entity.
- Place read replicas/caches for data permitted to be stale.
- Use write sharding/escrow quotas if the business invariant can be split.
- Tune the query/fan-out trade-off.

### Cost

Splitting partitions spreads writes, yet may turn queries into:

```text
List all bookings for tenant
  -> query 32 buckets in parallel
  -> merge/sort/deduplicate
``

Thus shard keys, indexes, and transaction scope **must be evaluated together**. A choice that boosts write throughput while breaking multi-bucket atomic updates may be unacceptable.

## 25. Pagination and Indexes Are Part of the Model

A query:

```text
List newest bookings for customer, page size 20
```

Deep offsets can be costly:

```text
OFFSET 5,000,000 LIMIT 20
```

Keyset/seek pagination needs a stable sort key and unique tie-breaker:

```text
createdAt DESC, bookingId DESC
```

### When Data Changes Continuously

Keyset pagination may still fail to produce a **consistent snapshot** if sources or sort keys mutate during reading. If business requirements demand exact exports/scans, you need snapshot/PIT or change-capture protocols.

### When an Index Is Insufficient

If sorting by a continuously changing computed score, page tokens or keysets can become unstable. Inspect snapshot search/pagination APIs and real query plans.

## 26. Index Lifecycle Cost

Indexes are not created once and forgotten:

```text
Plan -> Build -> Backfill -> Validate
     -> Serve reads -> Maintain writes
     -> Alter schema -> Rebuild/Retire
```

### Questions to Ask

1. Built online or with downtime?
2. How much disk headroom and write capacity are required?
3. Does the index build maintain a consistent snapshot alongside concurrent writes?
4. When versions/mappings change, is rebuild resumable?
5. Do data deletes/TTLs propagate to the index?
6. Do KMS/IAM/index repositories have independent scopes?
7. Does the query planner pick the right index or require hints/rewrites?
8. During index corruption/rebuild, does the app have a fallback?

"Has an index" does not prove Q3 meets its SLO during rolling migrations or disaster recovery.

## 27. Indexes Are Also Copies of Sensitive Data

A source document holds email, address, and geolocation. A search index may retain:

- Plaintext field values in stored source.
- Term/posting lists.
- Doc values.
- Tokenized fields.
- Vectors derived from content.
- Snapshots/repositories.

Just because the API omits the email field **does not prove the index artifact excludes email**.

### Evaluation Requirements

- Tenant scoping right at query/index time.
- Least privilege for index snapshots/exports.
- Encryption at rest/in transit and backup retention.
- Delete/consent propagation.
- No logging of raw query parameters/tokens or sensitive vector payloads.

Security is a hard gate before comparing speed.

## 28. Index Comparison Table

| Index Type | Suited For | Cost/Risk |
|---|---|---|
| Primary key/hash | Point lookup | Limited non-key filters |
| Composite ordered key | Equality prefix + range/sort | Requires matching query/key order |
| Secondary index | Non-primary field filters | Write/storage amplification |
| Covering index | Projections without base-record fetch | Large index, field security |
| GSI/asynchronous index | Multiple access-pattern lookups | Stale visibility, update lag |
| Inverted text index | Full-text/relevance | Analyzers/reindexing, near-real-time |
| Geo index | Spatial filters/nearby | Geometry precision, query cost |
| Graph adjacency/index | Traversals/relationships | High-degree fan-out |
| Time-series index | Entity/time windows | Hot ingest buckets, retention |
| ANN/vector index | Similarity search | Approximate recall, build/update cost |

Do not treat these names as default capabilities of every NoSQL engine. Record **engine/version/edition/config** per option and measure with the exact API you will use.

## 29. Transactions: The First Question Is Which Invariant Must Hold

A Booking and an Availability relate as:

```text
Availability(property=P003,date=2026-12-01,remaining=1)

Client A: reserve 1 unit.
Client B: reserve 1 unit.
```

If both read `remaining=1`, both write `remaining=0`, and both create confirmed bookings, the system can confirm **two bookings when only one room remained**.

Invariant:

\[
\forall(p,d),\quad
\mathrm{confirmedUnits}(p,d)
\le \mathrm{availableCapacity}(p,d)
\]

Database selection must answer:

- Can it perform an **atomic conditional decrement** on the authoritative key?
- Does a multi-night booking need atomic locking/decrementing across multiple days?
- If timeouts/partial failures occur mid-way, does the app preserve the invariant or compensate properly?
- Can an already-confirmed booking be read from a stale replica and confirmed again?

This is why **transactions must be evaluated alongside model/partition keys** rather than scoring "database supports transactions = 5/5" in isolation.

## 30. Single-Item Atomicity Differs from Multi-Item Transactions

Three tiers:

**A. Atomic single-key/item mutation**

```text
UPDATE inventory[P003,2026-12-01]
SET remaining = remaining - 1
IF remaining >= 1
```

A conditional update properly executed at the authority can prevent two clients from both claiming the last unit of **one record**.

**B. Multi-record transaction within one scope**

```text
Atomically:
  decrement inventory(day1)
  decrement inventory(day2)
  create booking B1001
``

Verify whether the engine supports transactions across the involved keys/partitions/collections.

**C. Multi-service workflow**

```text
Reserve inventory -> Create booking -> Charge provider -> Email
```

This is typically no longer a single database transaction. Payment providers and email sit across **different trust/system boundaries**, requiring idempotency, outbox, durable state machines, reconciliation, and compensation.

### The Word "Atomic" Must Always Carry a Scope

"Atomic update of one document" does not mean "atomic across all bookings in a shard"; "ACID transaction" does not automatically encompass a Kafka event or third-party payment effect.

## 31. ACID Is Four Properties, Not a Single Switch

| Property | Verification Question |
|---|---|
| **Atomicity** | Within what scope are all changes in the transaction applied all-or-nothing? |
| **Consistency** | How does the transaction preserve modeled invariants? |
| **Isolation** | How do concurrent transactions observe/interleave with each other? |
| **Durability** | After commit ACK, across which failures does data survive? |

### Two Misconceptions to Avoid

1. "ACID transactions" do not automatically protect every **business invariant** if application checks are flawed or constraints are unenforced.
2. "NoSQL has no transactions" is false at an industry level: many NoSQL engines offer transactions, yet **scope limits, isolation, quotas, latency, and deployment requirements** vary.

## 32. Isolation: Read Committed, Snapshot, and Serializable Are Not the Same

A transaction:

```text
T1 reads availability A and B.
T2 changes A.
T1 writes B based on old A.
``

Depending on isolation, T1 may observe a valid snapshot yet still cause **write skew** when an invariant spans multiple records.

### Phenomena

- **Dirty read:** reading uncommitted data that later rolls back.
- **Non-repeatable read:** reading the same item twice within one transaction and seeing changes.
- **Phantom:** re-running a predicate query returns added/removed rows due to concurrent transactions.
- **Lost update:** two writers update based on the same old state and one overwrites the other.
- **Write skew:** two transactions read the same state, write different records, and break a shared invariant.

Not all engines permit every phenomenon; read exact guarantees carefully.

### Snapshot Isolation Is Not Always Serializable

Example:

```text
Constraint: at least one doctor on call.
T1 reads A=on,B=on; writes A=off.
T2 reads A=on,B=on; writes B=off.
Both commit under a weakly conflicting snapshot protocol.
Result A=off,B=off violates invariant.
```

If business rules require a global constraint, use appropriate serialization/locking/conditional authority rather than just "enabling snapshot reads".

## 33. Transactions and Partition Keys Are Tightly Coupled

If availability for each property-date is one key:

```text
PK = (propertyId, date)
```

A three-night booking touches three keys:

```text
(P003, 2026-12-01)
(P003, 2026-12-02)
(P003, 2026-12-03)
```

In an engine with per-key/per-partition atomicity only, decrementing all three dates **is not automatically atomic**.

### Architectural Options

1. **Choose an engine supporting cross-key transactions** and prove latency/conflicts under load.
2. **Design an inventory aggregate per property/calendar** so one authoritative mutation checks all days, if size/hotspots allow.
3. **Reservation ledger/escrow quotas** distributing tokens and reconciling against business invariants.
4. **Saga/hold-confirm** with defined pending states, idempotency, expiry, and compensation.

### Trade-off

Packing all dates into one aggregate simplifies atomicity yet creates a **hot key**, item-size limits, and contention. Splitting dates across partitions helps throughput yet complicates multi-day invariants. **Model and transaction scope constrain each other.**

## 34. Conditional Writes (CAS) Are Often Worth More Than an External Lock

An optimistic concurrency flow:

```text
Read inventory version=8, remaining=1
Try update:
   remaining=0, version=9
   IF version=8 AND remaining>=1
``

Two clients both read version=8:

- One client updates successfully.
- The other receives condition-failed and must re-read/recompute or return sold-out.

### Condition

The conditional update must execute **atomically at the authoritative storage** via API. Code like:

```java
if (readRemaining() > 0) {
    writeRemaining(0);
}
```

is an **unprotected read-then-write** with a race condition; it is not CAS.

### Lock Leases Are Not Transactions

A distributed lock in another system can expire while a worker pauses, letting the stale worker still write to the DB. If relying on leases, you need a **fencing token** checked at the sink; otherwise conditional writes may be safer.

## 35. Idempotency Is Not the Same as Atomicity

A request:

```text
POST /bookings with Idempotency-Key=REQ-123
``

The server creates booking B1001, yet the response is lost. The client retries.

If the server only has an atomic insert for B1001 yet the retry generates B1002, **two bookings** can still be created.

### Ledger Design

```text
Idempotency ledger key: (tenantId,REQ-123)
Value: bookingId, requestHash, state, result
``

On retry:

- Same key + same payload → return prior outcome or pending status.
- Same key + different payload → reject with conflict.
- Unknown commit → reconcile authority; do not assume failure.

### Atomic Boundary

To avoid creating a booking without recording the idempotency claim, the ledger and business effect need an **atomic boundary** or a proven-safe protocol. Idempotency TTL must cover the full retry/reconciliation horizon.

### Do Not Casually Claim "Exactly Once"

Network delivery is often at-least-once. The practical goal is **one logical business effect** via deterministic keys, conditional mutations, inbox/outbox, or durable workflows.

## 36. Unique Constraints per Tenant, Shard, and Cluster

Example requirement:

```text
Within each tenant, bookingReference must be unique.
```

A unique index on `bookingReference` enforced only within one partition/shard scope may **fail to guarantee tenant-wide uniqueness** when a tenant spans multiple partitions.

### Questions to Ask

- Which keyset is uniqueness enforced over?
- Does the unique index support that sharded collection/table/region mode?
- What are null/missing/collation/case-insensitive semantics?
- Can email or bookingReference be updated?
- Under cross-region active-active, if two regions claim the same value, how are conflicts resolved?

### Guard/Registry Pattern

An authority with a conditional key:

```text
UNIQUE#T01#normalized-reference-R123 -> bookingId B1001
``

Claim before confirming the booking; keep claim and booking state consistent via transaction/workflow. Yet **if the registry and booking live in two systems**, dual-write failure windows remain and require outbox/saga/reconciliation.

### Unique Indexes Do Not Replace Schema Normalization

`"ABC"`, `"abc"`, Unicode normalization, and whitespace can create business duplicates with different binary keys. Define canonical business identity clearly and test collisions.

## 37. Transactions and Secondary Indexes Can Become Visible at Different Times

A transaction commits:

```text
Booking B1001 status=CONFIRMED
Index by customer updated async
Search index updated via CDC
```

The core transaction may be atomic over authoritative records, yet:

- A global secondary index in a service may have propagation lag.
- The search projection has not refreshed yet.
- Cache still holds an older version.
- Analytics only has an end-of-day snapshot.

These are **separate consistency boundaries**. Never say "the transaction committed so every query on every index sees it immediately."

### User-Facing RYW

If a user who just confirmed a booking needs to see it in `My bookings`, the read path must be fresh enough: source query/causal context/versioned index or pending UX. An eventual projection can still serve public search if business rules permit.

## 38. Multi-Shard Transactions and the Cost of Coordination

A multi-shard transaction may require:

```text
Coordinator
   |
   +-- Prepare shard A
   +-- Prepare shard B
   +-- Commit decision
   +-- Apply and acknowledge
```

Systems use varying consensus/2PC/transaction protocols; the diagram merely illustrates **multi-party coordination**.

### Costs

- Multiple network round trips.
- Conflict/lock contention.
- Coordinator recovery and transaction timeouts.
- Latency impact when one shard/zone degrades.
- Limits on item count, shards, bytes, and duration.
- Index/CDC interactions and abort/retry overhead.

### Note

Having a "transactions" option does not make cost equal to single-node SQL. Benchmark **p99 transaction commit under contention and AZ failure**, not just a 2-record demo.

## 39. Sagas Do Not Create an Atomic Workflow Commit

For booking/payment:

```text
RESERVE_INVENTORY
      |
      v
CREATE_BOOKING_PENDING
      |
      v
PAYMENT_AUTHORIZE
      |
      v
CONFIRM_BOOKING
``

If payment fails:

```text
RELEASE_RESERVATION
MARK_BOOKING_FAILED
``

### Must Verify

- Each step has durable state and an idempotency key.
- Compensation itself can fail; who retries/reconciles?
- Some side effects cannot truly be "undone" (emails, settled bank transfers).
- Third parties have idempotency/unknown-outcome semantics.
- Holds have TTL/expiration protocols that avoid double releases.

A saga provides **eventual workflow consistency**, not system-wide ACID transactions. It works if the business accepts pending states and handles these failure modes.

## 40. Outbox: Transaction Across Data and Events

Example: updating a booking and needing to emit an event:

```text
DB transaction:
  update Booking B1001 -> CONFIRMED
  append Outbox Event E777

Commit
  |
  v
Outbox relay -> broker -> search/notifications
``

If the DB supports an atomic boundary for the booking + outbox record, this avoids committing the booking without durably recording the event intent.

### Still Needed

- Relay replays idempotently after crashes.
- Consumers apply deduplication/conditional version checks.
- Unknown publish outcomes and broker retries handled.
- Offsets/checkpoints never advance past unpersisted sink effects.
- Minimal event schema avoiding unnecessary PII.

### Do Not Call the Relay End-to-End Exactly-Once

The relay can send the same event twice if the broker ACK is lost. The invariant requires **idempotent consumer effects**, not merely "we used the outbox pattern."

## 41. Durability and Consistency Are Not on the Same Axis

A write may be:

- ACKed by the primary and immediately visible on the primary, yet not durably replicated.
- Majority-ACKed, yet an eventual read on another replica still misses it (depending on protocol/session).
- Durably recovered after failover while the search index still lags.

**Durability:** can a committed write be lost during crash/failover?

**Visibility/consistency:** which version does a read observe, and in what order?

**Availability:** within what deadline does the operation complete?

All three axes need separate criteria.

## 42. Do Not Read Only "ACID Support" Marketing

Transaction checklist:

1. Applies to **one key/document, one partition, one shard, multiple shards, multiple collections/tables**, or region-wide?
2. Exact isolation level provided?
3. Handling of transaction retries/unknown commit outcomes?
4. Is conditional mutation/CAS enforced in storage?
5. Which journal/replica/quorum backs write ACKs?
6. Limits on transaction duration, items, size, fan-out, and throughput?
7. If a leader/zone fails, how is the commit decision recovered?
8. Do read indexes/caches/CDC observe the same atomic transaction?
9. Are transactions multi-region or local-region only?
10. What are transaction latency/cost under concurrent contention?

Verify against the **specific API and deployment version**, not a feature checkbox.

## 43. Transactions Do Not Replace Business Invariant Testing

An illustrative test:

```text
Initial remainingUnits=1

Run 100 concurrent reserve attempts for same
property/date, each with distinct request ID.

Expected:
  successful reservations <=1
  final remainingUnits>=0
  no duplicate reservation per idempotency key
  failure/timeout outcomes reconciled
```

This tests a **hot key**, ideal for exposing races. Test next:

- Multiple nights (multi-key).
- Partial transaction failures.
- Primary failover between prepare and commit.
- Client timeout after commit.
- Retries with the same key.
- Cross-region route changes.

Running tests sequentially may miss races between two writers reading the same state.

## 44. When Is an Entity-Level Transaction Sufficient?

A good-fit example:

```text
Atomic update inside Booking document:
  status=PENDING -> CONFIRMED
  confirmTime=...
  paymentReference=...
  revision=12
  IF previousStatus=PENDING
```

If all fields reside in **one aggregate** and invariants are internal, single-document/key conditional mutation may suffice without multi-shard transactions.

However, if the same transaction must decrement Availability across multiple dates and create a Payment ledger entry, a single aggregate boundary may not cover it. Revisit the model/authority/workflow then.

### Do Not Turn One Document into "The Whole System in One Record"

Stuffing millions of bookings, calendar slots, and financial ledgers into one huge document for atomicity hits size limits, creates hot keys, and hinders migration. Balance **aggregate size, contention, query access, and invariant scope**.

## 45. Comparison of Invariant Enforcement Mechanisms

| Invariant | Reasonable Scope | Candidate Mechanism | Test |
|---|---|---|---|
| Valid status transition | Single booking | CAS / conditional update | Concurrent double-confirm |
| Unique booking reference/tenant | Tenant scope | Unique index/registry authority | Concurrent same reference |
| No oversell on one date | Inventory key | Atomic conditional decrement | 100 concurrent reservations |
| No oversell across three dates | Multi-key / aggregate | Multi-key transaction, escrow, saga | Partial reservation/failure |
| Payment exactly one logical charge | Workflow + provider | Idempotency ledger/provider key | Timeout after provider commit |
| Booking event not lost | Booking+outbox boundary | Atomic outbox intent | Crash after DB commit |
| Search does not resurrect deleted booking | Source+projection | Revision/tombstone guard | CDC reorder and retry |
| No cross-tenant reads | End-to-end authorization | Tenant key/query scope + authz | Adversarial cross-tenant requests |

Only after the design protects **every invariant** should you move on to scoring performance/cost. Having "transactions" that fail to cover the right invariant is not a solution.

## 46. Consistency Scope: "Strong" Does Not Stand Alone

A useful claim must state:

```text
Operation:
  Read booking B1001 by primary key

Scope:
  One item in region R1

Write:
  Conditional update ACK with specified write concern

Read:
  Strongly consistent mode supported by base table

Guarantee:
  Observes latest committed value under documented conditions
```

Never write:

```text
Database X is strongly consistent everywhere.
```

Because the same product can have:

- Strong reads on primary keys yet eventual reads on GSIs.
- Atomic single items yet non-atomic bulk imports.
- Causal sessions within one region yet async replication across regions.
- Snapshot-consistent transaction reads yet search index refreshes after commit.

### Scope Dimensions

| Dimension | Example |
|---|---|
| Data unit | Key, document, partition, collection, multi-key |
| Operation type | GetItem, Query, transaction, Scan, Search, CDC |
| Client | Single operation, single session, multiple clients |
| Space | Node, AZ, region, cross-region |
| Time | After ACK, after refresh, after replica catch-up |
| Failure | Node crash, network partition, failover, restore |

A NoSQL evaluation missing these dimensions risks comparing **two completely different things under the single word "consistency"**.

## 47. Linearizable Reads/Writes on a Single Object

For an object with linearizable reads/writes, every operation appears to take effect at a single point between invocation and response, respecting real-time precedence.

```text
Client A:
  WRITE X=11 ----- ACK

Client B:
                        READ X -> 10
``

If the read begins after the write ACK and no valid concurrent later write occurred, reading X=10 **violates linearizability** for this object.

### Scope to Specify

- Single object or multiple objects?
- Single-region primary/leader or distributed quorum?
- Transactional read or ordinary read?
- Was a stale transaction snapshot/PIT opened before the write?
- Does the read use a special replica/index?

**Per-key linearizability** does not automatically give an atomic snapshot across two keys. Each key has its own valid order, yet reading A and B at two different instants can still yield an unexpected pair of values.

## 48. Serializable Transactions Differ from Linearizability

**Serializability** of transactions asks whether a concurrent history is equivalent to some serial ordering of those transactions.

**Strict serializability** adds the real-time constraint between non-overlapping transactions (analogous to linearizability for transaction objects).

### An Example

```text
T1: transfer 100 from A to B.
T2: read A and B.
``

A serializable outcome must match T2 running either before or after T1, never observing "A debited while B not yet credited" under the transactional model.

### Why Does It Differ from Read-Your-Writes?

RYW only requires a session to see its own writes (or newer states). It does not guarantee the validity of a concurrent multi-key transaction history.

Therefore the scorecard should separate:

```text
single-key RYW
multi-key atomic visibility
serializable transaction histories
real-time read-after-commit
``

## 49. Monotonic Reads and Session Consistency

History:

```text
Session S:
  read booking rev11 from replica A
  reconnect / route to replica B
  read booking rev10
``

This violates **monotonic reads** if the contract applies across reconnects within the same logical session, even when S never wrote.

### RYW

```text
Session S:
  write booking rev12 -> ACK
  read booking rev11
``

This violates **read-your-writes** if required by the session guarantee.

### Causal Consistency

A causal session can carry operation timestamps/bookmarks/session tokens across reads/writes so readers wait for or route to a sufficiently fresh replica. However:

- A driver session object differs from a web login session.
- A new client/app pod does not automatically inherit context from an old pod.
- Tokens have specific lifecycles and scopes.
- A read may time out rather than return stale if no replica is fresh enough.

### Choosing in the Application

When a user updates their profile and reloads, RYW usually matters. When browsing a public catalog, eventual reads may suffice. Do not force every dashboard query through the strong-read path unnecessarily.

## 50. Causal Consistency and Causal Ordering

A flow:

```text
Service A writes booking rev12.
Service A publishes BookingConfirmed event carrying rev12.
Service B receives event.
Service B reads booking from replica rev11.
Service B creates ShippingTask based on rev11.
``

If Service B must act on the state that triggered the event, B needs a **causal read** of at least rev12, or an event carrying the full authorized state.

### How?

- Carry source revision/causal token in event metadata.
- Use read modes/sessions/bookmarks with matching guarantees.
- Enforce a minimum revision gate with bounded wait/fallback.
- Idempotent event processing.

### Causal Consistency Is Not a Total Order of All Writes

Two independent writers with no causal relationship may be observed in different orders within model bounds. Do not treat "causal" as "everything globally linearized".

## 51. Eventual Consistency and Convergence

In a system with async replicas:

```text
T0 leader has rev12, replica has rev11.
T1 leader write ACK.
T2 replica still rev11.
T3 replica catches up to rev12.
``

If the read API permits eventual data, T2 can be valid behavior. Yet the application must ask:

- What is the freshness SLO?
- During prolonged partitions, is there a staleness bound?
- How are conflicting versions reconciled?
- Does a user who just wrote bypass caches or route stronger?
- If a delete has security/privacy implications, are stale reads permitted?

### Eventual Does Not Guarantee a Fixed ETA

You cannot infer "eventual = surely within 1 second" unless the service provides a corresponding bound. When selecting, **measure the source-to-visible lag distribution**, separating normal operation from fault windows.

## 52. Quorums: Necessary Math, Not Sufficient Proof

With replication factor \(N\), read quorum \(R\), and write quorum \(W\), the condition:

\[
R+W>N
\]

shows intersection between read and write quorums in an ideal fixed replica-set model.

Example:

\[
N=3,\quad W=2,\quad R=2
\]

Any read quorum and write quorum overlap on at least one replica in the ideal model.

### Why Is This Insufficient to Infer Linearizability?

You must also examine:

- Do returned replicas hold the newest state per versioning rules?
- Concurrent conflicting writes and last-write-wins?
- Sloppy quorums/hinted handoff?
- Read repair, anti-entropy, and stale tombstones?
- Topology changes/reconfiguration?
- Session routing, write timeouts/unknown commits?
- Multi-DC `LOCAL_QUORUM` boundaries?

**Read documentation on the engine's exact consistency levels** rather than relying solely on this inequality as proof.

## 53. Network Partitions: Per-Operation Availability

A leader-based majority cluster:

```text
Zone A: one voter, reachable by client A
Network partition
Zones B+C: two voters, reachable by client B
```

If strong writes require a majority, side A **cannot commit majority writes on its own**. Options:

- Return controlled errors/timeouts.
- Permit stale reads if the API contract allows.
- Accept durable pending intents if a separate authority/protocol is designed.

### Choices Must Be Explicit

| Operation | Desired Behavior in Minority | Guarantee |
|---|---|---|
| Catalog read | May serve bounded stale data | Freshness policy |
| Confirm booking | Reject if invariant cannot hold | No oversell |
| Profile update | Temporarily unavailable or valid queue | RYW/durability contract |
| Payment capture | Never retry blindly | Idempotency/reconciliation |

Never label a database "CP" or "AP" for the **whole product** and ignore that the same cluster offers different read modes and operations.

## 54. Single-Region Scope Differs from Multi-Region

A local strong read in Region R2 only reflects **state committed within R2's authority scope**; it does not automatically guarantee a write in R1 has replicated to R2.

```text
R1: write rev11 -> ACK
  |
  +-- async replicate (lag) --> R2: rev10

Client failover to R2 -> local strong read rev10
``

### Questions

- What is RPO if R1 fails?
- Does an R1 ACK require cross-region durable commit?
- Does R2 receive causal/session context from R1?
- Conflict resolution between two active-active writers?
- Regional read preferences/session guarantees?
- Do data sovereignty/egress and KMS keys permit multi-region replication?

### Do Not Apply One Consistency Label to All Service Modes

A single managed product can offer multiple global-table/multi-region consistency options with distinct semantics. Evaluate each mode separately and record version/edition/deployment.

## 55. Indexes and Consistency Can Have Different Boundaries

An application:

```text
Source booking write rev12 committed
  |
  +-- primary-key Get -> rev12
  +-- customer GSI Query -> rev11
  +-- search index -> rev10
  +-- cache -> rev9
``

A good conclusion:

> "Core booking updates meet committed consistency on the authoritative path. Read models via GSI, search, and cache have separate freshness bounds; user-facing endpoint Q2 currently does not preserve RYW across routing."

Avoid concluding:

> "The database is inconsistent."

Because the latter fails to identify **which layer returned stale data, in which mode, and within what scope**.

## 56. Read-After-Write Differs from Reading Within the Same Transaction Snapshot

A transaction reads from a snapshot started at T0; an external writer commits at T1. A read at T2 inside the older transaction may still return T0's value per snapshot semantics.

```text
T0 Read transaction starts, pins snapshot rev10.
T1 Another session writes rev11 and commits.
T2 Snapshot transaction reads -> rev10.
``

This may be **correct snapshot behavior**; do not apply an external fresh-read RYW assertion here.

### When Testing

Record transaction start time, snapshot boundary, and read concern. If the app keeps transactions open too long or reuses snapshots unintentionally, that is a connection/transaction lifecycle design issue.

## 57. Consistency on Graph, Search, and Vector Can Differ from Core KV

Graph:

- Node/relationship updates have specific transaction semantics.
- Causal bookmarks may require followers to catch up.
- Multi-hop traversals need snapshot/transaction isolation checks.

Search:

- Ingest ACK does not guarantee immediate search visibility.
- Refresh/PIT may govern the observed version.
- Bulk operations have item-level failures.

Vector:

- Document metadata ingestion and ANN index updates may not be synchronous.
- ANN may not return the exact nearest neighbor even when fully indexed (approximation).
- Filters/tenant policies must apply accurately despite approximate retrieval.

**Query correctness** includes visibility, ranking/relevance, and traversal invariants, not just "the record exists in storage".

## 58. Checkpoints and CDC Are a Separate Consistency Layer

In a source + search projection architecture:

```text
Source commit position C12
      |
      v
CDC connector checkpoint C10
      |
      v
Broker published C10
      |
      v
Sink applied C9
      |
      v
Search-visible C8
``

These positions have different semantics; you cannot see `broker_lag=0` and declare search sees C12.

### Must Model

1. Gap-free source snapshot + CDC boundary.
2. Duplicate-safe replay and per-entity ordering.
3. Sink apply with revision/tombstone guards.
4. Query visibility checkpoints/freshness.
5. Recovery when connector log tokens/retention expire.

### Cost

A second read model adds a **new consistency contract and runbook**. If Q3 targets 30-second max freshness, the team must operate and measure that SLA.

## 59. Consistency vs Availability vs Latency: Do Not Pick Only One Axis

A strong read may **wait for quorum/follower catch-up**; data safety holds, yet p99 rises or operations time out.

```text
Weak read:
  p99 30ms, occasionally rev10

Strong/causal read:
  p99 150ms, no stale success observed
  during fault: 5% read timeouts
``

These numbers are illustrative only, not benchmarks of any engine.

### Report Three Metrics Separately

| Axis | How Measured |
|---|---|
| Correctness | Any stale/invalid/duplicate effects per contract? |
| Availability | Fraction of logical operations completing within deadline? |
| Latency/cost | p95/p99, throughput, resources, and operating cost |

A change that drives stale rate to 0 while spiking read timeouts is not yet a successful solution if the app must respond within deadline.

## 60. Comparison of Consistency Levels and Scopes

| Guarantee | Usually Guarantees | Does Not Automatically Guarantee |
|---|---|---|
| Eventual read | May return older version then converge | Immediate RYW |
| Bounded stale | Bounds lag per contract | Atomic multi-key transactions |
| RYW/session | Session sees its own writes | Immediate visibility to other clients |
| Monotonic reads | No regression within session scope | Conflict-free concurrent writes |
| Causal | Respects causal order | Total order across independent writes |
| Linearizable key | Real-time freshness on one object | Atomic snapshot across multiple objects |
| Snapshot transaction | Consistent snapshot for tx scope | Serializability of all histories |
| Serializable transactions | History equivalent to some serial order | Real-time order unless strict |
| Strict serializable | Serializable + real-time semantics | Global scope outside tx coverage |

No single row answers every need. Bind each guarantee to **actual operations and scope** before comparing products.

## 61. Write ACK Path, Read Mode, and Failure Model Must Be Paired

A matrix:

| Write | Read | Verification |
|---|---|---|
| Local ACK | Same primary read | Same-node visibility; does not prove durability |
| Majority ACK | Same causal session secondary read | Session RYW when conditions hold |
| Majority ACK | New session eventual replica | May be stale if context not transferred |
| Conditional single-key write | Strong get by key | Check invariant and post-ACK visibility |
| Transaction commit | Read from async search index | Source commit differs from index refresh |
| Cross-region async write | Other-region read | RPO/replication lag; no automatic global RYW |

### Crash Windows

If a write times out after server commit, the client has an unknown outcome. Do not treat that outcome as a **confirmed ACK** in a consistency checker, nor retry a non-idempotent command with a new ID.

## 62. Security Standards Are Part of the Consistency Contract

A system reading the latest data yet returning it to the **wrong tenant** still fails critically. A cache returning an "ADMIN" role after permissions were revoked can be a security violation even if the rest of the app tolerates a stale catalog.

### Hard Gates

- Tenant isolation across authorization, key, query, and index boundaries.
- No stale allows beyond revocation policy.
- Data deletions/TTLs/consent must propagate to relevant projections.
- Audits of sensitive reads/exports.
- Encryption/KMS/backups/restores within permitted regions.

**Choosing a datastore and consistency mode must factor in the consequence of stale reads**, not merely staleness frequency.

## 63. MongoDB: Document Aggregates, Compound Indexes, and Multi-Document Transactions

### A Candidate Model

```javascript
db.bookings.insertOne({
  _id: "B1001",
  tenantId: "T01",
  customerId: "C007",
  propertyId: "P003",
  createdAt: ISODate("2026-11-14T09:00:00Z"),
  status: "PENDING",
  sourceRevision: 1
});

db.bookings.createIndex({
  tenantId: 1,
  customerId: 1,
  createdAt: -1,
  _id: -1
});
```

These are illustrative MongoDB shell operations; deployment/sharding/index compatibility must be verified before real use.

### Four-Axis Evaluation

**Model:** documents fit booking aggregates with small, bounded nested line items. If shared inventory across customers lives in separate documents, cross-document invariants still exist.

**Indexes:** compound/multikey/partial/TTL/text/geo and other index features vary by version/deployment. Q2 indexes require checking planner, sort, and tenant scope.

**Transactions:** atomic single-document updates; multi-document transactions exist in supported topologies/versions, yet concurrency/conflicts/transaction duration/commit costs must be measured.

**Consistency:** read preference, write concern, read concern, and causal sessions have distinct effects. A majority write does not automatically make an arbitrary eventual secondary read observe the new version.

### Decisive Tests

- 100 concurrent inventory reservations with CAS or appropriate transactions.
- Q2 compound index explain under a large tenant.
- Majority ACK followed by primary stepdown; verify RPO/RYW.
- Secondary reads inside vs outside causal sessions.
- Change Streams → search index freshness and replay.

### When to Choose

When aggregate/document queries dominate, indexes fit, and transactions uphold invariants at acceptable cost.

### When to Be Cautious

Do not pack all bookings into one giant tenant document; do not assume multi-shard transactions cost the same as single-document updates; do not route security-critical reads to eventual replicas just to offload the primary.

## 64. DynamoDB: Access-Pattern-First, Primary Keys/GSIs, and Conditional Writes

A single-table concept:

```text
PK = TENANT#T01#CUSTOMER#C007
SK = BOOKING#2026-11-14T09:00:00Z#B1001

Secondary access:
  GSI_PK = BOOKING#B1001
  GSI_SK = TENANT#T01
``

This is purely a **model illustration**, not a recommendation to skip tenant authorization or rely on GSIs for every lookup.

### Four Axes

**Model:** key-value/document items, strong query performance given known partition/sort keys; requires access-pattern design and hot-partition limits.

**Indexes:** GSIs/LSIs have limits and consistency semantics different from the base table. GSIs update asynchronously; strong reads on base table/LSI do not make GSIs strong.

**Transactions:** conditional writes and transactional APIs for item sets within the same account/region and supported scopes/limits. `BatchWriteItem` **is not a transaction** and may return unprocessed items.

**Consistency:** eventual/strong reads within supported scopes. Cross-region/global tables have specific replication/consistency modes; do not assume global transactions or global strong consistency.

### Decisive Tests

- Tenant/customer query Q2 via partition key.
- Conditional inventory decrement, verifying zero oversell.
- Multi-day booking transactions under contention/cost.
- GSI lag right after writes, and the API's RYW strategy.
- Throttling/hot partitions when one tenant is huge.
- Region failover with the exact Global Tables mode.

### When to Choose

When key/query patterns are clear, serverless/managed operations fit, and the app is ready to design secondary read models/idempotency.

### When to Be Cautious

Replacing arbitrary-filter queries with full-table `Scan` is rarely sustainable in cost or performance. Do not rely on eventual GSI lookups for read-then-insert global uniqueness.

## 65. Cassandra/ScyllaDB: Wide-Column and Per-Operation Consistency

A query table:

```sql
CREATE TABLE bookings_by_customer (
  tenant_id text,
  customer_id text,
  created_at timestamp,
  booking_id text,
  status text,
  PRIMARY KEY (
    (tenant_id, customer_id),
    created_at, booking_id
  )
) WITH CLUSTERING ORDER BY (
  created_at DESC,
  booking_id DESC
);
```

### Four Axes

**Model:** query-specific denormalized tables, partition/clustering keys. Verify size/hotness, duplicate data maintenance, and query ordering.

**Indexes:** secondary indexes and storage-attached indexing options vary by engine/version; they do not automatically replace a partition-aware query model. Real query explain/traces matter.

**Transactions:** mutations/atomic batch semantics depend on partition scope and API; LWT/conditional operations use separate protocols with contention costs. Do not assume SQL-like arbitrary cross-partition serializable transactions.

**Consistency:** read/write CLs like `ONE` and `LOCAL_QUORUM` per topology. Quorum intersection does not automatically resolve all concurrent-write/timestamp conflicts.

### Decisive Tests

- Q2 with 10, 10,000, and 1 million bookings/customer.
- A hot partition and 99th percentile latency.
- Replica lag, single-AZ loss, and CL per DC.
- Conditional inventory updates and multi-day reservation workflows.
- Schema evolution/deletes/tombstones/repairs when CDC/index tables drift.

### When to Choose

Large, write-heavy workloads with clear partition-aware queries and capacity to operate multiple read models and per-operation consistency policies.

### When to Be Cautious

Never rely arbitrarily on `ALLOW FILTERING` or multi-partition batches to patch a mismatched data model; do not treat RF=3 as three independent fault domains if placement is wrong.

## 66. Redis: Key-Based State, Atomic Commands, and Cross-Slot Limits

Keys:

```text
BOOKING:T01:B1001 -> serialized booking state
INVENTORY:P003:2026-12-01 -> integer remaining
``

### Four Axes

**Model:** excellent for caches, short-lived state, counters, rate limits, sessions, and streams depending on workload.

**Indexes:** direct key access; field/advanced search queries depend on modules/products/capabilities, not Redis core defaults.

**Transactions:** single commands are atomic per server semantics; `WATCH`/`MULTI`/`EXEC` optimistic transactions and scripts/Functions have constraints. Redis Cluster typically requires keys in a multi-key operation/script to share the same hash slot where supported; no global cross-shard transactions by default.

**Consistency:** primary-replica replication is typically async; failover/persistence carry durability trade-offs. `WAIT` can await replica acknowledgments yet does not turn the topology into a global consensus transaction.

### Decisive Tests

- Single-key atomic inventory CAS/script with 100 concurrent attempts.
- Session cache expiry, failover/RPO.
- Multi-date operations hitting different hash slots.
- Impact of memory budgets/eviction on correctness.
- Cache stampede during single-AZ loss.

### When to Choose

Great for caches/ephemeral state or authoritative key-level workloads with well-understood durability/HA constraints.

### When to Be Cautious

If booking inventory is financially/business critical, verify Redis topology and persistence meet RPO/invariants. Never rely solely on vague cache TTLs/locks to prevent overselling.

## 67. Elasticsearch/OpenSearch: Search Indexes and Freshness

A projection:

```json
{
  "bookingId": "B1001",
  "tenantId": "T01",
  "propertyId": "P003",
  "city": "Da Nang",
  "status": "CONFIRMED",
  "sourceRevision": 12
}
```

### Four Axes

**Model:** search-oriented documents, shard/index/alias mappings.

**Indexes:** inverted, term, numeric, geo, vector (capabilities depend on version) for search/filter/aggregation; refresh/reindex/merge costs.

**Transactions:** bulk APIs report per-item status, optimistic concurrency/version checks; never treat a bulk request as an arbitrary multi-document ACID transaction.

**Consistency:** index ACK, real-time document GET, and search visibility have distinct semantics; a fixed PIT search snapshot may intentionally read older state.

### Decisive Tests

- Search Q3 full-text+geo+facets, query relevance, and p99.
- Refresh lag after source updates/deletes.
- Source-to-visible CDC lag and replay after connector crashes.
- Search under shard relocation/AZ loss.
- Tenant filters/security, snapshot/index alias permissions.

### When to Choose

Ideal as a search read model paired with a separate source authority for bookings/inventory/payments.

### When to Be Cautious

Never use a search index query like "are rooms available?" as the **sole authority** for a reservation invariant if data can be stale.

## 68. Neo4j/Property Graph: Traversals and Transaction Boundaries

A query:

```cypher
MATCH (c:Customer {id:$customerId})-[:MADE]->(b:Booking)
      -[:FOR]->(p:Property)
WHERE p.city = $city
RETURN b,p
LIMIT 20
```

### Four Axes

**Model:** nodes, relationships, properties; explicit identity and graph topology.

**Indexes:** node/relationship property indexing speeds up finding starting points, while traversal cost depends on degree/path depth.

**Transactions:** engine supports transactions within specific scopes/versions/deployments; do not assume graph layers bridging other data stores share the same atomicity.

**Consistency:** clustered read routing and causal bookmarks/transaction snapshots must be checked per driver/API. A follower read lacking a bookmark may miss the desired causal boundary.

### Decisive Tests

- Traversal p99 with high-degree nodes.
- Relationship uniqueness/deduplication.
- Transaction commits across multiple nodes/edges and failover.
- Bookmarks across new sessions.
- Graph export/anonymization and edge security.

### When to Choose

When relationship traversal/inference is core product value.

### When to Be Cautious

Do not push every booking lookup/analytics query into a graph merely because Customer→Booking→Property edges exist if a partition/index lookup is simpler.

## 69. Azure Cosmos DB: API, Partition, and Consistency Choices

A managed multi-model/multi-API candidate:

### Four Axes

**Model:** varies by API such as NoSQL document, MongoDB-compatible, Cassandra-compatible, Gremlin...; capabilities and constraints are not necessarily identical.

**Indexes:** indexing policies and query features depend on API/version; verify composite/geo/vector and RU/throughput costs under the exact mode.

**Transactions:** many transactional batch/stored procedure semantics are scoped to a **logical partition key** in the NoSQL API; do not assume arbitrary cross-partition ACID across every API/mode.

**Consistency:** consistency levels and session tokens with provider-documented scopes. Session tokens must be forwarded across SDK clients/pods when the application contract requires RYW across requests.

### Decisive Tests

- Q1/Q2 by partition key and query RUs.
- Hot partitions and multi-tenant fairness.
- How many logical partitions do batches/reservations span?
- SDK session-token propagation across two app pods.
- Regional failover, RPO, and chosen consistency mode.

### When to Choose

When managed regional/global deployment and API capabilities satisfy queries/invariants at measured cost/throughput.

### When to Be Cautious

Do not treat the name "Cosmos DB" as uniform across all APIs for transactions or indexing.

## 70. Couchbase: KV, SQL++ Indexes, and Transactions

### Four Axes

**Model:** JSON documents and KV access, plus SQL++ querying for field/join queries depending on deployment.

**Indexes:** GSI/search/geo/vector capabilities vary by version/product; index scans have different consistency semantics from KV GET.

**Transactions:** SDK/server supports distributed ACID transactions in certain versions/scopes, yet does not wrap external systems or search services into a single transaction.

**Consistency:** KV reads, SQL++ scan consistency such as request_plus/at_plus per SDK, and mutation tokens/causal contexts must be verified.

### Decisive Tests

- KV Q1 and SQL++ Q2 performance.
- Secondary index freshness after updates.
- Multi-document transactions under conflicts/failover.
- Transaction impact on read/write SLOs.

### When to Be Cautious

Do not use a passing KV GET RYW test to claim SQL++ queries over secondary indexes always see the same write instantaneously.

## 71. Bigtable/HBase and Row-Level Atomicity

Other wide-column family stores optimize around row keys and range scans.

### Must Distinguish

- Single-row atomic mutations/check-and-mutate within API scope.
- Row-key ordering/hotspots.
- Secondary queries via application-maintained tables/indexes or extensions.
- Cross-row transaction limits.
- Multi-cluster replication consistency and failover semantics.

For example, two rows holding inventory for two dates **do not automatically become transactional** just by living in the same table. Choose row keys/aggregate boundaries around invariants.

### Test Process

- Single-row conditional updates.
- Cross-row partial failures.
- Row-key hotspots under peak load.
- Read-after-write across cluster/region switches.
- Index table maintenance and recovery.

## 72. Do Not Collapse Products into a Binary PASS/FAIL Table

A table like:

| Product | ACID? | Strong? | Index? |
|---|---|---|---|
| X | Yes | Yes | Yes |

is far too crude. Every "Yes" cell needs:

```text
API:
  exact method/operation
Scope:
  key/partition/shard/region
Version:
  engine + edition + driver
Constraints:
  size/count/time/cross-region
Failure model:
  node/AZ/region partition
Evidence:
  official semantics + measured test
```

### A Complete Capability Card

```yaml
candidate:
  engine: "candidate-A"
  version: "pinned"
  deployment: "regional-3-zone"
  capability: "conditional decrement"
  scope: "one inventory key"
  isolation: "documented by engine"
  read_path: "authoritative API"
  consistency: "specified setting"
  guarantees:
    - "no negative count under concurrent test"
  limitations:
    - "multi-day booking crosses keys"
  evidence:
    - "load-test-run-17"
    - "failure-drill-04"
```

Do not write "guarantees" as a universal truth from a single passing test; test results are **bounded evidence** for a specific config and scope.

## 73. Evaluating Engines Together with Application Design

Two candidates:

**Candidate A**

```text
MongoDB document authority
  + change stream / outbox
  + Elasticsearch search projection
  + Redis cache
``

**Candidate B**

```text
DynamoDB key/value authority
  + DynamoDB Streams/event bridge
  + search service
  + optional DAX/cache
``

Both are **multi-component systems**, not a single simple engine.

### Compare System-Wide

- Source write atomicity/invariants.
- Search query quality and freshness.
- CDC/update/delete propagation.
- Cache RYW/version gating.
- Backups/restores/migration/rollback.
- Authz, KMS, tenant isolation.
- Total operational cost/on-call complexity.

### Even a "Multi-Model" Engine Does Not Give Free Consistency

If an internal search index updates asynchronously from core storage, a read-after-write boundary still exists. If graph traversals and KV reads follow separate execution paths, both still need testing. "One vendor" does not mean "one atomic operation across all capabilities".

## 74. From Access Patterns to a Solution Matrix

Returning to the booking service:

| Access Pattern / Invariant | Proposed Authority to Evaluate | Possible Read Model/Index | Must Test |
|---|---|---|---|
| Q1 Get booking | Document/key-value/wide-column by ID | Primary key | Tenant scope, p99, RYW |
| Q2 List by customer | Document compound index or query table | `(tenant,customer,date,id)` | Sort/paging, index freshness |
| Q3 Search property | Property authority | Full-text/geo/search projection | Relevance, filters, CDC lag |
| Q4 Reserve unit | Inventory authority by key/aggregate | Do not rely on search index | Concurrent CAS/transaction |
| Q5 Payment status | Durable payment workflow/ledger | Optional read projection | No duplicate capture, unknown outcome |
| Q6 Analytics | Immutable events/batch snapshots | OLAP/aggregates | Point-in-time reporting |
| RYW after payment | Booking/payment authoritative state | Causal/strong read or version gate | Cross-session and failover |

### Do Not Pick a Model from Q1 Alone

If most request volume comes from catalog GETs while the biggest legal risk sits in payments, **critical invariants remain hard gates**. Low operation frequency does not imply low criticality.

## 75. Binding Each Requirement to a Concrete Boundary

A table:

| Requirement | Boundary to Guarantee | Evidence |
|---|---|---|
| Booking status update | Single booking entity | Atomic conditional update |
| Two-night reservation | Two inventory keys + booking state | Transaction/workflow invariant test |
| Unique external reference | Tenant-wide identity | Unique claim/constraint under concurrency |
| Booking list RYW | Session/user + read model | After-ACK read across app pods |
| Search freshness 30s | Source → CDC → index → API | Source-to-visible lag histogram |
| No lost confirmed payment | DB + payment provider workflow | Crash/timeout/reconcile histories |
| Strong local read | Base table/API/region | Consistency mode test |
| Region DR RPO | Cross-region replication/restore | Failover/restore data verification |

### When a Boundary Spans Multiple Systems

You cannot "buy a bigger transaction" inside the authority engine to make a payment provider and search engine commit together. You need architecture-level protocols and tests at the **workflow boundary**.

## 76. Scoring Must Never Compensate for a Hard-Gate Failure

A method:

1. Reject or require redesign if a **hard gate is unmet**.
2. For remaining valid candidates, score preferences on a 0–5 scale.
3. Score evidence certainty.
4. Compute weighted score.
5. Review risk assumptions, costs, and operational readiness.

### Illustrative Formula

With \(w_i\ge 0\), \(s_i\in[0,5]\):

\[
S=\frac{\sum_{i=1}^{n}w_i s_i}{\sum_{i=1}^{n}w_i}
\]

**Never assign scores to criteria lacking evidence** and assume they pass. Flag missing data and schedule benchmarks.

### Hypothetical Example

| Preference Criterion | Weight | A: Document+Search | B: KV+Search |
|---|---:|---:|---:|
| Q1/Q2 p99 (benchmarked) | 30 | 4 | 5 |
| Q3 search relevance | 15 | 4 | 4 |
| Peak write speed | 20 | 4 | 4 |
| Operational complexity | 20 | 3 | 4 |
| Total cost | 15 | 3 | 4 |

Total scores:

\[
S_A=(30\cdot4+15\cdot4+20\cdot4+20\cdot3+15\cdot3)/100=3.65
\]
\[
S_B=(30\cdot5+15\cdot4+20\cdot4+20\cdot4+15\cdot4)/100=4.30
\]

These numbers are **hypothetical**, merely illustrating the math; they are not a recommendation that B is better in practice. If B fails a hard gate like the multi-day reservation invariant, **B cannot be selected** without a proven fix in its design.

### Avoid "False Precision"

A score of 4.30 does not mean an 86% probability of success. Scoring matrices are communication tools influenced by subjectivity, test quality, and weights. Always record confidence/evidence alongside every score.

## 77. Java 17: Building an Access-Pattern Catalog

A way to structure requirements:

```java
import java.time.Duration;
import java.util.List;

enum AccessKind {
    POINT_LOOKUP,
    ORDERED_RANGE,
    FILTER_SEARCH,
    GRAPH_TRAVERSAL,
    AGGREGATION,
    CONDITIONAL_UPDATE
}

enum RequiredConsistency {
    EVENTUAL_OK,
    BOUNDED_STALENESS,
    READ_YOUR_WRITES,
    LINEARIZABLE_KEY,
    TRANSACTIONAL_MULTI_KEY
}

record AccessPattern(
    String id,
    AccessKind kind,
    List<String> keyPredicates,
    List<String> sortFields,
    Duration p99Deadline,
    RequiredConsistency consistency,
    boolean hardGate
) {}

public final class AccessPatternCatalog {
    public static List<AccessPattern> example() {
        return List.of(
            new AccessPattern(
                "Q1", AccessKind.POINT_LOOKUP,
                List.of("tenantId", "bookingId"),
                List.of(),
                Duration.ofMillis(80),
                RequiredConsistency.READ_YOUR_WRITES,
                false
            ),
            new AccessPattern(
                "Q4", AccessKind.CONDITIONAL_UPDATE,
                List.of("propertyId", "date"),
                List.of(),
                Duration.ofMillis(200),
                RequiredConsistency.LINEARIZABLE_KEY,
                true
            )
        );
    }
}
```

### Purpose

Code cannot pick a database for humans. It forces requirements to spell out **key predicates, sorts, deadlines, and consistency scope** instead of saying "Q4 needs accurate data".

### Insufficient on Its Own to Pick a Product

You still need workload distributions, byte sizes, tenant skew, topology, outage models, concurrency, cost, privacy, and empirical evidence. The `LINEARIZABLE_KEY` enum is only a target contract; it does not make a real engine satisfy it.

## 78. Java 17: Hard-Gate-First Scorecard

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

record Criterion(
    String id,
    double weight,
    boolean hardGate
) {}

record Evidence(
    boolean passes,
    double score,
    String reference
) {}

record Candidate(
    String name,
    Map<String, Evidence> evidence
) {}

record Evaluation(
    String candidate,
    boolean eligible,
    double weightedScore,
    List<String> blockers
) {}

public final class CandidateEvaluator {
    public static Evaluation evaluate(
            Candidate candidate,
            List<Criterion> criteria) {
        var blockers = new ArrayList<String>();
        double weighted = 0;
        double totalWeight = 0;

        for (Criterion criterion : criteria) {
            Evidence e = candidate.evidence().get(criterion.id());
            if (e == null || e.reference() == null
                    || e.reference().isBlank()) {
                blockers.add("MISSING_EVIDENCE:" + criterion.id());
                continue;
            }

            if (criterion.hardGate()) {
                if (!e.passes()) {
                    blockers.add("HARD_GATE_FAILED:"
                        + criterion.id());
                }
            } else {
                if (!Double.isFinite(e.score())
                        || e.score() < 0 || e.score() > 5
                        || criterion.weight() < 0) {
                    blockers.add("INVALID_SCORE:"
                        + criterion.id());
                    continue;
                }
                weighted += criterion.weight() * e.score();
                totalWeight += criterion.weight();
            }
        }

        double score = totalWeight > 0
            ? weighted / totalWeight
            : Double.NaN;

        return new Evaluation(
            candidate.name(),
            blockers.isEmpty() && totalWeight > 0,
            score,
            List.copyOf(blockers)
        );
    }
}
```

### Example Limitations

- The evidence string is only a reference; production needs source checks, data age, reproducibility, and test coverage.
- Nothing in this snippet stops someone from setting `passes=true` without real testing.
- If a preference criterion is missing, the candidate is held for investigation rather than silently given a 0.
- Scores can still carry bias if weights/scales are not calibrated by a review panel.
- A passing benchmark does not guarantee all future workloads/failures.

## 79. TCO: More Than Storage Price per GB

Total cost:

```text
TCO =
  database compute / throughput
  + primary storage
  + index storage
  + replicas / multi-region
  + network egress
  + backups / PITR / restore drills
  + event brokers / CDC
  + cache / search / analytics systems
  + engineering operations / on-call
  + incident and migration risk
``

### Easily Overlooked Costs

- GSI/index writes alongside data.
- Queries scanning many rows/read units.
- Geo/search/vector index rebuilds.
- Replication traffic and storage in standby regions.
- Repairs/rebalancing after AZ outages.
- Backup snapshots and cross-account encryption keys.
- Data migration/dual runs during cutover.
- Multi-shard transaction conflicts/retries.

An engine with low per-request pricing that needs three extra pipelines to satisfy indexing/consistency may cost more than the original alternative.

## 80. Operational Readiness Is an Architectural Criterion

An option that fits queries well yet cannot be operated safely by the team is not yet suitable.

### Assess

- Provisioning/IaC and schema/index migrations.
- Backup/PITR, restore tests, and key recovery.
- Replication lag/CDC visibility monitoring.
- AZ/region failover and RTO/RPO.
- Hot-shard detection, compaction/index rebuilds.
- Permissions/IAM/KMS/tenant isolation.
- On-call runbooks and vendor support.
- Java driver/SDK integration, observability, connection pooling.

### Managed Does Not Mean "No Operations"

The provider may manage nodes and storage, yet the application still owns **key design, throughput skew, query modes, invariants, idempotency, access policies, and recovery validation**.

## 81. Data Governance and Compliance Can Disqualify a Candidate

Additional hard gates:

- Allowed regions/data residency.
- Encryption and customer-managed keys if mandatory.
- Audit trails and least-privilege operations.
- Retention/deletion/backup policies.
- PII-safe export/import paths.
- Data lineage across secondary indexes, CDC, and search projections.
- DR capability and cross-region failover constraints.

### Example

A search projection replicates customer names and addresses to an out-of-policy region. Even with great Q3 p99, this design fails the hard gate. Fixes include changing projection schema/region/permissions or rejecting the architecture.

### Do Not Assume "Hashed" Data Is No Longer Sensitive

Pseudonymized IDs and embeddings can still be linked or re-identified. Privacy requirements apply to **every copy**, not just the primary store.

## 82. Portability and Exit Strategy

An engine with proprietary query DSLs, index semantics, and transaction APIs may speed up launch yet raise effort if changing providers later.

### During Evaluation

- Do exports preserve types, nulls/missing fields, TTLs, and timestamps?
- Is there a stable Java SDK and abstraction boundary?
- Do business invariants live in the application domain model or get buried in vendor scripts?
- Can search/read models be rebuilt from source events?
- Can change streams/PITR tokens support online migration?
- Is there a rollback plan if cutover fails?

**Portability does not necessarily outweigh correctness/performance**, yet it must be weighed as a long-term cost and risk.

## 83. Benchmarking by Access Pattern, Not One Aggregate QPS

A benchmark needs groups:

```text
Q1: get booking by primary key
Q2: list booking by customer, newest 20
Q3: search city/date/price/amenities
Q4: concurrent reserve, same inventory key
Q5: payment status read after ACK/failover
Q6: monthly aggregate
``

### Collect

| Metric | Why It Matters |
|---|---|
| Logical throughput/s | User workflow capacity |
| p50/p95/p99 latency | Tail latency |
| Error/throttle/timeout | Availability |
| Rows/index entries scanned | Query efficiency |
| Storage and index bytes | Cost |
| Write amplification | Cost under updates |
| Retry/transaction abort ratio | Contention |
| Hot key/partition load | Skew |
| Source-to-visible lag | Projection freshness |
| Correctness violations | Hard-gate failure |
| Resource saturation | N−1/peak headroom |

### Do Not Benchmark Only on a Cold Empty Database

Use a realistic dataset:

- 100 small tenants and 1 huge tenant.
- Document sizes at p50/p99.
- Deletes/tombstones/TTL churn.
- Varying query selectivity/cardinality.
- Concurrent readers/writers.
- Index build/compaction pressure.
- Cross-AZ latency/topology.

Data must be synthetic or authorized; never copy production PII onto a laptop for benchmarking.

## 84. Open-Loop vs Closed-Loop Load Generation

**Closed-loop:** each virtual user sends the next request only after the previous finishes. When the DB slows down, offered load drops automatically.

**Open-loop:** the generator maintains the planned arrival rate, exposing queuing/capacity collapse, though it needs a safety cap.

### Report Both

```text
Offered requests/s
Completed correct requests/s
Rejected/throttled requests/s
Timeouts and retries
Queue wait and driver pool wait
Per-operation p95/p99
```

A candidate reporting high throughput because the generator slowed down and ignored long timeouts introduces **coordinated omission** into latency measurements. Benchmarks must disclose methodology transparently.

## 85. Testing Failure Models Before Finalizing

A candidate may pass healthy-state benchmarks yet fail during an AZ loss:

```text
3 zones, each holds app + replica.
Zone A lost.
Primary elected in B.
Search index/CDC leader unavailable.
App C connection pool keeps stale route.
``

### Game-Day Questions

1. Does majority/quorum hold under placement?
2. Do surviving zones have N−1 capacity?
3. How fast do clients reconnect/discover?
4. Do write ACKs survive leader failover?
5. Do RYW/causal/strong reads hold on the new route?
6. How long do CDN/cache/indexes stay stale?
7. Does CDC resume from checkpoint without gaps?
8. Do backup/KMS/restore paths work in the standby region?

When the business promises 99.9% availability for critical writes, measure under **relevant fault scenarios** rather than inferring from replica counts.

## 86. Risk Register: Which Assumptions Could Break the Conclusion?

| Assumption | Risk If Wrong | Verification Method |
|---|---|---|
| GSI freshness is fast enough | Users do not see newly created bookings | Source-to-GSI latency test |
| Transaction covers needed scope | Partial inventory updates | Multi-key failure experiment |
| Partition key distributes evenly | Hot-partition overload | Synthetic skew benchmark |
| Quorum survives AZ loss | Writes halt during incident | Placement/fault drill |
| Tokens portable across pods | Lost RYW after reconnect | Session switch test |
| Event replay is idempotent | Duplicate state/payments | Crash after sink commit |
| Index rebuild is online | Availability degradation | Shadow rebuild rehearsal |
| Multi-region failover RPO acceptable | Lost ACKed writes | Recovery reconciliation |
| Backups are decryptable | DR blocked | Restore with standby identity |
| Tenant index filter enforced | Cross-tenant data leak | Adversarial authz tests |

Every risk needs an **owner, likelihood/impact, mitigation, and evidence date**. Never write "there might be an issue" without assigning responsibility.

## 87. Java 17: Concurrent Reservation Invariant Probe

A central probe before selecting a database as **inventory authority**:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

interface InventoryAuthority {
    // Must atomically reject a reservation when no stock remains,
    // and apply a stable requestId with idempotent semantics.
    boolean tryReserve(
        String inventoryKey,
        String requestId
    ) throws Exception;

    // Authoritative reads, not an eventually consistent cache.
    int remaining(String inventoryKey) throws Exception;
    long confirmedReservations(String inventoryKey)
        throws Exception;
}

public final class InventoryInvariantProbe {
    public record Result(
        int acknowledgedSuccesses,
        int unknownOutcomes,
        int remainingUnits,
        long confirmedReservations
    ) {}

    public static Result run(
        InventoryAuthority authority,
        String dedicatedSyntheticKey
    ) throws Exception {
        // The test fixture must begin with exactly one available unit.
        var pool = Executors.newFixedThreadPool(16);
        var start = new CountDownLatch(1);
        List<Future<Boolean>> futures = new ArrayList<>();
        int successes = 0;
        int unknown = 0;

        try {
            for (int i = 0; i < 100; i++) {
                String requestId = UUID.randomUUID().toString();
                futures.add(pool.submit(() -> {
                    start.await();
                    return authority.tryReserve(
                        dedicatedSyntheticKey, requestId
                    );
                }));
            }
            start.countDown();

            for (Future<Boolean> future : futures) {
                try {
                    if (future.get(30, TimeUnit.SECONDS)) {
                        successes++;
                    }
                } catch (java.util.concurrent.ExecutionException
                         | java.util.concurrent.TimeoutException ex) {
                    // A write may have committed despite a timeout.
                    unknown++;
                }
            }
        } finally {
            pool.shutdownNow();
        }

        if (unknown != 0) {
            throw new IllegalStateException(
                "Inconclusive: reconcile unknown outcomes first"
            );
        }

        int remaining =
            authority.remaining(dedicatedSyntheticKey);
        long confirmed =
            authority.confirmedReservations(
                dedicatedSyntheticKey
            );

        if (successes > 1 || confirmed > 1
                || remaining < 0
                || remaining + confirmed != 1) {
            throw new AssertionError(
                "Reservation invariant violated"
            );
        }
        return new Result(
            successes, unknown, remaining, confirmed
        );
    }
}
```

### Purpose of the Example

- All writes launch nearly simultaneously behind `CountDownLatch`, increasing race exposure.
- Stable request IDs allow adapters to implement idempotent calls.
- Final outcomes are read from **authoritative state**, never a cache.
- Unknown outcomes are not silently treated as definite failures.
- When `confirmedReservations` reflects the durable booking ledger, the probe cross-checks state against business effects.

### Caveats to Note

- This code is **illustrative**, not a production-ready chaos runner.
- Cancellation or `shutdownNow` does not roll back remote writes; if unknown outcomes occur, wait for in-flight calls to settle/reconcile before re-running.
- Test fixtures must be created and cleaned separately; never use live inventory.
- A single-unit/single-day model does not prove multi-day transactions.
- One `PASS` does not prove all interleavings or guarantees across every deployment.
- Timeouts/interrupts require proper error classification and evidence recording in a real test harness.

## 88. Java: Testing Read-After-Write on the Actual Execution Path

```java
record BookingWriteAck(
    String bookingId,
    long authoritativeRevision,
    String causalToken
) {}

record BookingRead(
    String bookingId,
    long observedRevision,
    String status
) {}

interface BookingServiceAdapter {
    BookingWriteAck confirm(
        String syntheticBookingId,
        String idempotencyKey
    ) throws Exception;

    // May route to another app pod/cache/replica.
    BookingRead readAfterSessionSwitch(
        String bookingId,
        String causalToken
    ) throws Exception;
}

public final class BookingReadYourWritesProbe {
    public static void assertReadYourWrites(
            BookingServiceAdapter service,
            String dedicatedSyntheticBookingId,
            String stableRequestId) throws Exception {

        BookingWriteAck ack = service.confirm(
            dedicatedSyntheticBookingId, stableRequestId
        );

        BookingRead read = service.readAfterSessionSwitch(
            dedicatedSyntheticBookingId,
            ack.causalToken()
        );

        if (read == null
                || read.observedRevision()
                    < ack.authoritativeRevision()) {
            throw new AssertionError(
                "Observed stale booking after acknowledged write"
            );
        }
    }
}
```

### Conditions for Proper Use

- `authoritativeRevision` must be a reliably ordered revision.
- The adapter must wait for the write ACK before invoking the read.
- If a new read session lacks portable token support, the test must use an application-level minimum revision protocol or record "unsupported".
- If a valid concurrent writer creates a higher revision, the oracle checks only minimum revision and still validates state invariants.
- Read timeouts must report availability failure/unknown per contract, never convert to revision `-1` and misclassify as stale.

### Why Test Through the App API?

A direct MongoDB/DynamoDB read may PASS, while a cache/search layer in the booking service still returns stale versions. **User-facing guarantees require the end-to-end path**, not just the storage driver.

## 89. Java: Engine-Independent Query Verification Interface

A benchmark suite can be structured as:

```java
import java.time.Duration;
import java.util.List;

record Page<T>(
    List<T> values,
    String nextPageToken
) {}

record BookingSummary(
    String bookingId,
    String tenantId,
    String customerId,
    long createdAtEpochMillis,
    String status,
    long sourceRevision
) {}

interface BookingQueryAdapter {
    BookingSummary getById(
        String verifiedTenantId,
        String bookingId
    ) throws Exception;

    Page<BookingSummary> listByCustomer(
        String verifiedTenantId,
        String customerId,
        int pageSize,
        String token
    ) throws Exception;

    // A real test also records which index/plan/partition was used.
}

public final class BookingQueryContract {
    public static void assertNewestFirst(
            Page<BookingSummary> page) {
        long previous = Long.MAX_VALUE;
        for (BookingSummary item : page.values()) {
            if (item.createdAtEpochMillis() > previous) {
                throw new AssertionError("Sort order violated");
            }
            previous = item.createdAtEpochMillis();
        }
    }
}
```

### Additional Oracles Needed Outside Code

- No duplicates/missing items when traversing an entire snapshot.
- Deterministic tie-breakers on equal timestamps.
- Tenant scope and authz.
- Read freshness after writes.
- Query p99, index entries scanned, and cost.
- Page token expiry/route changes.

This snippet only checks **descending timestamp order**, without distinguishing records sharing the same timestamp; full tests require `(createdAt,bookingId)` tuple sorting and snapshot contracts.

## 90. Case Study A: Fast Document Model Yet Tricky Multi-Day Inventory

### Context

The booking document is convenient:

```text
Booking B1001 holds three nights.
One document update atomically moves status PENDING -> CONFIRMED.
``

Yet Availability for each day is a separate record:

```text
Day 1 stock = 1
Day 2 stock = 1
Day 3 stock = 1
``

Two clients simultaneously book three nights; one implementation runs three separate decrements and then creates the booking.

### Problem

A worker crashes after decrementing day1/day2 before day3. Two days are held with no valid booking. Meanwhile, another client can book day3. **Atomic updates on one booking document** fail to protect the calendar-wide invariant.

### What to Evaluate

1. Do multi-document transactions meet latency/throughput/limits?
2. Can inventory reservations be modeled per property-calendar aggregate?
3. Can reservation holds/escrows with compensation be used?
4. If the source is multi-sharded, how do transactions behave on failover?

### Verdict

A Document DB can still fit, yet it **must prove its inventory protocol** rather than being picked just because Q1/Q2 are easy.

## 91. Case Study B: Wide-Column Models Q2 Cleanly, Yet Q3 Is Too Flexible

### Context

The team has a table:

```text
bookings_by_customer(tenantId, customerId, createdAt)
``

Q2 is very fast, yet product now asks for:

```text
Find properties within 5km,
including amenity X and excluding Y,
sorted by dynamic relevance and price.
``

### Problem

A partition-aware wide-column model for bookings does not naturally support geo/full-text/dynamic filters with the same efficiency.

### Directions

- Use a dedicated search projection for Property discovery.
- Separate Property search freshness (allowed eventual) from Booking authority (never oversell).
- Use CDC/outbox with source revisions and delete replay.
- Measure the cost of adding the search service to TCO.

### Verdict

You do not necessarily abandon the wide-column authority. Keep it for the core workload and add a **search read model** if operational costs are acceptable.

## 92. Case Study C: GSI Aids Queries Yet Does Not Enforce Uniqueness

### Context

Tenant registration requires unique normalized emails. Two clients:

```text
Client A queries email GSI -> no item.
Client B queries email GSI -> no item.
Client A creates user U1.
Client B creates user U2.
``

### Problem

An eventual GSI query-then-insert does not provide an **atomic global uniqueness claim**. Even if the index is very fast, the race still occurs.

### Options

- Conditional Put on an authoritative email registry key.
- Transactionally coordinate registry + user creation if API/scope allows.
- Or a claim/pending/reconciliation workflow with release/expiry policies.

### Verdict

Do not reject a database for "eventual GSIs" if a solid uniqueness-authority design exists, yet **never claim uniqueness is protected** merely because a secondary index exists.

## 93. Case Study D: Search Is Fast Yet Booking Status Is Stale

### Context

Search Q3 returns top-K in 80 ms. Right after a user pays:

```text
Source booking: CONFIRMED rev12
Search index: PENDING rev11
``

### Problem

If the My bookings API reads from the search index while the business promises RYW, the user sees stale status post-payment. Great search throughput cannot offset the violation.

### Proper Layering

- Property discovery search gets its own freshness SLO.
- My bookings / read-after-payment reads from the authority or a version-gated projection.
- When returning search results, authoritative status can be hydrated for a few items if needed.
- Separate p99 and cost targets.

### Verdict

The search engine may **PASS Q3** yet **FAIL the booking authority / Q5 read path role** without architectural guards.

## 94. Case Study E: Multi-Region Active-Active and Unique Inventory

### Context

Both regions accept writes to cut latency:

```text
R1 sees last room = 1.
R2 sees last room = 1.
WAN partition.
R1 confirms booking B1.
R2 confirms booking B2.
``

### Problem

Both sides can ACK locally, after which conflict resolution cannot merge two business confirmations into one without breaking a promise to at least one user.

### Options

- Split **ownership/quotas** per region without overselling total capacity.
- A single strong authority/quorum for inventory writes, accepting the latency/availability trade-off.
- Holds/pending confirmations with reconciliation, avoiding early confirmation when global uniqueness is uncertain.
- Business-approved conflict semantics/compensation.

### Verdict

Never pick active-active based only on regional read p99. Evaluate the **global inventory invariant under network partitions** as a hard gate.

## 95. Case Study F: Graph Excels at Fraud Yet Need Not Be the Order Ledger

### Context

A fraud service needs to find:

```text
Customer -> Device -> AnotherCustomer -> Card -> Booking
``

Graph traversals fit these patterns well, whereas the order status API only looks up by ID and appends events.

### Design

```text
Booking/payment authority
     |
     +-- controlled events -> Fraud graph projection
``

The graph projection can analyze relationship networks within defined latency/freshness; final payment decisions still need a policy when the graph lags behind.

### Verdict

Graph solves **a specialized access pattern** and does not have to replace the entire data authority. TCO must include CDC, graph consistency, and privacy.

## 96. Case Study G: Hot Partition Causes p99 to Breach SLO

### Context

Candidate B averages Q2 p99 = 50 ms on 1 million synthetic records. Yet production estimates:

```text
Typical customer: 30 bookings
Large enterprise customer: 1,500,000 bookings
``

An unbucketed partition by customer can grow huge and hot.

### Adjustments

- Bucket by year/month or shard suffix when access patterns permit.
- Pagination and merge-sort across buckets.
- Bounded fan-out/maximum page size.
- Consider dedicated query tables for enterprise tenants.
- Test whether key changes affect transaction/uniqueness scopes.

### Verdict

Uniform-data benchmarks are **insufficient evidence** for a candidate. Run high-skew workloads and test tail latency.

## 97. Case Study H: Transactions PASS Yet Backups Are Unusable

### Context

A NoSQL candidate meets multi-key transaction and index SLOs. A DR drill restoring backups into another region fails because:

```text
Backup encrypted with key unavailable in standby region.
``

### Problem

A database passes healthy-state correctness yet **fails RTO/RPO**. Encryption key lifecycle, backup access, and restore automation are part of selection.

### Evaluate

- Restore into an isolated target using standby identities.
- KMS grants and key rotation.
- Snapshot/log compatibility.
- RPO data reconciliation.
- CDC/search read-model rebuild.

### Verdict

If DR is a hard gate, the candidate/architecture is **not yet eligible** until recovery is fixed and successfully rehearsed.

## 98. Phased NoSQL Selection Runbook

### Phase A — Requirements

1. Inventory entities and aggregate boundaries.
2. List query/read/write patterns by frequency and peak.
3. Document business invariants and failure consequences.
4. Define freshness, RYW, consistency, RPO/RTO.
5. Classify data/tenant regions and compliance rules.

### Phase B — Candidate Designs

1. Select several engines/architectures matching access patterns.
2. Model primary/partition/shard keys and secondary indexes.
3. Assign a transaction/conditional-authority strategy to each invariant.
4. Assign consistency modes/routes to each read API.
5. Document extra components such as CDC/search/cache.

### Phase C — Evidence

1. Test CRUD/queries with realistic distributions.
2. Test concurrency and invariant preservation.
3. Test RYW/session/reconnect/failover.
4. Test index builds/refreshes and CDC replay.
5. Test N−1 zone capacity and backup/restore.
6. Measure TCO, latency, throughput, errors, and runbook readiness.

### Phase D — Decision

1. Eliminate hard-gate failures.
2. Score preferences with score/evidence/confidence.
3. Review risks/assumptions/untested areas.
4. Finalize architecture with documented trade-offs.
5. Set migration/rollback, monitoring, and reevaluation triggers.

## 99. PASS, FAIL, and INCONCLUSIVE Criteria

### PASS

The candidate meets the **exact contract under tested faults/workloads**, with sufficient evidence and repeatable results.

### FAIL

Confirmed invariant violation, failure to meet hard query SLOs, unauthorized access, inability to restore, or missing support in required scope.

### INCONCLUSIVE

- Driver/session/index settings unclear.
- Fault did not actually occur.
- Test dataset lacked hot skew.
- Monitoring dropped data.
- Unknown write outcomes left unreconciled.
- Source revision not verified properly.
- Benchmark lacked source/target costs or production topology.

Never mark "PASS" just because a demo ran. An **INCONCLUSIVE** result leads to additional testing or a decision based on explicit public risk acceptance.

## 100. Architecture Decision Record (ADR) Template

```markdown
# ADR: Choose storage for booking authority and search

## Context
- Q1/Q2 requirements: ...
- Q3 search requirements: ...
- Q4 inventory invariant: ...
- Required consistency and RPO/RTO: ...

## Options
- A: Document authority + search projection
- B: Key-value authority + search projection
- C: Wide-column authority + specialized reservation service

## Hard gates
- Global/tenant uniqueness: ...
- No overselling: ...
- Data isolation: ...
- Cross-region durability: ...

## Evidence
- Benchmark IDs and workload definitions: ...
- Transaction/condition tests: ...
- Session/failover histories: ...
- Search freshness and recovery: ...

## Decision
- Selected design: ...
- Accepted trade-offs: ...
- Known risks and mitigation owners: ...

## Migration and rollback
- Source-of-truth cutover protocol: ...
- CDC, reconciliation, compatibility: ...
- Monitoring and decommission criteria: ...

## Revisit triggers
- Traffic doubles / new query class appears
- New multi-region business requirement
- Index feature/version migration
```

**A good ADR preserves rationale and evidence, not just the chosen product name.** When requirements shift, the team knows which conditions invalidate the prior decision.

## 101. Thirty Practice Exercises

### Exercise 1 — From Feature to Access Pattern

The application needs "view my bookings". Translate this description into key predicates, sorting, pagination, frequency, SLO, and read-after-write contract. Explain why `SELECT *` across all tenants is unreasonable.

### Exercise 2 — Primary Key and Tenant

When booking IDs can collide across two tenants, design the full identity. What risk arises if an API accepts a booking ID without checking tenant scope? Is putting `tenantId` in the key alone sufficient for authz?

### Exercise 3 — Document Aggregate

A booking model has 20 line items, each updated alongside booking status. When should you embed? When do large arrays or shared inventory make embedding unsuitable?

### Exercise 4 — Wide-Column Query Table

Design a table for Q2 `tenantId, customerId` sorted by `createdAt DESC, bookingId DESC`. Explain partition/clustering key choices and how to handle a customer with one million bookings.

### Exercise 5 — Graph or Document?

A feature needs to find paths Customer→Device→Account→Payment→Booking up to 5 hops. Why might a graph help? Which degree/path distributions must the benchmark examine?

### Exercise 6 — Search Index

Design the query "properties within 5 km, with wifi, max price 500,000, sorted by relevance". Why is a key-value lookup by property ID insufficient? Which freshness aspects can be eventual?

### Exercise 7 — ANN Index

When vector search returns approximate top-K, what must be checked beyond p99? If tenant/price filters are applied post-retrieval, what wrong results can appear?

### Exercise 8 — Composite Index

Compare two indexes:

```text
(tenantId, customerId, status, createdAt DESC)
(tenantId, customerId, createdAt DESC)
```

For queries with and without a status filter, predict the trade-offs and explain how to verify via query explain.

### Exercise 9 — Covering Index

The booking list only needs `id,createdAt,status`. Should those fields be placed in a covering index? How do you measure storage/write cost and before/after performance?

### Exercise 10 — Low Selectivity

80% of bookings have `status=CONFIRMED`. Does an index on status alone help much? Why might tenant/customer keys and cardinality matter more?

### Exercise 11 — Hot Partition

All inventory records for the largest property fall into one partition receiving 20,000 writes/s. Propose splitting/bucketing/escrow and describe impacts on transactions/oversell invariants.

### Exercise 12 — Single-Item CAS

Inventory remaining=1, two clients try to reserve concurrently. Write a pseudo conditional update preventing negative remaining units and explain why client-side read-then-write fails.

### Exercise 13 — Multi-Day Reservation

A three-night booking must decrement inventory for three days. The engine only supports single-key atomic mutations. Design two distinct approaches—aggregate key and durable reservation saga—and compare their risks.

### Exercise 14 — ACID and Isolation

Two transactions both read two on-call doctors, each toggling one off. After both commit, no one is on call. What phenomenon is this, and why can snapshot isolation be insufficient?

### Exercise 15 — Unique Reference

Two workers register the same bookingReference on two shards. If each shard has a local unique index, is tenant-wide uniqueness guaranteed? Design a registry/claim.

### Exercise 16 — Idempotency

A CreateBooking request commits yet the response is lost; the client retries with a new request ID. Describe the duplicate effect and design an idempotency ledger/collision policy.

### Exercise 17 — Outbox

Booking status commits successfully yet the process crashes before publishing the Kafka event. How does an outbox inside the atomic source boundary help? Why does the relay still need consumer idempotency?

### Exercise 18 — Saga vs Transaction

Book room, charge card, send email. Which parts can sit inside a DB transaction? Which parts need workflows/reconciliation? What if the payment provider times out after capture?

### Exercise 19 — RYW

A user writes revision 11 and reads revision 10 from a secondary. When is this a violation? Why does sharing a web cookie not necessarily map to the same database session?

### Exercise 20 — Monotonic Reads

A session reads rev15, switches regions, and reads rev13. Contrast with RYW and choose a source-revision-gate/causal-token solution.

### Exercise 21 — Quorum

RF=3, W=2, R=2. Compute the quorum intersection condition. List three reasons why this alone cannot conclude linearizability for every Cassandra write/read in any topology.

### Exercise 22 — DynamoDB GSI

Base table strong GetItem returns the new booking while a GSI Query misses it. Evaluate each path's contract and propose how to meet RYW for My bookings.

### Exercise 23 — MongoDB Transaction

Booking and inventory reside in two documents on different shards. What must you test regarding transaction support/isolation/writes, contention, and failover? Why is a tiny transaction demo insufficient?

### Exercise 24 — Redis Cluster

Three inventory days sit in three hash slots. Can a multi-key Lua script execute atomically cross-slot? Propose an alternative authority/workflow and test.

### Exercise 25 — Elasticsearch Source-of-Truth?

Search index ACKs booking status CONFIRMED, yet search queries do not see it yet due to refresh. Should search queries decide whether to charge payment? Why?

### Exercise 26 — Causal Chain

Service B receives event BookingConfirmed rev12, yet the follower DB is still at rev11. Choose a strategy protecting ShippingTask from using stale state. How do you test timeouts/lag?

### Exercise 27 — Multi-Region Partition

R1 and R2 both sell the last room during a WAN partition. Propose ownership/escrow/quorum strategies and describe availability/latency trade-offs.

### Exercise 28 — Weighted Score

Using the preference table and weights in Section 76, compute scores for A and B. If B fails the unique-reference hard gate, what is the valid conclusion? Can changing weights offset a failed gate?

### Exercise 29 — Benchmark Evidence

Candidate X achieves p99=40 ms on 100k uniform records; Candidate Y achieves p99=70 ms on 100M skewed records. Can we conclude X is better? Design a fair benchmark.

### Exercise 30 — Comprehensive Selection

Design an architecture for:

```text
Java Booking API (3 AZ)
  |
  +-- bookings (read-after-write needed)
  +-- inventory (no overselling)
  +-- payments (idempotent workflow)
  +-- property search (full-text + geo + vector)
  +-- analytics (monthly aggregates)
```

Deliverables must include:

- At least two candidate architectures.
- Access-pattern table and source-of-truth ownership.
- Primary/partition keys, indexes, and hot-key strategy.
- Single-key/multi-key/third-party invariant protocols.
- Consistency per read route, session, and region.
- CDC/outbox/search freshness and delete propagation.
- p99/load/fault tests and security/DR gates.
- Hard-gate review, evidence-backed weighted scores, and an ADR.

## 102. Data Model Selection Checklist

1. Is there an access-pattern list with a business owner per operation?
2. Are point lookups, ranges/sorts, searches, traversals, aggregates, and vectors classified?
3. Have frequency, p95/p99, peak, and distribution skew been measured?
4. Are aggregate/document/item/row boundaries defined?
5. Do partition/shard keys balance load and route queries properly?
6. Is tenant identity embedded in keys/authorization scopes appropriately?
7. Are there hot keys, large partitions, or high-degree graph nodes?
8. Are embedded vs referenced data modeled to match update patterns?
9. Which denormalized representations require synchronization?
10. Are TTL/delete/recreation/version scopes clear?
11. Is uniqueness required globally, per-tenant, or locally?
12. Are reverse child→parent lookups or non-key field queries needed?
13. Are cross-partition queries/joins/transactions needed?
14. Are schema evolution and data size limits considered?
15. Is there a migration/resharding path when key designs change?
16. Have query capabilities been tested rather than assumed?

## 103. Index Selection and Operations Checklist

1. Does every query have a candidate index/read model and explain evidence?
2. Does composite index column/key order fit equality/range/sort?
3. Is there a unique stable tie-breaker for pagination?
4. Does the query planner scan excessive rows/index entries?
5. Have low-selectivity fields and hot values been analyzed?
6. Are covering indexes, included/stored fields, and storage costs weighed?
7. Are index updates synchronous or asynchronous?
8. Is there an RYW/freshness guarantee for queries on that index?
9. Is there a build/rebuild/refresh/compaction budget?
10. Have update/delete/TTL propagation and stale tombstones been tested?
11. Is there a policy for index snapshots/exports and PII?
12. Is there a rollback plan if index migration/cutover fails?
13. Are full-text analyzers and relevance verified against business queries?
14. Are geo boundaries/coordinate precision accurate?
15. Have vector ANN recall@k and filter correctness been measured?
16. Are alerts set for source-to-index lag, missing events, and query failures?
17. When an index is lost/rebuilding, does the API have a proper degraded mode?

## 104. Transactions and Invariants Checklist

1. Are invariants written in business terms or testable expressions?
2. How many keys/partitions/shards does each invariant read/write?
3. Are single-item conditional mutations sufficient?
4. If multi-key, does the engine support transactions at the required scope/version?
5. Have isolation levels and write skew/lost updates/phantoms been evaluated?
6. Is uniqueness claimed at the right tenant/global scope?
7. Are there idempotency keys with request hashes and ledgers?
8. Do transaction timeouts/unknown commits have reconciliation?
9. Is there a durable outbox for events that must be published?
10. If using sagas, are compensations retryable/timeout-safe and durable?
11. Is there a budget for rates/locks/transaction contention?
12. Have concurrent invariant tests run against the same hot key?
13. Have failovers mid-transaction been rehearsed?
14. Have duplicate/out-of-order CDC effects been tested?
15. Is transaction success distinguished from index/search visibility?
16. Is post-ACK durability understood across primary/AZ/region loss?
17. Can this hard gate be defended in security/business reviews?

## 105. Consistency Scope Checklist

1. Are "strong", "causal", or "eventual" bound to exact APIs/operations?
2. Is the unit stated: key, document, partition, transaction, or multi-region?
3. Are write ACK concern and read concern/CL/read preference pinned?
4. Do RYW/monotonic reads hold across driver sessions, app sessions, and reconnects?
5. Are tokens/bookmarks/minimum revisions propagated properly?
6. Do reads from GSIs/search/cache have separate freshness contracts?
7. Can transaction snapshots intentionally read older data?
8. Is quorum math paired with protocol/version/topology assumptions?
9. Are remote-region reads truly strong, and what is the RPO?
10. During network partitions, how do minority reads/writes behave?
11. Are maximum staleness age and latency deadlines defined?
12. When consistency cannot be met, does the API fail/pending/timeout cleanly?
13. Has acknowledged-write data loss after failover been tested?
14. Do events/projections have source-revision/tombstone guards?
15. Can caches overwrite newer versions backwards due to races?
16. Is there an oracle with invocation/completion histories and concurrent writers?
17. Are stale successes, timeouts, and costs measured as independent axes?

## 106. Overall Evaluation Checklist

1. Are hard gates and preferences separated?
2. Are candidates complete **architectures**, not just engine names?
3. Is there a synthetic dataset with representative workload distributions/scale?
4. Are correctness, p99, throughput, and read/write costs measured together?
5. Do index builds, schema migrations, and backfills have runbooks?
6. Which consistency risks do CDC/search/caches add?
7. Have source identity, backup/PITR, and DR restore tests run?
8. Is there an N−1 zone capacity and AZ/region failure plan?
9. Are security/data residency/KMS/audits included as hard gates?
10. Does the team have operational skills, monitoring, and incident ownership?
11. Does TCO include indexes, replicas, egress, projections, and operations?
12. Have vendor lock-in/data portability been evaluated?
13. Does every score have an evidence reference and date?
14. Are conditions rendering benchmarks inconclusive documented?
15. Does the ADR document choice, trade-offs, risks, and revisit triggers?
16. Is there a rollback/forward-fix plan if migration fails?
17. When product adds a new access pattern, can the model evolve?

## 107. Misconceptions to Avoid

| Misconception | Accurate Understanding |
|---|---|
| "JSON data means pick a document DB" | JSON format does not dictate queries, partitioning, or invariants |
| "Relationships exist, so use a graph DB" | Only traversal/path-heavy workloads typically leverage graph strengths |
| "Billions of records always means wide-column" | Access patterns, skew, indexes, transactions, and ops decide |
| "Key-value cannot have transactions" | Some systems support conditional/transactional APIs within specific scopes |
| "NoSQL does not support ACID" | Many transaction tiers exist, though scopes/limits differ |
| "One atomic document makes the whole booking flow atomic" | Inventory/payment in separate entities/services are not automatically in the same boundary |
| "Every index syncs synchronously with primary writes" | GSIs/search/read models can be asynchronous |
| "Having a secondary index makes every filter/sort fast" | Query plans, selectivity, left-prefix, cardinality, and fan-out decide |
| "Adding indexes only speeds things up with no cost" | Write amplification, storage, builds/rebuilds, privacy, and lag |
| "A per-shard unique index guarantees cluster-wide uniqueness" | Must verify exact global/tenant/shard constraint scope |
| "Query-then-insert suffices to enforce uniqueness" | Concurrent reads race; needs an atomic authority/claim |
| "Any ACID transaction is serializable" | Isolation levels and anomalies differ |
| "Snapshot isolation prevents all write skew" | May need serializable or another invariant enforcement |
| "Transaction commit includes Kafka/email/payment delivery" | External side effects lie outside DB boundaries without protocols |
| "A saga is an atomic transaction across the workflow" | Sagas are durable steps/compensations with intermediate states |
| "Outbox makes every consumer exactly-once" | Relays/replays can duplicate; consumers need idempotency |
| "Retrying a write after timeout is always safe" | Commit may have succeeded; needs stable IDs and reconciliation |
| "Quorum intersection always proves linearizability" | Also depends on protocols, clocks/versioning, topology, and read repair |
| "A strong read in region R2 sees an ACKed write in R1 immediately" | Cross-region replication/authority mode decides |
| "Majority writes make all eventual secondary reads fresh at once" | Read sessions/concerns and replica apply positions still matter |
| "RYW and serializable are the same guarantee" | RYW is per-session; serializable covers whole transaction histories |
| "Search queries immediately see an ACKed document index" | Refresh/PIT/search visibility differ |
| "An index having a tenant field means tenant isolation is safe" | Authz/tenant enforcement needs end-to-end testing |
| "Vector similarity is exact like primary-key equality" | ANN has its own recall/approximation and filter semantics |
| "Managed NoSQL eliminates operational risk" | Apps still manage query models, costs, RPO/RTO, and security |
| "Three replicas survive losing any single AZ" | Placement/voters/capacity and shared dependencies decide |
| "Lowest p99 is automatically the best database" | Hard invariants, durability, privacy, and TCO can outweigh speed |
| "All products with transactions are equivalent" | Scope, limits, isolation, and distributed cost vary |
| "A 4.3/5 score is objective proof" | Scores depend on weights, evidence, and scale; hard gates cannot be offset |
| "Just pick the database; CDC/cache/search are minor extras" | Every component adds cost, data copies, and consistency boundaries |

## 108. Thinking Process on One Page

```text
Business workflows and invariants
                |
                v
Access-pattern inventory
 (key, range, filter, traversal, search, aggregate)
                |
                v
Data modeling candidates
 (aggregate, partition/shard key, denormalized views)
                |
                v
Index and query-path candidates
 (primary, composite, GSI, inverted, geo, graph, ANN)
                |
                v
Transactional authority
 (single-key CAS, multi-key transaction, saga, outbox)
                |
                v
Consistency boundary per operation
 (ACK, RYW, quorum, session, replica, region, CDC)
                |
                v
Hard-gate evaluation
 (correctness, security, durability, residency, DR)
                |
            +---+---+
            |       |
          FAIL     PASS
            |       |
            v       v
       Redesign   Benchmark and TCO
                    |
                    v
             ADR + migration plan
                    |
                    v
             Production monitoring
                    |
                    v
          Reevaluate when needs change
```

### Four Connected Questions

1. **Model:** Which record/aggregate/partition is the authority for the data being read or written?
2. **Index:** Which physical path will the query traverse, at what cost and freshness?
3. **Transaction:** Which invariants need atomic mutations/transactions/workflows, and over what scope?
4. **Consistency:** After a write ACK, who observes what, from where, within how long, and under which faults?

If any of the four cannot be answered, the candidate is not yet sufficiently verified to finalize.

## 109. Example of a Well-Formulated Decision

Suppose the team chooses:

```text
Booking authority:
  Document database with conditional updates/transactions

Inventory authority:
  Dedicated reservation keys with verified no-oversell protocol

Search:
  Elasticsearch/OpenSearch projection
  from source changes, with freshness SLO

Cache:
  Redis for non-authoritative catalog reads

Analytics:
  Event/batch read model with explicit snapshot timestamp
```

This is **not an absolute recommendation** for every application; it merely illustrates writing a scoped choice.

### Explanation Across Four Axes

- **Model:** Booking is a document aggregate; Inventory authority is separated because multiple bookings contend for the same resource.
- **Indexes:** Compound index for My bookings, search projection for full-text/geo; do not force one index to do everything.
- **Transactions:** Booking status uses conditional updates; inventory invariants go through a tested protocol; payments use idempotency and durable workflows.
- **Consistency:** Post-write My bookings reads from an RYW-compliant route, search has a freshness bound, catalog cache permits staleness, and payment status must never misreport.

### Evidence Required Before Production

1. Concurrent oversell tests show zero confirmed violations.
2. Booking Q1/Q2 and search Q3 hit p99 under representative load.
3. Search CDC catch-up meets freshness SLO, including updates/deletes.
4. ACKed business writes survive leader/AZ failover per RPO.
5. Client reconnects/session switches preserve RYW per app contract.
6. Backups/restores/KMS/cutover rollbacks rehearsed.
7. TCO and operational owners approved.

If a critical piece of evidence is missing, mark **INCONCLUSIVE or conditional rollout**, never paint it green by saying "the technology supports it out of the box".

## 110. Conclusion

There is no single label **"best NoSQL"** for every workload. The right decision is transparent about **access models, index paths, transaction authority, and consistency scope**, along with operational boundaries.

Core principles:

1. **Start from queries and invariants**, not from database names.
2. **Choose partition/aggregate boundaries for both reads and atomic writes.** A data model great for Q2 may make Q4 hard; balance both.
3. **Indexes carry cost and freshness semantics.** GSI/search/ANN are not identical index types with identical consistency.
4. **Transactions must state exact scope.** Single-key, multi-document, multi-shard, and multi-service workflows are not uniform.
5. **Conditional writes and idempotency matter deeply.** They prevent overselling, duplicate bookings, and unsafe timeout replays.
6. **Distinguish serializability, linearizability, RYW, causal, and eventual.** Each guarantee has its own scope.
7. **Quorums and replica counts do not replace proof.** Read modes, topology, versioning rules, and failure models govern observed data.
8. **Evaluate the full architecture.** Adding cache/search/CDC means adding consistency, privacy, cost, and recovery boundaries.
9. **Hard-gate-first, benchmark-second.** Never let pretty latency scores offset data, access-control, or durability violations.
10. **Record evidence and decisions in an ADR.** When data, load, or requirements shift, you will know what to re-evaluate.

The final question to ask during selection:

> **"For every critical operation, which storage unit holds the data, which index does the query use, which transaction or authority protects the invariant, and what states can different readers observe after a successful write—even under replica lag, reconnects, or failure-domain loss?"**

When the answer has a **clear model, quantitative query plans, invariant tests, consistency histories, failure drills, and operating costs**, choosing NoSQL stops being a gut-feel debate. It becomes an **architectural decision that can be verified, compared, and defended with evidence**.
