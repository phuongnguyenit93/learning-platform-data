# Criteria for Migrating to a Dedicated Store When Limits Are Exceeded

In the **SPRING_DATA_KEY_VALUE** module, `KeyValueTemplate`, repositories, and the Map adapter make it easy to practice entity, keyspace, and ID modeling with minimal configuration. The Map adapter stores data in the Java process memory, making it well suited for demos, testing, and regenerable temporary state. Once an application begins requiring durable data, sharing across multiple instances, indexed queries, or capacity beyond what fits comfortably on the heap, you must evaluate migrating to a dedicated data store.

There is no fixed record count at which every application must leave Map. The decision should be based on business requirements, metrics measured under realistic workloads, and operational constraints. A keyspace of a few thousand large entities can strain memory more than a keyspace of millions of tiny values; a low-query application can tolerate longer Map scans than an API with strict latency SLAs.

## 1. Understanding the Limits of the Map Adapter

The Map adapter stores entries on the JVM heap. Each entry is organized by keyspace and ID, but data is not automatically shared across processes and does not survive process termination.

```text
Application instance A                  Application instance B
┌──────────────────────────┐             ┌──────────────────────────┐
│ JVM heap                 │             │ JVM heap                 │
│ MapKeyValueAdapter       │             │ MapKeyValueAdapter       │
│ customers: c-001 -> ...  │             │ customers: c-001 -> ...  │
└──────────────────────────┘             └──────────────────────────┘
       isolated data                            isolated data
```

Two instances can share the same `customers` keyspace name while each holds its own separate Map. Writing to instance A does not make the change visible to instance B. When instance A stops, entries living only in A's heap are lost unless the application has its own export or persistence mechanism.

Key limits to evaluate:

- **Capacity:** data and auxiliary objects occupy heap; there are no built-in business capacity caps or automatic eviction policies.
- **Durability:** an in-heap Map does not provide persistence, backups, or restores.
- **Sharing:** multiple JVMs do not share a single Map.
- **Querying:** filtering by property may require scanning the keyspace; sorting and pagination can allocate temporary collections.
- **Concurrency:** Map structures may support thread-safe individual operations, but do not automatically provide multi-record transactions or multi-instance writer coordination.
- **Operations:** data, monitoring, backups, recovery, and upgrades are tightly coupled to the application lifecycle.

The Map adapter remains a sensible choice when those limits match your purpose. Migrating stores only makes sense when the new backend solves a concrete requirement the application is facing.

## 2. Signs the Application Is Exceeding Limits

Consider migrating stores when one or more of the following symptoms appear regularly with real impact:

| Symptom | What Is Happening | Risk of Staying on Map |
|---|---|---|
| Heap grows continuously with data | Entities and child objects accumulate in the JVM | Prolonged GC pauses or `OutOfMemoryError` |
| Query p95/p99 exceeds SLO | Scanning, filtering, or sorting takes too long | Slow requests, timeouts, and reduced throughput |
| Requests allocate large collections | Concurrent queries create temporary allocations | GC pressure and latency spikes |
| Multiple instances must read/write together | Each JVM has its own Map | Data diverges across replicas |
| Data must survive restarts | State lives only on the heap | Data loss when processes stop |
| Backups/restores or auditing needed | No independent store for data operations | Difficult recovery and compliance gaps |
| Queries need indexes or complex filters | Map adapter must inspect many entries | CPU scales with keyspace size |
| Atomic updates or transactions needed | Read-check-write spans multiple operations | Lost updates or inconsistent state |
| Strict TTL/retention requirements | Data needs expiration, cold storage, or policy deletion | Data occupies memory or outlives requirements |

A single symptom does not necessarily mandate changing stores. For example, a heap spike may stem from a memory leak elsewhere; slow queries may result from an expensive comparator or repeated calls in code. Before replacing the backend, pinpoint the root cause with metrics and profiling.

## 3. Capacity and Memory Criteria

