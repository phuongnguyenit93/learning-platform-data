# Tenant-Based Routing and Limits of Creating Too Many Queues in RabbitMQ

## 1. The Multi-Tenant Problem: Reaching the Right Recipient Without Overloading the Broker

A SaaS platform has thousands of **tenants** (customers/organizations) sharing the same service. Tenant `acme` sends order-creation requests, tenant `nova` emits payment events, and tenant `orbit` needs to receive notifications. Publishers and consumers can run within the same RabbitMQ cluster, yet two requirements must be solved:

1. **Accurate routing:** messages belonging to a tenant must reach the right processing stream, avoiding leaking or misprocessing another tenant's data.
2. **Bounded scaling:** the number of exchanges, queues, bindings, consumers, and replicas must not grow unboundedly with tenant count.

The seemingly simple solution is creating **one queue per tenant**. For a handful of tenants, this is intuitive. With tens of thousands of tenants, it can create too many topology resources and complicate declaration, monitoring, node recovery, and cluster operations.

Within the **Topology and Routing** chapter, this lesson guides architectural selection rather than forcing a single formula. Examples focus on RabbitMQ AMQP 0-9-1 with Java Client and Spring AMQP, then connect to publisher confirms, consumer acknowledgements, dead-letter/retry, quorum queues, security, load limits, and operations.

### Learning Objectives

- Distinguish **tenant identity**, **routing key**, **binding**, **vhost**, and **queue**.
- Compare dedicated queues per tenant, shared queues, and fixed **shard/bucket queues**.
- Estimate the number of queues, bindings, consumers, connections, and quorum replicas to manage.
- Understand why **routing is not a security boundary**, and how to protect data when sharing queues.
- Build Java/Spring AMQP publish/consume examples using authenticated tenant IDs.
- Practice, monitor, and migrate topology safely as tenant count grows.

## 2. Components Involved in Tenant-Based Routing

In RabbitMQ, a publisher does not "send directly to a tenant" via a dedicated security API. It sends messages to an **exchange** with a **routing key**; the exchange uses bindings to pick queues. Tenant ID is business data that the application must authenticate and enforce.

| Component | Example | Responsibility |
|---|---|---|
| Tenant identity | `acme` | Organization identity issued by authentication/management, never trusting unverified client-supplied strings. |
| Vhost | `/saas` or dedicated vhost | Topology namespace and RabbitMQ access-permission boundary. |
| Exchange | `saas.orders.events` | Entry point where publishers send messages; direct/topic/fanout determines routing rules. |
| Routing key | `tenants.acme.orders.created` | Key supplied by the publisher on **each publish**. |
| Binding | `tenants.acme.orders.*` | Routing rule from an exchange to a queue on a topic exchange. |
| Queue | `saas.acme.orders.q` | Resource storing and delivering messages to consumers. |
| Message header/body | `tenantId=acme`, `eventId=...` | Data for consumers to verify correctness and enforce business policies. |
| Consumer | Order processor | Reads messages from queues, executes business logic, ACKs/NACKs. |

**One tenant can have multiple queues, and one queue can hold messages for multiple tenants** if the architecture permits. A queue name does not establish tenant ownership on its own. The same queue name in two different vhosts refers to two distinct resources, though vhosts on the same cluster still share many underlying infrastructure resources.

### 2.1. Maintainable Routing Key Convention

Example using a **topic exchange**:

```text
tenants.<tenantKey>.<domain>.<event>

tenants.acme.orders.created
tenants.acme.orders.cancelled
tenants.nova.orders.created
tenants.nova.billing.paid
```

Binding `tenants.acme.orders.*` matches `tenants.acme.orders.created` and `tenants.acme.orders.cancelled`, and does **not** match `tenants.nova.orders.created`.

In a topic exchange, `*` matches **exactly one word** and `#` matches **zero or more words**, with dots separating words. If a tenant ID contains dots, spaces, `*`, or `#`, never concatenate that raw string into a routing key. Map the authenticated tenant ID to a **normalized tenant key** forming one stable segment; store this mapping in the tenant management system.

```mermaid
flowchart LR
    P["Publisher app<br/>Authenticated tenant"] -->|"tenants.acme.orders.created"| X{"Topic exchange<br/>saas.orders.events"}
    X -->|"tenants.acme.orders.*"| A[("saas.acme.orders.q")]
    X -->|"tenants.nova.orders.*"| N[("saas.nova.orders.q")]
    A --> AC["Acme consumer"]
    N --> NC["Nova consumer"]
```

The diagram shows **routing**; it does not prove an application or user is prevented from reading another tenant's queue. Security must be designed separately in authentication, RabbitMQ authorization, data protection, and business logic.

### 2.2. Do Not Confuse Payload Tenant ID with Routing Key

Suppose a message has body:

```json
{
  "eventId": "evt-acme-001",
  "tenantId": "acme",
  "eventType": "OrderCreated",
  "orderId": "ORD-1001"
}
```

If a publisher sends this body with routing key `tenants.nova.orders.created`, **the RabbitMQ topic exchange still routes by the publish command's routing key**, without inspecting the `tenantId` field to correct the mistake. Consumers or middleware must detect the inconsistency; better yet, publishers should derive the key solely from an **authenticated tenant context** and validate the payload's tenant ID against it.

## 3. Three Common Topology Patterns

### 3.1. Pattern A — One or More Dedicated Queues Per Tenant

```text
Exchange: saas.orders.events (topic)
    tenants.acme.orders.*  -> saas.acme.orders.q
    tenants.nova.orders.*  -> saas.nova.orders.q
    tenants.orbit.orders.* -> saas.orbit.orders.q
```

**Pros:** per-tenant backlog and consumers are easy to see; prefetch, queue length, TTL/DLX, and processing rate can be tuned separately; easy to isolate retries and clean up one tenant's resources without directly impacting other tenants' queues.

**Cons:** queue/binding count grows linearly with tenants; if each queue has its own consumers, consumer/channel counts also rise. Quorum queues add replica, disk, and Raft overhead; declares, policies, alarm monitoring, backup/restore, and node recovery become harder at extreme topology scale.

