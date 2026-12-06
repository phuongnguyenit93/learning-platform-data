# @RetryableTopic and the Limits of Non-Blocking Retries

Spring Kafka provides a non-blocking retry mechanism via the @RetryableTopic annotation. When a listener processes a record and encounters a retryable error, the framework forwards the record to a retry topic scheduled for a later attempt. The main topic consumer can continue reading subsequent records instead of blocking on the failing record. After the configured number of attempts, the record is sent to a Dead Letter Topic (DLT) for investigation or separate handling.

This mechanism keeps partition consumption moving during prolonged downstream errors, at an important trade-off: later records can be processed before an earlier record awaiting retry. Consequently, non-blocking retries do not preserve strict business ordering. When ordering by aggregate or partition is required, choose blocking retries or implement sequence guards, reorder buffers, and idempotency at the business layer.

This lesson explains how to configure @RetryableTopic, attempts, backoff, exception classification, retry topics, DLT, partition/key handling, replay, and monitoring in Java/Spring Kafka. At the end is a lab observing a failing event traverse a retry topic while subsequent events continue processing on the main topic.

## 1. Blocking Retry vs. Non-Blocking Retry

Spring Kafka offers two common approaches:

| Mechanism | How It Works | Impact on Ordering |
|---|---|---|
| Blocking retry | The listener/container retries the failing record in the current processing thread; the partition pauses during retries | Better preserves per-partition ordering because later records wait |
| Non-blocking retry | Moves the failing record to a retry topic; the main topic consumer keeps reading | Later records can complete before the retrying record |

Example: topic orders.events has three records on the same partition:

1. Sequence 10: order update fails due to temporary database disconnection.
2. Sequence 11: order payment.
3. Sequence 12: order packing.

With blocking retry, the consumer holds the partition at sequence 10 until it succeeds or moves to the DLT. Sequences 11 and 12 wait.

With non-blocking retry, sequence 10 is moved to a retry topic. The main topic consumer continues processing sequences 11 and 12. Once the retry topic reaches the scheduled time, sequence 10 is retried. Business state may observe the completion order 11, 12, 10.

~~~mermaid
flowchart TD
    A[orders.events: sequence 10] --> B{Listener processes}
    B -- Success --> C[Commit main topic offset]
    B -- Retryable error --> D[Publish to retry topic]
    D --> E[Commit main topic offset]
    E --> F[Main topic consumer reads sequence 11, 12]
    D --> G[Retry time reached]
    G --> H{Retry}
    H -- Success --> I[Complete sequence 10]
    H -- Attempts exhausted --> J[Dead Letter Topic]
~~~

Non-blocking retry means the original topic partition is not held back by the failing record during backoff. It does not mean retry processing is instantaneous, free of duplicates, or ordered across topics.

## 2. How @RetryableTopic Works

For a listener annotated with @RetryableTopic, Spring Kafka sets up listener containers for the main topic, retry topics, and DLT. When the main listener throws a retryable exception:

1. The framework determines the retry policy and current attempt count.
2. The framework publishes the record to the appropriate retry topic for the backoff interval.
3. The retry record carries metadata/headers for attempt count, original topic, partition, offset, and earliest processing timestamp.
4. The offset on the main topic is confirmed once forwarding succeeds per framework mechanics.
5. The main topic consumer continues reading subsequent records.
6. The retry listener processes the record only once its backoff timestamp is reached.
7. If retries fail, the record moves to the next retry topic or to the DLT once attempts are exhausted.

Retry topics are ordinary Kafka topics. Spring Kafka uses backoff timestamp headers and partition pause/resume mechanics to avoid processing records before their due time; Kafka itself does not provide a native delay topic type in this model.

Generated topic names depend on naming strategies and the Spring Kafka version. In Spring Kafka 3.3, exponential backoff typically generates retry topics suffixed by delay; fixed-delay with multiple topics can use index suffixes. Explicit suffix strategies can be configured. An illustrative configuration might create topics like:

| Role | Illustrative Name |
|---|---|
| Original topic | orders.events |
| Retry after 1 second | orders.events-retry-1000 |
| Retry after 2 seconds | orders.events-retry-2000 |
| Retry after 4 seconds | orders.events-retry-4000 |
| DLT | orders.events-dlt |

These names illustrate exponential delay suffixes; actual names may be retry-0, retry-1, etc., when using index suffixes or custom naming strategies. Verify the exact topic names your application generates before provisioning ACLs, retention, and dashboards.

## 3. Meaning of attempts and backoff

The attempts attribute specifies the total number of delivery attempts, including the initial listener invocation. For example, attempts = 4 means:

- Attempt 1: listener on the main topic.
- Attempt 2: first retry.
- Attempt 3: second retry.
- Attempt 4: third retry.
- If attempt 4 fails, the record goes to the DLT.

Backoff defines the wait interval between attempts. Common types:

| Type | Example Intervals | When to Use |
|---|---|---|
| Fixed | 1s, 1s, 1s | Transient errors with short, predictable recovery times |
| Exponential | 1s, 2s, 4s, 8s | Downstream needs progressively longer recovery windows |
| Exponential with max delay | 1s, 2s, 4s, 8s, 10s, 10s | Growing intervals capped at an upper bound |
| Random/jitter | Variable wait intervals | Avoid multiple consumers retrying simultaneously |

With exponential backoff, the base wait after attempt n grows by the multiplier. For example, delay 1,000 ms and multiplier 2 yield 1,000, 2,000, and 4,000 ms, capped at maxDelay if configured.

Backoff only decides when to retry. It does not fix bad data, guarantee downstream recovery, or replace HTTP or database client timeouts and circuit breakers.

## 4. Adding Spring Kafka Dependencies

In Spring Boot applications, typically use the starter:

~~~xml
<dependency>
    <groupId>org.springframework.kafka</groupId>
    <artifactId>spring-kafka</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.retry</groupId>
    <artifactId>spring-retry</artifactId>
</dependency>
~~~

When using Spring Boot, let Boot dependency management select compatible Spring Kafka versions. Do not upgrade kafka-clients or Spring Retry independently without checking the compatibility matrix.

Examples in this lesson use Spring Kafka 3.x APIs and modern Kafka clients. For other versions, verify imports, annotation attributes, and feature limits against that version's documentation.

## 5. Defining Events and Exceptions

Events need a stable eventId and aggregate key to support deduplication and ordering guards:

~~~java
package com.example.orders.event;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderEvent(
        String eventId,
        String orderId,
        long sequence,
        String eventType,
        BigDecimal amount,
        Instant occurredAt
) {
}
~~~

eventId must never be regenerated on retries. The same business event must keep the exact same eventId across producer retries, retry topics, and the DLT.

Create exceptions to classify failures:

~~~java
package com.example.orders.error;

public class TemporaryPaymentException extends RuntimeException {
    public TemporaryPaymentException(String message, Throwable cause) {
        super(message, cause);
    }
}

public class InvalidOrderException extends RuntimeException {
    public InvalidOrderException(String message) {
        super(message);
    }
}
~~~

TemporaryPaymentException represents transient errors such as timeouts or downstream unavailability. InvalidOrderException represents invalid business data, which generally should not be retried because retrying the same payload will not make it valid.

In Java, each public top-level class requires its own file. Split TemporaryPaymentException.java and InvalidOrderException.java if both are public.

## 6. Configuring Kafka Consumer and JSON

Example application.yml:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: order-service
      enable-auto-commit: false
      auto-offset-reset: earliest
      key-deserializer: org.apache.kafka.common.serialization.StringDeserializer
      value-deserializer: org.springframework.kafka.support.serializer.JsonDeserializer
      properties:
        spring.json.trusted.packages: com.example.orders.event
        spring.json.value.default.type: com.example.orders.event.OrderEvent
    listener:
      ack-mode: record
~~~

In production, keep trusted packages as narrow as possible; avoid wildcards unless necessary. Replace bootstrap-servers with externalized configuration or Spring environment overrides for each deployment environment. With JSON serializers/deserializers, align schemas and versions across producers, consumers, retry topics, and DLT consumers.

