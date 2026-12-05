# Application CPU, Memory, Connection, and Channel Limits

In **Spring AMQP**, a system may run smoothly on a developer machine yet fail when deployed to Kubernetes: pods repeatedly get `OOMKilled`, listeners slow down from CPU throttling, `RabbitTemplate` fails to acquire a channel, or connection counts spike abruptly during autoscaling. These failures are tightly coupled: each `@RabbitListener` needs compute resources, `RabbitTemplate` uses channels and connections, and RabbitMQ must track sockets, unacked deliveries, and broker memory.

This lesson belongs to the **Deployment and Operations** chapter of the **SPRING_AMQP** module. Its scope covers applications integrating RabbitMQ via `RabbitTemplate`, `@RabbitListener`, exchanges, queues, bindings, publisher confirms, retries, dead-lettering, and transactions. We will build a **per-pod and cluster-wide resource budget**, configure CPU/memory, bound connections/channels, evaluate `prefetch × concurrency`, and test before deploying or scaling replicas.

**Core mindset:** a limit only makes sense when aligned with every other limit. Too small a channel limit triggers timeouts while CPU sits idle; raising concurrency past the DB pool only shifts backlog from RabbitMQ into the JVM; setting memory limits too low triggers OOM kills while handling large messages.

## 1. Which Budgets Does a Message Cross?

~~~mermaid
flowchart LR
    PROD["Producer / HTTP requests"] --> RT["RabbitTemplate"]
    RT --> CCF["CachingConnectionFactory"]
    CCF --> CON["TCP connections"]
    CON --> CH["AMQP channels"]
    CH --> BROKER["RabbitMQ exchange → queue"]
    BROKER --> L["SMLC or DMLC"]
    L --> EX["Listener / client executors"]
    EX --> DB["DB / downstream API"]
    CON -.-> CPU["CPU quota & throttling"]
    L -.-> MEM["Heap, native memory, prefetch"]
    BROKER -.-> PRE["Ready & unacked messages"]
~~~

| Resource | Where Limits Are Typically Set | Symptoms of Hitting the Limit |
|---|---|---|
| **CPU** | Kubernetes `requests.cpu` / `limits.cpu` or VM/container quota | CFS throttling, rising latency, delayed callbacks/heartbeats |
| **Pod memory** | `limits.memory` / cgroup | Rising GC or container `OOMKilled` |
| **Java heap** | `-Xmx` or `-XX:MaxRAMPercentage` | `OutOfMemoryError: Java heap space`, GC pauses |
| **Native/direct/thread memory** | JVM, sockets, TLS, threads, direct buffers | Pod OOM even when heap is not full |
| **TCP connections** | Connection factory, pod count, broker/vhost limits, OS sockets | Connection refused, socket/FD exhaustion, broker overload |
| **AMQP channels** | `CachingConnectionFactory`, broker `channel_max` | Checkout waits, `AmqpTimeoutException`, or broker-closed channels |
| **Consumer concurrency** | SMLC `concurrentConsumers`/`maxConcurrentConsumers`; DMLC `consumersPerQueue` | Thread/DB pool overload or queue falling behind |
| **Prefetch** | Listener container / AMQP QoS | Many unacked deliveries and payloads held in client |
| **Business executor / DB pool** | App thread pools / connection pools / rate limits | Long task queues, SQL timeouts, rising redeliveries |

**Do not confuse client and broker limits.** `channelCacheSize` belongs to the Spring client; `channel_max` is RabbitMQ's negotiated **per-connection** limit. Raising one side does not raise the other. Pod limits also do not shrink total broker connections if replica counts keep climbing.

## 2. CPU Requests, Limits, and Impact on Listeners

### 2.1. Requests Guide Scheduling; Limits Cap Execution

In Kubernetes:

- `resources.requests.cpu` is the CPU amount the scheduler uses to decide if a node has capacity to place the pod. It also sets the baseline CPU share during contention.
- `resources.limits.cpu` caps CPU usage via runtime quota/throttling. When the app tries to use more than its quota, it gets **throttled** rather than running faster.
- `500m` equals **0.5 CPU**; `1000m` equals **1 CPU** in Kubernetes resource notation. This is not the number of Java threads allowed.

For instance, a container requesting `500m` with limit `1000m` can consume up to roughly one CPU per quota window; under heavier load or quota exhaustion, runnable threads wait. When listeners are CPU-bound, merely raising concurrency increases context switching and wait times without adding CPU.

### 2.2. What Does CPU Throttling Affect?

| Component | Possible Consequence |
|---|---|
| JSON conversion, validation, and business code | Each message takes longer; queue `ready` grows |
| RabbitMQ Java client callback executor | Delayed delivery/confirm callbacks; outstanding confirms accumulate |
| SMLC listener executor | ACKs take longer; messages stay `unacked` longer |
| DMLC executor | Listener runs on RabbitMQ client dispatch threads, contending with other callbacks |
| JVM GC | Stop-the-world pauses or starved concurrent GC inflate tail latency |
| Heartbeat/reconnection tasks | Severely delayed heartbeats contribute to timeouts and reconnects |
| HTTP API and health checks | Readiness timeouts, retries, or elevated request latency |

A pod showing heavy CPU throttling and growing message lag is not evidence to raise `channelCacheSize`. Measure CPU workload, CPU usage, throttled periods/time, thread dumps, and listener processing time first.

### 2.3. Sizing Consumers for CPU vs. I/O

**CPU-bound:** e.g., cryptographic signing, compression, or heavy JSON transformation. Concurrency far above real CPU cores rarely boosts throughput.

**I/O-bound:** e.g., listeners calling databases or HTTP APIs. You may need more consumers than CPU cores to overlap I/O waits, yet total concurrency must remain at or below what the database, downstream services, channel pool, and memory can sustain.

Initial Little's Law estimate:

\[
\text{Average active tasks} \approx
\text{Target throughput (msg/s)} \times
\text{Mean processing time (s/msg)}
\]

