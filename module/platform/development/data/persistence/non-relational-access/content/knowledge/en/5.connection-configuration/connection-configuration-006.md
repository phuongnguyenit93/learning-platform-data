# Server Discovery, Node Selection, and Topology Changes

## 1. Why Is Configuring a Single Connection Address Insufficient?

When a new Java application runs on a developer laptop, a connection string such as `localhost:27017` or `localhost:6379` often creates the impression that the driver only needs one address and sends all operations there. In real systems, a data store can span multiple nodes, roles, availability zones, or data centers. A node can go down, be promoted to write, become a replica, or change which data subset it owns.

For the **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** module, Java applications access MongoDB (document), Redis (key-value), Cassandra (wide-column), and Neo4j (graph) through drivers that interpret topology differently. Neglecting server discovery (*discovery*) and node selection (*server/node selection*) can lead to hard-to-diagnose failures:

- Reads succeed yet return data staler than committed.
- Writes report "no suitable node" even while several servers are still running.
- Connections work at startup, then break after a primary role switch or partition rebalance.
- A proxy or driver receives internal node addresses unreachable from the application host.
- Retries inadvertently resend an already-committed operation, creating duplicate business effects.

**Discovery** answers "which nodes currently exist and what roles do they hold?". **Node selection** answers "for this specific request, which node is eligible to execute it?". **Topology monitoring** answers "when the cluster changes, how does the application update routing?".

This lesson moves from conceptual models to deployment, operational, and testing rules in Java. Connection examples are illustrative configurations; exact syntax, options, and behavior must be verified against the driver and product version in use.

## 2. Separating Four Steps: Bootstrap, Discovery, Selection, and Execution

Connecting to a distributed cluster is rarely a one-time action. The general flow can be represented as:

```mermaid
flowchart LR
    A[Java application] --> B[Seed / URI / service endpoint]
    B --> C[Handshake & authenticate]
    C --> D[Topology metadata]
    D --> E[Node selection]
    E --> F[Connect / reuse pool]
    F --> G[Execute operation]
    G --> H[Result / error]
    H --> I[Monitoring and refresh]
    I --> D
```

Each step has a distinct meaning:

1. **Bootstrap:** the application knows one or more initial entry points, such as seed hosts, DNS SRV records, routers, or Sentinel endpoints.
2. **Discovery:** the driver communicates with the system to learn other members, roles, readiness, partition/token/routing tables, and relevant connection policies.
3. **Selection:** from known state, the driver picks a node meeting the operation's requirements: read vs. write, primary vs. replica, local data center, partition owner, or writer server.
4. **Execution:** the driver acquires a pooled connection or creates one, sends the operation, receives the result, and observes errors; monitoring continues refreshing topology.

**A seed is not synonymous with the target executing every query.** Seeds may only assist initial contact with the cluster. Conversely, in architectures with a fixed proxy, the application may always talk to the proxy while the proxy performs node selection behind the scenes. Know **which layer owns routing** to configure and troubleshoot properly.

### 2.1. Easily Confused Terms

| Term | Meaning |
| --- | --- |
| Seed / contact point | Initial address used to enter the cluster; not necessarily all members |
| Cluster metadata | What the driver knows about nodes, roles, topology, or data placement |
| Primary / leader / writer | Node or role accepting a class of write operations; exact meaning depends on technology |
| Replica | Data copy; does not automatically share the same freshness or write eligibility |
| Coordinator | Node receiving a request and coordinating execution; in Cassandra, the coordinator does not necessarily own all the data |
| Router | Component or role directing requests to the appropriate server |
| Connection pool | Reusable set of connections; not a list of all active nodes |
| Failover | Process of transferring responsibility when a member can no longer serve |
| Reshard / rebalance | Moving data distribution or ownership of data ranges across nodes |

A topology can appear "healthy" at the TCP connection level yet fail to satisfy an operation's conditions. For example, replicas may be available for reads while no eligible writer exists to accept writes.

## 3. How the Four Store Types View Topology