Retry topics hold payloads forwarded from the original record. Therefore, retry and DLT topics must share compatible serializers/deserializers with the main topic.

## 7. Basic @RetryableTopic Configuration

Example listener retrying on transient errors for up to four total delivery attempts:

~~~java
package com.example.orders.listener;

import com.example.orders.event.OrderEvent;
import com.example.orders.error.InvalidOrderException;
import com.example.orders.error.TemporaryPaymentException;
import org.springframework.kafka.annotation.DltHandler;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.kafka.annotation.RetryableTopic;
import org.springframework.kafka.support.KafkaHeaders;
import org.springframework.messaging.handler.annotation.Header;
import org.springframework.retry.annotation.Backoff;
import org.springframework.stereotype.Component;

@Component
public class OrderEventListener {

    private final OrderService orderService;

    public OrderEventListener(OrderService orderService) {
        this.orderService = orderService;
    }

    @RetryableTopic(
            attempts = "4",
            backoff = @Backoff(
                    delay = 1000,
                    multiplier = 2.0,
                    maxDelay = 10000),
            include = {TemporaryPaymentException.class},
            exclude = {InvalidOrderException.class},
            autoCreateTopics = "false",
            numPartitions = "3",
            replicationFactor = "1",
            dltTopicSuffix = "-dlt")
    @KafkaListener(
            topics = "orders.events",
            groupId = "order-service")
    public void onOrderEvent(OrderEvent event) {
        orderService.process(event);
    }

    @DltHandler
    public void onDlt(
            OrderEvent event,
            @Header(KafkaHeaders.RECEIVED_TOPIC) String topic) {
        orderService.recordFailure(event, topic);
    }
}
~~~

OrderService is an application-provided business service. In this example, only TemporaryPaymentException is included for retry; InvalidOrderException is excluded. If an exception outside the configured retryable group is thrown, behavior follows the retry configuration's exception classification and may route straight to the DLT. Explicitly declare retryable and non-retryable exceptions instead of retrying every error.

autoCreateTopics = false requires retry and DLT topics to be pre-created. numPartitions and replicationFactor apply only to automatic topic creation; when topics are provisioned externally, ensure retry topics have partition counts and replication matching the source topic.

With a three-partition source topic, retry topics should have at least three partitions if preserving partition mapping across retries. The DLT should also be provisioned according to throughput and investigation needs. replicationFactor = 1 is only for single-broker labs, not production.

Spring Kafka derives default retry/DLT group IDs from the @KafkaListener groupId combined with topic suffixes. Declare groupId explicitly as shown so retry consumers do not accidentally share the main topic consumer's group ID; sharing a group ID can cause rebalances on retry topics to trigger unnecessary rebalances on the main topic.

## 8. Exception Classification: Which Errors Should Retry?

Do not retry every exception. Classify errors by whether they can self-recover:

| Error Type | Examples | Recommended Policy |
|---|---|---|
| Transient errors | HTTP 503, timeouts, connection resets, brief DB failover | Retry with backoff and bounded attempts |
| Rate-limiting errors | HTTP 429, quota exceeded | Retry per Retry-After if supported; backoff with jitter |
| Data errors | Invalid JSON, missing required fields, negative amounts | Do not retry; move to DLT or quarantine |
| Permanent business errors | Order already canceled, invalid state | Do not auto-retry; record business outcome |
| Config/permission errors | Authentication failed, topic authorization denied | Stop/alert and fix configuration; repeated retries rarely help |
| Unclassified errors | Uncategorized RuntimeException | Explicit policy; avoid infinite retries |

An HTTP timeout does not always prove the request failed to execute. Downstream may have committed side effects while the response was lost. When retrying, pass an idempotency key or eventId so downstream does not apply the effect twice.

## 9. Retry and DLT Topics Must Be Properly Provisioned

When auto-create is disabled, create main, retry, and DLT topics before deploying the listener. Exact names depend on naming strategy, suffixes, and backoff intervals. With 1s, 2s, and 4s delays, illustrative provisioning commands look like:

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders.events --partitions 3 --replication-factor 1

kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders.events-retry-1000 --partitions 3 --replication-factor 1

kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders.events-retry-2000 --partitions 3 --replication-factor 1

kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders.events-retry-4000 --partitions 3 --replication-factor 1

kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders.events-dlt --partitions 3 --replication-factor 1
~~~

These topic names are only examples. Before provisioning manually, run the application in a lab environment or check the naming strategy to confirm the exact set of retry topics needed; avoid missing topics or creating wrong names.

Each retry topic and DLT needs:

- Partition counts compatible with the source topic and routing rules.
- Replication factor and min.insync.replicas matching durability needs.
- Retention long enough to cover outage and investigation durations.
- ACLs for the listener principal to publish and consume.
- Monitoring for incoming rates, retry age, consumer lag, and DLT counts.
- A controlled replay process once root causes are resolved.

Retry topics should not have overly short retention. If records remain unprocessed due to backlog or downtime longer than retention, data can expire before retrying.

## 10. Preserving Keys and Partitions Across Retries

Record keys are normally preserved when forwarding to retry topics, keeping events for the same aggregate on matching keys. However, this does not restore overall order because the failing record sits in a retry topic while later records keep processing on the main topic.

If a retry topic has a different partition count or partitioner than the source topic, partition mapping can change. When order correlation is needed, preserve original metadata:

| Metadata | Purpose |
|---|---|
| eventId | Identify the same event across all retry attempts |
| aggregateId/orderId | Business key |
| sequence | Logical sequence within the aggregate |
| original-topic | Originating topic |
| original-partition | Original partition |
| original-offset | Original offset |
| delivery-attempt | Delivery attempt count |
| exception class/message | Reason for retry |
| backoff timestamp | Earliest time eligible for retry |

Never rely solely on a retry topic's offset to infer ordering relative to the main topic. Offsets are meaningful only within a single partition of a single topic.

## 11. Ordering Limits of Non-Blocking Retries

Non-blocking retries do not preserve strict ordering on the original partition. Example:

| Time | Topic | Event | Outcome |
|---|---|---|---|
| T0 | orders.events | sequence 20 | Failed, sent to retry |
| T1 | orders.events | sequence 21 | Succeeded |
| T2 | orders.events | sequence 22 | Succeeded |
| T3 | orders.events-retry | sequence 20 | Retry succeeded |

Downstream observed sequences 21 and 22 before sequence 20. Sharing the same key does not change this outcome because the records traveled through different topics and were handled by different consumers.

Non-blocking retries fit when:

- Events are independent or completion order does not matter.
- Consumers use sequence/version guards to reject stale events.
- Out-of-order events can be buffered within bounded limits.
- Results represent state that can be reconciled from a source of truth.
- Throughput and continued progress outweigh strict ordering.

They are unsuitable if every event for an aggregate must be applied strictly in sequence and later events must never overtake earlier ones.

## 12. Ways to Preserve Ordering When Required by Business Rules

Options include:

### 12.1. Using Blocking Retries

The listener/container holds the partition at the failing record during retries. Subsequent records on that partition wait. This is straightforward when strict ordering is critical and retry durations are bounded.

Trade-off: a single poison record blocks all other keys on that partition. Adding partitions narrows the blast radius but does not change ordering for records sharing the same key.

### 12.2. Per-Aggregate Sequence Checks

Store lastAppliedSequence for each orderId. When a new event arrives:

| Received Sequence | Current Sequence | Action |
|---:|---:|---|
| 11 | 10 | Apply event 11 |
| 11 | 11 | Duplicate; skip by eventId/sequence |
| 10 | 11 | Stale event; audit and skip per policy |
| 13 | 11 | Sequence gap at 12; buffer, retry, or reconcile |

Sequences must be issued at an authoritative source. Do not use timestamps as sequences if producer clocks can skew.

### 12.3. Reorder Buffer

Buffer early-arriving events by aggregateId and sequence. Emit the next event only once the preceding sequence has arrived. Bound the buffer by:

- Maximum events per aggregate.
- Total buffer capacity and waiting aggregates.
- Maximum wait timeout.
- Policy when a gap is never filled: alert, reconcile, or DLT.

