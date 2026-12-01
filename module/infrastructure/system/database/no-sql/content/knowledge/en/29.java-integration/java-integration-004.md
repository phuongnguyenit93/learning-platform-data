# Endpoints, Topology Discovery, and Request Routing

When a Java application connects to a **NoSQL Database**, developers usually start with a URI string, a host list, or a region. Yet that is only the **connection bootstrap point**. In a distributed cluster, the node accepting the request, the node holding a replica of the data, and the node actually executing the query may be completely different components.

For example, an ordering application configures:

~~~text
mongodb://db-a.internal:27017,db-b.internal:27017,db-c.internal:27017
~~~

That does not mean Java sends one-third of its writes to each host. The MongoDB driver must discover the replica set, identify the primary and secondaries, and select a server according to the operation's requirements. When connecting to a sharded cluster, the application normally talks to **mongos**, and mongos routes requests to the shards.

Similarly, the Cassandra driver uses contact points to discover the ring and can perform token-aware routing by partition key; a Redis Cluster client must understand hash slots and `MOVED`/`ASK` redirects; the DynamoDB SDK calls a regional endpoint while the service handles physical partitions internally without letting the application pick them.

This lesson belongs to the **Java Integration** chapter of **NoSQL Database**. Its goal is to clarify the differences among **endpoint**, **topology discovery**, **server selection**, and **request routing** so you can configure drivers properly, handle failover, protect consistency, and diagnose "connected to the seed host, yet queries still time out."

> **Key rule:** A working connection address does not prove the whole cluster is reachable; a healthy node does not automatically accept writes; and a query hitting the right server is not automatically targeting the right data shard.

## 1. Four Questions to Separate

When looking at Java code:

~~~java
var client = createClient(connectionString);
var result = client.read(key);
~~~

Ask:

1. **Bootstrap endpoint:** Where does Java first meet the system?
2. **Topology discovery:** Which nodes, roles, or partitions does the driver learn?
3. **Server selection:** For a given operation, which policy guides where the driver sends the request?
4. **Data routing:** Which component determines the shard/partition that owns the key being read or written?

The answers depend on the engine. Not every driver sees internal storage topology; some only see a managed regional API endpoint.

## 2. What Is an Endpoint?

An **endpoint** is the network address of a service that can accept connections or requests. Common forms:

~~~text
db-a.internal:27017
cassandra-a.internal:9042
redis-a.internal:6379
https://dynamodb.us-east-1.amazonaws.com
mongodb+srv://cluster.example.com
~~~

An endpoint can be:

- A specific database process.
- A router/proxy sitting in front of nodes.
- A DNS name resolving to multiple addresses.
- A contact point used for topology discovery.
- A managed regional service endpoint.
- A Kubernetes Service or load balancer.
- A cluster-level endpoint that hides physical nodes.

**An endpoint is not synonymous with the data owner.** A request to a proxy may be forwarded across multiple hops.

## 3. Endpoints, Seeds, Routers, and Replicas

| Concept | Function | Must it hold data? |
|---|---|---|
| Bootstrap/seed host | Initial address queried to learn about the cluster | Not necessarily |
| Contact point | First node the driver can contact | Often a real node in some engines |
| Router/proxy | Accepts requests and picks a backend | Possibly not |
| Primary/leader | Coordinates writes for a data group | Usually holds data state/log |
| Secondary/follower | Holds a replica or serves eligible reads | Usually yes |
| Shard | A subset of data by shard key | Yes |
| Coordinator | Node coordinating a request across replicas | May hold data, not the sole owner |
| Managed API endpoint | Provider-managed entry point | Hides physical placement |

A single URI can lead to many nodes via discovery; conversely, multiple seed hosts can all introduce **the same replica set**.

## 4. Three Routing Layers of a Request

General diagram:

~~~mermaid
flowchart LR
    A["Java API"] --> B["Driver / Connection pool"]
    B --> C["Selected Server / Router"]
    C --> D["Target Shard / Partition"]
    D --> E["Replica or leader handles request"]
    E --> D
    D --> C
    C --> B
    B --> A
~~~

Depending on the engine, some layers collapse:

- MongoDB replica set: the driver picks a replica set primary or secondary.
- MongoDB sharded cluster: the driver typically sends to mongos; mongos routes to shards.
- Cassandra: the driver selects an appropriate coordinator; the coordinator talks to replicas.
- Redis Cluster: the client targets the node owning the hash slot and handles redirects.
- DynamoDB: the SDK sends HTTPS to a regional endpoint; the service routes internally.

Do not invent custom client-side consistent hashing on top of a NoSQL engine that already owns its routing layer.

## 5. Why Should an Application Not Hard-Pin One Node?

If Java only knows:

~~~text
db-a.internal
~~~

and assumes A is permanently primary, after a failover A may:

- Become a secondary.
- Stop serving.
- Change IP/pod.
- No longer be a valid member.
- No longer be the partition leader.
- Lack data fresh enough for the requested read consistency.

A discovery-capable driver can select the new backend per protocol. However, that requires **network reachability to the endpoints advertised by the cluster**, not only the initial seed.

## 6. Bootstrap Differs from Steady State

A connection session typically has two phases:

~~~text
BOOTSTRAP
  read connection settings
  resolve DNS / SRV
  connect to a reachable seed/router
  authenticate / negotiate protocol
  learn topology if supported

STEADY STATE
  watch topology/health/role changes
  select node(s) for each operation
  manage connection pools
  retry or reroute when allowed
  refresh metadata after failover/rebalance
~~~

Losing one seed host after bootstrap may not cause an outage if the driver already knows other nodes. Conversely, **reaching the seed** while failing to reach the discovered node addresses can prevent the application from executing requests.

## 7. What Does Topology Discovery Collect?

Depending on engine and protocol, a driver may learn:

- Member IDs/addresses.
- Primary, secondary, leader, or coordinator candidates.
- Datacenter, rack, zone.
- Replica-set name or cluster ID.
- Shard/node health.
- Token ring/partition ownership.
- Hash-slot mapping.
- Server capabilities and protocol versions.
- Tags/labels used for read preference.
- Latency/round-trip estimates.
- Metadata generation/epoch or topology version.

This represents the **topology observed by the driver at a point in time**, not an immutable truth. A node may change roles after selection yet before the command arrives.

## 8. Discovery Does Not Replace Authorization

A Java driver may learn node addresses, yet **that does not grant the client access to every database or key**.

Separate:

- Authentication: who is connecting?
- Authorization: which collections, keyspaces, tables, or tenants may be read/written?
- Encryption/TLS: is traffic encrypted and the server verified?
- Topology discovery: which nodes are serving?
- Request routing: where should an operation be sent?
- Domain authorization: is the actor allowed to act on this entity?

A tenant ID inside a shard key does not prevent reading another tenant. Driver routing and business authorization are separate layers.

