# Evaluating Durability, Data Sharing, and Multi-Process Scaling Requirements

Before choosing a `KeyValueAdapter` for an application, answer three independent operational questions: must data survive process termination, do multiple instances need to see the same state, and must load be distributed across multiple processes? An in-memory store can be very fast and suitable for temporary data, but it does not automatically provide durability or state sharing across instances.

In `SPRING_DATA_KEY_VALUE`, `KeyValueTemplate`, `KeyValueOperations`, and Repositories provide a unified abstraction for keyspace/key/value operations. This abstraction allows an application to swap backends at the storage layer, but it does not turn an in-memory adapter into a durable store, synchronize Maps across JVMs, or guarantee scale-out capability. Those guarantees come from the adapter, the backend, and operational deployment design.

## 1. Separating Three Requirements: Durability, Shared State, and Scale-Out

These three requirements often appear together, yet they are not synonymous:

| Requirement | Core question | Example |
|---|---|---|
| Durability | Does data remain after a process, machine, or backend restart? | Customer profiles must remain after deploying a new release |
| Shared state | Do multiple instances read and update the same dataset? | Two nodes behind a load balancer serve the same session |
| Scale-out | Can you add processes to increase capacity while preserving correct data behavior? | Increasing application instances from 2 to 8 |

An application may hold temporary data used within a single process with no recovery needed; in that case, the Map adapter is a reasonable choice. Another application needs durable data while running only one instance; it needs a durable storage backend, though not necessarily multi-instance sharing. If both durability and scale-out are required, the backend must be accessible by multiple processes and have an appropriate recovery policy.

## 2. Operational Limitations of `MapKeyValueAdapter`

`MapKeyValueAdapter` stores data in a Map structure inside the process memory. It is useful for learning, testing, temporary data, or certain regenerable internal tasks. Characteristics to account for:

- Data is lost when the process terminates unless the application has its own durable persistence mechanism.
- Each JVM has its own memory and Map; two instances do not automatically see each other's data.
- Restarts or redeployments can result in an empty state.
- Scaling out by adding instances can leave the same key holding different values on different nodes.
- Concurrency mechanisms are confined to that implementation and JVM; they are not distributed coordination.
- Capacity is bounded by the heap and resources of the machine running the application.

Example Map adapter configuration for a local environment:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
@Profile("local")
public class LocalKeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

The `local` profile restricts this configuration to the development environment. Adding `@Profile` does not automatically create a durable backend for other environments; production needs its own adapter/backend configuration, and that exact configuration must be tested.

## 3. Questions to Finalize Before Choosing a Backend

Do not choose a backend based solely on a single-node write-speed benchmark. Gather requirements across these categories:

| Category | Questions to answer | Related metrics or decisions |
|---|---|---|
| Data value | Does data loss cause financial loss, lost business state, or just regeneration? | Criticality, retention period, whether data is regenerable |
| RPO | How much data loss before a failure is acceptable? | Recovery Point Objective |
| RTO | How quickly must the application return to service? | Recovery Time Objective |
| Sharing scope | One process, multiple processes on one host, or multiple hosts? | Instance count, network zones, multi-region |
| Consistency | Must a read right after a write see the new value? | Read-after-write, eventual consistency, versioning |
| Load | How many reads/writes per second, value sizes, and peak traffic? | Throughput, p95/p99 latency, memory/storage growth |
| Queries | Lookup by ID only, or filtering/sorting by properties? | Indexes, query support, scan cost |
| Recovery | Are backups, restores, and recovery drills in place? | Backup frequency, restore time, data validation |
| Operations | Who monitors the backend, capacity, errors, and upgrades? | Monitoring, alerting, ownership, runbooks |

An RPO of zero is a very demanding requirement and must be proven by write/commit semantics, replication, and failure tests. Never claim a system has "zero data loss" merely because the backend has replication or persistence enabled.

## 4. Common Deployment Topologies

