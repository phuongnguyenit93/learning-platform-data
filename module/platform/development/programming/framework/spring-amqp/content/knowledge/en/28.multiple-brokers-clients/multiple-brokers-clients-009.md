# Limiting Connections, Channels, and Resources per Client

> **Chapter:** Multiple Brokers and Clients  
> **Module:** SPRING_AMQP — learn to integrate RabbitMQ with Spring AMQP using `RabbitTemplate`, `@RabbitListener`, exchanges, queues, and bindings; practice message routing, delivery confirmations, retries, dead-lettering, transactions, and observability to build reliable asynchronous processing.
>
> **Focus:** Design a **resource budget** for each customer (tenant) or RabbitMQ client application, distinguish broker-side limits from Spring AMQP limits, and control resources both when scaling and during failures.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **business tenant** from an **AMQP client**, user, virtual host, TCP connection, AMQP channel, consumer, and unacknowledged message.
2. Configure RabbitMQ limits by **user**, **vhost**, **connection**, and **node**, while recognizing which limits are not per-tenant quotas.
3. Understand Spring AMQP's `CachingConnectionFactory` accurately: channel cache, channel checkout timeout, connection cache, and publisher connections.
4. Estimate the required connection/channel/consumer counts when deploying multiple pods, brokers, or tenants.
5. Mitigate the impact of a tenant publishing too fast, holding too many unacked messages, or creating too many queues via backpressure, bounded concurrency, prefetch, and proper routing.
6. Monitor quotas, diagnose rejected connection/channel opens, and safely test resource limits.

### Running Scenario

A SaaS platform serves three customers: **Alpha**, **Beta**, and **Gamma**. All three run Kotlin/Java Spring Boot services, publishing order events with `RabbitTemplate` and consuming messages with `@RabbitListener`. Alpha scales from 2 to 30 replicas; each replica opens multiple connections, listeners, and publisher channels. Without limits, Alpha can exhaust RabbitMQ node resources—spiking file descriptors, Erlang processes, and memory—and degrade Beta and Gamma.

The goal is setting explicit resource budgets, measuring growth as load scales, and letting the system reject or shed load gracefully when quotas are exceeded. **Quotas protect the broker; they do not automatically solve business fairness or message reliability.**

## 2. At Which Layer Is a "Client" Identified?

The term "client" can refer to two different entities:

- **RabbitMQ client:** a process or library opening AMQP connections using a RabbitMQ account.
- **Business tenant:** a paying organization or customer in a SaaS system; multiple tenants might share **one** RabbitMQ username/connection.

RabbitMQ enforces quotas by technical identities such as user and vhost. The broker **does not inspect** a `tenantId` header inside an event to apply per-tenant connection/channel quotas.

| Model | Can RabbitMQ distinguish tenants? | Architectural consequence |
|---|---|---|
| One RabbitMQ user + vhost for all tenants | No, at the connection/user/vhost quota layer | Must enforce app-level quotas by `tenantId`, isolate flows, and monitor closely |
| One user per tenant, shared vhost | Can limit connections/channels per user | Queues/exchanges and vhost limits remain shared resources |
| One vhost + user per tenant | Limits connections/queues per vhost and user | Stronger topology and permission isolation; many vhosts carry operational overhead |
| Dedicated broker/cluster per tenant group | Stronger infrastructure isolation | Higher cost; requires separate config, monitoring, and deployment |

If a system has 100 tenants all sharing username `shared-service`, running `set_user_limits shared-service` caps **the entire application**. It is not 100 independent quotas. Enforcing true per-tenant limits requires a one-to-one identity mapping or an **application rate/concurrency limiter**.

## 3. At Which Layers Are Resources Consumed?

```mermaid
flowchart TB
    A["Tenant Alpha / application pods"]
    U["RabbitMQ user: alpha-app"]
    V["Virtual host: /alpha"]
    C1["Connection 1 / TCP"]
    C2["Connection 2 / TCP"]
    CH1["Publisher channels"]
    CH2["Listener channels"]
    Q["Queues + Messages Ready"]
    UA["Unacked deliveries"]
    B["RabbitMQ node: memory, CPU, FDs, disk"]
    A --> U --> V
    V --> C1
    V --> C2
    C1 --> CH1
    C2 --> CH2
    CH2 --> UA
    CH1 --> Q
    Q --> B
    UA --> B
```

| Unit | As it increases | Risk |
|---|---|---|
| **Connection** | Adds TCP/TLS sockets, heartbeats, authentication, file descriptors, memory | Connection storms; broker or client runs out of FDs or memory |
| **Channel** | Adds AMQP logical sessions, broker/client state, consumer/confirm bookkeeping | Channel leaks, hitting `channel_max`, constant channel churn |
| **Consumer** | Adds concurrent processing and active deliveries | Overloaded downstream DB/HTTP, out-of-order effects |
| **Prefetch** | Lets each consumer hold more unacked deliveries | High memory usage, slower recovery and larger redelivery bursts on crash |
| **Queue / stream** | Adds state, replicas, metadata, and disk usage | Queue sprawl, replication overhead, operational complexity |
| **Message rate / payload** | Increases network, heap, disk I/O, queue backlog | Broker disk/memory alarms, blocked publishers, rising latency |
| **Retry / DLQ** | Messages processed or stored repeatedly | Retry storms, unbounded backlog and storage growth |

