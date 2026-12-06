# Client Multi-Address Connections and the Role of Load Balancers

> **Chapter:** Clustering and Availability  
> **Scope:** RabbitMQ clusters, AMQP 0-9-1, Java/Spring AMQP, Spring Boot, TCP load balancing, DNS, and node-failure recovery.

## 1. The Problem: RabbitMQ Has Three Nodes, Yet the App Knows Only One Address

Suppose an order-processing system has a RabbitMQ cluster:

- `rabbit-a.internal.example:5672`
- `rabbit-b.internal.example:5672`
- `rabbit-c.internal.example:5672`

The Spring Boot application only configures:

```yaml
spring:
  rabbitmq:
    host: rabbit-a.internal.example
    port: 5672
```

When node A stops for maintenance, B and C may stay up, yet producers and consumers targeting **only A** still lose connectivity. Cluster availability **does not automatically migrate a client's live TCP connection** to another surviving node. The connection path from the application to the cluster must also have failover options.

Two common approaches exist:

1. **Client knows multiple addresses:** the library picks an available endpoint when establishing or recovering a connection.
2. **Client knows one logical load-balancer endpoint:** the load balancer selects a target node for new TCP connections; the client must still reconnect when an old connection drops.

Both approaches can be used independently or combined, yet neither replaces quorum queues, publisher confirms, consumer acknowledgements, and idempotency.

**After this lesson, you will be able to:**

- Distinguish connection failover, load balancing, queue leader failover, and message durability.
- Use `spring.rabbitmq.addresses`, `address-shuffle-mode`, and `CachingConnectionFactory` to connect across multiple nodes.
- Explain how the raw Java client uses `Address[]` or `AddressResolver`.
- Design TCP load balancers, health checks, TLS, heartbeats, and timeouts for long-lived AMQP connections.
- Recognize the limits of DNS round-robin, single-point-of-failure load balancers, and cross-node hops to queue leaders.
- Write test scenarios for node shutdown, LB outage, quorum loss, ambiguous publisher confirms, and consumer redelivery.

## 2. An AMQP Connection Always Connects to One Node at a Time

An AMQP 0-9-1 client opens a **TCP connection** to one specific RabbitMQ node, then opens **channels** over that connection. While the connection stays alive, individual publishes/consumes are not automatically balanced message-by-message across the three configured addresses.

```mermaid
flowchart TB
    APP["Order Service / RabbitTemplate"] --> CF["Spring CachingConnectionFactory"]
    CF -->|"one active TCP connection"| A["rabbit-a"]
    CF -. "backup addresses for new connections" .-> B["rabbit-b"]
    CF -. "backup addresses for new connections" .-> C["rabbit-c"]
    A <-->|"cluster communication"| B
    B <-->|"cluster communication"| C
    A <-->|"cluster communication"| C
    B --> Q[("orders.quorum — leader or replica")]
    C --> Q
```

A RabbitMQ cluster shares the metadata needed for an app to connect to **any eligible node** and interact with queues in the cluster. An AMQP request entering node A may traverse the internal cluster network to the node holding the queue's **leader**, depending on queue type and topology.

Four concepts to separate:

| Concept | Question | Who is responsible? |
| --- | --- | --- |
| **Connection failover** | TCP to A dies; can the client connect to B? | Java client/Spring recovery + address list or LB |
| **Queue leader failover** | Queue leader dies; which replica is elected next? | RabbitMQ and queue type (e.g., quorum queue) |
| **Message durability** | Can published/received messages be lost or duplicated? | Queue type, persistence, publisher confirms, ACKs, idempotency |
| **Load balancing** | How are new connections distributed across A/B/C? | Client address selection order/strategy or TCP load balancer |

**Key takeaway:** three endpoints in `addresses` are a list of **candidate connection endpoints**, not three copies of a single `basic.publish`. RabbitMQ handles internal forwarding across the cluster; producers must never manually publish the same message to all three nodes to "increase HA."

## 3. Mandatory Prerequisite: Endpoints Must Belong to the Exact Same Cluster

A dangerous mistake is listing **three independent RabbitMQ brokers** (each with its own vhosts, queues, and metadata) in one `addresses` list assuming they form a cluster.

```text
Wrong:
  standalone broker A has queue orders
  standalone broker B does not have queue orders
  standalone broker C has queue orders with different contents
  client addresses = A,B,C

=> Connecting to B may succeed at TCP/AMQP level,
   yet queues and messages are NOT identical across brokers.
```

An endpoint list serving as **failover for the same data system** must point to nodes belonging to **the same RabbitMQ cluster**, environment, and logical vhost; credentials/TLS and access policies must be compatible.