**Best suited for:** few tenants; VIP tenants with dedicated SLAs; high-traffic tenants; or workloads needing queue-level backlog separation for clear operational/compliance reasons.

### 3.2. Pattern B — Shared Queue Across Multiple Tenants

```text
Exchange: saas.orders.events (topic)
    tenants.*.orders.created -> saas.orders.shared.q
    tenants.*.orders.cancelled -> saas.orders.shared.q
```

Multiple tenants send events into one queue; consumers read messages and use the **trusted `tenantId`** to target the right database, schema, tenant context, and business policy.

**Pros:** very few queues and bindings; easy to scale a single consumer pool to total load; simplifies topology for thousands of low-traffic tenants.

**Cons:** one high-volume tenant can cause **noisy neighbor** effects: hogging queue space/consumers and raising latency for others. Queue-level TTL, max length, dead-lettering, and prefetch apply to the **shared queue**, rather than enforcing per-tenant fairness quotas. An accidental purge/delete impacts all tenants with data in the queue.

**Best suited for:** many low-to-medium traffic tenants sharing retention and processing policies; acceptable to share backlogs provided the app enforces **rate limiting, context validation, and fairness monitoring**.

### 3.3. Pattern C — Partitioning Tenants Across a Fixed Number of Shard Queues

Instead of one queue per tenant, the application maps each tenant to one of **N shards**. For example, N = 4:

```text
tenant acme  -> shard 0 -> saas.orders.shard.0.q
tenant nova  -> shard 3 -> saas.orders.shard.3.q
tenant orbit -> shard 1 -> saas.orders.shard.1.q
...
```

```mermaid
flowchart LR
    P["Publisher<br/>tenant context"] --> H["Shard mapper<br/>stable hash / registry"]
    H -->|"shard.0.orders"| X{"Direct exchange<br/>saas.orders.sharded"}
    H -->|"shard.1.orders"| X
    H -->|"shard.2.orders"| X
    H -->|"shard.3.orders"| X
    X --> S0[("shard.0.q")]
    X --> S1[("shard.1.q")]
    X --> S2[("shard.2.q")]
    X --> S3[("shard.3.q")]
```

With this approach, the topology needs only about **N queues + N bindings** for an event group when publishers pick the shard and emit routing key `shard.<n>.orders`. Authenticated tenant IDs must travel in payload/headers, and consumers **must always verify** tenant context before processing. Shard queues can still suffer intra-shard noisy neighbors, but they contain the blast radius compared to **one queue for all tenants**.

**Important note:** never arbitrarily change N or the hash function while messages remain in flight. The same tenant could map to a different shard during migration, altering **per-tenant processing order** and forcing duplicate handling. Use versioned mapping algorithms, a registry, or a planned rebalancing workflow.

### 3.4. Comparing the Three Options

| Criterion | Queue/tenant | One shared queue | N shard queues |
|---|---|---|---|
| Queue count for T tenants | T × queue types per tenant | Nearly constant per workload | N × queue types |
| Observing per-tenant backlog | Directly on the queue | Needs app-level metrics | Needs per-tenant metrics inside each shard |
| Isolating consumer congestion | Better at queue level | Low | Medium, shards isolated from each other |
| Per-tenant queue length/TTL limits | Configurable per queue | No natural per-tenant limit | Usually applied per shard |
| Broker resource cost | High if tenant count is large | Lowest by queue count | Bounded by N |
| Re-reading history after ACK | No | No | No |
| Risk of wrong-tenant bugs in code | Still requires validation | High without tenant validation | Still requires tenant validation |
| Migration as tenants grow | Move queues/consumers | Split workloads, change routing | Rebalance mapping and handle in-flight messages |

If **historical replay** per tenant after consumer completion is required, evaluate **streams** with retention/offsets and appropriate partition design; neither shared queues nor per-tenant queues turn into replayable event logs after ACK.

## 4. Why Creating Too Many Queues Becomes a Problem

A queue is not just a string name in RabbitMQ. Each queue carries metadata, ready/unacked state, storage history, management processes, and binding relationships; depending on queue type, it also involves leaders, replicas, and replication logs.

### 4.1. Estimating Resource Counts

Suppose a platform has **2,000 tenants**, and each tenant gets:

- 1 queue for business events;
- 1 retry queue;
- 1 dead-letter queue.

Then:

```text
Queue count ≈ 2,000 tenants × 3 queues/tenant = 6,000 queues
```

If **each primary queue** is a 3-replica quorum queue, the 2,000 primary queues alone correspond to roughly **6,000 replica placements** across nodes. If all 6,000 queues are 3-replica quorum queues, the theoretical placement count is **18,000 replicas**, before counting exchanges, bindings, consumers, channels, indices, metadata, Raft load, and message data.

Replica counts do not equal exact process counts or RAM figures; actual overhead depends on RabbitMQ version, configuration, queue type, and workload. Still, it shows **queue count can become a dominant design constraint** even when each tenant emits very few messages.

### 4.2. Where Overhead Accumulates

| Resource | Why high counts create impact | Observable consequences |
|---|---|---|
| Queue metadata and runtime | Each queue must be managed inside the broker | Higher memory/CPU usage and topology complexity |
| Bindings | Many rules to store, manage, and evaluate | Harder routing inspection, slower or heavier declare/bind operations |
| Quorum queue members | Replication logs, consensus, disk/network | Slower node recovery and cluster membership changes |
| Consumers, channels, connections | Listeners/connections consume broker resources and app threads | Spike in channels/consumers, connection churn |
| Metrics and Management UI | Many series/objects to collect and render | Sluggish dashboards, high cardinality, hard-to-operate alerts |
| Policies/permissions | Lifecycle and config across many tenants | Risk of tenant mix-ups, deleting wrong queues, overly broad permissions |
| Backlog and retry/DLQ | Backlogs scattered across thousands of queues | Hard to assess total processing debt and plan capacity |

**There is no universal "max X queues" threshold for every RabbitMQ cluster.** Sustainable queue counts depend on queue type, replicas, message rate/size, consumer count, metrics, disk, CPU, node count, and configuration. Benchmark and test at near-production scale/traffic rather than extrapolating from a small lab.