**One connection can hold many channels**; a channel can carry consumer or publisher activity. `deliveryTag` and publisher-confirm sequences are scoped to a channel, not global identifiers. Closing a connection affects all channels on it, whereas a channel-level error does not necessarily close the connection.

## 4. Built-in RabbitMQ Limits

Apply limits at multiple layers; each layer protects a different scope.

| Limit layer | Example config | Actual scope | What it does NOT cover |
|---|---|---|---|
| **Per-user** | `max-connections` | Total connections using the same RabbitMQ username | Does not separate tenants sharing one user |
| **Per-user** | `max-channels` | Total open channels across **all connections** of that user | Not the max channels **per individual connection** |
| **Per-vhost** | `max-connections` | Total connections to one virtual host | Connections by the same user to other vhosts |
| **Per-vhost** | `max-queues` | Number of queues/streams declarable in that vhost | Not total bytes/messages inside queues |
| **Per-connection** | Channel maximum negotiated by broker/client | Total channels open on a single connection | Total connections or channels across a user |
| **Per-node** | Connection/channel ceilings, resource alarms | Protects the RabbitMQ node | Fairness across tenants sharing that node |
| **Per-queue** | `max-length`, `max-length-bytes`, TTL, policy | Backlog/age on a single queue per queue mechanics | Total size across all of a tenant's queues or per-tenant publish rate |
| **Application** | Semaphores, rate limiters, queue admission, concurrency | Scoped to app-authenticated `tenantId` | Does not replace broker guardrails if other clients connect directly |

RabbitMQ also enforces other protocol limits, such as maximum message size and consumer acknowledgment timeout. Parameter names and defaults can vary across RabbitMQ versions; check docs for your exact version before editing `rabbitmq.conf`.

### 4.1. Per-User Limits: Totals per RabbitMQ Username

On RabbitMQ versions supporting user limits, an administrator can configure:

```bash
# Example run on a RabbitMQ admin host shell, not in Java.
# First create user alpha_app with appropriate permissions.
rabbitmqctl set_user_limits alpha_app '{"max-connections": 8, "max-channels": 64}'

# Inspect active limits.
rabbitmqctl list_user_limits alpha_app

# To remove the channel limit, use the dedicated clear command.
rabbitmqctl clear_user_limits alpha_app max-channels
```

The **`max-channels` limit applies to total channels across all connections of that user**, unlike a per-connection channel limit. For instance, if a user opens four connections with 20 channels each, the total is 80—exceeding a quota of 64 even though no single connection exceeded its per-connection max. Size quotas accounting for replica counts and all publisher/consumer connections.

The numbers above are illustrative; build budgets from measured load with headroom. Never use `guest` or an admin account as a shared user across production tenants. Restrict `configure`, `write`, and `read` permissions to the exchanges/queues needed for each tenant.

**Note on clearing limits:** Versions/CLIs may interpret `0` or negative values differently depending on limit type; to remove a user limit, explicitly use `clear_user_limits` per broker documentation. Never blindly set `0` without checking that quota's semantics.

### 4.2. Per-Vhost Limits: Bounding Connections and Queue Counts

```bash
# Vhost and permissions must exist beforehand.
rabbitmqctl set_vhost_limits -p /alpha '{"max-connections": 10}'
rabbitmqctl set_vhost_limits -p /alpha '{"max-queues": 50}'

rabbitmqctl list_vhost_limits -p /alpha
```

Here `/alpha` is a vhost name, not a filesystem path. This example caps the vhost at 10 connections and 50 queues/streams according to how that RabbitMQ version counts resources.

**Per-vhost `max-queues` is not a byte-storage quota.** One queue holding millions of messages can still cause severe disk pressure even when queue count is 1. Alongside queue counts, enforce backlog/TTL limits, DLQ strategies, app quotas, and traffic monitoring.

One user can have access to multiple vhosts; user limits and vhost limits apply simultaneously. A connection succeeds only when all applicable limits have room. Do not treat the two quotas as additive budgets.

### 4.3. Limiting Channels per Connection

AMQP 0-9-1 negotiates the maximum channels per connection during connection open. Spring Boot 3.x supports:

```yaml
spring:
  rabbitmq:
    requested-channel-max: 32
```

This is **the client-requested maximum channels per single connection during AMQP negotiation**, not a global quota across the whole application or tenant. The broker also sets a per-connection channel limit; the negotiated value cannot exceed what the broker permits. Never treat `requested-channel-max` as a cluster-wide memory cap.

