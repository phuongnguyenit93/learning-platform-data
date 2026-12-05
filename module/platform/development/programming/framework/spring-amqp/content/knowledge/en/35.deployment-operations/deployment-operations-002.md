# Readiness, Liveness, and Decisions When the Broker Is Unavailable

## 1. The Problem: Should the Application Restart When RabbitMQ Goes Down?

In the **Deployment and Operations** chapter of **SPRING_AMQP**, systems typically have multiple applications exchanging events over RabbitMQ. One service emits messages with `RabbitTemplate`, another processes them with `@RabbitListener`; exchanges, queues, and bindings route data, while publisher confirms, acknowledgments, retries, and dead-lettering enable reliable error handling.

Imagine a Kubernetes cluster with three replicas of Orders API and two replicas of Payment Worker. When RabbitMQ stops accepting connections for two minutes:

- **Orders API** still receives HTTP requests and its database is healthy, but it cannot immediately send `OrderCreated`.
- **Payment Worker** is still a healthy Java process, yet `@RabbitListener` temporarily receives no deliveries.
- Spring AMQP can attempt to reconnect, but re-establishing a connection does not prove that topology, consumers, and business side effects have recovered.
- If liveness probes query RabbitMQ and fail, Kubernetes may restart **all pods simultaneously**, widening the outage.
- If readiness on every Orders API replica flips `DOWN` when RabbitMQ fails, Kubernetes may stop routing HTTP traffic to **all** replicas—even endpoints that could still respond via a transactional outbox.

Therefore, there is no one-size-fits-all rule like **"RabbitMQ down means health down."** You must distinguish **liveness**, **readiness**, **startup**, **broker health**, and each application's **ability to fulfill its business contract**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain what Kubernetes uses liveness/readiness/startup probes for and why these probes are not interchangeable.
2. Understand Spring Boot Actuator's `ApplicationAvailability` and `/actuator/health/liveness`, `/actuator/health/readiness` endpoints.
3. Decide **whether to include RabbitMQ in readiness** based on producer, consumer, synchronous API, request–reply, and outbox roles.
4. Write Spring Boot/Kubernetes configurations and observe listener signals, publisher confirms, and topology without creating restart loops.
5. Design degradation, retries, circuit breakers, graceful shutdown, backlog recovery, metrics, and incident runbooks.
6. Test broker unavailability at startup and at runtime, and verify system recovery at the **business level**, not just the connection level.

## 2. Liveness, Readiness, Startup: Three Different Questions

| Probe | Question Answered | If Kubernetes Sees Repeated Failures | Should It Depend on RabbitMQ? |
|---|---|---|---|
| **Liveness** | Is this process broken to the point where **restarting itself** could fix it? | Kubelet restarts the container per policy | **No**, the broker is an external dependency |
| **Readiness** | Can this pod **receive the traffic Kubernetes routes to it** and honor its contract? | The pod is removed from Service endpoints; it is not restarted solely for being unready | **Depends on service contract**, not by default |
| **Startup** | Did the application complete initialization within the allowed budget? | If exceeded, kubelet restarts the container | Usually checks app startup, not broker health |

**Key point:** A readiness failure **does not kill the pod**. Only a liveness failure signals kubelet to restart the container. A startup probe, when configured, holds off liveness/readiness probes until startup succeeds or exceeds its threshold.

### 2.1. A Sensible Lifecycle

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> READY: App initialized, contract ready
    STARTING --> STARTING: Startup probe within budget
    READY --> NOT_READY: Lost capacity to serve required traffic
    NOT_READY --> READY: Dependency/logic recovered
    READY --> STOPPING: SIGTERM / rollout
    NOT_READY --> STOPPING: SIGTERM
    STOPPING --> [*]: Controlled shutdown
    note right of READY
        Liveness stays OK when the broker
        is temporarily disrupted while app is alive
    end note
