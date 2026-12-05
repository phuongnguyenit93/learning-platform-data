# Propagation Across Message or Event Boundaries

## 1. Why Must Trace Context Travel with Messages?

In a Spring Boot application using **Spring Modulith**, application modules can collaborate through API calls or domain events. For example, the `ordering` module publishes `OrderPlaced`; the `notification` module receives the event to send an email; and the `reporting` module updates statistical data. When all processing executes within the same call stack, tracing can usually maintain parent/child relationships between spans.

When work crosses an **execution boundary**, the situation changes:

- A listener runs on a different executor thread.
- An event is sent through Kafka, RabbitMQ, or another broker.
- A message is processed by a consumer in another process.
- An event is externalized, retried, or reprocessed after an application restart.

A new thread does not automatically inherit the old thread's `ThreadLocal`; another process cannot read the sending process's memory either. If trace context is not propagated, the consumer may still process the message, yet its span will start an independent trace or lack any link to the original trace.

**Propagation** is the act of carrying trace context across that boundary. Across a message boundary, trace context is typically **injected into message headers** on the producer side and **extracted from headers** on the consumer side. For asynchronous in-process events, context may need to be captured/restored across executor threads. These two mechanisms are related but not identical.

This lesson belongs to the **Micrometer tracing** chapter of `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY`. The module's goal is to document application module boundaries and observe interactions while a Spring Boot system runs, including the module graph, Actuator, event metrics, tracing, and context propagation.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish thread propagation from propagation across message/process boundaries.
2. Describe the roles of Micrometer Tracing `Propagator`, trace context, and message headers.
3. Explain W3C Trace Context with `traceparent`, `tracestate`, and baggage.
4. Understand producer spans, consumer spans, and the trace relationships between them.
5. Choose automatic messaging framework integration or manual inject/extract when genuinely required.
6. Apply context propagation to Spring Modulith application events and asynchronous listeners.
7. Distinguish trace continuity from the Event Publication Registry, retries, delivery guarantees, and idempotency.
8. Verify end-to-end and diagnose cases where messages are processed but traces break.

## 2. Two Different Boundary Types to Handle

Before configuring anything, identify which boundary the work crosses.

| Boundary | Examples | Appropriate Propagation Approach |
| --- | --- | --- |
| **In-process thread boundary** | `@ApplicationModuleListener`, `@Async`, `Executor`. | Capture/restore Micrometer context across the executor, e.g., `ContextPropagatingTaskDecorator`. |
| **In-process message boundary** | Internal queue or message abstraction with producer/consumer. | Attach context to carrier/headers per messaging instrumentation; do not rely solely on `ThreadLocal`. |
| **Process/service boundary** | Kafka, RabbitMQ, HTTP, cloud queues. | Inject trace context into headers on the sender and extract on the receiver via propagator/instrumentation. |
| **Later retry or replay** | A publication reprocessed after an error or restart. | May be a fresh execution; use business correlation IDs to link history rather than assuming the original trace is still active. |

~~~mermaid
flowchart TB
    A["Application event / message published"]
    B{"Execution boundary?"}
    C["Same process, different thread"]
    D["Message / process boundary"]
    E["Capture / restore context<br/>TaskDecorator / executor"]
    F["Inject trace context<br/>message headers"]
    G["Restore current context<br/>on worker thread"]
    H["Extract context<br/>at consumer"]
    I["Create consumer span"]
    A --> B
    B --> C --> E --> G --> I
    B --> D --> F --> H --> I
~~~

Do not use `ContextPropagatingTaskDecorator` as the sole solution for Kafka or RabbitMQ: a decorator only wraps tasks inside the same process and does not write `traceparent` into messages. Conversely, simply adding message headers does not solve an internal executor that lacks propagation configuration.

## 3. What Does Trace Context Contain?

A trace is built from spans. Each span has its own identifier and can link to a parent span. To continue a trace across a boundary, the producer transfers enough context for the consumer to know which trace is being continued.