RabbitMQ 4.2 and several earlier releases use broker setting `channel_max`; newer documentation may use `max_channels_per_connection`. **Check the docs for your exact RabbitMQ version** before writing `rabbitmq.conf`; do not paste both names together expecting them to be synonyms.

### 4.4. Node-Level Limits and Resource Alarms

RabbitMQ enforces node-level connection/channel ceilings plus memory/disk thresholds, file descriptors, and message size limits. If user limits are set very high while a node can sustain less overall capacity, the node can still overload.

When a broker triggers a memory/disk alarm, publishers may hit **connection.blocked**/flow control: this is not a closed-connection error. Opening more connections or retrying endlessly does not give the broker more resources. Slow down publishing, drain backlogs, and adjust cluster capacity.

## 5. CachingConnectionFactory: Caching Is Not a Quota by Default

Spring AMQP provides `CachingConnectionFactory` (CCF) to reuse channels/connections. By default in `CacheMode.CHANNEL`, an application reuses one connection across multiple active channels. When separate publisher connections are enabled, actual connection counts can exceed one.

### 5.1. Two Configs That Look Similar Yet Behave Completely Differently

**Setting only cache size:**

```yaml
spring:
  rabbitmq:
    cache:
      channel:
        size: 16
```

`size=16` **only controls how many idle channels are retained** in the cache by default. When many threads request channels concurrently, CCF can still open more active channels as long as the broker allows it. Therefore, setting `cache.channel.size` alone neither stops channel leaks nor caps concurrent publisher requests.

**Setting cache size together with checkout timeout:**

```yaml
spring:
  rabbitmq:
    requested-channel-max: 32
    cache:
      channel:
        size: 16
        checkout-timeout: 2s
```

When `checkout-timeout > 0`, Spring AMQP treats `cache.channel.size` as **a hard cap on channels that can be borrowed/opened on one connection**. If all 16 are in use and none return within 2 seconds, the caller may receive `AmqpTimeoutException`. This is **application-side backpressure**, not a sign that RabbitMQ is down.

In this example, the client requests up to 32 channels/connection from the broker, while CCF actively enforces a cap of 16. With multiple connections or connection factories, limits apply per factory/connection; do not assume "16 channels max across the whole system."

### 5.2. Distinguishing Cache Modes

| CCF mode | Typical behavior | When to use |
|---|---|---|
| `CacheMode.CHANNEL` | One shared connection, caches many channels; typically the default | Most Spring Boot messaging apps |
| `CacheMode.CONNECTION` | Caches multiple connections and channels; exposes `connectionCacheSize`, `connectionLimit` | When design genuinely requires multiple separate connections |

With `CacheMode.CONNECTION`:

- `connectionCacheSize` is how many idle connections may be cached; it is **not itself a hard connection ceiling**.
- `connectionLimit` combined with `channelCheckoutTimeout` caps active connections and how long callers wait for one.
- Per Spring AMQP documentation, `RabbitAdmin` **does not support automatic declarations under `CacheMode.CONNECTION`** in the usual way; design a fitting topology management strategy.

Do not enable `CacheMode.CONNECTION` merely because an app has many tenants. Creating separate CCFs/connections for thousands of tenants can overwhelm the broker with TCP connections. Choose based on isolation needs, real load, and node budgets.

### 5.3. Channels for Consumers and Publishers

Listener containers hold channels for consuming/ACKing; `RabbitTemplate` borrows channels for publishing. With confirms, replies, transacted channels, or separate publisher connections, those channels have distinct lifecycles. When budgeting quotas, sum **all of them**, not just one queue's consumers.

Too low a limit causes consumers and publishers to contend for channels and time out even while the broker has plenty of capacity. Inspect `CachingConnectionFactory.getCacheProperties()`, cache high-water marks, live channel counts on RabbitMQ, and checkout timeout errors; never set `size=1` out of habit for every workload.

## 6. Sizing: Resource Budget per Tenant

Start with actual pod/replica counts and consumer/publisher counts.

Suppose tenant Alpha runs:

- 3 Spring Boot replicas;
- each replica has 1 consumer connection and 1 separate publisher connection;
- each replica runs 4 consumer channels, up to 8 publisher channels, and up to 2 channels for admin/utility tasks when needed.

Approximate budget:

| Component | Calculation | Expected count |
|---|---|---:|
| Connections | 3 replicas × 2 connections | 6 |
| Consumer channels | 3 × 4 | 12 |
| Publisher channels | 3 × 8 | 24 |
| Admin/utility channels | 3 × 2 | 6 |
| **Total channels** | 12 + 24 + 6 | **42** |
| Suggested per-user limit to test | Provisioned above measured peak | 8 connections / 60 channels |

These numbers are a **sizing exercise**, not universal defaults. In practice, separate publisher connections depend on CCF configuration, and if the broker/app opens channels for admins or other listeners, measure and adjust. A 60-channel user quota only works if **total channels across all connections of that user** stay below that cap.

