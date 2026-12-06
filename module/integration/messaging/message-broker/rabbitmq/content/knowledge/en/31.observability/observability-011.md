# Tracing, Firehose, and the Cost of Inspecting Message Content

When an `OrderCreated` event is published to RabbitMQ yet the Email service never receives it, many causes are possible: the publisher targeted the wrong exchange, the routing key matched no binding, the message expired via TTL, the consumer received and NACKed it, or the listener processed it and failed writing to the database. Looking at queue `messages_ready` alone cannot separate those cases. Developers naturally want to **"turn on tracing to see every message,"** yet flipping on full-message tracing in a live environment can duplicate **payloads containing sensitive data** and impose massive load.

In the **Observability** chapter of the RabbitMQ module, this lesson distinguishes two things often both called *tracing*: **application-layer distributed tracing** (Micrometer/OpenTelemetry with trace IDs, spans, and context propagation) and **RabbitMQ Firehose tracing** (broker-generated diagnostic messages carrying metadata and potentially the full **message body**). We will design safe observability across the exchange → binding → queue → consumer flow, show how to enable/disable Firehose by node/vhost, examine trace contents and CPU/disk/network/privacy costs, and practice with the Java Client and Spring AMQP.

Key point up front: **never leave Firehose enabled cluster-wide indefinitely as a substitute for metrics, logs, and distributed traces**. It is a **time-boxed, tightly scoped debugging tool**. In asynchronous integration pipelines using publisher confirms, consumer acknowledgements, retry/DLQ, and quorum queues, final business proof still comes from application logs, tracing context, and durable data state—never inferred solely from Firehose `publish` or `deliver` events.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Explain the differences among **metrics**, **broker logs**, **distributed traces**, **Firehose message tracing**, and **business audits**.
2. Describe how RabbitMQ Firehose publishes events to the system exchange `amq.rabbitmq.trace` with routing keys `publish.{exchange}` or `deliver.{queue}`.
3. Read headers `exchange_name`, `routing_keys`, `properties`, `node`, and `redelivered`, and understand that the **trace body is the original message body**.
4. Use `rabbitmqctl trace_on -p /` and `trace_off` deliberately by **node/vhost**, recognizing that Firehose state does not persist across restarts.
5. Distinguish built-in broker Firehose from the `rabbitmq_tracing` plugin that adds a GUI and writes text/JSON trace files.
6. Declare a trace queue/bindings and consume trace events with the RabbitMQ Java Client in a **local lab using synthetic payloads**.
7. Use Micrometer Observation/OpenTelemetry with Spring Boot/Spring AMQP to connect publishers and listeners via trace context **without** capturing full bodies.
8. Estimate trace traffic/cost from publish rate, fanout, redelivery, and payload size, avoiding trace-queue backlogs.
9. Enforce safeguards for PII, credentials, tokens, payment data, access control, retention, sampling, and diagnostic cleanup.
10. Design runbooks for investigating `NO_ROUTE`, slow consumers, retries, redeliveries, failovers, and knowing when **not to use Firehose**.

## 2. "Tracing" Has at Least Two Distinct Meanings

| Tool / Layer | What Does It Observe? | Includes Message Body by Default? | Primary Purpose |
|---|---|---|---|
| **RabbitMQ metrics** | Queue depth, publish/deliver/ACK rates, unroutable, connections, alarms | **No** | Capacity, SLOs, trends, alerting |
| **RabbitMQ broker logs** | Connections, authn/authz failures, channel errors, broker events | **Does not log every message** | Infrastructure and permission troubleshooting |
| **OpenTelemetry/Micrometer distributed tracing** | **Spans** across publisher, consumer, DB, HTTP with trace context | **Body not needed** | Correlating steps of a request/event |
| **RabbitMQ Firehose** | Diagnostic copy emitted when a message is published or delivered | **Can carry entire body** | Broker-level message flow debugging |
| **`rabbitmq_tracing` plugin** | UI/process writing Firehose events to text or JSON files | **Can carry body** | Capturing/reading traffic for diagnostics |
| **Business audit/outbox/inbox** | Event ID, entity, business outcome, send/process state | Application-designed | Business proof, idempotency, reconciliation |

**Firehose does not build a distributed span tree**, track SQL duration, know whether a business transaction committed, or act as a compliance audit log. Conversely, a standard OpenTelemetry span does not carry hundreds of KB of JSON message payload.

```mermaid
flowchart LR
    HTTP["HTTP: POST /orders"] --> P["Order Service\nProducer span"]
    P -->|"AMQP publish + trace context"| EX["Exchange orders.events"]
    EX -->|"routing key"| Q["Queue orders.created.q"]
    Q --> C["Email Service\nConsumer/processing span"]
    C --> DB["Email audit DB"]
    P -.-> OTEL["OpenTelemetry collector\ntraceId, spans, timing"]
    C -.-> OTEL
    EX -.->|"Firehose publish event"| T["amq.rabbitmq.trace"]
    Q -.->|"Firehose deliver event"| T
    T --> S["Trace queue/file\nmay contain payload"]
```

In a complete pipeline, enabling **one form of telemetry never replaces the rest**. When suspecting misrouting, start with metrics/returns/topology. When suspecting slow business execution, start with consumer spans and DB metrics. Turn on Firehose only when you need live AMQP broker events that less intrusive telemetry cannot reveal.

## 3. How RabbitMQ Firehose Works Under the Hood

RabbitMQ includes a built-in **Firehose Tracer**, **disabled by default**. When an operator enables it on a **specific node and vhost**, the broker emits diagnostic messages for:

- **Publish**: messages arriving at the node on the publish path.
- **Deliver**: messages dispatched by the broker to consumers on the delivery path.

These diagnostic messages are sent to the **built-in topic exchange** `amq.rabbitmq.trace` in the **target vhost**, with a body matching the original message body. Firehose provides a close-up view of broker traffic, including **unACKed** deliveries.

**Implications for interpretation:**

- Seeing `publish.*` for a message **does not prove** it routed to the expected queue.
- Seeing `deliver.*` for a message **does not prove** the consumer ACKed or committed to the database.
- Missing a trace event **does not prove** the message never existed: tracing might be off on the handling node, the capture queue unbound, the trace consumer backed up, or trace data expired.
- **One original message can generate multiple trace events**: one publish plus multiple deliveries across queues/consumers, plus extra events on redelivery.
- Enabling the tracer on one node **does not** capture traffic handled on other cluster nodes.

### Built-In Firehose vs. `rabbitmq_tracing` Plugin

| Component | Separate Plugin Needed? | What It Does |
|---|---|---|
| **Firehose** | Built into broker | When enabled, publishes trace messages to `amq.rabbitmq.trace` |
| **`rabbitmq_tracing`** | Must be enabled if using GUI | Adds a Tracing UI in Management and writes traces to text/JSON **files** |
| **Management plugin** | Needed for Management UI/API | View configuration and operate UI controls by permissions |
| **OpenTelemetry collector** | Independent app/telemetry system | Collects spans; independent of broker Firehose state |

You can use Firehose directly **without enabling `rabbitmq_tracing`**, simply by binding a trace queue to the system exchange and consuming it with an AMQP client. Conversely, installing the plugin does not turn traffic into `traceId`-linked distributed traces.

## 4. The Trace Exchange and Routing Keys

RabbitMQ publishes Firehose messages to:

```text
amq.rabbitmq.trace  # built-in topic exchange per vhost
```

Trace event routing keys fall into two patterns:

```text
publish.<exchange-name>  # message published to exchange
deliver.<queue-name>     # message delivered to consumer from queue
```

Examples:

| Original Message | Trace Routing Key | How to Read |
|---|---|---|
| Published to `orders.events` | `publish.orders.events` | Broker observed a publish into that exchange |
| Delivered from `orders.email.q` | `deliver.orders.email.q` | A delivery from that queue to a consumer |
| Redelivered after NACK/reconnect | `deliver.orders.email.q` | Another trace event; inspect `redelivered` header |
| Published to default exchange | `publish.` | Default AMQP exchange name is empty string |

Because this is a **topic exchange**, binding patterns follow dot-delimited topic rules (**`*` matches one word, `#` matches zero or more words**), not regex:

