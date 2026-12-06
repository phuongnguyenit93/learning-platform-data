# Externalizing Shared State from Application Replicas When Appropriate

When moving an application from a single host to multiple replicas running in containers, a key architectural change is identifying which data must exist independently of individual replicas. A process might store login sessions in RAM or write uploaded files to local disk and work fine on a single server. However, when a load balancer routes two consecutive requests to different replicas, or the platform replaces a failed replica, local data may no longer exist where the next request looks for it.

Consequently, the application must move state that needs to be visible to multiple replicas or survive a replica's lifecycle into a shared storage or coordination service. This allows replicas to be created, replaced, and scaled independently. However, not all data needs to be externalized: temporary, regenerable state serving a single request should usually remain in process memory or temporary scratch space.

## Why Local State Becomes a Problem

In a single-instance deployment, applications often implicitly rely on two assumptions: the same process will handle subsequent requests, and data on the host will remain intact after a process restart. Neither assumption is reliable in a container orchestration environment.

- **Process memory is isolated.** Each replica has its own RAM. A login session stored in replica A's RAM does not automatically appear in replica B's RAM.
- **Container filesystems are short-lived.** Files written to a container's writable layer are typically lost when the container is replaced. If replicas run on different nodes, their local paths do not point to the same data either.
- **Load balancers distribute requests across replicas.** A user may send a first request to A and the next to B. Sticky sessions can reduce this effect, but they do not make local data persistent or shared.
- **Replicas can stop at any time.** Rollouts, autoscaling, node failures, or self-healing can cause a replica to disappear. Critical data stored solely inside that replica is at risk of being lost.
- **Replica counts change with load.** When scaling from two to six replicas, every replica needs access to the necessary business data and coordination state.

An application is called stateless at the replica level when individual replicas hold no exclusive data required to process future requests. That does not mean the entire system lacks state. State still exists in databases, object stores, session stores, or queues; only the state persistence boundary is placed outside the lifecycle of individual application replicas.

## Classifying State Before Migrating

Do not blindly move every variable in a program into a shared service. First, ask three questions for each kind of data:

1. Do other replicas need to read or update this data?
2. Must the data survive after the request ends, the process restarts, or the replica is replaced?
3. If the data is temporarily lost or regenerated, will users or business logic behave incorrectly?

The answers help select the right storage tier and protection level. The table below outlines common choices.

| State Type | Examples | Suitable Storage | Design Notes |
|---|---|---|---|
| Business data | Accounts, orders, payments | Shared database | Transactions, data constraints, backup and recovery |
| User sessions | Login state, temporary carts, workflow steps | Shared session store or signed tokens | Expiration, revocation, protection of sensitive data |
| User-generated files | Images, documents, exported reports | Object storage or suitable shared filesystem | Access permissions, durability, lifecycle, and metadata links |
| Regenerable data | Cached query results | Shared cache or local cache | TTL, eviction policy, and tolerance for cache misses |
| Background work | Sending emails, image processing, invoice generation | Queue or task orchestration system | Retries, completion acks, duplicate-execution protection |
| Concurrency coordination | Resource locks, task throttling | Shared lock/lease mechanism only when truly needed | Lease duration, expired-owner handling, and fencing tokens |
| Per-request temporary data | Intermediate files, buffers, computation variables | Replica RAM or temporary space | Safe to discard after request; never use as source of truth |

An important distinction is between **primary data source (system of record)** and **acceleration copy**. The business database is normally the primary data source. A cache is merely a copy that can be refreshed from that source. If wiping a cache prevents the system from recovering data, the application may be misusing the cache's role.

## Ways to Move State Out of Replicas

### Storing Business Data in a Shared Database

This is the most common case. All application replicas connect to the same database or managed database cluster. One replica receiving an order-creation request writes the order to the database; another replica handling a lookup request reads that record.

The application must manage connections properly. Each replica typically maintains its own connection pool, so increasing replicas increases total potential connections. Set pool limits, timeouts, controlled retries, and connection-count monitoring to avoid overwhelming the database during autoscaling.