### 4.3. Common Mistake: Every Tenant × Every Event Type × Every Version

Creating separate queues per **tenant**, **domain**, **event type**, and **retry tier** multiplies queue count across dimensions. For example:

```text
T=5,000 tenants, D=4 domains, R=3 queue/path types
Q ≈ T × D × R = 60,000 queues
```

Adding error/retry queues per main queue pushes counts even higher. Verify whether a tenant truly needs a **dedicated queue per event type**, or whether one domain queue with valid routing/filtering suffices.

## 5. Accurate Routing Does Not Equal Security Isolation

### 5.1. Routing Keys Are Not Access Controls

A consumer with `read` permission on a multi-tenant queue can read messages from **any tenant in that queue**. RabbitMQ does not filter messages by the SaaS user's tenant ID automatically. Likewise, if a publisher has write access to a shared exchange without routing key restrictions, it can attempt to send messages bearing another tenant's key.

Never rely on the argument "this queue is named `acme`, so only acme can read the data". Answer:

- **Who authenticated the tenant?** Did the API gateway/service extract tenant identity from a verified token/session/claims or from an arbitrary user-supplied string?
- **Who can publish to the exchange?** Does each tenant have separate credentials or only trusted backend services?
- **Who can read the queue?** Does a shared processing app read all tenants' data or does each tenant run its own consumer?
- **Who enforces downstream data partitioning?** After popping a message, does the consumer prevent reading/writing another tenant's database, bucket, schema, or endpoint?

### 5.2. Three Isolation Tiers

| Design | Actual boundary | What still must be protected |
|---|---|---|
| **Dedicated vhost per tenant** | Separates exchange/queue/binding namespaces and RabbitMQ permissions per vhost | Vhosts on the same node/cluster still share CPU/RAM/disk; needs solid user permissions and governance |
| **Shared vhost, dedicated queues** | Allows resource permissions by name/regex and separates backlogs | Vhost is shared; bad credentials/regexes or overly permissive publishers remain dangerous |
| **Shared vhost, shared/shard queues** | Isolation relies mainly on application logic and data-access policies | Shared consumer reads multiple tenants; must enforce tenant context, rate limits, idempotency, and data isolation |

A vhost **is not a dedicated physical server**. When strict **resource isolation, separate blast radius, or special compliance** is required, separate clusters/brokers per tenant group may be necessary rather than merely adding vhosts.

### 5.3. RabbitMQ Permissions and Topic Permissions

RabbitMQ enforces `configure`, `write`, and `read` permissions per vhost/resource. With topic exchanges, the broker can also restrict **topic routing keys** via topic permissions when properly configured for your version and auth backend. Still, never treat a binding key or routing key alone as an access-control list.

A clean role separation:

1. **Provisioning principal:** creates exchanges, queues, and bindings per approved tenant list.
2. **Publisher principal:** sends to required exchanges, subject to appropriate permissions/routing restrictions.
3. **Consumer principal:** reads only assigned queues, or a shared worker reads shard queues and enforces tenant isolation in app logic.
4. **Operator principal:** monitors and updates policies through controlled procedures, never using application accounts for cluster administration.

If each tenant connects directly to RabbitMQ with its own credentials, pay special attention to per-tenant permission isolation. If only trusted backends connect, validate tenant identity on ingress requests and ensure **nobody can publish messages with a client-chosen tenant key**.

### 5.4. Secure Tenant Authentication Flow

```mermaid
flowchart LR
    U["HTTP request<br/>tenant claim"] --> A["Authn/Authz<br/>verify token + membership"]
    A --> M["Resolve canonical tenantKey<br/>from trusted registry"]
    M --> P["Publisher computes shard/key"]
    P --> X{"RabbitMQ exchange"}
    X --> Q[("Tenant/shared/shard queue")]
    Q --> C["Consumer validates tenant context<br/>and enforces tenant isolation in DB"]
    C --> DB[("Tenant-scoped storage")]
```

Tenant context must come from a **verified identity**, not solely from `tenantId` in JSON or a header from an untrusted source. Headers set by trusted services help operations, though a header itself provides no cryptographic authentication.

## 6. Designing Shard Queues That Do Not Scale Linearly with Tenants

### 6.1. Mapping Tenants to Shards

Suppose `SHARD_COUNT=4`, using deterministic mapping:

```text
shardId = floorMod(stableHash(canonicalTenantKey), 4)
routingKey = "orders.shard." + shardId
```

For illustration in Java, `String.hashCode()` combined with `Math.floorMod` avoids negative numbers. **In production, freeze the algorithm and mapping version**, because changing shard counts, languages, or hash functions can move a tenant to a different shard. When controlled rebalancing is needed, store `tenantKey → shardId` in a registry rather than recomputing everything via modulo.

### 6.2. Topology for Four Shards

```text
Exchange: saas.orders.sharded    type=direct, durable=true

Binding "orders.shard.0" -> saas.orders.shard.0.q
Binding "orders.shard.1" -> saas.orders.shard.1.q
Binding "orders.shard.2" -> saas.orders.shard.2.q
Binding "orders.shard.3" -> saas.orders.shard.3.q
```

Publishers must send the **shard routing key**, while placing the verified `tenantId` in payload/headers. Each shard queue holds messages from multiple tenants. Consumers process by tenant ID, verify permissions, and store data in the right tenant's space.

This differs from a `topic exchange` with **per-tenant bindings** pointing to bucket queues. That alternative keeps queue counts fixed, yet **binding counts still grow with tenants**. When you want to bound both queue count **and binding count**, publishers can select the shard and publish to a direct exchange with a fixed set of bindings as shown.

### 6.3. Do Not Implicitly Promise Fair Distribution

Hashing can spread tenant counts fairly evenly, yet **does not guarantee even traffic**. One tenant generating 100x the traffic of others can overload its assigned shard. Additional safeguards:

- Record messages/sec and backlog/latency **per tenant**, not only per shard.
- Rate-limit producers by tenant or service tier.
- Bound concurrent in-flight work per tenant in consumer/worker pools.
- Isolate ultra-high-traffic tenants into dedicated queues or a separate shard group when telemetry justifies it.
- Execute planned rebalancing when tenant counts or load distributions shift.

