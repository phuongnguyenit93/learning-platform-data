# Correlating Broker Metrics with Application Logs to Identify Root Cause

## 1. Context: Dashboard Reports RabbitMQ Healthy While Orders Still Stall

`Order Service` uses Spring AMQP to publish `OrderCreated` events into RabbitMQ. `Inventory Service` reads from the `inventory.order-created.q` queue and writes to a database. One hour after a new release, the on-call team observes:

- The API still returns HTTP 202 and the producer logs `message sent`.
- RabbitMQ Management shows all three broker nodes running, with no memory alarm.
- `messages_ready` grew from a few hundred to tens of thousands.
- Some customers do not see their order status updated.

If you only inspect the `message sent` log, it is tempting to conclude the producer did its job. If you only look at low broker CPU, it is tempting to conclude RabbitMQ is fault-free. **Neither conclusion has sufficient evidence.** Determining the root cause requires joining broker data with application logs and business state from both publisher and consumer.

This lesson belongs to the **Troubleshooting** chapter of the `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ` module. The module focuses on asynchronous messaging with exchanges, queues, bindings, routing, Java or Spring AMQP, publisher confirms, consumer acknowledgements, retry/DLQ, quorum queues, load limits, security, and cluster operations.

**Learning objectives:**

1. Distinguish broker metrics, client metrics, logs, traces, and business records; know what each proves.
2. Specify the exact `cluster/node/vhost/queue/exchange` scope when querying.
3. Use `eventId`, `attemptId`, `correlationId`, `traceId`, and timestamps to stitch together an event's milestones.
4. Correlate ready/unacked, ingress/deliver/ack rates, consumer count, publisher confirms, returns, DLQ, resource alarms, and Java/Spring AMQP logs.
5. Avoid false conclusions caused by metrics being **snapshots, gauges, or cumulative counters**, as well as sampling, label cardinality, or clock skew.
6. Execute a hypothesis-driven incident runbook with verifiable evidence and explicit STOP conditions.
7. Design an observability contract for producer, broker, and consumer to resolve incidents without purging or resetting queues.

## 2. Evidence Model: Three Irreplaceable Perspectives

```mermaid
flowchart LR
    U["Order API / DB"] --> O["Transactional outbox"]
    O --> P["Publisher Java/Spring AMQP"]
    P --> X["RabbitMQ exchange"]
    X --> Q["Queue / Quorum leader"]
    Q --> C["Inventory consumer"]
    C --> D["Business DB / processed_event"]
    P -. "Logs: attempt, confirm, return" .-> L["Centralized logs / traces"]
    C -. "Logs: received, committed, ACK" .-> L
    X -. "Publish / route stats" .-> M["Metrics / Prometheus"]
    Q -. "Ready, unacked, consumers, DLQ" .-> M
    D -. "Commit and idempotency facts" .-> L
```

A message crosses multiple boundaries:

| Boundary | Primary Evidence | What Cannot Be Inferred |
| --- | --- | --- |
| DB stores event in outbox | Transaction/row commit, outbox status. | Broker received the message. |
| Java calls `basicPublish` or `RabbitTemplate.convertAndSend` | `publish.attempt` log. | Broker confirmed, message routed, or consumer processed. |
| Broker sends **publisher confirm** | ACK/NACK callback/future and attempt ID. | Target business queue received it without checking returns/topology. |
| Routing from exchange to queue | Binding/queue ingress, mandatory return/alternate exchange, and integration test. | Business consumer committed the message. |
| Queue holds or delivers message | `messages_ready`, `messages_unacknowledged`, deliver rates, consumer registration. | DB committed or will not receive redeliveries. |
| Consumer receives delivery | `consume.received` log with event ID, queue, redelivered flag. | Handler succeeded or ACK reached the broker. |
| DB performs side effect | Transaction commit/processed-event ledger. | Broker received consumer ACK. |
| Consumer requests ACK | `ack_requested` log or channel API call. | ACK definitely reached broker; the channel could drop immediately after. |

**Principle:** broker metrics reveal **trends and aggregate state**; logs/ledgers reveal **the journey of a specific event**. Investigating a missing order requires both.

### 2.1. Example: Same Snapshot, Two Opposite Root Causes

```text
RabbitMQ:
  messages_ready=0
  messages_unacknowledged=0
  consumers=1
```

Two completely different scenarios share this exact snapshot:

- **Healthy:** events were delivered, the consumer committed to the DB and ACKed, so an empty queue is normal.
- **Lost business effect:** a raw Java consumer uses `autoAck=true`, so the broker treats the message as ACKed the moment it dispatches delivery, and the process crashes before DB commit.

No queue depth metric can tell these two scenarios apart on its own. You need `consume.received`, `business.commit`, the effective ACK mode, and a durable processed-event ledger.

### 2.2. Metrics Are Not an Event Log

Metrics are scraped periodically—for instance every 15 seconds—and reflect aggregated values at a point in time or over an interval. A message residing in a queue for only 20 ms can arrive and leave **between two scrapes**, never appearing in `messages_ready` snapshots. Conversely, rising `messages_ready` can represent thousands of events without revealing which `eventId` is stuck inside.

Event-ID logs aid tracing, yet they also have limits: sampling, async logging buffers, redaction, clock skew, or log pipeline outages. **Absence of a log** is not absolute proof an event **did not happen**; corroborate with outbox/DB state and broker counters/definitions.

## 3. Standardizing Identities and Timestamps to Join Data

### 3.1. Choosing the Right IDs

| Field | Generated By | How Long Kept Stable? | Purpose |
| --- | --- | --- | --- |
| `eventId` / `messageId` | Producer/outbox. | Same logical event across all retries. | Business reconciliation, idempotency, and event lineage. |
| `attemptId` / `CorrelationData.id` | Publisher before each `basic.publish`. | Single publish attempt only. | Match send, confirm, return, timeout; distinguish retries. |
| `correlationId` | Request/workflow/caller. | Per workflow or request. | Link multiple events, RPC request-reply, and traces. |
| `traceId` / `spanId` | Tracing SDK/instrumentation. | Per distributed trace/span. | Inspect call chains and latency when traces are retained. |
| `deliveryTag` | RabbitMQ channel. | **Only within one channel**. | ACK/NACK a specific delivery; not an idempotency key. |
| `queue`/`vhost`/`exchange`/`routingKey` | Effective topology/app config. | Per publish/consume. | Pinpoint checkpoints and avoid checking the wrong environment. |
| `node`/`connectionName`/`clientProvidedName` | Broker/connection factory. | Per connection lifetime. | Correlate connection churn with broker nodes/rollouts. |

RabbitMQ does not enforce `messageId` uniqueness or deduplicate by it. Applications must generate stable `eventId` values when needed, and consumers must maintain corresponding idempotency storage.

### 3.2. Queryable Event Log Structure

Illustrative producer log:

```json
{
  "timestamp": "2026-11-28T08:15:21.115Z",
  "level": "INFO",
  "service": "order-publisher",
  "environment": "staging",
  "event": "rabbit.publish.attempt",
  "eventId": "evt-101",
  "attemptId": "pub-101-a1",
  "correlationId": "order-workflow-77",
  "traceId": "86b0c2eb613e5ebaaa110aa4ac304525",
  "vhost": "orders",
  "exchange": "orders.events.x",
  "routingKey": "orders.created",
  "queueTypeExpected": "quorum"
}
```

This is an **application-owned log schema**, not JSON emitted automatically by RabbitMQ. Never log passwords, Erlang cookies, AMQP URIs containing credentials, certificate private keys, order payloads, or PII. `queueTypeExpected` is merely application intent; always verify the **actual queue type** on the broker.

### 3.3. UTC Clocks, Monotonic Clocks, and Clock Skew

When joining broker/node/application logs:

1. Record timestamps in UTC using ISO 8601 format with explicit timezone/offset, e.g., `2026-11-28T08:15:21.115Z`.
2. Keep hosts/pods time-synchronized, monitor clock offset, and account for log ingestion delay.
3. Measure **durations** within a single process using `System.nanoTime()` (or an appropriate monotonic timer); never subtract two wall clocks across separate hosts as "exact" latency.
4. When joining logs by time, apply a **tolerance window** accounting for clock skew, queueing, and ingestion delay; prefer `eventId`/`attemptId` over timestamp-only joins.
5. Separate `eventTime` (when the event was created), `publishTime`, `enqueueTime` (if measured), `deliverTime`, and `commitTime`; do not lump all of them together as "RabbitMQ latency."

For example, the API receives an order at `08:00:00Z`, the publisher receives a confirm at `08:00:01Z`, and the consumer commits to the DB at `08:03:00Z`. A ~1-second publisher confirm **does not reflect** the three minutes of downstream waiting/processing.

### 3.4. Never Use Per-Event IDs as Prometheus Labels

`eventId`, `attemptId`, `correlationId`, and `traceId` have unbounded cardinality. Putting them into Prometheus labels causes label explosion, drives up RAM/storage usage, and breaks monitoring.

- **Metrics:** use bounded labels like `service`, `environment`, `vhost`, `queue`, `outcome` under a strict cardinality budget.
- **Logs/traces:** store per-event IDs with appropriate retention, indexing, and sampling policies.
- **Database ledger/outbox:** preserve durable reconciliation facts even if traces are sampled away.

Never log full message bodies just to "find missing messages"; doing so introduces serious security risks and high storage overhead.

## 4. Pre-Incident Readiness: Which Data Sources Must Exist?

### 4.1. RabbitMQ Broker

Depending on version and enabled plugins, you should capture:

- **Node/cluster health:** running nodes, partitions, Erlang/RabbitMQ versions, memory/disk alarms, file descriptors/sockets, CPU/GC, and disk I/O.
- **Queue depth:** `messages_ready`, `messages_unacknowledged`, total messages, consumer count; scoped by vhost/queue.
- **Flows/rates:** exchange/queue publishes, deliveries, consumer ACKs, redeliveries, and dead-letter/reject/expired/overflow counts if exported by your version.
- **Connections/channels:** connections opened/closed, churn, channels, connection users/client names, and network bytes.
- **Quorum queues/streams:** leader, online members, replica status, majority/lag per version tooling.
- **Management definitions:** exchanges, bindings, policies, queue type/arguments, vhosts, DLX/DLQ.

RabbitMQ typically exposes Prometheus metrics via the `rabbitmq_prometheus` plugin, commonly on HTTP port `15692` when enabled/configured. Management UI/API is a separate plane, usually on port `15672` (HTTP) or `15671` (HTTPS) if configured. **Never assume all plugins, listeners, and metrics are enabled in every deployment.**

### 4.2. Java / Spring AMQP Application

Publisher telemetry should capture:

- `publish.attempt`, `publish.confirm_ack`/`nack`, `publish.returned`, and `publish.unknown`/timeout.
- Outstanding confirm count and **age of the oldest pending attempt**.
- Rate of logical events from outbox versus publish attempts (including retries).
- Confirm latency p50/p95/p99, segmented by outcome and separating send-call duration from confirm duration.

Consumer telemetry should capture:

- `consume.received`, `business.processing_started`, `business.committed`/`failed`, `consume.ack_requested`/`nack_requested`.
- Processing latency p50/p95/p99, `redelivered` flag, retry attempts, and DLQ/quarantine reasons.
- Current DB health: connection pool usage, lock waits, retries, transaction errors.
- Processed-event idempotency ledger, business status, and outbox backlog.

With only RabbitMQ metrics, on-call will not know whether the **DB commit** occurred; with only app logs, on-call may miss a broker losing quorum or hitting a disk alarm.

### 4.3. Four Principles for Preserving Evidence