Transactions must still be handled at the storage layer. Do not assume two requests sent to different replicas will synchronize automatically. If an operation involves multiple updates that must succeed or fail together, use database transactions or an appropriate consistency mechanism.

### Storing User Sessions Outside the Process

A legacy application may store `sessionId -> userId` in an in-memory map. When the next request hits a different replica, that replica cannot find the session. Two common approaches exist:

- **Shared session store:** replicas read and write sessions in Redis or another suitable store. Sessions have a TTL to expire automatically; define behavior when the session store is temporarily unreachable.
- **Self-contained tokens:** the server verifies a token's signature to read required claims without looking up a session record on every request. Avoid placing secrets or sensitive data inside tokens, keep lifetimes reasonably short, and maintain a revocation strategy for logout or account disabling.

Self-contained tokens do not solve every session requirement. If the application needs immediate revocation, device tracking, cart updates, or multi-step progress storage, a shared state store may still be required. You can combine authentication tokens with externally stored session data.

### Storing Files in Object Storage or a Shared Filesystem

If replica A receives an uploaded image and writes it to `/app/uploads/avatar.png`, replica B may not be able to read it. When A is replaced, the file may also be lost. Instead, the application can write content to object storage and store the object key and metadata in the database. Any authorized replica can retrieve the file by key.

A shared filesystem or persistent volume may also fit when an application requires directory semantics, file operations, or legacy path dependencies. Check concurrent access modes, latency, multi-node mounting support, and backup policies. A volume that can attach to only one node or one Pod at a time does not automatically act as shared storage for all replicas.

### Using Shared Caches in the Right Role

A shared cache lets replicas share computed results or frequently read data. However, caches can expire, evict entries, or lose data on service restart. The application must be able to fetch data from the primary source on a cache miss.

Clearly define cache keys, TTLs, invalidation policies, and behavior when the cache fails. For mutable data, consider the staleness window acceptable to the business. Do not treat a cache as the sole database for orders, balances, or critical state unless corresponding durability and consistency guarantees exist.

### Offloading Background Work to a Queue

A web replica can accept a request and enqueue a message; any worker picks up the message to process it. Work no longer depends on the specific web replica that received the request. Queues also absorb traffic spikes and let workers scale independently.

Design consumers to handle message redelivery. A message may be delivered again if a worker fails after applying side effects but before acknowledging completion. Therefore, processing logic should be idempotent or use deduplication keys, accompanied by retry policies, dead-letter queues, and queue depth monitoring.

### Using Distributed Locks Only When Needed

If multiple replicas might execute an operation where only one is allowed to proceed, a shared lock or lease mechanism may be needed—for example, granting only one worker permission to process a data partition at a time. Distributed locks add complexity and can create bottlenecks; before adopting one, check whether you can make operations idempotent, use transactions, or partition work to avoid contention.

Leases require expiration times and handling for stalled owners. For sensitive operations, fencing tokens or monotonically increasing version numbers allow storage systems to reject late writes from an expired owner.

## What State Can Remain Inside a Replica

A replica may still keep local data if that data is not the sole business source of truth and can be lost without corrupting shared state. Examples include:

- In-memory caches to reduce latency, provided they can be reloaded and staleness stays within acceptable bounds.
- Variables, buffers, and data structures serving a single active request.
- Temporary files used during processing that are deleted upon completion and can be recreated if the process fails.
- Connection pools, local counters, or process-specific optimization state, provided they are not used for cluster-wide coordination.

Do not keep data in a replica if a subsequent request might need it with no way to recover it—such as unique user files, unpersisted payment state, or exclusive login sessions. Sticky sessions are merely a routing technique; they do not replace durable storage and do not guarantee requests always return to the exact same replica.

## Illustrating the Move to Multiple Replicas

Suppose a retail application originally ran on a single VM. It stored accounts and orders in a database, sessions in RAM, and user-uploaded product images on local disk. When deploying three replicas behind a load balancer, replicas may handle different requests.

