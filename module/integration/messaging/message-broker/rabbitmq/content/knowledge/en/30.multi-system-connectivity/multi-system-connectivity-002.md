# Federation and the Messaging Exchange Model Between Independent Brokers

> **Chapter:** Multi-System Connectivity  
> **Scope:** RabbitMQ AMQP 0-9-1, Federation plugin, exchange/queue federation, Java/Spring AMQP, and operating communication between independent RabbitMQ brokers or clusters.

## 1. Why Exchange Messages Between Independent Brokers?

An enterprise has two operating regions:

- **East:** receives order events from the sales system and processes payments.
- **West:** receives a subset of those events to build reports and send notifications.

Each region has **its own RabbitMQ**, operated independently, with separate users, virtual hosts, queues, and storage policies. The two regions are connected by a WAN that is occasionally slow or interrupted.

If all applications access a single broker across the WAN, latency and network drops directly impact service operations. If distant brokers are combined into **a single RabbitMQ cluster**, internal cluster communication must also rely on the WAN, increasing risk during partitions.

The **RabbitMQ Federation plugin** connects brokers/clusters that **do not share a cluster** to exchange messages over asynchronous AMQP links. Both systems continue operating their own topologies and connections, while Federation links synchronize **message streams or work demand** according to declared rules.

Lesson objectives:

1. Understand how Federation differs from a RabbitMQ cluster, Shovel, and a custom bridge.
2. Accurately distinguish **exchange federation** from **queue federation**.
3. Design upstream, downstream, federation links, policies, and upstream sets.
4. Set up an East → West flow across **two truly independent brokers**.
5. Combine Spring AMQP producers/consumers with Federation without modifying message-sending code to be aware of the remote broker.
6. Understand eventual consistency boundaries, durability, duplicates, acknowledgements, and WAN-cut scenarios.
7. Operate TLS, least privilege, monitoring, multi-hop topologies, and safe migrations.

## 2. Federation Does Not Create a New RabbitMQ Cluster

First, separate **three topology models**:

| Criterion | RabbitMQ Cluster | Federation | Shovel |
| --- | --- | --- | --- |
| Scope | Nodes belonging to **one cluster** | Two or more independent brokers/clusters | Independent AMQP endpoints or same broker |
| Metadata/vhost/queue | Cluster metadata shared via RabbitMQ mechanisms | Each side maintains separate resources and metadata | Both sides remain independent |
| Network flow | Erlang distribution between nodes | AMQP connections via Federation links | AMQP connections from Shovel to source/destination |
| Message transfer | By queue type, leader/replica, intra-cluster routing | Copies exchange stream or moves queued jobs on demand | Consumes from source queue, republishes per config |
| WAN suitability | Usually prefers reliable, low-latency networks | Supports unstable WAN links | Supports WAN forwarding |
| Purpose | Unified cluster with intra-cluster HA | Event / workload distribution across independent systems | Purposeful forwarding, migration, integration |
| Failure domain | Cluster incidents can affect multiple nodes | Both brokers/clusters can operate independently when link is down | Both ends can also operate independently |
| Consistency | Depends on queue type/replication | **Asynchronous**, no cross-broker transactions | Asynchronous forwarding |

**Federation does not turn a queue in East and a same-named queue in West into a single uniformly replicated quorum queue.** Quorum queue replication is an **intra-cluster** mechanism; federation solves message distribution **between** clusters/locations.

```mermaid
flowchart LR
    subgraph EAST["Broker/cluster East — independent"]
       A["Publisher East"] --> EX{{"events.topic"}}
       EX --> EQ[("East business queue")]
    end
    subgraph WEST["Broker/cluster West — independent"]
       WX{{"events.topic"}} --> WQ[("West reporting queue")]
       WQ --> R["Consumer West"]
    end
    EX -. "AMQP Federation link, asynchronous" .-> WX
```

An application's AMQP connection still **belongs to a specific broker/vhost**. If a Spring Boot producer connects to East, `RabbitTemplate` sends to East; the plugin is responsible for transmitting data to West when configured, rather than `RabbitTemplate` automatically sending a copy to West.

## 3. Terminology: Upstream, Downstream, Link, Policy

| Term | Meaning | Example East → West |
| --- | --- | --- |
| **Upstream** | Data source that a link connects to | East broker, vhost, and exchange/queue on East |
| **Downstream** | Where Federation is configured to receive from upstream | West broker |
| **Federation link** | AMQP process/connection that receives and forwards messages | Link from West to East |
| **Federation upstream parameter** | Defines endpoint, credentials, prefetch, ack-mode, etc. | `east-origin` on West |
| **Upstream set** | Group of one or more upstreams | `all` or a named set |
| **Federation policy** | Selects exchanges/queues to federate by pattern and corresponding source | Applied to `lab.fed.events` |
| **Internal upstream queue** | Auxiliary queue used by exchange federation to buffer messages at the source | Internal queue created on East |
| **max-hops** | Limit on hops across federated exchanges | Default 1 |

**Where configuration lives:** For an **East → West** flow, you typically configure `federation-upstream` and `policy` on **West (downstream)**, pointing to **East (upstream)**. Upstream does not have to configure federation itself just to act as a source, though it must have the matching exchange/queue and grant permissions to the link.

Federation connects independent entities over the **AMQP protocol**, typically TCP `5672` or TLS `5671`; you do **not** need to open Erlang distribution port `25672` between independent clusters as you would when forming a single RabbitMQ cluster.

## 4. Two Federation Types Solve Two Different Problems

### 4.1. Exchange Federation: Copying Event Streams by Binding Demand

**Exchange federation** connects a downstream exchange to a corresponding or specified upstream exchange. Messages from upstream can be **copied** to downstream and routed as if published directly to the downstream exchange.

