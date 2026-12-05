# Correlation ID in logs

A business flow often spans multiple modules, asynchronous listeners, and sometimes message brokers or external services. When a step fails, the logs from each component may reside across different threads, processes, and systems. Without a shared identifier, operators have to search by timestamps or message contents, making it easy to miss a step or accidentally merge two concurrent flows.

A correlation ID is an identifier preserved throughout a workflow to link related logs and events. In a Spring Modulith application, a correlation ID helps track an event from the publishing module to the receiving listeners; when an event is forwarded through a broker, this ID continues to be carried in metadata or message headers. It complements trace IDs, event IDs, and business identifiers, each serving a distinct purpose.

This article covers how to generate, validate, propagate, and log correlation IDs; how to combine them with MDC, structured logging, and distributed tracing; and the rules to uphold during asynchronous processing, retries, and testing.

## 1. What problem does a correlation ID solve?

Suppose an order placement request passes through these steps:

1. The API receives the request and creates an order.
2. The Order module publishes OrderPlaced.
3. The Inventory listener reserves stock.
4. The Payment listener requests payment.
5. An integration adapter sends a message to a broker.
6. The Shipping consumer creates a shipment.

Each step may run in a different thread or process. A failure in Shipping needs to be traced back to the original order request and the preceding steps.

A correlation ID provides a shared key for the entire flow:

~~~text
HTTP request
  correlationId = corr-8f31
       |
       v
Order module
  OrderPlaced
  correlationId = corr-8f31
       |
       +----> Inventory listener
       |        correlationId = corr-8f31
       |
       +----> Payment listener
       |        correlationId = corr-8f31
       |
       +----> AMQP message
                correlationId = corr-8f31
                       |
                       v
                 Shipping consumer
                   correlationId = corr-8f31
~~~

When searching logs by corr-8f31, operators can view the steps belonging to the same workflow even though they occurred across multiple components. A correlation ID aids investigation and reconciliation; it does not by itself guarantee successful event delivery, replace transactions, or prevent duplicate processing.

## 2. Distinguishing correlation ID from other identifiers

Do not use a single ID for every purpose. The following identifiers have different scopes and lifecycles:

| Identifier | Scope | Used for |
|---|---|---|
| correlationId | A single request or business flow | Correlating logs/events belonging to the same flow |
| traceId | A distributed trace | Grouping spans recorded by the tracing system |
| spanId | One operation/span within a trace | Identifying a specific step in a trace |
| eventId | One specific event | Identifying an event and deduplicating |
| causationId | The event/command that caused the current event | Tracing direct causal relationships |
| sagaId | A long-running saga process | Locating the state and steps of a saga |
| aggregateId | A business object | Grouping changes to the same aggregate |
| requestId | One HTTP or RPC call | Identifying a request at a boundary |

For example, an order may have:

- a shared correlationId for the checkout flow.
- a sagaId for the fulfillment process.
- orderId as the aggregateId.
- separate eventIds for OrderPlaced and PaymentAuthorized.
- a causationId on PaymentAuthorized pointing to the command or event that triggered the payment action.
- a traceId that may span a segment of distributed execution; a long-running background job may start a new trace while retaining the business correlationId.

A correlation ID often outlives a single trace. A business flow may consist of multiple requests, scheduled jobs, or messages arriving at different times. Trace IDs should not be used in place of correlation IDs when you need to correlate an entire long-lived business lifecycle.

A correlation ID is also not an idempotency key. An event ID or a dedicated idempotency key is what is used to prevent duplicate side effects.

## 3. Correlation ID lifecycle rules

Before implementing, agree on these rules:

- Generate a correlation ID at the first boundary if the request does not already carry a valid ID.
- If a request arrives from a trusted gateway or internal service, you may accept an already-validated ID according to a shared convention.
- Keep the correlation ID unchanged when an event is passed to another module or retried.
- When an event produces a new event within the same business flow, the new event keeps the correlation ID and sets causationId to the ID of the event/command that caused it.
- An independent business flow started by a scheduler or batch job must generate a new correlation ID.
- Do not generate a new correlation ID each time a listener retries or a broker redelivers the same event.

A metadata convention might include:

~~~java
public record EventMetadata(
        UUID eventId,
        String correlationId,
        String causationId
) {}

public record OrderPlaced(
        EventMetadata metadata,
        UUID orderId,
        Instant occurredAt
) {}
~~~