**Queue prefetch limits unacked deliveries per consumer**, not per-tenant fairness quotas. Similarly, `x-max-length` and `overflow` apply to the queue/shard, without knowing which tenant exceeded its quota.

## 7. Java Client Example: Publisher Selects Shard from Authenticated Tenant

This example uses RabbitMQ Java Client (AMQP 0-9-1), Java 17+, and `RABBITMQ_URI` pointing to the target broker/vhost. The code demonstrates creating a four-shard topology and publishing a message; it is **not** JWT tenant authentication code. The `canonicalTenantKey` variable must be supplied by an **authentication/tenant registry component** before calling publish.

### 7.1. Declaring Fixed Topology

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.util.Map;

public class ShardTopology {
    static final String EXCHANGE = "saas.orders.sharded";
    static final int SHARD_COUNT = 4;

    public static void main(String[] args) throws Exception {
        String uri = System.getenv("RABBITMQ_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Missing RABBITMQ_URI");
        }
        ConnectionFactory factory = new ConnectionFactory();
        factory.setUri(uri);

        try (Connection connection = factory.newConnection();
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                EXCHANGE, BuiltinExchangeType.DIRECT, true
            );
            for (int shard = 0; shard < SHARD_COUNT; shard++) {
                String queue = "saas.orders.shard." + shard + ".q";
                String key = "orders.shard." + shard;
                channel.queueDeclare(
                    queue, true, false, false,
                    Map.of("x-queue-type", "classic")
                );
                channel.queueBind(queue, EXCHANGE, key);
            }
            System.out.println("Created 4 queues and 4 bindings");
        }
    }
}
```

The example declares **durable classic queues** so it runs easily in a simple lab. If HA is required, evaluate quorum queues, sufficient nodes/replicas, and corresponding quorum costs; you cannot change an existing queue's type merely by editing `x-queue-type`.

### 7.2. Publishing with Shard Key and Tenant Metadata

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import java.nio.charset.StandardCharsets;
import java.util.Map;

public final class TenantShardPublisher {
    private static final String EXCHANGE = "saas.orders.sharded";
    private static final int SHARDS = 4;

    // Only accept tenantKey issued by a trusted auth/tenant registry.
    private static int shardFor(String canonicalTenantKey) {
        if (canonicalTenantKey == null ||
            !canonicalTenantKey.matches("[a-z0-9-]{1,32}")) {
            throw new IllegalArgumentException("Invalid tenant key");
        }
        // Demo: keep hash function and SHARDS identical across runs.
        return Math.floorMod(canonicalTenantKey.hashCode(), SHARDS);
    }

    public static void publish(
        Channel channel,
        String trustedTenantKey,
        String eventId
    ) throws Exception {
        int shard = shardFor(trustedTenantKey);
        String routingKey = "orders.shard." + shard;

        String json = """
            {"eventId":"%s","tenantId":"%s","eventType":"OrderCreated"}
            """.formatted(eventId, trustedTenantKey);

        AMQP.BasicProperties props = new AMQP.BasicProperties.Builder()
            .messageId(eventId)
            .contentType("application/json")
            .deliveryMode(2)
            .headers(Map.of("tenant-id", trustedTenantKey))
            .build();

        channel.confirmSelect(); // Demo single-channel publisher
        channel.basicPublish(
            EXCHANGE, routingKey, true,
            props, json.getBytes(StandardCharsets.UTF_8)
        );
        channel.waitForConfirmsOrDie(5_000);
        // Production: handle basic.return to detect unroutable messages.
    }
}
```

Important notes:

1. Never invoke this with an unvalidated `tenantId` pulled directly from client JSON; always use the authenticated tenant context.
2. `String.hashCode()` is an illustrative mapping; the hash function and shard count must be **versioned** when deployed across services/languages.
3. `mandatory=true` detects unroutable messages only if the application registers a **ReturnListener** and handles `basic.return`. A publisher confirm `ack` can still arrive even if the message could not be routed.
4. `waitForConfirmsOrDie` waits for publisher confirms, **not** for consumer completion. If confirms are lost, retries can create duplicates; use `eventId` and idempotency.
5. Do not call `confirmSelect` per message in high-throughput systems; enable it once on a properly managed publisher channel and pipeline confirms by sequence number/correlation.

### 7.3. Consumer Processing the Right Tenant

```java
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.LongString;
import java.nio.charset.StandardCharsets;
import java.util.Map;

channel.basicQos(20);
channel.basicConsume(
    "saas.orders.shard.0.q",
    false, // manual consumer acknowledgement
    (consumerTag, delivery) -> {
        long tag = delivery.getEnvelope().getDeliveryTag();
        try {
            Map<String, Object> headers =
                delivery.getProperties().getHeaders();
            Object tenantValue =
                headers == null ? null : headers.get("tenant-id");
            // AMQP field-table strings may be returned as LongString by the client.
            String tenantKey;
            if (tenantValue instanceof LongString value) {
                tenantKey = value.toString();
            } else if (tenantValue instanceof String value) {
                tenantKey = value;
            } else {
                throw new IllegalArgumentException(
                    "Missing or malformed tenant-id header"
                );
            }
            if (!tenantKey.matches("[a-z0-9-]{1,32}")) {
                throw new IllegalArgumentException("Invalid tenant key");
            }
            String body = new String(
                delivery.getBody(), StandardCharsets.UTF_8
            );
            // Production: parse schema, match tenantId in body,
            // tenant registry, domain authorization, and dedup eventId.
            // Execute transaction in the right tenant's storage, commit before ACK.
            processForTenant(tenantKey, body);
            channel.basicAck(tag, false);
        } catch (Exception error) {
            // Needs explicit retry/DLX/DLQ for transient vs. permanent errors.
            channel.basicNack(tag, false, false);
        }
    },
    consumerTag -> { }
);
```