- Suits **event distribution**, where multiple regions need copies of the same events.
- Upstream publishers do **not** need code changes to publish directly to the West broker.
- The downstream exchange has its own queues/bindings, changeable on demand.
- Downstream bindings are **propagated back** to upstream asynchronously; the plugin creates an **internal upstream queue** receiving matching messages and transports them downstream.
- An exchange's past history is not replayed: an exchange is not a durable event log. Messages that passed through before a matching binding/buffer existed **are not automatically backfilled**.

```mermaid
flowchart LR
    P["Producer East"] --> E{{"East: lab.fed.events"}}
    E --> Q1[("East: local orders queue")]
    E --> U[("East: internal upstream queue")]
    U -->|"Federation AMQP link"| W{{"West: lab.fed.events"}}
    W --> Q2[("West: lab.fed.created")]
    Q2 --> C["Consumer West"]
    Q2 -. "orders.created binding propagated asynchronously to upstream" .-> U
```

**Important:** Exchange federation uses bindings to select messages to forward, so publishing in East **does not guarantee** West receives them merely because the exchanges share a name. You must have the downstream exchange, matching queue/binding, policy selecting the exchange, an active link, and time for the binding to propagate.

### 4.2. Queue Federation: Moving Work to Where Consumers Exist

**Queue federation** provides a distributed "logical queue" across locations. It differs from exchange federation by **moving** messages rather than copying an event to every site.

- Each broker has its own queue, usually with the same name, participating in the federated queues relationship.
- When downstream has a consumer needing messages, the link can pull from the upstream queue **when upstream has no local consumer**, prioritizing processing near the publish site.
- Messages are **moved** to serve consumers, not replicated to every queue like pub/sub.
- Queue federation **does not propagate bindings** from downstream to upstream.
- One-off polling via `basic.get` **does not** trigger fetching messages from an upstream queue when the local queue is empty; a **long-lived consumer** (such as `basic.consume` / `@RabbitListener`) is required for work-distribution behavior.

```mermaid
flowchart LR
    PX["Publisher East"] --> EQ[("East: lab.shared.jobs")]
    EQ --> EC["Consumer East (if present)"]
    EQ -. "when East lacks local consumer and West needs work" .-> WQ[("West: lab.shared.jobs")]
    WQ --> WC["Consumer West"]
```

**Do not use queue federation to create two independent audit copies.** If both East and West **each need a copy of every event**, choose **exchange federation** with two separate queues or an equivalent pub/sub design.

## 5. Choosing Exchange Federation or Queue Federation?

| Requirement | Consider | Reason |
| --- | --- | --- |
| East emits `order.created`, West must have its own copy for reporting | Exchange federation | Replicates the selected event stream |
| Multiple systems subscribe to events by topic binding | Exchange federation | Downstream bindings express interest |
| East and West are two interchangeable worker pools | Queue federation | Moves work according to consumer demand |
| Want every site to receive **one copy per site** | **Do not choose** queue federation | Queue federation favors single-site processing |
| Want to drain an entire old queue to a new queue regardless of consumer demand | Shovel or designed migration | Queue federation does not transfer unconditionally |
| Want payload transformation, schema mapping, external API calls | Application bridge / Spring Integration | Federation is not an ETL engine |
| Distant clusters, periodic WAN drops | Federation or Shovel | Asynchronous AMQP connections, retry/reconnect |
| Need exact durability across DB and broker systems | Outbox + idempotency alongside the link | Federation alone does not create distributed transactions |

## 6. Prerequisites Before Enabling Federation

The Federation plugin ships with RabbitMQ; enable it on nodes that will run links:

```bash
rabbitmq-plugins enable rabbitmq_federation

# Optional: add the Federation management screen in the Management UI
rabbitmq-plugins enable rabbitmq_federation_management
```

In a multi-node downstream cluster, enable the Federation plugin on **every node** so links can run and fail over properly if the hosting node stops. The `rabbitmq_federation_management` plugin adds UI/HTTP API support for operations; the base Federation plugin already includes link mechanics and CLI commands.

Other prerequisites:

1. **Matching source/destination:** exchanges/queues must exist with exact names and **matching types**.
2. **Independent vhosts:** the upstream URI points to the source vhost, while the policy lives in the downstream vhost; do not assume identical vhost names mean shared resources.
3. **Network:** downstream needs AMQP connectivity to upstream, working DNS, and open firewalls/routes.
4. **Credentials:** upstream account granted sufficient `read/write/configure` for link operation and internal queues/bindings when needed; avoid shared admin accounts when dedicated accounts can be created.
5. **TLS:** over WANs or untrusted networks, use `amqps://`, verify certificates/hostnames, and restrict source access.
6. **Policy:** regex matches exact resources, `apply-to exchanges` or `queues` is correct, and priority is not overridden by another policy.
7. **Resource limits:** buffers, message TTL, queue type, prefetch, queue length, and disk/memory alarms must be planned.
8. **Observability:** federation link status, backlog, publisher confirms, consumer ACKs, and cross-site latency must be monitored.

**Do not** set a `.*` policy regex across an entire production vhost just to test; that can unintentionally federate hundreds of exchanges/queues, generating massive network traffic, internal queues, and operational cost.

## 7. Configuring Exchange Federation: East → West

Assume two **independent** brokers, each using vhost `/` **for lab purposes only**:

- East: `lab-fed-east` (internal Docker hostname).
- West: `lab-fed-west`.
- Exchange on **both**: `lab.fed.events` of type `topic`.
- West queue: `lab.fed.created`, bound to the West exchange with key `orders.created`.

**Step 1 — Enable the plugin on West:**

```bash
rabbitmq-plugins enable rabbitmq_federation
rabbitmq-plugins enable rabbitmq_federation_management
```

`rabbitmq-plugins` commands must run on the target broker/container, not on the Java client machine.

**Step 2 — Declare the upstream parameter on West:**

This example is for a non-TLS lab broker. Put the JSON definition on **one line** so the shell passes it cleanly to `rabbitmqctl`:

```bash
rabbitmqctl set_parameter federation-upstream east-origin \
  '{"uri":"amqp://fed_lab:LAB_ONLY_PASSWORD@lab-fed-east:5672/%2F","exchange":"lab.fed.events","ack-mode":"on-confirm","reconnect-delay":5,"max-hops":1}'
```

Notes on `uri`:

- Hostname `lab-fed-east` must resolve **from West**, not just from a developer's laptop.
- `%2F` is the URL encoding of vhost `/` when placed in the URI path.
- Parameters and credentials in the URI can be stored in RabbitMQ runtime parameters; **never use production passwords in shell commands or logs/CI**, avoiding exposure in shell history, definitions exports, and API responses.
- In real environments, provisioning should use a secret manager, secure runtime parameter management, certificates, and audited admin flows.
- If East and West are **multi-node clusters**, each upstream can contain a **list of URIs belonging to the same upstream cluster**; do not mix URIs of **independent clusters** into one upstream.

**Step 3 — Target the exchange with a policy on West:**

```bash
rabbitmqctl set_policy lab-federate-events \
  '^lab\.fed\.events$' \
  '{"federation-upstream":"east-origin"}' \
  --apply-to exchanges --priority 10
```

The policy matches the exchange named `lab.fed.events` in the **administered vhost** (default `/` if `-p` is omitted). If using another vhost, pass `-p my-vhost` to `rabbitmqctl` and put the exact vhost path in the upstream URI.

**Step 4 — Inspect the link on West:**

```bash
rabbitmqctl list_parameters --formatter=pretty_table
rabbitmqctl list_policies
rabbitmqctl federation_status
```

If the policy does not match an existing exchange, no link is created merely because the upstream parameter exists. Once the link is ready, West bindings are reflected upstream **asynchronously**.

## 8. Runnable Two-Independent-Broker Lab with Docker

**Goal:** Verify in practice East publisher → East exchange → internal upstream queue → West exchange → West queue, without creating a RabbitMQ cluster.

> **Safety constraint:** Run only on a local laptop/test CI machine; never use production queues or real data. Sample passwords in the lab are **dummy values for local Docker only**; those values are saved in command history and Docker metadata and must never be used in production.

### 8.1. Create Network and Two Separate Brokers

In Bash/WSL/Linux/macOS:

```bash
docker network create rabbit-federation-lab

docker run -d --name lab-fed-east --hostname lab-fed-east \
  --network rabbit-federation-lab \
  -e RABBITMQ_DEFAULT_USER=fed_lab \
  -e RABBITMQ_DEFAULT_PASS=LAB_ONLY_PASSWORD \
  -p 127.0.0.1:5672:5672 \
  -p 127.0.0.1:15672:15672 \
  rabbitmq:4-management

docker run -d --name lab-fed-west --hostname lab-fed-west \
  --network rabbit-federation-lab \
  -e RABBITMQ_DEFAULT_USER=fed_lab \
  -e RABBITMQ_DEFAULT_PASS=LAB_ONLY_PASSWORD \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  rabbitmq:4-management
```

- East AMQP from host: `127.0.0.1:5672`, Management: `15672`.
- West AMQP from host: `127.0.0.1:5673`, Management: `15673`.
- **Between containers**, West connects to `lab-fed-east:5672` over the Docker network.
- Do not run `join_cluster`; these two brokers **do not belong to the same cluster**.
- In production-grade CI, pin a verified image tag or digest instead of relying on floating tags.

### 8.2. Create Exchange on Both Ends and Queue Only on West

You can declare them via Java/Spring AMQP as shown later. To run the lab independently of a Java project, use the Management HTTP API on localhost.

**Create topic exchange on East and West:**

```bash
# With -u fed_lab, curl prompts interactively for the password;
# enter the Docker lab password LAB_ONLY_PASSWORD.
curl -u fed_lab -X PUT -H "content-type: application/json" \
  http://127.0.0.1:15672/api/exchanges/%2F/lab.fed.events \
  -d '{"type":"topic","durable":true,"auto_delete":false,"arguments":{}}'

curl -u fed_lab -X PUT -H "content-type: application/json" \
  http://127.0.0.1:15673/api/exchanges/%2F/lab.fed.events \
  -d '{"type":"topic","durable":true,"auto_delete":false,"arguments":{}}'
```

**Create queue and binding on West:**

```bash
curl -u fed_lab -X PUT -H "content-type: application/json" \
  http://127.0.0.1:15673/api/queues/%2F/lab.fed.created \
  -d '{"durable":true,"auto_delete":false,"arguments":{}}'

curl -u fed_lab -X POST -H "content-type: application/json" \
  http://127.0.0.1:15673/api/bindings/%2F/e/lab.fed.events/q/lab.fed.created \
  -d '{"routing_key":"orders.created","arguments":{}}'
```

`%2F` in the URL represents the default vhost `/`. If an HTTP proxy decodes URLs multiple times, adjust escaping accordingly. In Windows PowerShell, `curl` is sometimes an alias: use `curl.exe` or switch to Bash/WSL; the multiline `rabbitmqctl` syntax below is written for **Bash**, not PowerShell.

### 8.3. Enable Federation and Create the Link on West

```bash
docker exec lab-fed-west rabbitmq-plugins enable rabbitmq_federation
docker exec lab-fed-west rabbitmq-plugins enable rabbitmq_federation_management

docker exec lab-fed-west rabbitmqctl set_parameter federation-upstream east-origin \
  '{"uri":"amqp://fed_lab:LAB_ONLY_PASSWORD@lab-fed-east:5672/%2F","exchange":"lab.fed.events","ack-mode":"on-confirm","reconnect-delay":5,"max-hops":1}'

docker exec lab-fed-west rabbitmqctl set_policy lab-federate-events \
  '^lab\.fed\.events$' \
  '{"federation-upstream":"east-origin"}' \
  --apply-to exchanges --priority 10

docker exec lab-fed-west rabbitmqctl federation_status
```