```mermaid
flowchart TD
    subgraph A[Single process - ephemeral]
        A1[Application] --> A2[MapKeyValueAdapter]
        A2 --> A3[(JVM Heap)]
    end
    subgraph B[Multiple processes - local state]
        B1[Load balancer] --> B2[Instance 1]
        B1 --> B3[Instance 2]
        B2 --> B4[(Map 1)]
        B3 --> B5[(Map 2)]
    end
    subgraph C[Multiple processes - shared backend]
        C1[Load balancer] --> C2[Instance 1]
        C1 --> C3[Instance 2]
        C2 --> C4[KeyValue adapter]
        C3 --> C5[KeyValue adapter]
        C4 --> C6[(Shared backend)]
        C5 --> C6
    end
```

| Model | Data across instances | After restart | When suitable |
|---|---|---|---|
| Single JVM + Map | Accessed by one instance | Lost without custom durable storage | Demos, tests, temporary caches, regenerable data |
| Multiple JVMs + one Map per JVM | Not shared; each node has independent state | Each Map starts fresh independently | Only when data is strictly node-local and consistency is not required |
| Multiple JVMs + shared backend | Instances access the same data store | Depends on backend persistence and HA | Multi-instance applications needing shared state |
| Local cache + durable data source | Cache per node; shared primary source | Cache may be lost and repopulated | Read-heavy workloads accepting clear invalidation/TTL strategies |

Model C only shares data if instances actually connect to the same backend/namespace and use the same key rules, serializer, and schema. Simply sharing a Repository name or using the Spring Data abstraction is not enough to create shared state.

## 5. Sticky Sessions Do Not Turn a Map into a Shared Store

Sticky sessions can keep a client pinned to the same instance for a period of time, but they do not solve the underlying problems:

- An instance can restart, be replaced, or lose connectivity.
- Background requests, schedulers, or message consumers may run on another node.
- Clients can switch nodes after a deployment or failover.
- Two nodes still do not share the same Map.
- Sticky routing alone provides no backup/restore mechanism.

Sticky sessions are a request-routing policy. They are not data replication, transactions, or durability. If state must survive node switches, store it in a shared backend or redesign data so each instance can safely regenerate it.

## 6. Choosing Durability Levels by RPO/RTO

Durability spans a spectrum from ephemeral heap data to backends with logs, snapshots, and replication. Specific mechanisms differ across technologies, yet the operational questions remain similar:

| Level | General mechanism | Remaining risk |
|---|---|---|
| Volatile memory | Held only in process RAM | Lost when process/machine stops |
| Periodic snapshot | Captures state periodically | Changes after the latest snapshot can be lost |
| Append-only log / write-ahead log | Logs changes for recovery | Depends on flush timing, fsync, and replay policy |
| Replicated storage | Copies data to other nodes | Replication does not always mean records are durable on every replica |
| Backup + tested restore | Stores recoverable copies | Backups may be stale, corrupted, or too slow to meet RTO |

A backend may combine snapshots, logs, and replication. Read the backend's exact guarantees regarding write acknowledgment timing, failover conditions, and resilience against power loss or zone failure. If an application uses Redis, for example, evaluate RDB/AOF configuration, fsync policy, replication, and backups for the deployed Redis version; using Spring Data Redis Repositories does not by itself configure these policies.

## 7. Sharing a Backend Does Not Automatically Guarantee Business Consistency

When multiple instances access a backend, they can concurrently read and write the same key. That solves physical state sharing, but you still must decide how to handle concurrent updates.

For example, two requests both read a balance of 100, each subtracts 10, and each writes 90. The final result can end up as 90 instead of 80 if both operations are unprotected read-modify-write sequences. A shared backend does not automatically prevent lost updates.

Mechanisms to consider:

- Atomic increment/decrement or single-operation updates provided by the backend.
- Compare-and-set or optimistic locking using versions.
- Transactions if the backend and adapter truly participate in the same transaction.
- Distributed locks when clearly justified, with proper leases/fencing.
- Idempotency keys to handle retries after timeouts or message redelivery.
- Data designs that avoid read-modify-write when possible.

