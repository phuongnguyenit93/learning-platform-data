# Identifying State Stored in Processes, Caches, and Data Stores

When assessing a service's operational readiness, the team must know **what state is being stored, where it lives, and what happens when processes or infrastructure restart**. An application may run smoothly in a test environment yet fail in production when scaling across multiple instances, shifting nodes, deploying new versions, or recovering after an incident. The root cause is often state stored in the wrong place—data existing only in a single process's memory, a cache mistaken for the primary data source, or a data store lacking a suitable recovery procedure.

In the **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS** module, state identification is part of the architecture and dependency review. The results must clarify the boundary between ephemeral state and data requiring durable persistence, identify authoritative data sources, map component dependencies, and prepare monitoring, backup, recovery, and failure handling before moving the service to production.

## 1. What Is State and Why Does Storage Location Matter?

**State** is information a system must retain to continue processing or respond to requests at a later time. State may include:

- Business data such as orders, balances, access rights, and payment status.
- Processing progress such as running jobs, consumed offsets, retry counts, and checkpoints.
- Sessions such as login details, shopping carts, or multi-step workflows.
- Derived data such as query results, resolved configurations, or recomputable calculations.
- Operational metadata such as leader state, leases, locks, and coordination metadata.

Where state is stored determines its lifetime, durability, sharing across instances, failure behavior, and required operational work. An in-memory variable lives only for the process lifetime. A cache entry may be evicted or expire. A record in a data store designed for durability can survive restarts, yet still depends on replication, backups, storage configuration, and recovery procedures.

You cannot assume all database data is safe or all cached data is expendable. You must understand how each system is configured and what role the data plays in business journeys.

## 2. Distinguishing Three Common State Storage Locations

### 2.1. In-Process State

In-process state resides in the memory space of an application process: variables, objects, maps, collections, local sessions, counters, or data structures created while the app runs.

Characteristics:

- Fast access because it usually resides in process RAM.
- Visible only to the running instance unless shared through another mechanism.
- Typically lost when the process restarts, crashes, is replaced, or moves to another node.
- Can cause divergence across instances when a service runs multiple replicas.
- Prone to bugs during scale-out, load balancing, rolling deployments, or failover.

Example:

~~~java
// Illustrates state living solely in a single instance's memory.
private final Map<String, Cart> cartsByUser = new ConcurrentHashMap<>();

public void saveCart(String userId, Cart cart) {
    cartsByUser.put(userId, cart);
}
~~~

If a user saves a cart on instance A and the load balancer routes the next request to instance B, B does not have that cart. If A restarts, the data disappears as well. `ConcurrentHashMap` provides thread safety within a single process, not shared or durable state.

In-process state is appropriate when data:

- Needs to exist only for a single execution or short process lifetime.
- Can be rebuilt from an authoritative data source.
- Does not need to be shared across instances.
- Can be lost without losing transactions or breaking user commitments.

Appropriate examples include local request variables, short-lived computation buffers, recomputable temporary metadata, or internal tracking structures without long-term business meaning.

Do not rely solely on in-process state for critical sessions, multi-step workflow states, distributed locks, counters requiring accuracy, or job progress that must resume after a process dies.

### 2.2. Caches

Caches store copies of data or computed results to reduce latency and load on source systems. Caches can live in process memory, on a shared cache service like Redis or Memcached, or at layers such as CDNs and browsers.

Common characteristics:

- Data is typically treated as evictable and rebuildable from a source.
- Entries can expire via TTL, be evicted under memory pressure, or be cleared during deployments.
- May hold stale data if update or invalidation mechanisms are incomplete.
- Multiple instances can share a centralized cache, yet that cache remains a dependency requiring monitoring.
- When a cache is lost or flushed, sudden load can surge back to the source data store.

Example:

~~~text
Request
  |
  v
Cache lookup
  | hit
  +----------------------> Return cached value
  |
  | miss
  v