Before configuring multi-address, verify on the test broker:

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics -s listeners
rabbitmqctl list_vhosts name
```

These commands require administrative access on a RabbitMQ node; `cluster_status` confirms membership/node health, and `listeners` shows actual AMQP ports. Never use "port 5672 is open" as proof that brokers share the same queues.

A **quorum queue** needs a majority of active replicas to proceed with certain operations; two nodes having live TCP listeners does not mean a specific queue has quorum. A classic queue tied to a data-holding node can also become unavailable when that node dies even though other nodes accept connections.

## 4. Option 1: Configuring Multiple Addresses in Spring Boot

For Spring Boot using RabbitMQ AMQP 0-9-1 and Spring AMQP, configure `spring.rabbitmq.addresses`. Example in a private network with TLS:

```yaml
spring:
  rabbitmq:
    addresses: "rabbit-a.internal.example:5671,rabbit-b.internal.example:5671,rabbit-c.internal.example:5671"
    address-shuffle-mode: random
    virtual-host: prod.orders
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    ssl:
      enabled: true
    connection-timeout: 5s
    requested-heartbeat: 30s

    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true

    listener:
      simple:
        acknowledge-mode: auto
        concurrency: 2
        prefetch: 20
```

Hostnames and values are illustrative only; replace with provisioned DNS names, vhosts, and secrets for your environment. TLS endpoint `5671` must actually be enabled on **all three nodes**, with certificate SANs/trust chains matching the names the client uses. Never set `ssl.enabled=true` while backends serve only plaintext AMQP.

**Meaning of each setting:**

| Property | Role | Do not confuse with |
| --- | --- | --- |
| `addresses` | List of endpoints for establishing connections | Sending every message to all three nodes |
| `address-shuffle-mode` | How addresses are ordered/picked for new connections | RabbitMQ queue leader election |
| `connection-timeout` | Timeout for **a single TCP connection attempt** | Total time the app spends trying to recover |
| `requested-heartbeat` | AMQP heartbeat interval negotiated with the broker | Message send rate or broker ACK timing |
| `ssl.enabled` | Enables AMQP client TLS | Inter-node cluster/admin security |
| `publisher-confirm-type` | Receives broker acknowledgements for publishes | Consumer finishing business processing |
| `publisher-returns` + `mandatory` | Detects unroutable messages not reaching a queue | Detecting whether all queue replicas are online |
| `listener.simple.*` | Configures listener container/ACK/prefetch | Node connection selection |

Once `spring.rabbitmq.addresses` is set, single-node `spring.rabbitmq.host` and `port` properties are typically **ignored**. Do not set both expecting the framework to merge them into a list.

In Spring Boot 3.5, `spring.rabbitmq.address-shuffle-mode` has a documented default of `none`. Spring AMQP since 3.0 describes random selection behavior at the connection factory level when multiple addresses are supplied. Because auto-configuration layers and versions affect effective behavior, **set `random` or `none` explicitly** according to your goal and verify on your exact application version instead of guessing from another version's docs.

### 4.1. Should You Put URIs in the List?

Spring Boot supports AMQP URIs in `addresses`. Single-endpoint example:

```yaml
spring:
  rabbitmq:
    addresses: "amqps://rabbit-a.internal.example:5671"