```

When the broker disconnects, a consumer may enter a **recovering** state. This is not automatically a sign that the process needs a restart. Let Spring AMQP reconnect while monitoring/alerting and applying your in-flight work policy.

### 2.2. Kubernetes Readiness Does Not Control RabbitMQ Consumers

Pod readiness tells Kubernetes whether to include the pod in **Service endpoints** receiving network traffic. It **does not send commands** to RabbitMQ to stop consumers, does not call `RabbitListenerEndpointRegistry.stop()`, and does not close AMQP connections.

A `@RabbitListener`-only pod with no HTTP business API can still receive RabbitMQ deliveries even when Kubernetes readiness is `false`—as long as the listener is running and the broker is dispatching messages. If you need to actively pause consumers for maintenance or business conditions, manage the **listener container lifecycle** separately.

## 3. Four Levels of "Health" in a Spring AMQP Application

Do not conflate these signals:

| Level | What Can Be Observed? | What Is **Not** Yet Proven |
|---|---|---|
| **JVM/web alive** | `/actuator/health/liveness` returns `UP`; HTTP server responds | Whether RabbitMQ is connected |
| **Broker basically reachable** | Rabbit health indicator can open/interact with a connection | Exchanges, queues, bindings, publish/consume permissions are valid |
| **Data path active** | Publisher confirms + returns, consumer count, listener events | Message committed to database or processed once |
| **Business recovered** | Event IDs completed, outbox drained, DB consistent, backlog/DLQ controlled | Not every business endpoint necessarily shares the same SLO |

```mermaid
flowchart TD
    A["App returns liveness UP"] --> B{"Is RabbitMQ reachable?"}
    B -->|No| C["Liveness stays UP; degrade/alert/retry"]
    B -->|Yes| D{"Are topology, listeners, and publish path valid?"}
    D -->|No| E["Readiness per contract; fix route/consumer"]
    D -->|Yes| F{"Are business results and backlog within SLO?"}
    F -->|No| G["Reconcile/outbox/DLQ/drain; report degraded"]
    F -->|Yes| H["Confirm end-to-end recovery"]
```

A **publisher confirm** confirms the broker accepted the publish at the protocol level, not that a consumer processed it. With `mandatory=true`, an unroutable message can still be broker-confirmed; you must inspect **publisher returns**. A `@RabbitListener` consumer can be running while throwing exceptions and retrying continuously; checking the connection alone is not enough.

## 4. Deciding Readiness by Service Role

Answer this question: **if the broker is unavailable, can the application still fulfill the requests Kubernetes is about to route to it?**

| Application Type | Behavior When Broker Is Down | Should Readiness Depend on RabbitMQ? | What to Monitor |
|---|---|---|---|
| **HTTP API requiring immediate publish to complete request** | Must not fake success; return transient error/shed load or persist at an appropriate tier | **Consider yes**, but avoid dropping all replicas from the Service when sharing one broker | Publisher confirms/returns, publish errors, API 503 rate |
| **HTTP API with transactional outbox** | Can still commit request + outbox and return `202 Accepted` if contract allows deferred processing | Usually **no**: readiness depends more on DB/outbox capacity than the broker | Outbox age/count, relay failures, business lag |
| **RabbitMQ consumer-only service** | Listener recovery, no inbound HTTP traffic to receive | HTTP readiness generally **cannot control consumption**; monitor consumer health separately | Active consumers, delivery/ack rate, backlog, DLQ |
| **Request–reply API over RabbitMQ** | RPC timeout or missing reply; cannot treat as completed | Consider broker in readiness **or** handle per-request failures/circuit breaker | RPC timeouts, correlation, reply queues, SLO |
| **Hybrid API with RabbitMQ-independent endpoints** | Part of the API remains usable | Avoid taking down the entire ingress over one feature | Overall readiness, per-capability health, per-route error rates |
| **Outbox batch/relay** | Defer publishing, retry with bounded backoff after broker recovers | Kubernetes readiness is usually not the primary signal; monitor relay progress | Pending events, oldest age, confirm latency |

### 4.1. If All Replicas Share One Broker, Should All Readiness Probes Go Down?

Adding `rabbit` to the readiness of three Orders API replicas can turn **all three** `NotReady` during a shared broker outage. With a ClusterIP/NodePort Service, zero endpoints may remain available and callers will not even receive a structured business HTTP response like `503 Retry-After`; connections to the Service may fail before reaching the application.

Thus there are two valid policies depending on requirements:

- **Fail at ingress:** Report ready only when mandatory dependencies are ready. Useful when incoming traffic would always fail and an external failover route exists, accepting that all endpoints may vanish.
- **Fail at request boundary:** Keep receiving traffic, returning controlled `503`/`429` responses on RabbitMQ-dependent endpoints while independent endpoints stay available. Appropriate when preserving structured error reporting or fallbacks.

Do not pick a policy based on a slogan like "readiness must check every dependency"; the decision belongs to **the API contract, SLOs, and fallback options**.

## 5. Spring Boot Actuator: Configuring Probes Properly

Spring Boot tracks `LivenessState` and `ReadinessState` via `ApplicationAvailability`. When using Spring Boot Actuator in a Kubernetes environment, liveness/readiness health groups are enabled automatically; outside Kubernetes they can be enabled explicitly for local/staging checks.

### 5.1. Dependencies and Baseline Configuration

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
```

Example `application.yml` for Spring Boot with Actuator and a Spring AMQP producer/consumer:

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
  rabbitmq:
    host: rabbitmq
    port: 5672
    connection-timeout: 5s
    requested-heartbeat: 15s