Do not assess capacity by entity count alone. Account for object size, child objects, keys, Map structures, temporary collections, and concurrent requests.

A simple heap budgeting model:

```text
Required heap
  = application baseline
  + stored Map data
  + peak-load temporary allocations
  + headroom for GC, bursts, and growth
```

This is a planning model, not an exact measurement formula. Map data can hold references to large object graphs; an entity with nested collections or long string payloads consumes far more memory than a compact record.

Collect the following measurements:

- Heap used/committed at steady state and peak load.
- Approximate size of each entity type and child object count.
- Entry counts per keyspace and daily/weekly growth rates.
- Allocation rate during `findAll`, filtering, counting, sorting, and pagination.
- GC pause frequency and duration.
- Free heap headroom at peak load and during deploys/rolling restarts.

If data occupies most of the heap and growth is unbounded, raising `-Xmx` only delays the inevitable. Once required heap approaches safe container or host limits, an off-heap or external store becomes a better fit.

## 4. Query Performance Criteria

Maps suit ID lookups when the adapter uses an appropriate hash structure. However, property queries may have to scan the keyspace if no secondary indexes exist. Sorting and pagination may require materializing results in memory.

Measure workloads individually rather than relying on one aggregate benchmark:

| Workload | Metrics to Track | Question to Answer |
|---|---|---|
| `findById` / `existsById` | p50/p95/p99, throughput | Do ID lookups meet SLAs? |
| Single-property filter | Latency, CPU, inspected entity count | Does the query scan the entire keyspace? |
| Multi-condition filter | CPU and latency by condition count | Can input data be narrowed or are indexes needed? |
| `count()` | Latency and call frequency | Does the adapter read Map size or iterate? |
| Conditional count | Latency and allocations | Does it trigger an extra full scan? |
| Full sort | CPU, temporary heap, and GC | Does sorting fit within budget? |
| First page / deep pages | p95/p99 by offset | Does cost spike on deep pages? |
| Concurrent queries | Throughput, queueing, and GC | Does concurrent load degrade the whole system? |

Define SLOs for each critical path, such as p95/p99 latency and minimum throughput. When Map repeatedly breaches SLOs under expected load and application-level optimizations are insufficient, you have clear evidence to evaluate a backend with a suitable query engine and indexes.

Do not apply a single millisecond or entity-count threshold across all projects. Different SLAs, hardware, object sizes, read/write ratios, and query patterns yield different cutoffs.

## 5. Durability and Data Recovery Criteria

If data retains value after the process stops, an in-heap Map adapter cannot satisfy that requirement without an external persistence mechanism.

Ask:

1. Is losing all data on restart or crash acceptable?
2. Are scheduled backups and tested restore procedures required?
3. Is replication or failover required when a node fails?
4. What is the maximum acceptable data loss window (RPO)?
5. How quickly must the system recover (RTO)?
6. Are there retention, audit, legal hold, or policy-driven deletion requirements?

If the answers demand verifiable recoverability, choose a backend with persistence, backup/restore capabilities, and operational tooling meeting those targets. A service marketed as in-memory may still support persistence, but actual durability depends on specific configuration, replication, and operations; never infer durability from a product name alone.

## 6. Data Sharing and Multi-Instance Scaling Criteria

When deploying multiple replicas for higher throughput or availability, local Map state becomes an architectural problem. Each replica holds independent state, so a load balancer can route two consecutive requests to two instances and get two different answers.

When multiple instances must operate on a shared dataset, use a shared backend or an architecture with explicit synchronization. Evaluate the backend on:

- Read-after-write consistency.
- Behavior when reading from lagged replicas or caches.
- Atomic updates / conditional writes.
- Transactions and isolation if business logic requires multi-operation atomicity.
- Fault tolerance and recovery when backend connectivity drops.
- Connection pooling, client limits, and scalability under load.