| Trace Queue Binding Key | Scope | Risk |
|---|---|---|
| `publish.orders.events` | Publishes to exact exchange `orders.events` | Narrow, good for debugging |
| `deliver.orders.email.q` | Deliveries from exact queue `orders.email.q` | Narrow, good for debugging |
| `publish.#` | All publish trace events emitted by Firehose in scope | Can be huge |
| `deliver.#` | All deliver trace events emitted in scope | Can exceed publishes due to fanout/redeliveries |
| `#` | Every trace event | **Never use by default in production** |

**Crucial note:** Bindings filter only **which copies route into your trace queue**. Turning on Firehose can cause the broker to **generate trace events across all traffic on that node/vhost** before routing filters them. Thus a narrow binding **reduces what your consumer stores**, yet **does not eliminate broker-side generation overhead**; never mistake a narrow binding for true broker-side sampling.

## 5. Headers and Body of a Trace Message

A trace message carries the **routing key above**, headers describing the original message, and a **body that can be the intact original payload**.

| Trace Event Header | Value / Meaning | Notes |
|---|---|---|
| `exchange_name` | Original destination exchange name | Helps verify exchange/routing |
| `routing_keys` | Array of routing keys, possibly including `CC/BCC` headers | May contain sensitive app-designed metadata |
| `properties` | Table of original message properties | Message ID, correlation ID, headers, and metadata |
| `node` | Erlang node that emitted the trace event | Critical in multi-node clusters |
| `redelivered` | Redelivery flag, present on deliver traces | **Not** an exact business failure count |
| **Body** | Original message body bytes | **Risk of exposing PII, tokens, secrets, payment details** |

Suppose the original payload is simply:

```json
{"eventId":"evt-demo-101","orderId":"O-DEMO-101","status":"CREATED"}
```

While Firehose runs, the trace queue receives one publish event and one or more deliver events, each carrying a **copy of that payload**. In real systems, payloads hold customer names, emails, addresses, or tokens: **writing trace files is storing sensitive data**, even if engineers call it "debugging."

### Firehose Does Not Observe the Full ACK Lifecycle

Example:

```mermaid
sequenceDiagram
    participant P as Publisher
    participant R as RabbitMQ
    participant T as Firehose Trace Queue
    participant C as Consumer
    participant DB as Business DB
    P->>R: basic.publish(evt-101)
    R->>T: publish.orders.events + payload
    R->>C: basic.deliver(evt-101)
    R->>T: deliver.orders.email.q + payload
    C->>DB: process and write business state
    DB-->>C: commit succeeded
    C->>R: basic.ack
    Note over T: Firehose does not emit a default "business DB committed" event
```

Firehose does not turn consumer `basic.ack` into a full business audit log. To prove handlers succeeded, rely on consumer app traces/logs, DB transactions, `eventId`/idempotency, and ACK metrics. Likewise, measure publisher confirms separately on the publisher/channel; a Firehose publish event is not a confirm outcome.

## 6. Firehose Activation Scope and Operator Responsibility

Per RabbitMQ documentation, Firehose is toggled **per node, per vhost**. On one node:

```bash
# Example STRICTLY for test brokers or approved incidents.
rabbitmqctl trace_on -p /

# Turn off immediately when finished:
rabbitmqctl trace_off -p /
```

Target a specific node via CLI with Erlang cookie access:

```bash
rabbitmqctl -n rabbit@mq-a trace_on -p orders-dev
rabbitmqctl -n rabbit@mq-a trace_off -p orders-dev
```

**Do not enable across the whole cluster out of habit.** If debugging a flow on `mq-a`, there is no default reason to enable it on all nodes. Conversely, if traffic spans `mq-b` and `mq-c`, enabling only node A misses traffic on the others—choose scope deliberately and weigh data exposure.

Firehose state is **not persistent**: after a broker restart, tracing defaults to **off**. If traces disappear after a restart, verify status and procedures rather than scripting unconditional auto-enable loops.

### Safe Operating Sequence

1. Confirm node/vhost, incident justification, and planned turn-off deadline.
2. Provision a **dedicated trace queue** in the vhost with least-privilege access.
3. Bind the queue to `amq.rabbitmq.trace` with a **narrow** routing key and start a bounded trace consumer.
4. Verify the consumer captures a **synthetic** test event and storage headroom is ample.
5. Only when ready, run `trace_on` on the target node/vhost.
6. Reproduce the issue **briefly**, capturing needed timestamps and trace metadata.
7. Run **`trace_off` even if debugging failed**.
8. Stop the consumer, expire/delete trace queues/files per retention, and audit any captured sensitive content.

**Never treat Firehose as a "zero-impact read-only tool"**: it creates extra messages, routing work, queue backlogs, and payload copies on the broker.

## 7. Safe Lab: Running RabbitMQ Locally with Zero Real Data

Objective: capture **one publish trace** and **one deliver trace** for synthetic event `evt-demo-101`, and compare against the business message ACKed by the consumer. Using a single-node lab avoids ambiguity over which node emitted the trace.

### 7.1. Starting the RabbitMQ Management Image

```bash
# Dedicated lab machine only. Host ports bind strictly to loopback.
docker run --rm -d \
  --name rabbitmq-trace-lab \
  -p 127.0.0.1:5673:5672 \
  -p 127.0.0.1:15673:15672 \
  -e RABBITMQ_DEFAULT_USER=trace_lab_user \
  -e RABBITMQ_DEFAULT_PASS=trace_lab_local_only \
  rabbitmq:4-management

# Verify broker readiness.
docker exec rabbitmq-trace-lab rabbitmq-diagnostics status
docker exec rabbitmq-trace-lab rabbitmq-diagnostics listeners
```

Management UI is at `http://127.0.0.1:15673`; host AMQP is `127.0.0.1:5673`. The password above is a **weak illustrative lab credential for an isolated container only**—never use it on clusters, shared hosts, or production. Real deployments require TLS, a secret manager, network-restricted Management UI, and least-privilege accounts.

**Do not enable Firehose yet.** Prepare the trace queue and consumer first.

### 7.2. Preparing the Java Client Project