management:
  endpoints:
    web:
      exposure:
        include: "health,info"
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
      group:
        readiness:
          include: "readinessState"
```

With this configuration:

- `GET /actuator/health/liveness`: checks application liveness.
- `GET /actuator/health/readiness`: checks application readiness state.
- `GET /livez` and `GET /readyz`: additional probe paths on the **main server port** when `add-additional-paths=true`.
- Explicitly writing `include: "readinessState"` clarifies the baseline policy: **do not automatically add broker or DB** to readiness. By default, Spring Boot also does not automatically add external indicators to the readiness group.

**Do not add `rabbit` to liveness**. If the broker drops briefly, every pod may get restarted even though the JVM is healthy and listeners can self-recover.

### 5.2. Configuring RabbitMQ-Dependent Readiness: Only When Justified

If an API genuinely cannot serve any request when RabbitMQ is unavailable **and the team explicitly decides to pull pods out of traffic**, you can use:

```yaml
management:
  endpoint:
    health:
      group:
        readiness:
          include: "readinessState,rabbit"
```

This is an **alternative option**, not something to layer onto the default example unthinkingly. Use it only when Spring Boot registers a health contributor named `rabbit` (e.g., the RabbitMQ health indicator auto-configured alongside the AMQP dependency). Verify in `/actuator/health` or your version's docs before deploying.

The RabbitMQ health indicator is only a **connection/broker-reachability probe**. It does not verify that queues/bindings are valid, consumers are active, publisher confirms succeed end-to-end, or consumers are writing business data.

If the service uses a durable outbox, consider keeping `readinessState` (adding components like DB only when the contract requires it) rather than `rabbit`. Broker downtime should appear in **separate health/metrics** and outbox alerts, not necessarily fail HTTP readiness.

### 5.3. Do Not Use a Separate Management Port to Mask Main Web Port Failures

If `management.server.port` differs from `server.port`, health endpoints on the management context may return `UP` even when the main web connector cannot serve requests. `management.endpoint.health.probes.add-additional-paths=true` exposes `/livez` and `/readyz` on the **main server port**, routing probes through the actual HTTP stack under test.

Never expose actuator `/env`, `/beans`, or `/configprops` to the public Internet. Health/probe paths should sit on an administrative network or be access-controlled appropriately; avoid returning broker details, credentials, or topology to untrusted callers.

## 6. Kubernetes Deployment Example

An illustrative configuration for an HTTP service listening on port 8080:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: orders-api
          image: example.invalid/orders-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            failureThreshold: 24
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            failureThreshold: 3
            timeoutSeconds: 2
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 2
            successThreshold: 2
            timeoutSeconds: 2
```

**Explanation:**

1. The startup probe grants up to roughly `5 × 24 = 120 seconds` (excluding execution/timeout details) for the app to begin responding; until the startup probe succeeds, kubelet holds off regular liveness/readiness checks.
2. Liveness uses `/livez` **without checking RabbitMQ**, preventing restart loops when the broker fails.
3. Readiness uses `/readyz`, rejecting traffic when the app is unready, shutting down, or missing required business preconditions.
4. `terminationGracePeriodSeconds` must cover graceful shutdown, container stopping, and committing/acking in-flight messages. 60 seconds is an example and must be measured in practice.
5. `image: example.invalid/...` is a **placeholder**, not an existing image deployed in this lesson.

**Note:** If a worker runtime **does not open a web server**, these HTTP probes cannot be used directly. You can open a dedicated management HTTP server for health checks or use another suitable probe mechanism; either way, Kubernetes readiness still does not replace AMQP consumer management.

## 7. Checking Listener State When the Broker Drops and Recovers

Spring AMQP's `RabbitListenerEndpointRegistry` lets you look up a container by its declared `id`:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class PaymentEventListener {
    @RabbitListener(id = "paymentEventsListener",
            queues = "payments.events")
    public void handle(String event) {
        // Parse, transaction, idempotency, and business processing.
    }
}
```

A **lifecycle-specific** health indicator can be used for diagnostics:

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.stereotype.Component;

@Component("paymentListenerLifecycle")
public class PaymentListenerLifecycleHealth implements HealthIndicator {
    private final RabbitListenerEndpointRegistry registry;

    public PaymentListenerLifecycleHealth(
            RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    @Override
    public Health health() {
        MessageListenerContainer container =
                registry.getListenerContainer("paymentEventsListener");

        if (container == null) {
            return Health.down()
                    .withDetail("reason", "LISTENER_NOT_REGISTERED")
                    .build();
        }
        if (!container.isRunning()) {
            return Health.down()
                    .withDetail("reason", "LISTENER_NOT_RUNNING")
                    .build();
        }
        return Health.up()
                .withDetail("lifecycle", "RUNNING")
                .build();
    }
}
```