For example, `80 msg/s` target throughput at `0.15 s` mean processing time needs roughly **12 active tasks** in steady state. This is **not** a formula to hardcode `concurrency=12`: p99 latency, DB wait times, retries, network jitter, and resource limits change real behavior.

## 3. Pod Memory Is More Than Just Java Heap

### 3.1. Often-Overlooked Components

~~~mermaid
flowchart TD
    LIMIT["Kubernetes memory limit"] --> JVM["Java process memory"]
    JVM --> HEAP["Java heap: payloads, objects, conversion"]
    JVM --> META["Metaspace & code cache"]
    JVM --> STACK["Thread stacks"]
    JVM --> NATIVE["Direct/native buffers, TLS, sockets, GC"]
~~~

`-Xmx` bounds **only the heap**, not total RSS/cgroup memory. An app with a 768 MiB heap inside a 768 MiB container limit can still OOM due to metaspace, thread stacks, native memory, direct buffers, and off-heap allocations.

Distinguish:

- **`java.lang.OutOfMemoryError: Java heap space`:** heap exhausted; optimize objects/payloads or tune `-Xmx`.
- **`OOMKilled` / exit code 137:** kernel/container runtime terminated the container for exceeding its memory cgroup limit; a Java stack trace may not appear.
- **Long GC pauses:** heap pressure delays ACKs, inflates unacked deliveries, and stalls consumers.

Monitor **JVM heap committed/used**, native/direct memory, thread counts, GC time, and **container working set/RSS**. Never look solely at a heap chart to conclude a pod has spare RAM.

### 3.2. Making the JVM Container-Aware

Modern JDKs support container awareness. You can size heap as a percentage of container-visible RAM:

~~~text
JAVA_TOOL_OPTIONS:
  -XX:MaxRAMPercentage=55.0
  -XX:+ExitOnOutOfMemoryError
~~~

This is an **experimental starting point**, not a "55% is always optimal" rule. `MaxRAMPercentage` places no hard cap on metaspace, direct buffers, or thread stacks; preserve headroom. `ExitOnOutOfMemoryError` terminates the process so supervisors can restart on genuine JVM OOME, though it cannot prevent kernel OOMKills and never replaces root-cause analysis.

If using fixed `-Xmx`, ensure Xmx sits far enough below the container memory limit to leave room for native overhead, and avoid oversized `-Xms`/heaps in small pods. If very old images or JDKs lack cgroup/container awareness, upgrade the JDK or set explicit limits.

### 3.3. Prefetch and Payloads Can Consume Significant Heap

Suppose a service runs 12 consumers with `prefetch=32` and 128 KiB average messages:

\[
12 \times 32 \times 128\,\text{KiB} = 48\,\text{MiB}
\]

48 MiB is **raw payload bytes alone** when all 384 deliveries sit unacked. Inside the JVM, each message also carries headers, properties, deserialized objects, intermediate buffers, and business objects. Large object graphs multiply real memory usage substantially.

| Prefetch Effect | Observation | Mitigation |
|---|---|---|
| Prefetch too high for large payloads | Heap/GC and `unacked` climb | Lower prefetch; cap payload sizes |
| Low prefetch with fast listeners | Delivery rate throttled waiting on round trips | Raise gradually with measurements if downstream allows |
| Raising replicas and concurrency together | Cluster-wide in-flight deliveries multiply | Budget against **max pod count** |
| Listener deserializes before validating | Huge messages trigger allocation bursts | Cap payload size; validate schema/size early |
| Immediate rapid retries | CPU and memory spikes; churning messages | Use backoff, retry caps, and parking/DLQ |

**Never treat prefetch as an absolute capacity cap.** Brokers and clients also hold network buffers, task queues, and app data. Likewise, `consumers × prefetch` is an approximate QoS upper bound on unacked deliveries, not an actual memory measurement.

## 4. Budgeting Connections and Channels per Pod

### 4.1. One TCP Connection Multiplexes Multiple AMQP Channels

Over **AMQP 0-9-1**, RabbitMQ multiplexes multiple **channels** over one TCP connection. In Spring AMQP, `CachingConnectionFactory` defaults to **`CacheMode.CHANNEL`**, holding one shared connection and pooling channels.

| Concept | Calculation / Configuration | Notes |
|---|---|---|
| `ConnectionFactory` | Bean managing RabbitMQ connections | One JVM may instantiate multiple factories |
| `CacheMode.CHANNEL` | Defaults to one shared connection proxy per factory; many channels | Does not mean each listener opens a separate TCP connection |
| `CacheMode.CONNECTION` | Caches multiple idle connections and channels per connection | Adds sockets/threads; affects auto-declaration behavior |
| `RabbitTemplate` | Channel checkout/publish/return | Depends on concurrency, transactions, and publisher confirms |
| SMLC | Typically one channel per consumer | Long-running consumers hold channels open long-term |
| DMLC | Typically one channel per consumer per queue | Subscriptions scale as `queues × consumersPerQueue` |
| `RabbitAdmin` / health / request-reply | May open additional channels | Leave headroom beyond consumers and producers |

For example, 3 queues on `DirectMessageListenerContainer` with `consumersPerQueue=2` yield roughly **6** listener registrations, or at least ~6 consumer channels. Using SMLC across 3 queues in one container with 2 consumers behaves differently; verify the exact container and listener declarations.

### 4.2. `channelCacheSize` Is Not a Hard Limit by Default

The single most important `CachingConnectionFactory` detail:

~~~text
channelCacheSize = 25
channelCheckoutTimeout = 0

=> Can create more than 25 channels when threads request them concurrently.
=> 25 is only the maximum idle channels cached
   on the connection (per cache).
~~~

When checkout timeout is enabled:

~~~text
channelCacheSize = 40
channelCheckoutTimeout = 2000 ms

