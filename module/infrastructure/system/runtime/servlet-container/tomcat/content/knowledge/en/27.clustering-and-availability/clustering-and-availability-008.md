# Session Network Cost, Memory Footprint, and Consistency

A Java web application running across two Apache Tomcat instances can serve thousands of requests per second and still lose shopping carts or login state when one node stops. Enabling session replication gives nodes a chance to take over `HttpSession`, yet **replication is neither free nor synonymous with strong consistency**. Every session change may need to be detected, serialized, shipped over the network, deserialized, and stored in another node's memory. Adding nodes can cause replication traffic, CPU/GC cost, and post-outage recovery times to scale along very different curves.

Consequently, designing session availability requires balancing **three axes**: network cost, memory cost, and consistency during request routing or failover. A session holding a few dozen bytes for a user ID behaves entirely differently from one storing megabytes of images, shopping carts, ORM entities, or non-serializable objects. Nor can you treat every completed session callback as proof the latest state reached the backup: asynchronous transport, connection faults, concurrent requests, and invalidation/expiration ordering can all create windows of inconsistency.

This lesson belongs to the **Clustering and Availability** chapter of the **`RUNTIME_SERVLET_CONTAINER_TOMCAT`** module, part of the architecture/operations track for Tomcat as a Java servlet container: Connectors, Servlet lifecycle, classloaders, WARs, sessions, JNDI, TLS, logging, monitoring, performance, and production incidents. It focuses on Tomcat 10.1 session replication (`SimpleTcpCluster`, `DeltaManager`, `BackupManager`, Tribes), explaining how to quantify costs, identify consistency windows, and pick an architecture matching your RPO/RTO requirements. Always verify exact syntax and attributes against the documentation of your target Tomcat version before deploying.

## 1. Learning Objectives and Assumptions

After studying this lesson, you will be able to:

- Distinguish sticky routing, Tomcat session replication, session persistence, external session stores, and stateless authentication.
- Estimate relative network fan-out, memory multipliers, and state transfer durations using explicit variable models.
- Explain request-boundary replication, dirty attributes, serialization, channel send options, and differences between async and sync transmission.
- Analyze stale state, concurrent updates, lost updates, invalidation/logout races, and failover windows.
- Design small, serializable `HttpSession` payloads free of non-replicable objects; verify WAR version compatibility.
- Select alerts, load tests, crash tests, rolling deployments, and mitigations aligned with business goals.

### 1.1. Reference System Diagram

~~~mermaid
flowchart TB
    U[Browser / API Client] --> L[Load balancer]
    L --> A[Tomcat A /inventory]
    L --> B[Tomcat B /inventory]
    L --> C[Tomcat C /inventory]
    A <-->|Tribes cluster channel| B
    B <-->|Tribes cluster channel| C
    A <-->|Tribes cluster channel| C
    A --> DB[(Shared business database)]
    B --> DB
    C --> DB
~~~

The arrows between nodes represent the clustering communication channel, not an implication that every message travels along every arrow identically. With `DeltaManager`, eligible session changes propagate to all members; with `BackupManager`, each session typically selects a single backup. The business database is separate from the session replication channel and does not automatically act as a transaction coordinator for `HttpSession`.

### 1.2. Key Terms

| Concept | Meaning in This Lesson |
|---|---|
| `HttpSession` | Server-side state bound to a client session per Jakarta Servlet |
| Session ID | Opaque container-managed identifier, usually carried in the `JSESSIONID` cookie |
| Primary/owner | Node currently handling or owning primary state per the active manager/routing |
| Replica/backup | Copy of session state on another node for failover |
| Sticky session/affinity | LB policy attempting to send requests in the same session to the same backend |
| Delta | Tracked portion of changes copied by the manager instead of always shipping full snapshots |
| Serialization | Encoding an object graph into bytes for transfer/storage; not security encryption |
| Replication lag | Delay between new state on the handling node and usable state on the replica |
| RPO | Acceptable amount of state loss after a failure |
| RTO | Acceptable time to restore service functionality |
| Consistency | Rules governing which state version subsequent requests observe, including on failover |

For sessions, RPO may be phrased as "lose at most one cart update step" or "never lose logged-out authentication status," not purely in seconds. Those two rules carry different severity and may demand different architectures.

## 2. Lifecycle of a Replicated Session

A typical flow when a client already holds a session:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant L as Load balancer
    participant A as Tomcat A
    participant B as Tomcat B
    C->>L: GET /inventory/cart + JSESSIONID
    L->>A: Route per affinity
    A->>A: Read/modify HttpSession
    A->>B: Send delta or snapshot per Manager
    Note over A,B: Completion timing depends on send mode
    A-->>L: HTTP response
    L-->>C: Response
    Note over A,B: If A dies, B can take over if replica is fresh enough
~~~

This diagram shows the general model without fixing the exact ordering between replication transmission and HTTP response completion across all send modes. Under synchronous transmission, waiting on channel acknowledgments can lengthen responses; under async, the HTTP response can reach the client before the replica receives/applies the state. Tomcat typically uses `ReplicationValve` to inspect changes at the end of request processing and trigger replication when needed.

### 2.1. Newly Created Sessions

When a Servlet calls `request.getSession(true)`, the container creates a session and ID. For another node to have that session ready, the manager must replicate/transmit its state appropriately. If the primary crashes right before state is sent or applied by the receiver, the backup may not yet know the session exists.

Never treat the client receiving a `JSESSIONID` cookie as proof the backup wrote the record. The cookie proves the server issued an identifier; replica durability depends on the cluster manager, channel, timing, and network health.

### 2.2. Modified Sessions

The application calls `session.setAttribute`, `removeAttribute`, or `invalidate`. The Tomcat cluster manager records changes and processes corresponding deltas or events. Mutating **an object internally** without calling `setAttribute` is not always detected as a delta, depending on manager/config; this classic pitfall must be tested with failover.

### 2.3. Expired Sessions

Session timeout/expiration is governed by the session manager and lifecycle. Expiration/invalidation notices may sync across the cluster depending on manager type and options; never assume every node receives timeout events within the exact same millisecond. When business rules require immediate privilege revocation, build an auth/revocation check independent of replica event delivery.

### 2.4. Sessions Activated After Failover

The LB stops routing to Tomcat A and shifts to B or C. If the new node holds a compatible, sufficiently fresh copy, the client continues with minimal disruption. If the copy is missing, an object wasn't serializable, replication failed, or the final update wasn't sent yet, the session can be lost or roll back to an earlier state.

Hence, **a healthy node does not guarantee healthy session state**. HTTP Connector readiness and replication channel health are two separate signals that must be monitored independently.

## 3. Approaches to Keeping Sessions Across Multiple Nodes

| Model | Where Data Lives | Network Per Request | Failover Capability | Trade-Offs |
|---|---|---|---|---|
| In-memory local + sticky | Only on owning node | Zero state replication | Local state lost on crash unless persisted | Simple, cheap, prone to session loss |
| `DeltaManager` | Copied across cluster nodes | Fan-out on session changes | Replicas can take over | Network and memory grow with node count |
| `BackupManager` | Primary + one backup | Sent to backup on state change | Generally survives one node loss if replica intact | Backup placement, failover window, recovery |
| `PersistentManager` + Store | Memory and backing store per config | Store I/O per policy | Depends on shared storage and load mechanics | Store latency, consistency, persistence semantics |
| External session store | Redis/DB/session service used by app/framework | Remote read/write per cache/policy | Decouples state from app nodes | Extra dependency, TTLs, atomicity, store HA |
| Stateless/tokens | Little/no server session needed | Token per request; revocation lookup if any | Easy to scale stateless nodes | Revocation, token size, security, business design |

Never equate these options on consistency. For instance, external Redis supports atomic operations, yet frameworks saving whole serialized session blobs still risk lost updates. Meanwhile, `DeltaManager` and `BackupManager` solve **`HttpSession` state mobility**, not ACID database transactions.

### 3.1. `DeltaManager`: All-to-All

Tomcat's `DeltaManager` copies session deltas to cluster members. Per the Tomcat 10.1 guide, all-to-all fits smaller clusters best; as node counts grow, send volume and replica counts rise noticeably. Some `DeltaManager` setups also demand homogeneous deployments because receiving nodes must deserialize webapp classes.

Example with 4 nodes when a session owned by A updates:

~~~text
             A (primary)
           / | \
          v  v  v
          B  C  D  (replicas)
~~~

If an app holds 10,000 live sessions, an all-to-all cluster holds corresponding copies across multiple nodes. Actual bytes depend on object graphs, compression/serialization, deltas, expiration, GC overhead, and live session counts per manager—never equate heap cost strictly to serialized byte length.

### 3.2. `BackupManager`: One Selected Backup

`BackupManager` maintains a primary and a single backup copy per session under a primary-secondary strategy. Example:

~~~text
Session S1: primary A --> backup B
Session S2: primary B --> backup C
Session S3: primary C --> backup A
~~~

For the same session pool, effective copies stay close to two per session instead of N as with `DeltaManager`, **however** real overhead includes replicated maps, member metadata, ownership moves, invalidations, and state transfers. Because only one backup exists, losing primary and backup close together loses state.

### 3.3. `PersistentManager` and Backing Stores

Tomcat also offers `PersistentManager` backed by a Store such as `FileStore` or `JDBCStore` to swap/back up sessions to storage depending on design. This is a persistence/swapping model, not identical in semantics to in-memory all-to-all replication. Durability and failover depend on store read/write timing, backup intervals, store transactions, locking, and storage availability.

Never assume a `FileStore` configured on node A's local disk lets node B read sessions after A dies. Shared filesystems or database stores must be explicitly designed for concurrent access, security, and availability.

### 3.4. Having No Session Is Also an Option

For REST APIs able to use stateless access tokens and transactional backend state, stuffing business objects into `HttpSession` just to replicate them adds needless complexity. Where apps genuinely need server-side sessions for logins, carts, or workflows, keep sessions lean and push heavy data to databases or external caches—do not force every use case into one mold.

## 4. Cost Model — Define Variables Before Calculating

To compare systematically, define:

| Symbol | Meaning |
|---|---|
| N | Number of Tomcat nodes in the same cluster/session domain |
| S | Number of live sessions whose state must be retained |
| H | Average live heap size of one session's object graph per node, bytes |
| D | Average serialized payload size of one session mutation, bytes |
| f | Session updates requiring replication per second cluster-wide |
| k | Replication targets per update; typically `k = N - 1` for `DeltaManager` |
| a | Non-negative overhead ratio from headers/protocol/batching/metadata relative to payload |
| r | Effective in-memory replicas of a session across the cluster |
| L | Replica transmission/serialization/ACK latency |
| F | Frequency of failovers/rebalances/state transfers during the measurement period |

These symbols provide **rough estimates**. `H` and `D` differ because Java object graphs carry headers/references/alignment while serialized forms depend on types, field encodings, metadata, and optional compression. `D` is not always "the smallest delta": apps and managers may serialize a large attribute object on every `setAttribute`, or ship full snapshots in some workflows.

### 4.1. Simple Replication Traffic Model

Assuming each update generates payload `D` sent to `k` destinations, ignoring retries and control messages:

~~~text
Outbound bytes/sec approx:  f × k × D × (1 + a)

With DeltaManager all-to-all: k ≈ N - 1
With BackupManager one-backup: k ≈ 1
~~~

This models **logical send volume**, not exact network wire bytes. It omits TCP/TLS framing, retransmissions, batching, membership heartbeats, session creations/invalidations, concurrent updates, and initial state transfers when nodes join.

### 4.2. Replication Memory Model

If each session consumes `H` bytes of live heap per copy and `r` copies exist:

~~~text
Cluster session heap footprint (approx): S × H × r

DeltaManager: r approaches N in a homogeneous all-to-all cluster
BackupManager: r typically near 2 for primary + backup
~~~

Never use this formula to size `-Xmx` strictly: also budget session manager maps, serialization buffers, Netty/Tribes transport buffers, thread stacks, app caches, JVM metadata, replication queues, and allocation spikes. If object graphs share references or are partially replicated, or classloaders/backups vary, actual `r` shifts.