| System | Common Entry Point | What the Driver/Infrastructure Learns | Notable Node Selection Rules |
| --- | --- | --- | --- |
| **MongoDB** | URI with multiple hosts, `mongodb+srv://`, deployment endpoint | Replica set members, primary/secondary state, server capabilities; sharded deployments typically use `mongos` | Writes go to primary or appropriate router; reads follow `readPreference` and server selection constraints |
| **Redis standalone / Sentinel** | Direct Redis address or Sentinel list with master name | Sentinel identifies the current master and replicas per client capabilities | Writes go to the currently identified master; after failover the address must be rediscovered |
| **Redis Cluster** | One or more cluster entry points | Map of `16,384` hash slots to nodes; slot migration info | Routes keys by slot; handles `MOVED` / `ASK` responses on changes |
| **Cassandra** | Contact points and local data center | Cluster nodes, token ownership, DC/rack topology, and related metadata | Load balancing prioritizes local DC; token-aware routing can pick a coordinator among eligible replicas |
| **Neo4j cluster** | `neo4j://` / `neo4j+s://` to a routing-capable address | Routing table containing routers, readers, writers, and TTL | Picks readers for read transactions and writers for write transactions via driver routing |

This is an architectural orientation table, not a claim that every deployment has all these roles. For instance, Redis standalone has no slot map; a MongoDB sharded cluster is not routed identically to a simple replica set; Neo4j `bolt://` targets a direct connection unlike `neo4j://` routing URIs.

## 4. Bootstrap and Network-Level Topology Discovery

Before discussing drivers, examine the infrastructure layers that must be right.

### 4.1. DNS and Seed Lists

Two common initialization patterns:

- **Static host list:** `node-a.example:9042`, `node-b.example:9042`. Gives the application multiple entry points at startup, yet the driver still must discover actual members.
- **Service name/DNS:** hostnames resolve to IP addresses; some drivers support SRV records to obtain seed lists and related options per product conventions.

A DNS change does not guarantee an open TCP connection immediately switches to the new address. Behavior depends on OS/JVM DNS caching, driver behavior, TTL, refresh intervals, and reconnection mechanics. When relying on DNS during failover, **test the actual cutover**, not just that the DNS record updated.

With `mongodb+srv://`, the MongoDB driver handles DNS SRV/TXT lookups per MongoDB URI conventions. **Do not** assume Cassandra, Redis, and Neo4j automatically understand the same SRV format or DNS reload behavior.

### 4.2. Advertised Addresses Must Be Reachable

A common failure pattern:

1. Java reaches the seed via a public IP or load balancer.
2. The seed returns metadata listing nodes with private addresses, such as `10.0.1.24`.
3. The driver routes subsequent requests to those private addresses.
4. The application runs outside the internal network and cannot open TCP connections to the chosen nodes.

The issue may lie in **advertised addresses**, NAT, container/Kubernetes networking, routing rules, or firewalls. Test from **where the JVM actually runs**, rather than just pinging the seed from an admin workstation.

In many distributed designs, placing a TCP load balancer in front of all nodes and expecting it to replace node discovery is inadequate. When a driver needs node-specific awareness to route by token/slot or role, a protocol-unaware load balancer can cause wrong node selection or mask topology changes.

### 4.3. TLS and Server Identity

TLS protects the transport channel and must **verify server hostnames/certificates**. When a driver follows metadata to another host, that host must also present a matching name/certificate and be reachable. Never disable hostname verification just to work around cluster routing errors.

Also distinguish:

- **Discovery succeeded:** node addresses/roles are visible.
- **TLS succeeded:** channel to the right endpoint is verified.
- **Authentication/authorization succeeded:** the application has permission to run a specific operation.
- **Operation succeeded:** the operation produced a valid outcome per contract.

Any one of these four succeeding does not imply the others.

## 5. MongoDB: Replica Set Discovery and Server Selection

### 5.1. Replica Sets and SDAM