=> Caps channels on the connection at 40.
=> Once reached, subsequent checkouts wait
   for a channel to return, up to roughly 2 seconds.
=> Timing out throws AmqpTimeoutException.
~~~

**Operational implication:** a hard cap prevents unbounded channel growth under load, yet forgetting long-lived consumer channels can starve producers even when CPU and broker sit idle. `channelCacheSize` and `channelCheckoutTimeout` must be tuned **together**.

With `CacheMode.CONNECTION`, distinguish `connectionCacheSize` (cached idle connections) from `connectionLimit` (total connection cap when configured). Multi-connection mode is not a cure-all for backlogs and requires checking `RabbitAdmin` auto-declaration support.

### 4.3. Broker `channel_max` Is a Separate Limit

RabbitMQ enforces a per-connection `channel_max` (negotiated between client and broker). Broker defaults vary by version and infrastructure config. An app can hit the **broker limit** even when Spring permits more channels.

Distinguish two failures:

- **Spring channel checkout exhausted:** positive `channelCheckoutTimeout` and cache cap full; app waits and may throw `AmqpTimeoutException`.
- **RabbitMQ refuses more channels:** negotiated channel limit or broker resource cap reached; client receives a channel-creation error or connection/channel exception.

When investigating, compare **Spring cache metrics, live broker channel counts, negotiated limits, and logs** instead of blindly raising one setting.

### 4.4. Computing a Per-Service Budget

Suppose one pod runs:

- Two separate SMLC `@RabbitListener`s, up to 4 consumers each → **8 consumer channels**.
- One producer `RabbitTemplate` serving up to 16 concurrent publish calls → **up to ~16 active publish channels** if calls simultaneously require distinct channels.
- `RabbitAdmin`, health probes, request/reply, and background ops → reserve **4 extra channels**.
- Add ~25% headroom for bursts or config drift.

Estimate:

\[
C_{\text{pod}} \approx (8 + 16 + 4) \times 1.25 = 35
\]

You could **benchmark** `channelCacheSize=40` with `channelCheckoutTimeout=2s` in load tests rather than setting a cap of 8 and stalling producers. This is a **hypothetical sizing example**: transactional vs. non-transactional channels, separate connection factories, long-lived RPCs, publisher confirms, and listener startups all shift actual numbers. Measure live usage and p95/p99 checkout wait.

**Never lump channels across multiple connections into one single cap.** Spring's cap in CHANNEL mode applies per connection/factory; if using a **separate publisher connection**, publishers and consumers use distinct connections or factories. Budget per group while summing total broker load.

### 4.5. Multiplying the Budget by Max Replicas

If a HorizontalPodAutoscaler (HPA) has `maxReplicas=12`:

~~~text
One pod:
  1 consumer connection + 1 publisher connection   ≈ 2 TCP connections
  8 consumer channels + 16 publish channels + headroom ≈ 35 channels

Up to 12 pods:
  ≈ 24 TCP connections for those two paths
  ≈ 420 channels across application connections

Not counting:
  RabbitAdmin, health checks, other microservices,
  broker monitoring, stream consumers, connection churn.
~~~

This is a **sizing estimate**, not a fixed socket guarantee. Some factories avoid opening a publisher connection until used; conversely, one pod may host multiple factories. Actual channel usage fluctuates with load. The rule: **the broker must handle the entire deployment's budget at max replicas**, not just one pod's numbers.

## 5. Separating Publishers and Consumers When Needed

When a broker hits memory/disk alarms, RabbitMQ can **block publisher connections**. A service both consuming and publishing on one shared connection experiences cross-path interference. Spring AMQP provides `RabbitTemplate.setUsePublisherConnection(true)` to isolate publishing onto its own connection where appropriate.

~~~java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class PublisherConfig {
    @Bean("outboundRabbitTemplate")
    RabbitTemplate outboundRabbitTemplate(
            CachingConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setUsePublisherConnection(true);
        return template;
    }
}
~~~

**Benefit:** reduces the chance of producers and consumers blocking one another over one connection. **Cost:** adds an extra TCP connection, I/O threads, and channel cache to monitor. If a publisher participates in a transaction tied to a consumer channel, Spring enforces rules preventing switching to a separate publisher connection; evaluate specific transaction paths.

Splitting connections does not turn DB + RabbitMQ into a distributed transaction. When business rules require committing to the DB and reliably emitting an event, **transactional outbox** remains the right solution; when only broker publish confirmation is needed, use publisher confirms and mandatory returns per routing policy.

## 6. Executors, Consumer Concurrency, and Downstream Capacity

### 6.1. SMLC and DMLC Use Threads Differently

| Component | `SimpleMessageListenerContainer` (SMLC) | `DirectMessageListenerContainer` (DMLC) |
|---|---|---|
| Receiving deliveries from Rabbit Java client | Client callback passes message to container's internal queue | Client callback runs the listener directly |
| Container `taskExecutor` | Runs listener consumer threads | Primarily handles monitoring/consumer management |
| Rabbit Java client executor | Dispatches callback then hands off | **Critical for listener execution time** |
| Consumer count | `concurrentConsumers`/`maxConcurrentConsumers` | `consumersPerQueue` per queue |
| Impact of slow listener | Ties up SMLC task thread | Can tie up Rabbit client callback threads |

With SMLC, consumers hold threads long-term from `TaskExecutor`; ensure the pool comfortably exceeds `maxConcurrentConsumers`. With DMLC, do not raise the container task executor expecting more listener execution threads—check `CachingConnectionFactory.setExecutor` and `consumersPerQueue` instead.

### 6.2. Tuning Executors Without ACKing Prematurely

If a listener hands work to an `ExecutorService` and returns before the DB commits, `AcknowledgeMode.AUTO` ACKs as soon as the method returns. When the background task fails, the broker already considers the delivery settled.

