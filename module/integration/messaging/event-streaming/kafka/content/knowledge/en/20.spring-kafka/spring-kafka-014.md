# Listener Observability, Context Propagation, and Spring Integration Testing

## Lesson Objectives

A Spring Kafka application may receive records successfully yet remain hard to operate if you cannot tell which listener is running, which topics/partitions it owns, how long processing takes, where errors occur, or which services a business request traversed. Observability connects logs, metrics, and distributed tracing to explain listener behavior in real environments.

When processing asynchronously, request context such as trace ID, correlation ID, and tenant metadata must also propagate across Kafka headers or executors. Relying purely on ThreadLocal/MDC risks losing context across thread switches. Integration tests need producers, brokers, and listeners running together to verify serialization, headers, acknowledgments, retries, and real execution flows.

This lesson explains how to configure listener observability with Micrometer Observation, monitor container and consumer metrics, propagate trace/correlation context, write integration tests with Embedded Kafka, and test failure scenarios. Examples use modern Spring Kafka; certain APIs depend on your project's Spring Kafka, Spring Boot, and Micrometer versions.

After this lesson, learners will be able to:

- Monitor listener container lifecycles and partition assignment state.
- Enable Micrometer Observation for listener containers and KafkaTemplate.
- Distinguish metrics, logs, traces, and business correlation IDs.
- Propagate trace context via Kafka headers and across executors.
- Write structured logs without exposing payloads or sensitive data.
- Write integration tests for producers and @KafkaListener using Embedded Kafka.
- Verify retries, dead-letter topics, headers, commits, and rebalances in tests.
- Choose when to use Embedded Kafka versus Testcontainers.

## 1. Observability in Spring Kafka

Observability is the ability to infer internal system state from the signals an application emits. For Kafka listeners, observe client activity, containers, brokers, and business processing together.

Three primary signals:

| Signal | Question Answered | Example |
|---|---|---|
| Metrics | How fast/slow is the system running and what are the trends? | Listener duration, consumer lag, rebalance count |
| Logs | What happened during a specific execution? | Event ID, topic, partition, offset, exception |
| Traces | How did a request flow across services and Kafka? | HTTP request → publish Kafka → consume → database |

None of the three signals fully replaces the other two. Metrics reveal trends, logs explain details of an individual event, and traces show causal relationships across components.

~~~mermaid
flowchart LR
    A[HTTP request] --> B[Spring service]
    B --> C[KafkaTemplate]
    C --> D[Kafka topic]
    D --> E[@KafkaListener]
    E --> F[Database / downstream]
    B -.-> G[Metrics, logs, trace]
    C -.-> G
    E -.-> G
    F -.-> G
~~~

The goal is locating any event by ID, seeing which topic/partition the producer wrote to, which consumer received it, how long listener processing took, and which step failed.

## 2. Monitoring Listener Containers

Spring Kafka manages listeners via listener containers. With @KafkaListener, Spring registers an endpoint and creates a container to manage KafkaConsumer, the poll loop, listener invocations, acknowledgments, error handlers, and lifecycle.

States to monitor:

- Whether the container has started.
- Whether the consumer joined the group and which partitions are assigned.
- Whether the container is running, paused, or stopped.
- Whether the listener is repeatedly failing or retrying.
- Whether rebalances happen frequently.
- Whether consumer lag is steadily growing.

### 2.1. Naming Listeners with IDs

Giving each listener a stable ID makes looking up containers and logs easier:

~~~java
@KafkaListener(
    id = "ordersListener",
    topics = "orders",
    groupId = "order-projection"
)
public void consume(String payload) {
    orderService.process(payload);
}
~~~

Listener ID is an endpoint identifier inside the Spring application. It does not replace group ID, client ID, or Kafka transactional ID.

### 2.2. Inspecting via KafkaListenerEndpointRegistry

Spring provides KafkaListenerEndpointRegistry to access listener containers registered from @KafkaListener:

~~~java
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.kafka.listener.MessageListenerContainer;
import org.springframework.stereotype.Component;

@Component
public class ListenerStatusReporter {

    private final KafkaListenerEndpointRegistry registry;

    public ListenerStatusReporter(KafkaListenerEndpointRegistry registry) {
        this.registry = registry;
    }

    public void report(String listenerId) {
        MessageListenerContainer container =
            registry.getListenerContainer(listenerId);

        if (container == null) {
            System.out.println("Listener not registered: " + listenerId);
            return;
        }

        System.out.printf(
            "listener=%s running=%s assigned=%s%n",
            listenerId,
            container.isRunning(),
            container.getAssignedPartitions()
        );
    }
}
~~~

getAssignedPartitions() can return null before the container receives assignments or starts. This is runtime state; do not treat null as an application error if the listener has not joined the group yet.

The container registry also supports operational start/stop/pause/resume. Protect those operations with administrative authorization and audit logs; never expose public endpoints letting unprivileged users stop consumers.

### 2.3. Distinguishing Containers and Consumers

A ConcurrentMessageListenerContainer can manage multiple child KafkaMessageListenerContainer instances based on concurrency. Each child normally owns its own KafkaConsumer. Thus:

- The main container represents the listener endpoint.
- Child containers represent consumer threads.
- Each partition is assigned to at most one consumer in the same group at a time.
- Concurrency higher than partition count leaves extra consumer threads unassigned.

When inspecting assignments, view listener ID, group ID, client ID, and partitions together to avoid confusing a container with a single KafkaConsumer.

## 3. Enabling Micrometer Observation

Spring Kafka supports Micrometer Observation for producers and listener containers. Observation produces timers/metrics and tracing spans when the application has an ObservationRegistry and a matching tracing bridge.

The Observation API for Kafka listeners and KafkaTemplate is available in modern Spring Kafka versions (3.x). In Spring Kafka 2.x, older Micrometer metrics and configuration APIs differ; do not copy Observation setters straight into a 2.x project. Verify the dependency version managed by Spring Boot.

Common dependencies in Spring Boot:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>context-propagation</artifactId>
</dependency>
~~~

You can choose another tracing bridge if your platform uses Brave. Do not include multiple tracing bridges simultaneously in the same application.

### 3.1. Enabling Observation on Listener Containers

With a manually configured factory:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.ConcurrentKafkaListenerContainerFactory;
import org.springframework.kafka.core.ConsumerFactory;
import io.micrometer.observation.ObservationRegistry;

@Configuration
public class KafkaListenerConfiguration {

    @Bean
    ConcurrentKafkaListenerContainerFactory<String, String> ordersListenerFactory(
            ConsumerFactory<String, String> consumerFactory,
            ObservationRegistry observationRegistry) {

        var factory =
            new ConcurrentKafkaListenerContainerFactory<String, String>();
        factory.setConsumerFactory(consumerFactory);

        var containerProperties = factory.getContainerProperties();
        containerProperties.setObservationEnabled(true);
        containerProperties.setObservationRegistry(observationRegistry);

        return factory;
    }
}
~~~

Attach the factory to the listener:

~~~java
@KafkaListener(
    id = "ordersListener",
    topics = "orders",
    containerFactory = "ordersListenerFactory"
)
public void consume(String payload) {
    orderService.process(payload);
}
~~~

If using Spring Boot auto-configuration, customize the Boot-created factory rather than declaring a brand-new factory. Avoid accidentally dropping defaults such as error handlers, converters, transaction managers, or common properties when defining custom factories.

### 3.2. Enabling Observation on KafkaTemplate

Producer observation tracks sends emitted by the application:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import io.micrometer.observation.ObservationRegistry;

@Configuration
public class KafkaProducerObservationConfiguration {

    public KafkaProducerObservationConfiguration(
            KafkaTemplate<String, String> kafkaTemplate,
            ObservationRegistry observationRegistry) {

        kafkaTemplate.setObservationEnabled(true);
        kafkaTemplate.setObservationRegistry(observationRegistry);
    }
}
~~~