eventId identifies the current event; correlationId links the entire flow; causationId records the immediate cause. If there is no parent event/command, causationId may be left blank according to the agreed schema.

Use consistent field names and casing across JSON payloads, message headers, and logs. For instance, choose correlationId in Java/JSON and correlation-id in AMQP/Kafka headers.

## 4. Generating correlation IDs at the HTTP boundary

For HTTP APIs, a filter is the right place to establish the correlation ID before controllers and services emit logs. You can accept the X-Correlation-ID header from a gateway or generate a new UUID if the header is missing or invalid.

Do not accept arbitrary strings from a request and place them directly into logs. Enforce length and character-set limits to prevent log injection, oversized values, or values that are hard to query.

Example using OncePerRequestFilter and SLF4J MDC:

~~~java
@Component
class CorrelationIdFilter extends OncePerRequestFilter {

    static final String HEADER = "X-Correlation-ID";
    static final String ATTRIBUTE = "correlationId";

    private static final Pattern SAFE_ID =
            Pattern.compile("[A-Za-z0-9._:-]{1,128}");

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain
    ) throws ServletException, IOException {

        String candidate = request.getHeader(HEADER);
        String correlationId = isValid(candidate)
                ? candidate
                : UUID.randomUUID().toString();

        String previous = MDC.get(ATTRIBUTE);
        MDC.put(ATTRIBUTE, correlationId);
        request.setAttribute(ATTRIBUTE, correlationId);
        response.setHeader(HEADER, correlationId);

        try {
            chain.doFilter(request, response);
        } finally {
            restoreMdc(ATTRIBUTE, previous);
        }
    }

    private boolean isValid(String value) {
        return value != null && SAFE_ID.matcher(value).matches();
    }

    private void restoreMdc(String key, String previous) {
        if (previous == null) {
            MDC.remove(key);
        } else {
            MDC.put(key, previous);
        }
    }
}
~~~

This example illustrates the mechanism. In a real application, place the filter at the right position in the filter chain so all necessary logs have the correlation ID. If the system only trusts headers from a gateway, specify which gateway is permitted to send the header and strip headers set directly by external clients before the gateway attaches a trusted ID.

You can return the correlation ID in a response header so clients can provide it when reporting errors. Do not use this ID as proof of authentication or authorization; knowing a correlation ID must never grant access to logs or business data.

If a request header is malformed, generate a new ID and optionally record a metric counting rejected headers. Avoid logging the invalid value verbatim because it could contain unsafe data.

## 5. Including correlation IDs in application events

MDC is only logging context on the current thread. It is not a data contract and does not automatically travel with an event when a listener runs asynchronously or another process receives a message.

Therefore, events must carry the correlation ID explicitly in metadata or an envelope. Metadata can be passed into a command at the application boundary and forwarded when publishing:

~~~java
public record PlaceOrderCommand(
        UUID customerId,
        List<OrderLine> lines,
        String correlationId,
        String causationId
) {}

@Service
@RequiredArgsConstructor
class PlaceOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    @Transactional
    public UUID place(PlaceOrderCommand command) {
        Order order = Order.place(
                command.customerId(),
                command.lines()
        );

        orders.save(order);

        EventMetadata metadata = new EventMetadata(
                UUID.randomUUID(),
                command.correlationId(),
                command.causationId()
        );

        events.publishEvent(new OrderPlaced(
                metadata,
                order.getId(),
                clock.instant()
        ));

        return order.getId();
    }
}
~~~

In this example, the correlation ID is passed explicitly through the command. For other entry points such as scheduled jobs, consumers, or batch processes, the corresponding boundary must generate or extract the correlation ID and pass it into the application service.

Do not make the domain model depend on MDC or read ThreadLocal directly. Domain/application events need explicit metadata so they can be serialized, stored, replayed, and tested independently of the logging framework.

## 6. Setting correlation ID in MDC during listener execution

SLF4J's MDC (Mapped Diagnostic Context) lets you attach contextual values so the logging framework automatically includes them in every log record. Appenders can output correlationId into JSON logs or text patterns.

With asynchronous listeners, do not assume MDC from the publishing thread will be present on the listener thread. Set the context from event metadata at the start of processing and restore the previous value in finally:

~~~java
@Component
@RequiredArgsConstructor
class InventoryListener {

    private final InventoryService inventory;

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        String correlationId =
                event.metadata().correlationId();