### 6.1. Prefetch and Total Messages Awaiting ACK

Suppose 3 replicas each run 4 consumers with `prefetch=10`. When the broker supplies enough deliveries, the system can hold roughly:

```text
Maximum outstanding deliveries (approx.)
  = replicas × consumersPerReplica × prefetch
  = 3 × 4 × 10
  = 120 unacked messages
```

If each message body averages 200 KiB, the bodies alone of 120 messages take roughly 23.4 MiB—excluding metadata, Java objects, message converters, buffers, and other replicas. Increasing `prefetch`/`concurrency` impacts **total memory, processing latency, and redelivery bursts** after a reconnect.

RabbitMQ enforces prefetch per AMQP semantics and broker implementation; Spring Boot's `listener.simple.prefetch` sets the unacked delivery cap per consumer in this example. Do not use the calculation above as an exact memory ceiling: consumers may allocate many objects and trigger extra async tasks.

### 6.2. Leave Headroom in Quotas for Recovery

If connection quotas exactly match steady-state connection counts, rolling deployments where **old pods have not finished draining while new pods start** will breach the cap. You must:

1. Account for peak replicas, separate publisher connections, and required operator/health-check connections.
2. Measure channel high-water marks under peak load and during recovery.
3. Leave headroom for rolling restarts, graceful shutdowns, and failovers.
4. Validate user quotas, vhost quotas, per-connection channel maximums, and node ceilings **together**.
5. Run controlled burst tests to see which layer rejects first.

## 7. Spring Boot 3.x Example: Bounding One Client Application

Example application using AMQP 0-9-1, Spring Boot 3.x, and RabbitMQ. The configuration below targets **one RabbitMQ user/vhost**:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    virtual-host: /alpha
    username: alpha_app
    password: "<from-secret-manager>"
    requested-channel-max: 32
    requested-heartbeat: 20s
    connection-timeout: 5s
    cache:
      connection:
        mode: channel
      channel:
        size: 16
        checkout-timeout: 2s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        default-requeue-rejected: false
```

**Meaning of each limit layer:**

- The broker governs how many connections and channels the user/vhost may open in total.
- `requested-channel-max: 32` requests a per-connection limit during AMQP negotiation.
- Spring CCF `size=16` with `checkout-timeout=2s` caps borrowed channels per matching connection/factory.
- `max-concurrency: 4` bounds listener scaling in `SimpleRabbitListenerContainer`; `prefetch: 10` bounds unacked deliveries per consumer.
- Publisher confirms and returns verify publishing and catch unroutable messages; they **do not rate-limit publish speed**. If every HTTP request calls `convertAndSend` concurrently, add limits at the ingress/publisher layer.

Values like 16, 32, 2 seconds, and 4 consumers are lesson examples only. In production, keep secrets outside the repository and pick values from load tests. Use `default-requeue-rejected=false` only when an appropriate DLX/DLQ exists so failed messages are neither lost nor stuck in hot requeue loops.

## 8. Multiple Brokers or Tenants: Intentionally Separating ConnectionFactory Beans

When two tenants have separate RabbitMQ vhosts or brokers, create matching **ConnectionFactory**, `RabbitTemplate`, and listener container factory beans. Never rely on one default `RabbitTemplate` assuming a `tenantId` header will automatically pick the right broker/vhost.

```mermaid
flowchart LR
    API["Authenticated tenant request"]
    G["Tenant routing / allowlist"]
    A["Tenant A RabbitTemplate"]
    B["Tenant B RabbitTemplate"]
    CF1["CCF A / user A / vhost A"]
    CF2["CCF B / user B / vhost B"]
    Q1["Broker or vhost A"]
    Q2["Broker or vhost B"]
    API --> G
    G --> A --> CF1 --> Q1
    G --> B --> CF2 --> Q2
```

### 8.1. Declaring a Dedicated Connection for Tenant A

The Java example below creates a connection factory for tenant A. For tenant B, declare similar beans using B's properties/vhost, credentials, and limits. All secrets are read from secured environment configuration.

```java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
public class TenantARabbitConfig {

    @Bean("tenantAConnectionFactory")
    CachingConnectionFactory tenantAConnectionFactory(Environment env) {
        var factory = new CachingConnectionFactory(
            env.getRequiredProperty("tenants.alpha.rabbit.host")
        );
        factory.setPort(Integer.parseInt(
            env.getRequiredProperty("tenants.alpha.rabbit.port")
        ));
        factory.setVirtualHost(
            env.getRequiredProperty("tenants.alpha.rabbit.vhost")
        );
        factory.setUsername(
            env.getRequiredProperty("tenants.alpha.rabbit.username")
        );
        factory.setPassword(
            env.getRequiredProperty("tenants.alpha.rabbit.password")
        );

        factory.setChannelCacheSize(12);
        factory.setChannelCheckoutTimeout(2_000);
        factory.setPublisherConfirmType(
            CachingConnectionFactory.ConfirmType.CORRELATED
        );
        factory.setPublisherReturns(true);
        factory.setConnectionNameStrategy(
            ignored -> "order-service/tenant-alpha"
        );
        return factory;
    }