### 4.3. Illustrative Numerical Example

Suppose `N=4`, `S=20,000`, average `H=8 KiB` live heap, serialized mutation `D=2 KiB`, `f=300` updates/s, temporarily omitting protocol overhead:

| Approach | Replicas `r` | Approx. Cluster Session Heap | Logical Payload Send Rate |
|---|---:|---:|---:|
| `DeltaManager` | 4 | `20,000 × 8 KiB × 4 ≈ 625 MiB` | `300 × 3 × 2 KiB ≈ 1.76 MiB/s` |
| `BackupManager` | 2 | `20,000 × 8 KiB × 2 ≈ 312.5 MiB` | `300 × 1 × 2 KiB ≈ 0.59 MiB/s` |

Results represent a **conditional model**—never claim measured wire traffic matches the table verbatim. With `DeltaManager`, joining members trigger large state transfers; with `BackupManager`, ownership/recovery and backup selection generate extra traffic. If `H` jumps from 8 KiB to 100 KiB or `f` jumps 10x, capacity changes dramatically.

### 4.4. Assumptions That Must Be Verified

1. `S` counts real active sessions scoped to the webapp/cluster, not online user counts.
2. `H` measures live heap / retained size of session objects, not serialized byte size.
3. `D` measures real replication message payload bytes, not guessed from Java object counts.
4. `f` counts mutation events needing replication, not total HTTP RPS.
5. `k` and `r` reflect your exact manager, topology, and distribution policy.
6. Overhead `a` and retransmissions are measured under load, not copied from generic blogs.

When session edits are rare yet logins/logouts surge, control messages and session creations dominate. When a node rejoins, state transfer bursts can exceed normal delta traffic many times over.

## 5. Network Cost: More Than Just Session Size

### 5.1. What Does One Mutation Actually Trigger?

When a session syncs, the system may perform:

1. Detecting session or attribute changes at the request boundary.
2. Serializing data to transmit; allocating temporary byte arrays in heap.
3. Queuing the message into channel/transport buffers and sending over TCP to replicas.
4. Waiting on ACKs (per send option) and handling errors/retries or membership events.
5. Deserializing on the replica, updating the session map, and firing listeners if enabled.
6. Maintaining state, expirations, and metadata across copies.

Beyond NIC bytes, this spends **CPU, heap allocations, network sockets, GC pressure, and request latency**. Low message rates with huge payloads cost serialization; tiny payloads changing constantly generate heavy packet rates and context switches.

### 5.2. Fan-Out Grows with Node Count

Holding `f=1,000` updates/s and `D=1 KiB` constant, excluding overhead:

| N | `DeltaManager` Destinations/Update | Approx. Logical Send MiB/s |
|---:|---:|---:|
| 2 | 1 | 0.98 |
| 3 | 2 | 1.95 |
| 5 | 4 | 3.91 |
| 10 | 9 | 8.79 |

This table holds **total cluster update rate** fixed, so outbound traffic grows as `N-1`. If load also scales with `N` (each new node processes the same update rate), total replication traffic scales roughly as `N×(N-1)` in the simple model. Tomcat does not always ship the entire session on every mutation: `DeltaManager` transmits deltas, so actual byte sizes must be measured.

With `BackupManager`, logical destinations per update stay near one; total send scales closer to `f×D`, though failover placement, delivery/retries, and cluster metadata still grow with `N` and topology. Never assume one-backup automatically beats all-to-all in every workload; serialization and receiver hotspots can dominate.

### 5.3. Session Writes Per Request Is a Critical Metric

High HTTP RPS does not automatically mean high replication traffic:

- Stateless `GET /catalog` without touching sessions: zero session mutations to replicate.
- Read-only `GET /cart`: may emit no deltas depending on manager/activity tracking.
- `POST /cart/items` modifying a cart attribute: triggers replication when detected.
- Middleware calling `setAttribute("lastSeen", now)` **on every request**: turns nearly every request into a session write.

Suppose an app serves 2,000 requests/s where only 10% genuinely mutate sessions (`f ≈ 200` updates/s)—replication load stays far lower than if a filter calls `setAttribute` on every request (`f ≈ 2,000` updates/s). Before upgrading bandwidth, eliminate needless writes like custom `lastAccessTime`, per-request CSRF regeneration, or unoptimized flash messages.

Note that the container tracks `lastAccessedTime`/session timeouts internally per Manager mechanics; avoid stuffing an application timestamp attribute into `HttpSession` just for observability if it does not require replication.

### 5.4. Serialized Delta Size Can Be Surprisingly Large

Suppose a `cart` session attribute holds a `List<CartItem>` with 2,000 elements. The app adds one item and calls:

~~~java
session.setAttribute("cart", updatedCart);
~~~

Tomcat may serialize **the entire `cart` attribute value** in the delta per manager mechanics, not just the single newly added `CartItem`. A tiny business mutation does not automatically yield a tiny network payload when the attribute is a big object graph.

A cleaner design keeps `cartId` in the session and stores line items in a transactional database/cache. If carts must stay in sessions, use compact serializable DTOs, cap item counts, and measure serialized bytes in realistic scenarios.

### 5.5. Network Capacity Is Not Just Mbps

Track these signals side by side:

| Group | Signal |
|---|---|
| Payload | Replication bytes sent/received, average/max bytes per message |
| Message rate | Messages/s, queued messages, retry/failure counts |
| Latency | Replication send/ACK/application times, p95/p99 where instrumented |
| Network | RTT, packet loss, retransmissions, NIC utilization, drops |
| CPU/GC | Serialization CPU, allocation rate, GC pauses |
| Cluster state | Node joins/leaves, state transfer duration, membership stability |

A 10 Gbps NIC will not save tail latency if serializing complex objects or GC pauses stall the receiver. Conversely, adding network bandwidth cannot fix a non-serializable attribute.

### 5.6. State Transfer When a Node Joins

`DeltaManager` may transfer all live state when a new node joins or restarts. With `S` sessions averaging `B` serialized bytes/session:

~~~text
Approx state transfer payload ≈ S × B
Ideal minimum transfer time ≈ payload / effective network throughput
~~~

Actual duration also includes serialization/deserialization, source CPU, GC, protocol overhead, throttling, shared network contention, and scanning/building state. With 100,000 sessions × 20 KiB serialized, the raw payload alone reaches ~1.9 GiB—you cannot expect instant session readiness.

**Strictly separate HTTP readiness from replication readiness** when failover must preserve sessions. A newly booted node can return 200 on `/health/live` long before it is ready to take over affinity for existing sessions.

## 6. Memory Cost: Replicas, Object Graphs, and Buffers

### 6.1. Serialized Bytes Do Not Represent Total Heap

A Java object consumes memory for:

- Object headers, field alignment, object references.
- Arrays, `String` backing data, nested collections, and `Map`/`Set` entries.
- Session manager bookkeeping, timestamps, and metadata.
- Hash table over-allocation inside caches or managers.
- Temporary serialized byte arrays and channel send queues.
- Deserialized copies on replicas.
- Session attributes holding references to other object graphs.

Thus 5 KiB of serialized payload can map to much more—or less—than 5 KiB of live heap depending on structure; no universal multiplier fits all objects.

### 6.2. All-to-All Multiplies the Live Set

With `DeltaManager`, `S` active sessions, `H` live heap bytes per session, and `N` nodes, replicated live-set memory can approach `S×H` on **every node** in a synced all-to-all cluster. By contrast, sticky-only without replication distributes sessions evenly so each node holds roughly `S×H/N`.

This creates an often-overlooked effect: adding nodes to spread HTTP load may **fail to reduce per-node session memory** under all-to-all replication; every new node holds another full copy. Budget heap and GC even as business-logic CPU drops per node.

### 6.3. `BackupManager` Cuts Copies, Yet Can Skew

Under one-backup, each session has one owner and one backup. When evenly balanced, per-node session heap averages roughly `2×S×H/N`. However, backup placement can skew, and membership churn can overload one node with excess backup copies.

Recommended dashboard panels:

- Session counts/estimated bytes per node and role where metrics support it.
- Peak per-node heap after-GC, not just cluster averages.
- Replication queue bytes and state-transfer memory spikes.
- Frequency/size distributions of session mutations.

A node hit by backup skew can hit `-Xmx` during joins/rebalances even when its HTTP traffic looks low.

### 6.4. Concurrent Session Mutations Spike Transient Allocations

A node handling 500 concurrent requests—each modifying a cart and serializing 64 KiB—allocates megabytes of temporary buffers in milliseconds. With async transport, queued backlogs retain serialized messages longer. During network congestion, memory pressure stems not only from live sessions, but also from **unsent or unprocessed queued messages**.

Measure simultaneously:

- Tomcat in-flight requests and busy threads.
- Heap allocation rate and after-GC occupancy.
- Replication send queue depth/bytes where instrumented.
- Channel delays, drops, and retries.

Never bump `-Xmx` to "cure" a queue backlog if the root cause is a slow receiver or sustained packet loss.

### 6.5. Session Expiration and Garbage Collection

Expired sessions do not shrink JVM RSS instantaneously. Once the manager clears session references, objects are reclaimed only when unreachable and when JVM GC runs; committed heap may remain reserved by the JVM. With `DeltaManager`, expiration/invalidation must propagate across the cluster; a node missing a notification retains the stale copy until its own timeout or cleanup sweeps it.

Compare **session counts**, live heap after GC, JVM allocated/committed heap, and replication expire events. Never cite unchanged RSS after expiration as sole proof of a session leak.

## 7. Serialization: Prerequisite Before Talking About Replication

### 7.1. Marking the Webapp `distributable`

For a Jakarta Servlet app on Tomcat 10.1, in `WEB-INF/web.xml`:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<web-app xmlns="https://jakarta.ee/xml/ns/jakartaee"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="https://jakarta.ee/xml/ns/jakartaee
           https://jakarta.ee/xml/ns/jakartaee/web-app_6_0.xsd"
         version="6.0">
    <distributable/>
</web-app>
~~~

In a Tomcat cluster configuration, apps marked `distributable` bind to the configured cluster Manager per Context config. **`distributable` alone does not create a cluster**, make arbitrary Java objects `Serializable`, or test failover cases before deployment.

### 7.2. Java Serialization and Class Versions

Session attributes must match the serialization mechanism of your chosen Manager. Practically, with Tomcat replication, use DTO classes implementing `java.io.Serializable`, limit nested object graphs, and ensure all serialized fields stay valid.

~~~java
package com.example.inventory.session;

import java.io.Serializable;

public final class CartSummary implements Serializable {
    private static final long serialVersionUID = 1L;

    private final String cartId;
    private final int itemCount;

    public CartSummary(String cartId, int itemCount) {
        this.cartId = cartId;
        this.itemCount = itemCount;
    }

    public String getCartId() {
        return cartId;
    }

    public int getItemCount() {
        return itemCount;
    }
}
~~~

Storing only `cartId` and `itemCount` acts as a **convenience snapshot**, not the source of truth for item counts if another request updates the cart database. Whenever accuracy matters, read cart state from the transactional store.

### 7.3. Objects That Must Not Be Put in `HttpSession`

| Object | Problem |
|---|---|
| `java.sql.Connection` / `ResultSet` | Live DB/driver resources; unsuitable for serialization/sharing |
| `DataSource` / JNDI Context | Container-managed resource with local lifecycle |
| `Thread`, `ExecutorService`, `ScheduledFuture` | Execution state tied to one JVM/node |
| `HttpServletRequest` / `Response` | Request-scoped, not session state |
| `FileInputStream`, `Socket`, `Channel` | Local OS handles; cannot clone across nodes |
| `EntityManager` / Hibernate `Session` | Persistence context; non-thread-safe and lifecycle-bound |
| Large `byte[]` images, PDFs, reports | Inflates serialized payloads, network, heap, and GC |
| Objects holding secret credentials/tokens | Multiplies copies, access scope, and leak surface |
| Framework beans referencing container internals | Complex classloader/lifecycle and serialization chains |

Replace them with small identifiers or immutable DTOs, re-fetching resources from the container/DB on the new node. If a session requires `Externalizable`/custom serialization, test security and version compatibility thoroughly; never roll custom Java deserialization on untrusted data.