**Solutions:** process synchronously until commit; use an async listener return type supported by your Spring AMQP version so settlement awaits completion; or write work to durable storage before ACKing. Never treat `executor.submit(...)` as a safe concurrency shortcut without redesigning the ACK boundary.

### 6.3. Downstream Is Often the Real Bottleneck

Suppose a pod runs 16 consumers while its DB pool holds only 8 connections:

~~~text
16 listeners request SQL transactions simultaneously
    |
    +-- 8 listeners acquire DB connections
    |
    +-- 8 listeners wait on pool, holding threads + unacked deliveries
                    |
              timeouts / retries / redeliveries
~~~

If the database is already saturated, raising `concurrency` to 32 worsens load. Coordinate:

- Size consumer concurrency to the DB connection pool and query times.
- Keep prefetch modest; avoid holding hundreds of unacked messages in the JVM.
- Configure timeouts, pool caps, and backoff for transient downstream failures.
- Enforce rate limits or circuit breakers for external APIs.
- Use DLQ/parking lots for permanent errors; avoid hot requeue loops.

## 7. Spring Boot: Configuring a Testable Baseline

Example for an **AMQP 0-9-1** service using `CachingConnectionFactory` in CHANNEL mode, SMLC, and publisher confirms:

~~~yaml
# application.yml — illustrative values, benchmark before production
spring:
  lifecycle:
    timeout-per-shutdown-phase: 45s
  rabbitmq:
    host: rabbitmq.internal.example
    port: 5672
    virtual-host: orders
    connection-timeout: 5s
    requested-heartbeat: 30s
    cache:
      connection:
        mode: channel
      channel:
        size: 40
        checkout-timeout: 2s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      type: simple
      simple:
        concurrency: 4
        max-concurrency: 8
        prefetch: 16
        acknowledge-mode: auto

server:
  shutdown: graceful
~~~

**Note on example:** `5672` illustrates plaintext AMQP for a test network. Production should typically use AMQPS/TLS with secret-managed credentials and CA/hostname verification. Values `40/2s/4–8/16` are a **test baseline**, not optimal defaults.

| Property | Meaning | Risk When Misconfigured |
|---|---|---|
| `spring.rabbitmq.cache.connection.mode` | Selects `channel` instead of `connection` | CONNECTION mode adds sockets/caches and affects `RabbitAdmin` |
| `spring.rabbitmq.cache.channel.size` | Cached idle channels or conditional channel cap | Too low causes churn/timeouts; too high consumes broker resources |
| `spring.rabbitmq.cache.channel.checkout-timeout` | Wait for channel; positive value enforces cap | Requests stall or fail when channels exhaust |
| `spring.rabbitmq.listener.simple.concurrency` | Minimum SMLC consumers | Increases threads/channels and DB transactions |
| `spring.rabbitmq.listener.simple.max-concurrency` | Maximum SMLC consumers | In-pod autoscaling still depends on executor capacity |
| `spring.rabbitmq.listener.simple.prefetch` | Per-consumer unacked delivery bound | Large payloads inflate heap |
| `publisher-confirm-type: correlated` | Tracks publish accept/nack | Does not prove consumer processed successfully |
| `publisher-returns: true` + `mandatory` | Detects unroutable publishes | Must inspect returned messages, not only confirm ACK |
| `server.shutdown` and `timeout-per-shutdown-phase` | Gives Spring time to stop lifecycle beans | Must align with pod, listener, and downstream timeouts |

Spring Boot supports externalized configuration: never hardcode passwords in repos; inject connection details from Kubernetes Secrets, secret managers, or environment variables per operational standards.

### 7.1. Java Config to Cap Channels Deliberately

When using plain Spring Framework or managing beans manually:

~~~java
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RabbitConnectionConfiguration {

    @Bean
    CachingConnectionFactory connectionFactory() {
        CachingConnectionFactory factory =
                new CachingConnectionFactory("rabbitmq.internal.example");
        factory.setVirtualHost("orders");
        factory.setChannelCacheSize(40);
        factory.setChannelCheckoutTimeout(2_000L);

        // In production add TLS, secrets, reconnect policy,
        // and an executor matching your RabbitMQ Java Client version.
        return factory;
    }
}
~~~

This is an **alternative** to auto-configuration—never declare a manual factory while accidentally letting Spring Boot create another. Changing `channelCacheSize` on a live capped factory may require establishing a fresh connection to take effect; roll out changes controllably.

### 7.2. Enforce Limits on the RabbitMQ Broker Too

The broker can configure `channel_max` and connection/resource limits. Changing broker limits affects **every** service sharing that node, so never use it as a band-aid for one deployment's timeouts.

Safe process:

1. Sum connections/channels at **`maxReplicas`** across all apps sharing the broker/vhost.
2. Verify limits and live counts via management/metrics and `rabbitmq-diagnostics` on authorized brokers.
3. Keep client channel caps inside the broker's negotiated limit.
4. Reserve headroom for admin, monitoring, consumer failover, and rolling updates.
5. When hitting broker limits, investigate channel leaks, cache modes, excessive connections, or runaway scaling before raising caps.

**Never equate per-connection max channels with total broker max channels.** If 10 connections each cap at 40, total channels can reach ~400—excluding other connections.

## 8. Kubernetes Deployment: Requests, Limits, and Shutdown

Example manifest deploying **a Spring Boot consumer service**; swap image and endpoints for your real infrastructure:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-consumer
  namespace: applications
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: orders-consumer
  template:
    metadata:
      labels:
        app: orders-consumer
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders-consumer
          image: registry.example.com/orders-consumer:1.3.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: "500m"
              memory: "768Mi"
            limits:
              cpu: "1500m"
              memory: "1536Mi"
          env:
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=55.0 -XX:+ExitOnOutOfMemoryError"
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            initialDelaySeconds: 10
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            initialDelaySeconds: 30
            periodSeconds: 10
            timeoutSeconds: 2
~~~