```

When URIs embed username/password/vhost, precedence rules and URL encoding must match your Spring Boot version. When multiple nodes share credentials and vhost, listing `host:port` alongside `username`, `password`, and `virtual-host` properties is cleaner and avoids embedding secrets inside connection URLs.

**Never log raw URIs containing passwords** and never commit credentials into files checked into Git.

## 5. Spring AMQP: How Does `CachingConnectionFactory` Manage Connections?

`CachingConnectionFactory` is the standard connection mechanism in Spring AMQP. Its default `CacheMode.CHANNEL` generally shares **one physical connection** across the application and caches channels on top of it.

This has two consequences:

1. `addresses=A,B,C` does not mean the application constantly holds **three active TCP connections** simultaneously.
2. When the connection to A closes, Spring can open a new connection picking B or C; **listener containers** recreate consumers, while publishers must handle send failures during the gap.

Manual Java configuration example (use only when you genuinely need to override Spring Boot auto-configuration):

```java
import org.springframework.amqp.rabbit.connection.AbstractConnectionFactory.AddressShuffleMode;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class MultiNodeConnectionConfig {

    @Bean
    CachingConnectionFactory rabbitConnectionFactory() {
        CachingConnectionFactory cf = new CachingConnectionFactory();

        cf.setAddresses(
            "rabbit-a.internal.example:5672," +
            "rabbit-b.internal.example:5672," +
            "rabbit-c.internal.example:5672"
        );
        cf.setUsername(System.getenv("RABBITMQ_USERNAME"));
        cf.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        cf.setVirtualHost("prod.orders");

        // Avoid letting node order create a fixed hotspot on node A.
        cf.setAddressShuffleMode(AddressShuffleMode.RANDOM);
        return cf;
    }
}
```

This is a **manual connection factory example for non-TLS endpoints on a private lab network**, not a complete production configuration. Defining a custom `ConnectionFactory` bean causes Spring Boot to back off its auto-configuration and stop applying all `spring.rabbitmq.*` properties as before. Production requires SSL/TLS, credentials, timeouts, publisher confirms, channel caching, and listener tuning; usually **prefer `application.yml`** from section 4.

### 5.1. Address Ordering Modes

| Mode | Practical behavior | When appropriate |
| --- | --- | --- |
| `NONE` | Preserves list order; tries from the start until one connects | Preferring a specific node/site; risks crowding traffic onto the first endpoint |
| `RANDOM` | Shuffles addresses when establishing a connection | Spreading new connections across healthy nodes |
| `INORDER` | After a successful connection, rotates the first address in the list | Ordered spread across multiple connection creations |

**Caution with `INORDER`:** If `CachingConnectionFactory` maintains a single long-lived connection, you may not observe continuous rotation. Never inflate connection counts or switch to `CacheMode.CONNECTION` solely to "see all three nodes used." Spring AMQP warns that `RabbitAdmin` automatic declarations are **not supported** under `CacheMode.CONNECTION`; changing cache modes requires dedicated design.

If you need service-discovery-driven addresses, `CachingConnectionFactory` also supports `AddressResolver`, which can **override** both `addresses` and `host/port`. When using a custom resolver, verify which endpoints it actually returns on each connection attempt.

## 6. Raw Java Client: `Address[]` List Is Not a Connection Pool

Without Spring, the RabbitMQ Java client accepts an endpoint list in `newConnection`:

```java
import com.rabbitmq.client.Address;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public final class MultiAddressClientDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));
        factory.setVirtualHost("lab");

        Address[] addresses = {
            new Address("rabbit-a.internal.example", 5672),
            new Address("rabbit-b.internal.example", 5672),
            new Address("rabbit-c.internal.example", 5672)
        };

        try (Connection connection = factory.newConnection(addresses)) {
            System.out.println("Connected to RabbitMQ cluster");
            // Create channels, declare topology, and process messages here.
        }
    }
}
```

The client tries addresses in turn until **one connection** is established. In the raw Java client, automatic connection/topology recovery is enabled by default in modern versions. After a connection drop, the client can retry endpoints, yet an **initial connection failure** is not automatically "recovered" if the first `newConnection(...)` throws; the application must retry initial connect per its own policy.

In **Spring AMQP**, do not enable the raw Java client's automatic recovery underneath `CachingConnectionFactory`, because Spring already manages connection, consumer, and topology recovery. Layering both creates conflicting recovery loops. An app using both Spring and the raw Java client should keep separate connection factories for the raw part.

### 6.1. `AddressResolver` and DNS

The Java client supports `AddressResolver` and DNS-based resolution. Resolvers help when nodes are added/removed dynamically: the endpoint list refreshes on the next connection creation or recovery.

However:

- DNS responses and Java/JVM DNS caches have their own TTLs and behavior.
- Removing an IP from DNS does not immediately drop existing open TCP connections.
- A resolver cannot fix authentication errors, wrong vhosts, missing queues, or queues without quorum.
- With frequently changing addresses, test DNS TTL, client refresh behavior, long-lived connections, and monitoring.

## 7. Option 2: Using a TCP Load Balancer in Front of the Cluster

A **TCP load balancer (L4)** accepts application connections and forwards each to a backend node currently deemed healthy:

```mermaid
flowchart LR
    APP["Spring Boot application"] -->|"amqps://rabbitmq.internal:5671"| LB{{"TCP load balancer"}}
    LB -->|"connection #1"| A["rabbit-a:5671"]
    LB -. "next new connection" .-> B["rabbit-b:5671"]
    LB -. "another new connection" .-> C["rabbit-c:5671"]
    A <-->|"cluster routing"| B
    B <-->|"cluster routing"| C
```

Clients only know a stable hostname such as `rabbitmq.internal.example`. When a backend node is taken out for maintenance, the LB stops sending **new connections** to it. The LB cannot transparently move a **live TCP connection** to another backend while preserving AMQP channel/consumer state; when the old backend dies, the client connection drops or times out and **the client must still reconnect**.

In AMQP 0-9-1, client connections are normally **long-lived**; this is not HTTP request/response where a load balancer picks a fresh backend on every request.

### 7.1. What an LB Solves vs. What It Does Not

| What an LB can do | What an LB does **NOT** automatically do |
| --- | --- |
| Provide a stable hostname/address as node lists change | Replicate queue data or elect a quorum leader |
| Distribute **new TCP connections** across healthy backends | Load-balance **individual messages** across nodes |
| Decouple client network endpoints from internal node IPs | Guarantee RabbitMQ queues on the picked node are available |
| Health-check and stop routing new connections to failed nodes | Replay messages or rerun consumer logic after connection reset |
| Drain backends prior to planned upgrades | Preserve channels/transactions/ACKs from a dead connection |
| Restrict direct node access from app subnets | Replace TLS, AMQP credentials, and network ACLs |

If HAProxy/NLB itself is a **single point of failure**, a three-node RabbitMQ cluster still appears "down" to clients if the LB dies. Design LB infrastructure for high availability too: multi-zone managed LB, HA proxy pairs, or DNS failover with reasonable convergence. Never move a SPOF from broker nodes to the proxy.

## 8. HAProxy Example for AMQP TLS Passthrough

Illustrative HAProxy configuration when **all three RabbitMQ nodes expose an AMQP TLS listener on 5671**:

```haproxy
global
    maxconn 4096