```mermaid
flowchart TB
    U[User] --> LB[Load balancer]
    LB --> A[Replica A]
    LB --> B[Replica B]
    LB --> C[Replica C]
    A --> DB[(Shared database)]
    B --> DB
    C --> DB
    A --> S[(Shared session store)]
    B --> S
    C --> S
    A --> O[(Object storage)]
    B --> O
    C --> O
```

In this design, the database continues holding business data; sessions move to a shared session store; images are written to object storage while the database stores only keys and metadata. Each replica can still maintain a local cache for speed, which can be wiped without losing primary data.

If a user logs in via replica A and sends the next request to C, C reads the session from the shared store. If A is replaced right after an image upload, the image remains intact in object storage. If C needs order information, it reads from the shared database. As a result, the load balancer can route requests to any healthy replica.

## A Controlled Migration Process

1. **Inventory state.** Locate global variables, in-memory session stores, upload folders, runtime-written config files, internal queues, and locking mechanisms. Record who reads, who writes, and how long data must persist.
2. **Classify criticality.** For each item, determine durability, sharing scope, consistency requirements, acceptable latency, and impact of data loss.
3. **Select target services.** Choose databases, session stores, object storage, caches, queues, or volumes based on access semantics—not simply because a service already exists in the cluster.
4. **Define failure models.** Decide what the application does when a shared service is unreachable: reject requests, retry with limits, fall back to stale cache, or enqueue work. Decisions must align with business rules.
5. **Update code and data.** Route reads/writes through clear access layers; provision required schemas or buckets; migrate existing data and verify counts, access permissions, and integrity.
6. **Test with multiple replicas.** Run at least two replicas and alternate requests across them. Test login, data updates, file uploads, background processing, and restarting or deleting a replica under load.
7. **Shift traffic incrementally.** Run old and new versions side by side if needed, use controlled data migration mechanisms, then gradually increase traffic share. Prepare rollback paths and avoid letting two versions write data under incompatible rules.
8. **Monitor after cutover.** Watch connection errors, latency, connection counts, cache hit/miss ratios, message age, retries, file access errors, and business metrics. Scale replicas only after confirming shared services can handle the extra load.

## Trade-offs to Consider

Externalizing state from replicas simplifies scaling and replica replacement, but introduces network communication. A single request may call a database, session store, and object storage; each service has its own latency, connection limits, and failure modes. Designs must set appropriate timeouts, retry limits, and circuit breakers so a slow dependency does not tie up resources across all replicas indefinitely.

Shared services also become critical system components. Configure authentication, encryption in transit and at rest, least-privilege permissions, secret management, backups, recovery, and monitoring. If all replicas share overly broad credentials or open too many connections, scaling the application can amplify risk and load on data services.

In particular, "shared" does not automatically mean "always immediately consistent." Caches can serve stale data; database read replicas can lag; asynchronous queues can finish after the HTTP response. Clearly define where strong consistency is mandatory versus where eventual consistency is acceptable, and reflect actual state accurately to users.

## Readiness Check

Before considering an application ready for multi-replica execution, check these questions:

- Can any request be handled by any healthy replica?
- If a replica is deleted immediately after answering a request, do acknowledged business data and files remain intact?
- When a new replica starts, can it initialize solely from configuration and shared services without recovering hidden state from an old disk?
- If the cache or session store fails temporarily, does the application have clear fallback behavior and bounded timeouts?
- If a worker receives the same message twice, does business logic prevent duplicate side effects?
- When increasing replica counts, do total connections and load on shared services stay within verified limits?

A practical test is to create a login session on replica A, send the next request to B, upload a file through C, then delete A and continue reading the data through B or C. If the workflow succeeds and durable data remains intact, the application has resolved its key cross-replica state dependencies.

## Conclusion

When migrating an application to a multi-replica environment, place data that must be shared or persist long-term into services whose lifecycle is independent of application replicas. Databases hold business data, session stores hold login state, object storage holds files, caches accelerate regenerable data, and queues decouple background work from request-handling processes. Keep temporary data inside a replica only when it serves that replica alone and can be safely lost. This separation lets the platform replace, scale, and self-heal replicas without losing critical application state.