This manifest assumes **Spring Boot Actuator health probes** are enabled on port 8080. For consumer-only workers with no HTTP server, use a suitable alternative probe or deliberately add a health endpoint. Never expose sensitive Actuator routes outside trusted networks.

**Why do requests and limits differ?**

- Requests (`500m`/`768Mi`) reserve capacity for scheduling; pods may burst higher while node capacity permits.
- CPU limit (`1500m`) caps CPU and throttles excess demand.
- Memory limit (`1536Mi`) is a hard cgroup cap; the JVM must retain headroom beyond heap for native memory and thread stacks.
- Any sidecar containers in the pod carry **their own resource requests/limits**; never forget to account for sidecars separately from Java heap.

For latency-sensitive services, measure CPU limit/throttling impact and align with cluster quota policies. **Do not blindly strip all limits:** missing limits or under-sized requests can overload nodes and disrupt co-located workloads.

### 8.1. Readiness Does Not Necessarily Mean Consumers Are Truly Ready

A passing HTTP readiness check only shows the app answered the configured probe. It **does not prove** `@RabbitListener` subscribed to the queue, connections are healthy, or backlogs are draining.

A consumer-only service might be ready for AMQP without serving HTTP requests; Kubernetes Service readiness and listener health operate on separate layers. You can expose listener registry health indicators/metrics, yet never put transient RabbitMQ faults into **liveness** where they restart every pod during a broker outage.

Good observability separation:

- **Liveness:** JVM process is healthy, not deadlocked or unrecoverably stuck.
- **Readiness:** app can serve traffic for its role; HTTP services refuse new requests while shutting down.
- **Messaging health:** connections, listener containers, active consumers, queue lag, and publisher confirm errors tracked as dedicated metrics/alerts.

### 8.2. Graceful Shutdown Protects In-Flight Deliveries

During scale-down or rolling updates, Kubernetes sends `SIGTERM`, waits `terminationGracePeriodSeconds`, and sends `SIGKILL` if the pod has not exited.

Desired sequence:

~~~mermaid
sequenceDiagram
    participant K as Kubernetes
    participant A as Spring application
    participant L as @RabbitListener
    participant DB as Database
    participant B as RabbitMQ
    K->>A: SIGTERM
    A->>L: Stop receiving new deliveries via lifecycle
    L->>DB: Finish active transaction
    DB-->>L: COMMIT
    L->>B: ACK if channel still open
    L-->>A: Listener stops
    A-->>K: Process exits
~~~

If killed before transaction/ACK completes, RabbitMQ can redeliver unacked deliveries when the connection closes. That is standard **at-least-once** behavior, not a reason to skip ACKs; consumers must be idempotent.

Set `terminationGracePeriodSeconds` larger than actual listener + Spring lifecycle + business transaction shutdown time. Do not set absurdly long timeouts unconditionally; enforce business timeouts and recovery paths for hung tasks. With request/reply or async listeners, monitor pending `Future`s/tasks too.

### 8.3. RollingUpdate Also Spikes Resource Budgets Temporarily

With `maxSurge=1`, a 12-replica deployment temporarily runs **13 pods**, plus terminating old pods whose sockets have not closed yet. The broker needs headroom for connection/channel churn during deployments.

Meanwhile, `maxUnavailable=0` does not guarantee RabbitMQ has healthy consumers: readiness probes check only what you configured. Watch **consumer count**, queue lag, and listener errors throughout rollouts.

## 9. Autoscaling: Adding Pods Also Multiplies Connections, Channels, and Unacked

### 9.1. CPU-Based HorizontalPodAutoscaler

Example Kubernetes HPA `autoscaling/v2`:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: orders-consumer
  namespace: applications
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: orders-consumer
  minReplicas: 2
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleDown:
      stabilizationWindowSeconds: 300
~~~

HPA CPU utilization is computed **against the container's CPU request**, not its CPU limit. Without proper requests, CPU utilization metrics may not drive HPA as expected.

HPA handles **CPU-bound** load, but **does not guarantee faster RabbitMQ backlog draining**:

- If CPU stays low while threads block on DB/API calls, CPU-based HPA may never scale despite huge queue backlogs.
- If each pod opens 8 consumers, scaling 2 → 12 replicas jumps consumer registrations from 16 to 96, hammering the database abruptly.
- If RabbitMQ hits memory/disk alarms, scaling out consumers may help drain in some cases yet also increases connection, channel, ACK, and I/O overhead.

### 9.2. Scale on Queue Lag/Latency Rather Than CPU Alone

For I/O-waiting message workloads, consider **external metrics** or KEDA's RabbitMQ scaler using queue length, message rates, or version-appropriate indicators. Define each signal clearly:

| Metric | When Useful | Caution |
|---|---|---|
| `messages_ready` | Backlog waiting for dispatch | Excludes deliveries already sent awaiting ACK |
| `messages_unacknowledged` | In-flight deliveries | High counts can reflect large prefetch rather than missing pods |
| Oldest message age | Processing latency SLO | Requires dedicated metric and accurate clocks/retention |
| End-to-end processing lag | Scaling on business completion time | Requires instrumentation by event ID/timestamp |
| CPU/memory saturation | Pods genuinely starved of compute/heap | Can be a symptom of bugs/GC/retries |
| DB pool wait / downstream 429 | Downstream is overloaded | **Lower or cap** concurrency rather than scaling out |

For instance, if a queue holds 100,000 messages while the DB sustains 200 transactions/second, adding 50 pods adds zero real throughput while escalating contention. Set **`maxReplicas` from broker and downstream capacity**, not queue depth alone.

### 9.3. Message Distribution Across Multiple Replicas

Pods consuming the same queue act as **competing consumers**. This is natural horizontal scaling, yet parallel consumers do not preserve business completion order. When ordering by `orderId` is required, use sharded routing, Single Active Consumer, or version guards; HPA changes how consumers distribute across partitions.