defaults
    mode tcp
    timeout connect 5s
    timeout client  1h
    timeout server  1h

frontend rabbitmq_amqps
    bind 10.20.0.20:5671
    mode tcp
    default_backend rabbitmq_nodes

backend rabbitmq_nodes
    mode tcp
    balance leastconn
    option tcp-check
    server rabbit_a 10.20.0.11:5671 check inter 3s fall 2 rise 2
    server rabbit_b 10.20.0.12:5671 check inter 3s fall 2 rise 2
    server rabbit_c 10.20.0.13:5671 check inter 3s fall 2 rise 2
```

This is a **hypothetical infrastructure template**: internal IPs, certificates, timeouts, and `maxconn` limits must match reality. `mode tcp` is mandatory for AMQP: **never** route AMQP traffic through a standard HTTP reverse proxy expecting HTTP headers/paths.

With **TLS passthrough**, HAProxy does not decrypt AMQP payloads. Backend RabbitMQ nodes must present a trusted certificate matching **the hostname verified by clients** (e.g., `rabbitmq.internal.example`), or carry an appropriate SAN for that endpoint. If each node only holds a cert for `rabbit-a.internal.example`, clients connecting to the LB's DNS name may fail hostname verification.

**TCP health checks** only prove the backend accepts TCP connections on the checked port. They do not verify that a quorum queue holds a majority of replicas, messages route properly, vhosts/credentials are valid, or the broker is free of flow control. You can add RabbitMQ-aware checks (with dedicated minimal credentials), while keeping **LB readiness** distinct from end-to-end business probes.

**Idle timeout:** Broker and clients maintain long-lived connections. If an LB closes "idle" TCP connections too aggressively, consumers constantly disconnect/reconnect even on healthy nodes. The `1h` value here merely illustrates a long TCP timeout; tune it consistently with heartbeats and your LB provider's limits.

### 8.1. TLS Termination Instead of Passthrough?

If the LB terminates TLS:

```text
Client --TLS--> LB --(plain TCP or TLS)--> RabbitMQ
```

Explicitly assess the trust level of the LB–RabbitMQ hop. For sensitive data, **re-encrypt to the backend** or use TLS passthrough rather than assuming client–LB TLS protects all hops. If enabling PROXY protocol to preserve source IPs, RabbitMQ and the LB must enable it **in sync**; enabling it on only one side breaks AMQP handshakes.

## 9. Heartbeats, TCP Keepalive, and LB Timeouts

RabbitMQ uses **AMQP heartbeats** to detect dead peers when TCP does not explicitly signal closure. Heartbeat frames are typically sent at roughly half the negotiated heartbeat timeout, and normal AMQP traffic also satisfies liveness.

Example:

```yaml
spring:
  rabbitmq:
    requested-heartbeat: 30s
    connection-timeout: 5s
```

30 seconds is a practical starting point, not a universal requirement. With a 30-second negotiated heartbeat timeout, heartbeat traffic occurs roughly every 15 seconds. The LB's idle timeout should exceed the valid quiet window of a connection.

Distinguish:

- **Connection timeout:** how long a single TCP connection open attempt can wait.
- **Heartbeat timeout:** detects silently dead connections where the peer stopped responding.
- **LB idle timeout:** LB proactively closes connections lacking traffic for the configured period.
- **Consumer recovery interval/backoff:** how long the Spring listener container waits before retrying.
- **Publish timeout/confirm timeout:** how long the app awaits broker confirmation; can be ambiguous during network faults.

**Avoid overly short heartbeats** across jittery networks, GC pauses, or high latency: false positives trigger reconnect storms. Conversely, disabling heartbeats without adequate TCP keepalives delays dead-connection detection significantly. Monitor logs/metrics when tuning.

An LB may spot a dead backend faster than heartbeats, yet **the client on the severed connection still needs recovery logic to open a new connection**. The LB updating its backend pool does not revive an existing broken AMQP connection.

## 10. DNS, Round-Robin, and Service Discovery

If a cluster exposes a hostname `rabbitmq.internal.example` returning multiple backend IPs, clients can pick one via DNS resolution. This simple balancing method has limits:

| Approach | Pros | Limitations |
| --- | --- | --- |
| Explicit client hostname list | Simple, proactive backup selection | Cluster membership changes require config updates |
| Multi-record DNS A/AAAA | Stable logical endpoint, swappable IPs | TTL/JVM caching and stale records can slow failover |
| TCP load balancer | Health checks, centralized backend ops | Extra hop, extra failure tier, LB can saturate |
| Multi-address with **two independent LBs** | Redundancy for both LB and backends | Two-layer config; must never route to different clusters |
| Service discovery / `AddressResolver` | Fits dynamic node changes | Must implement/test resolver and failure handling |

**Short DNS TTLs do not force a running Java process to switch IPs immediately**: JVM/OS caches apply, open connections retain their old IP, and clients re-resolve only when establishing a new connection or invoking the resolver. Nor does DNS round-robin check quorum queue health.

**Combined architecture example:** Spring Boot configures `lb-zone-a.internal:5671,lb-zone-b.internal:5671`; two independent LBs route to healthy nodes of the same cluster in different zones with failover. If one LB is unavailable, clients have an alternative. Verify both LBs never send clients to **two separate data clusters**.

## 11. Connecting to Another Node Adds an Internal Hop

RabbitMQ can accept AMQP on node A while queue `orders.qq`'s leader lives on node C. Requests then traverse the internal cluster network.

```mermaid
flowchart LR
    P["Producer"] --> A["Node A — AMQP ingress"]
    A -->|"internal cluster"| C["Node C — quorum leader"]
    C --> B["Node B — quorum follower"]
    C --> D["Node D — quorum follower"]