Read authoritative store
  |
  v
Populate cache with TTL
  |
  v
Return value
~~~

Caches fit data that can be re-read or recomputed, such as catalog listings, public configurations, repeated query results, or reference data. However, the team must define maximum acceptable staleness and how to handle cache unavailability.

Do not assume a cache always holds secondary data. Some systems use Redis or a similar service to hold sessions, rate limits, distributed locks, queues, or workflow state. In such cases, the data carries critical operational or business significance. Evaluate persistence, replication, backups, eviction, failover, and recoverability according to its actual role.

### 2.3. Data Stores

A data store is a storage system used to retain data across multiple requests and process lifetimes. Examples include relational databases, NoSQL stores, object storage, search engines, event stores, or other durable storage platforms.

Characteristics:

- Can be shared across multiple instances and services through designed access mechanisms.
- Provides durability, transactions, replication, or consistency controls depending on the system.
- May hold authoritative business data, or serve only as a replica or derived index.
- Requires management of schemas, capacity, access permissions, backups, restores, upgrades, and performance.
- Can fail independently of the application: disk exhaustion, connection exhaustion, replication lag, corruption, zone outages, or administrative errors.

For example, a relational database may be the authoritative source for orders and payment status. Object storage may store invoice files or exports. A search index may power queries yet be rebuilt from a database or event log. Thus, "data store" does not automatically mean "authoritative data source".

## 3. Classifying State by Role and Lifecycle Requirements

Before picking a storage location, classify data by purpose, criticality, and rebuildability.

| State Type | Examples | Common Requirements | Suitable Locations to Consider |
|---|---|---|---|
| Ephemeral within one request | Calculation variables, parsed payload | Exists only during request execution | Process memory |
| Rebuildable cache | Catalogs, query results, derived metadata | Tolerates TTL and cache misses; has a source to reload | Local cache or shared cache |
| Shared session | Login session, cart spanning multiple requests | Shared across instances, TTL, revocation, data protection | Session store or suitable data store |
| Business state | Orders, payments, customer profiles | Durable storage, transaction control, audit, backups | Authoritative data store |
| Processing progress | Job state, workflow, consumer offsets | Resumable after restart, safe duplicate handling, backlog visibility | Workflow store, database, or suitable broker |
| Locks and leases | Coordination locks, leader leases | Expiration, fencing/ownership, behavior on disconnect | Dedicated distributed coordination mechanism |
| Analytics or index data | Search index, materialized views, reports | Rebuildable or synced from source; tolerates bounded lag | Derived data store |
| Long-term archival data | Invoices, records, backups | Durability, access control, retention, auditability | Object/archive storage or specialized storage |

These are guidelines, not rigid mapping rules. Choose technology after understanding requirements. A cache with persistence does not automatically replace a transactional database; a database can store sessions yet may fail cost, latency, or lifecycle requirements.

### Attributes to Document for Each State Type

- **Criticality:** Would data loss affect business operations, customers, finances, or compliance?
- **Durability:** Must the data survive restarts, deployments, node failures, zone failures, or disasters?
- **Sharing scope:** Single request, single process, multiple instances, multiple services, or multiple regions?
- **Lifetime:** Milliseconds, a session, days, or years?
- **Rebuildability:** From which source can it be recovered, how long does it take, and is any info lost?
- **Consistency:** How long is stale reading acceptable? Are synchronous updates needed?
- **Integrity:** Are atomic transactions, uniqueness constraints, ordering, or anti-duplicate protections required?
- **Security:** Does the data contain personal info, tokens, secrets, or sensitive records?
- **Recoverability:** Who restores it, from which copy, within what timeframe, and how is it verified?

## 4. Identifying Authoritative Data Sources

A system may hold multiple copies of the same data: primary database, read replicas, caches, search indices, local caches, and in-process copies. Clearly define **which source holds authority over the true value** for each data type. That source is commonly called the source of truth or authoritative store.