### 7.4. The `NotSerializableException` Trap

A DTO implementing `Serializable` that holds a non-`Serializable` field still fails serialization:

~~~java
public final class BadSessionValue implements java.io.Serializable {
    private static final long serialVersionUID = 1L;

    // Never place services or connection pools directly in sessions.
    private final Object resource;

    public BadSessionValue(Object resource) {
        this.resource = resource;
    }
}
~~~

If `resource` points to a non-serializable instance at runtime, session serialization throws `java.io.NotSerializableException` during replication. Marking a field `transient` makes sense only if the object is genuinely **unneeded after failover** and code rebuilds it safely. `transient` hides serialization exceptions while risking `NullPointerException` on the peer node if business logic expects a value.

### 7.5. `serialVersionUID` and Rolling Deployments

When class layouts change between WAR version A and B, deserializing A's session on B can throw `InvalidClassException` or type/class-not-found errors. `serialVersionUID` governs Java serialization compatibility checks, yet **does not guarantee compatible business semantics**. A newly added field defaulting to `null` after deserialization can alter B's behavior silently.

Adopt a compatibility policy for session DTOs:

- Keep DTOs small and schemas stable.
- Add fields backward-compatibly with clear default handling.
- Never remove or change field types without a migration plan.
- Test A→B and B→A through the load balancer during mixed-version rollouts.
- When cross-version sessions cannot be supported, plan draining/re-login or a versioned external store.

### 7.6. Serialization Is Not Encryption

Serialized sessions can hold user state and sensitive security attributes, yet Java serialization is merely object-graph encoding—not encryption. Protect the replication channel against unauthorized access, spoofing, and snooping. For highly sensitive data, minimize session contents and use proper secret management, access controls, and TLS.

## 8. Replication Timing and What Consistency Means

### 8.1. Request Boundaries Are Checkpoints, Not Transaction Commits

In typical Tomcat `SimpleTcpCluster` setups, `ReplicationValve` inspects request completion to trigger replication. Calling `session.setAttribute` mid-request **does not mean** data immediately exists on every node.

~~~text
t0  Request begins on A
t1  A modifies session attribute
t2  Application commits DB transaction (if any)
t3  ReplicationValve checks changes at request end
t4  A sends replication message
t5  B receives / applies session state
t6  Client sends next request to B
~~~

Ordering and gaps across `t2–t5` depend on code and send mode. If A crashes between `t2` and `t5`, the database committed while the replica still holds stale session state. Running inside one Servlet gives **no automatic distributed transaction** tying `HttpSession` replication to database commits.

### 8.2. Strong Consistency Is Not Guaranteed by Default

In multi-writer systems, distinguish:

- **Read-your-writes:** a client's subsequent request sees the write it just made.
- **Monotonic reads:** subsequent requests do not jump backward to older state.
- **Last-write-wins:** later writes overwrite earlier ones under a defined ordering rule.
- **Linearizability:** operations appear to execute in a single global atomic order.
- **Eventual convergence:** replicas converge to identical state once writes stop under healthy operation.

Tomcat in-memory replication targets session failover—**never claim it is a linearizable transactional store**. Even when a network send succeeds, concurrent requests may have mutated conflicting snapshots. Exact guarantees depend on Manager, channel options, application code, and failure models.

### 8.3. Read-Your-Writes Under Sticky Routing

A sticky LB steers normal requests from one client to node A, so follow-up reads see A's local state directly. Yet if A crashes or the LB switches routes, a request landing on B can read stale state inside the replication window.

Affinity **reduces the chance of reading stale sessions across requests**, without eliminating data-loss risks on crashes, cookie resets, route shifts, or concurrent cross-backend requests.

### 8.4. Replication Lag Matters More Than Status 200

A client getting HTTP 200 after editing a cart expects that cart to survive A's death. Under async replication, if B missed the delta, session RPO is non-zero. Sync mode narrows that window, yet still requires understanding ACK semantics and network partitions.

Never cite "HTTP response=200" or "TCP send succeeded" as sole proof every replica durably applied the state.

## 9. Concurrent Requests: Lost-Update Risks Even on a Perfect Network

### 9.1. Two Requests in One Session on a Single Node

A browser opens two tabs; requests A and B share one `HttpSession` and both read `cart count=2`:

~~~mermaid
sequenceDiagram
    participant R1 as Request A
    participant S as Session state
    participant R2 as Request B
    R1->>S: Read count=2
    R2->>S: Read count=2
    R1->>S: setAttribute(count=3)
    R2->>S: setAttribute(count=3)
    Note over S: Result is 3, though 4 was expected from two independent increments
~~~

Even when both hit Tomcat A with zero replication traffic, updates get lost because **read–modify–write is not atomic**. `HttpSession` does not turn attributes into a transaction engine. Synchronizing on a session object helps inside one JVM if designed carefully, yet fails across multiple nodes and risks deadlocks/blocking.

### 9.2. Two Concurrent Requests Across Nodes

When the LB is non-sticky or routing shifts mid-flight:

~~~text
Tomcat A reads session version v10
Tomcat B reads session version v10
A updates cart -> v11(A)
B updates shippingAddress -> v11(B)
Two deltas replicate in arbitrary order
~~~

If updates touch overlapping attributes/objects or lack conflict resolution, replicas can converge to a state missing one of the changes. Never assume updating two separate attributes is always conflict-free, because object graphs, invalidation, expiration, and manager dirty tracking interact.

### 9.3. Solutions for Data Requiring Accuracy

For inventory reservations, checkouts, payments, quotas, and loyalty balances:

- Use database transactions/row versions (optimistic locking) or atomic server-side operations.
- Require idempotency keys on retries and duplicate POSTs with side effects.
- Store versions/revisions in an authoritative store and check for conflicts.
- Keep session fields as UI cursors or cart IDs rather than transactional sources of truth.
- Use distributed locking/coordination only when strictly necessary, with clear timeouts and failure policies.

An `AtomicInteger` inside a session gives atomicity **only within one JVM**, not across replicas. A `synchronized` block inside a Servlet never locks threads on Tomcat B.

### 9.4. Do Not Mistake Delta Replication for Data Merging

"Delta" means the manager transmits tracked modifications—**not** CRDTs or business-level merge algorithms for concurrent edits. With a `List` cart, two independently edited lists will not safely merge items merely because deltas were sent.

For write-heavy concurrent workloads, use single-writer ownership or an authoritative transactional store rather than tuning `sendOptions` hoping `HttpSession` becomes a distributed database.

## 10. Synchronous vs. Asynchronous Replication: Latency vs. State-Loss Window

Tomcat Tribes offers channel send options including `async`, `use_ack`, and `sync`. Interpret them via **implementation message-delivery semantics**, not by translating option names into "guaranteed durable writes."

### 10.1. Asynchronous Transmission

In async mode, requests can return before peers apply the update. Flow:

~~~text
Tomcat A:
  update session
  enqueue/send async message -------> Channel/receiver processing
  return HTTP 200                    Tomcat B may lack new state yet

If A dies right now:
  B may recover an earlier version
~~~

Advantage: requests avoid waiting on the entire replication path in many configurations, lowering latency. Trade-off: replication lag, queue pressure, and risking loss of client-acknowledged updates if the primary crashes before replicas apply them.

### 10.2. Synchronous Transmission and ACKs

When configured for channel ACKs, the sender waits for confirmation per send options and timeouts; official Tomcat examples show:

~~~xml
<Cluster
    className="org.apache.catalina.ha.tcp.SimpleTcpCluster"
    channelSendOptions="use_ack,sync">
    <!-- Manager, Channel, Valve, and Listeners also need configuring -->
</Cluster>
~~~

This is an **attribute syntax snippet**, not a complete cluster configuration. For `DeltaManager`, `channelSendOptions` on `SimpleTcpCluster` governs channel messages. `BackupManager` uses its own replicated map configured via **`mapSendOptions`** on `BackupManager`; never assume `channelSendOptions` controls every send path across both managers.

ACK levels reflect channel receipt/processing per option and implementation. **Never equate Tomcat ACKs with durable `fsync`, database transaction commits, or linearized concurrency.** Under network partitions, ACK timeouts, or receiver crashes, the app still needs a tested failure policy.

### 10.3. Comparing Modes by Goal

| Criterion | Async | Sync with Acknowledgment |
|---|---|---|
| Request latency | Usually lower without waiting on replica application | Higher due to serialization, RTT, and receiver/ACK waits |
| Lost-update window on primary crash | Larger while messages sit queued/in transit | Narrower when ACKs align with semantics |
| Tail latency when backup slows | Piles into queues/lag | Directly spikes request latency or triggers send timeouts |
| During network partition | Queue/failure behavior per channel and manager | Blocks on ACK until timeout and error policy |
| Guarantees business DB ACID? | No | No |
| Resolves lost updates across two writers? | No | No |

Select the mode based on **session RPO**, latency SLOs, and failure models. Never enable sync everywhere assuming absolute safety, nor pick async solely from fast benchmarks without checking crash windows.

### 10.4. Factoring RTT into Latency Budgets

Assuming 2 ms serialization, 1 ms network RTT, 3 ms receiver apply, and 1 ms ACK/routing overhead, a sync round-trip adds a few milliseconds in ideal conditions. In practice, p99 jumps sharply under GC pauses, packet loss, retransmissions, or saturated receiver CPUs.

With `DeltaManager` across multiple replicas, critical-path latency follows how the sender/channel collects ACKs and tracks the slowest peer—not necessarily `k × RTT`. Never multiply RTT by replica count without verifying parallel vs. sequential send behavior.

### 10.5. Metrics to Capture When Switching Modes

- p50/p95/p99 HTTP latency on session-mutating routes.
- Replication message throughput/bytes and queue depth.
- ACK latency, timeouts, failed sends, and dropped messages where instrumented.
- Sender/receiver GC pauses and serialization CPU.
- Replication lag or state revision divergence in tests.
- Failover RPO from crash tests, not just steady load tests.

## 11. Sticky Sessions, `jvmRoute`, and Load Balancers

### 11.1. What Does Sticky Routing Solve?

Load balancers use session affinity so requests in the same session tend to hit the same Tomcat node. That reduces cross-node context switches, maximizes reading fresh local state, and improves caching. Yet affinity creates no copies: if the primary dies, node-local state still vanishes.

~~~text
Client JSESSIONID -> Load balancer -> Tomcat A
                                ├-> Tomcat B (when A unhealthy)
                                └-> Tomcat C
~~~

On failover, if B's replica is fresh enough, the session survives; otherwise, the client needs consistent missing-session handling (re-login, DB cart recovery, or clear notice).

### 11.2. `jvmRoute` and Session ID Suffixes

Tomcat's `Engine` has a `jvmRoute` attribute enabling supporting load balancers to read routes from session IDs. **Per-node** Engine example:

~~~xml
<!-- Tomcat A: -->
<Engine name="Catalina" defaultHost="localhost" jvmRoute="tc-a">
    <!-- Host, Cluster, and related configs -->
</Engine>

<!-- Tomcat B uses jvmRoute="tc-b" in node B's configuration. -->
~~~

When using route-suffix routing, `jvmRoute` must be **unique across the LB's worker pool and match LB/connector worker names**. Never duplicate one `jvmRoute` across nodes. While `JSESSIONID` carries the route tag, never log full session IDs, as they act like bearer credentials.

### 11.3. `JvmRouteBinderValve` and Post-Failover Routing

In certain Tomcat clustering setups, `JvmRouteBinderValve` rewrites the session's route after failover so the load balancer keeps subsequent requests sticky to the new node. Check Valve ordering, LB connector types, session manager behavior, and ID/cookie updates. Never assume enabling one Valve teaches every load balancer about affinity.

Some LBs issue dedicated cookies, cloud/ingress cookie affinity, or IP hashes. **IP hashing is not session-ID affinity**: corporate NAT collapses many users onto one node, and scaling nodes remaps hashes.

### 11.4. Affinity and Rolling Upgrades

If a user sticks to Tomcat A on WAR v1 while B runs v2, failover from A to B forces B to deserialize v1 class state. Affinity therefore does not eliminate session DTO compatibility requirements across mixed-version windows.