## 9. A DNS Name Does Not Always Mean a Single Server

A hostname may have multiple A/AAAA records; DNS SRV records may advertise service targets. DNS cache TTLs and the JVM/network environment affect when the application sees changes.

Example:

~~~text
db.example.internal
  A -> 10.0.0.10
  A -> 10.0.0.11
  A -> 10.0.0.12
~~~

Having multiple A records does not turn a cluster-unaware client into a topology-aware one. Many engines require **protocol discovery** and routing rules beyond DNS.

## 10. MongoDB: Replica Set Topology

In a MongoDB replica set, members typically consist of one primary and secondaries:

~~~mermaid
flowchart TD
    Java["Java MongoDB driver"] --> A["Primary A"]
    Java -. "Read preference" .-> B["Secondary B"]
    Java -. "Read preference" .-> C["Secondary C"]
    A -->|"Oplog replication"| B
    A -->|"Oplog replication"| C
~~~

The driver observes topology and selects a server per operation:

- Normal writes go to the primary.
- Reads follow read preference and its constraints.
- Failover can change the primary.
- Members advertise the addresses the driver uses to reach them.
- Sessions and causal guarantees sit at a different layer from host selection.

Never manually round-robin writes across the three members of a replica set.

## 11. MongoDB Connection String with Multiple Seed Hosts

Example URI for an internal replica set:

~~~text
mongodb://db-a.internal:27017,db-b.internal:27017,db-c.internal:27017/orders?replicaSet=orders-rs&readPreference=primary
~~~

Meaning:

- Host list: a **seed list**, not three round-robin write targets.
- `replicaSet=orders-rs`: requires matching the expected replica set name.
- `readPreference=primary`: defaults reads to the primary per matching semantics.
- `/orders`: default database in the URI, not a selector determining which node holds data.

URIs must properly percent-encode passwords containing special characters. In production, pass the URI through a secret manager or environment variable; never commit it to source code.

## 12. Java: Use One `MongoClient` Per Application

With the MongoDB Java sync driver, an example:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import org.bson.Document;

public final class OrderRepository implements AutoCloseable {
    private final MongoClient client;
    private final MongoCollection<Document> orders;

    public OrderRepository(String uri) {
        this.client = MongoClients.create(uri);
        MongoDatabase db = client.getDatabase("orders");
        this.orders = db.getCollection("orders");
    }

    public Document findById(String orderId) {
        return orders.find(new Document("_id", orderId)).first();
    }

    @Override
    public void close() {
        client.close();
    }
}
~~~

This uses basic APIs of the MongoDB sync driver. Dependencies/versions, TLS, timeouts, credentials, and exception handling must be configured per your project.

Key point: **`MongoClient` manages pools and topology monitoring**, so share it across the application lifecycle; never create and close a client per HTTP request.

## 13. Java: Connection Pooling Differs from Topology Discovery

One client can manage multiple **connection pools**, one per known/selected server.

The pool determines:

- Whether an open socket/TLS connection is available.
- Whether callers wait for connection checkout.
- How many connections are kept open.
- How idle/max lifetimes and dead connections are handled.
- Whether high concurrency causes contention.

Topology discovery determines **server candidates**. A selected server can still stall requests if its pool is exhausted; conversely, an idle pool cannot save an operation if no server satisfies the read preference.

## 14. MongoDB SRV URIs

A URI of the form:

~~~text
mongodb+srv://cluster.example.com/orders
~~~

uses DNS SRV/TXT records per MongoDB driver rules to discover seed targets and certain options. It simplifies endpoint management, especially for managed clusters.

However:

- DNS SRV records must be valid.
- Resolvers and networks must permit those queries.
- Advertised targets must be reachable.
- TLS certificates and hostnames must match.
- SRV does not grant permissions or enforce read consistency.
- DNS seedlists do not replace protocol monitoring after bootstrap.

Do not assume changing a DNS record instantly migrates already-open connections.

## 15. Why `directConnection` Easily Causes Confusion

In some development setups, only **one port** of MongoDB is exposed via an SSH tunnel or Docker port mapping, leading developers to set `directConnection=true`.

This setting can be appropriate for **connecting directly to a single node** during testing; however, it does not replace multi-member/primary discovery in deployments where the application needs automatic failover.

Never "fix" an unreachable discovered host error in production by forcing `directConnection` to one node and declaring HA working. Fix the DNS, advertised hostnames, network routes, or supported access architecture instead.

## 16. MongoDB: Advertised Member Addresses

A node might be reachable via:

~~~text
localhost:37017 (port-forward)
~~~

while the replica set configuration advertises:

~~~text
mongo-0.db.svc.cluster.local:27017
mongo-1.db.svc.cluster.local:27017
mongo-2.db.svc.cluster.local:27017
~~~

Java running **outside Kubernetes** may not be able to resolve or route to those internal names. That is why reaching the seed endpoint alone is insufficient.

Architectural solutions include:

- Running Java inside a network that resolves and reaches the advertised addresses.
- Configuring topology hostnames per a supported network architecture.
- Using a gateway, proxy, or managed endpoint with compatible semantics.
- Using a topology tailored for the development environment.
- Not forcing the driver to guess IPs from the seed connection when the protocol does not support it.

## 17. MongoDB Server Selection

A read/write operation selects a server based on:

- Server type: primary, secondary, or mongos.
- Read preference and tags if configured.
- Server health and topology state.
- Latency window and server selection logic.
- Session/transaction constraints.
- Timeouts.
- Cluster mode: replica set, sharded, or standalone.

**Server selection timeouts** can occur even when the app resolves DNS and opens a socket to one host—for example, when no eligible primary exists, or when read preference requires a secondary and none matches.

## 18. Read Preference Is Not Read Concern

| Setting | Question answered |
|---|---|
| Read preference | Which node type do we read from? |
| Read concern | What data/consistency level do we read? |
| Write concern | When is a write acknowledged? |
| Retry reads/writes | Can eligible failures be retried? |
| Session/causal context | Do related operations depend on observed order? |
| Transaction options | Do these reads/writes belong to one transaction? |

Picking `secondary` does not guarantee read-your-writes. Picking `primary` does not automatically solve every linearizability or snapshot-isolation question; inspect read concern semantics and election timing.

## 19. Write Concern and Routing

A write routed by the driver to the primary does not mean it is durable across a majority of replicas.

Conceptual illustration:

~~~text
Java -> Primary -> local acknowledgment
                -> secondary replication continues
~~~

Compare this with a write concern requiring `majority` per MongoDB semantics. Understand acknowledgment/durability policies, driver retries, and failover behavior. Never treat the host count in the URI as proof of `w=majority`.

## 20. Sessions and Read-Your-Writes

A customer updates their profile and immediately reads it back. If the read hits a lagging secondary, they may see stale state.

Mitigations depending on the engine:

- Read from the primary when required and semantically appropriate.
- Use causal sessions with supported read/write concerns.
- Wait for projection catch-up by source version.
- Return the updated state from the write response instead of immediately reading through a stale cache.
- If stale reads are acceptable, document the freshness bound clearly.

**A topology-aware driver does not automatically make every read strongly consistent.**

## 21. MongoDB Sharded Clusters: `mongos` Is the Entry Point

In a MongoDB sharded cluster:

~~~mermaid
flowchart LR
    Java["Java MongoDB driver"] --> M1["mongos router A"]
    Java --> M2["mongos router B"]
    M1 --> S1["Shard 1"]
    M1 --> S2["Shard 2"]
    M1 --> S3["Shard 3"]
    M2 --> S1
    M2 --> S2
    M2 --> S3
~~~

Applications send requests to **mongos** rather than contacting every shard's primary directly. Mongos uses routing metadata and chunk placement to forward to the relevant shards, while each shard maintains its own replication topology.

With multiple mongos instances, the driver picks a router per protocol, while **mongos decides shard targeting**.

## 22. Shard Keys and Targeted Queries

Suppose collection `orders` uses shard key `{ tenantId: 1, orderId: 1 }` in an illustrative setup.

Query:

~~~javascript
db.orders.findOne({
  tenantId: "t-17",
  orderId: "o-100"
});
~~~

supplies complete conditions so the router can target a single shard under current chunk mapping.

Query:

~~~javascript
db.orders.find({ status: "PENDING" });
~~~

lacks the shard key and can scatter-gather across many shards.

Key points:

- The Java driver picks a mongos.
- Mongos uses shard key and chunk metadata.
- Inside each shard, local indexes and the query planner execute the local query.
- A good IXSCAN does not turn a query missing the shard key into a single-shard targeted query.

## 23. Distinguish Routing One Key from Routing a Transaction

A `findById` with the full shard key may hit one shard, whereas a transaction creating an Order, reserving Inventory, and updating a Coupon may touch multiple shards.

When an operation spans multiple documents:

- Identify the shard keys of all entities involved.
- Understand the engine/version's transaction scope.
- Measure coordinator and cross-shard overhead.
- Enforce invariants at write time.
- Never use caches or search indexes to make final ordering decisions.
- Use idempotency for client timeouts.

Never assume "the API talks to one mongos" means "all writes hit the same shard."

## 24. MongoDB Failover in Java

When the primary fails:

~~~text
t0: A primary, B/C secondaries
t1: Java sends write
t2: A crashes or steps down
t3: Replica-set election chooses B if eligible
t4: Driver topology monitor updates primary
t5: New writes route to B
~~~

Between t1 and t5, requests may time out, be rejected, or end with unknown outcomes. Failover duration is never a fixed constant across deployments.

Retryable writes (where supported by driver, operation, and cluster) help with some failures, yet **do not make every business operation exactly-once**. Order creation requests need a stable idempotency key or appropriate unique constraint.

## 25. What to Check on a Server Selection Timeout

Suppose Java logs "no server suitable for write within deadline." A useful check order:

1. Which environment's URI is the client using?
2. Do DNS names for seeds and discovered members resolve?
3. Are the advertised addresses reachable from the Java runtime?
4. Do TLS handshakes and hostname verification pass?
5. Are credentials and permissions valid?
6. Does the replica set have an eligible primary?
7. Is the driver specifying the wrong `replicaSet` name or read preference?
8. Is there a network partition, firewall, NAT, or Kubernetes port mismatch?
9. Is the pool exhausted or the timeout unrealistically small?
10. Do server/driver logs show elections or topology changes?

Do not reflexively raise timeouts indefinitely; if internal node names fail to resolve, longer timeouts only prolong failure.

## 26. Cassandra: Contact Points Are Not a Fixed List for Every Query

The Cassandra Java driver is configured with **contact points** to begin discovering cluster nodes. After bootstrap, the driver builds metadata covering datacenters, racks, tokens, and ownership.

~~~mermaid
flowchart TD
    Java["Java Cassandra Driver"] --> CP["Initial Contact Point"]
    CP --> Meta["Cluster metadata"]
    Meta --> N1["Node A / token ranges"]
    Meta --> N2["Node B / token ranges"]
    Meta --> N3["Node C / token ranges"]
    Java -->|"Token-aware selection"| N2
~~~

Contact points should be reliable, reachable nodes spanning failure domains where appropriate. Still, three contact points do not mean three fixed write replicas for every key.

## 27. Cassandra Partition Keys Determine Tokens

A CQL table:

~~~sql
CREATE TABLE orders_by_tenant (
    tenant_id text,
    bucket text,
    created_at timestamp,
    order_id text,
    status text,
    PRIMARY KEY ((tenant_id, bucket), created_at, order_id)
);
~~~

Here the partition key is the composite `(tenant_id, bucket)`. The driver/protocol can compute the token from the key when a prepared statement supplies all partition-key values.

~~~sql
SELECT *
FROM orders_by_tenant
WHERE tenant_id = ?
  AND bucket = ?;
~~~

If a query omits part of the partition key, token-aware routing may not apply as intended, or the query may be invalid or costly under CQL rules.

**The partition key drives both data placement and query routing**, unlike Java merely knowing one node's IP.

## 28. Cassandra: The Driver Picks a Coordinator

In Cassandra, the node receiving a CQL request acts as the **coordinator** for that request. It communicates with relevant replicas according to the replication strategy and consistency level.

A token-aware driver can prefer a coordinator matching the token/replicas and datacenter policy, reducing network hops under appropriate conditions.

However:

- A coordinator is not a cluster-wide leader.
- Consistency level governs how many replica responses are required, not the contact point count.
- One logical partition may be replicated across multiple nodes.
- The coordinator can vary per request.
- Node routing depends on the driver's load-balancing policy, topology metadata, and query key.

## 29. Cassandra Java Driver: Connection Example

Example in DataStax/Apache Cassandra Java Driver 4.x style:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public final class CassandraConnector {
    public static CqlSession connect() {
        return CqlSession.builder()
            .addContactPoint(
                new InetSocketAddress("cass-a.internal", 9042))
            .addContactPoint(
                new InetSocketAddress("cass-b.internal", 9042))
            .withLocalDatacenter("dc1")
            .build();
    }
}
~~~

This is an illustrative snippet; dependencies and configuration depend on your version/distribution. `CqlSession` is normally shared over the application lifecycle and closed on shutdown, not recreated per request.

`withLocalDatacenter("dc1")` **is not an arbitrary placeholder**: it must match real cluster datacenter metadata. A datacenter mismatch can leave the driver with zero eligible local nodes under its policy.

## 30. Cassandra Java: Prepared Statements and Routing Keys

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

public final class OrdersByTenant {
    private final CqlSession session;
    private final PreparedStatement query;