Java 17+ app requiring `com.rabbitmq:amqp-client`. Maven example (inherit version from your project's dependency management/BOM rather than pinning outdated versions):

```xml
<dependency>
  <groupId>com.rabbitmq</groupId>
  <artifactId>amqp-client</artifactId>
  <!-- Version managed by the project's BOM/dependencyManagement -->
</dependency>
```

Create `FirehoseLab.java`. The code uses **one connection with three separate channels** for publisher, business consumer, and trace consumer. Send synthetic payloads only; never log sensitive data.

```java
package example.rabbitobservability;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import com.rabbitmq.client.Delivery;
import com.rabbitmq.client.MessageProperties;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

public final class FirehoseLab {
    private static final String EXCHANGE = "obs.lab.exchange";
    private static final String QUEUE = "obs.lab.queue";
    private static final String ROUTING = "created";

    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("127.0.0.1");
        factory.setPort(5673);
        factory.setVirtualHost("/");
        factory.setUsername(System.getenv("RABBITMQ_USERNAME"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("firehose-lab");
             Channel setup = connection.createChannel();
             Channel traceConsumer = connection.createChannel()) {

            // Demo-only business topology.
            setup.exchangeDeclare(
                    EXCHANGE, BuiltinExchangeType.DIRECT, false);
            setup.queueDeclare(QUEUE, false, false, false, null);
            setup.queueBind(QUEUE, EXCHANGE, ROUTING);

            // amq.rabbitmq.trace is a built-in system topic exchange:
            // no need to declare it manually.
            String traceQueue = traceConsumer.queueDeclare(
                    "", false, true, true, null).getQueue();
            traceConsumer.queueBind(
                    traceQueue, "amq.rabbitmq.trace",
                    "publish." + EXCHANGE);
            traceConsumer.queueBind(
                    traceQueue, "amq.rabbitmq.trace",
                    "deliver." + QUEUE);

            CountDownLatch traceEvents = new CountDownLatch(2);
            CountDownLatch businessDelivered = new CountDownLatch(1);

            traceConsumer.basicConsume(
                    traceQueue,
                    true,  // auto-ACK strictly for disposable TRACE queue.
                    (tag, delivery) -> {
                        String routing = delivery.getEnvelope().getRoutingKey();
                        Map<String, Object> headers =
                                delivery.getProperties().getHeaders();
                        Object node = headers == null
                                ? "unknown" : headers.get("node");

                        // Log metadata only; NEVER print bodies in production.
                        System.out.printf(
                                "TRACE routing=%s node=%s bytes=%d%n",
                                routing, node, delivery.getBody().length);
                        traceEvents.countDown();
                    },
                    cancelledTag -> {});

            System.out.println(
                    "Trace queue/bindings READY. Turn firehose ON, "
                  + "then press Enter to publish a SYNTHETIC event.");
            System.in.read(); // Requires interactive console.

            // Create publisher/consumer channels AFTER enabling firehose.
            // This also avoids version differences in how existing channels
            // pick up broker tracing state.
            try (Channel publisher = connection.createChannel();
                 Channel businessConsumer = connection.createChannel()) {

                businessConsumer.basicConsume(
                        QUEUE,
                        false, // manual ACK after handling synthetic message.
                        (tag, delivery) -> {
                            String fakePayload = new String(
                                    delivery.getBody(), StandardCharsets.UTF_8);
                            System.out.println("BUSINESS DEMO: " + fakePayload);
                            businessConsumer.basicAck(
                                    delivery.getEnvelope().getDeliveryTag(),
                                    false);
                            businessDelivered.countDown();
                        },
                        cancelledTag -> {});

                publisher.confirmSelect();
                byte[] body = ("eventId=evt-demo-101;orderId=O-DEMO-101")
                        .getBytes(StandardCharsets.UTF_8);
                publisher.basicPublish(
                        EXCHANGE, ROUTING, true,
                        MessageProperties.TEXT_PLAIN, body);
                publisher.waitForConfirmsOrDie(5_000);

                boolean delivered = businessDelivered.await(
                        5, TimeUnit.SECONDS);
                boolean observed = traceEvents.await(
                        5, TimeUnit.SECONDS);

                System.out.println("Business delivered/acked=" + delivered);
                System.out.println("Two trace events observed=" + observed);
                System.out.println(
                        "Now turn firehose OFF using rabbitmqctl trace_off.");
            }
        }
    }
}
```

**Why three channels?** RabbitMQ Java Client channels must not be shared carelessly across concurrent threads. Here, the publisher publishes/confirms on its own channel, the business callback ACKs on its consumer channel, and the trace callback uses its own channel. Keep callbacks lightweight—never run DB transactions or heavy I/O inside a trace callback.

**Warning on `System.in.read()`:** this pauses manually so **you** can turn Firehose on after bindings exist. In an IDE or CI without interactive stdin, swap in an explicit test synchronization hook instead of blocking indefinitely on a server.

### 7.3. Exact Run Order

1. In the Java terminal, supply `RABBITMQ_USERNAME=trace_lab_user` and `RABBITMQ_PASSWORD=trace_lab_local_only` **for the lab only**; never put production passwords into CLI history.
2. Run `FirehoseLab` and wait for **Trace queue/bindings READY**.
3. In a second terminal, enable Firehose on the **lab** broker:

   ```bash
   docker exec rabbitmq-trace-lab rabbitmqctl trace_on -p /
   ```

4. Back in the Java terminal, press **Enter** to publish the synthetic message; expect two `TRACE` lines with `publish.obs.lab.exchange` and `deliver.obs.lab.queue`.
5. Turn Firehose **OFF immediately** afterward:

   ```bash
   docker exec rabbitmq-trace-lab rabbitmqctl trace_off -p /
   ```

6. Exit the application. The trace queue was declared **exclusive + auto-delete**, so the broker removes it when the connection closes. Stop the disposable container when done:

```bash
docker stop rabbitmq-trace-lab
```

Because the container ran with `--rm` and no persistent volume, lab data disappears with the container. **Never run stop/remove commands on production brokers.**

### 7.4. Expected Output and Exceptions

```text
Trace queue/bindings READY. Turn firehose ON, then press Enter...
TRACE routing=publish.obs.lab.exchange node=rabbit@... bytes=37
BUSINESS DEMO: eventId=evt-demo-101;orderId=O-DEMO-101
TRACE routing=deliver.obs.lab.queue node=rabbit@... bytes=37
Business delivered/acked=true
Two trace events observed=true
Now turn firehose OFF using rabbitmqctl trace_off.
```

The relative log ordering between the two trace callbacks and business callback **may vary**, because channels and worker threads execute asynchronously. Byte counts/bodies above are illustrative; verify against your running payload. If `observed=false`, follow the troubleshooting table—**never assume the business message was lost** when `businessDelivered=true`.

### 7.5. Reading Headers and Bodies Without Leaking Data

For **synthetic lab payloads**, you may print:

```java
String syntheticBody = new String(
        delivery.getBody(), StandardCharsets.UTF_8);
System.out.println("SYNTHETIC PAYLOAD=" + syntheticBody);
```

Never copy that into a production trace consumer. In live environments, **never print message bodies or secret-bearing property headers** by default; record only trace routing key, node, event timestamp, byte length, and **approved** correlation IDs per data governance policy.

## 8. When You Want File Output: The `rabbitmq_tracing` Plugin

The `rabbitmq_tracing` plugin is a Management UI extension built atop Firehose. Enable it in a test environment with the Management plugin active:

```bash
docker exec rabbitmq-trace-lab \
  rabbitmq-plugins enable rabbitmq_tracing
```

Then open the Management UI, locate Tracing (menu placement varies by version, commonly under **Admin**), create a **trace definition** for your target vhost/pattern, and inspect the trace log files. Supported file formats include text and JSON.

**Division of responsibilities:**

- **Firehose** publishes trace messages to the system exchange; you can attach custom consumers as in Section 7.
- **The plugin** provides trace management and **writes files** for human inspection.
- **Trace files are not standard broker logs.** Storage limits, file paths, permissions, and cleanup must be managed separately.
- **Never assume the plugin is safer**: if files record message bodies, PII/secret exposure and disk I/O pressure still apply.
- When enabling via the plugin, verify Firehose state per node/vhost and plugin definitions so you do not capture broader traffic than intended.

During sustained or high-volume captures, watch the file writer closely: if trace arrivals outpace disk writes, the **trace queue backlog grows** and consumes broker memory and disk. Never use the plugin as a historical archive for production messages.

### Choosing a Capture Method

| Need | Preferred Approach | Why |
|---|---|---|
| Debug a few synthetic events on a laptop | Trace queue + Java consumer | Tight scope and exact control over output |
| Short controlled QA file capture | `rabbitmq_tracing` plugin | Built-in UI and text/JSON output |
| Long-term production throughput monitoring | Prometheus/Management metrics | Zero payload duplication |
| Trace business flows across services | OpenTelemetry/Micrometer | Correlates spans with far less sensitive data |
| Audit every business decision | Outbox/inbox + event ID + business DB logs | Authoritative domain/transaction proof |

## 9. What Firehose Does Not Guarantee

| Seen in Trace | What You Can Conclude | What You **Cannot** Conclude |
|---|---|---|
| `publish.orders.events` | Broker saw a publish on the enabled node/vhost | That publish was confirm-ACKed or routed properly |
| `deliver.orders.email.q` | Broker dispatched a delivery to a consumer | That consumer ACKed or sent the email |
| `redelivered=true` | This delivery was flagged as redelivered | Exact number of failed business attempts |
| No `deliver.*` seen | No delivery captured during window | That no consumers exist or the message was lost |
| Trace body matches original | Payload copy appeared in trace | That every retry/transform preserved body |
| Trace file holds two events | Capture recorded two trace events | That only two business events occurred cluster-wide |

Firehose covers only the publish/deliver hooks described in RabbitMQ docs; it **does not give a full timeline of** `basic.ack`, `basic.nack`, publisher confirms, message persistence, DB transactions, or side effects. Across retries, one message can emit a publish trace, a deliver trace, requeues/redeliveries, and dead-lettering; **never infer retry root cause by counting trace lines alone**.

### When Tracing Shows "Publish Seen, No Deliver Seen"

Possible explanations include:

1. Routing key matched no binding, so the exchange never routed to the queue.
2. Messages sit Ready in the queue with zero consumers, full prefetch, or an unavailable queue.
3. Messages expired via TTL, overflowed/dropped, or dead-lettered before delivery.
4. Firehose was enabled on a **different node** from where delivery happened, or the trace queue lacked the needed `deliver.*` binding.
5. The trace consumer/file writer fell behind, or trace messages expired/dropped under queue limits.

**Proper triage order:** check publisher confirms + mandatory returns, exchange/binding definitions, queue Ready/Unacked, consumers, TTL/DLX, and node/leader health before adding captures.

## 10. Distributed Tracing: Tracking Execution Without Copying Bodies

In microservices architectures, distributed tracing answers different questions from Firehose:

- Which HTTP request triggered `OrderCreated`?
- How long did the publisher take to hand the event to the RabbitMQ client?
- How long did the message wait, and when did the listener start handling it?
- Which Payment/Email calls or SQL queries ran inside the handler, and which step was slow?
- Across retries or redeliveries, do attempts link back to the same business event?

A distributed trace consists of **spans** linked via **parent-child or span links**, each carrying start/end times, service, operation, status, and curated attributes. Message bodies **do not belong** in spans; stuffing bodies into span attributes throws away a major security benefit.

```mermaid
flowchart TB
    ROOT["traceId = abc...\nPOST /orders HTTP span"] --> DB1["Order Service\nDB transaction span"]
    ROOT --> SEND["Order Service\nRabbit publish span"]
    SEND -.->|"trace context via AMQP headers"| PROCESS["Notification Service\nMessage processing span/link"]
    PROCESS --> HTTP["Email Provider HTTP span"]
    PROCESS --> DB2["Inbox/processed-event DB span"]
    ROOT --> OUTBOX["Durable outbox / eventId\nbusiness correlation"]
```

**OpenTelemetry Messaging semantics often use span links** rather than a simple single parent-child chain. Consumers may process batches, or messages may replay hours later in a fresh trace. When building trace search/dashboards, leverage **message creation context, trace IDs, span links, and `eventId`** rather than forcing every consumer span to be a direct child of the publisher span.

### Trace ID, Message ID, and Correlation ID Are Not Interchangeable

| Field | Purpose | Lifecycle / Pitfalls |
|---|---|---|
| **`traceId`** | Groups spans into one observable trace/transaction | May be dropped by sampling; never an idempotency key |
| **`spanId`** | Identifies one individual span | Changes per operation/retry |
| **W3C `traceparent`** | Carries trace context across message headers | Propagates producer → consumer only when instrumentation supports it |
| **`messageId`/`eventId`** | Identifies the business message/event | Stable across retries/replays; used for inbox/dedup |
| **`correlationId`** | Links request-reply or a business workflow | Does not itself guarantee message uniqueness |
| **AMQP `deliveryTag`** | ACKs/NACKs one delivery on a **channel** | Channel-scoped only; never a business event ID |

**Never use `traceId` as an idempotency key**: two attempts for the same business event can belong to different traces. A retry consumer must still deduplicate on `eventId` per contract.

### Context Propagation Over AMQP Headers

Instrumented apps inject W3C Trace Context (such as `traceparent`) into message headers on publish; listeners extract it to build linked processing spans. That connects traces even across separate processes separated by a broker queue.

```text
Original business event:
  eventId     = evt-101
  messageId   = evt-101
  traceparent = 00-<trace-id>-<span-id>-01
  exchange    = orders.events
  routingKey  = orders.created.v1
  body        = {"orderId":"O-101"}  # excluded from default trace attrs

Consumer:
  extract traceparent
  create processing span (or link, depending on instrumentation)
  record duration/status
  process idempotently by eventId
```

**Never fabricate fake trace context strings in production**; use standard propagators/instrumentation and enforce trust boundaries. Headers arriving from untrusted senders may carry forged context or sensitive baggage—accept only allowlisted fields with length/size limits.

## 11. Spring Boot 3.5 and Spring AMQP: Enabling Micrometer Observation

Spring AMQP 3.x supports `observationEnabled` on **`RabbitTemplate`** and **listener containers**. Paired with Micrometer Tracing (OpenTelemetry or Brave), observations emit producer/consumer spans and propagate trace context **without needing Firehose**.

### Maven Dependencies

Example for a **Spring Boot 3.5** project using parent/BOM version management:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-amqp</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>io.micrometer</groupId>
        <artifactId>micrometer-tracing-bridge-otel</artifactId>
    </dependency>
    <dependency>
        <groupId>io.opentelemetry</groupId>
        <artifactId>opentelemetry-exporter-otlp</artifactId>
    </dependency>
</dependencies>
```

Adding dependencies alone is **not enough**: configure the tracing backend/collector and turn on observation on `RabbitTemplate`/listener factories. Spring Boot 4.x uses different starters and tracing properties; never copy 3.5 configs blindly to 4.x without verifying.

### Configuring OTLP Span Export

```yaml
spring:
  application:
    name: order-service
  rabbitmq:
    host: ${RABBITMQ_HOST:localhost}
    port: ${RABBITMQ_PORT:5672}
    username: ${RABBITMQ_USERNAME}
    password: ${RABBITMQ_PASSWORD}
    virtual-host: ${RABBITMQ_VHOST:/}

management:
  tracing:
    sampling:
      probability: 0.10  # Example: 10% of traces.
  otlp:
    tracing:
      endpoint: ${OTEL_TRACES_ENDPOINT:http://localhost:4318/v1/traces}
```

This configures Spring Boot 3.5 for an **OTLP HTTP collector**. Ensure the collector/backend is running before expecting spans. `probability: 0.10` is an illustrative sampling rate, **not a mode ensuring every message gets a trace**. Use 100% in small labs if inspecting every synthetic event; size capacity, retention, and cost for production.

### Enabling Observation for Publisher and Listener

```java
package example.rabbitobservability;

import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.boot.autoconfigure.amqp.SimpleRabbitListenerContainerFactoryConfigurer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class RabbitObservationConfiguration {

    @Bean
    RabbitTemplate rabbitTemplate(ConnectionFactory connectionFactory) {
        RabbitTemplate template = new RabbitTemplate(connectionFactory);
        template.setObservationEnabled(true);
        return template;
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            SimpleRabbitListenerContainerFactoryConfigurer configurer,
            ConnectionFactory connectionFactory) {
        SimpleRabbitListenerContainerFactory factory =
                new SimpleRabbitListenerContainerFactory();
        configurer.configure(factory, connectionFactory);
        factory.setObservationEnabled(true);
        return factory;
    }
}
```

When defining a custom `RabbitTemplate` bean, re-apply **any prior template settings** (message converter, confirms, returns, mandatory, retries, timeouts). The snippet focuses on observation; production projects should use Spring Boot's `RabbitTemplateConfigurer` or a customizer on the existing template so publisher confirms do not silently disappear when tracing is added.

### Demo Publisher and Listener

```java
package example.rabbitobservability;

import org.springframework.amqp.rabbit.core.RabbitTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderEventPublisher {
    private final RabbitTemplate template;

    public OrderEventPublisher(RabbitTemplate template) {
        this.template = template;
    }

    public void publishCreated(String eventId, String payload) {
        template.convertAndSend(
                "orders.events", "orders.created.v1",
                payload,
                message -> {
                    message.getMessageProperties().setMessageId(eventId);
                    return message;
                });
        // Normal return does not prove broker confirm or consumer ACK.
    }
}
```

```java
package example.rabbitobservability;

import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    @RabbitListener(queues = "orders.created.q")
    public void onMessage(String payload) {
        // Container creates a listener span when observationEnabled
        // and a tracing backend are configured.
        // Production: parse eventId, handle idempotently,
        // commit DB, then let container ACK per policy.
        processOrder(payload);
    }

    private void processOrder(String payload) {
        // Illustrative only. Never log full real payloads.
    }
}
```

For `@RabbitListener`, observation lives on the container factory; enabling observation on `RabbitTemplate` alone **does not enable consumer observation**. For batch listener containers, Spring AMQP has limitations around emitting observations due to ambiguous per-batch trace semantics; check docs for your exact version.

### What Should Appear in the Tracing Backend?

- A **template/publisher span** for the publish operation.
- A **listener/processing span** when the container handles the message, with propagated context links.
- Selected metadata such as service name, exchange/queue, timing, and outcome under Micrometer semantic conventions.
- **No message body** by default unless custom instrumentation explicitly adds it.

Never confuse **span completion** with **RabbitMQ confirm**. The send span's end often reflects client API return time. For broker confirmation, add `CorrelationData`/confirm callbacks/return callbacks and **track ACK/NACK/returned/unknown explicitly in the app**.

## 12. Caveats When Tracing Across Retries, DLQs, and Multiple Clusters

### Redelivery/Retry

One business event can be delivered multiple times. In tracing:

- Keep **business `eventId`** stable across retries.
- Each attempt can have a distinct **`spanId`/`attemptId`**, linked/correlated back to the original event.
- Never use `deliveryTag` or `traceId` in the DB to decide whether an event was "already processed."
- When republishing into a TTL/DLX retry exchange/queue, instrument the **republish path** to observe those hops.
- Broker-internal dead-lettering is **not** equivalent to an application publish emitting a producer span; monitor DLX/queue metrics and headers instead.

### Quorum Queues and Node Failover

A quorum queue spans leader and follower replicas across nodes. Firehose runs per node, so trace events can scatter across nodes handling publishes/deliveries rather than staying centralized on the leader. During failover:

- Consumers can receive **`redelivered`** events after reconnecting.
- Publishers losing connections before confirm end up with **UNKNOWN** outcomes, even if a publish trace already fired.
- Disabling Firehose on node A while forgetting nodes B/C leaves tracing and overhead active.
- Storing a trace queue on the primary broker consumes cluster resources and can threaten production SLAs.

### Federation/Shovel and Independent Clusters

Across two clusters, Shovel/relays consume from A and republish to B, or Federation forwards messages. Each broker owns its own Firehose; there is no single cross-cluster `trace_on`. Trace headers must also be **preserved/forwarded** by relays/gateways to keep spans linked.

**Two traces sharing a business `eventId` do not prove exactly-once delivery.** Outbox/inbox, idempotency, forwarding acknowledgements, and disaster-recovery reconciliation remain mandatory.

## 13. Firehose Cost: How Original Traffic Multiplies

A quick lower-bound estimate for **trace body volume alone**:

\[
\text{Trace events/s} \approx P \times (1 + D)
\]

Where:

- \(P\) is observed **publish operations/second** in the enabled node/vhost scope;
- \(D\) is average **deliveries per publish**, covering fanout and duplicate/redeliveries in the window;
- each publish creates one publish trace and potentially multiple deliver traces.

If average body size is \(B\) bytes:

\[
\text{Raw trace-body bytes/s} \approx P \times (1 + D) \times B
\]

**This is an approximation**, not an upper bound or RabbitMQ formula: it excludes message properties, headers, AMQP framing, disk indexes/replication, storage overhead, retention, and trace events from internal publishes.

### Numerical Example

Suppose a workload has:

| Parameter | Assumed Value |
|---|---|
| Publish rate | 1,000 messages/s |
| Average deliveries after routing/fanout | 2 deliveries/publish |
| Average payload | 2 KiB |
| Estimated trace events | 3,000 events/s |
| Raw copied body rate alone | Roughly **5.86 MiB/s** |
| Raw body over 24 hours at 100% capture | Roughly **494 GiB/day** |

**494 GiB/day excludes** headers, storage padding, replicas, indexes, log files, SIEM shipping, and downstream observer copies. Routing trace events to **two trace queues** multiplies retained volume further. Leaving Firehose running for days can consume storage rivaling the business workload under investigation.

### Breaking Down Cost Across Stages

```mermaid
flowchart LR
    B["Broker handles original message"] --> C["Emit trace event\nCPU, allocations"]
    C --> R["Route to trace exchange/queues\nIO, memory, replication"]
    R --> E["Consumer/file/export\nnetwork, storage, SIEM"]
    E --> L["Retention/search\nindexing and access control"]
```

**Overhead hits all four stages**, not just file storage. That explains why "binding a queue for a single routing key" does not turn Firehose into a cheap broker-side sampler.

## 14. Fanout, Redeliveries, and Large Payloads Multiply Cost Non-Linearly

| Scenario | Extra Trace Traffic | Risk |
|---|---|---|
| One publish to one queue, one delivery | Publish + delivery events | At least doubles body traffic |
| One publish fanned out to 10 queues | One publish + many deliveries | Full vhost capture grows huge |
| Consumer in continuous NACK/requeue loop | Repeated deliver events per message | Retry storm becomes a trace storm |
| Event bridged via Shovel/Federation across regions | Publish/deliver on multiple brokers if Firehose on both | Cross-border cost/PII duplication |
| 1 MiB message bodies | 1 MiB trace body per event | Memory/IO/egress spike rapidly |
| Slow trace writer | Trace backlog, rising disk usage | Debugging tool causes a new outage |
| Multiple bindings on trace exchange | Multiple retained trace copies | Unexpected storage bloat |

**Measure publish rate, delivered rate, body-size distribution, fanout count, redelivery rate, and trace queue depth** before assuming sufficient headroom. Never extrapolate from a quiet hour's average to Black Friday peaks or retry storms.

### Compared to Distributed Tracing Cost

Distributed tracing also carries overhead (span creation, context propagation, export, storage, indexing), yet it typically **does not duplicate message payloads**. It supports **sampling** in SDKs/collectors and redacts sensitive attributes. 1–10% conditional sampling cuts costs sharply—though **10% sampling means not every message gets a trace**. To audit 100% of events, use a durable business store rather than forcing tracing to act as an event store.

## 15. Privacy and Data Safety: Assess Before Turning On

Firehose turns a business-data exchange/queue into a **payload duplication pipeline to a queue or file**. Under data governance, that creates a **new data sink** needing an owner, purpose, access controls, and retention policy. Landing inside a "monitoring-only" store does not anonymize payloads.

| Data in Message | Risk When Traced | Safeguard |
|---|---|---|
| Email, phone number, address | PII duplicated and retained long-term | Do not capture bodies in prod; mask if truly needed |
| Access tokens, API keys, session IDs | Credentials written into trace files | Keep secrets out of payloads/headers; rotate if exposed |
| Payment details, financial info | Breaches access/retention scope | Use synthetic data; enforce PCI/org policies |
| Health / sensitive business records | Copies restricted data to broader teams | Data classification, legal/security review |
| `messageId`, `correlationId`, `traceparent` | Can correlate back to users/transactions | Restrict log/trace access, TTL, masking |
| Custom `headers` | Teams often stuff sensitive fields into metadata | Allowlist header names; never dump all headers |
| Large binary/image/document bodies | Massive IO and storage cost | Track byte length/safe hash instead of storing binaries |

### Seven Control Principles

1. **Data minimization:** use metrics/counts, routing keys, queues, and `eventId` instead of bodies whenever sufficient.
2. **Authorization:** allow only operator accounts to toggle Firehose; scope trace consumers tightly and **never grant trace-queue read access to all developers**.
3. **Transport security:** use AMQPS/TLS with CA/hostname verification for remote trace consumers; never expose broker/Management ports to the Internet.
4. **Storage security:** encrypt trace files/sinks at rest; control read, download, copy, and backup access.
5. **Retention:** define capture stop time and artifact deletion upfront; **`trace_off` does not delete previously captured data**.
6. **Access auditing:** log who enabled, read, or downloaded traces, incident justification, and approver; never paste trace payloads into unrestricted tickets/chats.
7. **Boundaries:** on multi-tenant vhosts or regulated regions, remember tracing covers **all traffic in that node/vhost** and check data-residency rules.

**Easy misconception:** writing a trace consumer that logs only `payload.length` still means **Firehose generated full-body trace events** and queued them before your consumer ignored the body. App-side masking lowers long-term storage, **not** short-term broker duplication cost and exposure.

### Synthetic Data Is the Default for Labs

In exercises, use `evt-demo-101` and `O-DEMO-101`. When debugging complex schemas, build a **synthetic message** with matching schema and routing key, replacing every customer name, address, token, and ID with fake data **before publishing to the test broker**. Never copy real payloads first intending to scrub them later.

## 16. Sampling, Filtering, and Collection Limits

These actions are **not equivalent**:

| Mechanism | Where It Runs | Reduces Firehose Generation Cost? |
|---|---|---|
| **Span sampling** | OpenTelemetry SDK/Collector | Unrelated to Firehose; trims OTel export cost |
| **Trace queue binding filter** | Topic exchange `amq.rabbitmq.trace` | Mainly reduces **routing/retention** in that queue; does not eliminate broker generation cost |
| **Consumer keeps only 1% of received traces** | Trace app after broker published | Does not eliminate generation or routing cost |
| **Scoped short-lived Firehose per node/vhost** | Broker operator | Truly bounds scope and duration of trace generation |
| **Keep Firehose OFF; use app metadata tracing** | Java/Spring layer | Eliminates all Firehose overhead |

**OpenTelemetry sampling** can be probabilistic or rule-based (errors/latency/service), though tail sampling requires testing across async retries. At very low sampling rates, querying a specific `eventId` may return **no trace** even when the event succeeded normally.

### Recommended Collection Policy

- Keep **Firehose OFF** by default.
- Collect metrics and error logs continuously with sensible rates and retention.
- Use distributed tracing with sampling, bounded attributes, and zero bodies.
- When payload inspection is required, prefer **synthetic reproduction** in staging.
- In real production incidents, use Firehose only tightly scoped, time-boxed, approved, and actively supervised.
- Never create unbounded durable trace queues without TTL/length caps—and recognize that **caps can drop trace events**, making them unsuitable as complete audit sources.

### Trace Queue with Guardrails

In a lab retaining traces briefly, declare the queue with TTL and length caps:

```java
String traceQueue = traceChannel.queueDeclare(
        "",
        false,  // nondurable
        true,   // exclusive to current connection
        true,   // autoDelete
        Map.of(
                "x-message-ttl", 60_000,
                "x-max-length", 1_000))
        .getQueue();
```

This differs from the earlier snippet by adding a 60-second TTL and a 1,000-message cap. Once exceeded, trace messages drop before inspection. **That is an intentional trade-off to protect the broker, not an audit guarantee.** Check queue type/TTL/overflow semantics for your RabbitMQ version and avoid declaring with overly broad credentials.

## 17. Monitoring Firehose's Own Overhead

Before turning tracing on, record a baseline for **at least several minutes under equivalent load**:

| Metric | Before | While ON | After `trace_off` |
|---|---|---|---|
| Broker CPU, Erlang scheduler run queue | Baseline | Significant spike? | Returned to baseline? |
| Node RSS/memory and binary memory | Baseline | Extra allocations? | Recovered? |
| Disk I/O latency/throughput | Baseline | Heavy trace queue/file writes? | Stopped climbing? |
| Network in/out and egress | Baseline | Heavy trace consumer traffic? | Extra traffic gone? |
| RabbitMQ publish/deliver throughput | Baseline | SLO degraded? | Recovered? |
| Publisher confirm p95/p99 | Baseline | Tail latency increased? | Dropped back? |
| Consumer ACK latency / queue Ready | Baseline | Abnormal backlog growth? | Back to normal? |
| Trace queue Ready/Unacked/bytes | Absent or 0 | Growing fast? | Cleaned up properly? |
| Trace writer file size and rate | Absent | Exceeding quota? | Closed and deleted per policy? |

**Never benchmark Firehose during a production peak** without safeguards. A stalled trace consumer turns debugging into a copy-everything backlog; rising disk usage can trigger a RabbitMQ disk alarm, **blocking publishing connections** and causing cascading damage.

### Roughly Quantifying Overhead

In an isolated benchmark holding producers, consumers, message sizes, and routing topology constant:

\[
\text{Throughput impact} = \frac{T_\text{off}-T_\text{on}}{T_\text{off}}\times100\%
\]

Where \(T_\text{off}\) is throughput with Firehose OFF and \(T_\text{on}\) is throughput with Firehose ON **under identical conditions**. No universal overhead percentage fits every RabbitMQ workload. Testing 100 messages does not prove Firehose is safe at 100,000 messages/s.

**Measurement pitfall:** if during benchmarking you also enable `rabbitmq_tracing` file writes, switch confirms to synchronous per-message waits, and scale consumers simultaneously, you measure **multiple changes at once**, not Firehose alone.

## 18. Prefer Metadata-Based Diagnostics Before Capturing Bodies

Many RabbitMQ issues can be diagnosed **without touching payloads**:

| Symptom | Primary Signal | Is Firehose Really Needed? |
|---|---|---|
| Publisher reports `NO_ROUTE` | Mandatory returns, bindings, exchange type, routing key | Usually **no** |
| Queue Ready growing | Queue metrics, consumers, ACK rate, handler duration | Usually **no** |
| Publisher confirm timeout | Publisher telemetry, node alarms, quorum status, network | Usually **no** |
| Heavy consumer NACK/requeues | App exceptions, retry counts, DLQ, redelivery rate | Usually **no** |
| Consumer received yet DB empty | App spans, DB logs/transactions, idempotency | Firehose cannot see DB commits |
| Rare schema/serialization error | Schema registry, validation logs, synthetic payloads | Use **synthetic payload** in staging |
| Suspected broker-side header mangling | App logs + masked AMQP headers | Consider short-lived Firehose only |
| Unreproducible routing bug in tests | Exchange/binding audit, returns, scoped traces | Possible Firehose with approval |

### Controlled Metadata Logging in Spring AMQP

A listener can log delivery facts **without bodies**:

```java
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.amqp.core.Message;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class SafeMetadataListener {
    private static final Logger log =
            LoggerFactory.getLogger(SafeMetadataListener.class);

    @RabbitListener(queues = "orders.created.q")
    public void onMessage(Message message) {
        var props = message.getMessageProperties();

        log.info(
                "rabbit_delivery messageId={} exchange={} routingKey={} bytes={}",
                props.getMessageId(),
                props.getReceivedExchange(),
                props.getReceivedRoutingKey(),
                message.getBody().length);

        // Business processing + idempotency + commit here.
        // NEVER print message.getBody(), token headers, or PII.
    }
}
```

Even `messageId` needs data-classification review: if it embeds PII, use a random business event ID or a safe hash/alias. Never put `messageId` into dynamic Prometheus labels—every unique ID spawns a new time series, causing high cardinality.

### Header Allowlist

If logging headers during debugging, allowlist a tiny system-defined set like `eventType`, `schemaVersion`, `contentType`, and service name (free of user data). Never dump all of `properties.headers`: a header labeled "metadata" can hide bearer tokens or email addresses from legacy producers.

## 19. Runbook for Toggling Firehose During an Incident

Firehose **modifies broker operational state**; it is not merely a read-only metric read. Before enabling it, the runbook must answer: *Who approved? Which node/vhost? For how long? Which data gets duplicated? Who owns cleanup?*

### Before Capture

1. **State the hypothesis:** published yet not routed? Suspected header mangling? Gaps left by logs/returns?
2. **Try least-intrusive options first:** broker metrics, routing topology, queue stats, app trace context; if enough, **skip Firehose**.
3. **Lock scope:** cluster, node names, vhost, exchange/queue names, operator.
4. **Assess sensitive data:** does the vhost carry PII, tokens, multi-tenant data, or payment payloads? If yes, reproduce synthetically instead.
5. **Estimate temporary load:** publishes/s, deliveries/s, p95/max payload size, fanout, disk headroom, trace consumer capacity.
6. **Create bounded trace sink:** temporary queue, tight binding, file path/permissions/ACL if writing files.
7. **Set turn-off deadline:** e.g., 1–5 minutes per internal runbook with an explicit owner—never leave it on and forget.
8. **Prepare rollback:** `trace_off` commands per node/vhost, queue deletion, and file retention cleanup.

### During Capture

1. Record UTC start timestamp, operator, node/vhost, and incident ID.
2. Enable on exact target node/vhost via `rabbitmqctl -n ... trace_on -p ...`.
3. Replay a **clearly identified test event** where appropriate rather than replaying live customer data.
4. Watch broker alarms, publisher confirm latency, trace queue depth/bytes, and disk I/O.
5. If the trace queue climbs quickly or tail latency/pressure spikes, **turn it off immediately** without waiting for the timer.
6. Inspect headers/bodies **strictly on secured systems**; never download raw files to unauthorized laptops.

### After Capture

1. **Run `trace_off` on every enabled node/vhost**; verify logs/status.
2. Stop the trace collector and delete unused trace queues/bindings. For durable sinks, enforce deletion per retention.
3. Never confuse turning off Firehose with deleting trace files, SIEM logs, backups, or messages already queued.
4. Verify cost recovery: did CPU, queue depth, disk, network, and confirm latency return to baseline?
5. Copy **sanitized metadata** into the incident report: operation, routing key, masked message ID, node, timestamp.
6. Audit who accessed/downloaded artifacts and enforce retention deletion.
7. Document root cause, remediation, and how to avoid needing Firehose next time.

### Compact Runbook Template

```text
Incident        : INC-1234
Symptom         : order event not reaching email queue
Approved scope  : rabbit@mq-a, vhost orders-dev
Capture method  : Firehose, publish.orders.events + deliver.orders.email.q
Payload policy  : synthetic events only, zero raw customer data
Start (UTC)     : 2026-11-28T10:00:00Z (illustrative)
Deadline (UTC)  : 2026-11-28T10:03:00Z (illustrative)
Owner           : platform on-call
Baseline        : confirm p99, node memory/disk, queue ready
Stop            : trace_off node/vhost + verify + delete trace sink
Evidence        : routing metadata + masked traceId/eventId
```

**Timestamps above are illustrative templates**, not live schedules, and do not imply unattended automation. Never put passwords or private keys inside runbooks.

## 20. Troubleshooting When Firehose Is Enabled Yet No Traces Appear

| Symptom | Likely Cause | Safe Read-Only / Lab Action |
|---|---|---|
| Neither publish nor deliver traces | `trace_on` not run on right node/vhost | Check command/node/vhost, broker logs, send synthetic publish |
| Publish seen, no deliver seen | Unrouted, missing consumer, or tracing on wrong node | Check bindings, Ready, consumers, node emitting delivery |
| Deliver seen, no publish seen | Published on another node where `trace_on` is off | Inspect `node` header, endpoints, enabled scope |
| Trace queue exists, zero messages | Wrong `publish.*`/`deliver.*` binding or consumer not reading | Check trace exchange/binding keys |
| Trace queue Ready climbing | Trace consumer/file writer slow or stopped | Turn off tracing, cap queue/files, drain per policy |
| Trace body looks binary/gibberish | Compressed/encrypted/Protobuf payload, not UTF-8 | Decode with schema/codec on synthetic data; never dump raw to logs |
| Only a subset of events appears | Enabled only on node A in multi-node cluster, or queue capped | Check scope/TTL; do not blindly enable cluster-wide |
| Toggling leaves old channels behaving differently | Channel/consumer lifecycle can vary by version | Test fresh channels in lab; consult version docs |
| Tracing tab missing in plugin | `rabbitmq_tracing` disabled or lacking Management perms | Check plugins/Management UI; keep runtime accounts restricted |
| Trace file growing fast | High throughput/fanout/payload size, unbounded retention | Disable, clean up, fix capacity plan |
| Trace IDs visible yet no body | Viewing OpenTelemetry spans rather than Firehose | Confirm which telemetry tool you are reading |
| Firehose event seen yet email unsent | Business consumer failed after delivery | Check consumer spans, exceptions, DB/API audit |

### Lab Verification Commands

```bash
# 1. Is the right node running?
docker exec rabbitmq-trace-lab rabbitmq-diagnostics status

# 2. Does vhost / have the expected exchange/queue/bindings?
docker exec rabbitmq-trace-lab rabbitmqctl list_exchanges -p / \
  name type durable
docker exec rabbitmq-trace-lab rabbitmqctl list_queues -p / \
  name messages_ready messages_unacknowledged consumers
docker exec rabbitmq-trace-lab rabbitmqctl list_bindings -p / \
  source_name destination_name routing_key

# 3. Logs: watch tracer toggle timestamps and permission errors.
docker logs --since 5m rabbitmq-trace-lab

# 4. Always turn off regardless of debug outcome.
docker exec rabbitmq-trace-lab rabbitmqctl trace_off -p /
```

CLI fields and Management UI layout vary slightly across versions; verify against your RabbitMQ release. Never mutate live queue definitions holding real data just to force lab output.

## 21. Symptom-Based Exercises

### Exercise A — Confirm ACK and `NO_ROUTE`

A publisher sends `evt-A01` to `orders.events` with routing key `order.created.v1`, while the binding accepts only `orders.created.v1`. The publisher receives a **confirm ACK** and a **mandatory return `NO_ROUTE`**.

Answer:

1. Can a `publish.orders.events` trace appear?
2. Must a `deliver.orders.created.q` trace appear?
3. Which signals confirm the root cause is a **bad routing key** rather than a slow consumer?
4. With only a publish trace and no return telemetry, can you claim the message was enqueued?

**Hint:** A publish trace can appear because the broker saw the publish. With no matching route, no queue delivery occurs. Rely on binding definitions, mandatory returns, queue ingress, and separate publish confirms. You cannot infer enqueuing from a publish trace.

### Exercise B — Consumer Receives Without ACKing

Queue `payments.work.q` reports `messages_ready=0`, `messages_unacknowledged=100`, while consumer handlers block on a 45-second payment API call. Firehose emits many `deliver.payments.work.q` events.

Explain why **Firehose cannot tell you whether the payment API responded**, which metrics/traces to inspect next, and the risk of raising prefetch/concurrency excessively.

**Hint:** Firehose records deliveries, not business commits. Inspect consumer spans, external API latency/HTTP status, inbox idempotency, ACK/retry/DLQ rates, and downstream capacity limits.

### Exercise C — Fanout and Volume

An event is published 2,000 times/second with a 4 KiB body, delivering on average to four queues. Estimate **Firehose events/s** and **raw trace body bytes/s** under full capture. Then list three non-body costs.

**Hint:** Roughly `2000 × (1 + 4) = 10,000 trace events/s`; raw body ≈ `40,000 KiB/s ≈ 39.1 MiB/s`. Plus headers/indexes, disk/replication, network, files/collectors, and retention.

### Exercise D — A Redelivered Message

A consumer receives `evt-R01`, commits to the DB, and crashes before ACKing; the broker redelivers the event after recovery. Firehose captures **two deliver events** for the same message.

Does this prove the business effect executed twice? If not, what guarantees the side effect applies once?

**Hint:** Two deliveries do not equal two side effects. Durable business event IDs, inbox/dedup transactions, and post-commit ACKs enforce single application.

### Exercise E — Traces Vanish After Restart

In the lab, you run `trace_on`, restart the broker, publish a new message, and see zero traces. Explain which Firehose property caused this, how to verify it, and why you must never auto-re-enable it on a cron job in production without approval.

**Hint:** Firehose state is non-persistent. Enable only with purpose/owner/deadline, and stop/clean up scoped properly.

### Exercise F — Sensitive Header in Traces

A developer puts `Authorization: Bearer ...` into AMQP headers for a downstream API call. Later an operator turns on Firehose JSON file capture.

Trace the exposure path from **business header → Firehose `properties` header → trace queue/file → log collector/backups**, and propose remediation.

**Hint:** Never put bearer tokens in message headers; rotate exposed tokens, restrict trace access, purge artifacts per security procedure, switch downstream to service-to-service auth, and assess security incident impact.

### Exercise G — Missing `traceId`

An app samples only 10% of traces via Micrometer/OpenTelemetry. You search the trace backend for `evt-Z99` and find nothing, even though the outbox confirms ACK and the consumer inbox recorded the event.

Was the event lost? Why shouldn't the tracing backend be the sole audit ledger?

**Hint:** Sampling legitimately drops traces for normal events. Outbox/inbox/DB state is the durable business proof; tracing is a diagnostic aid.

## 22. Pre-Flight Checklist Before Enabling Firehose

Answer each question, defaulting to **DO NOT ENABLE** on any "unsure":

| Question | If "Not Sure" |
|---|---|
| Can metrics/returns/OTel spans answer this? | Investigate with lighter tools first |
| Are node/vhost and routing keys bounded? | Do not enable to "catch everything" |
| Could message bodies hold PII/secrets? | Use synthetic payloads in staging |
| Are approval and trace-data owner established? | Do not capture payloads |
| Did you estimate peak publish × fanout × body size? | Do not enable in production |
| Are time limit, queue/file quotas, and retention set? | Do not enable without guardrails |
| Do you know how to run `trace_off` on **every enabled node**? | Finish runbook first |
| Is the trace queue isolated from business traffic? | Use a separate queue with tight ACLs |
| Are body/header logs disabled in callbacks? | Remove raw data logging |
| Is a post-incident business reconciliation plan ready? | Rely on outbox/inbox, not traces alone |

### Decision Matrix

| Need | Default Solution | When to Escalate Observability |
|---|---|---|
| Broker SLOs/performance | Prometheus/Grafana | Drill into queue/vhost metrics |
| Consumer slow on DB | Distributed tracing + DB metrics | Add masked app logs |
| Publisher wrong routing key | Mandatory returns + bindings | Narrow/synthetic Firehose if unreproducible |
| Bad payload serialization | Schema validation/test fixtures | Debug **synthetic** body in staging |
| Track one order end-to-end | Event ID + spans + audit DB | Add app event logs if gaps exist |
| Catch retry loops | Redelivery metrics + DLQ + app errors | Short-lived scoped trace if anomalies persist |
| Retain every message for replay | Choose proper event store/stream/outbox | **Never use Firehose as an event store** |

## 23. Common Anti-Patterns

| Anti-Pattern | Why It Is Dangerous | Better Practice |
|---|---|---|
| Leaving `trace_on` cluster-wide for days | Unbounded CPU/IO/disk/PII growth | Scoped, time-boxed, approved |
| Binding trace queue with `#` in production | Captures every event; huge volume | Narrow bindings or avoid enabling |
| Thinking narrow binding stops broker generation | Broker cost can arise before binding filter | Restrict node/vhost/duration or use OTel |
| Logging `delivery.getBody()` in trace consumer | Leaks PII/secrets to logs/collectors | Masked metadata only; fake payloads in lab |
| Writing trace files to unquotaed volumes | Fills disk, triggers alarms, blocks publishers | Retention, quotas, disk headroom |
| Calling trace publish a publisher confirm | Two distinct protocol semantics | Track confirms/returns separately |
| Calling trace deliver a consumer ACK | Deliver precedes business processing | Track handler/DB/ACK |
| Using `traceId` as idempotency key | Retries produce different traces/contexts | Stable business `eventId` |
| Using `eventId` as Prometheus label | High cardinality, RAM bloat | Put IDs in access-controlled logs/traces |
| Ignoring `redelivered`/retries | Confuses repeated deliveries with new events | Correlate `eventId` and `attemptId` |
| Enabling Firehose on one node then claiming event missing | Event may have crossed another node | Check node/vhost boundaries |
| Disabling plugin while leaving trace state/queues/files | Resources and diagnostic data linger | Runbook stops tracer and cleans up separately |
| Thinking `trace_off` deletes prior captures | Files/queues/backups still retain data | Enforce retention/data deletion |
| Setting 100% OTel sampling as an audit log | Spans drop on exporter outages; non-durable | Outbox/inbox/domain audit |
| Dumping all AMQP headers as "just metadata" | Can carry tokens, PII, baggage | Allowlists and masking |
| Estimating overhead from 10 test messages | Misses fanout/bursts/large payloads | Benchmark at peak-like traffic |

## 24. Self-Check Questions

1. How does Firehose tracing differ from OpenTelemetry distributed tracing?
2. What is the Firehose exchange name and exchange type?
3. What does routing key `publish.orders.events` mean?
4. Does routing key `deliver.orders.email.q` prove consumer ACK?
5. What do trace headers `exchange_name`, `routing_keys`, `properties`, `node`, and `redelivered` contain?
6. Does Firehose record only metadata without copying the body?
7. How does the `rabbitmq_tracing` plugin differ from built-in Firehose?
8. Can you use Firehose without enabling `rabbitmq_tracing`?
9. Does `trace_on` apply per node or cluster-wide by default?
10. After a node restart, does Firehose stay on or default to off?
11. Why declare the trace queue and bindings before turning the tracer on?
12. Why isn't binding only `publish.orders.events` equivalent to complete broker-side sampling?
13. If a single publish delivers to 10 queues, roughly how many Firehose events can be emitted?
14. Why is tracing 100% of PII-bearing message bodies risky?
15. Does logging only body length in a trace consumer prevent the broker from duplicating payloads?
16. When a publisher received confirm ACK yet Firehose shows no deliver event, what should you check first?
17. What is W3C `traceparent` used for in messaging?
18. Is a trace ID suitable as an idempotency key? Why or why not?
19. In Spring AMQP, does enabling observation on `RabbitTemplate` automatically enable it on listeners?
20. Do you need Firehose enabled for Spring Micrometer/OpenTelemetry to emit spans?
21. What happens to trace visibility under 10% sampling?
22. Which parameters govern estimated raw trace body volume?
23. Why can fanout or redeliveries push trace event counts higher than publish counts?
24. Why isn't Firehose an event store or compliance audit ledger?
25. After running `trace_off`, what must you do with trace queues and files?

**Suggested answers:** (1) Firehose emits broker copies that can include bodies; OTel tracks spans/trace context; (2) topic exchange `amq.rabbitmq.trace`; (3) publish into that exchange; (4) no, only delivery; (5) message/node metadata and redelivery flag; (6) false, bodies can be preserved intact; (7) plugin adds Management UI and file output; (8) yes, via an AMQP trace queue; (9) per node and vhost; (10) off; (11) avoid missing events and control the sink; (12) the broker may still emit events before binding filters; (13) roughly one publish plus ten deliver events depending on activity/scope; (14) duplicates sensitive data into sinks/logs; (15) no; (16) returns, bindings, Ready/Unacked, node/vhost, TTL/DLX; (17) propagating context between producer and consumer; (18) no, retries get different spans/traces; (19) no; (20) no; (21) only a subset of traces are exported; (22) publishes/s, deliveries/publish, body size, duration/overhead; (23) one publish creates multiple deliveries/retries; (24) does not record business outcomes and can drop/miss data; (25) clean up queues/files per retention, check costs, and audit access.

## 25. Key Takeaways

- **Metrics, logs, OpenTelemetry tracing, and RabbitMQ Firehose answer different questions.** Never rely on one tool as proof for every layer.
- Firehose emits `publish.{exchange}` and `deliver.{queue}` events on **`amq.rabbitmq.trace`**, with metadata headers and a body **that can duplicate the entire original payload**.
- Tracing toggles **per node/vhost** and is non-persistent; after an incident, run `trace_off` and **clean up trace queues/files** separately.
- **Trace publish ≠ publisher confirm**, and **trace deliver ≠ consumer ACK/DB commit**. Outbox, confirms/returns, consumer ACKs, and idempotency remain essential.
- **The `rabbitmq_tracing` plugin** is only a UI/file writer over Firehose; it does not turn message traffic into distributed spans.
- **OpenTelemetry/Micrometer Observation** propagates trace context over AMQP and measures inter-service timing/execution, typically **without message bodies**.
- **Firehose cost scales with publish rate × (1 + deliveries) × payload size**, plus headers, replication, disk, network, and retention; fanout and redeliveries multiply it sharply.
- Narrow trace-queue bindings do not replace **broker-side sampling**. The cleanest way to cut cost is **leaving it OFF**, or scoping tightly to the right node/vhost and duration.
- For sensitive data, prefer **synthetic fixtures, metrics, masked logs, distributed traces, and business audits**, capturing bodies only with approval, quotas, and retention controls.

## References

- [RabbitMQ — Firehose Tracer](https://www.rabbitmq.com/docs/firehose): per-node/vhost operation, `trace_on/trace_off`, routing keys, headers/body, plugin, and cost.
- [RabbitMQ — Plugins](https://www.rabbitmq.com/docs/plugins): `rabbitmq_tracing`, `rabbitmq_management`, and plugin management.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): system exchange `amq.rabbitmq.trace`, topic routing, and routing semantics.
- [RabbitMQ — Logging](https://www.rabbitmq.com/docs/logging): broker log events and why individual messages are not logged by default.
- [RabbitMQ — Monitoring](https://www.rabbitmq.com/docs/monitoring): metric-based observability and monitoring resource impact.
- [RabbitMQ — Monitoring with Prometheus](https://www.rabbitmq.com/docs/prometheus): exporter metric families and per-object metric cost.
- [RabbitMQ — Publisher Confirms and Consumer Acknowledgements](https://www.rabbitmq.com/docs/confirms): publisher confirms, `basic.return`, and consumer ACK/NACK.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): retries, dead-letter routing, and data limits.
- [RabbitMQ — Access Control](https://www.rabbitmq.com/docs/access-control): user/vhost/resource permissions for trace consumers.
- [RabbitMQ — Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): channels, consumers, recovery, returns, and confirms.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): enabling `observationEnabled` on `RabbitTemplate`/listener containers and batch caveats.
- [Spring AMQP — Micrometer Observation Documentation](https://docs.spring.io/spring-amqp/reference/appendix/micrometer.html): span names, attributes, and conventions.
- [Spring Boot 3.5 — Tracing](https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html): Micrometer Tracing bridge, OTLP exporter, and sampling.
- [OpenTelemetry — Semantic Conventions for Messaging Spans](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/): context propagation, span links, and messaging lifecycle.
- [OpenTelemetry — Trace Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): W3C trace context and propagation across asynchronous boundaries.