Example for orders:

- The transactional database holds official order status.
- The cache holds copies for fast lookup.
- The search index serves queries and filtering.
- In-process objects hold data while processing a request.
- Event logs record occurred events for integration or state reconstruction.

If the cache reports an order is paid while the database shows pending, the system must have explicit rules on which source is trusted and how stale copies are corrected. Do not let individual components decide based solely on whatever copy they hold.

### Data Source Map

For each key entity or data domain, document:

| Field | What to Specify |
|---|---|
| Data domain / entity | Orders, payments, sessions, configuration, or job state |
| Authoritative store | System holding authoritative status |
| Read copies | Caches, replicas, search indices, or local copies |
| Writers | Services or processes permitted to mutate the data |
| Consumers | Services reading or processing the data |
| Update mechanism | Transactions, events, CDC, refresh, or invalidation |
| Consistency expectation | Strong consistency, eventual consistency, or lag bounds |
| Recovery source | Backups, logs, event streams, or rebuildable source |
| Owner | Team responsible for the data and operations |

Write rules must be explicitly documented. If multiple services can write to the same entity, define data ownership, synchronization, conflict resolution, and responsibility when bad writes happen.

## 5. Risks of Placing State in the Wrong Location

### Session State Stored in Only One Instance

A user logs in on instance A, then the next request routes to B. B lacks the session, logging the user out or throwing an error. Sticky sessions reduce occurrence but fail on instance crashes, scale-in, or region shifts. If sessions must span instances, use a shared session store or suitable token mechanism, defining TTL, revocation, and security.

### Business Data Held Only in RAM

A worker holds in-flight transactions inside an in-memory collection. When the process is killed, unpersisted transactions vanish. If data has business significance, persist state early enough to a durable store or storage-backed broker, then design safe recovery and duplicate handling.

### Cache Becoming an Unmanaged Data Store

If an application writes new data only to a cache and returns success, cache eviction or restart can erase confirmed data. If this is intentional, the cache must be operated like a critical data store with matching persistence, replication, backup, durability, and recovery policies. Otherwise, write to the authoritative source before confirming the outcome.

### Cache Stampede on Cache Loss

When a popular key expires or a cache restarts, many concurrent cache misses hit the database. The database can overload, triggering cascading failures. Mitigate via request coalescing, TTL jitter, stale-while-revalidate, concurrency caps, circuit breakers, and capacity headroom. Verify these controls under load.

### Stale or Inconsistent Data

Slow cache invalidation, replica lag, or delayed events can show users outdated state. For data such as inventory, access permissions, or payment status, specify maximum staleness limits and operations that must read from the authoritative store.

### In-Memory Locks Failing to Coordinate Multiple Instances

A boolean flag or mutex inside a process coordinates only threads within that process. Across multiple replicas, each instance can believe it holds ownership and run the same task concurrently. Use distributed coordination with leases, fencing tokens, or idempotency depending on the problem. Never treat a distributed lock as a sole uniqueness guarantee if the system cannot handle expired leases where a stale client continues writing.

## 6. Evaluating Behavior Under Restarts, Scaling, and Failover

For each state type, describe what happens during operational events:

| Event | In-Process State | Cache | Durable Data Store |
|---|---|---|---|
| Single instance restart | Usually loses that instance's state | Local cache may be lost; shared cache may remain | Usually persists if storage and config operate normally |
| Scale out | New instances lack old state | Shared cache can be shared; local cache needs warm-up | Instances access the same source per design |
| Scale in | Instance state is discarded | Local cache lost; shared cache usually persists | Data remains in storage |
| Rolling deployment | New instances have separate memory; routed requests may miss state | Cache may be shared, but key/schema compatibility is needed | Schema compatibility and migration ordering required |
| Node or zone failure | State in RAM may be lost | Cache depends on replication and failover | Depends on replication, topology, backups, and DR procedures |
| Cache flush/eviction | Not directly applicable | Misses rise, load shifts to source; data loss if cache misused | Authoritative source remains if independent and healthy |
| Lost connectivity to store | App may buffer briefly in RAM, risking loss on crash | May serve stale data if policy permits | Reads/writes may fail; requires backpressure and recovery |