    @Bean("tenantARabbitTemplate")
    RabbitTemplate tenantARabbitTemplate(
        @Qualifier("tenantAConnectionFactory") ConnectionFactory factory
    ) {
        RabbitTemplate template = new RabbitTemplate(factory);
        template.setMandatory(true);
        return template;
    }
}
```

**Important note:** Creating CCFs manually instead of using Boot auto-configuration means you must **explicitly configure** required settings such as timeouts, heartbeats, publisher confirms, routing, and monitoring; never assume `spring.rabbitmq.*` properties apply to manually created beans. With multiple `ConnectionFactory` beans, Spring Boot may fail to resolve a single default; use `@Qualifier` and configure `RabbitAdmin`/topology per broker explicitly.

### 8.2. Dedicated Listener for Tenant A

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class TenantAListenerConfig {
    @Bean("tenantAListenerContainerFactory")
    SimpleRabbitListenerContainerFactory tenantAListenerContainerFactory(
        @Qualifier("tenantAConnectionFactory") ConnectionFactory connection
    ) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connection);
        factory.setConcurrentConsumers(2);
        factory.setMaxConcurrentConsumers(2);
        factory.setPrefetchCount(8);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

```java
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class TenantAOrderListener {
    private final TenantAOrderService service;

    TenantAOrderListener(TenantAOrderService service) {
        this.service = service;
    }

    @RabbitListener(
        queues = "alpha.orders.q",
        containerFactory = "tenantAListenerContainerFactory"
    )
    public void onMessage(Message raw) {
        service.processIdempotently(raw);
    }
}
```

`TenantAOrderService` is a custom business service using `eventId` for deduplication and completing only after required transactions commit. `alpha.orders.q` must be declared on the right broker/vhost A (via A's `RabbitAdmin` or appropriate IaC topology). For sending/receiving on tenant B, configure B separately and never reuse A's beans by mistake.

### 8.3. Avoid Creating a Connection Factory per Request

Creating `new CachingConnectionFactory()` or a raw AMQP connection on every tenant HTTP request is an anti-pattern. Under load, connections and TLS handshakes spike rapidly, leak easily, and hit user/vhost limits.

If tenants change dynamically:

- Use a registry capping **active** tenant connection factories with an explicit lifecycle (create, use, release, close).
- Never close a connection factory while listeners/publishers are actively running; drain in-flight work and shut down gracefully.
- Enforce tenant quotas **before** opening new resources; pair eviction policies with auditing and avoid thrashing from constant eviction.
- With thousands of small tenants, consider shared connections + **application quotas per tenantId**, or partitioning tenants across grouped brokers/vhosts; this is a capacity and isolation trade-off with no one-size-fits-all answer.
- Derive tenant routing from authenticated caller identity. Never trust an externally supplied `tenant-id` header to grant access to another tenant's vhost.

## 9. Backpressure and Fairness at the Application Layer

Connection/channel quotas do not automatically cap messages per second. A tenant with just **one** channel can still publish rapidly and fill queues. To prevent one tenant from starving the system, bound **publish rate**, **in-flight count**, **message size**, **queue backlog**, **consumer work**, and retries.

### 9.1. Limiting Concurrent Publishes in the Application

The example below uses a Java `Semaphore` to cap in-flight publishes awaiting confirms at 8 within **one instance**. This is single-process; in multi-pod systems, a tenant-wide quota requires a distributed limiter or centralized ingress.

```java
import java.nio.charset.StandardCharsets;
import java.util.UUID;
import java.util.concurrent.Semaphore;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class TenantAPublisher {
    private final RabbitTemplate rabbit;
    private final Semaphore inFlight = new Semaphore(8, true);

    public TenantAPublisher(
        @Qualifier("tenantARabbitTemplate") RabbitTemplate rabbit
    ) {
        this.rabbit = rabbit;
    }

    public void publish(String eventId, String json) throws Exception {
        if (!inFlight.tryAcquire(500, TimeUnit.MILLISECONDS)) {
            throw new IllegalStateException("Tenant A publish quota busy");
        }

        try {
            var props = new MessageProperties();
            props.setContentType(MessageProperties.CONTENT_TYPE_JSON);
            props.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
            props.setMessageId(eventId);
            props.setHeader("event-id", eventId);
            Message message = new Message(
                json.getBytes(StandardCharsets.UTF_8), props
            );
            CorrelationData correlation =
                new CorrelationData(UUID.randomUUID().toString());

            rabbit.send("alpha.events.x", "order.created", message, correlation);

            CorrelationData.Confirm confirm =
                correlation.getFuture().get(10, TimeUnit.SECONDS);
            if (!confirm.isAck()) {
                throw new IllegalStateException(
                    "Broker NACK: " + confirm.getReason()
                );
            }
            if (correlation.getReturned() != null) {
                throw new IllegalStateException(
                    "Unroutable: " +
                    correlation.getReturned().getReplyText()
                );
            }
        } finally {
            inFlight.release();
        }
    }
}
```

This code assumes the factory enables **correlated publisher confirms**, `publisherReturns=true`, and template `mandatory=true` (configured in Section 8). Exchanges/bindings must exist. On confirm timeout or connection loss, the publish outcome is **uncertain**; never resend blindly. You need a stable `eventId`, auditing, bounded retries, and an idempotent consumer.

**Distinguish quota types:** a semaphore of 8 caps concurrent in-flight calls awaiting confirms, **not 8 messages/second**. If each publish completes in 5 ms, hundreds of messages can still go out per second. For rate caps, apply a token bucket or leaky bucket at the app/API gateway layer; across multiple replicas, global quotas require distributed state or coordinated leasing.

### 9.2. Consumer Concurrency, Prefetch, and Downstream Pools

Set consumer limits on the `@RabbitListener` container factory:

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 10
        default-requeue-rejected: false
```