```

Connecting to a node that does not host the leader **is not inherently wrong**. RabbitMQ is designed so clients can use the cluster via any node. Under heavy workloads, however, extra network hops can add latency or inter-node traffic.

Advanced Spring AMQP options allow connection routing by queue locality (for example, `LocalizedQueueConnectionFactory`, which queries the Management API to locate queues). This optimization comes with trade-offs:

- Requires Management API access and credentials, adding a dependency on the management plane.
- Leaders can move after failover, so cached locations cannot be treated as permanent.
- Some listener container/connection routing options impose limits on queues per listener.
- Leader-affinity optimization **does not** eliminate HA, publisher confirm, or idempotency requirements.

**Recommendation:** get failover and data safety right first, then measure intra-cluster traffic/latency to decide whether queue locality is warranted. Never hardcode consumers to a fixed leader node.

## 12. Relationship Between Client Failover and Quorum Queues

Consider a three-replica quorum queue with its initial leader on node A and followers on B and C.

| Incident | Can client open TCP to B/C? | Can quorum queue process? | Why? |
| --- | --- | --- | --- |
| A, B, C all healthy | Yes | Yes | All replicas active |
| A dies, B and C stay up, new leader elected | Yes | Normally yes after failover | 2/3 majority remains active |
| A and B die, only C stays up | Can still open TCP to C | **Cannot** continue operations needing quorum | Lost replica majority |
| Network drop from app to A while cluster is healthy | Can open B/C | Yes if client reconnects and queue is healthy | Client-side network issue |
| LB accepts TCP while leader election is running | Yes | Temporarily maybe not | TCP health check does not inspect queue state |

Numbers illustrate a 3-replica quorum queue; majority thresholds shift with other group sizes. Classic queues follow separate availability rules: surviving nodes cannot necessarily access a classic queue whose data lived on the dead node.

**Quorum answers "does the broker side have enough replicas to operate?"**; multi-address/LB answers "does the client still have a path to reach the broker?". Both are necessary, yet **insufficient** to guarantee end-to-end exactly-once processing.

## 13. Failover Does Not Automatically Replay Messages That Lost Confirms

A producer sends event `evt-42` over connection A:

```mermaid
sequenceDiagram
    participant P as Order producer
    participant A as RabbitMQ node A
    participant B as RabbitMQ node B
    participant C as Consumer
    P->>A: basic.publish(evt-42)
    A--xP: publisher confirm never arrives due to dropped connection
    Note over P: Unclear whether broker accepted the message
    P->>B: reconnect
    P->>B: retry evt-42 with the same eventId
    B->>C: one or more deliveries of evt-42
    Note over C: Must be idempotent by eventId
```

After connection loss, the publisher can enter an **ambiguous state**:

- The message might never have reached the broker.
- The message might have been accepted by the broker while the **publisher confirm was lost**.
- Upon retry, the message may be stored **twice**, causing duplicate consumer deliveries.

Hence you need:

1. **Publisher confirms:** verify broker acceptance of publishes rather than merely checking that `convertAndSend` didn't throw.
2. **Mandatory + returns:** if an exchange fails to route to any target queue, the broker may emit `basic.return`; confirm ACK can still fire.
3. **Stable event ID:** retries of the same event keep the exact same business identifier.
4. **Idempotent consumer:** unique constraint/inbox keyed by `eventId` in the same transaction as the business effect.
5. **Transactional outbox** (where needed): preserve events awaiting publish when DB commits while broker is unreachable.
6. **Bounded backoff + jitter:** avoid hundreds of instances retrying in lockstep into a reconnect storm.

**Never** use "multi-node + LB" as an excuse to drop publisher confirms. A live connection does not prove messages routed and persisted safely.

## 14. Consumer Redelivery and ACK After Node Failover

A consumer receives an event, commits its database, and loses the connection before the broker receives `basic.ack`:

```text
T0: Consumer on node A receives delivery eventId=evt-42.
T1: DB write succeeds.
T2: Connection A breaks before broker reliably receives ACK.
T3: Spring listener container creates a new consumer on node B.
T4: Event may be redelivered because the prior delivery was unacked.
T5: Consumer checks eventId, skips the already-committed side effect,
    then returns cleanly to ACK the new delivery.