The MongoDB driver uses a monitoring and server-selection mechanism commonly called **Server Discovery and Monitoring (SDAM)**. The driver accepts a seed list from the URI, contacts servers, and learns replica set members/roles via handshakes and status checks. This state changes over time: a primary can step down, a secondary can be elected primary, or a member can lose connectivity.

Illustrative URI example:

```text
mongodb://mongo-a.internal:27017,mongo-b.internal:27017,mongo-c.internal:27017/
  ?replicaSet=rs0&readPreference=primary&retryWrites=true
```

In actual use, the URI must be a single continuous string. If the deployment uses TLS, add the appropriate TLS options and trusted certificates. The example above only demonstrates seed lists, replica set name, and primary read preference intent.

Key behaviors to understand:

- **Writes:** normally routed to an eligible primary in the replica set; a live secondary does not become a write target merely because the primary is unresponsive.
- **Reads:** `readPreference` determines which server types are eligible; `primary` is appropriate when business logic requires reading from the primary, whereas secondary modes can return stale data.
- **Selection among eligible servers:** the driver also considers server health, observed latency, and selection constraints.
- **No suitable server:** the command waits up to the server-selection timeout and then fails; this is not necessarily a query execution timeout.
- **Sharded clusters:** applications typically talk to `mongos` or a provided endpoint; `mongos` routes data according to the sharding architecture.

### 5.2. Configuring Server Selection in Java

Example using the synchronous MongoDB Java driver:

```java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.bson.Document;

import java.util.concurrent.TimeUnit;

public final class MongoConnectionExample {
    public static void main(String[] args) {
        String uri =
            "mongodb://mongo-a:27017,mongo-b:27017/?"
            + "replicaSet=rs0&readPreference=primary&retryWrites=true";

        MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(uri))
            .applyToClusterSettings(cluster ->
                cluster.serverSelectionTimeout(5, TimeUnit.SECONDS))
            .build();

        // In real applications, create one shared client and close at shutdown.
        try (MongoClient client = MongoClients.create(settings)) {
            Document result = client.getDatabase("admin")
                .runCommand(new Document("ping", 1));
            System.out.println(result.toJson());
        }
    }
}
```

This snippet illustrates the **server selection time limit**. Do not equate it with socket timeout, connect timeout, overall API timeout, or user-facing deadlines. In practice, allocate a time budget across the full request and track each phase separately.

`retryWrites=true` applies only to eligible operations within deployment/driver support boundaries. It **does not guarantee** that a multi-operation business workflow or external service call will not produce duplicate effects. Side-effecting writes require idempotency keys and business-level reconciliation.

### 5.3. Primary Step-Down Scenario

Suppose `mongo-a` is primary. When it loses connectivity:

1. The driver may temporarily see no valid primary and fail to select a server for writes.
2. The replica set can hold an election; another node assumes the primary role.
3. The driver learns the new topology and routes subsequent operations according to the updated roles.
4. Some in-flight requests may fail, time out, or have unknown commit outcomes.

Do not hardcode a fixed failover duration for every system. It depends on cluster settings, failure detection time, elections, networking, and load conditions. Applications must handle brief disruptions and define explicit retry/reconciliation paths.

## 6. Redis: Distinguishing Standalone, Sentinel, and Cluster

Redis requires separating three models because routing mechanics differ substantially.

### 6.1. Redis Standalone

The application uses a single address pointing to one Redis server. The driver does not create cluster failover on its own. If an external proxy or managed service sits in front of Redis, **that proxy/service** may handle server selection, but you must understand its policy when endpoints switch and existing connections drop.

### 6.2. Redis Sentinel: Discovering the Active Master

Sentinel monitors Redis instances and coordinates failover in suitable deployments. Sentinel-capable clients are configured with **the Sentinel list and logical master name**, rather than treating an initial master address as permanent.

General flow:

```mermaid
flowchart LR
    J[Java Redis client] --> S1[Sentinel A]
    J --> S2[Sentinel B]
    S1 --> M[Current master]
    S2 --> M
    M --> R[Replica]
    F[Failover event] --> S1
    F --> S2
    S1 --> N[New master address]
    S2 --> N
    J --> N
```