Wait until the link is running and the binding has propagated from West to East **before publishing events for assertions**. Do not call `Thread.sleep(100)` and assume the link is definitely ready: propagation is asynchronous and requires polling status/metrics with a bounded timeout.

### 8.4. Publish a Test Event via HTTP API

**Only use Management API publishing in the lab**; it is not recommended to use HTTP API instead of AMQP for production producers:

```bash
curl -u fed_lab -X POST -H "content-type: application/json" \
  http://127.0.0.1:15672/api/exchanges/%2F/lab.fed.events/publish \
  -d '{"properties":{"delivery_mode":2,"message_id":"evt-lab-001","content_type":"text/plain"},"routing_key":"orders.created","payload":"order-42","payload_encoding":"string"}'
```

If the request returns JSON `{"routed":true}`, that means the East exchange had a route for that publish (possibly into the internal upstream queue); it **does not prove** the message was consumed in West.

Inspect the West queue:

```bash
curl -u fed_lab \
  http://127.0.0.1:15673/api/queues/%2F/lab.fed.created
```

Expect `messages_ready` of `lab.fed.created` to increase if no consumer is attached yet. When using a real consumer, verify logs showing receipt of `eventId=evt-lab-001`, ACK, and business processing count; if a consumer already fetched the message, `messages_ready` can be 0 even while Federation works properly.

### 8.5. Clean Up the Lab Without Touching Other Environments

```bash
docker rm -f lab-fed-east lab-fed-west
docker network rm rabbit-federation-lab
```

Run these commands **only** if you created these exact two lab containers and network. They do not delete other brokers. If separate volumes hold test data, verify ownership before reclaiming volumes; never run `docker system prune` on a shared machine.

## 9. How Does Spring AMQP Participate in Federation?

Spring AMQP **does not need a separate federation client library**. The application simply publishes/consumes using `RabbitTemplate` and `@RabbitListener` against its own broker/vhost; Federation operates at the RabbitMQ broker layer.

Example configuration for two Spring Boot deployments:

**Producer East — `application-east.yml`:**

```yaml
spring:
  config:
    activate:
      on-profile: east
  rabbitmq:
    host: localhost
    port: 5672
    username: fed_lab
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
```

**Consumer West — `application-west.yml`:**

```yaml
spring:
  config:
    activate:
      on-profile: west
  rabbitmq:
    host: localhost
    port: 5673
    username: fed_lab
    password: ${RABBITMQ_PASSWORD}
    virtual-host: /
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
```

These YAML files assume **applications running directly on the Docker lab host**; if running apps inside containers on the same network, use `lab-fed-east:5672` and `lab-fed-west:5672` instead of host-mapped ports. Never put this lab account into real environments; use TLS, dedicated vhosts, and separate secrets.

**Declare the exchange in both deployments, and queue/binding only in West:**

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
public class FederationDemoTopology {
    public static final String EXCHANGE = "lab.fed.events";
    public static final String QUEUE_WEST = "lab.fed.created";
    public static final String KEY = "orders.created";

    @Bean
    TopicExchange federatedOrdersExchange() {
        return new TopicExchange(EXCHANGE, true, false);
    }

    @Bean
    @Profile("west")
    Queue westOrdersQueue() {
        return QueueBuilder.durable(QUEUE_WEST).build();
    }

    @Bean
    @Profile("west")
    Binding westOrdersBinding(
            Queue westOrdersQueue,
            TopicExchange federatedOrdersExchange) {
        return BindingBuilder.bind(westOrdersQueue)
                .to(federatedOrdersExchange).with(KEY);
    }
}
```

With standard Spring Boot AMQP starter, `RabbitAdmin` can declare `Declarable` beans when opening a connection. Defining an exchange bean does not enable Federation by itself: you must still configure the upstream/policy **on the West broker** as in sections 7–8.

**Producer East:**

```java
import java.util.UUID;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Service;

@Service
@Profile("east")
public class EastOrderPublisher {
    private final RabbitTemplate template;

    public EastOrderPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public String publishCreated(String orderId) {
        String eventId = UUID.randomUUID().toString();
        template.convertAndSend(
                FederationDemoTopology.EXCHANGE,
                FederationDemoTopology.KEY,
                "eventId=" + eventId + ";orderId=" + orderId);
        return eventId;
    }
}
```

**Consumer West:**

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component
@Profile("west")
public class WestOrderListener {
    @RabbitListener(queues = FederationDemoTopology.QUEUE_WEST)
    public void onCreated(String payload) {
        // Demo: print payload. Production: parse schema, check tenant/eventId,
        // process idempotently inside a transaction, and record processed marker.
        System.out.println("West received: " + payload);
    }
}
```

**Notes on the example:**

- A synchronous return from `convertAndSend` does not guarantee publisher confirm was received; production code needs confirm/return handling and an outbox when data durability is required.
- Do not rely on strict global delivery order across two brokers/WAN or across concurrent consumers.
- Using `@RabbitListener` requires the AMQP starter and listener auto-configuration; standard Spring Boot handles this automatically.
- When the lab CLI already created the exchange/queue beforehand, `RabbitAdmin` re-declaring the same name and matching properties will not create a duplicate object; mismatching durable/type/arguments can throw `PRECONDITION_FAILED`.

## 10. Exchange Federation: Binding Propagation and "No Automatic Past Replay"

Timeline:

```text
T0  East has exchange lab.fed.events, but West has no binding yet.
T1  West creates queue and binding orders.created.
T2  Federation link receives binding change from West.
T3  East has internal upstream queue bound accordingly.
T4  Producer East publishes event E1.
T5  Internal upstream queue receives E1; link forwards E1 to West.
T6  West exchange routes E1 into lab.fed.created.
```