`processForTenant(...)` is a **hypothetical business function** marking where checks and processing belong; implement it against your tenant registry/database and application authorization. The snippet does not authenticate headers against malicious producers on its own: allow only **trusted publisher principals** to write to the exchange, while verifying schema/tenant context in consumers. Without a configured DLX/binding, `basicNack(requeue=false)` can discard the message.

A consumer receiving messages for a shard does not ensure per-tenant fairness within the shard. You can separate executors or use bounded internal per-tenant queues, but never ACK before the real transaction commits.

## 8. Spring AMQP Example: Sharded Topology and Tenant-Aware Processing

Spring AMQP manages `DirectExchange`, `Queue`, and `Binding` via `Declarables` beans, alongside `RabbitTemplate` and listener containers. With Spring Boot, connection/vhost, publisher confirms, and permissions can be managed through deployment configuration.

### 8.1. Creating Four Shard Queues via Declarables

```java
import java.util.ArrayList;
import java.util.List;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarable;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class TenantShardedTopologyConfig {
    public static final String EXCHANGE = "saas.orders.sharded";
    public static final int SHARDS = 4;

    @Bean
    public Declarables shardedTopology() {
        DirectExchange exchange = new DirectExchange(
            EXCHANGE, true, false
        );
        List<Declarable> objects = new ArrayList<>();
        objects.add(exchange);

        for (int shard = 0; shard < SHARDS; shard++) {
            Queue queue = QueueBuilder
                .durable("saas.orders.shard." + shard + ".q")
                .withArgument("x-queue-type", "classic")
                .build();
            objects.add(queue);
            objects.add(
                BindingBuilder.bind(queue)
                    .to(exchange)
                    .with("orders.shard." + shard)
            );
        }
        return new Declarables(objects);
    }
}
```

The example assumes an appropriately configured `RabbitAdmin` auto-declares these objects. In production, topology provisioning permissions can be separated from publish/consume permissions and managed through a deployment pipeline. An existing queue with incompatible type or arguments can cause `PRECONDITION_FAILED`; adding or changing shards requires a plan instead of deleting queues holding messages.

### 8.2. Publisher Uses Only Authenticated Tenant Keys

```java
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class TenantOrderPublisher {
    private final RabbitTemplate rabbitTemplate;

    public TenantOrderPublisher(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    // trustedTenantKey is resolved from a verified auth context.
    public void publishOrderCreated(
        String trustedTenantKey, String eventId, String json
    ) {
        if (trustedTenantKey == null ||
            !trustedTenantKey.matches("[a-z0-9-]{1,32}")) {
            throw new IllegalArgumentException("Invalid tenant key");
        }
        int shard = Math.floorMod(
            trustedTenantKey.hashCode(),
            TenantShardedTopologyConfig.SHARDS
        );
        String routingKey = "orders.shard." + shard;

        rabbitTemplate.convertAndSend(
            TenantShardedTopologyConfig.EXCHANGE,
            routingKey,
            json,
            message -> {
                var props = message.getMessageProperties();
                props.setMessageId(eventId);
                props.setContentType("application/json");
                props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                props.setHeader("tenant-id", trustedTenantKey);
                return message;
            }
        );
    }
}
```

Here, `json` must be serialized/validated from service-controlled data, and the `tenantId` inside it must match **trustedTenantKey**. If a producer forwards raw client JSON unchecked, computing the shard from a trusted tenant still fails to stop tenant spoofing inside the **business body**.

For reliable sending, Spring Boot configuration may include:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
```

In addition, set `mandatory` and handle confirms, returns, and correlation/timeouts on `RabbitTemplate`; these flags alone do not guarantee messages entered queues or consumers processed them. To bridge database transactions and reliable event publishing, use a **transactional outbox**.

### 8.3. Listener Reading Shard Queues

```java
import java.nio.charset.StandardCharsets;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ShardOrderListener {
    @RabbitListener(queues = {
        "saas.orders.shard.0.q",
        "saas.orders.shard.1.q",
        "saas.orders.shard.2.q",
        "saas.orders.shard.3.q"
    })
    public void handle(Message message) {
        Object header = message.getMessageProperties()
            .getHeaders().get("tenant-id");
        String tenantKey = header == null ? "" : header.toString();
        if (!tenantKey.matches("[a-z0-9-]{1,32}")) {
            throw new IllegalArgumentException("Invalid tenant context");
        }

        String json = new String(
            message.getBody(), StandardCharsets.UTF_8
        );
        // Production: match body tenantId, check tenant registry,
        // eventId/schema, business permissions, and idempotent transaction.
        processBusinessEvent(tenantKey, json);
    }

    private void processBusinessEvent(String tenantKey, String json) {
        // Extension point: transaction/commit in the right tenant's data store.
        // Example intentionally performs no real side effect.
        System.out.println("Received tenant=" + tenantKey);
    }
}
```

The listener illustrates message lifecycle only. In Spring AMQP, `AcknowledgeMode.AUTO` normally lets the container ACK after the method returns cleanly, **different from AMQP `autoAck=true`**. If business side effects require a database commit, commit before letting the listener return/ACK. If the listener throws an exception, reject/requeue, retry, and DLQ configuration must be controlled to prevent hot loops.

**Do not treat the `tenant-id` header as standalone authentication proof:** a RabbitMQ field-table header is metadata sent by a publisher; consumers must only accept messages from trusted sources and check the body/tenant registry before accessing tenant-specific data.

### 8.4. Comparison with Spring Per-Tenant Topic Routing

If only a small number of tenants need dedicated queues, Spring AMQP can declare:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;

TopicExchange exchange = new TopicExchange(
    "saas.orders.events", true, false
);
Queue acme = QueueBuilder.durable("saas.acme.orders.q").build();
Queue nova = QueueBuilder.durable("saas.nova.orders.q").build();

Declarables topology = new Declarables(
    exchange, acme, nova,
    BindingBuilder.bind(acme).to(exchange)
        .with("tenants.acme.orders.*"),
    BindingBuilder.bind(nova).to(exchange)
        .with("tenants.nova.orders.*")
);
```

This is an **illustrative configuration snippet**, not a complete `@Bean`. For dynamic tenant onboarding, never create/bind resources on every HTTP request: use a controlled provisioning workflow, handle duplicate creations, and reclaim resources when tenants offboard.