A distributed lock can coordinate certain operations, but it does not replace persistence or transactions. In-JVM `synchronized` blocks and `ReentrantLock`s do not coordinate across separate instances.

## 7. Query and Data Structure Criteria

Choose a backend based on primary access patterns, not merely the label "key-value."

| Data Need | Store Type to Evaluate | Why |
|---|---|---|
| Exact key lookup, small state updates, low latency | Dedicated key-value store | Optimized for key access; may offer TTL/atomic commands depending on product |
| Relationships across entities, joins, and constraints | Relational database | Supports relational modeling, constraints, and transactions |
| Document-shaped entities, evolving schemas | Document database | Field queries and indexing on documents |
| Text search, relevance scoring, and faceting | Search engine | Provides inverted indexes and specialized search features |
| Time-series data and windowed aggregations | Time-series database | Optimized for time-ordered ingestion and queries |
| Files, images, or large payloads | Object storage paired with a metadata store | Avoids keeping large blobs in Maps or business records |

Do not force all data into a key-value store if business logic requires joins, constraints, or multi-dimensional queries. Conversely, you do not always need a relational database for small state that only needs key-based reads/writes. Match the store to access patterns and data guarantees.

## 8. Decision Matrix: Stay on Map or Migrate Stores?

The matrix below helps structure the evaluation:

| Criterion | Stay on Map When | Migrate Stores When |
|---|---|---|
| Purpose | Demos, tests, ephemeral cache, regenerable data | Business data with long-term value |
| Capacity | Strictly bounded and well within heap budget | Unbounded growth or causing heap/GC pressure |
| Querying | Mostly by ID, small dataset, simple filters | Heavy property queries needing native indexes/sorting/paging |
| Latency | Meets SLO under expected load | p95/p99 exceeds SLO even after reasonable optimization |
| Sharing | A single JVM suffices | Multiple instances need shared state |
| Concurrency | Simple operations scoped to one process | Atomic updates/transactions needed across writers |
| Recovery | Data can be regenerated | Backups, restores, replication, and RPO/RTO needed |
| Operations | No separate store administration required | Monitoring, retention, auditing, and data ops required |

You do not need to migrate the entire application at once. You can keep Map for caches or ephemeral state while moving entities that require durability to a dedicated backend.

## 9. Quantitative Assessment Before Deciding

A sound decision rests on measured metrics and system-defined thresholds. You can build an assessment table such as:

| Category | Baseline to Measure | Action Threshold |
|---|---|---|
| Heap | Steady-state heap, peak, headroom | Hitting safety budget or climbing uncontrollably |
| GC | p95/p99 pauses, GC frequency | Impacting SLO or throughput |
| Latency | p50/p95/p99 per query | Breaching SLO at expected load |
| Throughput | Requests/second, concurrency | Failing to handle growing demand |
| Queries | Scan ratio, sorts, counts, deep pages | Requiring indexes/cursors Map cannot provide |
| Durability | RPO/RTO, backup/restore tests | Requirements exceed Map capabilities |
| Availability | Instance count, failover | Shared state and node recovery required |
| Cost | Infrastructure, ops, development | Cost of tuning Map exceeds cost of an appropriate backend |

For example, an application might target p95 under 100 ms for list queries, keep heap below 70% of allocation during peak hours, and tolerate zero loss of confirmed data. These are only illustrations of defining thresholds; actual values must come from your system's SLOs and business requirements.

## 10. Optimizing Map Before Migrating Stores

Before swapping backends, check whether the problem can be solved by adjusting workload patterns:

- Look up by ID when the use case already has the ID instead of calling `findAll` and filtering.
- Cap page sizes and avoid building full lists unnecessarily.
- Omit sorting when the UI does not need that order; add tie-breakers when paginating.
- Shrink entities and avoid retaining unnecessarily large object graphs or payloads.
- Delete temporary data along business lifecycles and enforce capacity bounds.
- Cache aggregated results if invalidation policies and staleness lag are acceptable.
- Avoid repeating identical queries within one request or across service layers.
- Re-measure after every change to confirm effectiveness.