Without bounds, a missing event can cause the buffer to grow indefinitely.

### 12.4. Splitting Flows by Business Type

If some events require strict ordering while others are independent, split topics or consumer flows by aggregate/lifecycle. Design stable partition keys and tailored retry rules for each flow.

## 13. What Is a DLT and How Is It Handled?

The Dead Letter Topic receives records that exhausted retry attempts or were classified non-retryable. A DLT does not fix data automatically. It is a quarantine area to:

- Store unprocessable events.
- Record exceptions and record origin.
- Trigger alerts and operational tickets.
- Analyze schema, data, or dependency bugs.
- Replay after the root cause is fixed.

Example handler:

~~~java
@DltHandler
public void onDlt(
        OrderEvent event,
        @Header(KafkaHeaders.RECEIVED_TOPIC) String topic,
        @Header(KafkaHeaders.OFFSET) long offset) {

    log.error("DLT eventId={} orderId={} topic={} offset={}",
            event.eventId(), event.orderId(), topic, offset);

    dltAuditService.store(event, topic, offset);
}
~~~

DLT handlers must be idempotent because DLT records can also be redelivered if the handler finishes processing before committing the offset. Never log credentials or full sensitive payloads; retain data in line with security and retention policies.

If the DLT handler fails, subsequent behavior depends on the DLT strategy. Decide explicitly whether to retry DLT processing, stop the consumer to leave the record uncommitted, or skip per policy. Never swallow exceptions and commit as if the event succeeded.

Spring Kafka 3.3 provides DLT failure options:

| Strategy | Behavior When DLT Handler Throws |
|---|---|
| ALWAYS_RETRY_ON_ERROR | Forwards the record back to the DLT so other DLT records are not blocked; this is the default |
| FAIL_ON_ERROR | Does not forward the failing record back to the DLT; the consumer stops processing that record and requires operator/offset recovery |
| NO_DLT | No DLT configured; once retry attempts exhaust, processing ends under this setting |

Configuration example:

~~~java
import org.springframework.kafka.retrytopic.DltStrategy;

@RetryableTopic(
        attempts = "4",
        dltProcessingFailureStrategy = DltStrategy.FAIL_ON_ERROR)
@KafkaListener(topics = "orders.events", groupId = "order-service")
public void onOrderEvent(OrderEvent event) {
    orderService.process(event);
}
~~~

Import DltStrategy from org.springframework.kafka.retrytopic. When a single class has multiple @RetryableTopic listeners, one @DltHandler method in that class serves all of them; if distinct DLT handling is needed, split listener classes or configure handlers via RetryTopicConfigurationBuilder.

## 14. Replaying Records from the DLT

Replay is an operational action that can execute side effects again. Before replaying:

1. Confirm the original root cause has been fixed.
2. Verify eventId, key, sequence, and schema.
3. Decide whether to replay to the original topic or a dedicated recovery topic.
4. Preserve original eventId and metadata.
5. Verify consumer idempotency to avoid reapplying side effects.
6. Audit who replayed, when, how many records, and from which DLT.
7. Monitor lag and outcomes after replay.

Never manually copy and replay an entire DLT repeatedly without a manifest. Record the list of replayed eventIds for reconciliation and to prevent accidental repeats.

## 15. Retry Topics and Consumer Concurrency

Retry topics have their own listener containers. Concurrency for main and retry listeners can be tuned to processing capacity, though increasing concurrency does not guarantee ordering. For multi-partition retry topics, members share partitions via the framework's consumer groups.

Points to watch:

- Do not give retry consumers higher concurrency than downstream can handle; retries can create a load spike when a dependency recovers.
- Use backoff and jitter to avoid retry storms.
- Monitor retry topic lag and oldest record age.
- Ensure partition counts and key routing align.
- Bound max.poll.records and processing duration to avoid unnecessary rebalances.
- Do not assume records with the same key on main and retry topics execute sequentially on the same thread.

## 16. Technical Limits of Non-Blocking Retries

@RetryableTopic has limitations to check before choosing it:

| Limitation | Impact |
|---|---|
| Does not preserve original topic ordering | Later records can overtake retrying records |
| Does not support batch listeners | Cannot be applied directly to listeners receiving ConsumerRecords/List batches |
| Does not combine with container transactions | Non-blocking retry cannot participate in consume-process-commit container transactions |
| Requires retry/DLT topics | Increases topics, partitions, ACLs, retention, and operational overhead |
| Can cause retry storms | A recovering dependency may face simultaneous retries |
| Retries can replay side effects | Consumers/services must be idempotent |
| Delays depend on scheduler/backoff and consumer load | Actual retry timing may trail configured delay |
| DLT replay does not preserve ordering | Requires replay workflow and sequence guards |

Non-blocking retry is built for record listeners. If your application uses batch listeners, container transactions, or requires strict ordering, choose another strategy or design a custom flow after verifying your running Spring Kafka version's capabilities.

## 17. Comparing @RetryableTopic and DefaultErrorHandler

| Criterion | @RetryableTopic | DefaultErrorHandler Blocking Retry |
|---|---|---|
| Retry mechanism | Forwards failing record to retry topics | Retries inside the current container |
| Original partition | Continues reading after forwarding record | Blocked during retries |
| Ordering | May change | Better preserves partition order |
| Infrastructure | Requires retry topics and DLT | Can use a recoverer/DLT without separate delay topics for retries |
| Long backoff | Does not hold original partition while waiting | Partition remains blocked |
| Best suited for | Independent events where throughput must keep moving | Strict ordering or short-lived errors |

Example blocking retry with DefaultErrorHandler:

~~~java
import com.example.orders.event.OrderEvent;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.kafka.config.ConcurrentKafkaListenerContainerFactory;
import org.springframework.kafka.core.ConsumerFactory;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.kafka.listener.DeadLetterPublishingRecoverer;
import org.springframework.kafka.listener.DefaultErrorHandler;
import org.springframework.util.backoff.FixedBackOff;

@Configuration
public class BlockingRetryConfiguration {

    @Bean
    DefaultErrorHandler kafkaErrorHandler(
            KafkaTemplate<Object, Object> kafkaTemplate) {
        DeadLetterPublishingRecoverer recoverer =
                new DeadLetterPublishingRecoverer(kafkaTemplate);
        FixedBackOff backOff = new FixedBackOff(1000L, 2L);
        return new DefaultErrorHandler(recoverer, backOff);
    }

    @Bean
    ConcurrentKafkaListenerContainerFactory<String, OrderEvent> orderListenerFactory(
            ConsumerFactory<String, OrderEvent> consumerFactory,
            DefaultErrorHandler kafkaErrorHandler) {
        var factory =
                new ConcurrentKafkaListenerContainerFactory<String, OrderEvent>();
        factory.setConsumerFactory(consumerFactory);
        factory.setCommonErrorHandler(kafkaErrorHandler);
        return factory;
    }
}
~~~

This snippet retries twice after initial delivery, waiting one second each time; afterward the recoverer routes the record to a `.DLT`-suffixed topic under the default resolver. Listeners using this factory declare containerFactory = "orderListenerFactory". Check exception classification and seek/ack behavior for your Spring Kafka version.

## 18. Retries and Idempotency

A record can be redelivered when:

- The listener fails and Spring Kafka moves the record to a retry topic.
- A retry listener finishes processing yet dies before committing the offset.
- A DLT handler finishes processing yet dies before committing.
- Consumer group rebalance or process restart occurs.
- Operators replay the DLT.

Handlers must therefore be idempotent. A common pattern stores eventId in an inbox table with a unique constraint and updates business data in the same database transaction:

~~~sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Within the transaction:

1. Insert eventId using INSERT ... ON CONFLICT DO NOTHING.
2. If the insert succeeds, apply the side effect.
3. If eventId already exists, skip the side effect.
4. Commit the database transaction, then let the listener complete acknowledgment.

Do not split inbox insertion and business updates into two transactions. If an event is marked processed before the side effect commits, later retries would skip it even though business state was never updated.