    public OrdersByTenant(CqlSession session) {
        this.session = session;
        this.query = session.prepare(
            "SELECT order_id, status FROM orders_by_tenant "
          + "WHERE tenant_id = ? AND bucket = ?");
    }

    public ResultSet list(String tenantId, String bucket) {
        BoundStatement bound = query.bind(tenantId, bucket);
        return session.execute(bound);
    }
}
~~~

When the driver has partition key metadata and an appropriate policy, prepared/bound statements enable token-aware routing. Do not assume arbitrary raw query strings automatically supply routing keys.

## 31. Cassandra: Local Datacenter and Multi-DC

A cluster may replicate data across datacenters:

~~~text
DC1: A1, B1, C1
DC2: A2, B2, C2
~~~

The driver can prefer the local DC to avoid WAN latency. Consistency levels such as `LOCAL_QUORUM`, `QUORUM`, or others shape read/write semantics.

However, **local DC does not guarantee global strong consistency** under concurrent multi-DC writes. Understand per-DC replication factors, coordinator placement, consistency levels, and Cassandra conflict resolution.

Never pick `dc1` just because the Java service runs nearby; the name must match actual cluster metadata.

## 32. Cassandra Topology Changes

When nodes bootstrap or decommission, token ownership shifts. The driver must refresh topology; prepared statements, connection pools, and request routing can be affected.

Things to monitor:

- Node up/down status and native transport availability.
- Topology/metadata refreshes.
- Token map and datacenter/rack metadata.
- Selected request coordinators.
- Speculative executions/retries per policy.
- Consistency level errors and timeouts.
- Partition hotspots and large partitions.

**Driver metadata must converge**, and the application must never cache its own copy of the token map as immutable.

## 33. Cassandra: Adding Contact Points Will Not Fix a Query Missing the Partition Key

Filtering only `status='PENDING'` on a table partitioned by `(tenant_id, bucket)` is inefficient or disallowed; adding 10 contact points will not turn it into a targeted read.

Use a different access pattern:

- A materialized/query-driven table keyed by status if built for that read.
- An index suited to the engine/version's capabilities.
- A query supplying the full partition key.
- Bounded application fan-out across buckets.
- A separate analytics/read model.

**Contact points solve bootstrap; partition keys solve data access.**

## 34. Redis Has Multiple Topology Modes

Distinguish:

| Mode | Endpoint/Discovery | Routing |
|---|---|---|
| Standalone | Single server endpoint | Every command goes to that server |
| Primary/replica with Sentinel | Sentinel endpoints discover the primary | Client tracks current master/read policy |
| Redis Cluster | Cluster seed nodes and slot topology | Key → hash slot → owning node |
| Managed proxy endpoint | Service/proxy exposes a stable endpoint | Depends on provider contract |

A Redis client configured for standalone mode does not automatically understand Sentinel or Redis Cluster just because the hostname contains the word "cluster."

## 35. Redis Sentinel: Discovering the New Primary

In a Sentinel architecture, clients contact Sentinel nodes to discover the primary for a **master name**. On failover, the master address can change.

~~~text
Java Redis client
  -> Sentinel A/B/C
  -> discover master "orders-cache"
  -> connect to Redis primary
  -> refresh after failover
~~~

Hard-pinning Java to the current Redis primary address breaks writes whenever Sentinel promotes another primary.

Use a client/library that **supports Sentinel mode** rather than writing a polling script that caches an old IP indefinitely.

## 36. Redis Cluster: 16,384 Hash Slots

Redis Cluster partitions the keyspace into **16,384 hash slots**. Clients hash keys to locate the slot and its owning node.

~~~text
key = order:1001
slot = CRC16(key) mod 16384
slot owner = Redis node X
```

With hash tags, the substring inside `{...}` determines the slot per Redis rules:

~~~text
cart:{tenant-17}:items
cart:{tenant-17}:count
~~~

Two keys sharing the tag `tenant-17` map to the same slot, enabling certain multi-key commands. Yet cramming too many keys or hot workloads into one tag creates a **hot slot**.

Never invent custom routing formulas differing from the Redis Cluster protocol; a cluster-aware client must maintain the slot map and handle redirects.

## 37. MOVED and ASK

In Redis Cluster, nodes can return:

- **MOVED:** the slot belongs to another node; the client should update its route/slot map.
- **ASK:** temporary redirect during slot migration, requiring the protocol step `ASKING`.

A cluster-aware client such as Lettuce handles redirect logic and topology refreshes per its capabilities and configuration.

Never treat `MOVED` as a business "not found" error, and never retry infinitely during continuous slot migrations. Use bounded retries, topology refresh, and monitoring.

## 38. Java Lettuce Redis Cluster: Example

Cluster-style Lettuce API example:

~~~java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;

public final class RedisClusterConnector {
    public static RedisClusterClient createClient() {
        RedisURI seed = RedisURI.create(
            "redis://redis-a.internal:6379");
        return RedisClusterClient.create(seed);
    }

    public static void sample() {
        RedisClusterClient client = createClient();
        try (StatefulRedisClusterConnection<String, String> conn =
                 client.connect()) {
            String value = conn.sync().get("order:1001");
            System.out.println(value);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Imports or auxiliary types may differ across Lettuce versions; this illustrates basic lifecycle only. In real applications, share `RedisClusterClient` and connections per concurrency contracts, and configure authentication/TLS, auto-reconnect, topology refresh, and timeouts.

Opening and closing a connection inside `sample` is not a recommendation to create a cluster client per HTTP request.

## 39. Redis Cluster: Multi-Key and Cross-Slot

A transaction or Lua script spanning multiple keys is constrained by Redis Cluster's **same-hash-slot** rule.

Example:

~~~text
cart:{t17}:items
cart:{t17}:total
~~~

Both keys share the same hash tag, so they map to the same slot.

However:

~~~text
cart:{t17}:items
inventory:{sku-1}
~~~

have different hash tags and may reside in different slots. Do not expect a `MULTI` block or script across multiple slots to act as a distributed transaction.

Never force every key to share a single global hash tag just to "fix cross-slot," as that destroys load distribution.

## 40. DynamoDB: Regional API Endpoints

With DynamoDB, the Java SDK calls a **regional HTTPS endpoint**. DynamoDB is a managed service; the SDK does not expose a list of physical storage nodes for the application to pick by partition key.

~~~text
Java application
   -> AWS SDK v2
   -> DynamoDB region endpoint
   -> service internal routing
   -> managed partitions and replicas
```

The application controls:

- Region.
- Credentials/IAM and request signing.
- Table name.
- Partition key/sort key.
- API-supported consistency options.
- Retries/timeouts/HTTP pooling.

Never build a Cassandra-style token map for DynamoDB.

## 41. Java AWS SDK v2: DynamoDB Client