1. Capture snapshots **for the exact incident window**; never substitute "everything looks fine now" after a rollback.
2. Record query scope, timestamps, source versions, metric semantics, and filter variables.
3. Preserve read-only evidence before changing topology/policies; purge/delete destroys both data and evidence.
4. Annotate the **observation source** for every claim: broker metrics, broker logs, application logs, traces, outbox/DB, or synthetic test.

## 5. Reading Broker Metrics Properly: Gauge, Counter, Rate, Histogram

This step is critical before querying Prometheus or the Management API. Comparing mismatched units or scopes causes even clean dashboards to mislead you.

### 5.1. Gauges Reflect State at a Point in Time

| Gauge | How to Interpret | What Not to Infer |
| --- | --- | --- |
| `messages_ready` | Messages awaiting delivery at observation time. | Total publishes or messages lost over 5 minutes. |
| `messages_unacknowledged` | Deliveries awaiting consumer ACK on the queue. | Messages already committed to the DB. |
| `messages` | Total messages currently in the queue per exporter semantics (usually ready + unacked). | Cumulative messages since broker start. |
| `consumers` | Consumer registrations at observation time. | Consumers are healthy and committing DB transactions. |
| Open connections/channels | Currently open connections/channels. | How many logical events will succeed. |
| Disk/memory resources | Current usage/headroom values. | Automatically explains publish confirm latency without checking trends. |

Example:

```text
08:00:00 ready=100   unacked=50
08:00:15 ready=500   unacked=50
08:00:30 ready=900   unacked=50
```

The queue shows a rising `ready` backlog trend, yet **you cannot yet conclude the root cause**. Producer ingress may have spiked, consumers may be slow, consumer count may have dropped, TTL/retry settings may have changed, or another queue may have been rerouted here.

### 5.2. Cumulative Counters Must Be Converted to Rates Properly

Counters accumulate event counts until the broker/process/application restarts or resets metrics. To ask "how many ACKs per second?" compute a **rate over an interval**, rather than looking at raw cumulative numbers.

```text
publish_total rises from 1,200,000 to 1,215,000 in 5 minutes
  Δ = 15,000 publishes / 300 s ≈ 50 publishes/s
```

In Prometheus, use `rate(counter[5m])` or `increase(counter[5m])`; never mechanically apply `rate(gauge[5m])` to explain backlog levels, and never apply `increase` to a gauge (it belongs only on counters). Counters can reset on restarts, and `rate`/`increase` handle counter resets according to Prometheus semantics.

**Aggregation warning:** one counter may track messages passing through an **exchange**, while another counts queue deliveries or messages replicated into multiple queues after fanout. You cannot subtract two counters from different scopes/units to claim "lost messages."

### 5.3. Histograms/Timers Have Statistical Conditions

Application p99 latency differs from broker publish/deliver rate metrics. If an app records duration only when a **confirm ACK arrives**, hung/not-yet-timed-out publishes **do not appear in the histogram**. P99 can look great even while pending confirms and oldest pending age are climbing.

To measure publish reliability:

- `attempt_count` broken down by `ACK_NO_RETURN`/`RETURNED`/`NACK`/`UNKNOWN`.
- Confirm duration p50/p95/p99 for completed attempts.
- Pending confirms gauge and maximum age of incomplete attempts.
- Pending logical outbox events, retry count, and oldest outbox age.
- Confirm success rate measured against the **business routing contract**, never counting returned messages as delivered.

Likewise, if a consumer processing timer records only successful handlers, it masks failing/timing-out handlers. Split `processed`, `failed`, `requeued`, and `dead_lettered` metrics wherever possible.

### 5.4. Scope and Fanout: Why `published` Does Not Equal `delivered`

A `fanout` exchange can route one published message into three queues, producing one publish attempt but multiple queue copies/deliveries. A single queue can also redeliver an event multiple times before the consumer ACKs. Thus:

```text
1 publisher publish
  -> 3 queue copies
  -> queue A: 1 delivery
  -> queue B: 2 deliveries due to redelivery
  -> queue C: 1 delivery

Published attempts = 1
Queue copies       = 3
Deliveries         = 4
Business commits   = 0..3 (depends on application)
```

`deliveries > publishes` is not automatically an error; check topology, redeliveries, and idempotency. `ACKs > logical events` can stem from multiple consumers/queues per contract or distinct retry/resends.

### 5.5. Counters Are Not "Exact Real-Time State During Restarts"

When a broker restarts during an incident:

- Queue depth may return per persistent data or differ based on durability/TTL.
- In-process counters can reset.
- Series labels may change due to new node/pod names.
- Scrapes may miss minutes of samples, leaving gaps in `rate` and p99.

Document restart timestamps, scrape gaps, and deployments so broken charts are not misread as "throughput dropped to 0 due to consumers."

## 6. Collecting Data Safely from RabbitMQ

### 6.1. Read-Only CLI

On an authorized host/container with matching Erlang cookie and nodename, common commands include:

```bash
# Node status, listeners, alarms.
rabbitmq-diagnostics -q ping
rabbitmq-diagnostics -q check_running
rabbitmq-diagnostics listeners
rabbitmq-diagnostics status
rabbitmq-diagnostics -q check_local_alarms

# Cluster membership and state.
rabbitmqctl cluster_status

# Current queues, separating ready and unacked.
rabbitmqctl list_queues -p orders \
  name type messages_ready messages_unacknowledged consumers

# Routing/policies in the target vhost.
rabbitmqctl list_exchanges -p orders name type durable
rabbitmqctl list_bindings -p orders
rabbitmqctl list_policies -p orders
```

Subcommands and field names vary across RabbitMQ versions and may be unsupported in some releases; verify with `rabbitmqctl help list_queues` and `rabbitmq-diagnostics help`. If queue or connection counts are massive, full listings add broker load; scope by vhost/fields and rely on Prometheus for time series.

**Never run** `purge_queue`, `delete_queue`, `reset`, or `force_reset` merely to see "if messages are still there." They destroy data or alter cluster state.

### 6.2. Prometheus Plugin and Scrape Endpoint

On an actively managed RabbitMQ cluster under policy:

```bash
# Observe only on a broker whose plugin/port is already configured:
rabbitmq-plugins list -e

# Depending on deployment, the Prometheus plugin commonly serves on 15692.
# Access only internally via approved networks/endpoints.
curl --fail --silent --show-error \
  http://rabbitmq-metrics.internal.example:15692/metrics
```

**Never** enable plugins ad hoc, punch firewall holes, or expose metrics publicly during production troubleshooting. Exporters can return large series exposing internal topology. Management HTTP API, Prometheus plugin, Spring Actuator, and OpenTelemetry Collector are **separate data sources**—track which source produced each series.

RabbitMQ exposes different endpoint/metric families (aggregated, per-object, or detailed) depending on version and plugin settings. **Never assume** per-queue metrics are always enabled or share identical names/labels with online snippets. Check the actual `/metrics` endpoint and version documentation; if per-object metrics are disabled, use supported detailed collection without blowing up cardinality budgets.

### 6.3. Management HTTP API (If Enabled)

Example querying a queue via HTTP API in vhost `orders`:

```bash
# Illustrative HTTPS endpoint; user provided via approved secret handling.
# curl prompts for password when using --user USER without a password.
curl --fail --silent --show-error \
  --cacert /path/to/approved-ca.pem \
  --user "$RABBITMQ_USER" \
  "https://mq-admin.internal.example:15671/api/queues/orders/inventory.order-created.q"
```

Vhost `/` must be URL-encoded as `%2F` in path segments. The Management API can show queue depth, consumer details, rates, and policies, but it is **not** a per-message audit log. Responses may contain sensitive config; enforce least privilege and never commit outputs to repositories or paste them into public channels.

### 6.4. Warning Regarding RabbitMQ Management "Get messages"

Fetching messages through the UI/API can be a **consume action** with corresponding ack/requeue semantics; it is not a side-effect-free read like `SELECT` on a database snapshot.

- Do not use "Get messages" casually on production queues to hunt for an event ID.
- Never choose ACK if you only intend to inspect a payload.
- Prefer logs, tracing, outbox/processed-event ledgers, queue metrics, and authorized DLQ inspection.
- If inspecting a DLQ payload is strictly necessary, follow an approved quarantine/requeue process while safeguarding sensitive data.

### 6.5. Exact Node, Exact Queue Type

Quorum queues have a leader and voting members; one running broker node does not prove a queue lacking majority is healthy. When suspecting failover/partition, pair `cluster_status` with **version-appropriate queue-specific status**, checking help first:

```bash
rabbitmq-queues help quorum_status
# If supported by binary/version:
rabbitmq-queues quorum_status -p orders inventory.order-created.q
```

Never assume N=5 for a queue simply because the cluster has five nodes; majority is calculated over that **queue's actual voting members**. For streams, leadership/replica lag and consumer offsets follow different semantics requiring specialized dashboards/tooling.

## 7. Data-Joining Scenario: Building a Verifiable Timeline

Suppose an event is suspected missing:

```text
eventId:       evt-order-101
correlationId: flow-order-77
vhost:         orders
exchange:      orders.events.x
routingKey:    orders.created
targetQueue:   inventory.order-created.q
incident:      08:15Z - 08:30Z
```

### 7.1. Trace the Journey via Six Questions

1. **Does the source/outbox hold the event?** Look up `eventId` in the outbox/DB transaction—is its state `pending` or `published`? If the row never committed, do not start with RabbitMQ.
2. **Was there a publish attempt?** Search `rabbit.publish.attempt` by `eventId`, collecting every `attemptId` and actual exchange/key/host/vhost.
3. **How did the broker respond?** Join confirm ACK/NACK, `basic.return`, and timeouts/connection closures by `attemptId`. Mark timeouts **unknown**, never assuming "not published."
4. **Which queue received it?** Verify bindings/policies active at publish time, queue ingress rates/ready/unacked, and vhost. Without per-event broker confirmation, phrase this as "likely," not certainty.
5. **Which consumer processed it?** Search `consume.received` by `eventId`, checking attempts/`redelivered` flags, consumer counts, prefetch, and DB error logs.
6. **What happened with business commit/ACK?** Query the processed-event ledger/transaction outcome, then check `ack_requested`, DLQ, redeliveries, and pending retries.

### 7.2. Illustrative Timeline

| UTC | Source | Data | Evidence-Based Conclusion |
| --- | --- | --- | --- |
| 08:15:00.100 | Order DB | `outbox evt-101 inserted & committed` | Logical event durably exists at source. |
| 08:15:00.150 | Publisher log | `publish.attempt attemptId=a1` | Application attempted send. |
| 08:15:00.180 | Publisher log | `confirm_ack a1`, `returned=false` | Broker processed publish with no observed mandatory return. |
| 08:15:15 | RabbitMQ metrics | `ready` rising; `consumers=0` | Backlog growing because no consumer is registered (at scrape time). |
| 08:16:04.050 | Consumer log | `consume.received evt-101` | Event delivered to consumer. |
| 08:16:04.070 | Consumer/DB logs | `SQL transient failure` | No evidence of business commit. |
| 08:16:04.100 | Consumer log | `nack_requested requeue=false` | App issued terminal NACK; inspect DLX. |
| 08:16:15 | DLQ metrics | `failed queue +1`, x-death reason rejected | Consistent with message moving to DLQ; per-event DLQ log still needed to confirm specific event. |

**Do not treat the 08:15:15 gauge timestamp as the moment `evt-101` was enqueued.** The snapshot only reports aggregate queue readiness at scrape time; confirming event-specific routing requires application receipt/consumer logs, DLQ metadata, or dedicated instrumentation.

### 7.3. Recording Evidence and Confidence Levels

Each finding should state:

```text
Hypothesis: Inventory DB failure prevents business commit.
Evidence:
  - consumer log evt-101 at 08:16:04Z
  - SQL timeout for transaction linked to evt-101
  - no processed_event row after transaction rollback
  - queue DLQ/rejected rate increased in same interval
Alternative:
  - event might be routed to a different retry queue
Confidence: HIGH for DB rollback, MEDIUM for exact DLQ path
Next observation: inspect redacted DLQ metadata for evt-101
```

Separate **observations**, **hypotheses**, **falsification tests**, and **conclusions**; never declare root cause merely because two charts climb together.

## 8. Spring AMQP: Instrumenting the Publisher to Join Confirms with Broker Metrics

Examples use **Java 17+, Spring Boot 3.x, Spring AMQP 3.x, and Micrometer**. They illustrate how to link a durable `eventId` to a publish `attemptId`; for other library versions, verify exact APIs and autoconfiguration.

### 8.1. Configuring Publisher Confirms and Mandatory Returns

```yaml
# application.yml — test broker and vhost must already exist.
spring:
  application:
    name: order-publisher
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    virtual-host: ${RABBITMQ_VHOST:orders}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
management:
  endpoints:
    web:
      exposure:
        include: health,prometheus
```

Spring Actuator `/actuator/prometheus` works only when the corresponding Prometheus registry dependency (e.g., `micrometer-registry-prometheus`) and proper security/exposure are configured. **Never publicly expose Actuator metrics containing sensitive topology/hostnames.** The snippet uses environment variables instead of hardcoded credentials; the runtime account does not need admin privileges.

### 8.2. Publisher Recording Four Outcomes Without Equating ACK to Delivered

File `ObservedEventPublisher.java`:

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.AmqpException;
import org.springframework.amqp.core.MessageDeliveryMode;
import org.springframework.amqp.rabbit.connection.CorrelationData;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class ObservedEventPublisher {
    private static final Logger log =
            LoggerFactory.getLogger(ObservedEventPublisher.class);

    private final RabbitTemplate template;
    private final MeterRegistry metrics;

    public ObservedEventPublisher(RabbitTemplate template, MeterRegistry metrics) {
        this.template = template;
        this.metrics = metrics;
    }

    public enum Outcome {
        ACK_NO_RETURN, RETURNED, NACK, UNKNOWN
    }

    public record PublishResult(String eventId, String attemptId, Outcome outcome) {}

    public CompletableFuture<PublishResult> publish(
            String eventId, String correlationId,
            String jsonBody, String routingKey) {
        String attemptId = UUID.randomUUID().toString();
        long startedNanos = System.nanoTime();
        CorrelationData correlation = new CorrelationData(attemptId);
        CompletableFuture<PublishResult> result = new CompletableFuture<>();

        log.info("rabbit.publish.attempt eventId={} attemptId={} " +
                        "correlationId={} vhost={} exchange={} routingKey={}",
                eventId, attemptId, correlationId,
                "orders", "orders.events.x", routingKey);

        // Register before sending so a very fast confirm is never missed.
        correlation.getFuture().whenComplete((confirm, failure) -> {
            Outcome outcome;
            if (failure != null || confirm == null) {
                outcome = Outcome.UNKNOWN;
            } else if (!confirm.isAck()) {
                outcome = Outcome.NACK;
            } else if (correlation.getReturned() != null) {
                outcome = Outcome.RETURNED;
            } else {
                outcome = Outcome.ACK_NO_RETURN;
            }
            finishOnce(result, eventId, attemptId, outcome, startedNanos);
        });

        try {
            template.convertAndSend(
                    "orders.events.x",
                    routingKey,
                    jsonBody,
                    message -> {
                        var properties = message.getMessageProperties();
                        properties.setMessageId(eventId);
                        properties.setCorrelationId(correlationId);
                        properties.setContentType("application/json");
                        properties.setDeliveryMode(MessageDeliveryMode.PERSISTENT);
                        return message;
                    },
                    correlation);
        } catch (AmqpException error) {
            // On send failure, do not assume the broker definitely did not receive the message.
            finishOnce(result, eventId, attemptId, Outcome.UNKNOWN, startedNanos);
            log.warn("rabbit.publish.send_error eventId={} attemptId={} type={}",
                    eventId, attemptId, error.getClass().getSimpleName());
        }

        return result;
    }

    private void finishOnce(
            CompletableFuture<PublishResult> result, String eventId,
            String attemptId, Outcome outcome, long startedNanos) {
        if (!result.complete(new PublishResult(eventId, attemptId, outcome))) {
            return; // Avoid double-recording metrics when synchronous error races with callback.
        }

        String label = outcome.name().toLowerCase();
        metrics.counter("app.rabbit.publish.outcome", "outcome", label)
                .increment();
        Timer.builder("app.rabbit.publish.confirm.duration")
                .tag("outcome", label)
                .description("Elapsed time from send attempt to observed outcome")
                .publishPercentileHistogram()
                .register(metrics)
                .record(System.nanoTime() - startedNanos, TimeUnit.NANOSECONDS);

        log.info("rabbit.publish.outcome eventId={} attemptId={} " +
                        "outcome={} elapsedMs={}",
                eventId, attemptId, outcome,
                TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startedNanos));
    }
}
```

**Points to interpret carefully:**

- `eventId`/`messageId` is the **logical key** kept constant across retries; `attemptId`/`CorrelationData.id` keys a single publish attempt.
- Spring AMQP attaches the returned message to `CorrelationData` before completing the confirm future when returns/mandatory are configured properly; verify this via an integration test on your exact version.
- `ACK_NO_RETURN` means only that the broker sent ACK and the app observed no return under the routing contract. If a binding points to the **wrong valid queue**, the broker cannot identify that as a business error.
- `UNKNOWN` is an **unconfirmed state**, not "definitely failed." Retries must rely on an outbox and an idempotent consumer.
- The timer above measures elapsed time until an **observed outcome**. For synchronous errors, that is not pure broker-confirm latency; when reporting ACK p99, filter by outcome and isolate errors.
- This example omits timeout scheduling, bounded in-flight confirms, outbox persistence, reconnect policies, and pending-future retention. Production must include them; a hanging future **may never enter the histogram**.
- Never put `eventId`/`attemptId` into Micrometer tags; keep them in structured logs/ledgers.

### 8.3. Measuring Timeouts and Oldest Pending

Production systems typically need an outbox table or bounded outstanding map:

```text
publish attempt:
  eventId: evt-101
  attemptId: pub-101-a1
  startedMonotonicNanos: ...
  deadline: 10s
  state: PENDING

on confirm ACK/RETURN/NACK:
  close attempt exactly once
  record outcome and duration
  remove from bounded outstanding set

on deadline:
  close observation as UNKNOWN (do not mark broker as definitely failed)
  keep logical event pending for reconciliation/idempotent retry

metrics:
  outstanding_confirms (gauge)
  oldest_outstanding_seconds (gauge)
  publish_outcome_total{outcome=...} (counter)
  confirm_duration_seconds_bucket (histogram for completed outcomes)
```

If the broker stops sending confirms, the histogram of completed successes may still look fast; **outstanding count/age and timeout rates are what reveal stalled confirms**.

### 8.4. Required Logs When Not Using Spring

When using the RabbitMQ Java Client directly, enable publisher confirms via `Channel.confirmSelect()` and monitor `ConfirmListener` (or version-appropriate methods); for unroutable detection, use `mandatory` and `ReturnListener`. The event log schema should still contain `eventId`, `attemptId`, `exchange`, `routingKey`, and `outcome`. **Do not** call `waitForConfirms` synchronously after every publish merely to emit a log line; doing so severely degrades throughput when broker RTT is high.

## 9. Spring AMQP: Consumer and DB Logs to Distinguish Early ACK from Slow Processing

### 9.1. Listener Configuration

```yaml
spring:
  rabbitmq:
    listener:
      simple:
        acknowledge-mode: auto
        prefetch: 20
        default-requeue-rejected: false
```

In Spring AMQP, `AcknowledgeMode.AUTO` means **container-managed ACK after the listener method returns without throwing (per configuration)**—it does **not** mean RabbitMQ Java Client `basicConsume(queue, true, ...)` (autoAck/noAck). Spring `AcknowledgeMode.NONE` corresponds to noAck. Confusing these leads on-call engineers to misdiagnose "ready=0, DB did not commit."

### 9.2. Consumer Logging Stages Without Equating Them to Broker ACK Confirmation

```java
package example.observability;

import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class ObservedInventoryListener {
    private static final Logger log =
            LoggerFactory.getLogger(ObservedInventoryListener.class);

    private final InventoryProcessor processor;
    private final MeterRegistry metrics;

    public ObservedInventoryListener(
            InventoryProcessor processor, MeterRegistry metrics) {
        this.processor = processor;
        this.metrics = metrics;
    }

    @RabbitListener(queues = "inventory.order-created.q")
    public void handle(Message message) {
        var props = message.getMessageProperties();
        String eventId = props.getMessageId();
        String correlationId = props.getCorrelationId();
        long started = System.nanoTime();
        String outcome = "failed";

        log.info("rabbit.consume.received eventId={} correlationId={} " +
                        "queue={} redelivered={} deliveryTag={}",
                eventId, correlationId, "inventory.order-created.q",
                props.isRedelivered(), props.getDeliveryTag());
        try {
            if (eventId == null || eventId.isBlank()) {
                throw new IllegalArgumentException("eventId is required");
            }

            // Must perform durable commit / dedup keyed by event ID.
            processor.commitOnce(eventId, message.getBody());
            outcome = "committed";

            log.info("inventory.business.committed eventId={} correlationId={}",
                    eventId, correlationId);
            // Container AUTO sends ACK after listener returns normally.
            // This is NOT yet a broker.ack.confirmed log.
        } catch (RuntimeException error) {
            log.error("inventory.business.failed eventId={} type={}",
                    eventId, error.getClass().getSimpleName());
            throw error; // Do not swallow error and return, causing container ACK.
        } finally {
            metrics.counter("app.rabbit.consume.outcome", "outcome", outcome)
                    .increment();
            Timer.builder("app.rabbit.consume.processing.duration")
                    .tag("outcome", outcome)
                    .publishPercentileHistogram()
                    .register(metrics)
                    .record(System.nanoTime() - started, TimeUnit.NANOSECONDS);
        }
    }
}
```

`InventoryProcessor` must be supplied by the project—for instance, a transactional method that inserts `processed_event(consumer, eventId)` under a unique constraint and updates inventory in the same transaction. This is an **illustrative application snippet**, not a standalone runnable project with prebuilt schema/beans.

### 9.3. Why a `business.committed` Log Still Needs DB Verification

If `processor.commitOnce(...)` calls a `@Transactional` method on a Spring-proxied bean and returns only after transaction commit completes, a log emitted afterward in the listener typically reflects a completed transaction. However, if code spawns async work, uses another connection, or logs **before** transaction commit, the log alone is insufficient evidence.

For critical events, rely on:

- DB transaction status and the `processed_event(eventId)` row.
- Application logs placed strictly after the actual commit point finishes.
- DLQ/retry counters and the `redelivered` flag.
- Queue `messages_unacknowledged` and ack rates when examining consumer lifecycle.

Spring container `AUTO` ACK after listener return is not atomic with the DB transaction. If the DB commits and the connection drops before the broker receives ACK, the message may **redeliver**; the consumer must be idempotent.

### 9.4. Listener Mistakes That Cause Confusion Between Broker and Application

| Code / Config | Observed Consequence | Confirming Evidence |
| --- | --- | --- |
| `AcknowledgeMode.NONE` or Java `autoAck=true`. | `Ready`/`unacked` hit 0 without app commit; business work lost on crash. | Effective ACK mode, consumer logs, missing DB `processed_event`. |
| Spring `AUTO`, handler catches exception and returns. | Container treats processing as success and ACKs despite DB failure. | DB error logs before listener returns without throw; missing DB row. |
| Spring `AUTO` throws exception, `default-requeue-rejected=false`, and DLX exists. | Message moves to DLQ; `ready`/`unacked` drop. | `x-death.reason=rejected`, rising DLQ rate, error handler logs. |
| Manual ACK issued before DB commit. | Queue is empty even though transaction rolled back. | Source code call ordering, DB rollback logs. |
| Consumer prefetch too high. | `Ready` low, `unacked` high, DB slow. | Prefetch config, processing duration, `unacked` trend. |
| Another consumer on the same queue receives messages. | One service misses events while another gets deliveries. | Connection/user/client names and `consume.received` across instances. |
| Consumer commits, then connection drops before ACK. | Event may redeliver; ACK rates differ from DB commits. | Event ledger, `redelivered` flag, reconnect logs. |

**Never label a `listener.success` log as `ack.confirmed`.** AMQP consumer `basicAck` provides no publisher-confirm-style response proving the broker received the ACK frame.

### 9.5. Logging with Context Propagation

If the application uses SLF4J MDC, populate `eventId`, `correlationId`, and `queue` inside the listener scope and **clear them in `finally`** so pooled threads do not leak context from one message to the next. With reactive/async tasks, MDC does not propagate across threads automatically; use version-appropriate context propagation. `traceparent` may reside in AMQP headers, requiring propagation instrumentation and redaction policies; do not confuse a header's presence with a trace actually arriving at the collector.

## 10. PromQL: Joining Broker Gauges with Application Outcomes

The expressions below target a **demo environment scraping per-queue metrics and the custom app metrics from sections 8–9**. Series names and labels serve as **examples**, not a fixed contract across all RabbitMQ/Prometheus/Micrometer versions. Verify your live exporter endpoint and adjust `vhost`, `queue`, and `service` to match exported labels.

### 10.1. Queue Depth and Consumer Count per Queue

```promql
# Verify these metric families/labels exist in the actual environment.
rabbitmq_queue_messages_ready{
  vhost="orders", queue="inventory.order-created.q"
}