If the producer sends `E0` **before T2–T3**, that message may not enter the upstream buffer and **will not be replayed by Federation** simply because a binding is added later. Routing applies based on bindings already present at the source at publish time.

Therefore:

- During **service initialization**, bring up downstream topology and the federation link before starting publishers that must guarantee every event is forwarded.
- During **blue/green deployments**, plan cutover and buffering; do not assume Federation automatically "backfills" past events that no queue retained.
- When **removing bindings**, changes propagate asynchronously; there is a window where messages continue flowing before upstream receives the update.
- The internal upstream queue is a plugin-managed resource; do not treat it as a business queue for application consumers to consume or purge arbitrarily.

Exchange federation works with built-in exchange types such as direct/topic/fanout, whereas the **default exchange** (empty name) and **internal exchanges** are not federated this way. When federating exchanges together, use **matching exchange types** to avoid unpredictable routing.

## 11. Queue Federation: "Bring Work to Where Workers Are"

A system has queue `lab.shared.jobs` on two brokers and wants West to help when East runs out of consumers.

**Minimum prerequisites:**

1. East has queue `lab.shared.jobs`, and producers publish tasks to it through an appropriate exchange/binding.
2. West has a **same-named local queue**, with a `@RabbitListener` consuming from the West queue.
3. West has an upstream parameter pointing to East and a policy with `--apply-to queues` matching `lab.shared.jobs`.
4. East **has no local consumer** on that queue when work needs to move.
5. The link is connected and has sufficient permissions to consume upstream and transfer messages downstream.

On the **West lab broker**, assuming `lab.shared.jobs` has been created on both East and West, create an upstream **dedicated to queue federation**. Do not reuse `east-origin`, which was configured for exchange federation:

```bash
docker exec lab-fed-west rabbitmqctl set_parameter federation-upstream east-jobs \
  '{"uri":"amqp://fed_lab:LAB_ONLY_PASSWORD@lab-fed-east:5672/%2F","queue":"lab.shared.jobs","ack-mode":"on-confirm","reconnect-delay":5}'

docker exec lab-fed-west rabbitmqctl set_policy lab-federate-jobs \
  '^lab\.shared\.jobs$' \
  '{"federation-upstream":"east-jobs"}' \
  --apply-to queues --priority 20
```

**Key points when testing:**

- Do not use `RabbitTemplate.receiveAndConvert("lab.shared.jobs")` on West to create remote demand. That is polling/`basic.get`, which does not trigger fetching messages from upstream when the local queue is empty.
- You must attach a **long-lived registered consumer** (such as `@RabbitListener`) on West so the link has a basis to move work.
- While East still has a local consumer, RabbitMQ prioritizes East consumers, so West may **not** receive those messages yet.
- Queue federation does not propagate bindings; the upstream queue must exist and have its own routing path.
- Bidirectional work sharing requires configuring federated queue peers and links on both sides; do not enable it casually without checking duplicate/loop effects and ownership.

**Do not treat two same-named queues as the same underlying queue data store.** A message belongs to one broker at any given time and moves when federation conditions are met; there is no shared metadata or quorum across the two brokers.

## 12. Does Federation Guarantee Exactly-Once Delivery?

**No.** Federation uses the asynchronous AMQP protocol and offers ACK modes to manage message-loss risks between two brokers, but cannot provide end-to-end exactly-once semantics from a plugin alone.

### 12.1. `ack-mode` of a Federation Link

| Mode | When Is Upstream ACKed? | Trade-off |
| --- | --- | --- |
| `on-confirm` (**default**) | After downstream confirms the publish | Safer under network/broker faults, but can redeliver/duplicate if confirm is lost |
| `on-publish` | After the message is published to downstream, without waiting for confirm | Faster, but risks data loss if failure occurs after publish before durable persistence |
| `no-ack` | No acknowledgements used for deliveries on the link | Higher risk of message loss on disconnect |

Choose `on-confirm` for business flows requiring reliability; however, it still depends on source/destination durability, queue type, broker state, expiry, and application-side publishers/consumers.

### 12.2. How Does a Failure Create Duplicates?

```mermaid
sequenceDiagram
    participant U as East upstream queue
    participant L as Federation link
    participant D as West broker
    participant C as West consumer
    U->>L: deliver E (unacked)
    L->>D: republish E
    D--xL: confirm ACK lost due to WAN cut
    Note over L: Unsure if downstream persisted E
    L--xU: Cannot send upstream ACK
    Note over U: E may remain eligible for redelivery
    L->>D: reconnect, republish E
    D->>C: may receive two deliveries of E
```

The accurate statement is **at-least-once under proper configuration/durability**, not exactly-once. When downstream receives duplicates, the application should use:

- A stable `eventId` from the original producer, without generating a new ID at each hop.
- An inbox/deduplication table with a unique constraint on `eventId` and tenant.
- Idempotent business transactions committing before consumer ACK.
- Correlation/trace IDs linking the original event to forwarding attempts.
- DLQ/poison-message handling and bounded retries.

Publisher confirms received by the East producer only confirm that the East broker accepted the publish; they **do not mean** West has the message or processed the business logic. If end-to-end confirmation is required, West must emit a separate receipt/business acknowledgement per contract.

## 13. WAN Outage: Where Are Messages Buffered and for How Long?

When the East ↔ West network is disconnected:

- **Exchange federation:** the internal upstream queue on **East** can continue buffering messages routed into it. Retention depends on queue type, durability, quotas, TTL, bindings, and resource lifecycle.
- **Queue federation:** messages in East's queue wait for an East consumer or until West becomes eligible to pull them; there is no automatic copy in both places.
- **West applications:** West queues and local consumers continue processing messages **that already arrived at West**.
- **East producers:** can keep publishing to the East broker while the local broker is healthy, though events have not yet reached West.
- **The link:** typically tries to reconnect, but if failure rates are excessive, the source queue/exchange disappears, or the policy is deleted, the link may stop; monitor and investigate rather than assuming infinite retries.