### 11.5. Managing Separate Failure Detection Systems

LBs typically rely on HTTP health/readiness or TCP probes, while Tomcat cluster membership relies on channel heartbeats and peer messages. **These two detectors can go out of sync:**

- The LB drops A while the cluster channel still considers A a member.
- The cluster marks A gone while the LB keeps routing requests to A.
- A node serves HTTP requests cleanly while its replication receiver has stalled.

Monitor both. Never treat HTTP 200 on `/health/live` as proof the cluster channel is healthy.

## 12. Session Attribute Mutations and Dirty Tracking

### 12.1. In-Place Mutations May Not Emit Deltas

Example:

~~~java
@SuppressWarnings("unchecked")
java.util.List<String> cart =
        (java.util.List<String>) session.getAttribute("cart");
cart.add("sku-100"); // Mutates old List without calling setAttribute.
~~~

Never assume mutating a `List` internally gets tracked by `DeltaManager` in every config. Per Tomcat guides, `DeltaManager` tracks actions like `setAttribute`/`removeAttribute`; dirty-tracking/full-state options affect exact behavior. To keep apps testable, **construct a new value or call `setAttribute` explicitly** whenever state changes.

### 12.2. Explicit Updates with Immutable DTOs

~~~java
CartSummary old =
        (CartSummary) session.getAttribute("cartSummary");
int nextCount = (old == null ? 1 : old.getItemCount() + 1);
CartSummary next = new CartSummary("cart-opaque-id", nextCount);
session.setAttribute("cartSummary", next);
~~~

This still **does not** stop lost updates across concurrent requests. Two requests can read `old` before either calls `setAttribute`, overwriting each other. When counts must be exact, update the authoritative DB via transactions/row versions and treat session summaries as secondary caches.

### 12.3. Replication Filters Can Skip Attributes

Managers offer attributes such as `sessionAttributeNameFilter` and `sessionAttributeValueClassNameFilter` to restrict which attributes replicate. Useful for omitting temporary items, yet risky because **primary keeps state that backup loses**.

Illustrative Manager snippet:

~~~xml
<Manager className="org.apache.catalina.ha.session.BackupManager"
         sessionAttributeNameFilter="(userState|cartSummary)"
         sessionAttributeValueClassNameFilter="(java\.lang\.String|com\.example\.inventory\.session\.CartSummary)" />
~~~

Check exact attribute names and regex matching rules on your Tomcat version before applying. XML attribute regexes are not simple wildcards—implementations often **anchor/full-match** them, and a bad regex silently drops critical attributes. Always verify actual deserialized sessions on backups, not just clean Tomcat startups.

### 12.4. Keep Attribute Keys and Types Stable

If WAR v1 writes `CartSummary` under `"cartSummary"` and WAR v2 swaps it to an incompatible `NewCartState`, class casts or deserialization break. Use version fields/migrations or maintain compatibility during rollouts.

Never put framework service beans in `HttpSession` and hope `transient` fields/factories silently rewire dependencies after failover.

### 12.5. When Skipping Replication Makes Sense

Good candidates to exclude:

- UI values trivially recomputed in one request (search result caches).
- Temporary buffers, upload streams, network clients.
- Ephemeral metric counters and tracing contexts.

Candidates requiring careful evaluation:

- Login/session principals.
- CSRF/token state under explicit security policies.
- Cart state lacking an authoritative copy.
- Locales/timezones and preferences rebuildable from profiles.

Decide based on **acceptable user-facing post-failover behavior**, not attribute size alone.

## 13. Logout, Invalidation, Session Fixation, and Security Boundaries

### 13.1. Invalidation Must Account for Replica Lag

On logout, apps typically call `session.invalidate()`. In clusters, whether peers receive invalidation immediately depends on channels and network state. If A returns logout success and the client sends the old session ID to B within the replication window, B might still honor stale state.

**Never rely solely on eventual session invalidation for privilege revocation** when business rules require instant logout or immediate account suspension. Use authoritative revocation/session-version stores or re-check account status in your authorization layer based on your threat model and latency budget.

### 13.2. Login State Is Not a Business Transaction

Sessions may hold user IDs, roles, or verified auth claims, yet:

- Never store raw passwords, unneeded secrets, or huge principal graphs.
- User permissions can change while a session stays alive.
- Two nodes may briefly hold diverging claims.
- Sensitive operations must re-verify permissions against an authoritative source or within an acceptable cache/revocation policy.

If immediate permission revocation is mandatory, do not rely solely on session idle timeouts or replicated session TTLs.

### 13.3. Session Fixation Protection

The Servlet API supports rotating session IDs on authentication state changes, e.g., `HttpServletRequest.changeSessionId()`. In clusters, test ID/route updates, cookie refreshes, and ensuring old copies are invalidated and unusable.

Never confuse rotating an ID with successfully replicating all attributes. Nodes still need consistent state and security enforcement. Pair with `Secure`, `HttpOnly`, and `SameSite` cookies, frontend TLS, and proper logout rotation.

### 13.4. Replication Channels Carry Sensitive Data

Never assume Java serialization encrypts payloads. Cluster traffic exposes user attributes, token-like values, roles, locales, carts, and identifiers. Run clusters on trusted private networks; where threat models require, enable supported channel TLS/encryption per your Tomcat version's documentation.

Never expose Tribes receiver/membership ports to the public Internet. Allowing untrusted nodes into a cluster grants more than read access—a rogue peer can inject faults, poison state, or disrupt availability. Protect and audit cluster config, secrets, and authentication.

### 13.5. Tomcat Clustering Does Not Replace API Authorization

Even with a perfectly synchronized cluster, a valid session never entitles user A to view user B's orders. Enforce resource/tenant authorization on every request per application rules. **Session availability** and **access-control correctness** are separate requirements.

## 14. Expiration, Session Passivation, and Listener Side Effects

### 14.1. Relevant Listeners

| Listener | When Involved |
|---|---|
| `HttpSessionListener` | Session creation/destruction per lifecycle |
| `HttpSessionAttributeListener` | Attribute added/replaced/removed |
| `HttpSessionBindingListener` | Object bound/unbound in a session |
| `HttpSessionActivationListener` | Session passivation/activation where container supports |

Callbacks behave differently when sessions deserialize/activate on replicas, or when `notifyListenersOnReplication`/`notifySessionListenersOnReplication` are toggled. **Never assume every listener fires once and only once cluster-wide.**

### 14.2. Never Run Non-Idempotent Side Effects in Listeners

If a listener emails "session expired" or releases inventory on expiry, multiple nodes may handle related events and trigger duplicate or out-of-order side effects. Session expiration **should never be the sole authoritative trigger** for billing, refunds, or financial mutations.

Solution: model durable business events in databases/brokers with idempotency and clear ownership; restrict session listeners to local cleanup or telemetry.

### 14.3. Timeouts and Clock Skew

Idle timeouts track `lastAccessedTime` per manager lifecycle. Large clock skew across nodes makes expirations and log timelines erratic. Enforce NTP/clock sync, consistent timeout configs, and failover testing.

Never treat idle timeout as the sole security boundary when session revocation, admin suspension, or absolute lifetime rules apply; enforce hard rules at the authoritative security layer.

### 14.4. Session Persistence Differs from Replication

Passivation/activation under `PersistentManager` saves state to disk/DB Stores per policy. Cluster replication also deserializes/reconstructs sessions, yet **listener callbacks and persistence hooks do not share identical semantics across all Managers**. Check your exact manager's behavior and test callbacks across deploys, failovers, expirations, and invalidations.

Implementing `HttpSessionActivationListener` does not guarantee an object is fully serializable or valid on a peer node. Inspect the full object graph and business assumptions.

## 15. Rolling Deployments: Serialized State Compatibility Between WAR Versions

In zero-downtime rollouts, nodes update sequentially. If A runs Inventory v1 while B runs Inventory v2, replication or failover forces B to deserialize v1's data. This is a **schema compatibility problem**, not just copying bytes.

### 15.1. Common Risks

- v2 deleted a class v1 stored in sessions.
- v2 renamed a package/class or broke `serialVersionUID`.
- v2 changed a field type from `String` to a custom object.
- v1 wrote an enum constant v2 removed.
- Versions use differing serialization/caching frameworks.
- Deserialization succeeds without errors, yet v2 interprets attribute semantics differently.
- A session updated on v2 routes back to v1 on failover/rollback (backward direction).

Testing only v1→v2 fails if the LB can route requests back to v1 during rollout. **Bidirectional mixed-version compatibility** is essential unless traffic is strictly version-isolated.

### 15.2. Deployment Strategies

| Strategy | Behavior | Trade-Off |
|---|---|---|
| Keep session DTO schema stable | Both v1 and v2 deserialize identical attributes | Constrains schema evolution |
| Versioned DTOs + migration | Reads old formats and upgrades incrementally | Complex migration code and tests |
| Blue/green with session affinity | Avoids sharing sessions across differing versions | Requires drain management and cutover bounds |
| Force re-login on major schema changes | Discards incompatible state cleanly | UX friction and support impact |
| External transactional session store with versioned schema | Decouples nodes from JVM object serialization | New dependency and concurrency rules |

Blue/green does not automatically eliminate session loss at traffic cutover. If the old pool shuts down without compatible state on the new pool, users still re-login or recover state from durable storage.

### 15.3. Deployment Compatibility Test Matrix

| Producer Version | Consumer Version | Test Case |
|---|---|---|
| v1 | v1 | Baseline session failover |
| v1 | v2 | v2 reads legacy state |
| v2 | v1 | Rollback to v1 after v2 updated state |
| v2 | v2 | Post-rollout steady state |
| v1 active | v2 joining | State transfer during concurrent rollout |
| v2 invalidating | v1 serving requests | Cross-version logout/expiry races |

For carts, auth state, and CSRF tokens, verify **business outputs**—not just HTTP 200. A page might return 200 with a missing cart item, or a security filter might admit stale claims silently.

### 15.4. Session Classloaders and Memory Leaks

Cluster managers can retain object graphs across classloader generations during redeploys and state transfers. If an old webapp leaks threads, `ThreadLocal`s, logging handlers, or JDBC drivers, old classloaders stay pinned, inflating Metaspace and heap. Pair **network replication monitoring** with **classloader lifecycle metrics** during rollouts.

Never "fix" session schemas by dumping all app classes into `$CATALINA_BASE/lib`; that breaks isolation, triggers WAR library conflicts, and pins classes past webapp lifecycles.

## 16. Cluster Membership, Network Partitions, and Consistency

Tomcat `SimpleTcpCluster` uses Apache Tribes for group communication and membership. Tomcat guides describe multicast heartbeats as default discovery alongside TCP replication. Environments lacking multicast (many Kubernetes/cloud networks) require static members or supported discovery integrations.

### 16.1. Membership Views Are Not Instant Global Truth

Two nodes can temporarily hold conflicting membership views during a partition:

~~~text
Before partition: A <--> B <--> C

Link breaks:
  A sees B/C unresponsive
  B and C still communicate
  LB may keep routing to A until health checks fail
~~~

If requests hit both sides and mutate the same session across isolated partitions, state **diverges**. Once healed, Tomcat cluster replication does not act as a consensus database reconciling divergent writes automatically.

### 16.2. Define Your Failure Model Explicitly

| Failure | What to Verify |
|---|---|
| Primary process crash | Does backup hold state and LB eject primary fast? |
| Backup process crash | Does Manager assign a new backup and re-replicate? |
| Replication TCP blocked | Does app fail open, fail closed, or queue unboundedly? |
| Multicast discovery broken | Are node discovery and cluster views intact? |
| High latency/packet loss | Do HTTP p99 and ACK/send timeouts spike? |
| Dual-node failure | Do RPO/session losses stay inside targets? |
| AZ/network partition | Are concurrent writers hitting both sides? |
| Sudden join/restart | Do state transfers/readiness spike CPU/network? |

A system tolerating occasional re-logins needs a very different failure policy from one requiring instant global logout revocation. No single `channelSendOptions` setting optimizes both.

### 16.3. Membership Security