## 9. Operational Policies to Prevent Queue Explosion

### 9.1. Resources Should Not Be Created on the Hot Path

A normal publisher **should not call `queueDeclare` and `queueBind` on every message send** using a request-supplied tenant name. Doing so opens the door to topology explosion, declaration races, overly broad permissions, and even resource-exhaustion attacks if callers control tenant IDs.

Suitable options:

1. **Controlled provisioning:** create queues/vhosts only after a tenant is provisioned and passes quota checks.
2. **Fixed shared/sharded topology:** deploy queues/bindings once, then publishers simply publish to the computed shard key.
3. **Conditional dedicated allocation:** high-traffic/high-SLA tenants migrate to dedicated queues via a controlled workflow.
4. **Resource cleanup:** when a tenant offboards, reconcile backlogs, DLQs, retention, and legal requirements before deletion.

Avoid deleting queues that "show no traffic" based on a single snapshot. A queue may hold rare yet critical tasks, or await scheduled batch consumers.

### 9.2. Vhost Limits, Policies, and Quotas

RabbitMQ supports **vhost limits** for certain resource types (e.g., queue or connection counts per supported version/feature), plus policies/operator policies to bound queue length, TTL, DLX, and managed attributes. Verify exact syntax, features, and scope for your deployed RabbitMQ version.

Crucially, **queue-level quotas are not automatically tenant-level quotas**:

| Mechanism | Controls | Does not automatically control |
|---|---|---|
| Vhost queue/connection limit | Resources inside the vhost | How much traffic one tenant consumes inside a shared queue |
| `x-max-length`, `x-max-length-bytes` | Backlog of one queue | Per-tenant message counts inside that queue |
| Publisher rate limit in API/app | Publish requests per tenant | Consumer lag if downstream is unthrottled |
| Consumer prefetch/concurrency | Unacked deliveries and parallelism | Automatic fairness across all tenants |
| DLX/DLQ | Path for failed/expired messages per config | Unconditional retry limits or tenant authentication |
| Separate vhost | Namespace and RabbitMQ permissions | Physical CPU/RAM/disk isolation on the same broker |

When strict SLOs apply to VIP tenants, combine dedicated queues, dedicated worker pools, and dedicated publish/consume quotas; if true fault-domain isolation is required, consider separate clusters or brokers.

### 9.3. Quorum Queues: Count Replicas Before Multiplying Queues

With quorum queues, do not pick a "one quorum queue per tenant" topology just because every tenant needs reliability. You can use **a fixed number of sharded quorum queues** that satisfy replication and majority rules, while still evaluating **noisy neighbors, ordering, tenant privacy, and DLQs**.

Increasing queue and replica counts affects leader distribution, replication traffic, disk, node recovery, and administrative operations. If every tenant truly needs its own replicated queue, justify the requirement and benchmark at target scale.

For streams, creating a dedicated stream for every tenant carries similar costs; one shared stream or a set of partitions/super stream may fit better if workloads need replay. Partitioning/offsets alone do not provide per-tenant access control or global ordering across partitions.

## 10. Backpressure, Retries, and Dead-Lettering in Shared/Shard Queues

### 10.1. Noisy Neighbors Alter Other Tenants' Latency

Suppose a shard holds 100 tenants, and one tenant generates 80% of incoming messages. Remaining tenants can face long delays even if each sends very few messages. Increasing prefetch and concurrency does not always help: if consumers share an already saturated database pool, adding workers increases waiting time and memory consumption.

Consider in your design:

- **Ingress rate limiting:** cap events/sec per tenant based on plan tier and event type.
- **Bounded in-flight work:** limit concurrent tasks per tenant being processed or awaiting downstream calls.
- **Fair scheduling:** if SLAs require it, allocate worker slots per tenant/group; RabbitMQ does not maintain per-tenant fair sub-queues inside a shared queue.
- **VIP tenant isolation:** move high-traffic tenants to dedicated queues or worker pools when measurements justify it.
- **Backpressure to publishers:** slow down when queue/shard backlogs exceed thresholds and confirms slow down, avoiding exhausting heap and disk.

Note: popping messages from a queue into in-memory application buffers bypasses broker backpressure. Do not ACK and hold work solely in RAM without durable storage. Prefer committing/persisting work safely before ACKing.

### 10.2. Retry/DLQ in a Multi-Tenant Environment

An invalid event from tenant `acme` must not trap an entire shard in a hot `nack(requeue=true)` loop, burning resources and delaying valid events from tenant `nova`.

A typical processing workflow includes:

1. Classify **transient** errors (downstream timeout) vs. **permanent** errors (bad schema, unauthorized tenant).
2. Retry with **limits and backoff**, considering one or a few retry queues per shard/workload group.
3. Once limits are exceeded, route to a **DLQ** with `eventId`, trusted tenant identity, error category, and diagnostic metadata without casually logging sensitive payloads.
4. DLQ replay tools **must check tenant authorization**; never let one tenant arbitrarily replay another tenant's messages.

With a **shared DLQ**, while queue count is smaller, viewing messages and running replays can affect multiple tenants. With **per-tenant DLQs**, isolation is easier yet resource counts grow. A middle ground is per-shard DLQs paired with tenant-authorized dashboards/replay tools.

### 10.3. Delivery Guarantees Remain Independent of Topology

```mermaid
sequenceDiagram
    participant P as Publisher
    participant B as RabbitMQ
    participant W as Shard consumer
    participant DB as Tenant-scoped DB
    P->>B: basic.publish(tenant context + routing key)
    B-->>P: publisher confirm
    B->>W: deliver(message)
    W->>W: validate tenant + eventId
    W->>DB: idempotent transaction in right tenant
    DB-->>W: commit succeeded
    W-->>B: basic.ack
```

A publisher confirm states the broker accepted responsibility per queue semantics; it does **not** mean the consumer committed. A lost consumer ACK after commit can cause redelivery; a lost confirm after the broker accepted the message can cause publisher retries creating duplicates. That is why you need stable `eventId`s, idempotency keyed by **(tenantId, eventId)** if IDs are not globally unique, and transactional outbox/inbox when required.