rabbitmq_queue_messages_unacked{
  vhost="orders", queue="inventory.order-created.q"
}

rabbitmq_queue_consumers{
  vhost="orders", queue="inventory.order-created.q"
}
```

Never sum `ready` across all queues and compare it to `unacked` on **one** queue. If a vhost holds retry queues, DLQs, and fanout queues, isolate each stage's scope.

### 10.2. Publisher Outcome Rates

Example Prometheus export from `metrics.counter("app.rabbit.publish.outcome", "outcome", label)`:

```promql
# Track attempts that were ACKed and not returned as a separate group.
sum(rate(app_rabbit_publish_outcome_total{
  outcome="ack_no_return"
}[5m]))

# Returned, NACK, and unknown attempts must be monitored separately.
sum by (outcome) (
  rate(app_rabbit_publish_outcome_total[5m])
)
```

If counters lack a `service` label, do not blend another service into the result. When scraping multiple replicas/targets, aggregate consistently by service/application/environment without mixing staging and prod.

### 10.3. P99 of Completed Publish Confirms

If the Timer exports histogram buckets:

```promql
histogram_quantile(
  0.99,
  sum by (le) (
    rate(app_rabbit_publish_confirm_duration_seconds_bucket{
      outcome="ack_no_return"
    }[5m])
  )
)
```

Prometheus Timer histograms normally use **seconds**; multiply by `1000` if panels require milliseconds. This gives P99 strictly for **completed attempts** with outcome `ack_no_return`—**excluding** still-pending attempts. With low sample counts, P99 is unreliable for capacity decisions. You may need `sum by (le,service)` to avoid mixing services.

### 10.4. Consumer Commits vs. Publish Outcomes

```promql
sum(
  rate(app_rabbit_consume_outcome_total{
    outcome="committed"
  }[5m])
)
```

**Warning:** never subtract these two rates to assert a loss rate when messages fan out to multiple queues, publishers retry events, consumers redeliver, or services measure distinct business stages. Approximate comparisons are valid only once you have proven a single logical stream, one queue copy, negligible redelivery, and aligned time windows.

### 10.5. Recommended Investigation Dashboard Panels

| Panel | Series / Source | Combined Interpretation |
| --- | --- | --- |
| Queue ready/unacked by vhost + queue | RabbitMQ queue gauges. | Backlog awaiting delivery vs. in-flight awaiting ACK. |
| Consumer count | Broker queue gauge. | Distinguishes missing consumers from slow processing. |
| Publisher attempt/outcome rates | App Micrometer counters. | Shows sends, confirm ACKs, returns, NACKs, unknowns. |
| Confirm p95/p99 and pending age | App Timer + gauges. | Distinguishes slow broker confirms from hung/unsettled confirms. |
| Consumer commit/failure rates | App + DB counters. | Distinguishes broker deliveries from actual side effects. |
| Consumer processing p95/p99 | App Timer. | Explains rising `unacked` when DB/API is slow. |
| DLQ/expired/redeliver | Broker metrics + app logs. | Distinguishes TTL expiry, poison/reject, and retries. |
| Node alarms, disk, memory, network | Broker/system metrics. | Links confirm latency/backpressure to resource constraints. |
| Reconnects/connection closures | Broker + client logs. | Detects failovers, DNS/LB, TLS, and network drops. |
| Oldest outbox event age | Source DB/application. | Measures business freshness even when queues look empty. |

### 10.6. `rate` Windows and Missing Scrapes

Under bursty workloads, `rate(...[1m])` is noisy and may lack samples; `rate(...[5m])` is smoother but reacts slower. During fast-developing incidents, compare multiple windows alongside scrape sample counts and `up` targets.

A panel showing "0" can mean:

- The true value is zero.
- The metric is not exported or a label filter is wrong.
- The exporter/scrape target is down, yielding no data that the dashboard renders as 0.
- An instance restarted and reset counters.
- The query range exceeds retention or suffers UTC offset mismatch.

**Separate no data from true zero** before concluding "zero publishes occurred."

## 11. Eight Common Symptom Patterns and Root Causes

### 11.1. Pattern A — `Ready` Rising, `Consumers` = 0

**Broker:**

```text
orders / inventory.order-created.q
  ready: 2,100 -> 8,900
  unacked: 0
  consumers: 0
  node alarms: none
```

**App logs:** publisher shows confirm ACKs, Inventory has no new `consume.received` logs; container logs reveal listener startup failure or AMQP authentication/queue declaration error.

**Strong hypothesis:** consumers failed to register or the service is down. This differs from slow DB processing.

**Evidence to inspect:** `@RabbitListener` queue name, vhost, user read permissions, connection errors, `RabbitAdmin` declaration mismatch, Kubernetes readiness/endpoints, active listener container count. A `Running` pod does not mean the listener is subscribed.

**Correct fix:** restore listener/connection and monitor consumer commits/s and backlog draining. Never raise TTL or purge queues as a "fix" when consumers are missing.

### 11.2. Pattern B — `Ready` Low, `Unacked` Rising, High DB Latency

**Broker:** `consumers=10`, `ready≈0` or creeping up, `unacked=500`; deliveries continue while ACK rate drops.

**App logs/traces:** `consume.received` appears; DB pool exhausted, `SQLTimeoutException` or transaction p99 climbs; `business.committed` drops.

**Strong hypothesis:** deliveries are prefetched, yet handlers/DB are bottlenecked; queue `ready` depth alone can mislead you.

**Next checks:** prefetch/concurrency, thread pools, DB connection pool/locks, transaction durations, ACK mode, message redelivery. With Spring `AUTO`, the broker waits for ACK until the handler returns cleanly. If a consumer crashes post-commit, redeliveries can occur.

**Remediation:** cap prefetch/concurrency to match downstream capacity, fix the DB bottleneck, and apply producer backpressure if needed. Avoid scaling consumers unboundedly and crushing the DB further.

### 11.3. Pattern C — High Publisher ACKs, Main Queue Receives Nothing, Returns Spike

**Broker:** queue ingress flat or routing changed post-deploy. **App:** `rabbit.publish.outcome=RETURNED` rises; logs show new routing key `orders.created.v2` while binding stays `orders.created`.

**Primary cause:** exchange/routing key/binding/vhost mismatch. Confirm ACK proves only that the broker handled the publish, not that it reached the intended queue.

**Checks:** `list_exchanges`/`list_bindings` in the exact vhost, alternate exchanges, mandatory flag, effective app config in the active deployment. Without mandatory returns enabled, ACKs appear silently without returned events, requiring topology tests and source/outbox reconciliation.

**Remediation:** align bindings or producer routing key to the approved contract without slapping `#` wildcards indiscriminately. Replay missed events using stable `eventId` and an idempotent consumer.

### 11.4. Pattern D — `Ready` Drops, Expired/DLQ Rises After Consumer Outage

**Broker:** `messages_ready` drops, TTL policy `message-ttl=3000`, DLQ or dead-letter rate increases. **App:** 15-minute Inventory outage; upon recovery, old events are gone.

**Hypothesis:** messages expired while waiting. They entered the DLQ if DLX/routing was properly wired, or were dropped silently if no dead-letter route existed.

**Checks:** queue-level/per-message TTL, policy/operator policy, `x-death.reason=expired` on DLQ entries, oldest event age, outage window, and DLX routing.

**Remediation:** align business deadlines/retention, update policies under change control, ensure DLQ capacity, and replay from source/outbox; avoid infinite TTLs because disk capacity is finite.

### 11.5. Pattern E — `Ready` and `Unacked` Both 0, Yet DB Lacks Records

**Broker:** empty queue, ACK/delivery counts advancing. **App:** `consume.received` logs the eventId, followed by `business.failed`, yet the listener returns normally or raw Java uses `autoAck`/`noAck`.

**Hypothesis:** premature ACK or exception swallowed by handler. Under Java Client `basicConsume(..., true, ...)`, the broker considers delivery ACKed upon dispatch; under Spring `AcknowledgeMode.AUTO`, the container ACKs whenever the listener returns without throwing, so swallowing errors creates the same effect.

**Checks:** effective listener ACK mode, catch/error handling code, transaction commit logs/DB ledger, competing consumers. Never jump to "RabbitMQ dropped the message."

**Remediation:** ACK strictly after durable processing, propagate exceptions properly, configure bounded retry/DLQ and idempotency. Events already ACKed without DB commit must be replayed from source if available, since the broker **no longer holds those deliveries**.

### 11.6. Pattern F — Confirm p99 Climbs, Pending Confirms Rise, Broker Disk Alarm

**Broker:** free disk near threshold, active alarm, disk write latency or inter-node replication lag rising. **App:** `rabbit.publish.attempt` steady, valid confirm throughput falls, oldest pending age climbs; callback success p99 may still look low because hung attempts are missing from the histogram.

**Hypothesis:** broker resource pressure/flow control, storage/replication bottleneck, or disk alarm.

**Checks:** `rabbitmq-diagnostics check_local_alarms`, free disk, disk I/O, queue leader placement, quorum members, network RTT, blocked connection status, and outbox backlog. Never assume timeouts mean the broker never received the message.

**Remediation:** apply backpressure, reduce offered load, or expand storage/consumer capacity per runbook; never disable alarms or purge business data to inflate TPS numbers. Preserve logical event IDs when retrying unknown outcomes.

### 11.7. Pattern G — Reconnect Storm, Redeliveries, and Duplicate DB Attempts

**Broker:** connection/channel churn spikes, a node underwent rolling restart, redeliveries surge, queue `unacked` oscillates. **App:** `connection.closed`, `consumer.restarted`, `redelivered=true`, `publish.unknown`, and duplicate unique-constraint hits.