## 19. Retries with External Services and Circuit Breakers

Retry topics should not be the sole protection for downstream dependencies. During a widespread HTTP service outage, retrying events can trigger a massive wave of calls once the service recovers.

Combine:

- Bounded timeouts for HTTP/databases.
- Circuit breakers to stop calling failing dependencies.
- Exponential backoff and jitter.
- Concurrency limits and bulkheads.
- Idempotency keys per eventId.
- Retry budgets and DLT routing when thresholds are exceeded.
- Rate limits when draining retry backlogs.

Never retry authentication errors, invalid payloads, or configuration errors indefinitely. Those require alerts and remediation rather than more attempts.

## 20. Observing the Retry Pipeline

Dashboards should track separate metrics for the main topic, retry topics, and DLT:

| Metric | Meaning |
|---|---|
| main_listener_success_total | Records processed successfully on the main topic |
| main_listener_failure_total | Failed records on the main topic |
| retry_publish_total | Records forwarded to retry |
| retry_consume_total | Records consumed by retry listeners |
| retry_topic_lag | Offset lag of retry consumers |
| retry_record_age | Age of the oldest retrying record |
| retry_attempt_count | Distribution of attempt counts |
| dlt_publish_total | Records moved to DLT |
| dlt_consumer_lag | Unprocessed/unaudited DLT backlog |
| dlt_handler_failure_total | Failures inside DLT handler |
| processing_latency | Business processing time |
| duplicate_event_total | Previously processed eventIds encountered |
| sequence_gap_total | Detected sequence gaps |

Main topic consumer lag may appear low while retry backlogs grow. Do not monitor only the main topic's group; monitor retry topics and the DLT as well. Alert on record age and backlog growth rate, not just raw offset totals.

## 21. Lab: Proving Non-Blocking Retries Alter Ordering

Objective: create a transiently failing event, verify it moves to a retry topic, and observe subsequent events still processing on the main topic.

### Step 1: Create Topics

Create orders.events and the retry/DLT topics matching the exact names your application generates. In a single-broker lab, replication factor can be 1; multi-broker environments require an appropriate replication factor.

### Step 2: Write a Failure-Simulating Service

~~~java
import com.example.orders.event.OrderEvent;
import com.example.orders.error.TemporaryPaymentException;
import org.springframework.stereotype.Service;

import java.util.Set;
import java.util.concurrent.ConcurrentHashMap;

@Service
public class OrderService {
    private final Set<String> failedOnce = ConcurrentHashMap.newKeySet();

    public void process(OrderEvent event) {
        if (event.sequence() == 10 && failedOnce.add(event.eventId())) {
            throw new TemporaryPaymentException(
                    "Simulated downstream timeout", null);
        }

        System.out.printf("PROCESSED order=%s sequence=%d eventId=%s%n",
                event.orderId(), event.sequence(), event.eventId());
    }
}
~~~

In this lab, failedOnce simulates an event failing once within the same process. Restarting the application resets this set; to simulate persistent or multi-attempt failures, use a database/test stub with explicit state.

### Step 3: Send Events Sharing a Key

Send sequences 10, 11, and 12 for the same orderId. Ensure the producer uses orderId as the Kafka key and sends in order.

### Step 4: Observe the Listener

Expected output:

- Sequence 10 fails initially and moves to the retry topic.
- The main topic proceeds to process sequences 11 and 12.
- After backoff, sequence 10 is retried and succeeds.
- Logs show completion order 11, 12, 10.

### Step 5: Test Strict Ordering

Replace @RetryableTopic with an appropriate blocking retry setup and re-run. When sequence 10 fails, the main topic partition waits for retries; sequences 11 and 12 are not processed until sequence 10 succeeds or recovers.

### Step 6: Verify DLT

Modify the service so sequence 10 always fails. After attempts exhaust, confirm the record appears on the DLT with its original eventId, key, and metadata. Fix the dependency and run a controlled replay.

### Step 7: Verify Duplicate Protection

Allow the listener to complete its side effect, then simulate stopping the process before offset confirmation. When the record redelivers, verify inbox/idempotency prevents applying the side effect twice.