If optimizations still fall short of requirements, the case for migration is clear. Do not over-engineer a Map adapter for workloads naturally handled by a backend with indexes or transactions.

## 11. Selecting a Target Store by Access Pattern

Describe core operations before choosing a technology:

| Access Pattern | Design Questions |
|---|---|
| Get/put by ID | Are low latency, TTL, or atomic increments required? |
| Multi-field filtering | Are indexes, compound indexes, or query expressions needed? |
| Relational reads | Are joins, foreign keys, or multi-entity transactions needed? |
| Reading large lists | Are cursors, streaming, or keyset pagination needed? |
| Concurrent updates | Are CAS, versioning, conditional updates, or transactions needed? |
| Change history | Are audit logs, event history, or temporal data needed? |
| Large payloads | Should object storage be separated from metadata? |

Examples:

- Session state or distributed caches may suit a key-value store with TTL and replication.
- Customer profiles with rich relationships and constraints may suit a relational database.
- Product catalogs with flexible attributes and multi-field queries may suit a document database.
- Relevance-ranked searches over names/descriptions may call for a dedicated search engine.

These examples are directional only. Weigh consistency, load, operational expertise, cost, and ecosystem maturity for each backend before deciding.

## 12. Preserving Application Abstractions During Backend Migration

If services depend directly on `KeyValueTemplate` or module-specific repository interfaces, swapping stores can ripple across many classes. Reduce coupling using an application-defined port:

```java
public interface CustomerStore {

    Optional<Customer> findById(String id);

    Customer save(Customer customer);

    void deleteById(String id);
}
```

The service depends only on the port:

```java
@Service
public class CustomerService {

    private final CustomerStore customerStore;

    public CustomerService(CustomerStore customerStore) {
        this.customerStore = customerStore;
    }

    public Customer getRequired(String id) {
        return customerStore.findById(id)
                .orElseThrow(() -> new CustomerNotFoundException(id));
    }
}
```

The Map adapter can implement `CustomerStore` in tests or demos; the new adapter implements the same port using the target backend's repository or API. If access patterns evolve, update the port deliberately rather than forcing the new store to emulate every quirk of the old backend.

Do not build an overly generic abstraction just to hide every difference between stores. A good abstraction models the application's actual use cases and lets the backend execute them naturally.

## 13. Preparing Data and Mappings for the Target Store

Before migrating, inventory each entity:

| Item | Details to Record |
|---|---|
| Entity type | Type name and current keyspace |
| ID | ID type, generation strategy, and uniqueness rules |
| Schema | Fields, nested objects, enums, date/time, and version |
| Volume | Entry count, average and maximum sizes |
| Access patterns | Get, put, delete, query, sort, count, pagination |
| Consistency | Read-after-write, atomic updates, and transactions |
| Lifecycle | TTL, retention, deletion, and archiving |
| Ownership | Which system is the source of truth |

Define the conversion plan:

- Which table, collection, namespace, or key prefix each old keyspace maps to.
- Whether IDs stay unchanged or require transformation.
- Which fields need indexes or constraints.
- Whether existing data needs schema migration.
- How to handle duplicate IDs, missing fields, corrupt payloads, and invalid records.
- How to preserve timestamps, timezones, enums, and numeric types.

Do not assume keyspace names automatically map one-to-one to table or collection names. The target backend's storage model may differ and require explicit mapping.

## 14. Controlled Migration Workflow

A migration workflow typically includes these steps:

```mermaid
flowchart TD
    A[Measure workload and validate requirements] --> B[Choose backend and design mapping]
    B --> C[Prepare schema/indexes/backups]
    C --> D[Implement target adapter or repository]
    D --> E[Contract + integration tests]
    E --> F[Export/backfill existing data]
    F --> G[Reconcile counts and contents]
    G --> H[Trial run or shadow reads]
    H --> I[Monitored cutover]
    I --> J[Monitor and confirm stability]
    J --> K[Retire old read/write paths when safe]
```