**Hypothesis:** normal failover/reconnect combined with application recovery/retries issuing extra attempts or clients reconnecting unevenly.

**Checks:** deploy/LB drain timing, connection targets, whether `eventId` stays stable or is regenerated on retry, DB idempotency, consumer ACK timing. Even healthy quorum queues naturally exhibit duplicate deliveries under at-least-once semantics.

**Remediation:** bounded reconnect with jitter, consumer deduplication, outbox/attempt ledger, never ACK before business commit, and never replay the whole outbox unchecked.

### 11.8. Pattern H — Node Healthy, Yet Critical Queue Lacks Quorum

**Broker:** `rabbitmq-diagnostics ping` to node A succeeds and TCP listeners stay open; `cluster_status` shows offline members and queue-specific quorum status lacks majority/leader. **App:** connections remain open while publish confirms hang or consumers stall.

**Hypothesis:** queue unavailable due to voting members/leader/partition—not merely DNS or auth.

**Checks:** actual quorum queue members/majority, inter-node connectivity, replica lag, disk alarms, and queue type; never substitute cluster node count for queue membership.

**Remediation:** trigger the cluster recovery playbook preserving data volumes and original members. **Never run `force_reset`/`forget_cluster_node` ad hoc**, which risks further data loss.

## 12. Quick Triage Decision Tree for "Missing Messages"

```mermaid
flowchart TD
    A["App reports missing event"] --> B{"Outbox/DB source has eventId?"}
    B -->|No| C["Investigate event creation, transaction/HTTP path"]
    B -->|Yes| D{"Publish attempt has confirm/return outcome?"}
    D -->|Unknown| E["Check connection, pending confirms, broker alarms; reconcile/idempotent retry"]
    D -->|Returned| F["Inspect exchange, key, binding, vhost, and alternate exchange"]
    D -->|ACK no return| G{"Queue ingress / consumer metrics?"}
    G -->|"ready rising, consumers=0"| H["Listener registration/AMQP auth/queue mismatch"]
    G -->|"unacked high"| I["Processing/DB/prefetch/ACK lifecycle"]
    G -->|"DLQ/expired rising"| J["TTL/DLX/overflow/rejection"]
    G -->|"ready=0, unacked=0"| K["Check consume.received, DB commit, ACK mode, competing consumer"]
    E --> L["Conclude with event ID + broker metrics + business ledger"]
    F --> L
    H --> L
    I --> L
    J --> L
    K --> L
```

This diagram is for **triage**, not proving a single root cause. A single incident can change a routing key, break a consumer, and trigger a DLQ spike all at once. Investigate per event class and change window.

## 13. Evidence-Driven Incident Runbook: From Alert to Root Cause

### 13.1. Step 0 — Define Severity, Owners, and Scope

```text
Incident ID:     RMQ-INC-2026-LAB-014
Environment:     production/staging (specify explicitly)
Cluster / vhost: orders-rmq-a / orders
Affected flow:   OrderCreated -> Inventory Service
Exchange / key:  orders.events.x / orders.created
Target queue:    inventory.order-created.q
Start window:    2026-11-28T08:00:00Z
Service owners:  Order Publisher, Inventory Consumer, RabbitMQ SRE
User impact:     pending inventory reservations / freshness SLA
Severity / RTO:  per incident policy
```

Separate **business scope** from technical scope: one broken queue may impact 5,000 orders/hour, whereas one failed consumer instance may affect only part of traffic. Never declare "RabbitMQ cluster down" when a single queue lacks consumers.

### 13.2. Step 1 — Capture Read-Only Snapshots Before Changes

Collect UTC-timestamped evidence:

1. Running broker nodes, resource alarms, partitions, and RabbitMQ version.
2. Queue ready/unacked/consumers in the **exact vhost/queue**.
3. Rates of valid publisher confirms, returned/NACK/unknown, and pending age.
4. Consumer commits/failures, processing p99, DB errors, retries/DLQ.
5. Exchange/binding/policy topology and deployments during the incident window.
6. Sample affected `eventId` values from source/outbox for per-event tracing.

If dashboards have missing metrics, mark **telemetry gap** instead of assuming zero. Prefer read-only CLI/API checks. Never purge queues or reset the cluster to "make metrics look normal."

### 13.3. Step 2 — Build a Timeline from at Least Two Independent Sources

| Milestone | Application Evidence | Broker Evidence | Confidence Level |
| --- | --- | --- | --- |
| Event created | Outbox/DB commit. | Not yet present. | High that source holds the event. |
| Publish called | `publish.attempt` log. | May not yet appear. | High that app attempted send. |
| Broker accepted | `publish.confirm_ack`. | Publish rate/counters advance. | High on confirm if callback reliable; insufficient for business routing. |
| Message routed | Mandatory no-return + contract test; or consume receipt. | Queue ingress/topology. | Depends on per-event evidence. |
| Consumer received | `consume.received` with eventId. | Delivery counters/unacked. | High on delivery if IDs consistent. |
| Business processed | DB row + transaction commit. | Not directly observable. | High on business state. |
| Consumer ACK | `ack_requested` (if MANUAL) or container metrics. | ACK counters. | ACK request is not a per-delivery broker confirmation. |

Label every row **observed**, **inferred**, or **unknown**. Each unknown item demands further collection/reconciliation rather than assumptions.

### 13.4. Step 3 — Form Falsifiable Hypotheses

Example for rising `messages_ready`:

| Hypothesis | Prediction If True | Falsifying Evidence |
| --- | --- | --- |
| H1: Consumer offline | Consumers ≈ 0, no new `consume.received`. | Consumers still registered and commit rate normal. |
| H2: Slow DB | Unacked/processing duration/DB errors rise; commits/s drop. | DB healthy, unacked low, no registered consumers. |
| H3: Publisher surge | Per-queue ingress/s rises; consumer commits/s relatively steady. | Ingress/s flat while consumer commits/s dropped. |
| H4: Retry loop | Redelivery/retry/DLQ rates rise; event IDs repeat. | No retried events and incoming lineage is fresh. |
| H5: Queue routing changed | New binding/traffic shift alters per-queue ingress distribution. | Topology unchanged and ingress distribution unchanged. |

You cannot prove H2 solely because `DB CPU is high` while `ready rises`; DB CPU might be spiked by an unrelated workload. Link connection pools, SQL transaction durations, and exact consumer event IDs.

### 13.5. Step 4 — Test One Variable in Staging or Safe Canary

- Wrong binding: publish a synthetic `eventId` to the contracted exchange/key and verify returns + target queue.
- Consumer DB failure: simulate a DB timeout in an integration test and verify `business.failed`, NACK/DLQ, and no swallowed exceptions.
- TTL: apply a short TTL on a **dedicated lab queue** rather than modifying a production policy and waiting for messages to vanish.
- Network: probe DNS/TCP/TLS/AMQP from the **client runtime** rather than assuming pinging the broker means the app can connect.
- Quorum: test failures in a multi-replica lab cluster; never partition production to prove a hypothesis.

Every test needs a **predefined expected result** and **failure criterion**—never just "rerun and hope it turns green."

### 13.6. Step 5 — Mitigation and Stop Conditions

| Likely Root Cause | Controlled Mitigation | When to STOP / Escalate |
| --- | --- | --- |
| Consumer offline | Restore listener/credentials/queue name; canary consume. | Reconnect storm, consumer failing continuously, DLQ spiking. |
| DB bottleneck | Lower prefetch/concurrency if overloaded, upstream backpressure; scale DB safely. | DB commits near 0, oldest event age breaches SLA. |
| Routing mismatch | Fix exact exchange/key/binding; test mandatory return. | Fix leaks data to another queue or blast radius unclear. |
| Wrong TTL/DLX | Update policy with approval and inspect DLQ/retention. | Business events expire before deadline or DLQ unavailable. |
| Auto ACK/premature ACK | Fix ACK mode/transaction handling, add idempotency; replay from source. | Confirmed loss of non-replayable mandatory side effects. |
| Disk alarm/quorum issue | Reduce ingest and restore storage/members per playbook. | Majority/data integrity lost or alarm unsafe. |
| Unknown publish confirms | Hold pending in outbox, bounded retries with stable event ID. | Pending age and error budget exceed thresholds. |

**Mitigations can alter state**, requiring an owner, approval, and audit trail whenever touching production queues/producers/consumers. Never run `reset`, `force_reset`, or `purge` as an investigative reflex.

### 13.7. Step 6 — Close the Incident Only After Business Reconciliation

Closure criteria:

1. Valid publisher confirm success rate and routed messages return to baseline.
2. Consumer `committed/s` exceeds ingress and backlog stabilizes/drains.
3. Oldest pending event age, DLQ, retries, and error rates fall below SLO.
4. No untriaged customer-facing missing or duplicate business effects remain.
5. Event IDs from the incident window are reconciled against source/outbox/processed-event ledgers.
6. Report documents root cause, trigger, contributing factors, mitigation, rollback, and telemetry gaps.

**Never close an incident just because `messages_ready=0`.** That can signify either healthy processing or an `autoAck`/TTL bug draining messages silently.

## 14. Quantitative Case Study: Backlog Rises Despite Stable Publisher Confirms

Suppose `inventory.order-created.q` receives **one copy per event**, with negligible replay/TTL/overflow during the measurement window. Collect broker and application numbers over the same 10-minute steady-state window:

```text
Queue ingress (broker):            2,800 messages/s
Consumer business commit (app):    2,000 events/s
Consumer ACK (broker):             ~2,000 deliveries/s
Consumer redeliveries:             negligible
Publisher valid confirms (app):    2,800 events/s
Consumers registered:              8
Ready queue trend:                 rising steadily
DB transaction p99:                850 ms, up from 100 ms baseline
```

Under **these assumptions**, net backlog growth is approximately:

\[
\Delta Q \approx (2,800 - 2,000) \times (10 \times 60) = 480,000
\]

This is only an approximate model because real workloads involve prefetched unacked messages, retries, redeliveries, TTL, requeues, fanout, and batch processing. Never apply this formula across mismatched metric scopes.

### 14.1. Evidence-Based Conclusions

- Valid publisher confirms are steady, so there is **no evidence of a publisher fault**.
- Queue ingress exceeds commit throughput, so **downstream cannot keep pace** in that window.
- DB transaction p99 climbed concurrently, forming a **strong hypothesis of a DB bottleneck**.
- Inspect DB locks/pool, handler concurrency, unacked age, and whether another business process throttles commit rate.
- Adding more `@RabbitListener` consumers will not automatically boost throughput: if DB pools/locks are saturated, extra consumers make contention worse.

### 14.2. Capacity Recovery

If after fixing the DB, consumers commit `3,200 events/s` while publishers keep sending `2,800 events/s`, net drain rate is roughly:

```text
3,200 - 2,800 = 400 events/s
480,000 / 400 = 1,200 s ≈ 20 minutes
```

If the SLA caps event lag at five minutes, **a 10-minute outage will keep impacting freshness long after the DB recovers**. Runbooks need backpressure/capacity headroom and oldest-event-age monitoring.

### 14.3. Do Not Confuse Broker p99 with Business p99

`publish.confirm.latency` ends at broker confirm; `consumer.processing.duration` measures handler/DB work; end-to-end freshness spans event creation to business commit. These three metrics use **different start/end boundaries** and you cannot accurately sum segment p99s into an end-to-end p99.

To report end-to-end p99, measure over completed events using skew-managed timestamps or reliable event lifecycle records. Never cite low publisher p99 to claim end-to-end latency is low.

## 15. Case Study: Confirm ACKs Rise While `business.processed` Stays Flat