        String previous = MDC.get("correlationId");
        if (correlationId == null) {
            MDC.remove("correlationId");
        } else {
            MDC.put("correlationId", correlationId);
        }

        try {
            log.info(
                    "Processing OrderPlaced for orderId={}",
                    event.orderId()
            );

            inventory.reserveFor(event.orderId());
        } finally {
            if (previous == null) {
                MDC.remove("correlationId");
            } else {
                MDC.put("correlationId", previous);
            }
        }
    }
}
~~~

Setting/restoring MDC can be wrapped into a shared helper in an infrastructure module. The helper must always restore the previous context, even when the listener throws an exception. Do not only call MDC.put and forget to remove it; thread pools reuse threads, so stale values can leak into the next event.

MDC serves logging. If you need to pass correlation IDs across layers, prefer passing explicit metadata or using a managed context abstraction; do not treat MDC as the sole source of business data.

## 7. Propagating context across executors and asynchronous tasks

Thread pools routinely reuse threads. The thread creating a task and the thread executing it may differ; ThreadLocal/MDC is not automatically copied between them.

If a task only needs MDC for logging, you can use a TaskDecorator to capture context on submission and restore the worker's context after execution:

~~~java
@Bean
TaskDecorator mdcTaskDecorator() {
    return task -> {
        Map<String, String> callerContext =
                MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previousContext =
                    MDC.getCopyOfContextMap();

            try {
                if (callerContext == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(callerContext);
                }

                task.run();
            } finally {
                if (previousContext == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previousContext);
                }
            }
        };
    };
}
~~~

Attach the decorator to the executor actually used by listeners or @Async. A TaskDecorator has no effect if a different executor bean is selected.

For tracing and observation context, prefer the Micrometer/Spring context propagation mechanism supported by your application version. The MDC decorator above only copies the logging map; it does not replace propagation of trace context, security context, or transaction context.

With Reactor/WebFlux, tasks can switch threads during a reactive pipeline. Do not rely on ThreadLocal MDC as the sole context; use Reactor Context and appropriate context propagation/tracing integration. Regardless of the asynchronous model, events or messages still need to carry a durable correlation ID so recovery works after a restart.

## 8. Distinguishing correlation ID from distributed tracing

Distributed tracing records the path of an operation as a trace consisting of multiple spans. Micrometer Tracing or OpenTelemetry can create and propagate trace context across HTTP, messaging, and instrumented clients.

Correlation ID and trace ID complement each other:

- correlationId links a business flow according to the application's convention.
- traceId links spans within a technical trace.
- spanId identifies a specific operation.
- causationId captures causal relationships at the event/command level.

A saga lasting many hours may span multiple separate traces. The business correlation ID stays constant to find the entire saga; tracing can start a new trace for each execution segment and use span links if the instrumentation supports connecting related traces.

Do not generate or overwrite traceId with correlationId. Do not manually put traceId into the traceparent header if Micrometer/OpenTelemetry already manages W3C Trace Context. Let tracing instrumentation create spans and inject/extract trace context.

For lookup purposes, logs can contain both correlationId and traceId. Operators use correlationId to find the whole business flow, then use traceId to open the detailed trace for a specific processing segment.

## 9. Propagating correlation ID across message brokers

When events are externalized to RabbitMQ, Kafka, or another broker, the correlation ID must travel with the message. Do not rely on the relay's MDC because the relay may run in a separate thread or process.

### 9.1. RabbitMQ / Spring AMQP

Spring AMQP provides message properties to carry correlation IDs and message IDs:

~~~java
rabbitTemplate.convertAndSend(
        "business.events",
        "order.placed",
        integrationEvent,
        message -> {
            MessageProperties properties =
                    message.getMessageProperties();

            properties.setMessageId(
                    integrationEvent.eventId().toString()
            );
            properties.setCorrelationId(
                    integrationEvent.correlationId()
            );
            properties.setHeader(
                    "causationId",
                    integrationEvent.causationId()
            );

            return message;
        }
);
~~~

On the consumer side, read the correlation ID from message metadata or envelope, verify that both sources are consistent with the contract, and place the ID into MDC for the duration of processing. If payload and header conflict, record a contract error and apply a clear policy; do not arbitrarily pick one value without a convention.

### 9.2. Kafka headers

With Kafka, the producer can place the correlation ID in record headers:

~~~java
ProducerRecord<String, OrderPlacedIntegrationV1> record =
        new ProducerRecord<>(
                "order-events",
                event.orderId().toString(),
                event
        );