| Element | Meaning |
| --- | --- |
| **Trace ID** | Shared identifier of a trace; related spans can share the same trace ID. |
| **Span ID** | Identifier of a specific span, e.g., the producer span. |
| **Parent span ID** | Parent/child linkage information used to construct the span tree. |
| **Trace flags** | Context flags, typically including the sampled state. |
| **Trace state** | Additional vendor/tracing-system information if used. |
| **Baggage** | Key/value pairs intentionally propagated across hops; not authentication data. |

### 3.1. W3C Trace Context

W3C Trace Context defines standard HTTP headers:

- **`traceparent`:** carries version, trace ID, parent ID, and trace flags.
- **`tracestate`:** carries optional vendor-specific information.

Illustrative example:

~~~http
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendor=value
~~~

The values above illustrate structure only, not a real request's trace ID. `traceparent` lets the consumer continue the right trace and know which span is the parent per the propagated context. `tracestate` can be preserved or updated according to the tracing implementation's rules.

### 3.2. How Does Baggage Differ from Trace Context?

**Trace context** is the metadata needed to link spans. **Baggage** is application data meant to be forwarded across hops, such as an approved classification. Do not put every request attribute into baggage.

| Data | Should It Be Propagated? | Reason |
| --- | --- | --- |
| Trace ID / parent ID / flags | Yes, via propagator. | Required for trace relationships. |
| Approved baggage key | Possibly. | Useful when multiple services need a small, stable contextual value. |
| `orderId` | Consider carefully; typically a correlation field/log or span attribute. | High cardinality; do not turn it into baggage automatically. |
| Email, phone number, token, payment details | Do not propagate via baggage by default. | Privacy and security risks. |
| Role/tenant used for authorization | Never use trace headers as an authorization source. | Trace context is not an authentication/authorization mechanism. |

Trace headers may originate from external clients or messages and must be treated as untrusted input. Never use `traceparent`, baggage, or `tracestate` to make access-control, tenant-isolation, or message-authentication decisions.

## 4. Micrometer Tracing `Propagator`

Micrometer Tracing defines the `Propagator` abstraction to transmit trace context without forcing business code to depend directly on Brave or OpenTelemetry.

Two main operations:

| Operation | Side | Purpose |
| --- | --- | --- |
| `inject(...)` | Producer/sender | Writes the current span's context into a carrier, e.g., message headers. |
| `extract(...)` | Consumer/receiver | Reads context from the carrier to create spans linked to the propagated trace. |

A carrier can be a map, HTTP request/response, Kafka headers, or a broker-specific type. The propagator does not need to understand the message's business payload; it only interacts with the carrier and the supplied getter/setter.

### 4.1. Producer Flow

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant T as Tracer
    participant PR as Propagator
    participant H as Message headers
    participant B as Broker
    P->>T: create producer span
    T-->>P: span context
    P->>PR: inject(context, carrier, setter)
    PR->>H: write traceparent / tracestate
    P->>B: send message + headers
~~~

The producer span describes the message send operation. The injected context is typically the context of the active producer span, so the consumer-side span links to that exact send step.

### 4.2. Consumer Flow

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant H as Message headers
    participant PR as Propagator
    participant T as Tracer
    participant C as Consumer
    B->>C: receive message
    C->>PR: extract(carrier, getter)
    PR-->>C: span builder / extracted context
    C->>T: create consumer span from context
    T-->>C: consumer span
    C->>C: run business logic inside scope
    C->>T: end span
~~~

The consumer does not trust an incoming trace ID to perform security-sensitive actions. It only uses the extracted context to link telemetry; message authentication must rely on broker mechanisms, signatures, or an appropriate identity system.

## 5. Inject/Extract Example with a Map Carrier

When a messaging framework lacks matching instrumentation or you need to integrate a custom transport, you can use `Propagator` with a simple carrier. The example below focuses on the **API mechanics**; actual send/receive logic must use Kafka, RabbitMQ, or your messaging client.