~~~java
import software.amazon.awssdk.regions.Region;
import software.amazon.awssdk.services.dynamodb.DynamoDbClient;
import software.amazon.awssdk.services.dynamodb.model.GetItemRequest;
import software.amazon.awssdk.services.dynamodb.model.AttributeValue;

import java.util.Map;

public final class DynamoExample {
    public static void main(String[] args) {
        try (DynamoDbClient client = DynamoDbClient.builder()
                .region(Region.US_EAST_1)
                .build()) {

            GetItemRequest request = GetItemRequest.builder()
                .tableName("Orders")
                .key(Map.of(
                    "pk", AttributeValue.fromS("TENANT#t17"),
                    "sk", AttributeValue.fromS("ORDER#o100")
                ))
                .consistentRead(true)
                .build();

            var response = client.getItem(request);
            System.out.println(response.hasItem());
        }
    }
}
~~~

This is a minimal example for a table with composite primary key `pk`/`sk` in the configured region using an appropriate IAM credentials chain. For GSIs, `ConsistentRead=true` cannot be applied arbitrarily; verify API/consistency support.

In production servers, share one client instead of creating one per request.

## 42. When Is DynamoDB `endpointOverride` Used?

In local development or testing, the SDK can use `endpointOverride` to point at DynamoDB Local or an emulator.

~~~java
// Illustration: use only with a controlled test endpoint.
DynamoDbClient client = DynamoDbClient.builder()
    .region(Region.US_EAST_1)
    .endpointOverride(
        java.net.URI.create("http://localhost:8000"))
    .build();
~~~

Never ship local endpoints or dummy credentials into production configs. Even when overriding endpoints, understand how the SDK and emulator handle region, signing, and credentials.

## 43. DynamoDB Key Design Still Determines Access Patterns

DynamoDB manages physical partitions automatically, yet choosing **partition keys and sort keys** determines query efficiency and hot keys.

~~~text
PK = TENANT#t17
SK = ORDER#2026-11#o100
```

You can query orders for a tenant by sort-key range if the schema fits. However, a very busy tenant can concentrate heavy load onto a single logical key.

A bucketed pattern:

~~~text
PK = TENANT#t17#MONTH#2026-11
SK = ORDER#o100
```

spreads load across months, though querying across many months requires fanning out across multiple logical keys. Never claim "this touches 12 physical partitions" just because the app queries 12 buckets; the service does not expose such a simple physical mapping.

## 44. DynamoDB Global Tables and Region Selection

In multi-region setups, distinguish:

- Per-region endpoints.
- Cross-region data replication.
- Global Tables consistency models by mode/version.
- Conflict resolution and concurrent multi-region writes.
- Client/application failover across endpoints.
- Per-region IAM, quotas, and networking.

**Pointing the endpoint at another region is not automatically a strong, safe failover** for every workflow. Evaluate replication lag, request identity, write conflicts, and business invariants before switching regions.

## 45. GSIs and Read Models Have Different Data Paths

A Query against a DynamoDB Global Secondary Index has eventual consistency semantics and is maintained asynchronously. It is not identical to a strongly consistent `GetItem` on the base table.

If an application queries a GSI to find a booking before writing, verify invariants against the authoritative table with a conditional write at commit time.

**Index routing** differs from **data freshness**.

## 46. Search Engines and Topology Discovery

Elasticsearch/OpenSearch Java clients can connect through a cluster/proxy endpoint; some setups support node discovery/sniffing depending on client and configuration.

Check the network environment:

- Nodes may advertise private IPs unreachable from external clients.
- A stable load-balancer endpoint may be the vendor-recommended entry point.
- Node sniffing can break through NAT if clients attempt to dial advertised IPs.
- Search shard routing is handled by the search engine, not a MongoDB shard key.
- Security, HTTPS, and auth must apply to every reachable node endpoint.

Do not enable sniffing simply because "there are multiple nodes" if the client sits outside a network that can reach them directly.

## 47. Neo4j Routing URIs as a Useful Comparison

In graph databases using Bolt routing, `neo4j://` URIs indicate a routing driver in supported configurations, whereas `bolt://` carries direct-endpoint semantics. The driver discovers readers/writers and selects backends based on access mode.

The takeaway is not memorizing one product's URI, but recognizing that **the same hostname can carry different routing semantics depending on scheme, driver, and topology**. Read the URI contract rather than swapping protocol strings by habit.

## 48. Kubernetes: Service DNS Can Hide Topology

A service name:

~~~text
mongodb.database.svc.cluster.local
```

may load-balance across pods, while the database protocol requires the driver to address members by specific identity and role.

Common options:

- A Headless Service giving each StatefulSet member stable DNS.
- A Service endpoint for routers like `mongos`.
- A managed database endpoint outside Kubernetes.
- A protocol-aware proxy.
- Configuring advertised node names properly.
- `NetworkPolicy` allowing the required ports and pod traffic.

Never place an arbitrary TCP load balancer in front of primaries and secondaries and expect the driver to see a proper replica set unless the protocol supports it.

## 49. DNS, NAT, and Advertised Endpoint Mismatches

A failure pattern:

~~~text
Java outside cluster
  -> public gateway:27017 (reachable)
  -> db-a.private.svc:27017 (advertised)
  -> Java cannot resolve db-a.private.svc
  -> server selection fails
```

The typical symptom is **bootstrap connects, yet operations time out**.

Verify from inside the actual Java runtime:

- DNS resolution for every advertised name.
- TCP connectivity on every port.
- TLS certificate SANs and hostnames.
- Firewalls and `NetworkPolicy` rules.
- Pod churn and DNS TTLs.
- Proxy/NAT mappings.
- IPv4/IPv6 behavior.

Never treat a `ping` from a laptop as proof that a Java pod has the same network route.

## 50. TLS and Hostname Verification

An IP address may accept a TCP connection yet fail the TLS handshake because the certificate lacks the matching name.

Example:

~~~text
Endpoint used: db-a.internal
Certificate SAN: db-a.example.com
```

If the hostname mismatches per policy, the driver rejects the connection.

Proper fixes:

- Issue certificates with SANs matching the hostnames actually used.
- Configure the right truststore and CA chain.
- Manage certificate rotation.
- Ensure secrets never appear in logs.
- Enforce engine authentication and authorization.
- Never disable TLS hostname verification in production just to "get connected."

## 51. Connection Timeouts Differ from Operation Timeouts

Distinct timeouts:

| Timeout | Meaning |
|---|---|
| DNS resolution | Waiting for hostname resolution |
| TCP connect | Waiting to open a socket |
| TLS handshake | Waiting to secure the session |
| Server selection | Waiting to find an eligible node |
| Connection checkout | Waiting for a free connection in the pool |
| Socket/read | Waiting for an I/O response |
| Per-operation timeout | Bounding a single command |
| Transaction timeout | Bounding an entire transaction |
| Application request deadline | End-to-end HTTP budget |
| Retry budget | Total time/attempts allowed for retries |

If the HTTP deadline is 2 seconds while the driver's server-selection timeout is 30 seconds, cancellations and request queues become hard to manage. Coordinate **end-to-end deadlines** and timeouts instead of raising every timeout to mask topology bugs.

## 52. Retries and Routing After Failover

When a client sends a write to an old leader:

~~~text
Java -> Old leader A
A steps down
Java receives NotLeader / timeout
Driver discovers leader B
Java retries when allowed
~~~

However, sometimes the command **committed before the response was lost**. Therefore:

- Retry only errors and operations permitted by the SDK.
- Keep a stable idempotency key for the same business intent.
- Separate unknown commit outcomes from confirmed aborts.
- For conditional writes, re-read state and invariants when needed.
- Never unconditionally resend external payments or emails.
- Use backoff + jitter and a retry budget.

Driver topology recovery finds a new route; **it does not replace business idempotency**.

## 53. Transaction Routing Does Not Mean Single-Node Transactions

A transaction may touch multiple shards or partitions:

~~~text
Create Order -> Shard A
Reserve Inventory -> Shard B
Record Coupon -> Shard C
```

Having a single `ClientSession` or connection in Java does not automatically make multi-entity work atomic across every NoSQL system. Understand the engine's supported transaction scope, coordinator, isolation, and commit behavior.

When operations cannot be atomic across sources, use sagas, outboxes, reservations, or bounded reconciliation.

## 54. Do Async and Reactive Clients Change Routing?

Java sync, async, and reactive APIs differ in concurrency and invocation mechanics:

- Sync: thread blocks waiting for the result.
- Async: callbacks/futures, event loops, or non-blocking I/O.
- Reactive: Publisher/Subscriber with demand and backpressure semantics.

Server selection and topology discovery are still governed by the driver/SDK implementation. Going reactive does not fix DNS failures or a missing primary.

A reactive application must avoid blocking calls on event-loop threads and handle cancellations/timeouts properly; otherwise even a healthy pool stalls at the application layer.

## 55. Lifecycle and Dependency Injection

In Spring or any Java server, manage clients as shared resources:

~~~text
Application startup:
  load secrets and endpoints
  create MongoClient/CqlSession/RedisClusterClient/DynamoDbClient
  initialize repositories
  start health/metrics

Each HTTP request:
  reuse client
  execute operation with key/consistency requirements
  handle errors/retry according to policy

Application shutdown:
  stop accepting new traffic
  drain in-flight operations if possible
  close clients and pools
```

Never create a new client and run TLS handshakes per request unless an SDK specifically requires it; that drives socket churn and latency. Likewise, never leak clients past shutdown without closing threads and pools.

## 56. Environment-Specific Application Configuration

Conceptual YAML example:

~~~yaml
database:
  engine: mongodb
  endpointSource: secretManager
  mode: replicaSet
  readPreference: primary
  writeConcern: majority
  serverSelectionTimeoutMs: 3000
  connectionPool:
    maxSize: 100
  tls:
    enabled: true
    verifyHostname: true
  retry:
    useDriverPolicies: true
    appIdempotencyRequired: true
observability:
  - topologyChanges
  - serverSelectionFailures
  - poolCheckoutWait
  - operationLatency
  - retryCount
~~~

These parameters are **illustrative values**, not a drop-in Spring Boot or MongoDB driver config file. Map fields and semantics to your actual SDK and server version.

Separate `dev`, `test`, `staging`, and `prod`, while ensuring test environments replicate the right topology when validating failover.

## 57. Managing Endpoints via Secrets

Never commit URIs such as:

~~~text
mongodb://admin:plaintext-password@db.example.com
```

Use environment variables, secret managers, or external configuration. Even though a URI may carry credentials, never log the full URI on errors.

Audit:

- Who can read/rotate secrets?
- How are TLS certificates issued and rotated?
- Can test environments reach production endpoints?
- Do IAM/service accounts have least privilege?
- Is tenant authorization enforced at the data layer?
- Can connection strings leak via error pages or traces?

## 58. Topology-Aware Health Checks

A `/health` endpoint returning `200 OK` merely because the Java process is running is not enough.

Distinguish:

- **Liveness:** the process is running and not deadlocked.
- **Readiness:** required dependencies are ready to serve a class of traffic.
- **Database connectivity:** which operations succeed?
- **Write capability:** is an eligible primary/quorum available?
- **Read capability:** is a server satisfying read preference available?
- **Lag/freshness:** are projections/replicas keeping up with policy?

Do not run frequent write probes creating real documents without idempotency and cleanup. Readiness probes must avoid causing cascading overload when the database is already slow.

## 59. Connection Pool Metrics

Useful metrics:

- Active/idle connections.
- Connection creation/close rate.
- Connection checkout wait time.
- Pool wait queue depth.
- Max pool reached events.
- Connection acquisition timeouts.
- TLS reconnect rate.
- Per-server pool distribution.
- In-flight requests and HTTP concurrency.

Pool exhaustion is not always caused by a pool that is too small. It can stem from slow queries, long transactions, leaked sessions, or blocked threads. Growing the pool endlessly can overload the database further.

## 60. Topology and Routing Metrics

Monitor:

| Metric | Interpretation |
|---|---|
| Topology state changes | Primary/leader/slot/token-map shifts |
| Server selection time/failures | Can the driver pick a target server? |
| Discovered vs reachable nodes | Are cluster-advertised addresses reachable? |
| Selected coordinator/server | Where are operations routed? |
| Redis `MOVED`/`ASK` rate | Slot migrations or routing cache drift |
| Cassandra local vs remote requests | Is locality policy effective? |
| MongoDB targeted shards | Are queries achieving shard pruning? |
| Replica lag | Read preference may serve stale data |
| Retry and timeout counts | How failover or bottlenecks manifest |
| Connection pool saturation | Exhausted connections or slow queries |
| DNS/TLS failures | Network/certificate issues |
| Regional endpoint errors | Managed service availability |

Tag metrics with engine, operation type, region/DC, and cluster ID. Avoid attaching PII or raw high-cardinality tenant IDs arbitrarily.

## 61. Tracing a Single Request's Route

A good trace captures:

~~~text
traceId
operationName
databaseEngine
configuredEndpointLabel (redacted)
discoveredClusterId
selectedCoordinatorOrRouter
partitionKeyPresent (boolean)
consistencyMode
attemptNo
latencyMs
errorCategory
```

Not every engine exposes exact shards or physical partitions. When visibility is unavailable, record `unknown` instead of guessing.

Examples:

- MongoDB: driver command/topology monitoring plus `explain` to inspect shard targeting.
- Cassandra: request tracing/driver metrics and token-aware routing metadata.
- Redis: slot mapping and redirect counters.
- DynamoDB: regional API metrics, consumed capacity, and throttling; never claim to know physical partition IDs.

## 62. Symptom-Based Troubleshooting Table

| Symptom | Possible cause | Check first |
|---|---|---|
| Seed connects, queries time out | Discovered nodes unreachable | Advertised names, DNS, firewall |
| No eligible primary | Election or wrong replica set name | Replica set status, URI |
| Reads return stale data | Secondary/Cache/Projection lag | Read preference/concern/`sourceVersion` |
| Cassandra finds no local nodes | Wrong local DC or network issue | DC metadata, load-balancing policy |
| CQL scan too slow | Query missing partition key | Schema/access pattern |
| Redis frequent `MOVED` | Stale slot map or migration | Cluster topology refresh |
| Redis `CROSSSLOT` | Multi-key across different slots | Hash tags/command scope |
| DynamoDB right endpoint but throttled | Capacity or hot partition key | Consumed capacity, key distribution |
| TLS handshake fails | CA/SAN/cert rotation | Trust/hostname/chain |
| Pool checkout timeout | Concurrency, slow query, leak | Pool metrics and in-flight ops |
| Timeouts right after failover | Driver rediscovery + retry budget | Topology events, error labels |
| Search node sniffing failures | Advertised private IP across NAT | Connectivity and proxy mode |

Do not treat this table as an automated root-cause substitute for real incident investigation; the same symptom can have multiple causes.

## 63. Common Mistake: TCP Load Balancing Instead of Discovery

Imagine a MongoDB replica set with primary A and secondaries B/C. A TCP load balancer sends connections randomly to A/B/C:

~~~text
Java write -> TCP LB -> Secondary B -> rejects write
```

A protocol-topology-aware driver needs visibility into **roles and membership**; an unaware load balancer cannot reliably route writes to the primary.

A database-aware vendor proxy can play that role, whereas a generic TCP round-robin balancer is not a database router. Likewise, Redis Cluster needs slot routing, and Cassandra needs key/token/locality awareness.

## 64. Common Mistake: Homegrown Client-Side Hashing

Application code:

~~~java
int nodeIndex = Math.abs(key.hashCode()) % 3;
sendTo(configuredNodes[nodeIndex], command);
~~~

This is dangerous when the engine manages shard placement itself: adding nodes, rebalancing, changing replication factors, or membership changes break the mapping.

Use application sharding only when it is an **application-owned architecture** with an explicit placement directory, migrations, failover, and versioning. Never layer client-side hashing over a MongoDB sharded cluster, Cassandra token ring, or Redis Cluster when the driver already implements official protocol routing.

## 65. Common Mistake: Retries Causing Duplicate Side Effects

A client sends `CreateOrder` to primary A; A commits, yet the response is lost. The driver/network retries against B after election; lacking an idempotency key, the app creates a second order.

Required safeguards:

- A stable operation ID per business intent.
- A unique/idempotency record in the authoritative source.
- Retries gated by error classification.
- Reconciliation when outcomes are unknown.
- Never invoke payments/emails inside callbacks that may be retried.
- Consider transactions/outboxes for events.

**Finding the right node after failover does not guarantee exactly-once business execution.**

## 66. Tenant Authorization Must Be Independent of Routing

A query carrying a full shard key:

~~~text
tenantId=t-17
orderId=o-100
~~~

can hit the exact right shard and still be unauthorized if the actor belongs to another tenant.

The application must obtain tenant identity from an authenticated context, verify policy, and enforce tenant predicates on reads/writes. Never trust raw client-supplied tenant IDs as proof of permission.

## 67. Separate Control Plane and Data Plane Endpoints

A system may expose:

- Admin/metadata APIs.
- Cluster manager/quorum metadata.
- Data node endpoints.
- Router/proxy data endpoints.
- Metrics/health endpoints.

Never use an admin endpoint as a data-routing endpoint unless the protocol allows it. When debugging, know **which node coordinates metadata** and **which node serves queries**; both roles can live on the same host with different semantics.

## 68. Multi-Region Applications and Data Residency

When Java runs across multiple regions:

- Each instance needs an appropriate endpoint/region strategy.
- Do not infer the nearest region from hostnames when policies are nuanced.
- Cross-region reads can increase latency and stale-read risk.
- Cross-region failover requires evaluating data consistency.
- Quorum/leader ownership may constrain which region accepts writes.
- Data residency and compliance rules may forbid routing data elsewhere.
- Retries after regional failover require idempotency and conflict reconciliation.

A "global DNS name" does not automatically deliver multi-region transactional consistency.

## 69. Architectural Choices to Record in an ADR

An Architecture Decision Record for Java/NoSQL connectivity should capture:

1. Engine and deployment mode.
2. Bootstrap endpoints per environment.
3. Discovered topology and member reachability.
4. Owner of router/server selection.
5. Owner of data placement/partition keys.
6. TLS/auth/secrets policy.
7. Read/write consistency modes.
8. Connection pools and concurrency limits.
9. Timeout/deadline hierarchy.
10. Retryable errors, unknown outcomes, and idempotency.
11. Multi-DC/region routing and data residency.
12. Failover/rebalance expectations.
13. Metrics, runbooks, and acceptance tests.

The goal is preventing teams from confusing "we put three hosts in the URI" with "HA has been designed and tested."

## 70. Exercise A — MongoDB Seed List

A URI lists three seed hosts A/B/C. A is primary; B/C are secondaries.

**Question:** Are writes round-robined across all three hosts?

**Solution guide:** No. The driver selects servers based on topology and operation; regular writes route to the eligible primary.

## 71. Exercise B — Seed Reachable, Topology Unreachable

Java running outside the cluster connects to port-forwarded A, yet the replica set advertises `mongo-0.svc`, `mongo-1.svc`, `mongo-2.svc`.

**Question:** Why does `ping` on the seed succeed while queries time out?

**Solution guide:** Discovered addresses do not resolve or are unreachable from the client. Fix DNS/networking/topology rather than merely raising the server-selection timeout.

## 72. Exercise C — Shard Key

A MongoDB collection is sharded by tenant/order; a query filters only by `status`.

**Question:** Does picking the right `mongos` make the query single-shard?

**Solution guide:** No. Mongos still routes using the shard key; missing shard-key predicates can trigger scatter-gather.

## 73. Exercise D — Cassandra Contact Points

Java configures three contact points. A query includes the full partition key.

**Question:** Are the three contact points the three replicas every query always reads?

**Solution guide:** No. Contact points are for bootstrap; replica placement and consistency level decide which nodes participate.

## 74. Exercise E — Cassandra Local DC

The driver configures `withLocalDatacenter("dc1")`, while the cluster only has a DC named `asia-south`.

**Question:** What can happen?

**Solution guide:** Load balancing finds no matching local nodes, or connections fail/misbehave. Use the exact cluster DC metadata.

## 75. Exercise F — Redis `MOVED`