After failover, the master address can change. The client must discover the current address and re-establish appropriate connections. Commands sent on the old connection may fail; **do not assume all of those commands never executed**.

Sentinel count, quorum, fault-domain independence, and client master-switch handling must be configured and tested against availability targets. Sentinel is not Redis Cluster: it does not provide a 16,384-hash-slot map distributing keys across multiple masters like Redis Cluster does.

### 6.3. Redis Cluster: Hash-Slot Routing

Redis Cluster partitions the keyspace into **16,384 hash slots**. A cluster-aware client computes a key's slot and locates the node responsible for it. When partitions move, servers can return redirection responses:

- **`MOVED`:** the slot now belongs to another node; the client must reroute and may refresh its slot map.
- **`ASK`:** temporary forwarding during slot migration; the client follows the `ASKING` protocol without necessarily treating it as permanent ownership.

Conceptual example:

```text
SET cart:123 ...
  -> client computes slot of "cart:123"
  -> routes to node A (current slot map)
  -> server returns MOVED <slot> node-B:6379
  -> client refreshes info and retries per policy
```

Never build a naive adapter using a standalone Redis driver against Redis Cluster expecting it to handle `MOVED` automatically. Choose a **cluster-aware client and mode** with proper topology refresh and redirect handling.

Multi-key commands have slot restrictions; Redis Cluster typically requires related keys in constrained multi-key operations to reside in the same hash slot. A common technique is **hash tags**, such as `cart:{customer-123}:items` and `cart:{customer-123}:meta`, to co-locate keys in one slot. However, packing too much data into one slot can create hotspots; evaluate against workload patterns.

### 6.4. Reading from Replicas and Freshness Requirements

Reading from replicas can offload the master, though it may incur replication lag. Distributing reads to replicas depends on client support, configuration, and deployment type; not every read automatically goes to a replica. Operations requiring read-your-writes or tied to payment/inventory decisions need explicit policies before permitting potentially stale reads.

## 7. Cassandra: Contact Points, Topology, and Token-Aware Routing

### 7.1. Contact Points Are Not Every Query Destination

A Java application typically creates one long-lived `CqlSession` with one or more **contact points** and a **local data center** name. Upon connecting, the driver learns the other nodes and cluster metadata. It can open connections to multiple nodes, select coordinators via its load-balancing policy, and prefer replicas owning the partition key when routing information is available.

Example using the Java CQL driver:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public final class CassandraConnectionExample {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder()
            .addContactPoint(new InetSocketAddress("cass-a.internal", 9042))
            .addContactPoint(new InetSocketAddress("cass-b.internal", 9042))
            .withLocalDatacenter("dc1")
            .build()) {
            System.out.println(session.getMetadata().getNodes().size());
        }
    }
}
```

In real environments, add authentication/TLS and suitable timeout, pool, and retry settings. The illustrated API belongs to the Java driver under `com.datastax.oss.driver.api`; verify against your actual driver version.

When using Cassandra, never treat `contact point A` as the permanent execution node. A query with a partition key providing routing metadata can prefer a node that is a replica for that partition. The node selected by the driver acts as **coordinator**; it may still contact other replicas to satisfy the consistency level.

### 7.2. Local DC, Token Awareness, and Consistency Levels

Distinguish:

- **Local DC:** informs the driver of the preferred node group for locality/latency/fault-isolation policy. Misconfiguring the local DC can cause connection rejections or unintended cross-region queries.
- **Token-aware routing:** optimizes paths using the partition key's token; it cannot fix queries missing a partition key and does not provide secondary indexing for arbitrary filters.
- **Consistency level:** e.g., `LOCAL_ONE`, `LOCAL_QUORUM` specifies replica acknowledgments within the local DC, governing availability and observed consistency.
- **Replication factor:** number of data copies configured for the keyspace per topology; not equal to the number of nodes to which the driver opens connections.

For instance, raising the replication factor or using `LOCAL_QUORUM` does not make a full-table scan query a valid data-model pattern. Conversely, a fast `LOCAL_ONE` read does not satisfy a business requirement of "must immediately see newly written data" unless read/write consistency levels are designed accordingly.

### 7.3. Adding/Removing Nodes and Rebalancing

When nodes join or leave a cluster, token ownership and data streams shift. The driver refreshes metadata and chooses coordinators per the new topology; streaming data can raise latency, consume network/disk, and impact live requests.

Monitor both **cluster health** and **application service quality**. Simply adding a node does not mean performance improves immediately or partitions are already balanced.

## 8. Neo4j: Routing Addresses and Reader/Writer Roles

Neo4j supports direct or driver-routed connections, depending on the URI and deployment type.

- `bolt://`: direct connection to the specified address per configuration; does not use the same driver-side routing mechanism as `neo4j://`.
- `neo4j://`: enables routing, suitable when the driver needs to discover cluster readers/writers.
- `neo4j+s://`: routing variant with TLS and certificate verification per URI conventions; in environments with proper certificates, prefer standard verified TLS configurations.