This is **not proof that the listener has an active consumer**. `isRunning()` reflects Spring-side lifecycle state; even when the container is running, creating consumers/channels or declaring queues may be failing. Full verification requires combining:

- **Broker:** consumer count/active consumers on the **specific queue**, connection/channel events.
- **Spring AMQP:** `ListenerContainerConsumerFailedEvent`, failure reasons, recovery attempts.
- **Data plane:** a controlled canary sent along the business route or observing newly processed events.
- **Business plane:** `eventId` committed in DB, backlog shrinking, DLQ/retries not spiking abnormally.

If you need to include this indicator in readiness for **a special service type**:

```yaml
management:
  endpoint:
    health:
      group:
        readiness:
          include: "readinessState,paymentListenerLifecycle"
```

This remains a **limited lifecycle signal** and **is not the default recommended config for consumer-only services**. Before choosing it, answer **what traffic** readiness controls: Kubernetes does not stop RabbitMQ deliveries just because a pod is unready.

### 7.1. Tracking Consumer Failure Events

Spring AMQP emits events such as `ListenerContainerConsumerFailedEvent` when a consumer fails. You can count failures and emit metrics:

```java
import java.util.concurrent.atomic.AtomicLong;
import org.springframework.amqp.rabbit.listener.ListenerContainerConsumerFailedEvent;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class ConsumerFailureCounter {
    private final AtomicLong failures = new AtomicLong();

    @EventListener
    public void failed(ListenerContainerConsumerFailedEvent event) {
        failures.incrementAndGet();
        // Forward to a Micrometer counter with safe queue/consumer aliases
        // in production code.
    }

    public long totalFailures() {
        return failures.get();
    }
}
```

Never put raw exceptions, payloads, emails, or tokens into metric tags. When `fatal=false`, the container can attempt recovery; when `fatal=true`, investigate the root cause rather than assuming a pod restart will fix misconfigured credentials or a missing queue.

## 8. Producer When the Broker Is Unavailable: Never Falsely Report "Sent Successfully"

`RabbitTemplate.convertAndSend(...)` not throwing an exception **does not prove** the message entered a queue and was processed. For high-reliability critical paths, distinguish:

1. Client invokes publish.
2. Broker acknowledges publish via publisher confirm.
3. Message routes to a queue vs. is returned when `mandatory` is enabled.
4. Consumer receives, commits business work, and acks.

```mermaid
sequenceDiagram
    autonumber
    participant A as Orders API
    participant T as RabbitTemplate
    participant B as RabbitMQ
    participant C as @RabbitListener
    participant D as Database
    A->>T: convertAndSend
    T->>B: publish
    B-->>T: publisher confirm
    Note over T,A: Confirm does not mean consumer finished
    B->>C: delivery
    C->>D: commit operationId
    C-->>B: ack
    Note over A,D: On network loss, confirm/ack may be unknown
```

### 8.1. APIs That Must Publish Directly

Suppose the HTTP contract is **do not accept the request unless it can be reliably enqueued**:

- When unable to connect or publisher confirm times out, **never** return a false "operation completed" response.
- Return `503 Service Unavailable` with an appropriate `Retry-After` if truly unserviceable, or return an "unknown/pending" status if publishing may already have occurred.
- On retries, use a stable `operationId` and idempotency to prevent duplicates; a timeout **does not prove** the broker never received the publish.
- Consider a circuit breaker to fail fast instead of tying up request threads indefinitely.
- If the entire API is non-functional when RabbitMQ is down, carefully weigh the pros/cons of `rabbit`-dependent readiness (especially across multiple replicas).

### 8.2. APIs with a Transactional Outbox

An alternative implementation: accept the request and persist an **outbox record in the same database transaction** as the business change. The API can return `202 Accepted` **after the DB commit succeeds**, while a worker/relay publishes the message later.

```mermaid
flowchart LR
    H["HTTP request"] --> DB[("DB transaction")]
    DB --> X["Order + Outbox PENDING"]
    X --> A["HTTP 202 + operationId"]
    X --> R["Outbox relay"]
    R -->|"RabbitTemplate"| B["RabbitMQ"]
    B --> C["Consumer"]
    C --> ST["Business state COMPLETED"]
```

When RabbitMQ is down:

- The API can stay **ready** if the DB and outbox write capacity suffice to uphold the contract.
- The relay keeps retrying with bounded backoff/budget instead of buffering endlessly in memory.
- `outbox_pending_count` and `oldest_pending_age` rise; this indicates degradation and must alert per SLO.
- Once the broker returns, the relay resumes publishing; consumers process idempotently and the application reconciles `operationId`.
- If the DB fills up, outbox writes fail, or backlog exceeds quotas/processing limits, **the API may have to reject new requests**: readiness/route-specific policies must reflect actual capacity.