With observation enabled and a tracing bridge configured, producer/consumer instrumentation creates spans and propagates trace context via Kafka headers. Exact observation names, conventions, and tags vary by Spring Kafka version; verify against your runtime dependencies.

### 3.3. Enabling Observation Without a Registry/Exporter

Observation generates signals inside the application, yet viewing centralized dashboards or traces also requires:

- A configured ObservationRegistry.
- A MeterRegistry/exporter for metrics.
- A tracing bridge and span exporter if distributed tracing is needed.
- Collectors/backends such as Prometheus, an OTLP collector, or a tracing backend.
- An appropriate sampling policy to control cost.

If you enable observation without configuring exporters, telemetry will not reach dashboards or tracing backends.

In Spring Boot versions supporting these properties, observation can be enabled via YAML instead of manual setters:

~~~yaml
spring:
  kafka:
    listener:
      observation-enabled: true
    template:
      observation-enabled: true
~~~

Pick one primary source of configuration so final effective settings do not become ambiguous between YAML and bean customization. When observation is enabled, Spring Kafka uses observation to manage timers and stops maintaining separate legacy Micrometer listener timers. If listener metrics are needed, inspect the timers produced by observation and the active convention.

## 4. Metrics to Monitor

### 4.1. Listener Metrics

Monitor high-level indicators:

| Metric / Metric Group | Meaning | When to Investigate |
|---|---|---|
| Listener duration | Listener processing time | Abnormal p95/p99 spikes |
| Listener success/error count | Successful/failed invocations | Rising error rate |
| Retry/recovery count | Retries and recoveries | Sustained retry growth or rising DLT |
| Container running/paused | Container state | Unplanned container stops |
| Assigned partitions | Number of assigned partitions | Assignment drops to 0 unexpectedly |
| Rebalance count/latency | Frequency and duration of rebalances | Repeated rebalances |

Exact metric names depend on Spring Kafka, Micrometer, and observation configuration. Never hardcode metric names before checking `/actuator/metrics` or the active registry output.

With Spring Kafka 3.x default observation, timers are typically named spring.kafka.listener for listener containers and spring.kafka.template for KafkaTemplate. Default tags identify the listener or template bean; custom conventions can add tags. Check actual names and tags in your project version.

### 4.2. Kafka Consumer Metrics

The Kafka client exposes metrics for fetching, heartbeats, commits, records, and lag. Key metrics to watch:

- records-consumed-rate and records-consumed-total.
- records-lag-max or lag metrics aggregated by exporters/monitoring stacks.
- heartbeat-rate and heartbeat-response-time-max.
- commit-latency-avg and commit-latency-max.
- fetch-latency-avg, fetch-rate, and bytes-consumed-rate.
- request-latency-avg and network request errors.

Exact names and export formats vary across Kafka client versions and JMX exporters. Verify actual MBeans/metrics rather than assuming every metric exports automatically.

### 4.3. Actionable Alerts

Useful alerts include:

- Listener error rate exceeds threshold over a time window.
- Consumer lag grows continuously or breaches SLA.
- Listener container stops unexpectedly.
- Rebalance rate spikes abruptly.
- Slow heartbeat responses or session timeouts.
- Rising retry/DLT rates.
- p95/p99 listener duration exceeds processing budget.
- Consumers hold zero partition assignments despite active group traffic.

Avoid alerting on a single isolated error. Use time windows, rates, and workload-appropriate thresholds to minimize false positives.

### 4.4. Avoiding High-Cardinality Metrics

Never attach orderId, customerId, email, requestId, or eventId as metric tags. Each distinct value creates a new time series, inflating memory and metrics backend cost.

Instead, use:

- Low-cardinality metric tags such as topic, listener ID, outcome, or normalized exception type.
- Traces/spans to locate a specific request.
- Structured logs to record event IDs and correlation IDs.