## 11. Migrating from Queue-Per-Tenant to Shard Queues

Suppose a platform starts with 300 tenants, one queue each. When scaling to 5,000 tenants, the broker has to manage too many queues and consumers. Switching all publishers to shard routing in a single deploy risks lost, duplicated, or out-of-order messages.

### 11.1. Step-by-Step Plan

1. **Audit:** export **operations-managed** lists of queues/bindings/consumers, backlog counts, throughput, and `Ready/Unacked` per tenant; identify tenants with special SLAs/retention.
2. **Provision new targets:** declare `saas.orders.sharded` and N fixed shard queues/bindings. Verify queue types, durability, publisher confirms, DLX, and permissions.
3. **Version routing:** introduce `routingVersion` or a tenant → shard registry with controlled rollout/cutover. Producers and consumers understand both old and new formats during transition.
4. **Stand up new consumers:** workers reading shard queues, validating tenants, deduplicating `eventId`, querying tenant-scoped DBs, and handling retries.
5. **Cut over publishers gradually:** per tenant/batch rather than all at once; monitor publish/confirm/return counts, backlogs, and business outcomes.
6. **Handle in-flight messages:** let old queues drain or use a verified bridge. If dual-publishing, tolerate duplicates and reconcile; never assume RabbitMQ moves existing messages to new topology automatically.
7. **Reconcile and clean up:** confirm zero unacked messages, pending retries/DLQs, or missed events; delete old queues only after meeting acceptance criteria and retention rules.

### 11.2. Risks to Accept or Mitigate

| Migration risk | Example | Mitigation |
|---|---|---|
| Per-tenant ordering shift | Old event sits in dedicated queue while new event travels through shard and finishes earlier | Controlled drain/brief pause or sequence/version + ordering logic |
| Duplicate publishes | Event emitted to both old and new paths | Dedup by `tenantId + eventId`, outbox, reconciliation |
| Inconsistent mapping | Publisher A uses 4 shards, publisher B uses 8 shards | Shared routing registry/version, coordinated rollout |
| Missing new bindings | Publisher confirms yet messages miss the right queue | `mandatory`/returns, routing integration tests |
| Wrong tenant context | Header, body, and auth mapping mismatch | Validate at ingress, publisher, and consumer; anomaly checks |
| Data loss deleting old queues | Unhandled Ready, Unacked, or DLQ backlog | Never delete before draining/reconciling and sign-off |

**Keeping a tenant on one shard does not guarantee strict per-tenant ordering** if multiple consumers on that shard process concurrently. If strict sequential processing per `tenant/orderId` is required, use serialization, appropriate partitioning, or downstream concurrency control.

## 12. Hands-On Lab: Two Tenants, Then Scaling with Shards

### 12.1. Preparing the Lab RabbitMQ Instance

Use a **lab** broker/vhost, RabbitMQ Management UI (typically `http://localhost:15672` with management plugin enabled), and an account authorized to create exchanges/queues/bindings, publish, and consume. Never touch production queues or real data.

Create two mock tenants `acme` and `nova`. You do not need real RabbitMQ users per tenant in this lab; instead, the lab verifies routing first and analyzes security boundaries separately.

### 12.2. Part A — Dedicated Queue Per Tenant

1. Under **Exchanges**, create `saas.orders.events` of type **topic**, durable.
2. Under **Queues and Streams/Queues**, create `saas.acme.orders.q` and `saas.nova.orders.q`, durable, in the same vhost.
3. Open exchange details and create two bindings:

```text
source exchange: saas.orders.events (topic)
binding to saas.acme.orders.q: tenants.acme.orders.*
binding to saas.nova.orders.q: tenants.nova.orders.*
```

4. Publish a message with routing key `tenants.acme.orders.created`:

```json
{
  "eventId": "evt-acme-lab-01",
  "tenantId": "acme",
  "eventType": "OrderCreated",
  "orderId": "ORD-A-01"
}
```

5. Publish a similar message with `tenantId=nova`, a different `eventId`, and routing key `tenants.nova.orders.created`.
6. With no consumers running, **each corresponding queue** should increase `Ready` by one message. Change the routing key to `tenants.acme.orders.cancelled` to confirm the acme queue receives it because `*` matches one event segment.

### 12.3. Part B — Test a Mismatch to Understand Broker Boundaries

In your **isolated lab environment**, publish with routing key `tenants.acme.orders.created` while the JSON payload contains `"tenantId":"nova"`.

**Result to explain:** the broker topic exchange still routes into the **acme queue** because it matches the routing key, without parsing and validating `tenantId` inside the JSON. A secure consumer must **reject or quarantine** messages with mismatched tenant context, log a security event, and never write to the wrong tenant's database.

This is not demonstrating how to bypass RabbitMQ access control: the lab user already had publish rights to the exchange. In production, restrict publisher credentials and enforce authentication/authorization before constructing routing keys.

### 12.4. Part C — Switching to Four Fixed Shards

1. Create direct exchange `saas.orders.sharded` and 4 queues `saas.orders.shard.0.q` through `saas.orders.shard.3.q`.
2. Create four exact bindings `orders.shard.0` through `orders.shard.3`.
3. In Java/Spring code, take the authenticated tenant key, compute its shard with the same algorithm, and publish with the corresponding routing key; include tenant ID in headers/body.
4. Observe which queue increments `Ready`, comparing against the computed shard. Try 20 simulated tenants: the queue count remains **4**, rather than growing to 20.
5. Observe limitations: if tenants have uneven traffic, one shard can still accumulate a larger backlog than others.

**Order-independent UI verification:** if consumers are running or you use Get messages with Ack mode consuming messages, `Ready=0` immediately after publish can be normal. Check the requeue/ack mode carefully and inspect deliver/ack metrics.

### 12.5. Observation Log Table

| Criterion | Dedicated queues (2 tenants) | Four shard queues |
|---|---|---|
| Lab queue count | 2 | 4 |
| Scaling to 1,000 tenants | ~1,000 queues if one queue per tenant | Still 4 queues for the same workload |
| Routing acme messages | Via acme topic binding | Publisher selects acme's shard |
| Must consumer verify tenant context? | Yes | Yes, especially critical |
| Per-tenant backlog in UI | Directly observable | Requires per-tenant application metrics |
| High-volume tenant affects others | Less at queue level | Can impact co-located tenants on same shard |