These descriptions reflect common behavior and do not replace checking specific configurations. For instance, a database configured without durability or a cache holding sole copies can still lose critical state. Verify against real architecture, configurations, and tests.

### Pre-Production Verification Questions

- If a pod or process is killed right after receiving a request, what data survives?
- If the load balancer sends the next request to another instance, does the journey continue properly?
- During a rolling update, can both versions read and write the same state structure?
- If the cache loses all data, can the database absorb the resulting cache misses?
- If a replica lags, which operations can read from replicas and which must read from the primary?
- If the data store is unreachable, does the system reject, queue, or serve stale data? Which behavior is safe?
- If the primary region is lost, what state recovers from replicas or backups, and how much data could be lost?
- If a worker restarts, how does it know which jobs finished, are in flight, or need rerunning?

## 7. Consistency, Cache Updates, and Concurrency

State replicated across multiple locations creates consistency challenges. Choose update strategies based on business requirements, not performance alone.

### Cache-Aside

The application reads the cache first. On a miss, it reads from the authoritative store, then writes the result to the cache with a TTL. When source data changes, the application typically deletes or refreshes the cache entry.

Strengths are simplicity and rebuildability. Risks include stale data, races between reads and invalidation, multiple requests loading the same key concurrently, and stale data being written back after invalidation.

### Write-Through

The application writes through the cache layer, which updates the backing store via its supported mechanism. This can keep cached data fresher after writes, depending on the specific product's write semantics and transaction guarantees.

### Write-Behind / Write-Back

The application writes to the cache first, and data is flushed asynchronously to durable storage later. This lowers write latency but introduces a window where data is not yet durable. You must know where pending write queues are held, how cache crashes are handled, how retries work, and whether users may consider operations complete before flushing.

### Event-Driven Updates

The authoritative source emits events after changing data; consumers update caches or read models. This decouples services but typically yields eventual consistency. Mechanisms are needed for duplicate events, out-of-order arrivals, missed events, retries, and dead-letter handling.

### Consistency Questions

- Are there operations requiring immediate read-after-write visibility?
- Can users tolerate seeing stale state for a bounded window?
- What is the maximum tolerable staleness, and how is it measured?
- Does cache invalidation run after commit or before commit?
- What happens if updating the source succeeds but updating the cache fails?
- Are consumers idempotent? How are missed events detected?
- Is there a way to rebuild caches or read models from the source?

For sensitive state like balances, access permissions, or payment status, specify which operations must read authoritative data. Never adopt eventual consistency without rules for handling user actions based on stale data.

## 8. Data Lifecycle: Expiration, Deletion, and Retention

Every state type requires a lifecycle policy:

- **TTL/expiration:** How long data lives, what refreshes TTL, and who approves the duration.
- **Eviction:** Which items caches drop under memory pressure; how the application responds when keys vanish.
- **Deletion:** Deletion on user request, expiration, business rules, or policy; when replicas and indices are purged.
- **Retention:** How long data must be retained for business, audit, legal, or investigation needs.
- **Archival:** When to move data to lower-cost storage and how to retrieve it later.
- **Rebuild:** From which source derived data is reconstructed, how long it takes, and whether it impacts production.

Cache TTL does not substitute for business data retention. Deleting a cache key does not delete the source record. Conversely, deleting the source while forgetting caches or search indices can keep exposing revoked data.

For sensitive data, evaluate encryption, access control, auditing, log masking, deletion policies, and backup handling. Never place tokens, secrets, or personal data into caches or logs merely for convenience.

## 9. Data Protection and Recoverability

A data store meets readiness only when the team knows how to protect and restore its data. Distinguish these concepts:

- **Replication:** Maintaining copies to improve availability or lower read latency. Replication does not replace backups because accidental deletions or bad writes replicate to standbys.
- **Backup:** Creating recovery copies for data loss, logic bugs, or disasters. Verify scope, schedule, retention, integrity, and accessibility.
- **Restore:** Actually recovering data from backups or standby sources. A successful backup job does not prove restore works.
- **Point-in-time recovery:** Restoring to a specific timestamp within the bounds of logs and storage configuration.
- **Disaster recovery:** Restoring services and data after a major outage, potentially involving another region or infrastructure account.

Evaluate against RPO and RTO:

- **RPO (Recovery Point Objective):** Maximum acceptable data loss, typically expressed as a time interval.
- **RTO (Recovery Time Objective):** Target duration to restore a service or function to an acceptable operating level.

RPO/RTO must tie to specific journeys and datasets. A service might restore its API quickly while payment state or reconciliation data remains unrecovered. Distinguish when infrastructure comes back online from when data is verified and business operations may resume.

Required evidence should include:

- Backup policy and scope of protected data.
- Backup schedule, results, and alerts on job failure.
- Latest restore evidence, actual duration, and data verification results.
- Recovery instructions, access permissions, and accountable owners.
- RPO/RTO agreed upon by business and technical owners.
- Plan to handle data generated during downtime and reconcile post-recovery.

## 10. Observing State and Storage Dependencies

In production, teams must monitor both storage health and the quality of stored state.

| Layer | Signals to Monitor | Operational Meaning |
|---|---|---|
| In-process | Heap usage, GC pauses, local session count, running jobs, restart count | Detect memory pressure, unbounded state growth, or state lost on restarts |
| Cache | Hit/miss ratio, evictions, memory usage, latency, connection errors, replication lag | Detect ineffective caching, impending OOM, access errors, or lagging replicas |
| Database / store | Connection pools, query latency, lock waits, storage growth, replication lag, backup status | Detect bottlenecks, capacity limits, sync issues, and recovery risks |
| Workflow / queue | Queue depth, consumer lag, oldest message age, retry and dead-letter counts | Detect stalled progress or repeatedly failing jobs |
| Business quality | Duplicate order rate, mismatched states, transactions needing reconciliation, unreachable data | Detect corrupted data even while infrastructure reports healthy |

Do not alert solely on a technical threshold without knowing its impact. For example, a drop in cache hit ratio may be acceptable during a deployment; however, if database latency climbs, connection pools fill, and the ordering journey breaches its SLO, impact-driven alerts are needed.

Every critical signal must have an owner, threshold or alert condition, severity, verification method, and runbook link. Monitor growth trends too so memory, disk, or connection limits are not hit unexpectedly.

## 11. Example: Classifying State in an Ordering Service

Suppose an ordering service comprises an Order API, payment workers, Redis cache, PostgreSQL, and a message broker.

| Data / State | Location | Role | Authoritative Source | Behavior on Loss |
|---|---|---|---|---|
| Request calculation variables | In-process | Ephemeral | Not stored outside request | Request retried if safe |
| Temporary shopping cart | Redis or session store | Holds state across requests | Session/cart store per design | Recoverable or user recreates per policy |
| Cached product info | Redis / local cache | Reduce read load | Catalog database / service | Cache miss and reload; throttle source load |
| Orders | PostgreSQL | Primary business state | Order database | Must recover from backup/replica; loss unacceptable |
| Payment outcome | PostgreSQL and/or authoritative ledger | Financial state | Payment ledger / provider reconciliation per contract | Reconcile before allowing retries or order confirmation |
| Pending events | Broker | Asynchronous job handoff | Broker log and consumer state per design | Replay from offset/retention or recover per procedure |
| Temporary display counters | Cache | Derived data | Recomputable from source data | Rebuild; define acceptable temporary drift |
| Reconciliation job state | Workflow store / database | Track progress and checkpoints | Workflow store | Resume from checkpoint; idempotent reprocessing |

