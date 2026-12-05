# Verifying Application State After Recovery

## 1. Reconnecting Does Not Mean the System Has Recovered

In the **Connection Recovery** chapter of **Spring AMQP**, RabbitMQ can restart, lose network connectivity, or shift nodes in a cluster. Spring AMQP normally recreates connections/channels and restarts consumers, yet **the application operating properly after recovery** requires far more than an open socket.

For instance, an Order service uses `RabbitTemplate` to publish `OrderPaid` through an exchange, queue, and binding; `@RabbitListener` writes results to a database. During an outage:

1. The producer sends a request and disconnects before receiving a confirm: **it cannot be sure** the broker received the message.
2. The consumer commits data and disconnects before the broker receives the ack: the message **may be redelivered**.
3. The application reconnects to the broker while a binding is wrong: new messages **never reach the destination queue**.
4. The listener container reports running, yet consumers have not re-registered or are failing continuously.
5. Memory, DB, DLQ, or outbox state falls out of sync with pending messages.

The goal of this lesson is to verify **connections, topology, consumers, publishers, in-flight deliveries, business state, and observability**, then build reproducible fault-injection tests.

```mermaid
flowchart LR
    P["RabbitTemplate / producer"] --> E["Exchange"]
    E -->|"binding + routing key"| Q["Queue"]
    Q --> L["@RabbitListener"]
    L --> D[("Database")]
    L --> A["Ack / reject"]
    A --> Q
    P -. "confirm + return" .- E
```

## 2. A Verification Matrix Across Every Recovery Layer

| Layer | Question to Answer | Sufficient Evidence | Insufficient Evidence |
|---|---|---|---|
| Connection/channel | Can the app open connections/channels to the right virtual host? | Broker health checks, observing current connection errors | Pre-outage "connected" log line |
| Topology | Are exchanges, queues, bindings, queue arguments, and permissions right? | Declarations/passive checks or management API vs. expected config | An open AMQP socket |
| Consumer | Have listeners re-registered and are they receiving messages? | Actual broker consumer count, lifecycle events, post-incident processed messages | `container.isRunning()` alone |
| Publisher | Are new messages arriving at the right queue? | Publisher confirms **plus** publisher returns/routing verification | `RabbitTemplate.send(...)` not throwing |
| In-flight deliveries | Were unacked messages redelivered or reconciled? | `ready`, `unacked`, redeliveries, event IDs, and DB state | Seeing no exceptions after reconnect |
| Business state | Was zero work lost and zero duplicate side effect created? | Unique business IDs, idempotency, reconciliation | Counting listener invocations |
| Operations | Has processing caught up and is the DLQ under control? | Backlog age, drain rate, DLQ depth, p95/p99 latency | A probe returning HTTP 200 |

A system can recover at one layer while remaining broken at the next. For example, connections return and listeners run, yet 10,000 messages sit waiting in the queue: **connectivity** recovered, while **business service** may still miss its SLA.

```mermaid
flowchart TD
    A["Broker / network recovers"] --> B{"Connections and channels open?"}
    B -->|No| X["Investigate DNS, TLS, auth, network"]
    B -->|Yes| C{"Topology and active consumers valid?"}
    C -->|No| Y["Fix declarations, permissions, subscriptions"]
    C -->|Yes| D{"Publish -> consume -> commit succeeds?"}
    D -->|No| Z["Check confirms, returns, handler, ack"]
    D -->|Yes| E{"In-flight, backlog, DLQ, DB reconciled?"}
    E -->|No| W["Continue draining/replaying/reconciling"]
    E -->|Yes| F["End-to-end recovery verified"]
```

## 3. Which Components Does Spring AMQP Recover?

`CachingConnectionFactory` manages connections/channels; listener containers manage consumers. When a connection drops, containers run configured connection and consumer recovery mechanisms. `RabbitAdmin` can assist by re-declaring Spring-managed topology when the app holds declare permissions and auto-declaration is configured appropriately.

**Do not enable RabbitMQ Java client automatic connection recovery alongside Spring AMQP-managed recovery by default** without verifying your exact version's documentation. With `CachingConnectionFactory` and listener containers, Spring AMQP already coordinates the lifecycle.

### 3.1. Crucial Limitations

