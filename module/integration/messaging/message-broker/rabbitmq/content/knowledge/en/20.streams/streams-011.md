# Connecting to Stream Replicas and Topology Discovery

## Objectives

After this lesson, you will be able to:

1. Distinguish **leader**, **follower/replica**, **seed node**, and **topology** in a RabbitMQ Stream.
2. Explain how the RabbitMQ Stream Protocol uses the `metadata` command to locate the right nodes for publishers and consumers.
3. Configure the Java Stream Client to connect to multiple nodes, prefer reading from replicas, and recover automatically when leaders or replicas change.
4. Troubleshoot `advertised_host`/`advertised_port` issues in Docker, Kubernetes, private networks, TLS, and load balancers.
5. Inspect real replication status and recognize quorum loss, unavailable replicas, or data expired past retention.

The **Streams** chapter belongs to the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module: building asynchronous messaging systems with RabbitMQ, combining exchange–queue–binding–routing, producer confirms, consumer acknowledgements, retries, and cluster operations. This lesson focuses on **how Stream Protocol connections traverse a cluster**; connecting directly to nodes holding the data strongly impacts throughput and resilience.

## 1. A Stream Has a Leader and Replicas

A RabbitMQ Stream is a durable append-only log. For a replicated stream, the broker maintains one **leader** and **followers** (replicas) on selected nodes. The term `replica` sometimes includes the leader as a stream "member"; in this lesson, **reading from a replica** means preferring a **follower**, whereas a **stream member** can be either the leader or a follower.

Illustrative three-node cluster example:

| Node | Member of stream `orders.events`? | Current Role |
| --- | --- | --- |
| `rmq-a.internal` | Yes | Follower |
| `rmq-b.internal` | Yes | Leader |
| `rmq-c.internal` | Yes | Follower |

~~~mermaid
flowchart LR
    P["Order Service<br/>Producer"] -->|writes to leader| B["rmq-b<br/>LEADER"]
    B -->|replicates| A["rmq-a<br/>FOLLOWER"]
    B -->|replicates| C["rmq-c<br/>FOLLOWER"]
    A -->|reads| R1["Analytics Consumer"]
    C -->|reads| R2["Audit Consumer"]
    subgraph cluster["RabbitMQ cluster: orders.events"]
        A
        B
        C
    end
~~~

Rules:

- **Writes:** only the leader performs authoritative appends to the stream. A producer connecting to another node can still be forwarded internally to the leader, at the cost of an extra network hop.
- **Reads over Stream Protocol:** the node serving a consumer directly must host **a member** of that stream. Reading from a follower typically offloads the leader. If no follower is available, the client can read from the leader.
- **Replicas are not consumer groups:** two consumers reading from two different followers still maintain independent offsets and can replay the same events. Data retention/deletion follows **retention**, regardless of whether consumers finished reading.
- **Replication factor** sets the number of stream members; it is not "number of consumers", "number of partitions", or "extra copies beyond the leader". For instance, a three-member stream usually consists of one leader and two followers.

In a five-node cluster, a three-member stream resides on **three chosen nodes**, not necessarily all five. Thus, any cluster node address can act as an **entry point for topology discovery**, yet it is not automatically a valid endpoint for a stream consumer to receive data directly.

### Why Prefer Reading From a Follower?

The RabbitMQ Stream Protocol can stream chunks directly from files on a stream-member node to the consumer's socket (`sendfile` optimization). If a consumer connects to a node without a stream copy, that node lacks local data to serve directly. If all consumers hit the leader, read load competes with writes and replication.

Example e-commerce workload: `orders.events` receives continuous events; the dashboard service can read from `rmq-a`, the audit service from `rmq-c`, while `rmq-b` focuses on writes. This reduces forwarding traffic and avoids concentrating all I/O on the leader. This is an **optimization preference**, not a promise that consumers stay on followers at every instant.

## 2. Topology Discovery via the `metadata` Command

The Stream Protocol provides a `metadata` command to query the leader and replica locations for **one or more streams**. Typical client library flow:

1. The application has one or more **seed endpoints**, e.g., `rmq-a.internal:5552`, `rmq-b.internal:5552`, and `rmq-c.internal:5552`.
2. The client connects to a seed node and authenticates to the vhost.
3. The client sends a `metadata` request for `orders.events`.
4. The broker returns the host/port addresses of the leader and replicas for that stream.
5. The library picks the right endpoint: **the leader for publishers**; preferring **a follower for consumers**, or the leader when needed.
6. When topology changes, the library handles disconnects/member moves, re-queries metadata, and opens or reuses appropriate connections.