### 5.1. Producer: Injecting Context into Headers

~~~java
package com.example.shop.messaging;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import io.micrometer.tracing.propagation.Propagator;
import java.util.HashMap;
import java.util.Map;
import org.springframework.stereotype.Component;

@Component
class MessageTraceHeaders {

    private final Tracer tracer;
    private final Propagator propagator;

    MessageTraceHeaders(Tracer tracer, Propagator propagator) {
        this.tracer = tracer;
        this.propagator = propagator;
    }

    Map<String, String> createHeaders() {
        Map<String, String> headers = new HashMap<>();
        Span current = tracer.currentSpan();

        if (current != null) {
            propagator.inject(
                current.context(),
                headers,
                (carrier, key, value) -> carrier.put(key, value)
            );
        }

        return headers;
    }
}
~~~

Points to note:

1. `Tracer.currentSpan()` may return `null` when no span is active.
2. Inject only when a valid context exists; messages can still be sent without an active trace.
3. A `Map` carrier is just an illustration. For Kafka, convert key/value pairs into Kafka headers via the broker API; for RabbitMQ, use message properties/headers.
4. Never assemble a `traceparent` header by concatenating trace ID strings yourself. The propagator handles formatting and injection according to the configured propagation type.

In a real application, producer instrumentation usually creates a producer span first, opens a scope for that span, and then calls `createHeaders()` when sending the message. That way, the injected context represents the send operation rather than just an arbitrary HTTP context.

### 5.2. Consumer: Extracting and Creating a Span

~~~java
package com.example.shop.messaging;

import io.micrometer.tracing.Span;
import io.micrometer.tracing.Tracer;
import io.micrometer.tracing.propagation.Propagator;
import java.util.Map;
import org.springframework.stereotype.Component;

@Component
class MessageTraceConsumer {

    private final Tracer tracer;
    private final Propagator propagator;

    MessageTraceConsumer(Tracer tracer, Propagator propagator) {
        this.tracer = tracer;
        this.propagator = propagator;
    }

    void consume(Map<String, String> headers, Runnable businessWork) {
        Span.Builder extracted = propagator.extract(headers, Map::get);
        Span consumerSpan = tracer.nextSpan(extracted)
            .name("orders.consume")
            .start();

        try (Tracer.SpanInScope scope = tracer.withSpan(consumerSpan)) {
            businessWork.run();
        }
        catch (RuntimeException ex) {
            consumerSpan.error(ex);
            throw ex;
        }
        finally {
            consumerSpan.end();
        }
    }
}
~~~

This example demonstrates extraction and scoping. In a real application, check how your configured tracer/bridge handles span creation when extracted context is missing or invalid, and pick an appropriate error-handling policy. Never catch and swallow all exceptions, as that could cause the broker to mark a message as successfully processed despite a business failure.

**Important:** This is a low-level integration example. If Spring Kafka, Spring AMQP, or another framework already creates producer/consumer observations and injects/extracts headers automatically, do not run this manual snippet alongside it. Doing both can create duplicate spans or double-propagate headers.

## 6. Prefer Messaging Framework Instrumentation

For mainstream transports, the first choice should be the observation/tracing support built into the framework. The framework knows how to create producer/consumer observations, work with the broker's header API, and link contexts for supported versions.

### 6.1. Spring Kafka

Modern versions of Spring Kafka support Micrometer Observation for producers and listener containers. When observation is enabled, instrumentation can create spans for send/receive operations and propagate trace context over Kafka headers when tracing is configured.

Conceptual configuration example for Spring Kafka 3.x:

~~~java
@Configuration
class KafkaObservationConfiguration {

    @Bean
    KafkaTemplate<String, OrderPlaced> kafkaTemplate(
            ProducerFactory<String, OrderPlaced> producerFactory) {
        KafkaTemplate<String, OrderPlaced> template =
            new KafkaTemplate<>(producerFactory);
        template.setObservationEnabled(true);
        return template;
    }