### Step 1: Verify the Data Source

If the Map only holds a cache or regenerable data, do not migrate it as an authoritative data source. Rebuild the cache from the source of truth once the new backend is ready.

If the Map holds valuable live data inside a running process, determine how to export it and when to snapshot it. Because Maps do not survive restarts, never treat one as the sole safe store for critical data.

### Step 2: Prepare the Target Backend

Create namespaces/schemas, indexes, access permissions, connection pools, timeouts, backups, and monitoring. Test restore procedures before loading critical data.

### Step 3: Migrate and Reconcile Data

Export each keyspace, transform payloads, write to the target backend, and reconcile record counts, IDs, checksums, or key business fields. Capture failed records in a separate list so they can be repaired and reprocessed.

### Step 4: Shadow Reads or Trial Runs

You can read from the new backend in parallel to compare results against the current source. Do this only when cost and consistency permit; never let shadow reads degrade the primary flow's SLA.

### Step 5: Cutover

Switch reads/writes to the new backend at a controlled point. Monitor errors, latency, throughput, data discrepancies, and connection pools. Keep a rollback plan ready if cutover fails.

### Step 6: Complete Migration

Decommission the old adapter only after confirming data completeness, flow stability, and recoverability. Clean up old data according to retention and security policies.

## 15. Being Careful with Dual-Writes

Writing simultaneously to Map and the new backend can ease gradual transitions, but two separate writes are not automatically atomic. A write can succeed in backend A and fail in backend B, creating divergence.

If dual-writes are unavoidable, define:

1. Which system is the source of truth during the transition window.
2. Write ordering and behavior when one side fails.
3. How to retry without creating duplicates or overwriting newer data.
4. How to record unsynchronized items and reconcile them.
5. When writes to the old source stop.

A transactional outbox only provides appropriate guarantees when both the data store and outbox share a backend-supported transaction. An in-heap Map adapter does not provide a durable transactional outbox on its own. For critical systems, prefer write-freeze migration windows, durable change logs, or backend-supported replication.

## 16. Rollback Plan and Data Integrity

Design the rollback plan before cutover. Determine:

- Can reads be switched back to the old backend?
- While running on the new backend, does data continue changing?
- If rolling back, how are new changes synced back to the old source?
- Is there a snapshot/backup taken at cutover?
- Who signs off on data integrity and the rollback cutoff window?

If the old Map stops receiving updates after cutover, it quickly becomes stale. You cannot simply flip configuration back and expect newly written data to still be there. Reverse migration or replay from a change log may be required.

Define migration acceptance criteria:

- Record counts match per keyspace.
- IDs and critical relationships are preserved.
- Checksums or key field checks show zero discrepancies.
- Business queries return identical results on comparison datasets.
- Zero serialization errors or silently skipped records.
- Backup and restore on the new backend have been tested.

## 17. Testing the New Backend

Do not stop at testing that the application boots and the repository can `save`. Test the business contracts the service relies on:

| Test Group | Coverage |
|---|---|
| CRUD | Save, find, exists, delete, and duplicate-ID behavior |
| Mapping | Keyspaces, IDs, nested fields, enums, date/time, and converters |
| Querying | Equality, ranges, AND/OR, null semantics, and indexes |
| Sorting/pagination | Stable ordering, first/deep pages, cursors if applicable |
| Concurrency | Conditional updates, lost updates, and transactions |
| Failure | Timeouts, lost connections, retries, partial failures |
| Durability | Restarts, backups, restores, and failover |
| Security | Authentication, authorization, tenant isolation, and TLS |
| Capacity | Rising load, large datasets, and concurrent clients |