When Redis restarts, product caches can be rewarmed from the Catalog service, yet refresh rates must be throttled to avoid overloading the database. If Redis also holds cart sessions, evaluate persistence, replication, and UX impact. If workers hold unpersisted payment status solely in RAM, a process crash can erase the ability to determine transaction outcomes. That state must be persisted durably or reconciled with the provider.

This example shows one technology can serve multiple roles. You cannot label all of Redis an "expendable cache" if it also stores sessions or critical state. Classify by keyspace, data type, TTL policy, and recovery mechanism.

## 12. State Review Checklist for ORR

| Question | Required Evidence |
|---|---|
| Have critical state types been inventoried? | State inventory linked to journeys and components |
| Are in-process, cache, and data stores distinguished? | Data flow diagrams and storage descriptions |
| Are authoritative data sources clear? | Data ownership map and read/write rules |
| Is it clear which data can be lost or rebuilt? | Criticality, durability, and rebuild-source classification |
| Do scale-out, restarts, and rolling deploys lose state? | Session/state design and test results |
| Do cache misses or cache outages overload sources? | Capacity tests, rate limits, fallbacks, and dashboards |
| Are consistency and copy updates defined? | TTLs, invalidation, event handling, lag thresholds |
| Is sensitive data protected? | Access controls, encryption, audit, retention |
| Can backups and restores actually execute? | Backup policy, restore evidence, RPO/RTO |
| Are alert recipients and runbooks in place? | Alert routing, on-call owners, recovery guides |

Answers must point to concrete evidence. If the team does not know where critical state lives or who owns it, that is an architectural and operational gap to resolve before declaring readiness.

## 13. Common Mistakes

**Assuming all in-app variables are harmless.** A variable might hold job progress or unpersisted business outcomes. Distinguish ephemeral data from data that must survive restarts.

**Using sticky sessions as state storage.** Routing stickiness fails to protect sessions when instances crash, deploy, or shift regions. If sessions must be shared, select an appropriate store and verify its lifecycle.

**Treating a cache as the primary source without operating it like a data store.** If losing a cache drops confirmed transactions, revisit the design or operate the cache with matching durability and recovery requirements.

**Thinking replication replaces backups.** Replication propagates accidental deletions and corrupted writes. Maintain independent backups and test restores.

**Ignoring source load on cache loss.** Cache outages can overload data sources via cache stampedes. Test fallbacks and load caps.

**Overlooking eventual consistency.** Delayed events or replicas can display state differing from the primary source. Define staleness bounds and actions when exceeded.

**Using local locks in multi-replica environments.** In-process mutexes do not stop other instances from executing the same job. Use distributed mechanisms or idempotent designs.

**Having backups without testing restores.** Seeing backup jobs succeed is insufficient. Run restore tests, verify data, and measure actual duration.

## 14. Exit Criteria for State Identification

The review step is complete when:

- Critical state tied to protected journeys and functions is inventoried.
- Each data type is classified across in-process, cache, data store, or other storage mechanisms.
- Authoritative sources, read copies, writers, consumers, and owners are identified.
- Sharing, lifecycle, durability, consistency, integrity, and security requirements are documented.
- Behavior during restarts, scaling, rolling deploys, cache outages, and failover is analyzed or verified.
- Business-appropriate handling exists for cache misses, stale data, retries, duplicate events, locks, and unknown states.
- Backups, restores, replication, RPO/RTO, and reconciliation have evidence matching data criticality.
- Dashboards, alerts, runbooks, and accountable owners are established.
- Unresolved risks or assumptions have owners, mitigations, and explicit decision criteria.

Only when the team can state what state exists, where it resides, who holds authority to mutate it, what happens when it is lost, and how recovery has been verified does the architecture provide enough information for ORR evaluation.