Confine membership and replication traffic inside a strict trust boundary. In modern Tomcat 10.1, Cluster docs describe channel TLS options requiring native/OpenSSL support and `secure`/PSK config; verify exact version/environment requirements before enabling. If dynamic multicast discovery remains enabled, discovery heartbeats may still stay unencrypted even when the data channel uses TLS.

Never copy default multicast addresses/ports onto multi-cluster networks expecting isolation. Set distinct cluster identities/discovery and strict network ACLs so unrelated nodes cannot join accidentally.

### 16.4. Never Mistake LB Health Checks for Membership Checks

An LB may see `/health/ready` pass even while the replication channel is broken. Where post-failover sessions must survive, readiness should aggregate key checks:

- Application/Servlet startup completed with compatible WAR version.
- Session manager/replication state satisfies readiness policy.
- Cluster channel is healthy or deliberately degraded per policy.
- Critical business dependencies are reachable.

Avoid running heavy DB queries or synchronous cluster handshakes on every health probe; use cached health status with clear policies.

## 17. Balancing Availability and Consistency by Business Need

### 17.1. Which Session State Can Be Lost?

Build a classification table:

| Attribute / Use Case | If 1 Update Is Lost | Stale Copy Tolerable? | Design Approach |
|---|---|---|---|
| Locale, theme | UI reverts to default | Usually yes | Lean session; reloadable from profile |
| Flash messages | One toast missed | UX-dependent | Best effort or notification store |
| Pagination/filters | Loses page position | Usually yes | URL / client state |
| Shopping cart summary | Item missing | Often unacceptable | Cart ID + authoritative cart DB |
| Authentication session | Unexpected logout | SLA-dependent | Session replication / external auth session |
| Logout/revocation | Old state stays usable | Usually no | Authoritative revocation / check |
| Checkout/payment | Orders duplicated/lost | Never | Transactional DB, idempotency keys |
| Inventory reservation | Wrong stock counts | Never | Atomic DB operations / locking |

Do not dump everything into `HttpSession` for convenience: on failover, expendable UI hints can rebuild; strict invariants belong in stores offering matching guarantees.

### 17.2. Session RPO/RTO in SLOs

A stateful application availability SLO might specify:

- 99.9% successful requests over 28 days.
- p95 latency under published threshold.
- Target session continuity success rate after **a controlled node crash**.
- Bounded session update loss window during failover.
- LB primary-switch RTO within UX limits.

Exact numbers require agreement across business/product and SRE—Tomcat config never defines SLOs for you. If users get bounced to login after a crash while the app serves HTTP 200 on the login page, HTTP availability SLIs look green while session continuity SLIs failed.

### 17.3. Session Continuity vs. Business Correctness

A session may survive on B while carts look stale, auth claims lag, or a POST executes twice. Verify all of:

- Session ID/identity still recognized.
- Required attributes hold the expected version.
- Zero lost database transactions.
- Zero duplicate side effects from retries.
- Zero revoked permissions honored post-logout or account suspension.

An increase in `activeSessions` on B after failover never proves these five criteria passed.

## 18. External Session Stores and Stateless Options

When replication cost or consistency complexity outweighs benefits, move state out of Tomcat JVMs:

~~~mermaid
flowchart TB
    Client --> LB[Load balancer]
    LB --> A[Tomcat A]
    LB --> B[Tomcat B]
    A --> SS[(External session store)]
    B --> SS
    A --> DB[(Business DB)]
    B --> DB
~~~

External stores are provided by the application/framework—such as Redis-backed session managers via matching integrations. **Tomcat `BackupManager` does not connect to Redis natively**: you need the right dependency/session repository/framework/filter and security config.

### 18.1. Advantages

- App nodes stay largely stateless regarding session state, easing scaling and replacement.
- Avoids all-to-all N-JVM replication fan-out.
- Centralizes TTL, revocation, and data ownership policies.
- Separates app heap usage from session state footprints.

### 18.2. New Costs and Risks

- Remote read/write RTT on session accesses, or cache coherence if cached locally on nodes.
- Store availability becomes a hard dependency for logins/carts.
- Concurrent update atomicity depends on the session repository implementation.
- Store TTLs/evictions, serialization, version compatibility, and memory/disk sizing.
- Redis replication/failover introduces its own RPO/RTO—never automatically zero-loss.
- Network ACLs, TLS/auth, credentials, and retention policies must be managed.

Never assume an external store enforces strong consistency: if a framework reads an entire session blob, mutates it, and overwrites without version checks, lost updates still happen.

### 18.3. Limits of Stateless Tokens

Signed JWT/PASETO or self-contained access tokens let Tomcat nodes verify claims using shared keys without per-request session lookups, shrinking server session footprints. Yet tokens carry:

- Larger request header overhead on every call.
- Complex revocation and key rotation semantics.
- Stale permissions until token expiry.
- Browser cookie/token storage and CSRF/XSS exposure.
- Workflows that still need server-side database state.

Never cram transactional cart/checkout state into a JWT just to dodge replication. Keep tokens short-lived, minimal (no unneeded PII/secrets), and backed by refresh/revocation rules matching your threat model.

### 18.4. Decision Matrix

| Primary Condition | Direction to Evaluate First |
|---|---|
| 2–3 nodes, small DTOs, best-effort failover acceptable | Tomcat `DeltaManager` |
| Many nodes, want fewer copies within Tomcat cluster | `BackupManager` |
| Shared/persistent state needed across deployments | External session repository or persistence, auditing consistency |
| Mostly stateless REST APIs | Minimize `HttpSession`; use tokens + transactional business store |
| Strong instant logout/revocation required | Authoritative auth/session store, not async replication alone |
| Sessions hold large carts/report bytes | Move heavy data to DB/object storage; keep IDs in session |
| Multi-region, partitions, high latency | Avoid treating in-memory all-to-all as global strong consistency |

Never pick an architecture from node count alone. Mutation rates, payload sizes, network topology, auth/logout rules, failure models, release versioning, and TCO all matter.

## 19. Tomcat Cluster Configuration: Components to Control

`<Cluster>` can be declared in `Engine` or `Host` inside `server.xml`. Every node needs a unique `jvmRoute`, accurate receiver address, scoped membership, and compatible app/Context names. Never drop in `<Cluster>` alone and assume failover works.

| Component | Role |
|---|---|
| `SimpleTcpCluster` | Instantiates and wires cluster pieces |
| `DeltaManager`/`BackupManager` | Chooses session storage/replication strategy |
| `GroupChannel` | Apache Tribes transport channel |
| `Membership` | Tracks cluster members |
| `Receiver` and `Sender` | Receives/transmits replication payloads |
| `ReplicationValve` | Triggers dirty inspection at request boundaries |
| `ClusterSessionListener` | Receives/applies cluster session messages |
| `JvmRouteBinderValve` | Assists route updates on failover in matching setups |

Minimal `<Cluster>` inside `Host`:

~~~xml
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster" />
~~~

This follows Tomcat's guide solely to **explain defaults**—never deploy verbatim to production. Defaults invoke `DeltaManager`/all-to-all and default discovery/networking; production configs must explicitly specify managers, channels, permissions, filtering, member identities, monitoring, and backup policies.

### 19.1. Manager Template and Choosing `BackupManager`

Example selecting `BackupManager` as the template for `distributable` webapps:

~~~xml
<Cluster className="org.apache.catalina.ha.tcp.SimpleTcpCluster"
         channelSendOptions="async">
    <Manager className="org.apache.catalina.ha.session.BackupManager"
             expireSessionsOnShutdown="false"
             mapSendOptions="use_ack,sync" />
    <!-- Still requires Channel, Receiver, Sender, Membership, Valve, Listener. -->
</Cluster>
~~~

This XML is an **illustrative frame**, missing the `Channel` block required for controlled clustering. With `BackupManager`, `mapSendOptions` governs the manager's replicated map, unlike `DeltaManager` which relies on `SimpleTcpCluster`'s `channelSendOptions`. Apps can also override `Manager` inside `Context`; verify the actual active Manager instance and keep configs consistent across nodes.

### 19.2. Marking the Application `distributable`

In `WEB-INF/web.xml`:

~~~xml
<distributable/>
~~~

This tells the container the app expects distributed sessions and lets Tomcat attach the cluster Manager per policy. It does not guarantee stored attributes serialize cleanly—run serialization/failover tests. If Spring Session or an external repository already manages `HttpSession`, verify interactions to avoid **two overlapping session storage/replication layers** running accidentally.

### 19.3. Membership, Receiver, and Sender

Components commonly shown in Tomcat documentation:

~~~xml
<Channel className="org.apache.catalina.tribes.group.GroupChannel">
    <Membership className="org.apache.catalina.tribes.membership.McastService"
                address="228.0.0.4"
                port="45564"
                frequency="500"
                dropTime="3000" />
    <Receiver className="org.apache.catalina.tribes.transport.nio.NioReceiver"
              address="auto"
              port="5000"
              selectorTimeout="100"
              maxThreads="6" />
    <Sender className="org.apache.catalina.tribes.transport.ReplicationTransmitter">
        <Transport className="org.apache.catalina.tribes.transport.nio.PooledParallelSender" />
    </Sender>
    <Interceptor className="org.apache.catalina.tribes.group.interceptors.TcpFailureDetector" />
    <Interceptor className="org.apache.catalina.tribes.group.interceptors.MessageDispatchInterceptor" />
</Channel>
~~~

This illustrates **nested components**, not a recommendation to use multicast `228.0.0.4` in production. Clouds/Kubernetes often block multicast; `Receiver` `address="auto"` may resolve the wrong NIC; ports need isolation and strict network policies. Choose static membership or supported discovery plus TLS appropriate for your Tomcat version and network.

### 19.4. `ReplicationValve`, `ClusterSessionListener`

~~~xml
<Valve className="org.apache.catalina.ha.tcp.ReplicationValve" />
<ClusterListener className="org.apache.catalina.ha.session.ClusterSessionListener" />
~~~

These also sit inside `<Cluster>`, working only when surrounding parts are properly set up. `ReplicationValve`'s `filter` can skip static resource paths guaranteed never to touch sessions, yet **never** exclude URLs where filters/controllers mutate sessions (e.g., security middleware). A bad filter skips replicating critical requests.

### 19.5. A "Working" Config Is Not Automatically "Safe"

Before going live:

- Verify actual membership via logs/JMX, not just clean Tomcat startup.
- Expose replication receivers only to trusted peers.
- Separate staging and production cluster identities.
- Verify tested manager, send/ACK options, routes, and timeouts.
- Ensure WAR/class/session contract compatibility across nodes.
- Monitor payload bytes, replication failures, state transfers, and memory.
- Confirm LB failover and readiness never route existing sessions to nodes before state arrives.

Never enable `FarmWarDeployer` or dynamic deployment just to "make replication work"; WAR distribution is a separate feature adding privileges and security risks that require independent review.

## 20. Observability: Measure Cost and Consistency Rather Than Guessing from Config

Tomcat exposes MBeans for Cluster, Manager, `ReplicationValve`, and membership. Exact ObjectNames, attributes, and counters change across Tomcat versions, Managers, and exporters; vital signals like **serialized bytes per update or end-to-end replication lag** may not exist by default and require custom instrumentation in test environments.

### 20.1. Minimum Signal Layers

| Layer | Logical Metrics Needed | Question Answered |
|---|---|---|
| Edge/LB | RPS, sticky hits/failovers, 5xx, healthy backends | Are requests shifting nodes and failing users? |
| Tomcat HTTP | Busy threads, connections, request durations, 5xx | Is replication inflating tail latency or stalling threads? |
| Session Manager | Active, created, expired, invalidated sessions | How are session counts and lifecycles behaving? |
| Replication channel | Members, sends/receives, failures, queue/ACK times | Are nodes genuinely exchanging replication? |
| JVM | Heap used/after-GC, metaspace, allocation rate, GC pauses | Are replicas and buffers straining memory/GC? |
| Network | Bytes/s, retransmissions, RTT, drops | Is fan-out saturating capacity? |
| Application | Session mutation rate, serialized bytes, state revisions | How many session writes is the workload generating? |
| Database | Transactions, locks, app errors | Is session state substituting for business data? |