During scale-down, unacked deliveries finish within grace or redeliver once channels/connections close. Never rely on "a pod only ran once" for exactly-once guarantees; preserve stable `eventId`s with inbox/unique business keys.

## 10. End-to-End Sizing Example from Pod to RabbitMQ

Assume an ordering system with **illustrative** requirements:

- Peak 600 events/second for 10 minutes, 128 KiB average payload.
- Mean processing time 0.12 s/event, higher p99 due to DB latency.
- Starts at 3 pods, HPA scales up to 12 pods, `maxSurge=1`.
- Up to 8 SMLC consumers per pod, `prefetch=16`.
- 1 consumer connection and 1 publisher connection per pod when publishing is active.
- Channel cap sized at 40 on the main connection; publisher connection budgeted separately.

### 10.1. Concurrency Estimate

By Little's Law:

\[
600\ \text{msg/s} \times 0.12\ \text{s/msg}
= 72\ \text{average concurrent tasks}
\]

At 12 pods × 8 consumers = **96 consumer slots** maximum. This nominal parallelism **does not guarantee 600 msg/s** if DB pools/CPU/network lag; test steady state and tail latency. With only 3 pods × 8 = 24 slots, ideal throughput is ~200 msg/s if 0.12s processing holds.

### 10.2. Unacked and Payload Memory Estimate

At `maxReplicas=12`:

\[
12\ \text{pods} \times 8\ \text{consumers/pod} \times 16\ \text{prefetch}
= 1536\ \text{deliveries}
\]

At 128 KiB raw payload each, approximate ceiling:

\[
1536 \times 128\ \text{KiB} = 192\ \text{MiB raw payloads}
\]

With 1 extra pod during rolling update, counts reach **13 × 8 × 16 = 1,664 deliveries**, or **208 MiB raw payloads** across the deployment—excluding deserialized objects, headers, GC, and business state. Never divide 208 MiB evenly to pick a pod memory limit: load varies across pods and heap/native memory hold much more.

### 10.3. Connection/Channel Estimate

~~~text
Steady state at 12 pods:
  12 consumer connections + up to ~12 publisher connections
  = roughly 24 connections when both paths are active

Rolling update temporarily at 13 pods:
  roughly 26 connections

Channel budget:
  each pod up to ~35 channels under sizing assumptions,
  roughly 455 channels deployment-wide at 13 pods
  (spread across multiple connections/factories).
~~~

**Other services also share RabbitMQ**, so sum across the entire broker/cluster and reserve headroom for admin, metrics, and replication connections. Never sum channels across multiple connections and compare directly to per-connection `channel_max`.

### 10.4. Sizing Conclusions

These numbers form **hypotheses to benchmark**, not final truths:

1. If 3 pods build a backlog at peak, measure whether CPU, DB, or broker is the limit.
2. If DB capacity remains, raise pods or consumers incrementally while keeping channel caps and executors spacious.
3. Watch p95/p99 processing latency, RabbitMQ disk/memory alarms, and backlog.
4. Once saturation appears, throttle bursts or apply backpressure instead of scaling replicas endlessly.

## 11. Pre-Deployment Measurement and Stress-Test Scenarios

Do not test only the happy path. CPU, memory, and channel limits typically surface under sudden spikes or slow downstreams.

| Scenario | Staging Adjustment | What to Verify |
|---|---|---|
| Tight CPU cap | Lower CPU limit or run CPU-bound load | Throttling, p99 listener/confirm latency, heartbeat stability |
| Memory near limit | Large messages, high prefetch, heavy deserialization | GC/OOM behavior; never ACK before DB commit |
| Low channel cap | `size=8`, `checkout-timeout=2s` with heavy concurrency | Timeouts retried with backoff; zero lost outbox events |
| Uncapped channels | `checkout-timeout=0` with publish burst | Broker channel churn/count; cache size is not a hard cap |
| Exhaust RabbitMQ `channel_max` | Staging broker with small negotiated limit | Client detects channel-creation errors; clear alerts fire |
| Many pods scaling simultaneously | HPA `maxReplicas` or manual scale test | Total sockets/channels, broker CPU/memory/disk, DB load |
| Slow downstream DB | Cap DB pool, inject SQL latency | Unacked grows, pool waits/timeouts; no retry storms |
| Disconnect mid-unconfirmed publish | Proxy/fault injection | Outcome UNKNOWN; retries reuse same event ID, consumer dedupes |
| Kill pod after DB commit before ACK | Fault injection on real consumer | Redelivery occurs without double business writes |
| Rolling update | Production-like `maxSurge`/termination grace | Listeners stop cleanly; quorum/broker health intact |
| Broker flow control | Trigger controlled staging alarm | Publishers blocked, backlog behavior, clean recovery |
| Poison message | Continuously failing payload | Bounded retries, DLQ/parking routing, error metrics |

**Use real RabbitMQ** in staging or Testcontainers for integration/fault tests. Mocking `RabbitTemplate` cannot simulate channel checkouts, broker flow control, dropped ACKs, or redeliveries.

### Step-by-Step Benchmark Process

1. Pin RabbitMQ, Erlang, Spring AMQP, Java Client, JDK, TLS, queue types, durability flags, and publisher confirm settings.
2. Run a warm-up long enough to stabilize channel caches, JIT, and DB pools.
3. Ramp load incrementally (e.g., 100 → 200 → 400 → 600 msg/s) at target payload sizes.
4. Record **committed business throughput**, p50/p95/p99 latency, RabbitMQ ready/unacked, CPU throttling, RSS/GC, and channel counts.
5. Change **one primary variable at a time**: concurrency, prefetch, channel cache/cap, JVM heap headroom, or `maxReplicas`.
6. Test short bursts, sustained peaks, load drop-offs, and restarts/rolling deployments.
7. Reconcile published, consumed, and DB-committed events; audit duplicates, retries/DLQ, and returned publishes.
8. Document final configs, charts, and SLO trade-offs rather than chasing the highest raw msg/s run.