record.headers().add(
        "correlation-id",
        event.correlationId().getBytes(StandardCharsets.UTF_8)
);

record.headers().add(
        "event-id",
        event.eventId().toString().getBytes(StandardCharsets.UTF_8)
);

kafkaTemplate.send(record);
~~~

The consumer reads the header, validates the format, and sets up the logging context. If using Spring Kafka, you can write an interceptor or listener adapter to standardize context extraction instead of duplicating logic in every listener.

### 9.3. Trace context headers

Correlation ID is application metadata. Trace context such as traceparent and tracestate follows the W3C standard and is typically injected/extracted automatically by tracing instrumentation. Keep these two header groups separate and do not use correlation-id as a substitute for traceparent.

## 10. Keeping IDs consistent during retries, replays, and compensation

Certain rules must be maintained so logs are not fragmented into multiple artificial flows:

| Scenario | correlationId | eventId | causationId |
|---|---|---|---|
| Retry of the same event | Keep unchanged | Keep unchanged | Keep unchanged |
| Broker redelivers message | Keep unchanged | Keep unchanged | Keep unchanged |
| New event created by current event | Keep unchanged within same workflow | Generate new | ID of the causing event/command |
| Saga emits compensation | Keep saga correlation | New ID for compensation event/command | ID of failed step or compensation request |
| Independent scheduled job | Generate new | New ID for each event | May be empty or use job execution ID |
| Historical replay | Follow original correlation or separate replay correlation per policy | Keep original event ID if replaying the same event | Keep original causal link; record separate replayId |

Replay needs a clearly defined purpose. If a replay simply redelivers the same event, keep the original eventId and correlationId so deduplication works properly. If it creates an independent recovery run, you can add a new replayId or recoveryRunId to distinguish the operational run while retaining originalCorrelationId to trace back to the original flow. Do not overwrite the original eventId.

A compensation event is a new event because it describes a new outcome or action. It uses the saga's correlationId and a causationId pointing to the step that led to the compensation.

## 11. Structured logging

Correlation IDs are most useful when logs are structured and use consistent fields. A JSON log entry might look like this:

~~~json
{
  "timestamp": "2026-11-25T14:10:15.123Z",
  "level": "INFO",
  "service": "inventory-service",
  "logger": "InventoryListener",
  "message": "Inventory reservation completed",
  "correlationId": "corr-8f31",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "eventId": "evt-102",
  "causationId": "evt-101",
  "sagaId": "saga-77",
  "aggregateId": "order-42"
}
~~~

Fields should follow consistent naming conventions across services. Do not place the correlation ID only inside message text like "Handling corr-8f31"; emit it as a dedicated field so the log platform can filter and aggregate on it.

For example, with a Logback text pattern, you can include MDC keys:

~~~text
%date %-5level [%thread] correlationId=%X{correlationId} traceId=%X{traceId} %logger - %msg%n
~~~

If using a JSON encoder, configure the encoder to include the MDC map as JSON fields. There is no need to repeat the correlation ID in every message text if it already has its own field.

## 12. Security and privacy

A correlation ID is usually not a secret, yet it is still input data that can be abused if accepted indiscriminately.

Principles:

- Restrict length and character set.
- Disallow CR/LF or control characters that could forge log lines.
- Do not use correlation IDs for authentication, authorization, or log access control.
- Do not embed email addresses, phone numbers, tokens, or personal data inside IDs.
- Do not log entire headers or sensitive payloads when debugging.
- Define which boundaries are permitted to supply trusted IDs.
- If exposing it in public response headers, do not reveal internal details through the ID format.

Client-supplied correlation IDs can be intentionally repeated to complicate investigations or group logs from unrelated requests. A gateway can replace external IDs with system-generated IDs and store the original ID in a separate sanitized field if cross-referencing is truly required.

Do not use correlation IDs as Prometheus metric labels or in high-cardinality time-series metrics. Use IDs in logs/traces; metrics should only use bounded-cardinality labels such as service, eventType, outcome, or consumer.

## 13. Testing correlation context

Tests should verify that IDs are generated properly, propagated accurately, and cleaned up after processing.