**Do not treat an outbox as an instant-processing promise.** Callers must understand that `202` means **durably accepted for deferred processing**, not that downstream work has finished.

## 9. Broker Down at Startup: Fail Fast or Continue Booting?

Both strategies have their place:

| Strategy | Use When | Risks / Controls Needed |
|---|---|---|
| **Fail fast** on bad topology/credentials | Missing queues are a configuration error that should block startup | If the broker is only briefly down, can cause a crash loop |
| **Start and recover when broker is temporarily unavailable** | App uses an outbox, degraded API mode, or self-recovering listeners | Process may be up while AMQP features are unavailable; requires clear monitoring |

Several listener container properties shape this behavior:

- `missingQueuesFatal`: if required queues are missing when the broker **is reachable**, missing queues can be treated as fatal depending on container/settings.
- `recoveryInterval` or `recoveryBackOff`: interval between consumer restart attempts after non-fatal errors, depending on container type.
- `RabbitAdmin`: can declare Spring-managed topology; however, missing permissions or **mismatched queue arguments** will fail redeclaration.
- `requested-heartbeat` and connection timeout: affect how quickly failures are detected, **not business recovery guarantees**.

Never set `missingQueuesFatal=false` merely to mask a broken topology migration. If using infinite recovery, you must alert on inactive listeners, zero consumer count, rising backlog, and degraded business health.

**When the broker is completely unreachable at startup:** handling a connection failure differs from connecting to a broker that lacks the queue; do not lump both into a single "RabbitMQ down" error in runbooks.

## 10. What Happens When All Instances Lose RabbitMQ Simultaneously?

A shared outage typically unfolds over phases:

```text
t0: Broker loses connectivity
    - App liveness: UP if JVM remains healthy
    - Rabbit health: DOWN / unreachable
    - Consumers: receiving no messages
    - Direct-publish API: must fail/degrade
    - Outbox API: may keep accepting, backlog starts growing

t1: Broker/network returns
    - Connections/channels may recover
    - Queues/bindings/consumer registrations must be re-verified
    - Publisher confirms/returns and new deliveries must be truly tested
    - Outbox relay resumes sending

t2: Business recovery
    - Backlog shrinks, deliveries get acked
    - No duplicate side effects from redelivery
    - DLQ triaged, unknown eventIds reconciled
    - SLO latency and error rate return to normal thresholds
```

Right after `t1`, do not declare "incident resolved" if listeners still are not processing events or outbox pending counts keep climbing. A green connection probe does not replace verifying **business completion**.

### 10.1. Backlog and Recovery Time

Suppose a worker receives 400 new messages/second, yet processes only 300 messages/second after the broker returns. Backlog will **grow by roughly 100 messages/second** and never self-drain. If the worker processes 650 messages/second, backlog shrinks ideally at roughly `650 − 400 = 250 messages/second`, before accounting for retries/requeues and DB limits.

To estimate Recovery Time Objective (RTO), measure **actual processing throughput and message age**, not just queue ready counts. Cranking up concurrency indiscriminately can overload the DB, trigger more retries, and lower useful throughput.

## 11. Graceful Shutdown and Rolling Deployments

When Kubernetes sends `SIGTERM` to replace a pod:

1. The application stops accepting new work per its contract; Spring Boot's readiness state can reflect the shutdown phase.
2. The HTTP server stops accepting new requests and finishes in-flight requests within the configured timeout.
3. Listener containers stop accepting new deliveries and process/drain held messages according to Spring AMQP stop/prefetch policies.
4. Only committed database transactions should be acked; if the connection drops between commit and ack, the broker may redeliver and handlers must be idempotent.
5. Producers track unconfirmed publishes, while outbox relays leave `PENDING/UNKNOWN` rows for subsequent runs.
6. Connections/channels and executors close within the deadline, avoiding abrupt kills mid-processing.

```mermaid
sequenceDiagram
    participant K as Kubernetes
    participant A as Spring Boot
    participant L as Listener container
    participant B as RabbitMQ
    participant D as Database
    K->>A: SIGTERM
    A-->>K: Readiness -> stop new HTTP traffic
    A->>L: Stop / drain
    B->>L: In-flight delivery
    L->>D: Commit transaction
    L-->>B: Ack if connection still open
    L-->>A: Container stopped
    A-->>K: Process exit within grace period
    Note over B,D: Lost ack -> redelivery, idempotency required
```

By default when stopping a listener container, Spring AMQP typically tries to finish already-prefetched messages before stopping. Depending on version, `forceStop` stops after the current message and requeues prefetched deliveries. Measure drain duration, size prefetch/concurrency appropriately, and test in staging; never assume a shutdown always finishes everything.