These are **limits per listener container/application instance**, not across an entire multi-replica tenant. If a service runs 10 replicas, total consumers are proportionally higher. Alongside broker concurrency, bound HTTP/DB connection pools, thread pools, concurrent async tasks, and transaction durations.

When consumers are slow, `prefetch=100` buffers many messages on the client, skewing queue balance and causing large redelivery bursts if a pod dies. Lowering prefetch controls in-flight work, though too low a value hurts throughput. Choose based on benchmarks measuring both success rate and latency.

### 9.3. Message Count and Byte Quotas in Queues

For compatible queues, you can set `max-length`/`max-length-bytes` policies and overflow behavior. However, hitting a policy limit can **drop, dead-letter, or reject publishes** depending on queue config and version. Never set a small queue length assuming data will magically be saved elsewhere.

Illustrative queue backlog policy:

```bash
# Applies to queues starting with alpha.work. in vhost /alpha.
# Test on a staging vhost/queue and verify overflow semantics.
rabbitmqctl set_policy -p /alpha alpha-backlog '^alpha[.]work[.]' \
  '{"max-length":10000,"overflow":"reject-publish"}' --apply-to queues
```

This policy applies **per queue**, not as an aggregate per-user quota. `reject-publish` outcomes and publisher confirms must be handled explicitly by producers; do not confuse this with TCP backpressure. Classic and quorum queues (and different RabbitMQ versions) handle `overflow` differently, so test with your exact queue type.

### 9.4. Retries and DLQs Must Also Fit Within the Budget

If a tenant pushes 1,000 failing messages/second into a DLQ, the main queue may stay small while the DLQ fills disk. Set retention deadlines, retry budgets, dead-letter monitoring, and controlled replay procedures. Never use infinite `basicNack(requeue=true)` as a rate limiter: it merely redelivers messages in a loop, burning resources without stabilizing the broker.

## 10. Symptoms When Hitting Quotas and How to Diagnose Them

| Symptom | Suspected layer | What to check |
|---|---|---|
| New connections rejected by broker while existing ones keep running | Per-user/per-vhost connection limit, node limit, or auth | `list_user_limits`, `list_vhost_limits`, connection counts, broker logs |
| Opening a new channel fails while TCP connection stays alive | Per-user max-channels, per-connection channel max, or channel protocol error | Channel counts per user/connection, shutdown reply code |
| `AmqpTimeoutException` when borrowing a channel | `CachingConnectionFactory` checkout limit or pool contention | `channelCacheSize`, `channelCheckoutTimeout`, high-water mark, active channels |
| `403 ACCESS_REFUSED` | Permission/resource ACL (distinct from quota limits) | Vhost, configure/read/write permissions, broker logs |
| `406 PRECONDITION_FAILED` | Incompatible queue/exchange/binding declaration or bad delivery tag ACK | Compare topology arguments, `deliveryTag`, and channel |
| Consumer backlog grows while publisher still sends | Consumer concurrency/prefetch/downstream limit or queue blockage | `messages_ready`, `unacked`, handler latency, DB pool |
| Publisher blocked, publish latency spikes | Memory/disk resource alarm or flow control | Management blocked state, memory, disk, queue length |
| Connections/channels repeatedly vanish and reopen | Connection churn, channel leaks, restarts/redeploys, TLS/network | Client connection names, close reasons, open/close rates |
| Queue declaration rejected | Per-vhost `max-queues`, permissions, or mismatched arguments | Vhost limits, queue count, reply code |

Do not blame every timeout on "the broker is down": with a 2-second `checkout-timeout`, a publisher starved of channels **inside the application** can time out even while RabbitMQ is completely healthy. Conversely, an open connection does not prove the broker has resources to accept publishes promptly.

## 11. Per-Tenant Observability and Alerting

### 11.1. Questions Dashboards Must Answer