## 12. Observability and Alerting Across Every Limit Layer

A single RabbitMQ dashboard is not enough. When processing slows, you must pinpoint whether work stalled **before delivery, inside the listener, waiting on DB, or waiting on a channel**.

| Layer | Metrics / Logs to Collect | Alert Conditions |
|---|---|---|
| Kubernetes CPU | CPU usage vs. request/limit; throttled periods and time | Sustained throttling alongside rising p99 latency |
| Kubernetes memory | Container RSS/working set; memory limit; OOMKilled/restarts | Steady memory growth, OOMKills, abnormal GC |
| JVM | Heap used/committed/max, metaspace, direct buffers, GC pauses, live threads | Heap near ceiling, rising native memory, high GC overhead |
| Spring Rabbit connection | Connections opened/closed, reconnects, `ConnectionBlockedEvent` | Connection churn or broker flow control |
| Channel/cache | `getCacheProperties()`, idle/high-water, channels opened/closed, checkout timeouts | Channel churn or saturated cap |
| Listener | SMLC/DMLC consumer count, listener processing time, errors | Fewer consumers than configured; slow processing |
| Broker queue | `messages_ready`, `messages_unacknowledged`, deliver/ack/redeliver rates | Growing backlog, rising unacked, redelivery spikes |
| Publisher | Confirm in-flight/latency, NACKs, returned messages | Misrouted messages or slow broker/connections |
| Downstream | DB pool active/idle/pending, SQL latency, HTTP 429/5xx/timeouts | Scaling pods only worsens contention |
| Retry/DLQ | Retry attempts, DLQ count, failed message age | Poison messages or missing circuit breakers |

### 12.1. Kubernetes Metrics to Place Next to Latency

With cAdvisor/Prometheus, common metric names include:

~~~text
container_cpu_usage_seconds_total
container_cpu_cfs_throttled_periods_total
container_cpu_cfs_throttled_seconds_total
container_memory_working_set_bytes
kube_pod_container_status_restarts_total
~~~

Exact availability and naming depend on Kubernetes, runtime, cAdvisor, and exporter/recording rules. Never copy a PromQL expression without verifying live cluster metrics. Always compare CPU throttling alongside **listener latency** and **CPU usage**, because raw throttling alone does not pinpoint the bottleneck.

### 12.2. Tracking Channel Cache via Spring

`CachingConnectionFactory.getCacheProperties()` exposes stats like `channelCacheSize`, idle channels, and high-water marks (depending on cache mode and version):

~~~java
import java.util.Properties;
import org.springframework.amqp.rabbit.connection.CachingConnectionFactory;

public class RabbitCacheDiagnostics {
    private final CachingConnectionFactory factory;

    public RabbitCacheDiagnostics(CachingConnectionFactory factory) {
        this.factory = factory;
    }

    public Properties snapshot() {
        return factory.getCacheProperties();
    }
}
~~~

Export these as periodic gauges/metrics or controlled logs—never fetch/log full properties on every message. High-water mark **reaching cache size is not automatically an error**; check channel open/close rates, checkout waits/timeouts, broker load, and publish p99.

### 12.3. Interpreting Metric Patterns

**Scenario A:** High CPU usage, heavy throttling, rising queue lag, yet DB pool has idle capacity. Likely CPU-bound listeners; raise CPU requests/limits or optimize deserialization/GC before adding replicas.

**Scenario B:** Low CPU, high `messages_unacknowledged`, large DB pool pending count, slow SQL p99. Consumers are blocked on DB; lower concurrency/prefetch or tune the DB instead of scaling HPA.

**Scenario C:** Publish p99 spikes and `AmqpTimeoutException` appears while RabbitMQ CPU sits low. Inspect channel cap/checkout timeout, long-lived consumer channels, and request/reply; channels may be exhausted despite an idle broker.

**Scenario D:** `OOMKilled` after raising prefetch on large payloads while heap charts still show headroom. Inspect native/direct memory, buffers, thread stacks, and RSS instead of blindly raising `-Xmx`.

## 13. Troubleshooting Runbooks

### 13.1. Pod Gets `OOMKilled`

1. Inspect `kubectl describe pod`, container termination reason, and restart count (with proper permissions).
2. Compare memory limit, container RSS/working set, and JVM heap + native memory.
3. Check recent changes: consumer count, prefetch, payload size, deserialization, retry loops.
4. Throttle burst/concurrency/prefetch to stabilize if needed, never masking a memory leak by raising limits endlessly.
5. After pod restarts, audit unacked redeliveries and inbox/idempotency to prevent duplicate writes.
6. After tuning memory/JVM flags, re-run peak load and monitor GC over an adequate window.

### 13.2. Channel Acquisition Failures

1. Verify whether `channelCheckoutTimeout` is positive, plus live `channelCacheSize` and cache mode.
2. Count consumer channels, concurrent producer calls, request/reply channels, and transactional channel groups.
3. Compare Spring cache high-water marks against broker-reported channel counts.
4. Distinguish Spring checkout timeouts from negotiated `channel_max` or broker-closed channels.
5. Trim non-essential concurrency, isolate publisher connections if justified, or raise caps **under load testing**.
6. When publish outcomes are unknown due to channel/connection failures, retry via outbox with the same `eventId` and idempotent consumers.

### 13.3. Backlog Grows Despite Adding Replicas

1. Verify broker consumer counts actually rose rather than listeners failing to connect/subscribe.
2. Measure **business commits/s**, not merely deliveries/s.
3. Inspect downstream DB/APIs and timeouts; when saturated, extra replicas cannot clear the bottleneck.
4. Check broker resource alarms, queue leaders/replication, disk I/O, and flow control.
5. Inspect prefetched-unacked counts and memory; lower prefetch if messages pile up inside apps.
6. Tune HPA/KEDA to lag and downstream capacity with cooldowns to prevent thrashing.