**`activeSessions` is not concurrent users.** Sessions sit idle, users open multiple devices, and replicas of the same session appear across multiple nodes. Never sum node `activeSessions` cluster-wide to report unique users.

### 20.2. Distinguishing Real Exporter Metrics from Custom Instrumentation

Example custom metric names for staging/dashboards:

~~~text
inventory_session_mutations_total
inventory_session_serialized_bytes_total
inventory_session_replication_send_failures_total
inventory_session_replication_ack_seconds_bucket
inventory_session_replication_lag_seconds_bucket
inventory_session_revision_mismatches_total
inventory_session_failover_success_total
inventory_session_failover_failure_total
~~~

These names **are not built-in Tomcat 10.1 metrics**. Unless the app instruments and exports them, Grafana queries return "No data." Define exact semantics per metric:

- Which requests increment mutations—does a no-op `setAttribute` count?
- Does serialized bytes measure raw payload, wire bytes, or object graph size?
- When does ACK latency stop—does it include apply and durable write?
- Is lag measured via synced clocks or revision markers?
- Does failover success check only session presence or valid business attributes?

Good dashboards document these definitions in panel descriptions/runbooks instead of vaguely labeling a chart "replication latency."

### 20.3. What Can JMX Expose?

Tomcat clustering docs list MBeans for Cluster, Manager, Member, and `ReplicationValve` at Host/Engine scope, exposing Manager attributes and counters viewable via authorized tooling. Never expose JMX management ports to the Internet. Use Prometheus JMX Exporter or an internal least-privilege collector, verifying exact ObjectNames/attributes against your running runtime.

### 20.4. Suggested Dashboard Layout

~~~text
SERVICE INVENTORY | production | cluster | WAR version
  --------------------------------------------------------
  Client RPS | 5xx | p95/p99 | session continuity SLI
  --------------------------------------------------------
  Members healthy | LB routing | failover count | partitions
  --------------------------------------------------------
  Session count | mutations/s | serialized bytes/s | replication error rate
  --------------------------------------------------------
  Sender/receiver throughput | ACK p99 | queue depth | transfer time
  --------------------------------------------------------
  Per-node heap after-GC | GC pause | thread/CPU | RSS/cgroup limit
  --------------------------------------------------------
  Session revision mismatch | logout/revocation test | deploy annotations
~~~

Include per-node, per-app, and top-N breakdowns rather than cluster averages alone. Under all-to-all, watch single-node outbound traffic alongside cluster totals; under one-backup, watch **max load on any single backup node** to spot skew.

### 20.5. Sample PromQL for Custom-Instrumented Metrics

Assuming the app exposes the metrics from 20.2:

~~~promql
sum by (instance) (
  rate(inventory_session_serialized_bytes_total{
    environment="production"
  }[5m])
)
~~~

Output units are bytes/s when the counter records bytes. Treat metric names and labels as illustrative—map to verified names in real setups. Replication send error rate:

~~~promql
sum(rate(inventory_session_replication_send_failures_total[5m]))
~~~

Never equate `error_count == 0` with fresh replicas: backed-up async queues may not have logged send failures yet. Add queue backlogs, latest-applied revisions, and synthetic failover probes.

### 20.6. Impact-Driven Alerts

| Category | Recommendation |
|---|---|
| Page on customer impact | Significant session continuity loss, login/cart failures, 5xx/latency breaching SLO |
| Capacity warning | Replication queues rising steadily, throughput nearing budget, ACK p99 climbing |
| Memory warning | Rising after-GC heap/session counts, backup skew, GC pauses nearing impact |
| Health warning | Missing cluster members, split membership views, failed state transfers |
| Security | Unauthorized node join attempts, channel/secret anomalies |

Every alert needs an owner, threshold/window, volume guard, runbook, dashboard link, and No-Data rule. If an exporter dies, you lost observability—not necessarily session replication—so check service SLIs and channel logs.

## 21. Workload Sizing: Comparing Models with Real Measurements

### 21.1. 8-Node Cluster Example

Suppose:

- `N=8`, `S=50,000` live sessions.
- `H=40 KiB` live heap/session/replica.
- `f=1,000` session mutations/s.
- `D=20 KiB` average serialized payload/update.
- Omitting protocol overhead, retries, and state transfers.

Estimated numbers:

| Logical Metric | `DeltaManager` | `BackupManager` |
|---|---:|---:|
| Replicas/session `r` | 8 | 2 |
| Total cluster session heap | ~15.26 GiB | ~3.81 GiB |
| Recipients/update `k` | 7 | 1 |
| Logical payload send | ~136.72 MiB/s | ~19.53 MiB/s |

These are cluster-wide totals, not load on one NIC. Note that 136.72 MiB/s is large even before wire bytes: serialization overhead, network headers, control messages, retries, and state transfers shift observed traffic further.

### 21.2. Per-Node Capacity and Traffic Placement

With `DeltaManager`, every node holds all 50,000 sessions (~1.91 GiB session live heap by `H`) before counting application or GC overhead. A Tomcat pod with `-Xmx 2 GiB` lacks reasonable headroom for this session graph.

With `BackupManager`, if evenly spread, each node holds roughly two-eighths of total sessions (~12,500 copies), or ~0.48 GiB session live heap/node—though backup skew and replication queues can push individual nodes above average.

These calculations require **measuring real `H`**, not just serialized bytes; if session object graphs reference shared app caches, compute retained bytes carefully to avoid double counting.

### 21.3. Adding State Transfer Time

Suppose `S=50,000` sessions × 10 KiB serialized when a new node syncs (~488 MiB payload). Even at 100 MiB/s effective throughput, the raw byte-transfer lower bound is nearly 4.9 seconds before adding serialization/deserialization, GC, protocol, competing traffic, and startup checks.

**Benchmark state transfers at p95/p99 on realistic datasets**, not once on an idle local LAN. When multiple nodes restart simultaneously, concurrent state transfers compete for bandwidth and heap.

### 21.4. Shrinking Sessions Delivers Compound Wins

Cutting `H` by storing only cart ID, role/version, or locale instead of full DTO graphs:

- Cuts live heap on every replica.
- Cuts serialization payload across mutations when graphs were bundled.
- Cuts serialization/deserialization CPU and GC allocations.
- Cuts state transfer time on node joins.
- Reduces class/version incompatibility exposure.

Moving data to the DB adds DB reads/writes and consistency considerations—do not call it "free." The goal is putting data in **its proper owning tier** instead of replicating redundant state.

### 21.5. Measure by Session Shape, Not Just Averages

An app with 99% tiny 2 KiB sessions and 1% huge 5 MiB sessions has tail sizes that dominate memory and state transfers. Measure **p50/p95/p99 serialized bytes/session and mutation payloads** alongside max caps. Enforce attribute/workflow size quotas so one account cannot push an oversized session graph that puts the whole cluster under GC pressure.

## 22. Staging Lab: Observing Stale State After Failover

Run only on **authorized staging systems** with synthetic data and restricted networks. Never kill nodes, block cluster traffic, or inject network partitions in production. Verify state correctness, not just HTTP 200 counts.

### 22.1. Preparation

- Two independent Tomcat 10.1 nodes A and B running identical test Inventory WARs.
- Context `/inventory` with `<distributable/>` in `WEB-INF/web.xml`.
- Configured Cluster Manager with observable member/send metrics (e.g., `BackupManager`).
- Staging LB or reverse proxy capable of shifting traffic between nodes.
- Distinct `jvmRoute`/hostname per node; never mix production session cookies.
- Session state kept as a small serializable DTO or `Integer`.
- Logs and metrics tracking node, revision, request ID, session continuity, JMX/GC/network.

Before starting, confirm both nodes run **identical context paths and compatible class versions**, membership works, receivers are not public, and backups hold real sessions. Two running Tomcat processes alone do not prove a cluster formed.

### 22.2. Revision Test Servlet (Staging Only)

~~~java
package com.example.inventory.diagnostics;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import jakarta.servlet.http.HttpSession;
import java.io.IOException;

@WebServlet("/internal/session-revision")
public final class SessionRevisionServlet extends HttpServlet {
    @Override
    protected void doGet(
            HttpServletRequest request,
            HttpServletResponse response) throws IOException {
        HttpSession session = request.getSession(true);
        Integer old = (Integer) session.getAttribute("revision");
        int next = old == null ? 1 : old + 1;
        session.setAttribute("revision", next);

        String node = System.getProperty("inventory.node", "unknown");
        response.setContentType("text/plain;charset=UTF-8");
        response.getWriter().printf(
                "node=%s revision=%d%n", node, next);
    }
}
~~~

**Warning:** this is a diagnostic example, not a concurrency-safe business counter. Two parallel requests still suffer lost updates. Deploy only to staging behind access controls and strip from production artifacts. Never return raw session IDs or log them.

### 22.3. Creating a Session and Saving Cookies on the Test Machine

Example against a staging ingress endpoint:

~~~bash
curl -sS -c ./session-test-cookies.txt \
  https://inventory-staging.example.test/inventory/internal/session-revision

curl -sS -b ./session-test-cookies.txt \
  https://inventory-staging.example.test/inventory/internal/session-revision
~~~

The cookie jar carries a session credential. Keep it solely in a secured test environment, never commit it to Git or attach to tickets, and delete it post-test. Hostnames and paths are illustrative, not live targets.

Confirm `node` stays steady and `revision` increments on the primary. Never use this demo Servlet to verify atomic cross-request increments under concurrency.

### 22.4. Graceful Failover Test

1. Record the revision after a completed request on A.
2. Confirm the session replicated to B using your Manager's inspection tooling.
3. Gracefully drain/shut down A to remove it from the staging LB.
4. Send a new request with **the same cookie jar** through the LB.
5. Verify B serves the response and `revision` continues sequentially as expected.
6. Observe route suffix/cookie updates, cluster events, and session activation.
7. Rejoin A; measure state transfer time and p95 latency.

Graceful draining gives replication time to settle, so passing this does not prove RPO under sudden primary crashes.

### 22.5. Abrupt Crash and Lost-Update Window Test

In staging with synthetic data:

1. Create a session/revision on A and verify B holds its backup.
2. Perform a new mutation on A under controlled network conditions.
3. Crash A via an approved test mechanism rather than graceful drain.
4. Route the next request to B through the LB.
5. Inspect `revision` and object state; count lost updates.
6. Repeat multiple times across separate async and sync/ACK configurations.

Never run crash tests on production clusters or live data. Crash timing is sensitive—run multiple iterations to bound risk windows rather than treating one lucky pass as `RPO=0`.

### 22.6. In-Place Mutation Test

Run two variants:

- **Variant A:** fetch a `List` from the session, append an item, and skip `setAttribute`.
- **Variant B:** construct a new `List` and call `session.setAttribute` with the updated value.

Trigger failover after each and inspect surviving state. Observe your Manager's dirty-tracking/delta rules. Results vary by flags; the goal is learning how your implementation **genuinely detects changes**.

### 22.7. Non-`Serializable` Test

In an isolated test WAR, put an object with a non-`Serializable` field into the session and inspect replication logs and backup state. Seeing primary continue serving HTTP 200 while failover drops state demonstrates why HTTP 200 never proves replication works.

Never use serialization tests on credentials or untrusted objects. Catching invalid attributes early in CI unit/integration tests costs far less than debugging post-deploy outages.

### 22.8. Rolling v1/v2 Test

Exercise the matrix:

1. WAR v1 on both A and B; confirm baseline session failover.
2. Deploy v2 to B while keeping A on v1; test v1→v2.
3. Write state on v2, then route back to v1; test v2→v1.
4. Roll back B to v1 and inspect migrated session state.
5. Compare latency, serialization errors, classloader/Metaspace, and memory.

Never apply irreversible DB schema changes just to test session class compatibility. If the app does not support mixed-version sessions, test your approved blue/green or forced-relogin strategy instead.

### 22.9. Network Budget and Queue Test

In staging:

- Run a workload of 95% read-only sessions and 5% writes.
- Run a second workload with 50% writes to watch replication rates jump.
- Step up payload/session sizes within safe quotas.
- Measure serialized bytes, packets, CPU/GC, and p99 responses.
- Inject controlled network latency/packet loss using authorized tools with bounded blast radius.