`server.shutdown=graceful` and `spring.lifecycle.timeout-per-shutdown-phase` coordinate many phases of Spring shutdown, but **cannot create an atomic transaction across RabbitMQ ack and DB commit**. `terminationGracePeriodSeconds` must exceed your real shutdown budget (covering requests, listeners, and required teardown), with buffer.

**Never use liveness failure as a traffic-drain switch:** liveness triggers restarts, not graceful draining. For rollouts, use proper shutdown/readiness mechanisms and monitor unacked messages.

## 12. Monitoring: Separating Kubernetes Probes from Operational Alerts

### 12.1. Critical Metrics

| Component | Metric / Observation Point | When to Alert? |
|---|---|---|
| Spring Boot | Liveness, readiness, startup duration | Pod crash-looping or readiness failing to recover |
| RabbitMQ | Broker/node availability, connection/channel count | Cluster-wide broker loss, auth/TLS failures |
| Listener | Active consumer count, consumer failures, recovery attempts | Consumer count unexpectedly 0 or repeated failures |
| Queue | `messages_ready`, `messages_unacknowledged`, message age | Backlog growing/stagnating despite healthy broker |
| Producer | Confirm ack/nack/timeout, publisher returns | Unconfirmed publishes or unroutable messages |
| Retry/DLQ | Retry attempts, DLQ depth/age, requeue loops | Rising poison messages, replays failing to resolve |
| Transaction | DB failures, duplicate event IDs, rollbacks | Data plane active yet business commits failing |
| Outbox | Pending count, oldest pending age, relay attempts | API keeps accepting while deferred processing breaches SLO |
| Business | Operation completion lag, error rate, useful throughput | Infra recovered yet business remains degraded |

Build dashboards segmented by **service, environment, queue alias, and release version**. Never include emails, tokens, customer IDs, or raw payloads in metric labels, trace attributes, or logs. Correlation IDs should be harmless UUIDs cross-referenceable with stored business state.

### 12.2. Readiness Flapping and Thundering Herds

If readiness relies on an overly sensitive TCP check, brief network jitter can make pods flap `Ready ↔ NotReady`. Tune `periodSeconds`, `failureThreshold`, and `successThreshold` to your SLO. If custom readiness caches connection state, use hysteresis/budgets and avoid expensive RabbitMQ queries every few seconds.

When the broker recovers, hundreds of replicas may reconnect/redeclare/retry publishing simultaneously. Use **backoff + jitter**, bound in-flight work and concurrency to prevent thundering herds, and watch broker disk/memory alarms alongside real throughput.

## 13. Mandatory Failure Scenarios Before Deployment

Execute these in **isolated local/staging**, never intentionally killing a production broker. Scenarios should verify both probe states **and** business outcomes:

| Test | Expected Liveness | Expected Readiness | Required Business Evidence |
|---|---|---|---|
| Broker not yet up at app startup | May not respond before app starts; UP once JVM stabilizes | Depends on producer/consumer policy and contract | App does not unexpectedly crash-loop; reconnect logs/alerts appear |
| Broker drops while app is running | **UP** if app still makes progress | Outbox API may stay ready; direct-publish API per policy | No false success reported; pending/outbox grows controllably |
| Broker recovers but listener fails to subscribe | UP | Do not conclude solely from broker health | Consumer count, missing queue/permissions, and backlog detected |
| Publisher sends wrong routing key | UP | Broker health may be UP | Publisher return/canary catches error; no false queue-publish success |
| Consumer commits DB then loses ack | UP | Depends on service ability to take traffic | Redelivery produces no duplicate side effects |
| DB drops while broker stays healthy | UP if process is alive | DB-dependent outbox/API must degrade | Rejects requests when durable persistence is impossible |
| DLQ grows after recovery | UP | Usually not a reason to restart | Poison events triaged and replayed controllably |
| Rolling pod restart | Startup then UP | Drains traffic during shutdown/startup | Zero lost events, in-flight handled idempotently |

### 13.1. Local/Staging Verification Commands

For an app running on port 8080 with `add-additional-paths=true`:

```bash
curl -i http://localhost:8080/livez
curl -i http://localhost:8080/readyz
curl -i http://localhost:8080/actuator/health
```

In staging Kubernetes:

```bash
kubectl -n staging get pods -l app=orders-api
kubectl -n staging describe pod <POD_NAME>
kubectl -n staging logs deploy/orders-api --tail=100
```

`<POD_NAME>` is a placeholder. Commands are for learners to run with valid access; this lesson does not assume they were executed or report measured results.