After an `Order Service` release, the topic exchange routing key changed from `order.created` to `orders.created.v2`. The Inventory queue remained bound to `order.created`.

| Observation | Data | Interpretation |
| --- | --- | --- |
| Publisher attempts | Normal increase. | Attempts are being dispatched. |
| Publisher confirms | ACK ~99.99%. | Broker handles publishes; insufficient routing evidence. |
| Publisher returns | Starts rising at exact deploy time. | Strong evidence messages are unroutable under `mandatory`. |
| Inventory queue `ready` | Flat. | No backlog on target queue; messages may not be entering it. |
| Inventory `consume.received` | No new event IDs. | No evidence consumers receive them. |
| Broker binding | Old: `order.created`, differs from new key. | Specific mismatch found. |
| Inventory DB | No new processed-event rows. | Business state is stalled. |

**Root cause:** producer routing key and broker binding no longer match per exchange semantics, verified by synthetic test and topology snapshot from the failure window.

**Mitigation:** align producer key or binding to the approved contract, test a synthetic event, keep mandatory returns + correlated confirms enabled, and replay missing logical events from outbox/source. If a producer only logs `send success` without returns enabled, diagnosing misrouting takes much longer.

### 15.1. Separating Correlation from Cause Here

`publisher confirm ACK` and `business processed=0` are merely two correlated observations. **Binding mismatch** is proven only once you confirm all four:

1. Actual exchange type and routing key at publish time.
2. Actual binding key in the same vhost at that time.
3. Mandatory return or reproduction test against the matching topology.
4. No consumer receipts and missing DB commits for affected events.

Bindings should only be updated via topology owner/IaC; slapping on a `#` wildcard can silently route events into unintended queues or leak data.

## 16. Case Study: `consumer.received` Logged Yet Order Missing from DB

Broker displays low queue `ready`, near-zero `unacked`, and normal delivery/ACK throughput. Inventory code after rollout:

```java
// ANTI-PATTERN: Spring @RabbitListener with AcknowledgeMode.AUTO
try {
    inventoryProcessor.commitOnce(eventId, body);
} catch (Exception error) {
    log.error("Unable to commit, eventId={}", eventId);
}
// Method returns normally => container can ACK the delivery.
```

**Evidence:**

- `consume.received` logs the event ID.
- DB log shows exception/rollback; no `processed_event` row exists.
- Listener neither throws nor rejects/NACKs; container `AUTO` treats the call as successful.
- Broker ACK counter rises and the queue drops the delivery.

**Root cause:** application swallowed the handler error, causing premature container ACK before business commit. RabbitMQ did not lose the message on its own.

**Fix:** propagate exceptions or handle terminal failures cleanly with retry budgets and DLQ; enforce durable idempotency. Events already ACKed without DB commit must be replayed from source if still retained, as the broker **no longer holds any delivery to redeliver**.

If the listener instead runs under Spring `acknowledge-mode: none` or raw Java `autoAck=true`, the broker treats deliveries as ACKed immediately upon dispatch—that is a **distinct branch of root cause**. Always check effective configuration rather than relying on the word "auto" in notes.

## 17. Practice: Building a Dedicated RabbitMQ Observability Lab

The mutating steps below are **strictly for an isolated lab**. Never intentionally inject unroutable messages, stop consumers, slow down DBs, or trigger disk alarms on a production broker.

### 17.1. Minimal Docker Compose

Example `compose.yaml`:

```yaml
services:
  rabbitmq:
    image: rabbitmq:4-management
    hostname: rabbitmq-observability-lab
    environment:
      RABBITMQ_DEFAULT_USER: ${RABBITMQ_USER:?required}
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_PASSWORD:?required}
      RABBITMQ_DEFAULT_VHOST: orders
    ports:
      - "127.0.0.1:5672:5672"
      - "127.0.0.1:15672:15672"
      - "127.0.0.1:15692:15692"
    volumes:
      - rabbitmq-lab-data:/var/lib/rabbitmq
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "check_running"]
      interval: 10s
      timeout: 5s
      retries: 12

volumes:
  rabbitmq-lab-data:
```

This is a single-node lab without quorum redundancy, TLS listeners, or production hardening. The image tag is illustrative; production should pin a tested version/digest. `RABBITMQ_DEFAULT_USER/PASS/VHOST` apply during initial bootstrap against an empty volume; changing env vars later against an existing volume does not reset credentials.

### 17.2. Enabling the Prometheus Plugin in the Lab If Needed

```bash
# Run only after the lab broker starts and if the plugin is not yet enabled.
docker compose exec rabbitmq rabbitmq-plugins list -e

# MUTATING: strictly for lab brokers; never run casually in production.
docker compose exec rabbitmq rabbitmq-plugins enable rabbitmq_prometheus

# On the Docker host when plugin listener 15692 is active.
curl --fail --silent --show-error \
  http://127.0.0.1:15692/metrics
```

If `curl` fails to connect, check enabled plugins, actual listener ports, Docker port mappings, and broker logs. Never expose metrics publicly; bind `127.0.0.1` strictly for local host access in the lab. The plugin may already be enabled by your image/chart; **never** assume enabling is always needed.

### 17.3. Test Topology

Provision isolated resources:

| Resource | Value |
| --- | --- |
| Vhost | `orders` |
| Exchange | `diag.orders.events.x` (direct) |
| Main queue | `diag.orders.created.q` |
| Binding key | `orders.created` |
| DLX | `diag.orders.dlx` |
| DLQ | `diag.orders.failed.q` |
| Sample eventId | `evt-observe-101` |
| Workflow ID | `flow-observe-77` |

Provision via Spring `@Bean` fixtures, test setup, or IaC inside the lab vhost. If using Spring `RabbitAdmin` to declare topology, the lab account needs `configure` permissions; do not grant that admin permission to production producer runtimes.

### 17.4. Test A — Consumer Paused, `Ready` Backlog Grows

1. Do not start the Inventory consumer; run only the broker and publisher.
2. Publish 100 messages with distinct `eventId`s using the matching binding.
3. Record `publish.attempt`, confirm outcomes, queue depth, and consumers before and after.
4. Inspect `rabbitmqctl list_queues -p orders` and Prometheus queue gauges (if exported).
5. Start the consumer and log `consume.received` and `business.committed`.
6. Watch `ready` fall, `unacked` briefly rise, and `commit/s` climb.

**Expected outcome:** producer confirms succeed even with zero consumers; the queue retains the backlog (assuming no TTL/overflow and queue availability). Business commits begin only once the listener runs—proving **publisher confirm does not equal consumer processed**.

### 17.5. Test B — Slow DB, Low `Ready` but Rising `Unacked`

1. Run a consumer fixture with `prefetch=20` and a simulated slow/failing lab DB.
2. Publish batches of 50–200 events while tracking IDs.
3. Monitor `messages_ready`, `messages_unacknowledged`, consumer processing timer, and DB commit counter.
4. Restore DB speed and observe messages getting ACKed or routed to DLQ/retry per policy.

**Expected outcome:** deliveries accumulate in `unacked` before committing; `ready` may stay low while business processing stalls. Analysis must combine **`unacked` and app commit logs**, not `ready` alone.

### 17.6. Test C — Wrong Routing, Confirm Still ACKs

On a direct exchange bound only to `orders.created`:

```java
// Snippet: publisher configured with mandatory returns + correlated confirms.
String json = "{\"eventType\":\"OrderCreated\",\"test\":true}";
publisher.publish("evt-observe-routed-101", "flow-observe-77",
        json, "orders.created");
publisher.publish("evt-observe-no-route-101", "flow-observe-77",
        json, "orders.created.v2");
```

**Technical note:** `ObservedEventPublisher` from section 8 takes `routingKey` as a parameter. Use the bogus `orders.created.v2` value strictly within the **lab fixture** to force an unroutable outcome; never publish intentionally misrouted test events into a production exchange.

For the mismatched key, capture both the mandatory return and the confirm; cross-check broker queue ingress and bindings. If the exchange has an alternate exchange or extra bindings, results differ—keep the lab topology locked down.

### 17.7. Test D — Spring AUTO Swallowing Exceptions

Create a lab listener that intentionally catches a DB exception and returns:

```java
// ANTI-PATTERN, run strictly on lab data.
try {
    inventoryProcessor.commitOnce(eventId, body);
} catch (RuntimeException error) {
    log.error("lab.swallowed_failure eventId={}", eventId);
}
// Spring AUTO container can ACK even though the DB did not commit.
```

Record queue ACK trends, `consume.received`, `business.failed`, and the processed-event ledger. Then fix it to **rethrow the error** with proper retry/DLQ and observe the contrast. If Spring `AcknowledgeMode.NONE` is active instead, interpretation differs because the broker skips ACKs from the start.

### 17.8. Test E — TTL and DLQ

Use a lab-only queue with a few seconds of message TTL and a DLX:

1. Ensure zero consumers are attached to the main queue.
2. Publish an event carrying a stable `messageId`/`eventId`.
3. Poll queue metrics and DLQ metrics with a deadline rather than asserting exact expiration milliseconds.
4. Read redacted DLQ header `x-death.reason=expired` with an authorized test consumer.
5. Explain why `main.ready=0` does not imply the broker never received the event.

If DLX/bindings are wrong, expired messages never land in the DLQ. Never set short message TTLs on real business queues merely to "make metrics visible."

### 17.9. Test F — Reconnect and Duplicates

In a lab cluster or dedicated integration-test broker:

1. Publisher sends an event with stable `eventId` and `attemptId=a1`.
2. Perform a controlled connection drop while confirms are pending.
3. Mark outcome `UNKNOWN` and retry the same `eventId` with `attemptId=a2`.
4. Consumer uses unique constraint `(consumer, eventId)` to prevent duplicate side effects.
5. Inspect app logs/outbox/DB and broker redelivery counters; explain why timeouts do not prove the broker missed the first attempt.

**Never** inject network partitions or kill voting members of a production cluster. Verify these outcomes in a lab using an observable protocol/test harness.

## 18. Incident Correlation & Troubleshooting Test Matrix

Test the cases below in CI/staging with consistent fixtures; never run destructive fault injection on brokers holding real data.