Do not assume `@Transactional` automatically provides isolation for every `KeyValueAdapter`. Verify that the transaction manager, adapter, and backend support the required semantics.

## 8. Planning Keyspaces When Multiple Applications and Tenants Share a Backend

When multiple services, environments, or tenants share a backend, keyspaces must avoid collisions and support operations. A key convention might look like:

```text
<environment>:<application>:<tenant>:<keyspace>:<id>
prod:customer-api:tenant-42:customers:C-100
```

This is an example physical key convention; exact representation depends on the adapter. Principles:

- Separate `dev`, `staging`, and `prod` environments to avoid overwriting data by mistake.
- Include tenant in the namespace if a backend is shared across multiple tenants.
- Keep keyspace names stable and documented.
- Define ID encoding, delimiter characters, and key length limits.
- Have a versioning or migration plan when changing key formats.
- Never embed sensitive information directly in keys if keys can appear in logs or monitoring.
- Verify tenant context in services; namespaces do not replace authorization.

If the adapter already prepends a prefix or keyspace, do not prepend it a second time at the service layer. Keep key-composition rules in a single place so reads, writes, and deletes always target the exact same address.

## 9. Serializers and Schemas Must Match Across Instances

A shared backend works properly only if all instances interpret values under the same contract. If one node writes JSON using a new schema while another node understands only the old schema, a rollout can cause read failures or data corruption.

Before scaling multiple versions concurrently, align on:

- Serializer, encoding, and data types for keys and values.
- Schema versioning and how old/new versions read data.
- Enum codes, date/time formats, decimal precision, and null/missing semantics.
- Keyspace naming and ID generation.
- Handling of added fields, removed fields, and unknown fields.
- Deployment ordering when two versions run side by side during a rolling update.

A safe strategy is usually expanding the schema in a backward-compatible way first, deploying compatible readers, writing the new format, and only later removing old fields. Large migrations should support checkpoints, re-entrancy, and reconciliation.

## 10. Combining Local Cache with a Durable Data Source

Per-instance caches can reduce latency and backend load, but a local cache is a copy that can become stale. Define the source of truth and invalidation rules clearly.

```mermaid
flowchart LR
    A[Request] --> B[Application instance]
    B --> C{Local cache hit?}
    C -->|Yes| D[Return cache value]
    C -->|No| E[Shared durable store]
    E --> F[Read entity]
    F --> G[Update local cache]
    G --> D
    H[Write request] --> E
    E --> I[Invalidate/update cache per policy]
```

Common options:

- **Cache-aside:** read cache first; on a miss, read backend and populate cache. On successful backend write, invalidate/update the cache.
- **TTL:** bounds how long a cached copy can remain stale, though it does not guarantee every node sees writes immediately.
- **Event invalidation:** broadcast events so nodes clear caches; requires reliable delivery and idempotent handling.
- **Versioned cache keys:** attach a version to cache keys to avoid serving stale data after version changes.

If data requires consistent read-after-write, define how the writing node causes caches on other nodes to update or be bypassed. Never use the Map adapter as the source of truth for data that must be shared and recovered.

## 11. Horizontal Scaling and Backend Limits

Adding application instances increases capacity only if the backend can handle the extra load too. During scale-out, bottlenecks can shift to:

- Connection counts and connection pools to the backend.
- Read/write throughput and backend command limits.
- Hot keys or unevenly distributed keyspaces.
- Queries requiring scanning many values or sorting in memory.
- Secondary indexes increasing write cost and storage usage.
- Large payloads inflating network traffic, serialization cost, and GC.
- Replication lag or failovers altering latency/consistency.

Measure load end-to-end, not just how many requests a single instance can handle. Benchmark with the expected number of instances, realistic data sizes, and realistic query patterns. If the backend does not scale with the application, adding nodes may only increase contention and timeout errors.

## 12. Data Partitioning and Cross-Key Operation Limits