### 13.1. Parameters to Understand

| Federation Upstream Parameter | Scope | Meaning |
| --- | --- | --- |
| `uri` | Both exchange/queue | Upstream AMQP endpoint(s) |
| `reconnect-delay` | Both | Wait interval between reconnect attempts, default 1 second |
| `prefetch-count` | Both | Maximum unACKed deliveries on the link, default 1000 |
| `ack-mode` | Both | `on-confirm`, `on-publish`, `no-ack` |
| `max-hops` | Exchange only | Maximum Federation hops, default 1 |
| `queue-type` | Exchange | Internal upstream queue type, default classic |
| `resource-cleanup-mode` | Exchange | Whether to delete the internal upstream queue when the link stops or keep it |
| `expires` | Exchange | Duration after which the internal queue can be deleted when link is disconnected |
| `message-ttl` | Exchange | TTL of messages inside the internal upstream queue |
| `exchange` | Exchange | Upstream exchange name if different from downstream |
| `queue` | Queue | Upstream queue name if different from downstream |

**Exercise extra caution when changing `queue-type` on an internal upstream queue:** per RabbitMQ documentation, switching from classic to quorum can delete and recreate the internal queue, causing message loss or unrouted messages during the transition. Do not apply directly in production without a migration/runbook and checking `resource-cleanup-mode`.

**`expires` is not a retry timeout.** It governs the lifecycle of the internal upstream queue while the link is disconnected. If the queue expires and is deleted while the WAN is still down, buffered messages can be lost. Likewise, `message-ttl` can expire messages. Never promise "Federation stores every message forever" just because `reconnect-delay` is configured.

### 13.2. RPO/RTO and Fault Tolerance

When defining operational requirements, specify:

- **RTO:** how fast is backlog drained after the link recovers? Depends on WAN throughput, prefetch, and resources.
- **RPO:** is any message loss acceptable when the WAN/cluster fails? If not, source/outbox and broker durability must be explicitly designed.
- **Lag:** age of the oldest message waiting to transfer, not just queue length.
- **Backpressure:** when West is slow, how large can East's buffer grow? Are there priority, TTL, or upstream throttling policies?
- **SLO:** latency from event publish in East to business commit in West differs from connection-establishment time.

## 14. Multi-Hop, Loops, and Duplicates Across Multiple Paths

With three regions East, West, and Central:

```mermaid
flowchart LR
    E{{"Exchange East"}} -->|"link 1"| W{{"Exchange West"}}
    E -->|"link 2"| C{{"Exchange Central"}}
    C -->|"second path to West"| W
```

If Federation has multiple paths to the same destination exchange, `max-hops > 1` can allow an event from East to reach West via both the direct path and the path through Central. The plugin uses loop-prevention mechanisms to avoid returning to the same node, but **does not guarantee deduplication across every multi-path graph**.

- The default `max-hops=1` restricts propagation to one step, generally suiting unidirectional star topologies.
- Increase `max-hops` only when multi-hop is truly required, after mapping all paths and testing duplicates.
- Do not create bidirectional links just "for redundancy" without proper event ownership/routing definitions.
- Even though the plugin prevents infinite loops, applications should still be **idempotent**.
- Each link consumes connections, upstream buffers, policies, credentials, and metrics; multiple paths complicate operations.

Queue federation moves workloads differently from exchange federation; do not apply exchange-specific `max-hops` reasoning to assume queue federation always transfers at most once.

## 15. Securing Independent Broker Links

A Federation link is an **AMQP client** initiated by downstream to connect to upstream. Therefore, apply the same security principles as for any service application:

### 15.1. Environment and Vhost Isolation

- **Each site** has its own broker/cluster and vhosts; queue/exchange names may match without sharing data automatically.
- Define a dedicated account on the **upstream vhost**, granting only the permissions needed to read/declare internal queues/bindings and publish/consume per Federation mechanics.
- Never use `guest/guest` over WAN: by default `guest` is restricted to loopback connections.
- Do not expose Management UI/HTTP API publicly just for Federation; links communicate over AMQP.
- Use firewall allowlists from West source → upstream AMQP TLS; never open Erlang EPMD/distribution between independent brokers.

### 15.2. TLS and Certificates

In real environments, use `amqps://hostname:5671/vhost` URIs and configure CA, client certificate/key when mTLS is required, and hostname verification per RabbitMQ guidelines. Certificate files are secrets requiring strict file permissions; never disable `verify_peer` as a "quick fix" in production.

For a multi-node upstream cluster, `uri` can be a **URI array** within a single upstream parameter:

```json
{
  "uri": [
    "amqps://east-a.internal.example:5671/%2F",
    "amqps://east-b.internal.example:5671/%2F",
    "amqps://east-c.internal.example:5671/%2F"
  ],
  "ack-mode": "on-confirm",
  "reconnect-delay": 5
}
```

This is a **structural illustration**: in practice you must add credentials/TLS trust and authentication parameters according to enterprise secret management. URIs in **one upstream** must all point to **the same upstream cluster**, as the link picks **one** URI when connecting. To federate from **two independent East and Central clusters simultaneously**, create **two separate upstream parameters** or an upstream set containing both.

### 15.3. Warnings About Metadata and Permissions

- Upstream URIs/usernames/passwords can appear in runtime parameters and definitions exports if unprotected. Control API/CLI access, logging, and backups.
- Federation transfers **real payloads**, which may contain customer and tenant information. Apply data classification and cross-region data transfer policies.
- Depending on configuration, the message's validated `user-id` property may receive special handling across a link. Do not enable `trust-user-id=true` unless you genuinely trust the upstream and all of its upstreams.
- Do not allow ordinary application users on downstream to modify Federation settings: changing policies can open data flows across trust boundaries.

## 16. Monitoring, Diagnosing, and Recovering Federation