~~~mermaid
sequenceDiagram
    participant C as Stream Java Client
    participant S as Seed node rmq-a
    participant L as rmq-b (leader)
    participant F as rmq-c (follower)
    C->>S: Connect Stream Protocol :5552
    C->>S: metadata("orders.events")
    S-->>C: leader=rmq-b; replicas=rmq-a,rmq-c
    C->>L: Open publisher connection
    C->>F: Open consumer connection
    L-->>F: Stream replication
    F-->>C: Deliver chunks (read)
~~~

Simplified **illustrative** metadata structure:

~~~text
stream: orders.events
leader:   rmq-b.internal:5552
replicas: [rmq-a.internal:5552, rmq-c.internal:5552]
~~~

This is **not** JSON or the official wire format of `metadata`. Applications normally use the Java Stream Client's `Environment`; the library performs discovery and node selection automatically. Never reinvent the protocol or hard-code leader/follower tables in business code.

| Concept | Meaning |
| --- | --- |
| Seed endpoint | Initial address for opening discovery connections; does not have to host the stream or be the leader. |
| Metadata endpoint | Node host and port returned for a stream's topology at query time. |
| Leader | Member accepting writes; can change after an election. |
| Follower | Other member holding replicated data and able to serve consumers. |
| Locator connection | Connection used by the Java Stream Client for infrastructure tasks such as fetching metadata. |
| Data connection | Connection dedicated to a publisher or consumer to the chosen node. |

**Important boundary:** metadata is a **point-in-time snapshot of topology**, not a permanent directory. Never cache it indefinitely or assume the leader always stays on one node.

### Difference From AMQP 0-9-1

With AMQP 0-9-1, applications work through queues/exchanges and the broker routes internally; it does not use Stream Protocol `metadata` discovery in this way. This lesson covers **connection paths for clients using the RabbitMQ Stream Protocol**, even though both protocols can access the same RabbitMQ Stream. Do not extrapolate from opening a single AMQP TCP connection for all queues to how native stream reading works in a cluster.

## 3. Java Stream Client: Multi-Node Connections and Replica Selection

### Prerequisites Before Running

- A RabbitMQ cluster of at least three nodes, with `rabbitmq_stream` enabled and the Stream Protocol listener ready (default TCP port `5552`).
- Stream `orders.events.lab` declared and verified to have members on three nodes. You can create the test stream via the Management UI with type `stream` and proper replication settings, or via AMQP 0-9-1 with `x-queue-type=stream` and `x-initial-cluster-size=3` **at declaration time** (cannot be applied retroactively to an existing stream).
- DNS names `rmq-a.internal`, `rmq-b.internal`, `rmq-c.internal` resolve **from the application machine**, and the ports returned by metadata are reachable.
- Java 17+ and a `com.rabbitmq:stream-client` dependency compatible with the broker. API examples below follow Java Stream Client 1.x; `amqp-client` is not needed for native connections.
- An application user with permissions on the vhost and read/write permissions on the stream. Supply passwords via environment variables; never hard-code real passwords.

### Java Example: Producer and Consumer Sharing One `Environment`

Create `StreamTopologyDemo.java`. The program uses **three seed URIs** and a unique event ID so the consumer verifies it reads the message from this run. The stream must exist beforehand.

~~~java
import com.rabbitmq.stream.Consumer;
import com.rabbitmq.stream.Environment;
import com.rabbitmq.stream.OffsetSpecification;
import com.rabbitmq.stream.Producer;