| ID | Test Condition | Broker Evidence | App/DB Evidence & What Must Be Proven |
| --- | --- | --- | --- |
| **T01** | Publish to exact exchange/key/vhost. | Expected queue ingress/ready or delivery. | Confirm ACK, no return, consumer receives event. |
| **T02** | Publish with mismatched binding key. | Not routed to target queue. | Returned under `mandatory`; not counted as delivered. |
| **T03** | Publisher disables `mandatory`. | Target queue receives nothing. | Confirm ACK alone fails to prove routing. |
| **T04** | Exchange has an alternate exchange. | Message enters fallback queue. | Do not conclude unroutable solely from empty main queue. |
| **T05** | Producer and consumer on different vhosts. | Same-named queue sits in another vhost. | Effective app config and logs reveal mismatch. |
| **T06** | Consumer process not running. | `consumers=0`, `ready` rising. | Publisher confirm ACKs even with `business commit=0`. |
| **T07** | Consumer subscribed to wrong queue. | Target queue shows `consumers=0`. | Listener logs/queue name differ from contract. |
| **T08** | Slow DB, high prefetch. | High `unacked`, low/fluctuating `ready`. | Processing p99 rises, commits/s drop. |
| **T09** | DB pool exhausted. | Queue backlog climbs, no broker alarm. | SQL pool/timeout logs pinpoint downstream bottleneck. |
| **T10** | Spring AUTO listener throws exception. | NACK/requeue/DLQ per config. | Handler failed; no automatic success ACK. |
| **T11** | Spring AUTO swallows exception. | ACK/delivery finishes, queue empty. | DB lacks commit; warning/error logs show swallowed exception. |
| **T12** | Spring NONE / raw Java `autoAck=true`. | `unacked` typically stays 0. | Consumer crash loses work without redelivery. |
| **T13** | Manual ACK after DB commit. | Broker ACK arrives post-commit. | Processed-event ledger exists before ACK call. |
| **T14** | Crash after commit before ACK. | Redelivery may occur. | Dedup prevents duplicate business side effects. |
| **T15** | Producer retries after unknown confirm. | Multiple queue copies/deliveries possible. | Stable event ID, distinct attempt IDs, idempotency. |
| **T16** | Short TTL with consumer down. | Expired/dead-letter trends and DLQ growth. | `x-death.reason=expired` present on DLQ entry. |
| **T17** | Misconfigured DLX binding. | DLQ stays flat unexpectedly. | App/source reconciliation detects broken recovery path. |
| **T18** | Max-length overflow. | Overflow/drop/reject behavior per policy. | Not confused with consumer ACK or TTL. |
| **T19** | Quorum loses majority. | Queue-specific member status degraded. | Pending confirms/consumers stall despite open AMQP listener. |
| **T20** | Broker disk/memory alarm. | Resource alarm, flow control, publish pressure. | Pending confirm age and outbox lag rise. |
| **T21** | Connection/LB failover. | Connection churn, consumers re-registering. | Reconnect logs, unknown confirms/redeliveries, idempotency. |
| **T22** | Node restart resets counters. | Counter series resets, possible scrape gap. | Rate queries are not misread as negative throughput. |
| **T23** | Metrics series shows no data. | Prometheus scrape target down. | Missing metrics never treated as true zero. |
| **T24** | App log pipeline delayed. | Broker metrics steady. | Log ingestion delay differs from `eventTime`; join with tolerance window. |
| **T25** | Clock skew between broker and client. | Timestamps shifted. | Join by event ID and monotonic durations, never naive wall-clock subtraction. |
| **T26** | Fanout sends 1 publish to 3 queues. | Enqueue/deliver counts exceed publishes. | Do not report loss or duplicates from mismatched scopes. |
| **T27** | Consumer redelivers same `eventId`. | Deliveries exceed successful commits. | DB idempotency/processed ledger reconciles counts. |
| **T28** | Trace sampling drops an event. | Broker and app counters still reflect it. | Missing trace does not mean the event never ran. |
| **T29** | Logs expose secrets or PII. | Unrelated to broker health. | Redaction checks catch and block unsafe logs. |
| **T30** | E2E synthetic event post-mitigation. | Queue/confirm/ACK metrics match contract. | DB commits event within retry/DLQ/freshness SLOs. |

### 18.1. PASS Criteria Must Target the Right Layer

A routing integration test must not assert merely that `rabbitTemplate.convertAndSend(...)` threw no exception—it needs confirm/return outcomes and consumer/queue verification. An ACK-mode test must not assert only `queue ready=0`; it needs a **committed business row** and crash-recovery redelivery checks.

### 18.2. Deadline-Based Condition Polling

In async tests, avoid `Thread.sleep(3000)` followed by single-snapshot assumptions. Pseudocode:

```java
String eventId = UUID.randomUUID().toString();
publishTestEvent(eventId);

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() ->
        assertThat(processedEventRepository.existsByEventId(eventId))
            .isTrue());
```

This snippet **will not compile standalone** without imports, Awaitility/AssertJ, repositories, topology, and a test harness. It simply demonstrates deadline-based condition polling. Separate assertions are still needed for publisher confirms, returned outcomes, and broker/consumer health if testing those layers.

## 19. Reconciling Outbox/Processed-Event Ledgers with Logs and Metrics

When answering **"was `eventId=evt-101` processed?"**, aggregate metrics cannot help; you must query durable state keyed to the business contract.

### 19.1. Example Producer and Consumer Ledgers

An application might maintain two tables:

```sql
-- Illustrative schema; not a default RabbitMQ or Spring schema.
CREATE TABLE outbox_event (
    event_id VARCHAR(120) PRIMARY KEY,
    created_at TIMESTAMP NOT NULL,
    publish_state VARCHAR(30) NOT NULL,
    last_attempt_id VARCHAR(120),
    last_publish_at TIMESTAMP
);

CREATE TABLE processed_event (
    consumer_name VARCHAR(120) NOT NULL,
    event_id VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

`outbox_event.publish_state` must not jump to `PUBLISHED` merely because a send call returned; base it on verified publisher outcomes matching the business routing contract, and reconcile/retry unknowns idempotently. `processed_event` must be written in the exact same transaction as the business side effect so a rolled-back transaction leaves no stale marker.

### 19.2. Query One Event Before Reading Dashboards

```sql
-- Read-only: example assuming the application owns these tables.
SELECT event_id, created_at, publish_state,
       last_attempt_id, last_publish_at
FROM outbox_event
WHERE event_id = 'evt-101';

SELECT consumer_name, event_id, processed_at
FROM processed_event
WHERE event_id = 'evt-101';
```

If the outbox contains the event while the processed ledger does not, that proves **missing business completion at the target consumer**, though not yet why. Next trace every attempt for `eventId` in logs:

```text
eventId=evt-101
  -> publish.attempt attemptId=a1
  -> publish.unknown attemptId=a1 (connection lost)
  -> publish.attempt attemptId=a2
  -> publish.confirm_ack attemptId=a2
  -> consume.received redelivered=true
  -> business.committed