### 13.4. Frequent Reconnects After Capping CPU

1. Correlate throttling with JVM GC pauses, blocked threads, and RabbitMQ heartbeat logs.
2. Check whether network/proxy idle timeouts sever connections.
3. If CPU quota is starved, add CPU headroom or reduce CPU-heavy listener work.
4. Inspect `requested-heartbeat`/connection timeout settings and callback executors.
5. Recover unknown publisher confirms and consumer unacked deliveries under at-least-once semantics; never ACK using a delivery tag from a closed channel.

## 14. Common Misconceptions

| Misconception | Reality |
|---|---|
| "CPU request 500m means the container can only ever use half a core." | Requests guide scheduling/shares; CPU limits enforce the cap |
| "CPU limits only affect math, not RabbitMQ." | Callbacks, heartbeats, serialization, ACKs, and health probes all consume CPU |
| "Setting `-Xmx` equal to memory limit is safe." | JVM also needs metaspace, native/direct buffers, thread stacks, and GC |
| "No Java heap OOME means it wasn't OOMKilled." | Kernel can kill for cgroup memory exhaustion while heap has space |
| "Channel cache 25 means at most 25 channels." | When `checkoutTimeout=0`, 25 is only the idle cache cap |
| "RabbitMQ's `channel_max` is cluster-wide." | It applies per negotiated connection |
| "Adding one pod only costs CPU." | Each pod also adds TCP connections, channels, consumers, in-flight deliveries, and DB connections |
| "Doubling concurrency and prefetch doubles speed." | Can saturate DB/heap/channels and worsen p99 |
| "SMLC and DMLC run listeners on the same `taskExecutor`." | SMLC runs listeners on `taskExecutor`; DMLC runs directly on RabbitMQ client threads |
| "Green HTTP readiness means RabbitMQ listeners are healthy." | Monitor listener containers, queue lag, and connections separately |
| "SIGTERM guarantees all active deliveries finish ACKing." | Exceeding grace triggers SIGKILL; unacked messages redeliver |
| "HPA `maxReplicas` is the max pods during rolling updates." | `maxSurge` temporarily adds extra pods |
| "When RabbitMQ slows down, just raise `maxReplicas`." | Broker or DB may be the bottleneck; scaling out worsens load |
| "Publisher confirms and connection caching give exactly-once." | You still need outbox/idempotency and ACK/retry controls for duplicates |

## 15. Pre-Production Readiness Checklist

1. **Workload/SLO:** document peak msg/s, p95/p99 payload size, processing duration, queue type, replay/ordering, and durability.
2. **CPU:** set realistic requests/limits; measure throttling, concurrency, and p99 latency.
3. **Memory:** size container limits with headroom above JVM heap; measure RSS, GC, native memory, and thread counts.
4. **Prefetch:** compute `activeConsumers × prefetch × payload`; inspect client memory and broker unacked counts.
5. **Connections:** know exact factories, TCP connections, and publisher connections per pod.
6. **Channels:** distinguish idle cache from hard cap; set `channelCheckoutTimeout` intentionally and check against broker `channel_max`.
7. **Executors:** size SMLC listener pools and DMLC client executors to actual execution behavior.
8. **Downstream:** keep consumer concurrency within DB/API limits; add backoff/circuit breakers for transient faults.
9. **Reliability:** configure publisher confirms + returns, ACK after commit, bounded retries, DLQ, transactional outbox, and idempotency as required.
10. **Scaling:** sum budgets at HPA `maxReplicas`, `maxSurge`, and across all services sharing the broker.
11. **Shutdown:** test SIGTERM/grace period/lifecycle timeouts; ensure post-crash redeliveries do not duplicate side effects.
12. **Monitoring:** dashboard and alert on CPU throttling, OOMKilled, channels, broker alarms, ready/unacked, confirms, DLQ, and DB pool waits.
13. **Benchmarks:** test steady state, bursts, downstream faults, rolling deploys, and recovery against a real broker.
14. **Security:** enforce TLS, least-privilege user/vhost permissions, network isolation for broker Management/Prometheus, and secret rotation.
15. **Rollback/runbooks:** document emergency concurrency/replica reductions, outbox retention, and DLQ handling.

### Official Version-Specific References

- [Spring AMQP — Connection and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory`, channel cache modes, checkout timeout, cache statistics.
- [Spring AMQP — Threading and Asynchronous Consumers](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/threading.html): SMLC vs. DMLC executor differences.
- [Spring AMQP — Listener Concurrency](https://docs.spring.io/spring-amqp/reference/amqp/listener-concurrency.html): `concurrentConsumers`, `maxConcurrentConsumers`, `consumersPerQueue`.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): prefetch, ACK, shutdown, and container attributes.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.*` and cache/listener properties.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): CPU/memory requests, limits, and cgroup effects.
- [Kubernetes — Horizontal Pod Autoscaling](https://kubernetes.io/docs/tasks/run-application/horizontal-pod-autoscale/): HPA CPU utilization, replica bounds, and scaling behavior.
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/): SIGTERM, grace periods, and pod termination.
- [RabbitMQ — Connections](https://www.rabbitmq.com/docs/connections): TCP connection resources, heartbeats, and limits.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): AMQP channels, negotiated `channel_max`, and resource impact.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): unacknowledged delivery bounds and prefetch semantics.

**Conclusion:** When deploying **SPRING_AMQP**, manage **pod CPU/memory, JVM heap/native memory, TCP connections, AMQP channels, listener executors, and prefetch** as a unified resource budget. Set requests/limits to protect nodes, use `CachingConnectionFactory` deliberately for caching vs. capping, size concurrency to DB/API limits, and total everything at `maxReplicas + maxSurge`. Then prove via benchmarks and fault tests that resource caps **never drop data, ACK prematurely, or trigger retry storms**. The goal is not maximizing threads or channels, but sustaining throughput, tail latency, and message reliability within sustainable operational bounds.