    @Bean
    ConcurrentKafkaListenerContainerFactory<String, OrderPlaced>
            kafkaListenerContainerFactory(
                ConsumerFactory<String, OrderPlaced> consumerFactory) {
        var factory =
            new ConcurrentKafkaListenerContainerFactory<String, OrderPlaced>();
        factory.setConsumerFactory(consumerFactory);
        factory.getContainerProperties().setObservationEnabled(true);
        return factory;
    }
}
~~~

This configures only the observation aspect, not the full Kafka setup: brokers, serializers/deserializers, group IDs, and error handlers still need application-specific configuration. Verify API names and defaults against your exact Spring Kafka version. On older versions/frameworks, observation may not be supported or may be configured differently.

After enabling it, verify:

- Is a producer span created when sending a message?
- Do trace headers appear on the sent message?
- Does the consumer span link to the producer context?
- Are consumer errors recorded and handled according to retry/DLQ policy?

Do not add `traceparent` manually if Kafka instrumentation already handles propagation.

### 6.2. Spring AMQP / RabbitMQ

Spring AMQP also supports Micrometer Observation for template operations and listener containers in matching versions. When enabled, `RabbitTemplate` and listener containers can create send/receive observations. Consult the documentation for your exact Spring AMQP version for properties to enable observation, listener factory configuration, and required tracing dependencies.

Just like Kafka, **the framework must be able to observe both producer and consumer**. If you instrument only the producer while the consumer listener is uninstrumented, the trace can stop at the broker. If the consumer runs in a separate service, context must be sent via message headers and extracted in that service.

### 6.3. Why Avoid Manual Propagation When the Framework Already Handles It?

- Avoid creating two producer spans for a single send.
- Avoid injecting headers twice or overwriting context improperly.
- Respect framework conventions around batching, retries, and consumer records.
- Reduce code coupled to internal broker header structures.
- Simplify upgrading alongside framework and Micrometer releases.

Write custom `Propagator` adapters only when a transport lacks instrumentation, the framework does not cover your case, or there is a verified special integration requirement.

## 7. Spring Modulith Application Events: In-Process vs. Over a Broker

Not every application event passes through a message broker. Distinguish the two situations.

### 7.1. In-Process Events

Suppose `ordering` publishes `OrderPlaced` and `notification` uses `@ApplicationModuleListener`. This is an application event inside the same Spring application:

~~~java
package com.example.shop.notification;

import com.example.shop.ordering.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Handle notification.
    }
}
~~~

`@ApplicationModuleListener` is a shortcut for an asynchronous listener running after transaction commit and in a new transaction under Spring Modulith semantics. It **does not automatically turn an internal event into a message crossing a broker**.

When the listener switches to another executor thread, context must cross the thread boundary. For a custom-configured executor, you can use:

~~~java
executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
~~~

and ensure Micrometer Context Propagation is on the classpath, the listener actually uses that executor, and async processing is enabled in configuration. This captures/restores context within the same process; it does not inject `traceparent` into a non-existent message.

### 7.2. Events Externalized Over a Broker

If an event is forwarded to a messaging system, producer and consumer become the two ends of a message boundary. You then need adapter/broker instrumentation or a `Propagator` injecting/extracting trace context into headers.

~~~mermaid
flowchart LR
    subgraph AppA["Application A"]
        O["ordering"]
        P["Event publisher"]
        S["Messaging producer"]
        O --> P --> S
    end
    H["Broker headers<br/>traceparent / tracestate"]
    subgraph AppB["Application B"]
        R["Messaging consumer"]
        N["notification"]
        R --> N
    end
    S --> H --> R
~~~

Spring Modulith provides mechanisms to support event externalization via corresponding integrations. Configuring externalization, transactions, and the publication registry belongs to the messaging/event architecture; **trace propagation does not configure externalization by itself**. Clearly identify which adapter publishes and which consumer receives the event, then verify propagation on both ends.