The client starts at a routing-capable endpoint and fetches a **routing table** listing router, reader, and writer addresses. The driver refreshes this info when the table expires or upon topology-change signals. In a cluster, writers/readers can shift; never hardcode one IP as the writer across deployments.

### 8.1. Distinguishing Read and Write Transactions

Example with the Neo4j Java Driver using `executeRead`/`executeWrite`:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jRoutingExample {
    public static void main(String[] args) {
        String uri = "neo4j+s://graph.example.com:7687";

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic("app-user", "from-secret-store"))) {
            driver.verifyConnectivity();

            try (Session session = driver.session(
                    SessionConfig.forDatabase("neo4j"))) {
                long total = session.executeRead(tx ->
                    tx.run("MATCH (n:Warehouse) RETURN count(n) AS total")
                        .single().get("total").asLong());

                System.out.println(total);
            }
        }
    }
}
```

This is a **read** example via managed transactions. Endpoint, username, and password are placeholders; in practice, load secrets from a secret manager or controlled environment rather than source code. `Driver` is typically shared for the application lifecycle; `Session` is short-lived per operation and never shared arbitrarily across threads.

For writes, use managed write transactions per the corresponding API and evaluate retry behavior. Transaction functions can be re-executed by the driver on retryable errors; **never place external side effects** like sending emails or charging payments via external APIs inside the callback without retry-safe guards.

### 8.2. Routing Roles and Data Freshness

Graph traversal correctness depends on the graph state observed. If business logic must immediately read relationships just written, use appropriate consistency/session mechanisms supported by the driver and deployment; a read transaction routed to another reader may require synchronization or bookmarks.

The Neo4j driver supports transaction contexts and bookmarks per its API, yet sharing bookmarks across sessions must be designed intentionally. Never assume "cluster reads" automatically see all latest writes simply because the URI enables routing.

## 9. Topology Changes While the Application Is Running

From the application's perspective, topology is dynamic. Three scenarios must be designed explicitly:

| Scenario | Signals | Expected Response |
| --- | --- | --- |
| A serving node disconnects | Connection reset, timeout, node marked down | Mark failure, rediscover, pick an eligible node; apply bounded retries |
| Writer role changes | Old server stops accepting writes; briefly no primary/writer found | Refresh topology; resume writes only once a valid writer is found |
| Data placement shifts | Redis Cluster `MOVED` / `ASK`, Cassandra token ownership changes | Refresh routing map; route to the new target per protocol |

Do not implement business-layer logic like "if node A dies, hard-switch to node B." A scheme that looks fine at launch can break on a second failover or when scaling out.

### 9.1. Distinguishing Connection State from Operation Outcome

A command sent to a server that times out on the client may be in any of these states:

1. Not yet processed by the server.
2. Processed, but the response never returned to the client.
3. Partially processed per the corresponding transaction or pipeline boundary.
4. Processed and committed per the operation's acknowledgment level.

Therefore, **a timeout is insufficient to conclude "write failed."** For side-effecting operations, use idempotency keys, conditional updates, or status lookups to determine the outcome before retrying.

A sound retry policy requires three bounds: **attempt count**, **remaining time budget**, and **eligible error types**. Combine with jittered backoff to avoid slamming a recovering cluster. Poorly designed retries can turn a brief glitch into a prolonged outage.

## 10. Node Selection Must Match Business Constraints

Suppose a Java API has two order operations:

- `getOrderStatus(orderId)` used on the checkout page, which must reflect confirmed state.
- `listPopularProducts()` used for recommendations, which tolerates stale data within a published window.

These two operations have different **freshness budgets**. Even when both use MongoDB or Neo4j, do not apply a single undifferentiated global reader/replica setting if doing so violates one operation's requirements.

Similarly, in Cassandra, writing events in the local DC can pick a consistency level matching its commitment; in Redis, reading cache copies may tolerate expiry loss while reserving inventory cannot rely on cached data as the final authority.

Write a decision template for each read/write path:

```text
Operation: getOrderStatus(orderId)
Freshness: sees confirmed results per contract
Availability: if no qualifying read node is available, fail cleanly
Node selection: only nodes satisfying the read policy
Deadline: overall API budget and underlying timeouts
Retry: only on classified errors, never exceeding deadline
Evidence: tested during failover and immediately after writes
```

**Consistency is a behavioral requirement**, not a property inferred from a node having an open TCP connection.

## 11. Connection Pools, Timeouts, and Resource Limits

In multi-node systems, connection pools may be managed per server depending on the driver. When topology shifts, drivers can open connections to new nodes and retire obsolete ones. This carries cost: TCP/TLS handshakes, authentication, node selection, pool creation, and potential connection spikes.

### 11.1. Timeout Types Are Not Synonymous

| Type | What Is Bounded | Example Failure |
| --- | --- | --- |
| DNS/resolve | Time to resolve hostnames to addresses | Cannot resolve seed hostname |
| Connect timeout | Time to open a network socket | Node known yet port unresponsive |
| TLS/auth timeout | Time to complete transport security and auth, when configured/monitored | Invalid certificate or slow auth service |
| Server-selection timeout | Time to locate a node matching role/policy | No eligible primary/writer available |
| Pool acquisition timeout | Time waiting for an available connection | Pool full or excessive concurrency |
| Request/read timeout | Time to execute/read results per driver mechanics | Slow query or degraded network |
| End-to-end deadline | Total time the API is allowed to spend | Sum of retries exceeds caller budget |

Option names and support levels vary by driver. Never assume raising a `socketTimeout` value solves every "timeout" in the application.

### 11.2. Reusing Long-Lived Clients

In Java, most drivers recommend **long-lived** clients/drivers/sessions, usually singleton-scoped to the application or service. Creating a new client per HTTP request can cause:

- Repeated connection setup, TLS handshakes, and authentication.
- Extra background threads/monitoring tasks and server load.
- Repeated topology discovery from scratch.
- Cold pools unable to warm up, raising tail latency under load.

Keep shared clients open and close them at application shutdown. Where some session/query objects are not thread-safe, share only the **driver/client** as recommended by the library, not all derived objects.

### 11.3. Bounding Concurrency and Avoiding Retry Storms

Suppose an API handles 500 concurrent requests and each automatically retries three times. During a cluster role transition, attempts can surge precisely when the system is resource-constrained.

Control concurrency, pool sizes, timeouts, retry budgets, and wait queues. Circuit breakers/bulkheads at the application layer can help when appropriate, while still specifying which operations are safe to retry. Never fix "unresponsive node" errors by endlessly raising pool sizes or deadlines.

## 12. Distinguishing Driver Discovery from External Service Discovery

Java systems may use Kubernetes Services, DNS, service meshes, or load balancers. Each mechanism solves different problems:

- **Kubernetes/DNS** can provide entry points or pod/endpoint lists.
- **Service meshes/proxies** can handle routing, network security, or connection-level load balancing.
- **Database drivers** often require database-specific metadata to choose the right primary, hash slot, replica/token, or reader/writer.

Identify which endpoint type the database vendor requires: seed list, router, dedicated endpoint, member list, or protocol-aware proxy. A stable hostname is convenient, yet **is not proof it replaces database-aware routing**.

When running on Kubernetes, verify `advertised address`, headless services (when needed), certificate SANs, cross-namespace DNS resolution, and connectivity from application pods to every node the driver might choose.

## 13. Making Discovery and Routing Observable

If you only measure `database.query.duration`, slow API responses make it hard to distinguish query time from server selection or role transitions. Telemetry should expose:

| Observation | Diagnostic Question |
| --- | --- |
| Known driver node count, state, and roles | Does the driver see the updated topology? |
| Server/node selection latency and failures | Is slowness from failing to pick a node or from query execution? |
| Connection attempts, pool in-use/pending | Is connection creation spiking or the pool saturating? |
| Redirect/routing refreshes (where applicable) | Is Redis Cluster migrating slots or is a routing table stale? |
| Per-phase timeouts | Did it fail in resolve, connect, selection, pool, or execution? |
| Retry counts and reasons | Is the app masking failures with excessive retries? |
| Read/write latency by use case | Which critical path degraded when topology shifted? |
| Stale/wrong data per contract | Are reads hitting nodes not meeting freshness requirements? |

Drivers differ in listener, event, metric, and tracing support. When feeding monitoring systems, avoid putting `userId`, `orderId`, or dynamic hostnames with unbounded cardinality into metric labels. Logs must also never expose URIs with passwords, tokens, or authentication details.

A useful dashboard aligns **topology change timestamps** with **API error rates**, **node selection latency**, **retry levels**, and **query latency** to separate cause from effect.

## 14. Practical Plan: Changing the Cluster Under Live Load

Testing only when every node is healthy cannot prove a client handles topology changes. Include controlled fault scenarios.

### 14.1. Environment and Data

- Use driver versions and settings close to expected production operations.
- Populate representative data volume with hot keys/uneven partitions.
- Run a mixed workload: key reads, strict-freshness reads, writes with idempotency keys, and one store-specific query pattern.
- Record both API outcomes and driver telemetry.
- Separate timelines into **pre-fault**, **during transition**, and **post-recovery**.

### 14.2. Test Matrix

| Test | Change Triggered | What to Record |
| --- | --- | --- |
| MongoDB M1 | Controlled primary step-down in test environment | Primary selection gap, write errors, retries, read freshness |
| Redis R1 | Sentinel failover from old master to new master | Client discovers new master, old connections dropped, no duplicate business effects |
| Redis R2 | Reshard subset of hash slots in Redis Cluster | `MOVED` / `ASK`, slot map refresh, latency impact, redirect counts |
| Cassandra C1 | Stop one contact point after client initialized | Driver still knows cluster via remaining nodes; eligible queries continue |
| Cassandra C2 | Add node and stream data in test environment | Metadata/token changes, selected coordinators, latency during streaming |
| Neo4j N1 | Writer role change in test cluster | Routing refresh, managed transaction retries per policy, no repeated external side effects |
| Common T1 | Block access to advertised node address | Exact failure and how wrong advertised address is surfaced |
| Common T2 | Cap connection pool and increase load | Distinguish pool wait time from selection and query latency |

Use only test environments or properly approved/organized chaos exercises; never deliberately kill production nodes for practice.

### 14.3. Pass/Fail Criteria

Publish thresholds upfront, for example **purely illustrative**:

- For reads permitted during degradation, `p95` under 150 ms at target load **outside the failover window**.
- During failover, API responds or rejects cleanly within a 3-second deadline; never hangs indefinitely.
- Writes carrying the same `requestId` never create two business side effects after retries.
- After role transition, the driver resumes picking eligible nodes and success rate returns to target levels.
- Reads requiring freshness do not return stale data violating the contract; if unachievable, they return an appropriate error.
- No connection leaks or unbounded retries persist after cluster stabilization.

The durations and percentiles above are learning assumptions; real systems must derive criteria from business SLAs, load, and RTO/RPO. If the requirement is "zero write disruption" while the cluster requires primary elections, revisit the commitment or architecture rather than hiding errors behind huge timeouts.

## 15. Design Flaws and Remediation

| Symptom | Root Causes to Check First | Grounded Remediation |
| --- | --- | --- |
| Seed connects yet queries time out | Node metadata contains unreachable hostnames/IPs | Check advertised addresses, network path from JVM, TLS hostnames |
| Only writes fail after failover while reads continue | No primary/writer yet or driver hasn't refreshed topology | Inspect election state, selection logs, deadlines, and retries |
| Cassandra reads slow after region shift | Wrong local DC, distant coordinator routing, or data streaming | Verify local DC, token metadata, replicas, consistency levels |
| High Redis Cluster redirects | Stale slot map or migrating slots | Verify cluster-aware client, topology refresh, resharding |
| Redis Sentinel client keeps writing to old master | Client not tracking Sentinel or holding stale connections | Use proper Sentinel config, test failover and reconnect |
| Neo4j writes fail despite healthy readers | No writer available or unsuitable direct URI used | Check routing URI, routing table, and server roles |
| Retries duplicate events | Write committed prior to timeout; non-idempotent operation | Use request IDs, unique constraints, and reconciliation |
| Raising timeouts worsens latency | Queues/pools/selection back up during faults | Break out metrics by phase, enforce overall deadlines, and shed load |

Never treat "restart the application" as a universal fix. Restarting can destroy diagnostic evidence, cause reconnect storms, and mask misconfigurations. If a driver fails to recover topology automatically as expected, inspect client mode, version, endpoint configuration, and observability signals.

## 16. Design Exercise

A Java shipping-management service runs across three availability zones. Operations uses:

- A MongoDB replica set for shipment records.
- Redis Cluster for status caching and TTL keys.
- Cassandra for parcel scan events, deployed across two data centers.
- A Neo4j cluster for warehouse networks and transit routes.

The application exposes two endpoints:

- `POST /shipments/{id}/events` writes an event with `eventId` and updates status per business rules.
- `GET /shipments/{id}` displays status; once a customer receives update confirmation, the page must meet committed freshness.

**Tasks:**

1. For each store, describe initialization entry points, metadata to discover, and node selection rules for reads/writes.
2. Describe one role-change or data-rebalance scenario, highlighting what the driver handles automatically and what the application must handle.
3. Design deadlines, retry budgets, and `eventId`-based reconciliation when the client times out after writing.
4. Define a matrix of at least five tests inducing topology changes, with measured metrics and PASS/FAIL criteria.
5. Identify which data is authoritative and where caches or projections are permitted to lag.

**Solution check hints:** "Configure three IPs for redundancy" alone is insufficient. Address seed vs. selected nodes, role/partition rules, reachability of advertised addresses, topology transitions, post-retry correctness, and data freshness.

## 17. Checklist for Putting Clients Into Operations

Before deploying a Java NoSQL client, confirm:

1. URIs/contact points match the actual **deployment mode** (standalone, replica set, Sentinel, Cluster, or routing).
2. All node addresses the driver will discover are reachable from where the JVM runs; DNS, firewalls, NAT, and TLS align.
3. Node selection policies match **read/write semantics**: primary/secondary, master/replica, slot owner, local DC/replicas, reader/writer.
4. Client connections are shared with the right lifecycle; pools, timeouts, and concurrency caps are sized for expected load.
5. Retry limits and overall deadlines are enforced, **unknown write outcomes** are classified, and idempotency or reconciliation exists.
6. Metrics cover discovery, selection, pooling, redirects, failover, query latency, and per-use-case error rates.
7. At least one role-transition scenario and one network-fault scenario have been tested in a representative environment.
8. Data freshness, write correctness, backup/restore, and recovery requirements align with business needs.

**Core point:** a configured address only opens the door to a system with a dynamic topology. A reliable Java application must know what its drivers discover, what rules pick nodes, and how to behave when those rules temporarily find no eligible node. Verify these decisions with topology-change exercises, not just a startup `ping`.