Maintain a contract test suite comparing the old adapter and new backend for behaviors where the application expects equivalence. Do not force the new backend to mimic Map limitations if doing so sacrifices the target store's capabilities.

## 18. Costs and Operational Readiness

A dedicated store resolves Map's limits, but introduces another component to operate. Account for total cost:

- Infrastructure and storage capacity.
- Backups, replication, networking, and egress.
- Connection pooling, monitoring, and alerting.
- Security, credential rotation, and access management.
- Version upgrades, schema migrations, and incident response.
- Team skill set and familiarity with the backend.
- Development effort for adapters, tests, and migration execution.

If data is small, regenerable, and needs no sharing, operating a dedicated backend may cost more than it returns. If data is a business source of truth, backup, recovery, and consistency costs are foundational requirements rather than mere performance tuning.

## 19. Decision Example for a Customer Management App

Suppose an application starts with `CustomerRepository` backed by the Map adapter:

```java
public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    Iterable<Customer> findByStatus(String status);
}
```

Initially, the application runs as a single instance with a few thousand customers, regenerates data at startup, and queries primarily by ID. The Map adapter works well for a demo or development environment.

Later, requirements change:

- Customer records are business data that must survive restarts.
- Multiple replicas must read and write concurrently.
- Admin screens filter by status, region, and creation time.
- Reports require stable sorting and pagination.
- The system has latency SLAs and backup/restore requirements.

These new requirements disqualify Map as the primary data source. The team selects a backend based on query and consistency needs: a relational store if relationships and constraints are needed; a document store if document modeling and field filtering fit better; or a dedicated key-value service if access remains primarily key-based with distributed state.

The service can keep depending on the application-defined `CustomerStore`, while the new adapter uses the target backend's repository or API. This minimizes changes in the business layer without eliminating mapping, migration, testing, and operational work.

## 20. Store Migration Decision Checklist

| Question | Required Evidence |
|---|---|
| Does Map still fit the purpose? | Is data regenerable and single-JVM scope acceptable? |
| Is there enough heap headroom? | Peak heap, allocation rate, GC pauses, and data growth |
| Do queries meet SLOs? | p95/p99 per query type and concurrency level |
| Are native indexes or pagination needed? | Query workload and actual scan/sort costs |
| Is persistence required? | RPO/RTO, backup/restore, and retention policies |
| Are multiple instances required? | Shared state and consistency requirements |
| What scope of atomicity is needed? | Single key, single entity, multi-entity, or multi-service |
| Which store matches access patterns? | Key-value, relational, document, search, time-series, or object storage |
| Is the migration controllable? | Inventory, backfill, reconciliation, cutover, and rollback |
| Can the team operate the backend? | Monitoring, backups, security, upgrades, and incident runbooks |
| Is total cost justified? | Infrastructure and operational costs vs. achieved benefits |

## 21. Concise Decision Process

1. Determine whether Map holds ephemeral state or long-lived business data.
2. Measure heap, GC, latency, throughput, and query costs under realistic load.
3. Compare measurements against SLOs, RPO/RTO, and growth projections.
4. Optimize access patterns where possible: ID lookups, bounded page sizes, reduced materialization, and temporary data cleanup.
5. If limits are still exceeded, choose a store type matching your data model and primary queries.
6. Extract an application port if services should remain decoupled from a specific Spring Data module.
7. Design mapping, indexes, consistency, backups, and migration before cutover.
8. Run contract/integration tests, reconcile data, and monitor the new backend.
9. Retire Map only after verifying data completeness and rollback readiness.

Migrate away from the Map adapter when capacity, query performance, durability, multi-instance sharing, or atomicity requirements exceed what an in-JVM Map can provide. Base the decision on SLOs and measured metrics rather than a universal record-count threshold. Pick a target store aligned with access patterns, plan migration and rollback, and verify both data and behavior before cutover. Map remains valuable for ephemeral data, testing, and regenerable caches; dedicated stores fit when applications need a data platform built for long-term operations.