### 7.3. Event Publication Registry and Trace Context Are Two Separate Concerns

The Event Publication Registry tracks publication status to transactional listeners and supports retrying incomplete publications as configured. The registry addresses **reliability/visibility of event processing**.

Trace context connects **spans belonging to an execution flow**. If a publication is retried after a restart, the new execution may occur when the original trace is no longer active. Do not assume a retry must carry the original HTTP request's parent span.

Keep a stable business correlation ID (such as `orderId`) in the payload or approved log metadata to locate related attempts. This correlation ID is distinct from a trace ID and does not replace standard trace context.

## 8. W3C Propagation and Spring Boot Configuration

### 8.1. Choosing a Propagation Format

Micrometer Tracing can use propagation types supported by the bridge, commonly W3C Trace Context and B3. W3C uses `traceparent`/`tracestate`; B3 has its own header format. Services in the same flow must align or configure compatible translation.

Example Spring Boot configuration for W3C (verify properties for your specific Boot line):

~~~yaml
management:
  tracing:
    propagation:
      type: w3c
    sampling:
      probability: 1.0
~~~

A sampling value of `1.0` fits small dev/test environments. Production should select sampling based on traffic and cost. If services use different propagation types without translation support, the consumer may fail to extract the parent context.

### 8.2. Declare Baggage Only with Clear Purpose

Example where an application needs to forward an approved classification:

~~~yaml
management:
  tracing:
    baggage:
      remote-fields:
        - tenant-tier
      correlation:
        fields:
          - tenant-tier
~~~

These are illustrative properties from Spring Boot tracing configuration; verify names and support for your version. Baggage remote fields can be placed in headers to travel across hops; correlation fields can be populated into MDC/log context if logging integration supports it.

Do not add `tenant-id`, user IDs, or sensitive data by default. If propagating tenant context is required, evaluate your threat model, access controls, masking, and storage policies. Baggage is telemetry metadata, not proof that a user is authenticated for that tenant.

### 8.3. Do Not Copy Entire Request Contexts into Messages

Message payloads should carry the business data needed by the consumer. Trace headers should carry tracing data. Baggage carries only permitted values. Avoid copying all HTTP headers into messages, as that can leak:

- Authorization tokens or cookies.
- Personal information.
- Internal headers meaningless to the consumer.
- High-cardinality or oversized data.

Keeping boundaries clean keeps messages lean, reduces leak risks, and avoids confusing telemetry metadata with business contracts.

## 9. Batching, Fan-Out, and Retries: Not Always a Simple Tree

### 9.1. Fan-Out of One Event into Multiple Messages

A producer can emit an event to multiple consumers. Each consumer can have its own span linked to the producer context. This creates multiple telemetry branches:

~~~mermaid
flowchart TB
    P["Producer span: OrderPlaced"]
    A["Consumer span: email"]
    B["Consumer span: inventory projection"]
    C["Consumer span: analytics"]
    P --> A
    P --> B
    P --> C
~~~

The diagram illustrates logical relationships; whether they are represented as parent/child or span links depends on messaging instrumentation and batch/fan-out semantics. Never fabricate parent/child relationships by assigning the same trace ID without valid parent context.

### 9.2. Batch Consumers

A consumer may receive multiple messages in a single poll. A single batch-processing span cannot necessarily have a single parent accurately representing every message. Instrumentation may use span links or batch-specific semantics. Prefer framework and OpenTelemetry/Micrometer integration mechanisms rather than arbitrarily assigning the first message's parent to the entire batch.

### 9.3. Retries and Dead-Letter Queues

Retries can generate multiple executions:

~~~text
Producer trace P-1
  └── Message M

Consumer attempt 1: failed
Consumer attempt 2: failed
Consumer attempt 3: succeeded
~~~

Each attempt can create its own span. If retries occur inside the same process and context is preserved, they can be linked as defined by instrumentation. If retries occur after a restart, from a scheduler, or via DLQ redrive, do not assume the original trace is still active.