| Scenario | What to verify |
|---|---|
| HTTP request without header | Filter generates a new ID and returns it in the response header |
| HTTP request with valid ID | ID is preserved according to trust policy |
| Header contains control characters or is too long | ID is rejected and a new ID is generated |
| Request ends normally or with exception | MDC is restored/cleaned up |
| Event is published | Correlation ID is present in event metadata |
| Asynchronous listener | Listener logs contain the event's correlation ID |
| Two tasks run on the same thread pool | Previous task's context does not leak into the next task |
| AMQP/Kafka publish | Message headers contain correlation ID and event ID |
| Consumer receives message | Header is extracted and placed into log context |
| Retry/redelivery | correlationId and eventId stay unchanged |
| Child/compensation event | correlationId stays unchanged, new eventId and accurate causationId |
| Independent scheduled job | Generates a new correlation ID |
| Reactive pipeline | Context propagates via Reactor Context/tracing integration |

TaskDecorator tests should verify both directions: the task receives the right MDC snapshot, and the worker thread has its prior context restored after the task ends, even when the task throws an exception.

For broker integration tests, verify actual message headers instead of only mocking the send method. For async listeners, use Awaitility or a latch with a timeout instead of fixed sleeps.

## 14. Diagnosing an event flow with correlation ID

When a business request fails, the investigation workflow can follow these steps:

1. Obtain the correlation ID from the response header, API gateway logs, or information provided by the user.
2. Search all logs by correlationId in the log platform.
3. Identify the related eventId, sagaId, and aggregateId.
4. Use traceId to open the distributed trace of the processing segment showing latency or exceptions.
5. Search for incomplete publications, outbox records, or DLQ messages using eventId.
6. Check causationId to determine which event/command produced the failing step.
7. Inspect business state before retrying or replaying.
8. Record the resolution outcome and correlation ID in the incident/ticket.

Correlation IDs help link logs, but they do not guarantee every system emits logs. If an adapter fails to forward metadata or a listener fails to set MDC, the log trail breaks. Therefore, monitor metrics for the percentage of logs/events carrying a correlation ID and test critical boundaries.

When searching by correlation ID, account for log retention and archival windows. A multi-day saga may exceed hot log retention; store audit/event metadata in durable storage if the business requires long-term traceability.

## 15. Common mistakes

**Using traceId as correlationId for everything.** A long workflow can span multiple traces. Keep a stable business correlation ID and use trace IDs for individual distributed traces.

**Putting the ID only in MDC.** MDC does not automatically cross threads, brokers, or processes. Include the correlation ID in event/message metadata.

**Failing to clean up MDC.** Thread pools reuse threads, which can cause a subsequent request's logs to carry the previous request's ID. Always restore in finally.

**Generating a new ID on retry.** Logs fragment into multiple flows and deduplication/reconciliation becomes harder. Retrying the same event must preserve event ID and correlation ID.

**Using correlation ID as event ID.** One workflow has multiple events; each event needs its own eventId.

**Omitting causation ID.** Correlation ID shows steps are in the same flow, but not which step caused which. Use causationId to record direct causal links.

**Trusting every external header value.** Invalid headers can enable log injection or impede investigation. Validate, limit length, and enforce trust boundaries.

**Putting IDs into metric labels.** Every request creates a new value, causing unbounded cardinality growth. Use IDs in logs/traces and bounded-value labels for metrics.

**Creating one trace across a long-running process by manually overwriting traceparent.** Let tracing instrumentation manage trace context and use correlationId for business correlation.

## 16. Workflow for implementing correlation IDs

When adding correlation IDs to a Spring Modulith flow, you can follow this order:

1. Choose consistent field/header names and ID generation rules.
2. Generate or validate IDs at HTTP, message, or scheduler boundaries.
3. Pass IDs explicitly into command/event metadata.
4. Set MDC in every listener/consumer and restore context in finally.
5. Configure executor/context propagation for asynchronous tasks.
6. Propagate IDs in AMQP/Kafka headers when externalizing events.
7. Enable structured logging with correlationId, eventId, causationId, and traceId.
8. Keep IDs stable across retries/redeliveries; generate new eventIds for new events.
9. Test propagation, cleanup, duplicates, and context leakage.
10. Create log dashboards/queries and an investigation runbook by correlationId.

In Spring Modulith, a correlation ID is business-flow metadata traveling with application events, while MDC is simply the mechanism for placing that metadata into the current thread's logs. When stable IDs, explicit event metadata, proper context propagation, and structured logging are combined, modules and consumers can be traced end to end without confusing correlation with tracing, idempotency, or aggregate identifiers.