- **Connection returning** does not guarantee an in-flight publish during the outage succeeded. On publisher confirm timeout, status is **UNKNOWN**, not necessarily failed.
- **Pre-incident channels are invalid**: never hold manual channel references across reconnects.
- **Consumer registration** can lag behind connection reopening; a running container does not guarantee active consumers on the broker yet.
- **Topology may fail to recover** without permissions, without `RabbitAdmin`, if a queue was deleted, or if queue arguments mismatch declarations.
- **Unacked messages** can be redelivered by the broker after the old connection closes/is detected dead; that is expected behavior in an at-least-once design.

### 3.2. Two Failure Windows Most Worth Testing

```mermaid
sequenceDiagram
    autonumber
    participant P as Producer
    participant R as RabbitMQ
    participant L as @RabbitListener
    participant D as Database
    P->>R: Publish event E1
    Note over P,R: Confirm can be lost on network drop
    R->>L: Deliver E1
    L->>D: Commit E1
    Note over R,L: Network drops before ack
    R--xL: Connection closes
    L->>R: Reconnect + register consumer
    R->>L: Redeliver E1
    L->>D: Event E1 already committed, skip re-applying
    L-->>R: Ack E1
    P->>R: Retry E1 with same eventId if unreconciled
    R->>L: May receive E1 as a fresh message
    L->>D: Deduplicate via eventId
```

A message redelivered because a **consumer hadn't acked** and a message republished because a **publisher lost its confirm** can carry the exact same business event. The `redelivered` flag cannot catch all duplicates; only a **stable `eventId`/`operationId`** paired with durable persistence provides reliable deduplication.

## 4. Spring Boot Example: Building a Verifiable Pipeline

This demo uses Spring AMQP, PostgreSQL, and Actuator. The sample payload format is `eventId|accountId|delta`. The worker updates the balance **only once per `eventId`**, even when the broker redelivers after reconnect. This illustrates post-incident verification rather than a complete financial ledger.

### 4.1. Dependencies and Configuration

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-jdbc</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

Add the PostgreSQL driver and appropriate DataSource config. Example `application.yml`:

```yaml
spring:
  rabbitmq:
    host: localhost
    port: 5672
    username: guest
    password: guest
    connection-timeout: 5s
    requested-heartbeat: 15s
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
  datasource:
    url: jdbc:postgresql://localhost:5432/demo
    username: ${DB_USER:demo}
    password: ${DB_PASSWORD:demo}
management:
  endpoint:
    health:
      probes:
        enabled: true
```

The `guest` account is strictly for local labs under RabbitMQ's default policy. Production requires dedicated accounts/virtual hosts, TLS, least-privilege permissions, and secret management. Timeouts/heartbeats are illustrative and must be tuned per environment.

`publisher-confirm-type=correlated` correlates publish confirms; `publisher-returns` paired with `mandatory` detects unroutable messages. **Confirm ack** means the broker accepted the publish—it **does not confirm consumer processing**. For unroutable messages, confirms can still ack while returns reveal the message never reached a queue.