When testing broker down/up in a test environment, observe **HTTP probes, pod restart count, RabbitMQ consumer count, publisher confirms/returns, outbox pending age, and DB results** on a unified timeline. Never snapshot a single `200` from `/readyz` and declare the test passed.

### 13.2. Fault Injection More Precise Than Pinging the Broker

- **Lost publisher confirm:** broker may have persisted the message before the connection died; producer retries with the same `eventId`, consumer handles idempotently.
- **Lost consumer ack:** DB committed but ack never reached the broker; after redelivery, DB suffers no duplicate writes.
- **Missing binding:** connection and health stay UP yet messages never reach the queue; must monitor returns/routing.
- **Broker recovered with huge backlog:** measure drain time and actual throughput ceiling, not merely consumer `isRunning`.
- **Missing permissions / queue argument mismatch:** listeners/containers can fail on incompatible topology; restarts will not self-heal the issue.

## 14. Runbook: Handling an Unavailable RabbitMQ

| Step | Do | Avoid |
|---|---|---|
| **1. Triage scope** | Cluster-wide broker outage or single pod? Check latency, DNS, TLS, auth, virtual host | Immediately restarting all applications |
| **2. Read probes accurately** | Is liveness UP? Did readiness fail on app state or rabbit indicator? | Treating every DOWN health as a dead JVM |
| **3. Check broker/topology** | Nodes/quorum, disk/memory alarms, queues/bindings, permissions, consumer count | Deleting production queues for a "quick fix" |
| **4. Check producer path** | Confirm ack/nack/timeout, publisher returns, unknown outbox state | Resending with a new event ID creating duplicates |
| **5. Check consumer path** | Listener lifecycle, failed events, ack rate, unacked, retry/DLQ | Assuming `isRunning` means work is being processed |
| **6. Reconcile data** | Committed event IDs, outbox pending, backlog, duplicates | Declaring recovery just because connections turned green |
| **7. Controlled recovery** | Bounded retry/backoff, measured consumer scaling, managed DLQ replay | Mass-replaying before understanding the root cause |
| **8. Verify SLOs** | Backlog/DLQ no longer trending up, publish and business latency normal | Ignoring pending jobs once pods become Ready |

### 14.1. When **Should** You Restart a Pod?

Restarting is reasonable when **the process itself is stuck** and cannot recover via normal mechanisms: an unrecoverable deadlock, resource leak, permanently stopped listener container unable to restart due to runtime state, or a wedged process/connector after the dependency is proven healthy (with evidence).

**Never restart merely because RabbitMQ is down**: restarting multiple replicas together will not bring the broker back sooner. For missing queues or permissions errors, fix topology/secrets/roles first; restarting before fixing the cause creates a crash loop.

### 14.2. When **Should** You Mark a Pod NotReady?

When the pod **cannot honor the contract of the traffic Kubernetes routes to it**, has no acceptable degraded mode, and pulling it out of rotation genuinely improves user experience or failover. For shared broker failures, evaluate the **all-pods-unready** scenario. If the API can still write durably to an outbox, staying ready and surfacing deferred processing via operation status and metrics may be preferable.

## 15. Common Pitfalls

**Pitfall 1 — Putting RabbitMQ in liveness.** Kubelet restarts every pod when a shared dependency blips. Let liveness measure the process's own ability to make progress.

**Pitfall 2 — Assuming Boot checks RabbitMQ in readiness by default.** Spring Boot does not automatically include external health indicators in the readiness group. Adding it requires explicit configuration and understanding the consequences.

**Pitfall 3 — Assuming readiness=false stops AMQP consumers.** Kubernetes only governs Service endpoints/traffic; `@RabbitListener` is not automatically stopped.

**Pitfall 4 — Relying on `RabbitListenerEndpointRegistry.isRunning()` to declare the business path healthy.** You also need valid queue bindings, active consumers, confirms/returns, and business commits.

**Pitfall 5 — Shutting down all HTTP endpoints when the broker is unavailable.** For outbox APIs, read-only routes, or independent features, this needlessly degrades availability.

**Pitfall 6 — Treating exception-free `convertAndSend` as completed processing.** Publisher confirms and consumer commits are separate signals; timeouts can leave outcomes unknown.

**Pitfall 7 — Assuming restarting the broker finishes recovery.** Misconfigured queues/bindings, backlogs, DLQs, pending outbox rows, and duplicate deliveries may still remain.

**Pitfall 8 — Stopping pods without waiting for in-flight work or forgetting idempotency.** Force-killing can drop acks; messages will redeliver and must not cause duplicate side effects.

**Pitfall 9 — Using readiness as the sole alerting system.** A Ready pod reveals nothing about outbox age, DLQ depth, or transaction failures; maintain separate dashboards and alerts.