import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public class StreamTopologyDemo {
    public static void main(String[] args) throws Exception {
        String stream = args.length > 0 ? args[0] : "orders.events.lab";

        String username = System.getenv("RMQ_USER");
        String password = System.getenv("RMQ_PASSWORD");
        if (username == null || password == null) {
            throw new IllegalArgumentException(
                "Missing environment variables RMQ_USER / RMQ_PASSWORD");
        }

        // Seed nodes: metadata entry points, NOT a hard-coded
        // list of leaders/followers.
        List<String> seeds = List.of(
            "rabbitmq-stream://rmq-a.internal:5552/%2f",
            "rabbitmq-stream://rmq-b.internal:5552/%2f",
            "rabbitmq-stream://rmq-c.internal:5552/%2f"
        );

        try (Environment environment = Environment.builder()
                .uris(seeds)
                .username(username)
                .password(password)
                .build()) {

            String eventId = "OrderCreated:" + UUID.randomUUID();
            CountDownLatch received = new CountDownLatch(1);
            CountDownLatch published = new CountDownLatch(1);
            AtomicBoolean publishConfirmed = new AtomicBoolean(false);

            // By default the client discovers topology and prefers a follower to read.
            Consumer consumer = environment.consumerBuilder()
                .stream(stream)
                .offset(OffsetSpecification.first())
                .messageHandler((context, message) -> {
                    String body = new String(
                        message.getBodyAsBinary(), StandardCharsets.UTF_8);
                    if (eventId.equals(body)) {
                        System.out.printf(
                            "Received event=%s offset=%d%n",
                            body, context.offset());
                        received.countDown();
                    }
                })
                .build();

            // By default the client discovers and uses the leader to publish.
            Producer producer = environment.producerBuilder()
                .stream(stream)
                .build();

            try {
                producer.send(
                    producer.messageBuilder()
                        .addData(eventId.getBytes(StandardCharsets.UTF_8))
                        .build(),
                    confirmation -> {
                        publishConfirmed.set(confirmation.isConfirmed());
                        published.countDown();
                    }
                );

                if (!published.await(20, TimeUnit.SECONDS)
                        || !publishConfirmed.get()) {
                    throw new IllegalStateException(
                        "Broker did not confirm the published message");
                }
                if (!received.await(20, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Consumer did not read this run's event in time");
                }
            } finally {
                producer.close();
                consumer.close();
            }
        }
    }
}
~~~

**Explanation:**

- `.uris(seeds)` gives the library multiple discovery entry options. It **does not** force the producer to send to the first seed URI, nor does it force the consumer to read only from that node.
- When building `Producer`/`Consumer`, the library queries topology and opens the appropriate connections. `forceLeaderForProducers` is enabled by default; consumers prefer followers yet can fall back to the leader.
- `OffsetSpecification.first()` supports this lab by reading from the earliest **still-retained** data; the code filters by `eventId` to ignore older messages. In large streams, use offset tracking or `next()` as needed instead of replaying from the beginning on every startup.
- `publishConfirmed` is the publisher confirm indicating the broker received/persisted the data; it is **distinct from** the `received` signal indicating the consumer callback read an event. The two are not a single end-to-end transaction.
- The program intentionally **does not print a node name** on the `Received` line: the message handler is not an API for guessing which TCP node is connected. To confirm which follower a consumer reads from, inspect connections in the Management UI, metrics, logs, and broker topology commands.
- The library handles connection recovery and topology updates, while the application still owns idempotency, offsets/checkpoints, timeouts, and clean shutdown for real workloads.

### When to Use `forceReplicaForConsumers(true)`?

The Java Stream Client normally **prefers followers** yet allows reading from the leader if no follower is available. If an application has many consumers and wants to reduce read load on the leader in a cluster with healthy followers, you can configure:

~~~java
Environment environment = Environment.builder()
    .uris(seeds)
    .username(username)
    .password(password)
    .forceReplicaForConsumers(true)
    .build();
~~~

This flag makes the client **try harder to find a follower before falling back**, which may slightly slow consumer creation or recovery. Depending on the library version, the client retries finding a replica several times before still potentially using the leader; it is **not an absolute permanent ban on using the leader**. Do not enable this flag on a **single-node** cluster where a stream has only a leader. Enable it only when read load and I/O distribution genuinely require it.

### Do Not Assume All Streams Share the Same Node

For example, `orders.events` might have its leader on `rmq-b`, while `payments.events` has its leader on `rmq-a`. A single Java `Environment` can create multiple producers/consumers; **each stream requires its own metadata lookup**. Pointing the first seed URI at `rmq-a` does not mean every stream writes to `rmq-a`.

## 4. Addresses Returned by the Broker: `advertised_host` and `advertised_port`

In a Docker or Kubernetes cluster, the application may reach a seed node yet **fail to connect to the target node** returned in metadata. This is the single most common bug when code runs fine locally and fails in real environments.

### Failure Example

- Outside containers, the application reaches `stream-entry.example.net:5552`.
- The broker returns follower `rabbit@rabbitmq-2` as host `rabbitmq-2` and port `5552`.
- The application host cannot resolve `rabbitmq-2` because it is an internal Docker network name.
- Metadata succeeded, yet the direct read connection to the follower fails with `UnknownHostException` or `ConnectException`.

By default, brokers advertise a hostname derived from the node name. **A valid cluster-internal node name is not necessarily reachable from clients.** To fix direct client-to-node connectivity, configure each node's `rabbitmq.conf`:

~~~ini
# Example config on node rmq-a
stream.listeners.tcp.1 = 5552
stream.advertised_host = rmq-a.example.net
stream.advertised_port = 5552
~~~

Node `rmq-b` must have its **own** host, such as `rmq-b.example.net`; node `rmq-c` must have `rmq-c.example.net`. Verify DNS, firewalls, network policies, and port mappings actually allow the app to reach the advertised metadata values. The broker does not verify on its own whether the advertised hostname is reachable from your clients.

When using TLS, the Stream Plugin supports advertised TLS endpoints (`stream.advertised_tls_host`, `stream.advertised_tls_port`) alongside the TLS listener (commonly port `5551`). Certificates must be valid for the hostname the client connects to after discovery:

~~~ini
# Illustration when deploying dedicated TLS for Stream Protocol
stream.listeners.ssl.1 = 5551
stream.advertised_tls_host = rmq-a.example.net
stream.advertised_tls_port = 5551
~~~

Java clients use a `rabbitmq-stream+tls` URI scheme and proper trust material. Never disable hostname verification in production to mask metadata/DNS misconfigurations.

### Special Behavior When Testing With `localhost`

The Java Stream Client includes a convenience exception for local development: when the bootstrap host is `localhost`, the username is `guest`, and no custom address resolver is set, the client may **continue using localhost** for subsequent connections. Consequently, a lab on a single local broker can pass even if advertised hostnames are misconfigured. To genuinely test metadata discovery, use production-like addresses, accounts, and networking—or explicitly set `.addressResolver(address -> address)` to preserve discovered addresses verbatim.

## 5. When a Load Balancer Sits in Front of the Cluster

Suppose three nodes are reachable only through a TCP load balancer `stream-gateway.internal:5552`.

**Problem:** the client connects to the load balancer for metadata, then tries to connect to the discovered follower; if it connects directly to that node's hostname, firewalls may block it. Pointing every node's `stream.advertised_host` at the load balancer is a tempting workaround that **does not work well**: the client loses the ability to distinguish real backend nodes and cannot ensure consumers reach a node hosting a stream member.

The Java Stream Client provides `AddressResolver` to control the actual TCP endpoint connected to. With a load balancer, you can route **every connection attempt** through the load balancer while letting the library verify the broker's identity against topology after connecting and retry if it landed on the wrong node:

~~~java
import com.rabbitmq.stream.Address;
import com.rabbitmq.stream.Environment;

Address gateway = new Address("stream-gateway.internal", 5552);

Environment environment = Environment.builder()
    .host(gateway.host())
    .port(gateway.port())
    .username(username)
    .password(password)
    .addressResolver(discoveredNode -> gateway)
    .locatorConnectionCount(3)
    .build();

// From this environment, create Producer/Consumer as in earlier examples.
// Close environment when the application shuts down.
~~~

Here `discoveredNode` still serves **to check whether the connected node matches the target topology**, while `gateway` is the **actual TCP destination**. The library can close connections landing on the wrong node and reconnect via the load balancer until it reaches the right backend.

Operational requirements:

1. The load balancer must distribute TCP connections **across different backend brokers** (e.g., round-robin), not pin every new connection to a single fixed node. Otherwise, the client keeps hitting the wrong node and retrying fruitlessly.
2. Each broker must keep a distinct node identity in metadata so the client can distinguish real backends. **Do not configure every node to advertise the load balancer's hostname.**
3. `.locatorConnectionCount(3)` maintains multiple locator connections to the cluster; a single gateway URI otherwise defaults to fewer locators.
4. Load balancer listeners, firewalls, health checks, and timeouts must support **long-lived** Stream Protocol connections. Verify idle timeouts and TCP keepalive/heartbeats.
5. Check your library version and `forceLeaderForProducers`: by default it seeks the leader for locality. If the app publishes rarely and connection retries are excessive, consider `forceLeaderForProducers(false)`, accepting an extra internal cluster hop.

This load balancer pattern is a **workaround for infrastructures requiring a gateway**. Whenever nodes can expose reachable hostnames/ports directly to applications, configuring proper DNS and `advertised_host` for direct client connections is simpler and more optimal.

## 6. When Leaders Change or Replicas Fail

Topology is dynamic because brokers undergo maintenance, networks blip, or leaders crash. Streams rely on quorum: enough healthy members must remain to form a quorum and operate safely. If a leader is lost while quorum holds, an eligible replica can be elected as the new leader; a returning follower catches up on data. If **quorum is lost**, the stream cannot serve normally until enough members return.

~~~mermaid
flowchart TD
    A["Consumer reading from follower rmq-c"] --> B{"rmq-c disconnected?"}
    B -->|No| C["Continue processing and checkpointing"]
    B -->|Yes| D["Client reconnects and discovers topology"]
    D --> E{"Any stream member available?"}
    E -->|Yes| F["Connect to suitable follower/leader"]
    F --> G["Resume from offset/checkpoint"]
    E -->|No or quorum lost| H["Back off, monitor errors, wait for cluster recovery"]
~~~

Practical behaviors to understand:

- The Java Stream library handles connection recovery, topology refreshes, and consumer re-subscription. `EnvironmentBuilder` exposes backoff policies such as `recoveryBackOffDelayPolicy` and `topologyUpdateBackOffDelayPolicy`.
- Switching to another replica can cause a consumer to **re-receive** some messages prior to its last checkpoint. Offset tracking and idempotent handling govern business correctness; topology recovery **does not mean exactly-once**.
- Producers must monitor publisher confirmations. If a leader changes mid-publish, some messages may go unconfirmed or lose confirmations in transit. Applications need retry policies and duplicate protection (such as producer deduplication or business keys).
- Replayability remains bounded by retention. After a prolonged outage, a consumer cannot ask the broker to recover expired segments merely by switching replicas.
- Do not persist `metadata` snapshots outside the library. For admin/logging needs, re-query topology after major events and compare against actual cluster state.

### Quorum and Replication Factor

| Stream Members | Example Configuration | Availability Notes |
| --- | --- | --- |
| 1 | 1 leader, 0 followers | Nowhere else to read if the sole node fails. |
| 3 | 1 leader + 2 followers | Can continue if one node fails as long as the remaining two form quorum. |
| 5 | 1 leader + 4 followers | Tolerates more member failures at higher storage, I/O, and replication cost. |

Never add or remove replicas inside application reconnect logic. Membership changes are **cluster operational actions** that must preserve quorum. Adding a node to the cluster **does not automatically** add that node to existing streams' replica sets.

## 7. Inspecting Topology and Diagnosing Connectivity

### 7.1. Observing From the Broker

On a host or container with RabbitMQ CLI tools, run these commands for the right vhost and stream name:

~~~bash
# View cluster status and which nodes are online
rabbitmq-diagnostics cluster_status

# Confirm the Stream Protocol listener is open
rabbitmq-diagnostics listeners

# View leader, replicas, and replication status for a stream
rabbitmq-streams stream_status -p / orders.events.lab
~~~

Exact node names and columns depend on RabbitMQ version; focus on verifying the **current leader**, **members/followers**, synchronization status, and any unavailable nodes. From the application host, test TCP connectivity to **every advertised `hostname:port`**, not just the seed endpoint. With TLS, also verify certificate chains and SAN host matching.

The `rabbitmq-streams` CLI also has `add_replica` and `delete_replica` for operators; **do not run them experimentally on production streams** just to work around a client connection error. This lab only needs `stream_status`.

### 7.2. Troubleshooting Table

| Symptom | Common Cause | How to Isolate |
| --- | --- | --- |
| Seed connects, consumer creation fails | Node selected by metadata is unreachable; follower missing or bad DNS | Run `stream_status` and inspect advertised host/port on every node |
| `UnknownHostException` after creating `Environment` | Internal/container hostname returned in `metadata` | Configure distinct `stream.advertised_host` per node; test DNS from app |
| `Connection refused` on port `5552` | Plugin/listener disabled, wrong port mapping or firewall | Check `rabbitmq_stream`, `rabbitmq-diagnostics listeners`, and TCP reachability |
| Publisher runs with low throughput | Connecting via a non-leader node; extra forwarding hop | Check leader, topology, load balancer, and `forceLeaderForProducers` |
| Consumers hit only one node / leader overloaded | Consumers not spread, replicas missing, or client falling back to leader | Inspect stream members and active connections; consider `forceReplicaForConsumers` |
| Failures behind a load balancer | Client bypassing gateway for direct connect, or LB pinning to wrong backend | Use `AddressResolver`, multiple locator connections; ensure LB distributes backends |
| TLS handshake or hostname verification failure | Certificate does not match discovered host | Fix SANs, CA/trust store, and `advertised_tls_host`/`advertised_tls_port` |
| Consumer reprocesses messages after failover | Checkpoint not yet stored or subscriber started at older offset | Inspect offset tracking, database idempotency, and resume logic |
| Stream unavailable after losing multiple nodes | Lost quorum or followers out of sync | Restore nodes per ops runbook; check `stream_status` |
| Replay from `first` misses old data | Retention deleted older segments | Inspect `x-max-age`, `x-max-length-bytes`, and consumer lag |

### 7.3. Things You Should Not Assume

**Do not infer which replica is chosen from seed URI order.** The library resolves metadata per stream independently.

**Do not assume a replica is broken merely because a consumer temporarily reads from the leader.** That can be valid fallback behavior when followers are not ready.

**Do not assume replication factor equals the total node count in the RabbitMQ cluster.** A stream only replicates onto nodes in its own member list.

**Do not assume a publisher confirm means a consumer has processed the event.** Confirms, offset tracking, and replica health govern different stages of the pipeline.

## 8. Cluster Verification Lab

Assume three nodes `rmq-a`, `rmq-b`, `rmq-c` configured with DNS, plugins, and Stream Protocol listeners. In a test environment:

1. Create a new stream `orders.events.lab` with three members. Run `rabbitmq-streams stream_status -p / orders.events.lab` and record the leader and followers before running the app.
2. Set `RMQ_USER` and `RMQ_PASSWORD`; update the three seed URIs in `StreamTopologyDemo` to your real hosts and run the app. Verify the producer gets confirmed and the consumer reads the matching `eventId`.
3. Open connections/metrics in the Management UI to see which broker node the publisher and consumer actually connected to. Cross-check with step 1's leader/followers; do not rely solely on the printed `Received` line.
4. Stop a single follower **in the test environment** and observe the app recover or move the reader to another member. Restart it and verify the replica catches up via `stream_status`.
5. Reorder the seed URIs, re-run the app, and confirm the publisher still targets the stream leader and the consumer still prefers a follower per topology. Do not expect seed order to dictate data placement.
6. Simulate broken metadata DNS in an isolated container test cluster, e.g., an advertised host only resolvable inside containers. Observe the failure and fix `stream.advertised_host` to a client-reachable address.
7. If using a TCP load balancer, run the `AddressResolver` variant and observe connection retries. Verify each backend has a distinct hostname and the gateway does not pin all connections to one node.

**Completion criteria:** accurately describe the `seed → metadata → leader/follower → data connection` path; explain why consumers need a stream-member node, why publishers should connect to the leader, and how to resolve the two most common topology discovery failures: misconfigured advertised DNS and load balancers.

## References

- [RabbitMQ — Stream Client Connections](https://www.rabbitmq.com/docs/stream-connections): leader/replica layout, metadata, locality, Docker, and load balancers.
- [RabbitMQ — Stream Plugin](https://www.rabbitmq.com/docs/stream): listener config, advertised host/port, and TLS.
- [RabbitMQ — Streams](https://www.rabbitmq.com/docs/streams): replication factor, leader election, quorum, and `rabbitmq-streams stream_status`.
- [RabbitMQ Stream Java Client — Reference Guide](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/htmlsingle/): `Environment`, `uris`, `AddressResolver`, producers/consumers, topology recovery.
- [RabbitMQ Stream Java Client — EnvironmentBuilder API](https://rabbitmq.github.io/rabbitmq-stream-java-client/stable/api/com/rabbitmq/stream/EnvironmentBuilder.html): options `forceReplicaForConsumers`, `forceLeaderForProducers`, and `locatorConnectionCount`.

> **Remember:** With the RabbitMQ Stream Protocol, connecting to **one** broker is only the first step. The client must also **discover topology** and connect to **a node hosting a stream member**: the leader for efficient writes, and a follower or leader for reads. Metadata must advertise addresses reachable by your applications and stay updated as cluster roles change.