### 16.1. Inspecting Links and Policies

On the **downstream node/cluster** running the plugin:

```bash
rabbitmqctl federation_status
rabbitmqctl list_parameters --formatter=pretty_table
rabbitmqctl list_policies
rabbitmq-diagnostics -s listeners
```

`federation_status` returns links on **the queried node**, not necessarily all links across a multi-node cluster. The Federation Management plugin may display/aggregate status differently. In a multi-node downstream cluster, an exchange federation link can move to another node if its hosting node dies; a queue federation link usually runs on the node hosting the downstream queue or its leader.

### 16.2. Troubleshooting Matrix

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| No links visible | Plugin not enabled, missing upstream, policy does not match | `rabbitmq-plugins`, parameters, regex, `apply-to` |
| Link authentication failure | Wrong URI, missing user/vhost permissions, loopback-only `guest` | Upstream account, vhost, ACLs |
| Link TLS failure | CA/cert/SAN mismatch, node not listening on 5671 | TLS verification, broker listener, firewall |
| East publishes succeed, West queue stays empty | Missing West binding, propagation incomplete, different upstream exchange name | Exchange type, routing key, binding, link status |
| West receives slowly after WAN outage | Large internal upstream queue backlog | Link throughput, prefetch, bandwidth, disk alarms |
| Duplicate messages after reconnect | Lost link confirm/ACK, overlapping federation paths | `ack-mode`, topology, idempotency |
| Queue federation West not pulling messages | East still has local consumers, West lacks long-lived consumer | Consumer counts on both sides; do not use `basic.get` |
| New policy has no effect | Another higher-priority policy matches | `list_policies`, priority, pattern |
| Link stops after upstream edit | Source exchange/queue missing, policy changed, rapid repeated errors | Logs, `reconnect-delay`, permissions |
| Messages vanish during outage | `expires`, `message-ttl`, resource cleanup, queue durability/overflow | Effective policy, internal buffer, DLX, disk |
| West broker connected, yet no business result | App has not processed/ACKed, queue or consumer error | End-to-end eventId, ACK, DB, DLQ |

**Single effective policy rule:** RabbitMQ applies only **one effective user policy** to an object. If multiple policies match with equal priority, selection can be indeterminate. Therefore use narrow patterns and explicit priorities; do not assume a Federation policy and a TTL policy will automatically merge. You may need to combine required policy keys into a single definition for the same scope.

### 16.3. Essential Metrics

- Count of running/failed links and duration in error state.
- Connection/reconnect failures and recovery time after outages.
- Queue depth of internal upstream queues (exchange federation), where observable.
- Source publish rate, link transfer rate, and downstream consume rate.
- Message/backlog age and expired or dead-lettered message rates.
- Publisher confirm latency/NACKs, consumer ACKs, redeliveries/duplicates.
- Events present in East without a business receipt in West (if business requires reconciliation).
- CPU/RAM/disk alarms and network bandwidth on **both** sites.

The goal is **end-to-end flow observability**, not just a green "link connected" indicator.

## 17. Practical Testing Scenarios

### A. Copying Events via Exchange Federation

1. Use the two-broker lab from section 8.
2. Create downstream binding `orders.created`, enable the link, and wait for `running` state.
3. Send an event with a fixed `eventId` in East.
4. Verify the West queue receives the exact payload and routing key.
5. Send key `payments.captured` (which has no binding) and compare results.

**Pass:** Only messages matching binding demand are forwarded; publishing does not blindly broadcast to every remote queue.

### B. Binding Added **After** Publish

1. Before creating the West binding, send event E0.
2. Add the West binding and wait for link propagation.
3. Send event E1.
4. Verify E1 arrives at West, and do not assume E0 will be replayed.

**Pass:** Demonstrates that exchanges are not logs and binding changes are asynchronous.

### C. Cutting WAN While the Link Is Active

1. In the **lab network**, block the West → East path specifically; never alter production firewalls.
2. Publish N events with `eventId` into East after the upstream buffer/binding is established.
3. Observe link down and East internal queue/backlog behavior per configuration.
4. Restore the network and track lag plus processed event count at West.
5. Accept duplicate deliveries and verify idempotent side effects.

**Pass:** Distinguishes reconnect behavior from data durability and establishes buffer/TTL boundaries.

### D. Comparing `on-confirm` vs. `on-publish`

1. On two test brokers, compare link `ack-mode` settings.
2. Simulate disconnection near downstream confirm time.
3. Observe potential duplicates/loss and latency differences.
4. Determine which mode fits business flows requiring reliability.

**Pass:** Explains when upstream is ACKed and why `on-confirm` does not provide exactly-once.

### E. Queue Federation and Consumer Locality

1. Create `lab.shared.jobs` on East/West.
2. Enable queue federation West → East.
3. While East has a local consumer, publish a job and observe East processing it.
4. Stop the East consumer while keeping a **long-lived** West consumer running.
5. Publish a new job and wait for West to pull work via federation.
6. Run `basic.get` on West when its local queue is empty to prove polling does not trigger a remote fetch.

**Pass:** Queue federation is **move when needed**, not broadcast.

### F. Two Downstreams from One Upstream

1. Add a Central downstream receiving from the same East upstream exchange.
2. Each downstream declares its own queue and binding.
3. Send an event with a unique ID to East.
4. Verify West and Central each receive a copy in their local queues per binding.
5. Measure WAN traffic and internal upstream queue count.

**Pass:** Exchange federation supports cross-site fan-out with corresponding resource/data replication cost.

### G. Multi-Hop and Overlapping Paths

1. Create a lab topology East → West and East → Central → West.
2. Test with `max-hops=1` and `max-hops=2`.
3. Observe that messages can reach West via multiple routes when multi-hop is enabled.
4. Apply consumer deduplication and narrow the topology to avoid redundant transfers.