```

Key notes:

- Delivery tags are **channel-scoped**. An old tag has no validity on a new channel.
- Spring's `AcknowledgeMode.AUTO` ACKs when the listener returns cleanly; it does not replace idempotency.
- `AcknowledgeMode.MANUAL` requires ACKing/NACKing on **the current channel**.
- Node failover can produce **redeliveries**; that does not mean RabbitMQ "sent wrong data."
- If quorum is lost, consumers still cannot make progress even after opening a TCP connection to a surviving node.

Connection/consumer recovery provides **liveness**, while preventing duplicate business effects provides **correctness**.

## 15. Comparing Four Common Architectures

| Option | Client-side config | Pros | Risks / caveats |
| --- | --- | --- | --- |
| Single fixed node | `host=rabbit-a` | Simple | Node A is a connection SPOF |
| Direct multi-node list | `addresses=a,b,c` | No LB needed; client picks endpoint | Stale lists; needs config updates/service discovery |
| Single TCP LB | `host=rabbitmq.internal` | Stable endpoint, health checks, connection spread | LB becomes SPOF if not HA; timeouts and checks must be tuned |
| Two LBs + multi-address client | `addresses=lb-a,lb-b` | Redundancy across both LB and backend layers | Higher ops/observability cost; must route to same cluster |

**Choose per requirements:** When a highly available managed private LB and centralized operations exist, a single LB endpoint is often simplest. With few nodes and clients supporting address lists well, direct multi-address avoids an extra proxy hop. For stringent SLAs, combine approaches only after defining failure domains and test plans.

For **Kubernetes**: a TCP Service fronting RabbitMQ pods provides a stable application endpoint, though Service routing/readiness must separate client traffic from cluster peer discovery. A StatefulSet headless Service mainly serves node identity/peer discovery; it is **not automatically a sufficient load-balancing endpoint** for every client type. Never rely purely on TCP readiness if the application requires specific queue health guarantees.

## 16. System Observability to Isolate Failures

| Signal | What does it reflect? | When to alert |
| --- | --- | --- |
| Connections by node | TCP connection spread across A/B/C | All connections unexpectedly piling onto one node |
| Connect attempts / reconnects | Node/LB reachability and network stability | Continuous reconnects despite healthy nodes |
| Heartbeat misses / socket resets | Severed connections or unresponsive peers | LB idle timeout, network flapping |
| LB backend health | Nodes seen as reachable by LB | TCP healthy while app/queue errors persist |
| LB connection count/throughput | Proxy bottlenecks | Bandwidth or connection limits approached |
| Cluster membership / net splits | Whether nodes see each other | Node drops out of cluster, partitions |
| Quorum leader/reports/replica health | Whether queues have leaders and replicas | Missing quorum, prolonged leader elections |
| Queue ready/unacked | Backlogs and in-flight work | Backlog climbing after failover |
| Publisher confirm latency/nacks | Slow or failing broker publishes | Confirm timeouts during reconnects/elections |
| Consumer count / redelivered | Listener recovery and duplicate rate | Consumers missing, sudden redelivery spikes |
| Connection names / client properties | Identifying app instances and targets | Difficulty isolating which service is failing |

An **open connection count** metric alone never proves **message processing** recovered. Run an end-to-end probe on a dedicated test queue: publish event with unique ID → broker confirm → consumer receive → business commit → ACK/success metric.

### 16.1. Inspection Commands on a Test Cluster

```bash
rabbitmqctl cluster_status
rabbitmq-diagnostics -s listeners
rabbitmqctl list_connections name user vhost peer_host state
rabbitmqctl list_queues name type messages_ready messages_unacknowledged consumers
```

Depending on RabbitMQ version and permissions, `list_queues` columns may vary; check your version's CLI help. These commands require admin privileges on nodes—never run them using runtime publisher credentials.

## 17. Repeatable Failover Test Scenarios

Execute on a **real three-node test cluster**, never three standalone brokers; if testing with an LB, use a dedicated test LB. Never stop nodes or alter firewalls in environments shared with other users.

### Scenario A — Initial Connect When First Node Is Dead

1. Confirm nodes B and C belong to the same cluster as A and required vhosts/queues exist.
2. Configure client `addresses=A,B,C` with `address-shuffle-mode=none` for deterministic order.
3. Stop node A **on the test cluster** before starting the client; verify the client connects to B or C.
4. Send a test event, await publisher confirm, and consume/ACK from the test queue.
5. Record chosen node, connect latency, and failed attempts.

**Pass:** client connects to a surviving node and the full messaging flow works, not merely TCP.

### Scenario B — Losing a Node While Consuming

1. Use a three-replica quorum queue on the test cluster; verify leader and replica count.
2. Start the Spring listener; track consumer count and processed messages.
3. Stop the node holding the client's TCP connection; do not kill two nodes simultaneously.
4. Observe connection error, listener recovery, new connection to a surviving node, and consumer re-registration.
5. Send additional events and reconcile counts by `eventId`.

**Pass:** listener recovers without restarting the application; redelivery after connection loss is clearly explained.

### Scenario C — LB Backend Health and Live Connections

1. Connect Spring to the test LB and identify the actual backend (A).
2. Mark A unhealthy for **new connections** in the LB without closing existing sockets.
3. Observe that the live connection can **keep routing to A**; the LB does not move it to B.
4. Intentionally close the test connection or stop A per approved steps; watch Spring reconnect via the LB to B/C.
5. Verify consumer/publisher confirms after reconnect.

**Pass:** distinguish backend draining from live TCP migration without expecting the LB to migrate channels.

### Scenario D — Losing a Single LB

1. Use a single-LB test setup.
2. Stop the LB while keeping all three RabbitMQ nodes healthy.
3. Observe the app loses its endpoint despite a healthy cluster.
4. Restore the LB or fall back to a configured secondary LB; observe reconnect.

**Pass:** demonstrate LB single point of failure and HA mitigation.

### Scenario E — Losing Quorum Queue Majority

1. In a test cluster with a three-replica quorum queue, confirm normal baseline operation.
2. Simulate two replicas down **only when authorized with a recovery plan ready**.
3. Connect to the surviving node; observe TCP/AMQP can still open while queue operations stall for lack of quorum.
4. Restore nodes/replicas; verify leader, confirms, and queue health.

**Pass:** avoid equating "client connected" with "quorum queue available."

### Scenario F — Lost Publisher Confirm

1. Use a test event with a fixed `eventId`.
2. Inject a network fault during publish/confirm without impacting production.
3. Record the publisher's ambiguous state rather than assuming "not sent."
4. Retry safely keeping the same `eventId` and verify consumer idempotency.
5. Compare publish attempts, queue deliveries, and actual business side effects.

**Pass:** show that publisher confirms + idempotency/outbox are required to prevent duplicates and data loss.

### Scenario G — Testing Heartbeats vs. LB Idle Timeout

1. On the test LB, intentionally configure an overly short idle timeout.
2. Leave a consumer idle (no deliveries) while AMQP heartbeats remain enabled.
3. Observe connection resets or heartbeat behavior accordingly.
4. Increase the LB idle timeout sensibly and compare reconnect counts.

**Pass:** accurately distinguish proxy idle timeouts from AMQP connection timeouts and heartbeats.

## 18. Common Mistakes and How to Fix Them

| Anti-pattern | Why it is wrong | Recommendation |
| --- | --- | --- |
| Listing three standalone brokers in `addresses` | No shared queue state; failover corrupts consistency | Point only to nodes of the **same cluster** |
| Thinking `addresses=A,B,C` keeps three connections open | Each connection picks one endpoint; `CachingConnectionFactory` shares one by default | Measure physical connections and know cache mode |
| Thinking an LB migrates live TCP sessions to new nodes | Cannot preserve AMQP channels when a backend dies | Design reconnect/recovery |
| Opening a new connection per publish to "load balance" | Expensive TCP/TLS handshakes and broker overhead | Use long-lived connections/channels with proper pooling/caching |
| Putting an HTTP LB in front of AMQP | AMQP 0-9-1 is not HTTP | Use TCP/L4 LB or supported AMQP-aware proxies |
| Using TCP health checks instead of quorum checks | TCP listeners stay up even when queues lack majority | End-to-end probes + quorum metrics |
| Single LB serving all apps | LB becomes SPOF | HA LB / secondary endpoints |
| Putting node A first on every client without shuffling | Node A gets overloaded with connections | `address-shuffle-mode=random` or an LB |
| Disabling heartbeats with a short LB idle timeout | Silent dead connections or frequent resets | Align heartbeat/keepalive/idle timeouts |
| Enabling raw Java client auto-recovery under Spring | Two layers fighting over connection/consumer recovery | Let Spring manage recovery |
| Retrying arbitrary publishes upon reconnecting | Pre-outage confirms may already have succeeded | Stable event IDs, confirms, outbox |
| Skipping publisher confirms because queues are quorum | Producer has no confirmation of broker acceptance | Separate durability from connection HA |
| Hardcoding queue leader IPs to optimize hops | Leader failover breaks routing | Prioritize failover; optimize affinity only via supported APIs |
| Monitoring only connection counts | Does not prove queues/consumers are processing | End-to-end business probes |

## 19. Production Rollout Checklist

1. **Define requirements:** acceptable disconnect duration, recovery latency, RPO/RTO for messages, and ACK/confirm strategy.
2. **Verify the cluster:** endpoints belong to the same cluster with matching vhosts, permissions, TLS, queue types, and quorum sizes.
3. **Choose topology:** direct multi-address, HA TCP LB, or combined. Inventory node/zone/LB/DNS failure domains.
4. **Pick address ordering:** explicit `random` or `none`; never rely on ambiguous cross-version defaults.
5. **Tune timeouts:** connection timeout, heartbeat, LB idle timeout, consumer recovery interval, publish confirm timeout, and backoff with jitter.
6. **Secure endpoints:** AMQP TLS with strict hostname verification/SANs; never expose Erlang distribution/Management APIs publicly just for LB checks.
7. **Prepare readiness/health checks:** TCP checks for LBs if needed, plus queue/quorum metrics and end-to-end probes; never force LBs to route all traffic solely to queue leaders.
8. **Run drills:** single-node stop, LB loss, DNS changes, asymmetric network faults, and quorum loss on a test cluster; verify recovery.
9. **Validate correctness:** publisher confirms, returns, duplicates, redeliveries, business idempotency, and outbox.
10. **Monitor and prepare rollback:** watch per-node connection spread, queue availability, backlogs, reconnect rates, and SLOs; keep a path back to prior config.

### 19.1. Frequent Architecture Review Questions

**Must clients connect directly to the quorum queue leader's node?** Not required for AMQP 0-9-1. RabbitMQ routes across cluster nodes; optimizing affinity is only worth considering once measurements show intra-cluster hops cause real bottlenecks.

**Should a load balancer route individual messages?** No. With AMQP, one long-lived TCP connection carries multiple channels; LBs balance **new connections**. Message distribution belongs to exchanges, queues, and RabbitMQ competing consumers.

**Can you combine `addresses` and LBs?** Yes: list two independent LBs as two endpoints. Both LBs must front **the same cluster**, and weigh the added cost/complexity; two layers are not mandatory by default.

**Does adding a new node automatically rebalance existing TCP connections?** No. Clients/LBs can send **new connections** to the new node; existing connections stay on their current backend. Rebalancing existing sessions requires controlled lifecycle/draining.

**Does a healthy LB guarantee queues accept publishes?** No. TCP health is liveness at one layer; a queue might still lack quorum, hit policy limits, lack bindings, or reject unauthorized accounts.

## 20. Self-Check Questions

1. When `CachingConnectionFactory` has `addresses=A,B,C`, does one `convertAndSend` create three message copies?
2. Why isn't a three-node cluster enough for app HA if only `host=A` is configured?
3. What happens when three standalone brokers are placed in `addresses`?
4. How can `address-shuffle-mode=none` create hotspots?
5. Do `RANDOM` and `INORDER` apply per connection creation or per message publish?
6. Why doesn't `CachingConnectionFactory` keep three TCP connections open simultaneously by default?
7. Are initial `newConnection(...)` failures in the raw Java client recovered the same way as drops on an established connection?
8. Why shouldn't raw Java client auto-recovery be enabled beneath Spring AMQP?
9. Why can't an L4 load balancer migrate an open TCP connection from node A to B while keeping consumers intact?
10. Why does the TCP load balancer itself need HA?
11. What distinguishes heartbeat timeout, connection timeout, and LB idle timeout?
12. With TLS passthrough, which hostname must the certificate match for client verification?
13. Why don't TCP health checks prove a quorum queue is healthy?
14. When only one replica of a three-replica quorum queue remains alive, why can clients connect via TCP while publishes still fail/time out?
15. What can happen if a publisher loses connection after the broker receives a publish but before confirm arrives?
16. Why might a consumer redeliver an event after failover despite committing to the DB?
17. Does multi-A DNS automatically move existing connections when an IP leaves DNS?
18. Why can pinning all consumers to a fixed queue leader backfire after failover?
19. Is connection count per node enough to prove end-to-end service health?
20. When do you choose direct multi-address vs. an HA TCP LB?
21. What test proves an LB routes only **new connections** to healthy backends?
22. Which components must work together to guarantee at-least-once + idempotency during node loss?

## References

- [RabbitMQ — Clustering Guide: Connecting Clients to Clusters](https://www.rabbitmq.com/docs/clustering)
- [RabbitMQ — Networking: Proxies and Load Balancers](https://www.rabbitmq.com/docs/networking)
- [RabbitMQ — Java Client API Guide: Lists of Endpoints and Automatic Recovery](https://www.rabbitmq.com/client-libraries/java-api-guide)
- [RabbitMQ — Heartbeats and TCP Keepalives](https://www.rabbitmq.com/docs/heartbeats)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — TLS Support](https://www.rabbitmq.com/docs/ssl)
- [Spring AMQP — Connection and Resource Management / Connecting to a Cluster](https://docs.spring.io/spring-amqp/reference/amqp/connections.html)
- [Spring Boot — RabbitMQ AMQP Configuration](https://docs.spring.io/spring-boot/reference/messaging/amqp.html)
- [Spring Boot — Common Application Properties (address-shuffle-mode)](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/)