## 22. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Retry topic not created | autoCreateTopics=false or missing Create ACL | Pre-provision topics and grant proper ACLs |
| Listener does not receive retry record | Retry topic missing partitions, group/container not started, or backoff not yet due | Inspect topics, assignments, timestamp headers, and retry lag |
| Record goes straight to DLT | Exception classified non-retryable or attempts exhausted | Check include/exclude and cause traversal |
| Later events process before failing event | Non-blocking retry freed the main partition | Switch to blocking retry or sequence-aware consumers |
| Retry backlog spikes | Dependency recovered and many records came due simultaneously | Add jitter, cap concurrency/rate, and monitor retry age |
| DLT handler loops | Handler failed before commit or side effect not idempotent | Add inbox/audit idempotency and explicit DLT error handling |
| Duplicate side effects | Replay/retry with non-idempotent business logic | Use eventId and unique constraints |
| Retry topic loses partition mapping | Incompatible partition counts or routing | Check partition counts, keys, and naming/topology |
| Listener startup fails with config error | Spring Kafka version does not support attribute or listener type | Check API version and batch/transaction restrictions |

## 23. Advanced Configuration and Official Documentation

For simple cases, placing @RetryableTopic directly on a @KafkaListener method suffices for Spring Kafka to create retry infrastructure and listeners. When shared configuration or custom components are needed, use a RetryTopicConfiguration bean or extend RetryTopicConfigurationSupport. In Spring Kafka 3.3, @EnableKafkaRetryTopic can bring retry infrastructure into the application context; if extending RetryTopicConfigurationSupport, do not also enable @EnableKafkaRetryTopic to avoid duplicate beans.

Pick only one global configuration mechanism. With multiple listeners on the same topic, standardize retry configurations and naming so annotations do not conflict or unintentionally share retry topics.

Reference documentation for Spring Kafka 3.3:

- [Non-Blocking Retries](https://docs.spring.io/spring-kafka/reference/3.3/retrytopic.html)
- [How the Pattern Works](https://docs.spring.io/spring-kafka/reference/3.3/retrytopic/how-the-pattern-works.html)
- [Configuration](https://docs.spring.io/spring-kafka/reference/3.3/retrytopic/retry-config.html)
- [Topic Naming](https://docs.spring.io/spring-kafka/reference/3.3/retrytopic/topic-naming.html)
- [DLT Strategies](https://docs.spring.io/spring-kafka/reference/3.3/retrytopic/dlt-strategies.html)

## 24. Completion Criteria

- Explain the difference between blocking and non-blocking retries.
- Configure @RetryableTopic with attempts and backoff.
- Classify retryable and non-retryable exceptions.
- Create and configure retry topics and DLTs.
- Preserve eventId, key, sequence, and original metadata across retries.
- Explain why non-blocking retries do not preserve ordering.
- Choose blocking retries or sequence guards when business rules require strict ordering.
- Handle DLT records and perform audited replays.
- Design idempotent consumers and monitor retry backlogs.
- State the batch listener and container transaction limitations of non-blocking retries.

## 25. Key Takeaways

| Concept | Role |
|---|---|
| @RetryableTopic | Routes failing records to retry topics for deferred processing |
| attempts | Total delivery attempts, including the initial attempt |
| Backoff | Wait interval between attempts |
| Retry topic | Holds records waiting for the next attempt |
| DLT | Isolates records that exhausted retries or are non-retryable |
| Non-blocking | Main topic continues processing subsequent records once a failing record is forwarded |
| Ordering limit | Later events can complete before a retrying event |
| Idempotency | Prevents duplicate side effects when events are redelivered |
| Sequence guard | Protects business ordering per aggregate |
| Blocking retry | Holds the partition while retrying failing records, better suiting strict ordering |

@RetryableTopic lets an application keep consuming when a record hits a transient error, at the trade-off that records may be processed out of their original order. Classify exceptions, set sensible attempts/backoff, provision retry/DLT topics, preserve eventId and sequence, and choose blocking retries or explicit ordering guards whenever strict ordering is required.