**Pass:** Avoids equating plugin loop prevention with exactly-once delivery.

### H. Wrong Policy or Wrong Upstream URI

1. Edit the policy pattern so it **does not match** the exchange name and observe that no link is created.
2. Restore the pattern; test wrong credentials or wrong vhost **in the lab only**.
3. Distinguish auth errors from WAN and binding errors.
4. Inspect `federation_status`/node logs and fix the actual root cause.

**Pass:** Investigates along upstream → policy → resource → binding → link → consumer instead of increasing retries indefinitely.

## 18. Safe Operations and Rollout Strategy

A plan for bringing Federation into production should follow this order:

1. **Define semantics:** event replication or queue workload sharing? If every site needs a copy of each event, do not choose queue federation.
2. **Choose failure domains:** independent sites/clusters; avoid stretching a cluster over WAN just because multiple RabbitMQ nodes exist.
3. **Define ownership:** who manages upstream exchanges, downstream exchanges/queues, policies, TLS secrets, schemas, and ACLs?
4. **Pre-provision topology:** exchanges/queues/bindings at each site; choose appropriate queue types, TTL/DLX, and durability.
5. **Configure narrow links:** one upstream and a policy matching exact resources to transfer. Avoid broad regexes and unintended upstreams.
6. **Secure:** AMQPS, certificate verification, vhost-specific service accounts, egress/ingress firewalls, data residency.
7. **Select reliability:** `ack-mode=on-confirm` when required, source publisher confirms, message persistence, queue durability, idempotent consumers/outboxes.
8. **Test WAN outages:** buffer duration, internal queue resources, `expires`, `message-ttl`, backlog, and post-recovery catch-up.
9. **Monitor:** link status, backlog/lag, throughput, consumer ACKs, DLQs, business receipts.
10. **Phased rollout:** test → canary one exchange/binding → expand; prepare policy/link rollback without blindly deleting internal buffers holding needed data.
11. **Audit multi-site topology:** prevent loops, duplicate routes, upstream sets pointing to wrong clusters, and policy conflicts.
12. **Practice recovery:** upstream/downstream node failures, TLS rotation, reconfiguration, and source replay if needed.

### 18.1. Do Not Remove a Federation Policy Arbitrarily While Backlog Remains

Federation policies and upstream configurations are runtime parameters and can be changed while brokers run. However, deleting/changing a link can cause the internal upstream queue to be cleaned up per policy, or stop receiving queued messages. Before running `clear_policy` or changing `queue-type`/`resource-cleanup-mode`:

- Inspect backlog, in-flight messages, ACKs/confirms, and RPO goals.
- Check RabbitMQ version documentation for internal upstream queue lifecycle behavior.
- Schedule a cutover time and document recovery steps if messages must be preserved.
- Do not assume "clearing a policy just turns off the pipe" without affecting internal queues.

When testing on a test vhost with empty queues, you can remove the policy:

```bash
rabbitmqctl clear_policy lab-federate-events
rabbitmqctl clear_parameter federation-upstream east-origin
```

Exact admin command syntax can vary slightly by version/tool; check `rabbitmqctl help` and run only on environments you own.

## 19. Self-Check Questions

1. Why is Federation not the same as joining two brokers into one RabbitMQ cluster?
2. Which broker is **upstream** and which is **downstream** in an East → West flow?
3. Why are upstream parameters and federation policies usually configured on downstream?
4. Does exchange federation copy **all** messages from the upstream exchange in every situation?
5. In which direction are West bindings propagated to East, and with what consistency model?
6. Why might messages sent **before bindings/links are ready** not be forwarded by Federation later?
7. How does queue federation differ from exchange federation regarding **copy** versus **move**?
8. If East still has a local consumer, is a federated queue in West guaranteed to get that job?
9. Why does `basic.get` on a West queue not trigger pulling jobs from East?
10. When should you use Shovel instead of queue federation?
11. At what moment does `ack-mode=on-confirm` acknowledge upstream?
12. Why can `on-confirm` still produce duplicates after a WAN outage?
13. Does a publisher confirm ACK in East guarantee the West consumer processed the message successfully?
14. How do `expires` and `message-ttl` relate to the internal upstream queue?
15. Why does changing the internal buffer's `queue-type` require a data plan?
16. Should an upstream containing multiple URIs point to multiple nodes of **one cluster** or multiple independent clusters?
17. Why should you not open Erlang distribution ports between two brokers just to use Federation?
18. What is the default value of `max-hops`, and does it replace consumer deduplication?
19. How do you distinguish a non-matching policy error from a TLS/credential error?
20. Why might each site need different vhosts/ACLs and data retention?
21. How do you measure end-to-end East → West lag rather than just checking whether the link is "running"?
22. Under what condition is `clear_policy` unsafe if an internal upstream queue still has backlog?
23. If West needs to process older events from before Federation was enabled, what additional mechanism is needed?
24. When is Federation across a WAN a better choice than a single RabbitMQ cluster?

## References

- [RabbitMQ — Federation Plugin](https://www.rabbitmq.com/docs/federation)
- [RabbitMQ — Federated Exchanges](https://www.rabbitmq.com/docs/federated-exchanges)
- [RabbitMQ — Federated Queues](https://www.rabbitmq.com/docs/federated-queues)
- [RabbitMQ — Federation Reference: Upstream Parameters and Policies](https://www.rabbitmq.com/docs/federation-reference)
- [RabbitMQ — Distributed RabbitMQ: Federation, Clustering and Shovels](https://www.rabbitmq.com/docs/distributed)
- [RabbitMQ — Shovel Plugin](https://www.rabbitmq.com/docs/shovel)
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability)
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Policies and Operator Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control)
- [Spring AMQP — Sending Messages with RabbitTemplate](https://docs.spring.io/spring-amqp/reference/amqp/sending-messages.html)
- [Spring AMQP — Consuming Messages with @RabbitListener](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven.html)