**Pitfall 10 — Setting probe timeouts/thresholds too low.** Slow startups or minor network blips trigger crash loops or flapping. Use `startupProbe` and measured budgets.

## 16. Pre-Production Rollout Checklist

1. Have APIs been clearly classified as **direct publish**, **outbox**, **consumer-only** worker, RPC, or hybrid?
2. Does liveness check only process health without depending on RabbitMQ/DB/external HTTP backends?
3. Does readiness reflect **actual Kubernetes-routed traffic** with an explicit policy when shared dependencies are unavailable?
4. Does the startup probe allow sufficient budget for cold starts/migrations without inflating liveness timeouts indefinitely?
5. Are Spring Boot Actuator health paths on the intended main/management port, exposing only necessary endpoints?
6. Was the RabbitMQ health indicator added to readiness **intentionally**, not blindly by starter default?
7. Are broker topology, queue arguments, publish/consume permissions, and bindings provisioned/migrated controllably?
8. Are publisher confirms/returns, active consumer counts, retry/DLQ metrics, and event IDs observed separately?
9. Does the outbox enforce SLAs on `oldest_pending_age`, quotas, and policies to reject new work when storage runs low?
10. Does the service use backoff/jitter, circuit breakers, bounded in-flight limits, and idempotency for duplicate deliveries?
11. Have SIGTERM/graceful shutdown, prefetch, container stopping, and `terminationGracePeriodSeconds` been tested?
12. Have broker-down-at-startup, broker-down-at-runtime, routing failures, lost confirms/acks, and backlog draining been tested in staging?
13. Do alerts distinguish a wide broker outage from a single-pod fault, and do runbooks fix root causes instead of mass-restarting?
14. Are **business recovery** criteria defined: events completed, database consistent, backlog/DLQ stable, and latency within SLO?

## 17. Self-Check Exercises

1. A service runs only `@RabbitListener` with no HTTP API. Why does Kubernetes `readiness=false` not stop the consumer from receiving messages? What must you do if you need to pause it?
2. Three HTTP API replicas share one RabbitMQ broker. If `rabbit` is included in readiness and the broker goes down, what happens to Service endpoints? When is this an intentional choice?
3. Why does Spring Boot include only `readinessState` in the readiness group by default instead of adding every dependency?
4. Distinguish `/livez` from `/readyz`. When the broker is down while the JVM still progresses, what should liveness return?
5. An Orders API uses a transactional outbox and the DB is healthy. Can the API keep accepting requests? Which metrics indicate background processing is falling behind?
6. Does `RabbitListenerEndpointRegistry.getListenerContainer(id).isRunning()` prove the broker has active consumers? Name at least three additional signals required.
7. A publisher receives a confirm ack, yet no consumer receives the message. Trace how to check exchanges, bindings, routing keys, and publisher returns in order.
8. A broker just recovered; producers send 400 msg/s while consumers process 300 msg/s. Will the backlog shrink? How does this affect recovery decisions?
9. Why can restarting a pod after a consumer commits to the DB but before sending the ack cause redelivery? Propose an idempotency boundary.
10. Design a fault-injection scenario proving a direct-publish API returns an accurate error while an outbox API still returns `202` when the broker is unavailable.
11. When should you use `startupProbe` instead of raising liveness `initialDelaySeconds`? Explain how to size the startup budget.
12. Write a 5-step runbook for when `/readyz` reports DOWN while `/livez` stays UP, queue ready count rises, and RabbitMQ management shows zero consumers.

## 18. Official References

- [Spring Boot Actuator — Kubernetes Probes and Checking External State](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html): `ApplicationAvailability`, liveness/readiness health groups, `add-additional-paths`, and warnings about putting external systems in probes.
- [Kubernetes — Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): kubelet restarts, removing endpoints from Services, and startup budgets.
- [Spring AMQP — Container Management](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/async-annotation-driven/container-management.html): `RabbitListenerEndpointRegistry` and listener lifecycle control.
- [Spring AMQP — Consumer Events](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/consumer-events.html): `ListenerContainerConsumerFailedEvent` and consumer recovery/fatal signals.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `missingQueuesFatal`, recovery/backoff, stopping, and prefetch.
- [Spring AMQP — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/publisher-confirms-returns.html): distinguishing publish confirmations, routing, and business outcomes.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): limits on connection loss, recovery, and message safety.

**Key takeaway:** **Liveness answers "should this process be restarted?"; readiness answers "should traffic be routed to this pod?"**. RabbitMQ being unavailable does not mean the JVM is broken. With Spring AMQP, base readiness on **the actual producer/consumer contract**, avoid cluster-wide restarts over broker faults, use an outbox or fail-fast per API, and verify recovery via **publisher/consumer telemetry, backlogs, and business outcomes**, not a single green health check.