Never ramp mutation rates/payloads unboundedly—the goal is finding **safe operating thresholds**, not creating an uncontrolled DoS.

## 23. Acceptance Matrix: State Correctness, Latency, and Capacity

| Scenario | Functional Expectation | Required Metrics / Outputs |
|---|---|---|
| Session creation and updates | Session retains valid identity/revision | App state, session counters, backup acknowledgments |
| Read-only requests | No needless replication outside policy | Mutation rate and replication bytes |
| Graceful primary drain | Session continues or degrades cleanly per contract | Routes, continuity outcomes, failed requests |
| Abrupt primary crash | State loss stays within acceptable RPO | Stale revision count, lost update count |
| Backup crash | Manager re-establishes backup or alerts degraded | Membership/backup assignments, errors |
| Slow async channel | Lag risk measured and bounded | Queues, lag, send failures |
| Sync ACK timeout | Clear request error/alert policy | p99 latency, timeouts, 5xx |
| Network partition | Sessions never used as transaction source | Divergent revisions, business correctness |
| Large session payloads | Fits within heap/network budgets | Payload p99, after-GC heap, channel throughput |
| Mixed v1/v2 deployment | Zero deserialization crashes or intentional fallback | Compatibility outcomes, class errors |
| Logout and failover | Revocation enforced per security policy | Old-session reuse attempts rejected |
| Session expiry/invalidation | Cleanup causes zero duplicate side effects | Listener events, authoritative business state |
| Scale-out / join | Node admits traffic only after needed state transfer | State transfer duration and readiness |
| Scale-in / drain | Minimal lost requests/sessions | Error rate, session continuity |

**Define pass/fail thresholds before testing.** For example, if product tolerates losing minor UI clicks on crash while forbidding duplicate payments, separate those outcomes explicitly. Never mark PASS just because the LB returned 200 quickly with corrupted session contents.

### 23.1. Test Data Needs Realistic Distributions

A workload of tiny uniform sessions makes `DeltaManager` look artificially great. Use a realistic mix:

- Many small, mostly read-only sessions.
- Some large cart sessions.
- Logins, logouts, and ID rotations.
- Concurrent tabs/requests sharing cookies.
- Flash messages/attributes with TTLs.
- Long-polling/SSE/WebSockets if used by the app.

For WebSockets, initial HTTP sessions and open WebSocket connections follow different lifecycles; `HttpSession` failover **never migrates live open sockets to another node**. Clients need proper reconnect/re-auth and state recovery.

### 23.2. Collect Consistent Evidence

Before and after every scenario, log:

- Tomcat/JDK/Manager/Tribes versions and exact config flags.
- WAR checksums/versions per node.
- `N`, session counts, mutation rates, serialized size distributions.
- LB affinity/health policies, membership views, and network RTTs.
- JVM heap/GC, CPU, NIC bytes/s, and channel metrics.
- Request IDs/traces, revision outcomes, and lost-update counts.
- Rollback configs and post-test cleanup steps.

Never log raw `JSESSIONID`; use a bounded, test-only opaque correlation ID **distinct from session credentials**, never accepted as an authorization signal.

## 24. Case Studies: Replication Runs Yet the System Still Breaks

These scenarios are constructed for engineering reasoning—**not telemetry from a specific production incident**.

### 24.1. Case A — Adding Nodes Saturates Network and Heap

Inventory started with 3 Tomcat nodes using `DeltaManager` and small sessions. After a marketing campaign, traffic surged and ops scaled from 3 to 10 nodes, while session counts and mutation rates climbed too. Symptoms:

- Replication bytes/s outpaced HTTP RPS growth.
- After-GC heap and GC pauses climbed even on nodes receiving little HTTP traffic.
- New node startups/joins stalled on state transfers.
- `POST /cart/items` p99 spiked whenever receivers slowed down.
- Cluster logs showed membership churn as nodes restarted repeatedly.

**Analysis:** `DeltaManager` fans out to `N-1` peers and keeps copies across every node. Raising `N` multiplies replication load/networking without shrinking per-node session heap. If middleware also writes `lastSeen` into sessions on every request, `f` approaches total RPS and compounds the problem.

**Remediation:** eliminate unnecessary session writes, store cart IDs instead of full cart graphs, measure serialized bytes and p99 payloads, and evaluate `BackupManager` or an external session store via capacity testing. Never rely solely on upgrading NIC bandwidth while after-GC heap and serialization CPU remain bottlenecks.

**Verification:** business RPS/latency improve, replication bytes/update drop, node joins cause zero 5xx spikes, and failover continuity meets SLOs.

### 24.2. Case B — Async Replication Loses a Cart Update

Tomcat A handled `POST /cart/items`, called `setAttribute`, and returned HTTP 200. Seconds later A crashed; B took over as primary, yet the cart missed the newly added item. Logs revealed the async channel message had not yet been applied by the receiver.

**Explanation:** the client saw application success while B's replica remained stale. That is the replication lag window—never pretend silently rolling back carts is acceptable for every product.

**Countermeasure:** store authoritative carts in a transactional DB with idempotent updates; keep only `cartId` in sessions. If carts must live in sessions, evaluate sync/ACK and re-measure RPO while accepting that dual primary/backup loss or partitions still pose risks.

### 24.3. Case C — Session Persists Because Logout Didn't Take Effect Immediately

During a network partition, a user logged out on A; a follow-up request routed by the LB to B still honored the old authenticated session briefly. Tomcat A invalidated its local session, yet the message failed to reach B.

**Root cause:** relying solely on session replication over a partitioned channel cannot guarantee immediate revocation across all nodes under network faults.

**Security fix:** enforce authoritative session/revocation versions, bounded auth lifetimes, and policy-based permission checks; test replaying old session IDs post-logout. Never log live session IDs or deploy public endpoints to test hijacking.

### 24.4. Case D — Two Tabs Lose an Update on a Single Node

Two requests sharing a cookie both read cart version 7, each appended an item, and wrote back a `List`. Because read–modify–write lacked concurrency control, only the last write survived.

**Takeaway:** session replication never fixes single-node concurrency bugs. For accuracy, use database transactions, optimistic locking/versions, or atomic operations; treat sessions as caches/identifiers.

### 24.5. Case E — `InvalidClassException` Appears After Canary

Node A ran WAR v1 while node B ran WAR v2. v1 sessions held `com.example.CartPayload` with an incompatible `serialVersionUID`/type. When the LB failed users over to B, logs filled with `InvalidClassException`, forcing re-logins and dropping carts.

**Solution:** evolve session DTO schemas using backward/forward compatibility, test mixed versions bidirectionally, or isolate blue/green pools with draining and clear UX fallbacks. Never dump WAR classes into Tomcat `common/lib` to "fix `ClassNotFoundException`."

### 24.6. Case F — Backup Skew OOMKills One Node

Eight Tomcat nodes used `BackupManager` with well-balanced LB HTTP traffic. Yet after a rebalance, one node ended up holding most backup copies. That node's HTTP CPU stayed low while after-GC heap, replicated object counts, and GC pauses climbed until hitting its cgroup memory limit.

**Takeaway:** cluster-wide session counts divided by `N` mask per-node backup placement skew. Monitor **max per-node session footprint** and backup assignments; inspect placement behavior, memory/session caps, rolling restarts, and headroom. Raising `-Xmx` alone without native headroom can trigger earlier container OOMKills.

### 24.7. Case G — Network Partition Creates Two Primary Writers

Cluster membership split into two views while LB health checks kept routing traffic to both A and B. Two requests from the same user ran independently against session version v10, modifying the same attribute differently. Once connectivity healed, no database consensus existed to merge the diverged copies.

**Solution:** keep business-critical state out of `HttpSession` replication; enforce single-writer ownership where feasible, use authoritative stores with version checks, monitor LB route flapping, and alert on cluster partitions. Never fix partitions simply by slashing heartbeat timeouts—jittery networks will flap even worse.

### 24.8. Case H — Read-Only Traffic Generates Heavy Replication

Dashboards showed 95% read-only GETs, yet replication message rates matched total requests. Investigation uncovered a filter saving `lastSeenTimestamp` into sessions on every request, repeatedly serializing a hefty `userState` object.

**Fix:** strip needless session writes, send `lastSeen` analytics to telemetry or an authoritative activity store per requirements, and mutate only genuinely required session attributes. Compare replication bytes/s and p99 latency before and after.

## 25. Session Cluster Incident Runbooks

### 25.1. Users Logged Out After a Node Dies

1. Verify the LB shifted traffic to healthy nodes and find why the primary died.
2. Compare cluster membership views and backup availability at crash time.
3. Check session identity and business state safely using synthetic/telemetry markers—never log raw `JSESSIONID`.
4. Scan logs for serialize/deserialize errors, `NotSerializableException`, `InvalidClassException`, and channel send failures.
5. Confirm receiving nodes run matching WAR/Context/Manager configurations.
6. Cross-check RPO/continuity outcomes against async/sync mode and measured lag.
7. If state cannot be recovered, apply policy UX fallback / re-login without forging privileged sessions.

### 25.2. p99 Latency Spikes After Enabling Sync/ACK

1. Compare mutating endpoints against read-only endpoints.
2. Inspect receiver CPU/GC, network RTT/loss, and ACK timeout distributions.
3. Check queue depths, send failures, and cluster membership churn.
4. Check session payload p95/p99 and large/non-serializable attributes.
5. Eliminate needless writes and shrink payloads before tuning timeouts or bandwidth.
6. Re-benchmark both p99 latency and failover RPO, not throughput alone.

If sync mode breaches latency SLOs, trade off shrinking state, scaling infra, or changing architecture based on required session RPO. Never flip production back to async without assessing state-loss impact.

### 25.3. Abnormally High Heap on One Node

1. Compare per-node session counts, manager roles, and backup assignments.
2. Compare live heap after-GC, allocation/GC pauses, and replication queue bytes.
3. Check whether the node recently joined and received a large state transfer.
4. Capture a heap histogram/dump if authorized and disk headroom allows, protecting sensitive session data.
5. Check classloader leaks, lingering WAR versions, and repeated redeploys if Metaspace also climbs.
6. Relieve load via controlled draining, rebalancing, or rollback—never restart all nodes at once.

### 25.4. Replication Appears Completely Inactive

Inspect in order:

~~~text
Does Context declare <distributable/>?
  -> Is Cluster/Manager actually active?
  -> Do nodes see accurate membership?
  -> Are Receiver/Sender reachable through firewalls?
  -> Are session mutations actually detected?
  -> Are attributes serializable and unfiltered?
  -> Does ReplicationValve run on those requests?
  -> Are there channel send/receive or deserialize errors?
  -> Does the peer run a compatible app/class version?
  -> Did the failover test reuse the right cookie and route?
~~~

If the webapp runs `StandardManager` instead of a cluster Manager, fix Context clustering before tweaking network channels. If membership shows only one node, no peer can hold backups.

### 25.5. Users Report Intermittent Missing Cart Items

Trace which nodes handled each request, when deltas applied, whether parallel tabs/requests overlapped, whether code mutated in place, and whether stale session DTOs conflicted with DB versions. Business-level lost updates happen **with zero TCP replication errors**, so trace request IDs, cart revisions, and DB mutations rather than hunting only for exceptions.

### 25.6. Make Configuration Changes Step by Step

- Back up exact configs and record Tomcat/Tribes/JDK versions.
- Change one Manager, mode, filter, timeout, or payload model per hypothesis.
- Test in staging across steady state, node joins, abrupt crashes, network faults, and rollbacks.
- Canary on a subset or isolated cluster—never mix two incompatible replication models in one domain.
- Watch SLO latency, failover continuity, memory/network, and security revocation behavior.
- Maintain rollback plans for configs, WAR serialized schemas, LB routes, and session stores.

When data cannot yet prove root cause, state uncertainty explicitly; never declare strong consistency merely because exceptions stopped appearing.

## 26. Common Misconceptions About Session Clustering