Use distinct fields:

| Field | Purpose |
| --- | --- |
| Trace ID / span ID | Links telemetry for a single execution/trace. |
| Message ID | Identifies a single message in the messaging system. |
| Business correlation ID | Links steps or attempts belonging to the same business transaction. |
| Attempt number | Distinguishes processing/retry attempts if recorded by the system. |

Never overload one field for everything. Neither `messageId` nor `orderId` is a trace ID; nor is a trace ID an idempotency key.

## 10. End-to-End Verification

### 10.1. Hands-On Scenario

Build an ordering flow:

1. A client calls an order-creation HTTP endpoint in application A.
2. The `ordering` module saves the order and publishes `OrderPlaced`.
3. An adapter sends the event over a broker.
4. A consumer in application B receives the message.
5. The `notification` module sends a notification or records the result.

In a test environment, configure instrumentation and a tracing backend on both producer and consumer. Send a message with synthetic `messageId` and `orderId` values; do not use real customer data.

### 10.2. Producer-Side Checklist

- Is a producer observation/span created for the publish/send operation?
- Does the propagator inject `traceparent` or the matching propagation header?
- Does the broker adapter serialize and store the headers with the message?
- Is context accidentally overwritten by empty headers or context from another request?
- Is the sampling flag preserved properly?

### 10.3. Consumer-Side Checklist

- Is consumer instrumentation enabled?
- Do headers arrive intact through the broker?
- Does the propagator extract the right format?
- Does the consumer span use the extracted context or a suitable span link?
- If context is absent, does the system start a root/new trace per policy?
- Are exceptions recorded and routed to the appropriate retry/DLQ mechanism?

### 10.4. Checking Message Headers

In dev environments, you can log the **configured propagation header names** and their presence/absence, while avoiding logging arbitrary full headers. Never log authorization tokens, cookies, or sensitive baggage.

W3C messages may carry `traceparent` and `tracestate`; if using B3, header names differ. Do not hard-code checks for `traceparent` when configured for B3. Inspect the field list from the propagation implementation or chosen configuration.

### 10.5. Inspecting the Trace in the Backend

The expected trace may look like:

~~~text
Trace: POST /orders
└── HTTP server span
    └── ordering module-entry span
        └── messaging producer span
            └── messaging consumer span
                └── notification module-entry span
~~~

This is an illustrative shape for one message and one consumer. Exact span names, parent/child structures, or links depend on frameworks, batch semantics, send/receive timing, and how the tracing backend renders them. If the listener executes after commit or retries later, the trace may connect via stored context or appear as a separate execution.

### 10.6. Related Actuator Checks

~~~bash
# Runtime module graph, not trace data.
curl -s http://localhost:8080/actuator/modulith

# Event publication counters.
curl -s http://localhost:8080/actuator/metrics/module.events.published

# Registered meters.
curl -s http://localhost:8080/actuator/metrics
~~~

There is no default Actuator endpoint returning all distributed traces simply because Micrometer Tracing is enabled. Traces are queried in the configured backend. The `module.events.published` counter confirms event publishing is instrumented, not that the consumer succeeded.

## 11. Distinguishing Propagation from Reliability

Propagation ensures **tracing context is transferred**. It does not guarantee at-least-once delivery, exactly-once delivery, or successful processing.

| Aspect | Typically Involved Mechanism | Question Answered |
| --- | --- | --- |
| Trace continuity | Micrometer `Propagator`, W3C/B3 headers, messaging instrumentation. | How do producer and consumer spans relate? |
| Thread context | `ContextPropagatingTaskDecorator`, executor context snapshot. | Is the active observation preserved across thread switches? |
| Event publication tracking | Spring Modulith Event Publication Registry. | Have publications to transactional listeners completed? |
| Delivery/retry | Broker acknowledgements, retry policies, DLQs, durable queues. | How are messages redelivered or retained on failure? |
| Idempotency | Business keys, deduplication stores, transaction design. | Does duplicate processing cause duplicate side effects? |
| Business correlation | `orderId`, `messageId`, governed correlation keys. | Do executions belong to the same business transaction? |