### 4.2. Exchange, Queue, Binding, and Dead-Letter Path

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class RecoveryTopology {
    public static final String EXCHANGE = "recovery.demo.exchange";
    public static final String QUEUE = "recovery.demo.events";
    public static final String ROUTING_KEY = "recovery.event";
    public static final String DLX = "recovery.demo.dlx";
    public static final String DLQ = "recovery.demo.failed";
    public static final String DLQ_KEY = "recovery.failed";

    @Bean DirectExchange recoveryExchange() {
        return new DirectExchange(EXCHANGE, true, false);
    }
    @Bean DirectExchange recoveryDlx() {
        return new DirectExchange(DLX, true, false);
    }
    @Bean Queue recoveryQueue() {
        return QueueBuilder.durable(QUEUE)
                .deadLetterExchange(DLX)
                .deadLetterRoutingKey(DLQ_KEY)
                .build();
    }
    @Bean Queue recoveryDlq() {
        return QueueBuilder.durable(DLQ).build();
    }
    @Bean Binding recoveryBinding(
            @Qualifier("recoveryQueue") Queue recoveryQueue,
            @Qualifier("recoveryExchange") DirectExchange recoveryExchange) {
        return BindingBuilder.bind(recoveryQueue)
                .to(recoveryExchange).with(ROUTING_KEY);
    }
    @Bean Binding recoveryDeadBinding(
            @Qualifier("recoveryDlq") Queue recoveryDlq,
            @Qualifier("recoveryDlx") DirectExchange recoveryDlx) {
        return BindingBuilder.bind(recoveryDlq)
                .to(recoveryDlx).with(DLQ_KEY);
    }
}
```

With `RabbitAdmin` active and proper permissions, Spring declares topology for these beans when connecting. However, if a queue already exists with a **different queue type, DLX, or arguments**, redeclaration fails (`PRECONDITION_FAILED`). Never treat auto-declare as a safe topology migration tool.

A `durable` queue preserves its definition across broker restarts; message durability also depends on delivery mode, publisher confirms, queue type, and broker configuration. Monitor the DLQ independently; an empty primary queue does not prove all work succeeded.

### 4.3. Publisher: Checking Confirms and Returns

```java
import java.nio.charset.StandardCharsets;
import java.util.concurrent.TimeUnit;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.core.MessageBuilder;
import org.springframework.amqp.core.MessageProperties;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class RecoveryEventPublisher {
    private final RabbitTemplate template;

    public RecoveryEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publish(String eventId, String accountId, long delta)
            throws Exception {
        if (eventId == null || eventId.isBlank()
                || accountId == null || accountId.isBlank()
                || eventId.contains("|") || accountId.contains("|")) {
            throw new IllegalArgumentException("Invalid event metadata");
        }

        String payload = eventId + "|" + accountId + "|" + delta;
        Message message = MessageBuilder
                .withBody(payload.getBytes(StandardCharsets.UTF_8))
                .setContentType(MessageProperties.CONTENT_TYPE_TEXT_PLAIN)
                .setMessageId(eventId)
                .build();
        CorrelationData correlation = new CorrelationData(eventId);

        template.send(RecoveryTopology.EXCHANGE,
                RecoveryTopology.ROUTING_KEY, message, correlation);

        CorrelationData.Confirm confirm =
                correlation.getFuture().get(5, TimeUnit.SECONDS);
        if (!confirm.isAck()) {
            throw new IllegalStateException(
                    "Publish was not confirmed: " + confirm.getReason());
        }
        if (correlation.getReturned() != null) {
            throw new IllegalStateException(
                    "Unroutable message: " + eventId);
        }
    }
}
```

This code waits up to 5 seconds for illustration; production code can watch confirm futures/callbacks asynchronously and cap pending publishes. If `get(...)` times out or the connection drops, **never conclude the message definitely missed the broker**. Store events in an outbox or durable storage, reconcile, and retry with the **same `eventId`** so consumers never apply duplicate side effects.

`CorrelationData.getReturned()` works when publisher returns and `mandatory` are enabled as configured. Neither confirms nor returns replace evidence that the **database committed**.

### 4.4. Consumer: Idempotent Business Commit Before Ack

Sample schema in PostgreSQL:

```sql
CREATE TABLE ledger_accounts (
    account_id VARCHAR(100) PRIMARY KEY,
    balance    BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE processed_events (
    event_id     VARCHAR(100) PRIMARY KEY,
    account_id   VARCHAR(100) NOT NULL,
    delta        BIGINT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO ledger_accounts(account_id, balance)
VALUES ('acct-1', 1000)
ON CONFLICT (account_id) DO NOTHING;
```

```java
import java.util.List;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record LedgerEvent(String eventId, String accountId, long delta) {
    static LedgerEvent parse(String raw) {
        String[] fields = raw.split("\\|", -1);
        if (fields.length != 3 ||
                fields[0].isBlank() || fields[1].isBlank()) {
            throw new IllegalArgumentException("Invalid event payload");
        }
        return new LedgerEvent(
                fields[0], fields[1], Long.parseLong(fields[2]));
    }
}

@Service
public class LedgerEventService {
    private final JdbcTemplate jdbc;
    public LedgerEventService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(LedgerEvent event) {
        int inserted = jdbc.update(
                "INSERT INTO processed_events(event_id, account_id, delta) " +
                "VALUES (?, ?, ?) ON CONFLICT(event_id) DO NOTHING",
                event.eventId(), event.accountId(), event.delta());

        if (inserted == 0) {
            List<LedgerEvent> prior = jdbc.query(
                    "SELECT event_id, account_id, delta FROM processed_events " +
                    "WHERE event_id = ?",
                    (rs, row) -> new LedgerEvent(
                            rs.getString(1), rs.getString(2), rs.getLong(3)),
                    event.eventId());
            if (prior.isEmpty() || !prior.get(0).equals(event)) {
                throw new IllegalStateException("EVENT_ID_CONFLICT");
            }
            return; // Duplicate message: do not adjust balance again.
        }

        int updated = jdbc.update(
                "UPDATE ledger_accounts SET balance = balance + ? " +
                "WHERE account_id = ?",
                event.delta(), event.accountId());
        if (updated != 1) {
            throw new IllegalStateException("UNKNOWN_ACCOUNT");
        }
    }
}
```

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class RecoveryEventListener {
    private final LedgerEventService service;
    public RecoveryEventListener(LedgerEventService service) {
        this.service = service;
    }

    @RabbitListener(id = "recoveryEventConsumer",
            queues = RecoveryTopology.QUEUE)
    public void handle(String raw) {
        service.applyOnce(LedgerEvent.parse(raw));
        // DB transaction has committed when the service call returns.
        // Listener then exits so the container acks under AUTO mode.
    }
}
```

Both inserting into `processed_events` and updating the balance must share **one database transaction**. After commit but before ack, the broker may redeliver; the unique `event_id` guarantees the balance is never updated twice. If the same ID arrives with a different payload, the code raises a conflict error rather than silently ignoring it.

This is a recovery example without a listener retry policy declared. Production code must separate format errors, business errors, and transient connection errors; apply bounded retries with backoff, send unprocessable messages to a DLQ, and avoid infinite requeues. For side effects outside the database (email, HTTP, payments), use target-side idempotency, outbox/inbox tables, or reconciliation.

## 5. Post-Recovery Verification Checks

A system should combine **control plane** (connections and topology), **data plane** (publish/consume), and **business plane** (durable state) checks.

### 5.1. Verifying Connections, Topology, and Listeners

- Verify broker nodes/cluster, DNS, TLS, virtual host, read/write permissions, and exchange/queue declare rights.
- Verify actual exchanges, queues, bindings, DLX/DLQs, arguments, and queue types match expected topology.
- Check consumer counts **on the broker** for all critical queues, not just a test queue.
- Inspect listener lifecycle events, startup errors, channel closures, `PRECONDITION_FAILED`, and consumer restarts.
- Verify listeners re-registered, consumer counts match targets, and new messages are flowing.

Spring AMQP provides `RabbitListenerEndpointRegistry` to look up a container by ID. Example checking an **initial signal**:

```java
import org.springframework.amqp.rabbit.listener.MessageListenerContainer;
import org.springframework.amqp.rabbit.listener.RabbitListenerEndpointRegistry;
import org.springframework.stereotype.Component;

@Component
public class ListenerLifecycleProbe {
    private final RabbitListenerEndpointRegistry registry;
    public ListenerLifecycleProbe(RabbitListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public boolean containerRunning() {
        MessageListenerContainer container =
                registry.getListenerContainer("recoveryEventConsumer");
        return container != null && container.isRunning();
    }
}
```

`isRunning()` only reports Spring container lifecycle state—it is **not proof** that active broker consumers exist or handlers can process messages. Cross-check against broker consumer counts, runtime errors, and an end-to-end canary.

### 5.2. Verifying Live Publish and Consume

1. Generate a unique `eventId`; record send timestamp, exchange, routing key, and target queue.
2. Publish and verify **both confirm and returned messages**. On confirm timeout, mark `UNKNOWN`.
3. Wait for the `eventId` completion record in the database and consumer metrics; measure publish-to-commit latency.
4. If needed, resend **the same `eventId`**: the listener may run again, yet must apply zero duplicate side effects.
5. Confirm no error copies landed in the DLQ and messages are not stuck in `unacked`.

In production, **never inject synthetic canaries into queues executing real customer actions** if they cause real side effects. Use an isolated staging environment or a tagged canary flow with safe verification. Nor does a separate canary queue **prove** the production business queue's binding is right; verify critical production routes directly.

### 5.3. Reconciling In-Flight Messages

After reconnecting, messages can sit in several states:

| Pre-Outage State | What Can Happen After Reconnect | Verification Required |
|---|---|---|
| Producer missed confirm | Publish may or may not have reached broker | Outbox/event ID, confirms/returns, processing history |
| Enqueued, not yet consumed | Remains in durable queue if broker recovered cleanly | `ready`, message age, processing rate |
| Worker received, not yet acked | Broker may redeliver | `redelivery`, idempotency, DB state |
| Worker committed DB, ack lost | Side effect persisted, message may repeat | Unique event ID, transactions, no re-application |
| Rejected/DLQ'd | Removed from primary queue | DLQ depth, failure reason, controlled replay |
| Producer died before actually publishing | Broker never received message | Durable outbox and relay retries |

**An empty primary queue does not prove zero work was lost**: check `unacked`, DLQ, database, and outbox. For systems enforcing per-aggregate ordering, reconcile `sequence`/version numbers too—not just committed event counts.

## 6. Readiness, Liveness, and Defining "Fully Recovered"

| Check Type | Question Answered | Notes |
|---|---|---|
| **Liveness** | Is the process alive without a severe deadlock? | Brief broker outages should rarely trigger process restarts |
| **Readiness** | Can the service honor its contract for new traffic? | Depends on whether the service must publish immediately or uses a durable outbox |
| **RabbitMQ health** | Is the broker reachable at a basic level? | Does not prove bindings, listeners, or DB state |
| **Consumer health** | Does the broker show active consumers and resumed throughput? | Observe broker/metrics beyond `isRunning()` |
| **End-to-end canary** | Do messages traverse the critical path and commit cleanly? | Design probes with zero production side effects |
| **Backlog recovery** | Are queues and DLQs draining within SLOs? | Measure latency, queue age, drain rate, and errors |

Spring Boot Actuator provides a RabbitMQ health indicator via auto-configuration. For readiness that includes listeners, topology, and business side effects, build **custom health indicators / readiness logic** and configure health groups intentionally instead of relying solely on default Rabbit health.

An HTTP API that **must publish synchronously** to fulfill requests may need to reject traffic while RabbitMQ is unavailable. An API that writes data and a durable **transactional outbox** can keep accepting requests if the contract allows asynchronous publish delay. For consumer-only services, restarting pods on broker hiccups creates unnecessary connection churn.

**Suggested measurable recovery criteria** for a critical path:

1. Connections stay stable across an SLO-defined observation window.
2. Topology matches contract; broker shows expected active consumers on target queues.
3. Consecutive end-to-end canaries finish with durable persistence verified.
4. No abnormal spikes in publisher returns, DLQ depth, or redeliveries.
5. Backlogs drain at target velocity, with unknown-outcome messages under reconciliation.

Never copy fixed canary counts or stabilization windows blindly across all systems; tailor them to your SLOs, load, and business impact.

## 7. Fault-Injection Lab: Proving Recovery Instead of Just Pinging the Broker

Run **only in isolated local/staging environments** with RabbitMQ, PostgreSQL, and the demo app. Use Docker Compose if your environment defines a `rabbitmq` service. The commands below guide your own execution rather than representing pre-recorded measurements.

### 7.1. Pre-Fault Baseline

1. Start the broker, DB, and application. Verify exchanges, queues, bindings, DLX/DLQ, and consumer counts.
2. Publish `evt-001|acct-1|100` via `RecoveryEventPublisher` and wait for confirm/commit.
3. Verify balance updates from 1000 to **1100** and `processed_events` contains exactly one row for `evt-001`.
4. Republish **the exact same ID and payload**; balance must remain **1100**. Republishing the same ID with a different delta must raise a conflict.
5. Record baseline metrics: connections/channels, consumer counts, `ready`/`unacked`, DLQ depth, p95 latency, and duplicate count.

### 7.2. Test A — Restart RabbitMQ

```bash
# Use ONLY in a Docker Compose test environment.
docker compose stop rabbitmq
docker compose start rabbitmq
```

During the stop, log publish errors and listener disconnects. Once the broker comes back up:

- Verify connections/channels and consumers re-registered on **the right queue**.
- Publish a new event and cross-check confirm/return against DB results.
- Inspect exchanges, bindings, DLQ, and other queues/consumers in the service.
- Verify any backlog events finished processing or entered reconciliation.

### 7.3. Test B — Consumer Committed Before Ack

1. Use fault injection to halt the consumer **after DB commit and before broker ack**.
2. Wait for the broker to detect the closed connection, then restart the listener.
3. Observe the broker redelivering the same message.
4. Verify only **one `eventId`** and one `delta` addition exist in the DB.
5. Confirm `unacked` returns to normal and the DLQ does not grow from missing idempotency.

The `redelivered` flag is a helpful hint when the broker redelivers unacked messages, yet **it cannot detect producer publish retries**. Deduplication must rely on `eventId`, never on flags or delivery tags.

### 7.4. Test C — Lost Publisher Confirm

1. Use a network proxy or fault injection to sever traffic **after publish but before the app receives the confirm**.
2. Record publish status as `UNKNOWN`; do not generate a new event ID.
3. Cross-check the outbox and `processed_events` before deciding to retry.
4. Resend with the same `eventId` if required by contract; confirm the handler applies zero duplicate side effects.

A routine broker stop does not reliably hit the narrow lost-confirm window. Never treat a timeout as proof the broker did not receive the message.

### 7.5. Test D — Healthy Connection, Wrong Routing

Change the routing key to an unbound value in your test environment while keeping `mandatory=true`:

- The broker may still **confirm ack** because it accepted the publish.
- The message gets **returned** as unroutable.
- The listener receives nothing, even though connection health reports up.

This demonstrates why recovery checks must verify **returns + confirms + topology**, not just pings or exception-free sends.

### 7.6. Test E — Draining Backlog After Reconnect

Pause consumers while producers keep sending events to a durable queue; then re-enable consumers and measure:

```text
Initial backlog:               10,000 messages
New ingress rate:                 500 messages/s
Post-recovery processing rate:    800 messages/s
Net drain rate:                   300 messages/s
Ideal drain time:              10,000 / 300 ≈ 33.3 seconds
```

This is a **hypothetical calculation** assuming steady rates, not observed lab output. If processing throughput does not exceed ingress rate, the backlog **cannot drain on its own**. Measure queue age, `ready`, `unacked`, redeliveries, and CPU/DB bottlenecks—not just container running state.

### 7.7. Test F — Poison Messages and DLQ

Send a malformed-schema message or non-existent account ID in a setup **with configured retries and DLQ**:

1. Separate permanent format errors from transient database errors.
2. Cap retries/backoff to avoid hot requeue loops.
3. Confirm the DLQ retains the message/metadata for investigation rather than being ignored when the main queue empties.
4. After fixing the issue, replay with the original event ID and verify idempotency.

For workflows enforcing strict `sequence` ordering, replaying older events must check versions/gaps before applying.

## 8. Post-Reconnect Diagnostic Table

| Symptom | Possible Cause | How to Verify |
|---|---|---|
| Health up, yet listener receives nothing | Consumer not re-subscribed or missing binding | Consumer count, queue bindings, listener lifecycle, canary |
| `isRunning()==true`, yet broker shows 0 consumers | Container retrying after queue/auth/channel error | Check broker, `PRECONDITION_FAILED` logs, and consumer restarts |
| Publish throws no error, yet queue stays empty | Unroutable, missing confirm, wrong exchange/key | Publisher returns, confirms, routing key, and bindings |
| Event applied twice after restart | DB committed before ack, or producer retry changed ID | Unique event ID, transactions, and outbox |
| Consumer invoked again for same event after reconnect | Redelivery of unacked message | Verify side effects deduplicated; ack once verified |
| DLQ grows as broker recovers | Bad payload/schema or unready dependency | Classify errors, block blind replays, fix root cause |
| `ready` grows despite active connection | Consumers down or slower than ingress | Consumer count, lag, DB/CPU, throughput |
| Queue redeclare fails with `PRECONDITION_FAILED` | Existing queue type/arguments differ from code | Inspect topology and plan migration; never delete queues carelessly |
| Probe passes, yet business flow still fails | Probe bypasses business path or skips DB verification | Verify full publish-consume-commit path and reconciliation |

## 9. Essential Observability and Alerting

| Category | Metrics and Logs | Alert Trigger |
|---|---|---|
| Connection | Connection/channel closes, recovery attempts, reconnect duration | Continuous reconnect loops or exceeding recovery SLA |
| Topology | Declaration errors, missing bindings, permissions, publish returns | Rising unroutable messages or missing queues |
| Publisher | Confirm ack/nack/timeouts, confirm latency, pending publishes | Rising nacks/timeouts or sluggish confirmations |
| Consumer | Consumer count, restarts/errors, handler latency | Zero consumers on critical queues or continuous consumer failures |
| Delivery | `ready`, `unacked`, deliver/ack rates, redeliveries | Backlog failing to drain after outage |
| Business | Unique committed events, duplicates, conflicts, business lag | Falling completion rate or duplicate side effects |
| Retry/DLQ | Retry attempts, DLQ depth/age, failed replays | Growing DLQ or messages aging in DLQ too long |

Attach `eventId`, `correlationId` (for RPC), queue, routing key, and trace context to logs/traces while redacting sensitive data. Separate **attempts** from **unique operations**: 100 callbacks may represent retries of just 10 unique event IDs.

## 10. Common Mistakes

**Mistake 1 — Conflating liveness and readiness.** A brief broker outage does not mean the Java process needs a restart. Readiness tracks contractual traffic readiness; liveness tracks process health.

**Mistake 2 — Treating publisher confirms as business completion.** Confirms never replace consumer acks or committed database state.

**Mistake 3 — Treating timeouts as definite failures.** Publish or RPC timeouts can leave outcomes **unknown**. Retry with the original business ID and reconcile.

**Mistake 4 — Ignoring redelivery.** Lost acks after DB commit trigger redeliveries. Durable idempotency is mandatory.

**Mistake 5 — Checking only for an empty primary queue.** Messages may sit in `unacked`, DLQ, or outbox—or have been lost before publishing if persistence wasn't configured.

**Mistake 6 — Believing auto-declaration fixes all topology.** Wrong arguments, DLXs, or permissions block recovery; enforce proper topology management.

**Mistake 7 — Testing reconnect with ping alone.** Pings never verify publisher confirms, consumers, redelivery handling, or business side effects.

## 11. Self-Check Questions and Exercises

1. Why is `RabbitListenerEndpointRegistry.getListenerContainer(id).isRunning()` insufficient to prove a queue is being consumed? Name two additional checks.
2. A worker commits to the DB and crashes before ack. Why can the broker redeliver the message, and how does `processed_events` stop duplicate side effects?
3. The producer gets a confirm ack, yet the consumer sees no message. Inspect `mandatory`, returns, routing keys, and bindings.
4. When a publisher times out before confirm, can you be sure the broker never received the message? Which fields must retries keep constant?
5. Why isn't `ready=0` enough to prove all work finished? How do you check DB, outbox, `unacked`, and DLQ?
6. Compare readiness semantics for an HTTP API requiring immediate publishes versus one backed by a transactional outbox.
7. Design a fault-injection test for the **DB commit before broker ack** window and define the evidence proving successful recovery.
8. Post-recovery, consumers handle 500 messages/s while producers publish 700 messages/s. Can the backlog shrink? Propose how to investigate.

## 12. References

- [Spring AMQP Reference — Connections and Resource Management](https://docs.spring.io/spring-amqp/reference/amqp/connections.html): `CachingConnectionFactory` and connection lifecycle.
- [Spring AMQP Reference — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): consumer recovery, acknowledgments, and container lifecycle.
- [Spring AMQP Reference — Resilience](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): recovering from RabbitMQ errors, retries, and exception handling.
- [Spring AMQP Reference — Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/publisher-confirms-returns.html): publish confirmation and returned unroutable messages.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): boundaries of acks and confirms.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): message recovery and failure windows.

**Key takeaway:** Reconnecting to RabbitMQ is only **step one**. In Spring AMQP, verify topology, consumers, publisher confirms/returns, in-flight messages, retries/DLQs, and database outcomes. Reliable asynchronous processing demands **idempotency, durable state persistence, post-timeout reconciliation, and end-to-end observability**—even when every component reports "connected."