Do not attach payloads or personally identifiable information to metrics, logs, or trace baggage without clear justification and security controls.

## 5. Structured Logging for Listeners

Logs should contain enough metadata to locate a record without printing full payloads:

~~~java
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    private static final Logger log =
        LoggerFactory.getLogger(OrderEventListener.class);

    private final OrderService orderService;

    public OrderEventListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @KafkaListener(
        id = "ordersListener",
        topics = "orders",
        groupId = "order-projection"
    )
    public void consume(ConsumerRecord<String, String> record) {
        log.info(
            "Kafka record received topic={} partition={} offset={} key={}",
            record.topic(),
            record.partition(),
            record.offset(),
            record.key()
        );

        orderService.process(record.value());
    }
}
~~~

In production, mask or hash keys if keys contain sensitive values. Log offset alongside topic and partition to uniquely pinpoint a record; offset alone is insufficient.

### 5.1. Distinguishing Record-Received Logs from Processing-Success Logs

A log before calling the service only proves the listener received the record—not that business work committed successfully. Emit completion logs after the service returns normally:

~~~java
orderService.process(record.value());

log.info(
    "Order event processed topic={} partition={} offset={}",
    record.topic(),
    record.partition(),
    record.offset()
);
~~~

If the service throws an exception, the success log is skipped. The error handler may retry the listener invocation, so the received log may appear multiple times for the same offset.

## 6. Propagating Correlation IDs via Kafka Headers

Correlation IDs connect producer and consumer logs across a business flow. This is typically an application-generated ID or an ID received from an HTTP request; it is distinct from trace IDs managed by the tracing system.

### 6.1. Attaching a Correlation ID on Publish

~~~java
import java.nio.charset.StandardCharsets;

import org.apache.kafka.clients.producer.ProducerRecord;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

@Service
public class OrderPublisher {

    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publish(String orderId, String payload, String correlationId) {
        ProducerRecord<String, String> record =
            new ProducerRecord<>("orders", orderId, payload);

        record.headers().add(
            "correlation-id",
            correlationId.getBytes(StandardCharsets.UTF_8)
        );

        kafkaTemplate.send(record);
    }
}
~~~

If correlation IDs originate from HTTP requests, generate a new ID when none is valid. Never blindly trust external client headers that could carry oversized strings or control characters.

### 6.2. Reading the Correlation ID in a Listener

~~~java
import java.nio.charset.StandardCharsets;

import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.common.header.Header;
import org.slf4j.MDC;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class CorrelatedOrderListener {

    @KafkaListener(topics = "orders", groupId = "order-projection")
    public void consume(ConsumerRecord<String, String> record) {
        Header header = record.headers().lastHeader("correlation-id");
        String correlationId = header == null
            ? "missing"
            : new String(header.value(), StandardCharsets.UTF_8);

        try (MDC.MDCCloseable ignored =
                 MDC.putCloseable("correlationId", correlationId)) {
            process(record.value());
        }
    }
}
~~~

MDC is a ThreadLocal bound to the current thread. Use putCloseable or a finally block to clear the value after processing; otherwise, a reused consumer thread can leak the previous record's correlation ID into subsequent records.

Correlation IDs aid log search. Never use them as metric tags because each request usually has a distinct value.

## 7. Propagating Distributed Tracing Context

Trace context captures parent-child span relationships across services. With Micrometer Tracing and Spring Kafka observation enabled, producer observation injects trace context into Kafka headers and listener observation extracts it when consuming records.

Example flow:

~~~mermaid
flowchart LR
    A[HTTP server span] --> B[Service span]
    B --> C[Kafka producer span]
    C -->|trace headers| D[Kafka topic]
    D --> E[Kafka listener span]
    E --> F[Database span]
~~~

Trace context commonly uses W3C Trace Context headers such as traceparent and tracestate. Exact configuration depends on the tracing bridge and instrumentation in use.