A Redis Cluster client receives `MOVED` for slot 9000.

**Question:** Is this a "key not found" error or a routing signal?

**Solution guide:** It signals a slot ownership change; a cluster-aware client updates its route and redirects per protocol.

## 76. Exercise G — Redis Hash Tags

Two keys `cart:{t17}:items` and `cart:{t17}:total` share a hash tag.

**Question:** What are the benefit and risk?

**Solution guide:** Mapping to the same slot enables multi-key operations; using one hash tag for too many hot keys concentrates load.

## 77. Exercise H — DynamoDB Endpoint

The Java SDK calls a DynamoDB regional endpoint.

**Question:** Can Java fetch a list of physical partition leaders and pick one manually like Cassandra?

**Solution guide:** Not through the standard public API; the managed service handles routing internally. The application focuses on region, key design, consumed capacity, throttling, and consistency options.

## 78. Exercise I — Exhausted Connection Pool

The driver knows the exact primary, yet requests wait a long time to acquire a connection.

**Question:** Is this a topology discovery issue or a pool problem?

**Solution guide:** Likely connection pool saturation from slow queries, high concurrency, or leaks. Check pool metrics, in-flight ops, and query latency.

## 79. Exercise J — Primary Failover and Retries

A client sends `CreateOrder`; the commit may have succeeded, but the response is lost; the driver switches to a new primary.

**Question:** Is it safe to send a new `CreateOrder` without an idempotency key?

**Solution guide:** Unsafe. Use a stable operation ID, check outcome/unique constraints, and retry per SDK and operation contracts.

## 80. Exercise K — Secondary Stale Read

A user just completed a write, yet a GET from a secondary returns old state.

**Question:** Will changing the DNS endpoint alone solve this?

**Solution guide:** Not directly. Use the right read preference/concern, causal session, or `sourceVersion`/freshness policy.

## 81. Exercise L — Generic TCP Load Balancer

A load balancer sends writes randomly to a replica set secondary.

**Question:** Does that LB replace `mongos` or a topology-aware driver?

**Solution guide:** No; it does not understand roles, partitions, or write authority.

## 82. Exercise M — Timeout Hierarchy

The HTTP request deadline is 2 seconds, while the driver waits 30 seconds for server selection.

**Question:** What is the risk?

**Solution guide:** The request expires while tasks/connections may keep waiting without proper cancellation. Align deadlines across layers rather than just inflating timeouts.

## 83. Exercise N — Same Endpoint, Different Consistency

Two queries both go to the MongoDB primary, one using a different read concern or session context.

**Question:** Can they have different guarantees?

**Solution guide:** Yes. The endpoint/server role alone does not determine every consistency guarantee.

## 84. Java and NoSQL Integration Checklist

1. Identified the exact deployment mode: standalone, replica set, sharded, cluster, Sentinel, or managed service?
2. Is the URI/endpoint a seed, router, primary, proxy, or regional API?
3. Where does Java run, and can it resolve and reach **all required discovered endpoints**?
4. Are DNS SRV/TXT records and TTLs appropriate?
5. Are TLS hostname verification, CAs, and credentials configured properly?
6. Are secrets kept out of logs and source code?
7. Are driver/SDK versions compatible with the server and protocol?
8. Is the client shared across the application lifecycle rather than created per request?
9. Are connection pools measured and bounded?
10. Are topology changes monitored?
11. Do server selection and read preference match the operation?
12. Are shard/partition keys present in critical queries?
13. Is MongoDB using `mongos` properly instead of custom client-side hashing?
14. Do Cassandra contact points and local DC match cluster metadata?
15. Is the Redis client in the right mode (standalone/Sentinel/Cluster)?
16. Are Redis `MOVED`/`ASK` redirects and slot migrations handled?
17. Are DynamoDB region and global-table consistency contracts clear?
18. Are DNS, connect, selection, pool, operation, and request timeouts coordinated?
19. Do retries classify errors and enforce a retry budget?
20. Do unknown write outcomes have idempotency and reconciliation?
21. Are transaction scopes and cross-shard behaviors well understood?
22. Are read-after-write and replica lag contracts explicit?
23. Are metrics present for pools, routing, topology, retries, and SLOs?
24. Have leader failover, node crashes, DNS/NAT mismatches, and pool saturation been tested?
25. Do health/readiness checks verify actual capability rather than just process liveness?
26. Are multi-region routing and data residency controlled?
27. Do runbooks exist for server selection timeouts and topology refreshes?

## 85. Sample Connection Design Document

~~~yaml
service: OrdersJavaApi
database:
  engine: MongoDB
  deployment: shardedCluster
  bootstrap:
    uriFrom: secretManager
    addressType: mongosRouters
  routing:
    firstHop: javaDriverServerSelection
    dataPlacement: mongosShardKeyRouting
  shardKey:
    fields: [tenantId, orderId]
    requiredForGetOrder: true
  consistency:
    reads: primaryAsRequired
    writes: majorityAsRequired
  security:
    tls: enabled
    hostnameVerification: required
    tenantAuthorization: enforcedAtApi
  connectionLifecycle:
    clientScope: applicationSingleton
    closeOnShutdown: true
  resilience:
    useDriverRetryRules: true
    operationIdForBusinessWrites: required
    boundedDeadline: required
    failoverTest: required
  observability:
    - serverSelectionFailures
    - poolCheckoutLatency
    - topologyChanges
    - queryLatency
    - targetedShardCount
    - unknownWriteOutcomes
~~~

This is an **architecture description YAML**, not a configuration file accepted directly by the MongoDB Java driver or Spring Boot. Map fields and values to your actual SDK and server version.

## 86. Conclusion

The **endpoint** tells Java where to start communicating; **topology discovery** tells the driver which nodes or roles exist; **server selection** chooses where an operation goes; and **data routing** determines the shard/partition and replicas holding the data.

In MongoDB, the driver selects primaries/secondaries or `mongos`, and `mongos` routes to shards. In Cassandra, contact points bootstrap the session while a token-aware driver and coordinator work with replicas. In Redis Cluster, hash slots, `MOVED`/`ASK`, and topology refreshes identify key owners. In DynamoDB, the Java SDK calls a regional endpoint and the service manages physical routing internally.

These mechanisms only remain reliable when:

- Advertised endpoints are **reachable with valid TLS and auth**.
- Clients and pools follow proper lifecycles.
- Partition/shard keys align with query shapes.
- Read/write consistency matches business needs.
- Failover uses bounded retries and idempotency.
- Metrics and fault tests verify the real execution path.

> **Never confuse "Java connected to a host" with "the application is connected to the whole cluster and routing every request properly."**

A solid NoSQL connectivity design is one where operators can pinpoint **where a request enters, who discovers topology, who selects the server, who routes the key, who is authorized to write, and what happens when any of those change mid-request**.