Spring Modulith's Event Publication Registry can track publications and help recover incomplete ones per configuration. However, if a publication is resubmitted after a process restart, you cannot assume the original HTTP request still has an active span. You need a business correlation ID to find related executions.

**Trace continuity is not exactly-once delivery.** Conversely, successful message processing does not prove trace headers were propagated properly.

## 12. Common Pitfalls and Troubleshooting

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Producer has a span, but consumer starts a new trace | Trace header not injected, dropped by message serialization, or consumer failed to extract. | Check producer/consumer instrumentation, carrier, and propagation type. |
| No `traceparent` visible | Using B3 or another format; no active span; instrumentation disabled. | Check propagator configuration and active span; do not assume every system uses W3C. |
| Header exists, but trace ID differs | Header overwritten, consumer starts root span, or framework misses carrier. | Compare headers at producer and consumer; inspect extraction. |
| In-app async listener loses trace | Executor thread did not receive context. | Apply `ContextPropagatingTaskDecorator` to the exact executor. |
| Trace ID exists, consumer span missing | Issue with consumer instrumentation/handler/exporter/sampling. | Inspect consumer span lifecycle and backend. |
| One message produces two producer spans | Manual instrumentation running alongside framework auto-instrumentation. | Choose one instrumentation path and remove duplication. |
| Batch trace shows confusing parent/child links | A batch contains multiple messages and multiple parent contexts. | Rely on framework semantics/span links; do not pick an arbitrary parent. |
| Retry after restart has a different trace | Retry is a fresh execution; original trace already ended. | Use correlation ID/message ID; do not force an expired parent context. |
| Trace headers lost across broker | Adapter drops headers or serializer/filter strips headers. | Inspect broker record properties and adapter header mapping. |
| Baggage too large or leaking data | Propagating excessive request metadata. | Allowlist baggage, cap size, and strip sensitive information. |
| Consumer runs, yet publication remains incomplete | Exception, transaction rollback, or registry not marking completion. | Check transactional listener, registry, and retry policy. |
| Complete trace exists, yet event processed twice | Reliability/idempotency is separate from propagation. | Check acknowledgements, retries, deduplication, and idempotent handlers. |

### Step-by-Step Diagnostic Order

When a consumer fails to join a trace, check sequentially:

1. Did the producer have an active span at send time?
2. Did the messaging framework create a producer observation/span?
3. Did the propagator inject fields into the carrier?
4. Did the broker adapter preserve those headers?
5. Did the consumer receive the headers and use the same propagation format?
6. Did consumer instrumentation extract context before processing?
7. Did sampling/exporter/backend collect the span?
8. If it is solely an in-process event, does the executor have a context decorator?
9. If it is a retry/replay, is this a new execution needing a correlation ID rather than an old parent span?

## 13. Safe Implementation Principles

1. **Prefer auto-instrumentation:** use Micrometer Observation support in Spring Kafka, Spring AMQP, or client frameworks where supported by your version.
2. **Do not inject/extract twice:** avoid duplicate spans or overwriting trace headers when the framework already handles it.
3. **Use a consistent propagation format:** W3C or B3 aligned with system compatibility.
4. **Allowlist baggage:** propagate only purposeful, permitted fields; limit size and sensitivity.
5. **Never use trace context for authorization:** trace headers are telemetry metadata, not identity tokens.
6. **Keep business payloads separate:** message payloads carry domain data; headers carry transport/telemetry context.
7. **Distinguish thread and message boundaries:** `TaskDecorator` does not replace a message propagator.
8. **Design retries/idempotency separately:** tracing does not guarantee delivery or prevent duplicate execution.
9. **Maintain a stable business correlation ID:** use it to link retries/replays after the original trace has ended.
10. **Instrument both producer and consumer:** if one side lacks instrumentation, traces stop at the boundary.