1. **Who is using resources?** Connection/channel counts by RabbitMQ user, vhost, app instance, and broker node.
2. **How much headroom remains?** Current usage vs. user/vhost/node/channel limits and deployment headroom.
3. **How fast is it changing?** Connections opened/closed and channels created/closed per minute; signs of leaks/churn.
4. **Is useful work happening?** Publish/confirm rates, messages ready/unacked, consumer ACK/NACK/redeliveries, and throughput per tenant.
5. **Where is backpressure hitting?** RabbitMQ blocked connections, checkout timeouts, semaphore rejections, HTTP 429s, DB pool exhaustion.
6. **Is data safety at risk?** Publisher confirm timeouts/returns, DLQ backlogs, expired/rejected messages, duplicate processed events.

### 11.2. Operational Tools and Commands

```bash
# Inspect configured user/vhost quotas.
rabbitmqctl list_user_limits alpha_app
rabbitmqctl list_vhost_limits -p /alpha

# Inspect live connections and channels.
rabbitmqctl list_connections name user vhost channels
rabbitmqctl list_channels

# Inspect consumers in a vhost.
rabbitmqctl list_consumers -p /alpha
```

These commands require appropriate administrative permissions. Field names and `rabbitmqctl` syntax can vary slightly by version; run `rabbitmqctl help <command>` to confirm in your environment. RabbitMQ Management UI/HTTP API/Prometheus also report connection/channel counts, queue metrics, and resource alarms.

Spring AMQP's `CachingConnectionFactory.getCacheProperties()` exposes metrics such as channel cache size, idle channels, and high-water marks depending on cache mode. Watch high-water marks repeatedly hitting limits to decide whether to raise capacity, lower concurrency, or fix a channel leak. Never blindly raise quotas when the root cause is a connection leak.

**Cardinality:** RabbitMQ username/vhost can serve as metric dimensions when counts are bounded; `eventId`, `messageId`, user session, or request ID must never be metric labels due to high cardinality. Keep those IDs in structured logs/tracing with protected access.

### 11.3. Suggested Alert Thresholds

| Signal | Example test alert threshold | Required action |
|---|---|---|
| Connections per user/vhost | Sustained > 80% of quota | Inspect pod scaling, connection churn, deployment headroom |
| Channel high-water mark | Repeatedly hits checkout cap | Inspect channel leaks, parallelism, timeouts |
| Quota rejections | Any significant spike | Distinguish misconfiguration from legitimate traffic growth |
| Retry/confirm timeouts | Elevated above baseline | Throttle publishing; inspect broker and network |
| DLQ/backlog age | Exceeds business SLA | Investigate errors; do not blindly mass-replay |
| Blocked connections | Appears during peak hours | Inspect memory/disk alarms and queue backlogs |

80% is an **illustrative alert level**, not a RabbitMQ default or SLA commitment. Alerts should use a sustained duration window to avoid short-burst noise and distinguish expected rolling-deployment peaks from prolonged connection leaks.

## 12. Hands-on Lab: Per-User, Vhost, and Spring CCF Quotas

Run this in a **staging/test RabbitMQ** with dedicated test users/vhosts; never apply tight quotas to a production broker serving live tenants.

### 12.1. Preparing Topology

1. Create RabbitMQ user `alpha_app`, vhost `/alpha`, and appropriate permissions on that vhost.
2. Create a work exchange, queue, and binding; publish a small payload containing an internal `eventId` and `tenantId`.
3. Run one Spring Boot instance with default CCF settings; record baseline connection/channel counts.
4. Enable publisher confirms and returns; verify the happy path before triggering quota failures.

### 12.2. Testing Each Limit Layer

| Test | How to execute | Expected observations |
|---|---|---|
| **T1 — User connections** | Set `max-connections` below desired connections | New connections rejected while existing ones continue; identify broker response |
| **T2 — User channels** | Set `max-channels` low and increase concurrency controllably | New channels capped across **the user's total channels** |
| **T3 — Vhost connections** | Set `max-connections` on `/alpha` | Hits vhost quota even when user quota is higher |
| **T4 — Vhost queues** | Set `max-queues` low and try creating a new queue in test vhost | New declarations rejected; existing queues unaffected unexpectedly |
| **T5 — Per-connection channel max** | Lower `requested-channel-max` and open many channels on one connection | Hits negotiated channel cap without exhausting user-wide channel quota |
| **T6 — CCF cache only** | `size=4`, `checkout-timeout=0`, run 8 tasks borrowing channels | Opens more than 4 active channels; size is cache-only |
| **T7 — CCF with checkout limit** | `size=4`, `checkout-timeout=1s`, hold 4 channels then request more | Callers wait and may receive `AmqpTimeoutException` |
| **T8 — Consumer prefetch** | 2 consumers, prefetch=10, slow handler controllably | Unacked climbs; actual counts depend on broker/delivery |
| **T9 — Publisher rate** | Send burst from 2 replicas for same tenant | Local per-instance semaphore does not equal tenant-wide quota |
| **T10 — Reconnect** | Restart test broker while consumers hold unacked messages | Consumers recover, messages may redeliver; verify idempotency |
| **T11 — DLQ and overflow** | Trigger retry storm/backlog in test vhost with policy | Observe overflow action, rejected/dead-lettered messages, and disk |
| **T12 — Multi-tenant isolation** | Push tenant A to quota while tenant B sends/receives normally | Tenant B keeps working within its own budget; monitor shared node limits too |