When a single backend cannot meet capacity or throughput demands, data may need to be partitioned/sharded. A partitioning strategy can be based on tenant, customer ID, or key hash.

Before partitioning, establish:

1. Which key determines the partition, and is that rule stable?
2. Do queries always know the partition key, or must they search across multiple partitions?
3. Does a single business operation update multiple partitions?
4. How are keys migrated when the partition count changes?
5. Are backup/restore and disaster recovery performed per partition or across the entire dataset?

Partitioning can improve scale, but it complicates global queries, multi-key transactions, and operations. `KeyValueOperations` does not automatically provide distributed queries or cross-shard transactions. Those capabilities must be implemented by the backend, adapter, or application orchestration.

## 13. Failure Handling and Recovery

An operational design must plan for common failure scenarios:

| Incident | Impact on local Map | Impact on shared backend | Preparation required |
|---|---|---|---|
| Application process restart | Map loses data | Data survives per backend durability | Readiness checks, reconnect logic, recovery tests |
| Loss of one application instance | Local state on that node is lost | Other instances continue using the backend | Health checks, load balancer, graceful shutdown |
| Backend unavailable | All adapter operations may fail | Multiple instances affected together | Timeouts, circuit breakers, bounded retries, degraded mode |
| Backend failover | Not applicable to single-process Map | Possible brief interruption or replication lag | Verify failover semantics and consistency |
| Accidental data deletion | No copy unless persisted separately | Requires appropriate backup/restore or replica | Backups, retention, access control, restore runbook |
| Schema mismatch | Objects in heap match the process version | Instances on different versions may read/write differing formats | Backward compatibility and rollout plan |
| Capacity full | Heap/GC pressure or OOM | Backend rejects writes or latency spikes | Capacity alerts, quotas, retention, and load shedding |

Retries must be bounded and applied only when an operation is safe to re-run. A timeout does not prove the backend did not execute the write. For non-idempotent operations, use idempotency tokens or reconciliation steps.

## 14. Backups, Restores, and Verifying Durability

A backup is valuable only if it can be restored. A procedure may include:

1. Defining which data and keyspaces are covered by backups.
2. Selecting snapshots/logs/backups matching backend capabilities and RPO.
3. Protecting backups, access permissions, and encryption keys.
4. Verifying integrity and retention.
5. Restoring into an isolated environment to avoid overwriting live data.
6. Reconciling counts, keyspaces, schema versions, and business invariants.
7. Measuring restore duration against RTO.
8. Writing runbooks and running periodic drills.

Replication does not replace backups: erroneous deletes or bad writes can be replicated to replicas. Snapshots also do not guarantee the newest data if snapshot intervals are long or logs have not been flushed according to policy.

With `MapKeyValueAdapter`, there is no default durable Map backup/restore. If an application needs to persist Map state to files, that is an application-implemented mechanism requiring atomic writes, format versioning, corruption handling, locking, and recovery. Once requirements span multiple processes or critical durability, it is usually better to choose a backend built for those guarantees.

## 15. Operational Observability

Monitor both the application and the backend to catch issues before users are affected:

- Key/value counts per keyspace and growth rates.
- Read hit/miss, write/delete, and error rates per operation.
- p50/p95/p99 latency for adapters and backends.
- Timeouts, reconnects, connection pool saturation, and retry counts.
- Memory/heap usage, GC pauses, and OOM risk for local Maps.
- Backend memory/disk, replication lag, and persistence/backup status.
- Index sizes and query cost if the backend supports indexes.
- Cache hit ratio and stale-read indicators when using a local cache.
- Failover counts, restore drills, and actual recovery times.

Logs should include operation, keyspace, correlation ID, and error type. Avoid logging full values or secrets. Metrics should distinguish service, adapter, and backend errors so investigations do not stop at a generic `DataAccessException` message.

## 16. Migration Path from Map to a Shared Backend

If an application starts with the Map adapter and later requires durability or multiple instances, proceed step by step:

1. **Define the data contract:** keyspaces, IDs, schemas, converters, serializers, and null behavior.
2. **Audit existing API usage:** find code relying on Map-specific behavior, object references, or iteration order.
3. **Select a backend:** evaluate durability, shared access, queries/indexes, transactions, TTL, capacity, and operations.
4. **Create dedicated adapter/configuration:** ensure all instances use the same key format, serializer, and schema.
5. **Run contract tests:** run the same CRUD, query, error, concurrency, and mapping test suite against the new adapter.
6. **Prepare migration:** transfer data with checkpoints if legacy data must be kept; define the primary source of truth during cutover.
7. **Roll out multiple instances cleanly:** test read-after-write, duplicate requests, failover, and schema compatibility.
8. **Monitor and reconcile:** compare key counts, errors, latency, and business invariants before completing the cutover.

Do not run two independent write sources concurrently without arbitration rules. If dual-write is required during migration, include idempotency, retry/repair, and reconciliation to handle cases where only one backend succeeds.

## 17. Scenario-Based Selection Matrix

| Scenario | Initial choice | Conditions for acceptance |
|---|---|---|
| Demos, lessons, regenerable data | `MapKeyValueAdapter` | Data loss on restart is acceptable and scope is single-process |
| Per-instance local cache | Map or local cache | Another source of truth exists, with TTL/invalidation and policy-approved miss/stale rates |
| Single instance needing durable data | Adapter to a persistent backend | Backup/restore and RPO/RTO are verified |
| Multiple instances needing shared data | Adapter to a shared backend | Unified keys/schemas, connection/HA, and concurrency are tested |
| Multiple instances, zero critical write loss | Backend with appropriate durability/replication | Verify acknowledgments, commits, failover, and restore via fault testing |
| Large datasets, multi-property queries | Backend with appropriate indexing/querying | Query plans, index maintenance, and costs are measured |
| Cross-key invariants or atomic updates | Backend/API with transactions or atomic primitives | Atomicity scope matches business needs; concurrency tests exist |

## 18. Pre-Production Checklist

- [ ] Identified which data may be lost and which must be recovered.
- [ ] Finalized RPO, RTO, and data retention durations.
- [ ] Determined instance count and data-sharing scope.
- [ ] Not using a local Map as the primary data source for multiple instances needing shared state.
- [ ] Selected a backend and adapter with appropriate durability/availability.
- [ ] Tested read-after-write, concurrent updates, and idempotent retries.
- [ ] Standardized keyspaces, IDs, serializers, and schemas across instances.
- [ ] Evaluated indexes, queries, sorting, and pagination under realistic load.
- [ ] Configured timeouts, connection pools, retries, and degraded behavior.
- [ ] Prepared backups, restore runbooks, and recovery drills.
- [ ] Put metrics, alerting, logging, and operational ownership in place.
- [ ] Verified multi-version rollouts and data migration.

## 19. Takeaways

- Durability, shared state, and scale-out are three distinct requirements; a Repository abstraction alone does not provide all three.
- `MapKeyValueAdapter` keeps data in process memory; restarts can lose data and multiple JVMs do not share the same Map automatically.
- Sticky sessions only route requests; they do not synchronize state, create backups, or provide durability.
- Multiple instances sharing a backend still need rules for concurrent updates, transactions, idempotency, and consistency.
- Keyspaces, key encoding, serializers, and schemas must stay aligned across nodes during rolling deployments.
- Local caches are potentially stale copies; define clear sources of truth, TTLs, and invalidation.
- Scaling out the application does not guarantee the backend scales proportionally; measure connections, hot keys, queries, indexes, and end-to-end throughput.
- Replication does not replace backups; backups must be restored and reconciled to prove recoverability.
- Migrating from Map to a durable backend requires contract tests, checkpointed migration, and plans for dual-write/partial failures.
- Choose an adapter/backend based on RPO, RTO, consistency, load, query patterns, and real operational readiness.