## 14. Hands-On Exercises

### Exercise 1 — Distinguish Two Types of Propagation

Create an `@ApplicationModuleListener` handling an event via an executor inside the same application. Observe traces before and after attaching `ContextPropagatingTaskDecorator`. Explain why message headers are unnecessary when the event stays within the same process.

### Exercise 2 — Inject/Extract with a Mock Carrier

Use `Propagator` and a `Map<String, String>` as a carrier. Create a producer span, inject context into the map, extract on the consumer side, and create a consumer span. Verify the trace IDs are linked. Do not use a map as a production solution when your broker/framework has its own carrier.

### Exercise 3 — Use Spring Kafka Instrumentation

Enable observation on the producer template and listener container in a test environment. Send a message and locate the producer/consumer spans. Confirm trace headers pass through the broker; do not add manual injection if the framework already handles it.

### Exercise 4 — Reproduce Lost Headers

In a test environment, configure the adapter to strip trace headers. Observe the consumer starting a new trace or lacking parent context. Restore header mapping and compare. Never alter production systems for this exercise.

### Exercise 5 — Distinguish Retries from Traces

Have a consumer throw an error and retry. Record `messageId`, business correlation ID, and trace ID for each attempt. Explain why attempts may have different spans/traces while still belonging to the same business transaction.

### Self-Check Questions

**Question 1.** Why is `ThreadLocal` insufficient to propagate trace context over Kafka?

**Answer:** Producer and consumer may run on different threads or processes; thread-local memory does not travel with the message. Context must be injected into headers and extracted at the consumer.

**Question 2.** What do `Propagator.inject(...)` and `extract(...)` do?

**Answer:** `inject` writes span context into a carrier on the sending side; `extract` reads the carrier on the receiving side to build context for the next span.

**Question 3.** Is `traceparent` authentication data?

**Answer:** No. It is a trace-linking header and must never be used to determine identity or access permissions.

**Question 4.** Why does `ContextPropagatingTaskDecorator` not replace `Propagator` for a broker?

**Answer:** The decorator captures/restores context when tasks switch threads within the same process; `Propagator` injects/extracts context across carrier/message boundaries.

**Question 5.** If the Event Publication Registry retries after a restart, must it use the original request's trace ID?

**Answer:** No. It may be a fresh execution after the old trace has finished; use a business correlation ID to link processing attempts.

**Question 6.** If Spring Kafka already has observation enabled and propagates trace headers automatically, should you inject manually as well?

**Answer:** No. Avoid duplicate instrumentation and overwritten headers; handle manually only when the framework does not support your specific case.

## 15. References

- [Micrometer Tracing — Reference](https://docs.micrometer.io/tracing/reference/): `Propagator`, `Tracer`, Brave/OpenTelemetry bridges, and context propagation.
- [Micrometer Tracing — API](https://docs.micrometer.io/tracing/reference/api.html): spans, trace context, scopes, and propagators.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): tracing bridges, propagation, baggage, sampling, and exporters.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): `ObservationRegistry` and propagating context across executors.
- [Spring Kafka — Micrometer Observation](https://docs.spring.io/spring-kafka/reference/kafka/micrometer.html): producer/consumer observations and Kafka configuration.
- [Spring AMQP — Micrometer Observation](https://docs.spring.io/spring-amqp/reference/amqp/receiving-messages/micrometer-observation.html): observing `RabbitTemplate` and listener containers.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): application events, module listeners, and Event Publication Registry.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate` specification.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): injecting/extracting context across service boundaries.

**Key takeaway:** for in-process events switching threads, capture/restore context on the executor; for messages crossing a broker or service boundary, inject trace context into headers on the producer and extract it on the consumer. Prefer framework instrumentation, use W3C/B3 consistently, and allowlist baggage. Trace continuity helps investigate execution flows, while the Event Publication Registry, retries, acknowledgements, and idempotency are what ensure event reliability.