## 13. Observability, Alerting, and Diagnostics

### 13.1. Do Not Measure Only Total Queue Count

Monitor:

- **Queue counts by type** (classic/quorum/stream), vhost, and workload group; growth trend during tenant onboarding.
- Counts of **bindings, consumers, channels, connections**, declare/delete rates, and `PRECONDITION_FAILED`/`ACCESS_REFUSED` errors.
- **Ready/Unacked**, publish/confirm/return rates, redeliveries, DLQ backlogs, consumer latency, and message age.
- **CPU, memory, disk, leader/replica/quorum state**, replication traffic, and node recovery times.
- **Throughput, error rate, and processing latency per tenant**; design metrics to avoid excessive cardinality using top-N reporting, aggregation, or controlled sampling.

When using shared/shard queues, queue metrics alone **do not reveal which tenant owns the backlog**. Record normalized `tenantId` and `eventId` in application telemetry with proper access controls, without exposing sensitive payloads.

### 13.2. Symptom-Based Troubleshooting

| Symptom | Likely root cause | Remediation |
|---|---|---|
| Tenant acme message enters nova queue | Wrong routing key, overly broad binding, provisioning bug | Check exchange type, keys, bindings, and tenant auth |
| Queue empty despite publisher confirm ACK | Unroutable message, consumer already ACKed, or TTL/limit | Check `mandatory`/returns, deliver/ack metrics, policies |
| Queue count grows on every request | App declares queues on hot path or unvalidated tenant ID | Move provisioning off hot path, enforce quotas and identity validation |
| High CPU/RAM despite low traffic | Too many queues/consumers/metadata, many quorum replicas | Audit topology inventory, replicas, and node metrics |
| One shard has huge backlog | Overloaded tenant, hash skew, slow downstream | Measure per tenant, rate-limit, rebalance with a plan |
| Many events hot-retrying | Nack-requeue loop or downstream outage | Bounded backoff retries, DLQ, circuit breaker |
| Duplicate events after shard migration | Dual publish, retry on lost confirm, consumer redelivery | Dedup `tenantId + eventId`, outbox/inbox, reconciliation |
| Two tenants see each other's data | Overly broad RabbitMQ permissions or consumer lacks tenant-scoped DB check | Fix ACLs, audit authz, isolate data, security incident response |
| Quorum queue loses write availability | Lost majority/leader or exhausted resources | Inspect replicas, nodes, network, and disk before retrying |

### 13.3. Common Design Mistakes

1. **One queue per tenant by default:** works at small scale, yet causes queue explosion as tenants grow rapidly.
2. **One shared queue for everything regardless of SLA:** lacks load, retention, and retry isolation across tenants with differing needs.
3. **Routing with unverified tenant IDs from requests:** lets callers supply arbitrary keys, causing misrouting/data exposure risks.
4. **Overly broad wildcard bindings:** e.g., `tenants.#` pulling all tenants into a queue not meant for system-wide access.
5. **Believing separate queues equal absolute security:** RabbitMQ permissions, vhosts, secret management, and app-level tenant isolation remain mandatory.
6. **Increasing shard count without migration:** the same tenant switching shards causes out-of-order processing or duplicates during cutover.
7. **ACKing before commit:** loses messages if workers crash after ACK yet before side effects; enforce proper acknowledgement and idempotency.

## 14. Architecture Selection Checklist and Summary

Before deciding on a multi-tenant topology, answer:

- [ ] How many tenants exist today and are projected in 12–24 months? How many queues, DLQs, bindings, and consumers per tenant?
- [ ] Where is tenant ID authenticated, how is the tenant key normalized, and who is allowed to publish/consume?
- [ ] What level of **data, backlog, resource, or SLA isolation** is needed? Are shared vhosts/queues sufficient?
- [ ] Have you calculated queues × replicas and benchmarked with real queue types/traffic?
- [ ] If sharding, do you have a stable mapping/version and rebalancing procedure?
- [ ] Are per-tenant rate limits, appropriate prefetch/concurrency, and noisy-neighbor alerts in place?
- [ ] Do publishers handle confirms/returns, and consumers handle ACK-after-commit, idempotency, and bounded retry/DLQ?
- [ ] Is there an offboarding, queue cleanup, and data retention plan matching business/compliance rules?
- [ ] Do special tenants need dedicated queues, dedicated vhosts, or dedicated clusters?

### Self-Check Questions

1. With 3,000 tenants and three queues each, roughly how many queues exist in total? If all three types are 3-replica quorum queues, roughly how many replica placements exist?
2. In a topic exchange, does binding `tenants.acme.orders.*` receive `tenants.nova.orders.created`?
3. Does a shared queue automatically guarantee a consumer only reads messages belonging to the tenant an HTTP user is authorized to access?
4. With four shard queues, does adding 500 tenants necessarily require adding 500 queues?
5. Why can increasing shards from 4 to 8 without a migration alter per-tenant processing order?
6. Does a publisher confirm `ack` prove the consumer processed the event and committed tenant data?

**Answers:** (1) roughly 9,000 queues and 27,000 theoretical replica placements, before overhead; (2) no; (3) no, authz/validation and access control are needed; (4) no, when using a fixed shard topology; (5) the same tenant may map to a new shard while older messages remain in the old shard; (6) no, consumer processing and acknowledgement are separate stages.

**Conclusion:** Tenant-based routing is a combined **topology + data security + scalability** decision, not just appending a tenant ID to a queue name. Per-tenant queues provide stronger backlog isolation at the cost of linear resource growth; shared queues minimize resource count while sharing load and demanding strict tenant validation; sharded queues balance both goals yet require stable mappings, fairness controls, and managed migrations. Whichever option you choose, protect tenant context end-to-end, measure queue/replica overhead, handle publisher confirms, consumer acknowledgements, retry/DLQ, and monitor cluster health per system requirements.