### 12.3. Post-Test Report

Record these fields:

```text
tenant / RabbitMQ username / vhost / broker version
replica count / connection count / channel count
connection limit / user channel limit / channel max per connection
CCF channelCacheSize / channelCheckoutTimeout
consumer count / prefetch / unacked / queue ready
publish request rate / confirms / returned / timeouts
quota rejects / channel close reason / DLQ and overflow outcomes
database or downstream success / duplicate side effects
```

Separate **provisioned resources**, **in-use**, **available**, and **succeeded business tasks**. A properly working quota may actively reject connections, yet the service still needs error handling that returns clear responses or durably queues jobs if required by the business contract.

## 13. Operational Scenario: Sudden Tenant Load Spike

Suppose tenant Alpha has:

- per-user `max-connections=8`, `max-channels=64`;
- vhost `/alpha` capped at `max-connections=10` and `max-queues=50`;
- 3 Spring Boot replicas, each using roughly 2 connections and 14 channels at peak;
- normal workload of 100 messages/second that suddenly spikes 10×.

**Analysis:**

1. Three replicas totaling ~6 connections and 42 channels are still below user quotas. However, a 10× message rate spike can build massive queue backlogs and saturate broker I/O/consumer pools **before hitting connection quotas**.
2. If an autoscaler scales from 3 to 6 replicas with 2 connections each, projected total is ~12 connections: new pods may be rejected by the user's `max-connections=8` (and vhost limit 10), even if the node has free RAM.
3. Raising the user quota to 1000 without measuring node capacity fails to fix the bottleneck and lets Alpha starve Beta and Gamma.
4. The practical response is **rate-limiting incoming publishes**, scaling consumer capacity measurably, bounding prefetch/in-flight work, monitoring DLQs, and increasing connection/channel quotas only when capacity planning and headroom justify it.

**Self-Check Questions:**

1. If 30 business tenants share username `saas_app`, does `max-connections=10` give each tenant 10 dedicated connections?
2. Does `CachingConnectionFactory.setChannelCacheSize(16)` block opening a 17th channel by default?
3. What is the difference between a user's `max-channels` and a connection's `requested-channel-max`?
4. Why can a tenant with only a single connection still fill a broker's disk?
5. When `AmqpTimeoutException` occurs during channel checkout while broker connections look healthy, where do you investigate?
6. If each pod has a local quota of 8 in-flight calls, does running 10 pods enforce a tenant-wide quota of 8?
7. Why must quotas keep headroom for rolling deployments?
8. If a publish times out after sending a message, can you unconditionally resend it?

## 14. Key Takeaways and References

RabbitMQ resource limits should be **layered**: the broker sets quotas by **user/vhost/connection/node**, Spring AMQP manages **connection/channel caches and checkout limits**, listeners tune **consumer concurrency/prefetch**, and the application enforces **rate and in-flight limits per business tenant**. Only by distinguishing these layers can you avoid both extremes: letting one customer exhaust shared resources or setting quotas so tight that legitimate business flows are constantly rejected.

In multi-broker or multi-tenant systems, map identities and vhosts explicitly, manage connection factory lifecycles carefully, and monitor connection/channel counts alongside publisher confirms, retry/DLQ, and idempotency. A truly resilient system **measures resources, applies backpressure, and recovers business state cleanly**—not merely opens lots of connections.

**Official Documentation:**

- RabbitMQ — Per-user Resource Limits: https://www.rabbitmq.com/docs/user-limits
- RabbitMQ — Virtual Hosts and Limits: https://www.rabbitmq.com/docs/vhosts
- RabbitMQ — Limits and Timeouts: https://www.rabbitmq.com/docs/limits
- RabbitMQ — Connections: https://www.rabbitmq.com/docs/connections
- RabbitMQ — Channels: https://www.rabbitmq.com/docs/channels
- RabbitMQ — Consumer Prefetch: https://www.rabbitmq.com/docs/consumer-prefetch
- RabbitMQ — Queue Length Limit: https://www.rabbitmq.com/docs/maxlength
- RabbitMQ — Consumer Acknowledgements and Publisher Confirms: https://www.rabbitmq.com/docs/confirms
- Spring AMQP — Connection and Resource Management: https://docs.spring.io/spring-amqp/reference/amqp/connections.html
- Spring AMQP — Listener Container Configuration: https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html
- Spring Boot 3.5 — Application Properties (RabbitMQ): https://docs.spring.io/spring-boot/3.5/appendix/application-properties/