```

If the outbox publisher retried the same event ID twice, the consumer can receive two deliveries. **Never** "fix" this by deleting a log attempt; enforce idempotency and verify DB outcomes.

### 19.3. Illustrative Log Queries

Query syntax varies by platform (Loki, Elasticsearch, Splunk, OpenSearch). A Loki-style query looks like:

```logql
{service="order-publisher", environment="staging"} |= "evt-101"
```

And similarly on the consumer service:

```logql
{service="inventory-consumer", environment="staging"} |= "evt-101"
```

These two queries are **examples**, assuming `service` and `environment` labels are indexed, event IDs appear in log messages, and the user is authorized. For JSON structured logs, prefer structured field filters to limit false matches. If event IDs are sampled or redacted, zero hits cannot prove the event never occurred.

### 19.4. When Even the Ledger Is Not Enough

- An external HTTP payment side effect ran without an idempotency key or reconciliation.
- A consumer writes to two separate databases, one committing and the other rolling back.
- A producer routes across two exchanges by feature flag while the outbox stores one generic status.
- Events execute in batches with only aggregate success logging.
- Outbox/processed ledger retention is shorter than the incident timeline.

In these cases, domain-specific reconciliation or saga state is required; never promise "RabbitMQ metrics alone can recover every missing message."

## 20. Data Analysis Pitfalls to Avoid

| Pitfall | Why It Misleads | How to Avoid |
| --- | --- | --- |
| Treating low broker CPU as healthy queue | Queue may lack consumers, have broken DLX, or hit consumer DB errors. | Combine queue metrics, node/queue health, and app ledgers. |
| Treating `ready=0` as no lost messages | Messages may be delivered/`unacked`, already ACKed, expired, or misrouted. | Inspect `unacked`, DLQ, confirms/returns, and consumer commits. |
| Equating confirm ACK with full processing | Confirm covers publisher→broker, not consumer→DB. | Verify business commits/`processed_event`. |
| Computing loss = publish counter − ACK counter | Fanout, retries, redeliveries, and scopes differ. | Normalize logical event counts/topology and use per-event ledgers. |
| Applying `increase` to a gauge | Gauges go up and down freely; they are not cumulative counters. | Use gauge trends and valid counter rates. |
| Relying on success p99 while pending grows | In-flight/stuck attempts never enter success histograms. | Track pending count, oldest pending age, and timeouts. |
| Joining non-UTC timestamps | Timezone mismatches or clock skew fabricate fake delays. | Standardize on UTC, sync clocks, and join by IDs. |
| Joining all logs solely by `correlationId` | One workflow spawns multiple events/attempts. | Add `eventId` and `attemptId`. |
| Using `deliveryTag` as an event ID | Scoped strictly per channel and repeatable across channels. | Use a stable producer-supplied logical ID. |
| Conflating no data with zero | Down scrape target/exporter may display as 0 on panels. | Monitor `up`/target health and alert on missing series. |
| Inferring cluster health from one node | Quorum queues depend on specific voting members/leaders. | Check cluster+queue status and business tests. |
| Reading current metrics to diagnose pre-rollback state | Topology/labels/policies may have changed since. | Preserve incident-window snapshots, audit logs, and definitions. |
| Confusing raw AMQP `autoAck` with Spring `AUTO` | Completely different ACK timing semantics. | Check effective ACK mode and handler exception paths. |
| Using Management "Get messages" to peek at prod | May consume/ACK/requeue, mutating queue state. | Read metrics/metadata only; inspect DLQs under controlled rules. |
| Putting `eventId` into Prometheus labels | Unbounded cardinality explosion. | Keep IDs in logs/traces/ledgers; keep metric labels finite. |
| Exposing exporter/Management publicly to debug | Leaks topology and admin surfaces. | Restrict to private network/VPN, TLS, RBAC/least privilege. |
| Purging a queue when `ready` spikes | Destroys data and erases evidence. | Apply backpressure, recover consumer capacity, plan replays. |
| Treating correlation as causation | A release often bundles multiple simultaneous changes. | Validate falsifiable predictions via per-event evidence/tests. |

### 20.1. Setting Alert Thresholds by SLO Rather Than Rigid Numbers

A best-effort telemetry queue and a payments queue cannot share the same alarm thresholds:

- **Payments/orders:** valid confirms, zero unexpected returns, processing success, oldest unprocessed age, DLQ, and duplicate side effects require tight monitoring.
- **Notification emails:** temporary backlogs with eventual processing may be acceptable, provided TTL limits and terminal failures are tracked.
- **Droppable telemetry:** may deliberately use `autoAck`/`noAck` per contract; dropped events do not imply a payment-grade incident.

Thresholds such as `p99 < 100 ms` or `oldest age < 5 minutes` are illustrative only; operators must tune them to workload RPO/RTO/SLA requirements. Good alerts embed **actionable triage guidance**, not just metric names.

## 21. Production Checklist: Observing Enough to Isolate Root Cause

### 21.1. Publisher and Broker Path

- [ ] Producer generates stable `eventId`/`messageId` and distinct `attemptId` per publish.
- [ ] Producer logs `publish.attempt`, confirm ACK/NACK, mandatory return, and unknown/timeout.
- [ ] Metrics separate valid ACK/no-return from returned, NACK, and unknown.
- [ ] Confirm p95/p99 latency **and** pending count/oldest pending age are tracked.
- [ ] Outbox rows transition state only on verified outcomes matching the routing contract; retries keep logical event ID.
- [ ] Exchange/type/routing key/binding/vhost routing contract is captured in IaC.
- [ ] Broker metrics cover ready/unacked/consumer counts and rates per valid queue/vhost.
- [ ] Metrics/management/CLI match the exact target cluster/environment without cross-env mixing.
- [ ] Never rely on unverified per-queue exporter metrics.
- [ ] Disk/memory alarms, cluster/queue quorum, and connection/reconnect churn are instrumented and alerted.

### 21.2. Consumer and Business Completion

- [ ] Consumer logs `consume.received`, error type, business commit, retry, and framework ACK/NACK calls.
- [ ] Spring `AcknowledgeMode.AUTO` and raw AMQP `autoAck=true` are properly distinguished.
- [ ] Listeners do not swallow exceptions causing premature container ACKs after DB rollback.
- [ ] Consumers ACK strictly after durable processing; redeliveries are handled idempotently.
- [ ] DB transaction / `processed_event` ledger supports reconciliation under strict RPO.
- [ ] Processing p50/p95/p99 and DB error/pool metrics are scraped.
- [ ] DLQ/expired/redelivery rate/oldest-age metrics and dead-letter routing are tested.
- [ ] Prefetch/concurrency settings are recorded in deployment config rather than interpreting `ready` alone.
- [ ] Competing consumers and queue ownership are audited per service/vhost.
- [ ] Synthetic business tests use isolated event IDs with zero production side effects.

### 21.3. Logging, Tracing, and Metric Hygiene

- [ ] UTC ISO 8601 timestamps everywhere; clock skew and scrape lag monitored.
- [ ] `eventId`/`attemptId`/`correlationId`/`traceId` defined with clear scopes and semantics.
- [ ] A `sent` log is never labeled `broker_confirmed` prior to confirm.
- [ ] A `listener.success` log is never claimed as `broker_ack_confirmed`.
- [ ] Prometheus labels remain bounded; per-message IDs are excluded from labels.
- [ ] Application metrics explicitly document scope, units, and counter/gauge/histogram semantics.
- [ ] Dashboards never render missing data as zero without alerting.
- [ ] Centralized log storage retains incident windows under appropriate access control.
- [ ] Trace sampling/ingestion gaps never cause teams to falsely conclude an event never ran.
- [ ] Secrets, passwords, Erlang cookies, PII, and raw payment payloads are redacted.

### 21.4. Incident/Runbook Readiness

- [ ] Begin by reading metrics/topology/audit/logs—never purge/delete/reset.
- [ ] Document environment, cluster/node, vhost/queue/exchange, and time window.
- [ ] Timeline clearly separates observed, inferred, and unknown facts.
- [ ] Hypotheses include predicted evidence and falsification checks.
- [ ] Team understands differences among publish confirms, mandatory returns, deliveries, and DB commits.
- [ ] Playbooks exist for missing consumers, slow DB, routing mismatch, TTL/DLX, autoAck, and quorum loss.
- [ ] Any mitigation mutating policies/topology/ACL/ACK mode requires an owner, approval, and rollback plan.
- [ ] Clear SLO/evidence triggers specify **when to STOP or escalate**.
- [ ] Outbox/DLQ replay reconciliation is bounded and idempotent without infinite loops.
- [ ] Incident closure requires business state reconciliation, never just a green dashboard.

## 22. Practice Exercises and Self-Assessment Questions

### Exercise A — Queue `Ready` Jumps from 0 to 48,000 in One Minute

Given:

```text
Queue ingress:                  2,600 messages/s
Consumer DB committed:          1,800 events/s
Consumers registered:           6
Publisher confirms:             Normal ACK rate
DB transaction p99:             900 ms (baseline 80 ms)
```

Calculate the theoretical 60-second backlog growth assuming one publish equals one queue copy and negligible TTL/retry/redelivery. Then name **three checks** to verify or falsify the DB bottleneck hypothesis. Why will adding publishers not fix this?

**Hint:** `(2,600 - 1,800) × 60 = 48,000`. This estimate holds strictly under those assumptions; actual backlog also depends on `unacked`, prefetch, and queue retention.

### Exercise B — Confirm ACKs Succeed Yet Inventory Sees No Events

Producer logs:

```text
eventId=evt-202
attemptId=pub-202-a1
exchange=orders.events.x
routingKey=orders.created.v2
confirm=ACK
returned=true
```

The broker uses a direct exchange bound to `orders.created.v1`. Answer:

1. Which facts are already backed by evidence?
2. Which read-only command inspects exchange/bindings in the exact vhost?
3. Why does ACK not negate the `returned` outcome?
4. What is a safe fix and how do you replay affected events?
5. How can monitoring detect this fault without putting `eventId` into a Prometheus label?

### Exercise C — Empty Queue Yet DB Rolled Back

A Java consumer uses `basicConsume(queue, true, ...)`. Broker shows `ready=0`/`unacked=0`, while app logs show `consume.received` immediately followed by `SQLTimeoutException` and zero DB commits.

Describe:

- The actual ACK mode and why the broker did not wait for the handler.
- Why the broker snapshot resembles a healthy flow.
- Which source can replay the events no longer in the queue.
- If migrated to Spring `AcknowledgeMode.AUTO` while catching and swallowing the exception, does risk remain?

### Exercise D — 45-Second Clock Skew

Broker logs a delivery at `10:00:00Z`, consumer VM logs `10:00:44Z`, and NTP metrics report ~45 seconds of clock skew. An engineer concludes "RabbitMQ queue delay was 44 seconds."

Explain why that conclusion is invalid, which IDs should join events, how to measure single-process latency monotonically, and how to observe end-to-end freshness despite clock skew.

### Exercise E — Healthy p99 While Producer Hangs

Post-failover metrics:

```text
Confirm success p99:          25 ms
Successful confirms/s:        down 80%
Outstanding confirms:         climbing steadily
Oldest outstanding age:       25 s
Unknown/timeout outcomes:     rising
```

Why can a histogram recording only **confirmed ACKs** look great? Which metrics/logs would you add, and what STOP condition applies if the event freshness SLA is 10 seconds?

### Exercise F — Fanout and Invalid Subtraction

A `fanout exchange` receives 1,000 logical events, each routing to three queues. Queue A experiences one redelivery on 100 events. Seeing total deliveries across the three queues exceed 3,000, an engineer logs "RabbitMQ is falsely duplicating messages."

Compute expected queue copies and deliveries in this scenario, then explain why per-event `eventId`s and queue-specific facts are essential when investigating duplicates.

**Hint:** there are `3,000` queue copies; if 100 events on queue A redeliver once, observed deliveries approach `3,100` once all copies are dispatched, assuming no other variations.

### Exercise G — Constructing an Incident Timeline

From three systems:

- Outbox `evt-303`: status `PENDING`.
- Publisher logs: `attempt a1` then `UNKNOWN`, `attempt a2` then `ACK_NO_RETURN`.
- Consumer logs: two `consume.received` lines for the same event ID, one with `redelivered=true`.
- DB ledger: one row `processed_event(inventory, evt-303)`.
- Broker: spike in reconnects/connection closures during the same window.

Draft a timestamped timeline (assume UTC) separating observations from inferences. Failover after publish/ACK is a plausible root cause—what extra evidence confirms it? How did the business side effect happen **exactly once** despite multiple RabbitMQ deliveries?

### Exercise H — Drafting the First 15-Minute Runbook

The team receives alerts: `inventory backlog > 100,000`, `consumer committed/s` dropping, `DLQ` starting to climb. In the first 15 minutes:

1. Who must join: RabbitMQ SRE, producer owner, or consumer/DB owner?
2. Which snapshots, log IDs, PromQL queries, and queue/policy facts must be collected **before** changing anything?
3. Which two independent hypotheses will you test?
4. What conditions trigger throttling ingest or halting an application rollout?
5. Post-mitigation, what data reconciliations and business SLIs must pass before closing?

### 22.1. Self-Check Questions

1. How do RabbitMQ metrics differ evidentially from `business.transaction.committed` logs?
2. Why is the absence of a log insufficient to prove an event did not happen?
3. Are `messages_ready` and `messages_unacknowledged` gauges or counters?
4. When should `rate` vs. `increase` be used in PromQL, and why shouldn't `increase` be applied to queue depth gauges?
5. Why can delivery counts exceed publish counts in a fanout workload?
6. What does a publisher confirm ACK prove, and what does it fail to prove?
7. Why must `basic.return` be handled alongside confirm ACKs when `mandatory` is enabled?
8. Distinguish `eventId`, `attemptId`, `correlationId`, `traceId`, and `deliveryTag`.
9. Why should retrying a logical event preserve `eventId` while changing `attemptId`?
10. If a publisher connection drops before confirm arrives, is the outcome definitely failed or unknown?
11. How can success p99 remain low even as outstanding confirm age climbs?
12. What do `ready=0` and high `unacked` suggest about prefetch/consumers?
13. When `ready` rises with `consumers=0`, what should you inspect first?
14. Is rising DB transaction duration paired with queue backlog sufficient to prove DB root cause? What else is required?
15. Why is Spring `AcknowledgeMode.AUTO` not equivalent to Java Client `autoAck=true`?
16. How does swallowing a DB exception inside a handler affect container ACK?
17. Does a consumer ACK frame trigger a publisher-confirm-style ACK response from the broker?
18. Why can committing to the DB before ACK still lead to redeliveries?
19. Can a quorum queue lose majority even while the cluster shows plenty of running nodes?
20. If per-queue exporter metrics are disabled, how must "no data" on a dashboard be interpreted?
21. Why must `eventId` never be placed in Prometheus labels?
22. If application clocks skew 30 seconds from the broker, can cross-host latency be computed by subtracting timestamps?
23. In a TTL incident, which policies/headers/DLQ facts carry the highest diagnostic value?
24. Why should Management "Get messages" not be used casually just to inspect production payloads?
25. Does an outbox row marked `PUBLISHED` prove consumer commit?
26. When trace spans are dropped by sampling, where should you look instead?
27. How can `messages_ready=0` represent either healthy processing or complete loss of business effects?
28. When a single deployment changed both a binding and an ACK mode, how do you formulate hypotheses and isolate the root cause?
29. When should mitigation favor backpressure over adding consumer concurrency?
30. Which pieces of evidence permit closing an incident at the business layer?

## 23. References and Version Scope

Metrics concepts, queue types, policies, and client libraries evolve across RabbitMQ, Spring AMQP, and Micrometer releases. When implementing in practice, verify documentation for your **exact running versions**:

- RabbitMQ **Monitoring**: https://www.rabbitmq.com/docs/monitoring
- RabbitMQ **Prometheus and Grafana**: https://www.rabbitmq.com/docs/prometheus
- RabbitMQ **Management Plugin / HTTP API**: https://www.rabbitmq.com/docs/management
- RabbitMQ **Consumer Acknowledgements and Publisher Confirms**: https://www.rabbitmq.com/docs/confirms
- RabbitMQ **Publishers, Routing and Mandatory**: https://www.rabbitmq.com/docs/publishers
- RabbitMQ **Time-to-Live and Expiration**: https://www.rabbitmq.com/docs/ttl
- RabbitMQ **Dead Letter Exchanges**: https://www.rabbitmq.com/docs/dlx
- RabbitMQ **Quorum Queues**: https://www.rabbitmq.com/docs/quorum-queues
- Spring AMQP **Reference Documentation**: https://docs.spring.io/spring-amqp/reference/
- Micrometer **Concepts / Reference**: https://docs.micrometer.io/micrometer/reference/
- Prometheus **Querying Basics / Functions**: https://prometheus.io/docs/prometheus/latest/querying/

These URLs serve as **version-verified reference documentation**; all example metric names/labels, SLO thresholds, and lab snippets must be validated against your actual exporter/framework. Never copy operational commands or policy mutations into production without approval.

**Completion criteria:** learners can construct timelines keyed by `eventId`/`attemptId` linking outbox state, publisher confirms/returns, RabbitMQ exchange/queue metrics, consumer logs, and DB commits; correctly interpret gauges, counters, rates, histograms, and no-data gaps; distinguish queue ready/unacked, producer confirmation vs. consumer processing, TTL/DLX vs. early ACK, resource alarms vs. DB bottlenecks, and quorum availability vs. TCP liveness; gather PromQL/log/SQL evidence to **formulate and falsify hypotheses**; instrument Java/Spring AMQP with bounded labels and idempotency; and declare an incident resolved only when **business state, publisher outcomes, queue availability, and freshness SLOs are all reconciled**. No single chart or log line replaces end-to-end evidence across the full message flow.