**"Enabling `SimpleTcpCluster` gives complete HA."** No. You still need LB health/routing, backup membership, serialization compatibility, channel security, readiness, failover UX, RPO bounds, and business correctness.

**"Sticky sessions equal session replication."** No. Stickiness keeps clients on the primary; if that node dies without backups or persistence, state vanishes.

**"`DeltaManager` sends deltas, so network traffic stays tiny."** A delta can serialize a huge attribute whole; target count scales with node count, and state transfers move huge volumes.

**"`BackupManager` keeps one backup, so memory is negligible."** Primaries and backups still store copies; backup skew, transfer queues, and metadata add overhead.

**"Adding nodes always lowers per-node heap."** Under all-to-all, every node can hold the full session pool while total cluster heap grows by `N`.

**"Async replication returning HTTP 200 means replicas finished applying."** No. Queues and lag remain; crashing right after the response leaves stale replicas.

**"Sync ACK is a database transaction commit."** No. Channel ACKs do not provide durable ACID commits or prevent multi-writer lost updates.

**"Two nodes with the same session ID always hold identical state."** No. Lag, concurrent writes, filters, failed serializations, and partitions cause divergence.

**"Implementing `Serializable` guarantees safe failover."** No. Full object graphs, nested fields, class versions, `serialVersionUID`, and business semantics must all align.

**"Modifying a `List` fetched from session is always detected."** Not by default. Understand dirty tracking and `setAttribute`/`removeAttribute`, and test against your Manager.

**"Session objects form a transaction boundary."** No. Concurrent Servlet requests race on the same `HttpSession` even inside one JVM.

**"Putting an `AtomicInteger` in `CartSummary` makes cross-node increments safe."** No. Atomicity within one JVM does not synchronize across replicas.

**"`synchronized(session)` is a distributed lock."** No. Each node holds a distinct object reference with no cross-JVM locking.

**"Session invalidation revokes permissions instantly everywhere under all network faults."** No universal guarantee exists. Sensitive privileges require authoritative revocation.

**"Successful logout means security is fully verified."** No. Test replaying old state across failover/partitions and verify authorization checks.

**"Summing cluster `activeSessions` equals online users."** No. Replicas, multi-device users, and idle sessions distort that number.

**"Node HTTP readiness 200 proves session state transfer finished."** No. Replication readiness must be designed and checked separately.

**"One-backup always survives two dead nodes."** Not if primary and its assigned backup fail close together or before replication arrives.

**"Raising `maxActiveSessions` fixes lost sessions."** It can mask saturation and bloat heap; separate capacity limits from replication bugs.

**"State transfer on node join never hurts tail latency."** It can trigger serialization/network/GC bursts; test under realistic load.

**"Rolling deployments only need matching `serialVersionUID`."** No. Types, fields, and business meaning must stay compatible bidirectionally.

**"No need to test production-like payloads because most sessions are tiny."** Session size distributions have heavy tails where a few bloated sessions drive memory and network spikes.

**"One passing failover test proves RPO = 0."** No. Narrow failure windows require repeated controlled fault injections and revision comparisons.

**"Using Redis/external stores automatically gives strong consistency."** No. Framework read-modify-write loops and store replication semantics still govern consistency.

**"Session replication replaces databases for checkout."** No. Orders, payments, and inventory demand authoritative transactional storage and retries/idempotency.

**"Replication channels carry serialized bytes, so traffic is safe on the wire."** Serialization is encoding, not encryption; cluster ports and membership need trust boundaries and TLS where required.

**"Zero `NotSerializableException`s means sessions replicate properly."** Filters, async lag, class mismatches, or misrouted clients can still drop state silently.

**"Just tweak cluster timeouts to fix failover bugs."** Root causes often sit in LB stickiness, data modeling, serialization, backup placement, or network partitions.

## 27. Production Checklist: Network Cost, Memory, and Consistency

### 27.1. Goals and Architecture

- [ ] Identified which apps truly need `HttpSession` and which flows can stay stateless.
- [ ] Defined session RPO/RTO and business acceptance rules for lost/stale state.
- [ ] Separated session continuity from cart/checkout/auth correctness.
- [ ] Chose `DeltaManager`, `BackupManager`, persistence/external store, or stateless per workload.
- [ ] Documented exact topology: LB/Ingress → Tomcat nodes → database/session store.
- [ ] Defined behavior for single-node loss, dual-node loss, partitions, and restarts.
- [ ] Designed retry and idempotency strategies for non-idempotent business operations.

### 27.2. Tomcat Cluster and Configuration

- [ ] Cluster Manager genuinely active on Contexts marked `distributable`.
- [ ] All nodes share compatible Host/Context/Manager configs and class versions.
- [ ] Unique `jvmRoute` set and aligned with LB routing/affinity policies if used.
- [ ] Membership and Receiver/Sender use private addresses/ports; never publicly exposed.
- [ ] Nodes clearly identified in JMX/logs with alerts on membership churn.
- [ ] Send/ACK modes chosen deliberately via verified `channelSendOptions`/`mapSendOptions`.
- [ ] `ReplicationValve` filters do not skip session-mutating requests.
- [ ] `sessionAttributeNameFilter`/`ValueClassNameFilter` do not accidentally drop key attributes.
- [ ] TLS/cluster network isolation satisfies your threat model and Tomcat version.
- [ ] Unneeded `FarmWarDeployer`/management features disabled.

### 27.3. Session Data Model and Serialization

- [ ] Sessions store small DTOs/IDs, free of `Connection`, `DataSource`, threads, streams, or huge buffers.
- [ ] Replicated attributes form compatible `Serializable` object graphs.
- [ ] No untracked in-place mutations outside the Manager's detection contract.
- [ ] Migration/compatibility plan covers `serialVersionUID`, class names, enums, and schemas.
- [ ] Mixed WAR versions tested in both forward and rollback directions.
- [ ] Unnecessary credentials/private data kept out of serialized sessions.
- [ ] Quotas and p95/p99/outlier monitoring track session sizes.
- [ ] `HttpSession` never used as source of truth for transactional business state.
- [ ] Idempotency and concurrency controls protect checkout/payment/inventory updates.

### 27.4. Network and Memory Capacity

- [ ] Measured real `S`, live heap `H`, and serialized delta payload `D` with authorized data.
- [ ] Measured mutation rate `f` directly rather than inferring from HTTP RPS.
- [ ] Budgeted `N-1` fan-out for `DeltaManager` and one-backup traffic for `BackupManager`.
- [ ] Accounted for state-transfer bursts on node joins, not just steady-state bandwidth.
- [ ] Tracked per-node session memory/GC and headroom for transient buffers/queues.
- [ ] Capacity sized for the **worst loaded node**, not cluster averages.
- [ ] Alerts watch rising replication queues, ACK delays, send failures, and member churn.
- [ ] Tested tail session sizes, concurrent tabs, slow networks, and failovers.
- [ ] Cgroup memory limits, `-Xmx`, metaspace, and direct/native headroom cover worst cases.
- [ ] Autoscaling bounded so total replication cost never blows past budgets.

### 27.5. Consistency and Security

- [ ] Defined read-your-writes and monotonic-read expectations on failover.
- [ ] Measured stale-revision windows across async/sync modes.
- [ ] Tested concurrent writes on both single nodes and across nodes.
- [ ] Tested logout/revocation under replication lag and partitions.
- [ ] Sensitive privilege checks verify authoritative sources beyond eventual session copies.
- [ ] Session IDs/cookies protected via HTTPS, cookie flags, and rotation policies.
- [ ] Raw `JSESSIONID` and secret attributes never logged.
- [ ] Replication channels, membership, and config secrets access-controlled and audited.
- [ ] Session lifecycle listeners emit no duplicate non-idempotent business side effects.

### 27.6. Testing and Operations

- [ ] Graceful drain and abrupt crash tests executed in staging.
- [ ] Tested primary failure, backup failure, node joins, and authorized AZ/network partitions.
- [ ] Measured actual session continuity outcomes, not just HTTP 200.
- [ ] Tested `NotSerializableException`, `InvalidClassException`, and attribute filters.
- [ ] Tested mutations without `setAttribute` and concurrent session requests.
- [ ] Tested rolling deployments with version skew and rollbacks.
- [ ] Dashboards combine LB/HTTP, Tomcat sessions/JVM, channel metrics, network, and DB.
- [ ] SLIs track cart/auth continuity with runbooks per failure class.
- [ ] Deploy annotations, request IDs/traces, and access-controlled logs configured.
- [ ] Rollback plans cover Manager, channel, LB routes, and serialized state migrations.

## 28. Official References

- [Apache Tomcat 10.1 — Clustering/Session Replication How-To](https://tomcat.apache.org/tomcat-10.1-doc/cluster-howto.html): selecting `DeltaManager`/`BackupManager`, topology, channels, membership, replication, send options, failover, and JMX.
- [Apache Tomcat 10.1 — Cluster Configuration](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster.html): `SimpleTcpCluster`, `Channel`, `Valve`, `Deployer`, membership, and security/TLS.
- [Apache Tomcat 10.1 — Cluster Manager](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-manager.html): template Managers, `DeltaManager` vs. `BackupManager`, attribute filters, and state transfer.
- [Apache Tomcat 10.1 — Cluster Valve](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-valve.html): `ReplicationValve`, request-boundary replication, and filter configs.
- [Apache Tomcat 10.1 — Cluster Channel](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-channel.html): Apache Tribes channels, senders/receivers, membership, and interceptors.
- [Apache Tomcat 10.1 — Cluster Interceptor](https://tomcat.apache.org/tomcat-10.1-doc/config/cluster-interceptor.html): interceptor chains and transport pipelines.
- [Apache Tomcat 10.1 — The Manager Component](https://tomcat.apache.org/tomcat-10.1-doc/config/manager.html): `StandardManager`, `PersistentManager`, and session attribute serialization policies.
- [Apache Tomcat 10.1 — Load Balancer How-To](https://tomcat.apache.org/tomcat-10.1-doc/balancer-howto.html): load balancing, affinity, and backend routing in Tomcat docs.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): how Tomcat loads per-WAR classes and classloader isolation.
- [Apache Tomcat 10.1 — DeltaManager Javadoc](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/ha/session/DeltaManager.html): session delta replication implementation.
- [Apache Tomcat 10.1 — BackupManager Javadoc](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/ha/session/BackupManager.html): primary/backup replicated map.
- [Apache Tomcat 10.1 — PersistentManager Javadoc](https://tomcat.apache.org/tomcat-10.1-doc/api/org/apache/catalina/session/PersistentManager.html): session persistence with Stores.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): `HttpSession`, distributable apps, session lifecycle, and concurrency.
- [Jakarta Servlet 6.0 API — HttpSession](https://jakarta.ee/specifications/servlet/6.0/apidocs/jakarta.servlet/jakarta/servlet/http/HttpSession): session attribute contracts, invalidation, and timeouts.
- [Java SE — Serializable](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/io/Serializable.html): Java object serialization and class versioning.
- [Java SE — Object Serialization Specification](https://docs.oracle.com/en/java/javase/21/docs/specs/serialization/index.html): object graphs, `serialVersionUID`, and serialized form compatibility.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): protecting session identifiers, cookies, and session lifecycles.

These references serve for studying mechanisms and attributes; defaults and flags vary across Tomcat 9, 10.1, 11, and JDK releases. Formulas in this lesson are **sizing models** that must be replaced by measurements from real traffic, Managers, and cluster topologies. Never run network fault injection, handle live session credentials, or store user-data dumps in unauthorized environments.

**Conclusion:** Tomcat session replication preserves partial state when a node stops, trading off **network fan-out cost, replica memory, serialization/GC overhead, and a consistency window across concurrent requests and membership shifts**. `DeltaManager` suits smaller clusters via all-to-all copies; `BackupManager` trims replicas with a single-backup strategy; systems with high node counts or strict transactional needs often belong on an external session store or authoritative database rather than replicating business state inside `HttpSession`. Good design starts from session RPO/RTO and realistic payloads, keeps DTOs small and serializable, tests concurrent edits and abrupt crashes, secures replication channels, measures p99/memory/network, and never mistakes HTTP 200 or channel ACKs for transactional correctness.