### 7.1. Do Not Fabricate Trace IDs Manually Instead of Using the Tracing System

If the application already uses Micrometer Tracing, do not invent custom traceparent headers or overwrite tracing headers managed by instrumentation. Let producer/consumer observation inject and extract context.

Correlation IDs can travel alongside as separate business headers. Trace ID and correlation ID serve different purposes:

| ID | Purpose |
|---|---|
| Trace ID | Links spans within a distributed trace |
| Span ID | Identifies a specific operation within a trace |
| Correlation ID | Links logs/events for a business flow or request |
| Event ID | Identifies a specific event, stable across retries |

Do not merge these IDs into a single field if the system needs to distinguish requests, events, and traces.

### 7.2. Context Across Asynchronous Executors

ThreadLocal/MDC does not automatically transfer across threads. If a listener dispatches work to an executor, trace context or MDC can be lost unless the executor propagates context.

With Spring Framework 6.1 or newer, use ContextPropagatingTaskDecorator together with Micrometer Context Propagation:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class AsyncConfiguration {

    @Bean
    ThreadPoolTaskExecutor orderExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(500);
        executor.setThreadNamePrefix("order-worker-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
~~~

ContextPropagatingTaskDecorator propagates context accessors registered in Micrometer Context Propagation. It does not automatically propagate arbitrary custom ThreadLocals; register custom accessors if the application maintains custom context.

If only plain MDC propagation is needed, write a TaskDecorator that copies the MDC map on submit and restores/clears it in finally. Never treat MDC copying as a substitute for distributed tracing context propagation.

### 7.3. Asynchronous Processing Must Still Manage Offsets

Never submit a record to an executor and let the listener return normally before business work finishes if the container could commit the offset. When moving processing asynchronously, design acknowledgment, retries, ordering, and shutdown so offsets advance only once processing is confirmed.

Options include:

- Process synchronously on the listener thread if processing fits within poll intervals.
- Use container pause/resume to apply backpressure when worker queues fill.
- Use manual acknowledgment after work finishes, with bounded concurrency and clear ordering.
- Use a dedicated worker model with durable checkpoints and idempotency.

Context propagation does not solve offset commits. Those are two separate responsibilities.

## 8. Propagating Headers When Forwarding or Retrying Records

When an application consumes and publishes new records, decide explicitly which headers to keep:

- Correlation ID to maintain business linkage.
- Event ID if the same event is forwarded under system semantics.
- Trace context should be managed by instrumentation creating a new child span and injecting trace headers.
- Schema/version metadata headers if required by serializers or integrations.
- Retry/DLT metadata such as original topic, partition, offset, and exception headers managed by the framework.

Never blindly copy all headers across topics. Certain headers apply only to a single publish or retry attempt; stale exception headers or duplicate tracing headers create confusion during debugging.

## 9. Configuring Error Handlers to Observe Retries and DLT

Observability must also record failures, retries, and recovery. Spring Kafka provides DefaultErrorHandler and DeadLetterPublishingRecoverer for bounded retries and sending unprocessable records to a dead-letter topic.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
public class KafkaErrorHandlerConfiguration {

    @Bean
    DefaultErrorHandler kafkaErrorHandler(
            KafkaTemplate<Object, Object> kafkaTemplate) {

        var recoverer =
            new DeadLetterPublishingRecoverer(kafkaTemplate);

        return new DefaultErrorHandler(
            recoverer,
            new FixedBackOff(1000L, 2L)
        );
    }
}
~~~

Here FixedBackOff uses a one-second wait and two retries after the initial attempt. Verify retry semantics per exception type and Spring Kafka version. Certain exceptions may be classified as fatal/non-retryable by default or require addNotRetryableExceptions.

Attach the error handler to the factory:

~~~java
factory.setCommonErrorHandler(kafkaErrorHandler);
~~~

When using a Spring Boot auto-configured factory, configure via a factory customizer or a dedicated factory bean. Never declare a new factory that unintentionally omits existing observation or transaction configurations.

### 9.1. Observing the DLT

Track:

- Number of retried records.
- Number of recovered records.
- Number of records published to the DLT.
- Original topic, partition, offset, and exception class.
- Age of records sitting in the DLT.
- Success rate after retries.

Never put full stack traces or sensitive payloads into metric tags. Log exceptions in a controlled way and ensure the DLT has retention, ACLs, an owner, and a replay workflow.

## 10. Integration Testing with Embedded Kafka

Unit tests can mock KafkaTemplate or services, yet cannot verify serialization, broker protocol, listener containers, consumer groups, or actual headers. Integration tests running a real test broker validate how components interact.

Spring Kafka provides spring-kafka-test with @EmbeddedKafka to run an embedded broker for tests.

Maven dependency:

~~~xml
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka-test</artifactId>
    <scope>test</scope>
</dependency>
~~~

The spring-kafka-test version should match the Spring Kafka version used by the application. Spring Boot dependency management keeps versions aligned.

### 10.1. Creating a Test Listener Probe

The probe uses a queue so the test thread can wait for listener outcomes:

~~~java
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.LinkedBlockingQueue;
import java.util.concurrent.TimeUnit;

import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;

@Component
public class OrderEventProbe {

    private final BlockingQueue<String> received =
        new LinkedBlockingQueue<>();

    @KafkaListener(
        id = "ordersIntegrationTestListener",
        topics = "orders-it",
        groupId = "orders-it-group"
    )
    public void listen(String payload) {
        received.offer(payload);
    }

    public String poll(long timeout, TimeUnit unit)
            throws InterruptedException {
        return received.poll(timeout, unit);
    }
}
~~~

In production applications, listeners call business services. A probe is purely a test fixture observing received messages.

### 10.2. Integration Test Sending and Receiving Records

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.config.KafkaListenerEndpointRegistry;
import org.springframework.kafka.listener.MessageListenerContainer;
import org.springframework.kafka.test.context.EmbeddedKafka;
import org.springframework.kafka.test.utils.ContainerTestUtils;

@SpringBootTest(properties = {
    "spring.kafka.consumer.auto-offset-reset=earliest"
})
@EmbeddedKafka(
    partitions = 1,
    topics = "orders-it",
    bootstrapServersProperty = "spring.kafka.bootstrap-servers"
)
class OrderKafkaIntegrationTest {

    @Autowired
    KafkaTemplate<String, String> kafkaTemplate;

    @Autowired
    OrderEventProbe probe;

    @Autowired
    KafkaListenerEndpointRegistry registry;

    @BeforeEach
    void waitForListenerAssignment() {
        MessageListenerContainer container =
            registry.getListenerContainer("ordersIntegrationTestListener");
        ContainerTestUtils.waitForAssignment(container, 1);
    }

    @Test
    void publishesAndConsumesOrderEvent() throws Exception {
        kafkaTemplate.send(
            "orders-it",
            "order-42",
            "{\"orderId\":\"order-42\",\"status\":\"CREATED\"}"
        ).get(10, TimeUnit.SECONDS);

        String received = probe.poll(10, TimeUnit.SECONDS);

        assertThat(received)
            .isNotNull()
            .contains("\"orderId\":\"order-42\"")
            .contains("\"status\":\"CREATED\"");
    }
}
~~~

spring.kafka.bootstrap-servers is pointed to the embedded broker via the annotation attribute. Exact property names and annotation options vary by Spring Kafka version; check the spring-kafka-test API if working with an older release.

Tests use bounded timeouts instead of fixed Thread.sleep calls. If a listener fails to receive the record, the test fails clearly on timeout rather than depending on machine timing.

### 10.3. Testing Correlation Headers

Sending a ProducerRecord with headers:

~~~java
import java.nio.charset.StandardCharsets;

import org.apache.kafka.clients.producer.ProducerRecord;

ProducerRecord<String, String> record =
    new ProducerRecord<>("orders-it", "order-42", payload);

record.headers().add(
    "correlation-id",
    "corr-it-001".getBytes(StandardCharsets.UTF_8)
);

kafkaTemplate.send(record).get(10, TimeUnit.SECONDS);
~~~

The probe can place both payload and correlation ID into a queue or test result object. The test verifies the consumer reads the header accurately and puts the ID into the logging context.

## 11. Testing Retries, Errors, and Dead-Letter Topics

An integration test for an error handler should verify:

1. The listener receives the record.
2. The initial attempt throws a retryable exception.
3. The error handler performs the configured number of retries.
4. Once retries are exhausted, the recoverer publishes the record to the DLT.
5. The DLT record contains the expected source metadata and exception headers.
6. The consumer group advances offsets per acknowledgment/recovery semantics.

Do not check only mock invocation counts. Verify the actual record lands on the DLT topic using a dedicated test consumer or test probe.

### 11.1. Avoiding Execution-Order Dependencies Across Tests

Each test should have:

- Dedicated topics or cleanly reset topics.
- Dedicated group IDs if tests run in parallel.
- Appropriate consumer auto-offset-reset settings.
- Bounded timeouts for send and receive.
- Queues/latches cleared between tests.
- Consistent broker and Spring context lifecycle management.

Never let two tests share the same group ID and topic while each awaits a record; the consumer group will split partitions and only one test may receive it.

## 12. Embedded Kafka vs. Testcontainers

| Criterion | Embedded Kafka | Testcontainers Kafka |
|---|---|---|
| Startup | Fast, integrated directly with Spring Kafka test | Launches Docker containers |
| Environment | Embedded broker inside the test JVM | Broker running inside a container |
| Best suited for | Testing listeners, producers, serialization, groups, and retries | Testing closer to deployment environment, networking, and broker config |
| Requirements | spring-kafka-test dependency | Docker and Testcontainers |
| Limitations | Does not fully replicate production topology or multi-broker clusters | Slower and depends on a Docker runtime |

Choose Embedded Kafka for most fast application-level integration tests. Use Testcontainers or a dedicated Kafka test environment when testing multi-broker clusters, KRaft, TLS/SASL, rack placement, or production-like configs.

Embedded Kafka does not prove an application works against every production cluster. Pair it with smoke tests or staging validation against real infrastructure configs.

## 13. Testing Observability

Beyond verifying payloads, integration tests can verify:

- Listener observations are recorded when messages are processed.
- Producer and consumer spans share the same trace ID per tracing setup.
- Correlation IDs are preserved in headers.
- Listener errors are recorded and retry counters increment.
- DLT records contain original source metadata.
- Metric tags exclude event IDs and customer IDs.

Avoid asserting fragile internal metric names if they vary across Micrometer/Spring Kafka versions. Assert observations recorded via a test ObservationRegistry or verify metrics following your project's standardized conventions.

Testing trace propagation requires configuring a tracing bridge and an appropriate test exporter/in-memory span reporter. Enabling observation alone does not mean a backend is receiving spans.

## 14. Diagnosing Common Issues

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Listener runs yet no metrics appear | Observation not enabled or registry/exporter unconfigured | Check ContainerProperties, ObservationRegistry, and Actuator |
| Producer trace does not link to consumer trace | Missing tracing bridge or header propagation altered | Inspect producer/consumer observation and Kafka headers |
| MDC holds wrong correlation ID | ThreadLocal not cleared after processing | Use putCloseable/finally and check thread reuse |
| Context lost when running on an executor | ThreadLocal not propagated | Use ContextPropagatingTaskDecorator or context accessors |
| Integration test times out | Listener not started, wrong bootstrap server/topic/group, or deserialization error | Check embedded broker, listener logs, and test properties |
| Test receives stale records | Topic/group reused across tests | Use separate topics/groups or clean fixtures |
| Two tests compete for records | Sharing the same group ID on the same topic | Isolate groups or run tests sequentially |
| DLT has no records | Error handler not attached to container factory or exception classification differs | Check factory, exception classification, and recoverer |
| Metric cardinality keeps growing | Event IDs or business keys attached as tags | Move those values to logs/traces |
| Listener container stops after exception | Fatal error, deserialization failure, or lifecycle config | Check error handler, container state, and logs |

## 15. Implementation Checklist

Before deploying a listener to production, verify:

- The listener has explicit ID and group ID.
- Observation is enabled and registry/exporters are active.
- Metrics cover listener latency, errors, retries, lag, and rebalances.
- Logs include topic, partition, offset, and appropriate event/correlation IDs.
- Trace context propagates across Kafka headers.
- Context propagates cleanly if the listener hands off to executors.
- MDC is cleared after every invocation.
- No sensitive data or high-cardinality IDs appear in metric tags.
- The error handler defines clear retry/backoff/recovery policies.
- The DLT has ACLs, retention, monitoring, and a replay procedure.
- Integration tests verify sending, consuming, headers, and failure paths.
- Tests isolate topics/groups and do not depend on Thread.sleep.
- Staging/smoke tests validate production-like cluster settings.

## 16. Hands-On Exercises

### Exercise 1: Observing the Listener Container

1. Create a @KafkaListener with ID ordersListener.
2. Use KafkaListenerEndpointRegistry to fetch the container.
3. Print its running state and assigned partitions.
4. Stop/restart the listener in a lab environment.
5. Observe assignment and consumer group changes.

### Exercise 2: Enabling Micrometer Observation

1. Add Actuator and a tracing bridge.
2. Enable observation for listener containers and KafkaTemplate.
3. Send a record and inspect metrics.
4. Inspect producer and consumer traces.
5. Disable observation and compare emitted telemetry.

### Exercise 3: Propagating Correlation IDs

1. Send a ProducerRecord with a correlation-id header.
2. Read the header in the listener.
3. Put the ID into MDC for the scope of processing.
4. Log receipt and successful processing.
5. Send two consecutive records and verify MDC does not leak between records.

### Exercise 4: Context Across Executors

1. Create a ThreadPoolTaskExecutor with ContextPropagatingTaskDecorator.
2. Dispatch work from the listener to the executor.
3. Verify trace/log context on the worker thread.
4. Compare behavior when removing the task decorator.
5. Ensure acknowledgment completes only after business work finishes.

### Exercise 5: Integration Testing

1. Add spring-kafka-test.
2. Create a topic with @EmbeddedKafka.
3. Write a listener probe backed by BlockingQueue.
4. Send a record with KafkaTemplate.
5. Wait for listener receipt with a bounded timeout.
6. Assert payload, key, and correlation header.
7. Add an error test to verify retries and DLT.

## 17. Self-Check Questions

1. How do metrics, logs, and traces differ?
2. What is KafkaListenerEndpointRegistry used for?
3. Why is a listener ID not the same as a group ID?
4. What roles do ObservationRegistry and tracing exporters play?
5. How do producer/consumer observations propagate trace context across Kafka?
6. Why should event IDs not be added as metric tags?
7. How does a correlation ID differ from a trace ID and an event ID?
8. Why must MDC be cleared after every listener invocation?
9. What problem does ContextPropagatingTaskDecorator solve and what prerequisites does it have?
10. Why can offloading work to an executor cause offset commit bugs?
11. Which components can Embedded Kafka verify?
12. Why is Testcontainers better suited for simulating multi-broker setups?
13. How do you test retries and dead-letter topics without relying on Thread.sleep?
14. Why should two parallel integration tests not share the same group ID and topic?

Listener observability, context propagation, and integration testing must be designed together. When metrics show trends, traces connect producers to consumers, logs pinpoint records, and tests verify real behavior, teams can catch bugs early and operate Spring Kafka more reliably.
