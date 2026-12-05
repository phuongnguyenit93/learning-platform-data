# Retries with RabbitMQ in Spring AMQP

When delivering events via RabbitMQ, failures can occur when the producer sends a message, when the broker routes the message, or when the consumer processes the message. A solid retry strategy must identify the right failure stage, distinguish transient errors from errors that will not resolve on their own, and bound the number of attempts. If every error is requeued or resent infinitely, one failing message can occupy workers, create a high-load loop, and block other messages from being processed.

In a Spring Modulith application, application events and the Event Publication Registry manage the publication lifecycle on the application side. Spring AMQP and RabbitMQ handle message transport, acknowledgements, and dead-letter routing. Retries must bridge these two layers: knowing when a publication has been confirmed by the broker, when a consumer has processed it successfully, and when an event should be quarantined for investigation.

## 1. Determining which stage to retry

An AMQP flow typically has the following steps: the application constructs a message, sends it to an exchange, the broker routes it to a queue, the consumer receives the message, the listener processes it, and the broker receives an acknowledgement or rejection. Retries at each step have different semantics.

```mermaid
flowchart TD
    A[Application event] --> B[Spring AMQP publisher]
    B --> C[RabbitMQ exchange]
    C --> D{Matching queue?}
    D -->|Yes| E[Queue]
    D -->|No| F[Publisher return if mandatory]
    E --> G[Consumer listener]
    G --> H{Processing succeeded?}
    H -->|Yes| I[Ack]
    H -->|Transient error| J[Bounded retry]
    H -->|Unrecoverable error| K[Reject without requeue]
    J --> G
    K --> L[Dead-letter exchange/queue]
```

| Stage | Detection mechanism | Retry direction |
|---|---|---|
| Producer send | Exception on publish, publisher confirm nack, or timeout | Retry sending per publisher policy; keep event ID stable |
| Routing | Message reaches no queue; publisher return when `mandatory` is enabled | Fix exchange, routing key, or binding; do not retry blindly |
| Consumer processing | Listener throws an exception before ack | Retry listener with limits or requeue per policy |
| Unprocessable message | Retries exhausted or unrecoverable error | Reject without requeue and route through DLX/DLQ |
| Post-incident recovery | Message sits in DLQ or publication remains incomplete | Investigate, fix root cause, then perform controlled replay |

Do not use a single retry mechanism for all stages. For example, listener retries cannot fix a message that was never routed to a queue; publisher confirms likewise do not tell whether the listener completed business processing successfully.

## 2. Classifying errors before retrying

Retrying is only useful when a subsequent attempt has a chance of succeeding. Classify exceptions and define a policy for each group:

| Error group | Example | Typically suitable policy |
|---|---|---|
| Transient infrastructure | Broker disconnect, closed channel, network timeout | Retry with backoff and attempt limit |
| Transient resource | Database deadlock, brief connection pool exhaustion | Retry with backoff; check timeouts and load |
| Rate limit / overload | Target system returns throttling or slows down | Throttle rate, backoff, and bound concurrency |
| Invalid data | Missing required fields, bad format, business rule violation | Do not retry indefinitely; route to DLQ or error workflow |
| Unsupported schema | Event version newer than consumer | Quarantine and deploy compatible consumer |
| Configuration / permissions | Wrong credentials, ACL, exchange, or binding | Alert and fix configuration; rapid retries will not help |

You can define business exceptions to express retryability explicitly. For instance, `TemporaryDependencyException` can be retried, whereas `InvalidOrderEventException` should be treated as unrecoverable. Avoid catching every `Exception` and retrying uniformly, as that obscures root causes and can stall the queue.

## 3. Publisher retries and publisher confirms

On the producer side, distinguish three outcomes:

1. The send command cannot execute due to connection or channel errors: the application may receive an exception immediately or an error during publishing.
2. The broker confirms receipt of the publish via publisher confirms: the producer knows the broker processed the publish per confirm semantics.
3. The message is not routed to any queue: if mandatory is enabled and a returns callback is configured, the producer can be notified of the returned message.

A publisher confirm ACK does not mean the consumer has processed the message. Confirm NACKs or timeouts must also be interpreted according to actual state: in some timeout scenarios, the broker may have received the message while the producer never received the confirm. Resending can produce duplicates, so event IDs must remain stable and consumers must be idempotent.

With Spring AMQP, `RabbitTemplate` supports sending messages and publisher confirms/returns when the connection factory is configured accordingly. Illustrative example sending with correlation data:

```java
CorrelationData correlation = new CorrelationData(event.eventId().toString());

rabbitTemplate.convertAndSend(
    "orders.exchange",
    "order.completed",
    message,
    correlation
);

correlation.getFuture().whenComplete((confirm, error) -> {
    if (error != null) {
        log.error("Publisher confirm failed: eventId={}", event.eventId(), error);
        return;
    }

    if (!confirm.isAck()) {
        log.error(
            "Broker NACK: eventId={}, reason={}",
            event.eventId(),
            confirm.getReason()
        );
        return;
    }

    log.info("Broker confirmed eventId={}", event.eventId());
});
```

This example uses the correlated confirm API available in modern Spring AMQP versions; verify your dependency version and enable the corresponding publisher confirm type. If unrouted message detection is needed, enable `mandatory` and register a returns callback. Confirm and return are two distinct signals: a message can be confirmed by the broker yet still have no receiving queue if the application does not track returned messages.

Connection factory configuration typically needs correlated publisher confirms and publisher returns enabled. Property names or configuration mechanisms can vary by Spring Boot/Spring AMQP version; verify against the exact version running. Placing the event ID in `CorrelationData` helps link confirm outcomes back to the original publication.

### 3.1. Retrying when publish fails

You can use Spring Retry with `RetryTemplate` or application-layer retries when publish operations throw transient errors. Clearly define what counts as failure: publish call errors, NACKs, returned messages, or confirm timeouts. If a callback only logs a NACK without propagating the outcome back to the publication management flow, the application may erroneously mark the publication complete.

Do not hold a database transaction open while waiting on network calls or extended retries. For durable publications, persist the pending-retry state and perform resends via an appropriate worker. If a confirm timeout leaves the outcome indeterminate, resending can create duplicates; never generate a new event ID for the same business event.

## 4. Consumer acknowledgements and requeue

RabbitMQ delivers messages to consumers and waits for acknowledgements to know when processing is done. In Spring AMQP, the listener container manages acknowledgements according to `AcknowledgeMode`.

- `AUTO`: container acks after the listener completes successfully; if the listener throws an exception, the container applies reject/requeue rules.
- `MANUAL`: listener or application code is responsible for ack/nack via the channel; must ensure ack only happens after required work completes.
- `NONE`: broker does not wait for consumer acknowledgement; the message is treated as acked upon delivery to the consumer. This mode is unsuitable if retries on processing errors are needed.

Spring AMQP's `AUTO` name means the container manages acknowledgements automatically, unlike `autoAck=true` at the AMQP basic.consume level. When processing messages requiring reliability, typically use `AUTO` or `MANUAL` with clear rules.

When a listener fails, the message can be rejected/nacked with `requeue=true` or `requeue=false`. Requeue puts the message back into the queue for redelivery. If a deterministic error always recurs, continuous requeuing creates a hot loop and delays other messages. For unrecoverable errors, reject without requeue so the broker dead-letters the message if the queue has a DLX configured.

In Spring AMQP, `defaultRequeueRejected` controls default behavior when a listener throws an exception. Default values and how special exceptions affect requeue behavior must be verified per version and container. `AmqpRejectAndDontRequeueException` can be thrown to request rejection without requeue.

## 5. Listener retries with Spring Retry

A common approach is attaching retry advice to the listener container. The retry interceptor re-invokes the listener within the same delivery attempt before falling back to recovery. Example:

```java
@Bean
RetryOperationsInterceptor rabbitRetryInterceptor() {
    return RetryInterceptorBuilder.stateless()
        .maxAttempts(4)
        .backOffOptions(1_000, 2.0, 10_000)
        .recoverer(new RejectAndDontRequeueRecoverer())
        .build();
}

@Bean
SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
        ConnectionFactory connectionFactory,
        RetryOperationsInterceptor rabbitRetryInterceptor) {
    var factory = new SimpleRabbitListenerContainerFactory();
    factory.setConnectionFactory(connectionFactory);
    factory.setAdviceChain(rabbitRetryInterceptor);
    factory.setDefaultRequeueRejected(false);
    return factory;
}
```

This is an example configuration for Spring AMQP with Spring Retry; declare the corresponding dependencies and imports. `maxAttempts(4)` includes the initial call, meaning up to four listener executions within a single message delivery. `backOffOptions(1_000, 2.0, 10_000)` configures exponential backoff capped at 10 seconds. `RejectAndDontRequeueRecoverer` rejects the message once retries are exhausted so a DLX can receive the message if the queue is configured for dead-lettering.

Without a configured DLX, rejecting without requeue can drop the message. Therefore, design the dead-letter topology before enabling this recovery strategy in production.

### 5.1. Stateless and stateful retries

**Stateless retry** performs attempts within a single listener invocation. It fits when operations can be repeated immediately without preserving retry state across multiple message deliveries.

**Stateful retry** stores retry state keyed by message across redeliveries. It is useful when processing must roll back a transaction before the message is redelivered, but requires a stable message identifier to look up state accurately. Without a stable message ID or key, stateful retry may fail to recognize the same message.

Do not pick stateful retry just because you want multiple retries. Evaluate transaction boundaries, listener containers, message IDs, redelivery behavior, and retry state storage capacity.

## 6. Backoff, jitter, and retry limits

Aggressive retries amplify load on brokers, databases, and struggling dependencies. Exponential backoff increases wait intervals between attempts:

```text
delay = min(max_delay, initial_delay * multiplier^(attempt - 1))
```

Random jitter can be added so multiple consumers do not retry at the exact same moment. For example, with `initial_delay=1s`, multiplier `2`, and `max_delay=10s`, wait intervals grow roughly 1s, 2s, 4s, then 8s; subsequent attempts are capped at 10s.

Choose `maxAttempts`, wait intervals, and total retry duration based on the event's SLA. A message that should be processed within seconds should not be retried for hours without alerting. Also limit concurrency so retries do not exhaust all listener threads.

Backoff in a retry interceptor typically runs inside the current processing attempt and holds the message unacked while waiting. For long delays or high load, consider delayed retry queues/TTL instead of blocking consumer threads. Each approach involves trade-offs in ordering, queue topology, and dead-letter cycles.

## 7. Dead-letter exchanges and dead-letter queues

A dead-letter exchange (DLX) receives messages dead-lettered from a source queue. A message can be dead-lettered when a consumer rejects/nacks with `requeue=false`, its TTL expires, the queue exceeds limits, or under other RabbitMQ dead-letter conditions.

An illustrative topology:

```mermaid
flowchart LR
    A[orders.queue] -->|reject without requeue| B[orders.dlx]
    B --> C[orders.dlq]
    C --> D[Investigation and controlled replay]
```

Example declaring queues and bindings with Spring AMQP:

```java
@Bean
Queue ordersQueue() {
    return QueueBuilder.durable("orders.queue")
        .deadLetterExchange("orders.dlx")
        .deadLetterRoutingKey("orders.failed")
        .build();
}

@Bean
DirectExchange ordersDeadLetterExchange() {
    return new DirectExchange("orders.dlx");
}

@Bean
Queue ordersDeadLetterQueue() {
    return QueueBuilder.durable("orders.dlq").build();
}

@Bean
Binding ordersDeadLetterBinding() {
    return BindingBuilder.bind(ordersDeadLetterQueue())
        .to(ordersDeadLetterExchange())
        .with("orders.failed");
}
```

This is an illustrative topology configuration. For operational environments, decide who manages exchanges/queues, declaration permissions, durability, TTL, max length, queue type, and dead-letter policies. RabbitMQ supports configuring DLX via queue arguments or policies; policies are often more flexible when changing settings without redeploying applications. If a queue was already declared with different arguments, incompatible re-declarations can cause `PRECONDITION_FAILED`.

A DLQ is not an unmanaged indefinite storage bin. Establish retention, volume alerts, root-cause triage workflows, and access controls. Never automatically replay the entire DLQ continuously, as that can recreate the original failure or cause duplicate business effects.

## 8. Delayed retries via TTL and dead-letter routing

When you want to avoid tying up listener threads while waiting out backoff, you can route messages to a retry queue with a TTL. Once the TTL expires, the retry queue dead-letters the message back to the original processing exchange/queue.

```mermaid
flowchart TD
    A[orders.queue] -->|reject or forward to retry| B[orders.retry.exchange]
    B --> C[orders.retry.10s]
    C -->|TTL expires, DLX| D[orders.exchange]
    D --> E[orders.queue]
    A -->|retries exhausted| F[orders.dlx]
    F --> G[orders.dlq]
```

You can create multiple retry queues with different TTLs, such as 5 seconds, 30 seconds, and 2 minutes. On each retry, increment an attempt counter in headers or application metadata, keep the event ID unchanged, and check the limit before routing into the next retry queue.

RabbitMQ adds the `x-death` header when a message is dead-lettered. This header is helpful for inspecting historical queues, reasons, and dead-letter counts. However, avoid relying solely on `x-death` as a business retry counter if the topology involves multiple dead-letter cycles; explicitly define which queues, reasons, and attempts are counted.

TTL queues do not guarantee millisecond-exact redelivery timing. In queues with many messages, an expired message may only be dead-lettered when it reaches the head of the queue per queue semantics. If exact per-message delays are needed, consider an environment-compatible delayed message plugin or a dedicated scheduler; verify support status and operational stability before depending on a plugin.

## 9. Poison messages and redelivery limits

A poison message is a message that always fails consumer processing, such as a schema-invalid payload, data violating invariants, or an unsupported event version. With infinite `requeue=true`, the message can cycle back into the queue endlessly and burn resources without making progress.

To prevent loops:

- Classify exceptions to identify which errors are retryable.
- Configure maximum attempts or a processing deadline.
- Once retries are exhausted, reject without requeue to route the message to the DLQ.
- Record event ID, exception type, queue, attempt, and failure timestamp.
- Preserve the original payload in a controlled manner for investigation.
- Replay only after fixing the offending data, schema, or code.

Some RabbitMQ versions and queue types provide built-in poison message handling or delivery limits, especially quorum queues. This acts as a broker-side safeguard; verify the exact version, queue type, and settings. Do not confuse broker delivery limits with application retry interceptors: both layers can interact and yield a different total delivery count than expected.

## 10. Idempotency upon message redelivery

RabbitMQ generally provides at-least-once delivery when consumer acknowledgements are used. If a listener commits database changes and then the application loses connection before acking, the broker can redeliver the message. Retries can also cause the same event to be processed multiple times.

Consumers need idempotency keyed by event ID. An illustrative Inbox table:

```sql
CREATE TABLE processed_event (
    consumer_name VARCHAR(200) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMP NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
```

In the same transaction as business updates, the consumer writes the event ID into the Inbox. If the ID already exists, skip repeating business effects and complete acknowledgement. If it does not exist yet, apply business changes and commit both.

If the Inbox commits separately from business updates, an event may be marked processed even though business effects failed. If business updates commit before the Inbox, a message redelivery can trigger duplicate side effects. For side effects outside the database, pass an idempotency key to the target system if supported or persist state for reconciliation.

Never treat publisher confirms, consumer acks, or DLQs as exactly-once mechanisms. They solve different parts of the pipeline. Idempotency is a mandatory consumer responsibility for safely handling duplicates and replays.

## 11. Combining retries with Spring Modulith Event Publication Registry

The Spring Modulith Event Publication Registry tracks application event publications to listeners and helps identify incomplete publications according to the persistence implementation in use. RabbitMQ publisher confirms indicate the broker processed the publish; consumer acknowledgements indicate the consumer confirmed the message. These three states are not equivalent.

When externalizing events to RabbitMQ, clearly define:

- When is a publication marked complete: after `RabbitTemplate` returns, after publisher confirm ACK, or after consumer completion?
- How are publisher NACKs, mandatory returns, or confirm timeouts translated into error states?
- If the broker received a message while the application missed the confirm, the publication may be re-sent; consumers must be idempotent.
- Whether internal listener failures affect separate externalization publications, depending on integration setup and registered listeners.
- Spring Modulith and Spring AMQP retry/recovery mechanisms may overlap; avoid unbounded retries at both layers.

The Event Publication Registry does not replace RabbitMQ DLX/DLQ. The registry stores publication state on the application side; the DLQ holds dead-lettered messages on the broker side. Establish a reconciliation process linking event IDs in the registry, publisher confirms, and messages in the DLQ for full investigation.

If using Spring Modulith's built-in integration, check delivery confirmation semantics and extension points for the exact version. If building a custom adapter, only complete the publication once the defined send condition is satisfied; never swallow callback errors or mark success before confirms are processed.

## 12. Retries with transactions and stateful processing

When a listener runs inside a transaction, an error can mark the transaction for rollback. If retried immediately within the same transaction, the next attempt might reuse a rollback-only transaction or hold resources longer than intended. Order retry advice, transaction interceptors, and listener containers properly so each attempt gets an appropriate transaction boundary.

Some cases require stateful retry: the message must be rolled back and redelivered so the next attempt runs in a fresh transaction. In that case, the message needs a stable key, usually based on message ID. Verify redelivery counts, retry caches, transaction managers, and container behavior under actual configuration.

Do not use `MANUAL` acknowledgement and ack before the database transaction commits. If acking before commit and the transaction rolls back, the broker has already removed the message from the queue while business changes were never saved. With manual ack, only ack after mandatory work has completed; if atomicity between DB and broker is required, design outbox/inbox patterns or properly scoped transaction coordination.

## 13. Backpressure, concurrency, and fairness

Retries are not just about attempt counts. A consumer with excessive concurrency can overload databases or dependent services; overly low concurrency causes queue backlogs to grow. Prefetch dictates how many unacked messages the broker can deliver ahead to a consumer. Large prefetch can raise throughput, yet also leaves many messages stuck on a slow consumer.

When tuning:

- Choose prefetch based on processing duration and message size.
- Cap concurrency according to database and downstream service capacity.
- Prevent long-running retries from starving all listener threads.
- Monitor ready messages and unacknowledged messages separately.
- Separate queues or consumer groups for workloads with different SLAs.
- Consider delayed retry queues to move waiting messages out of the primary processing flow.

If a particular event type starts failing en masse, throttling consumption or pausing the consumer can be safer than continuing retries that overload the system. Pausing/resuming requires clear alerts, designated owners, and explicit resumption criteria.

## 14. Testing retries and dead-lettering

Testing must cover both producer and consumer, verifying messages are neither lost nor processed repeatedly on error.

| Scenario | What to verify |
|---|---|
| Successful publish | Broker confirm is received and publication lifecycle updates properly |
| Publish NACK or timeout | Failure is observed and retried per policy |
| Unrouted message | Mandatory return is detected; mapping is corrected |
| Transient listener failure | Bounded retries occur, followed by successful processing |
| Permanent listener failure | No infinite requeue; message enters DLQ |
| Retries exhausted | Recovery strategy is invoked properly |
| TTL retry queue | Message returns to main flow per defined topology |
| Consumer dies before ack | Message is redelivered and idempotency prevents duplicate effects |
| Database rollback | Message is not prematurely acked before commit |
| Replay from DLQ | Event ID stays intact and consumer processes safely |
| Broker or downstream overload | Backoff, prefetch, and concurrency keep load within bounds |

In unit tests, verify exception classification, retry policies, and mappings. In integration tests, use a RabbitMQ test broker or Testcontainers to test real confirms, returns, ack/nack, DLX, TTL, and redelivery. Never mock `RabbitTemplate` alone and conclude the broker routed or dead-lettered properly.

## 15. Observability and operations

Monitor at least these metrics:

- Publisher confirm ACK/NACK counts and confirm timeouts.
- Returned message counts due to unroutability.
- Ready messages, unacknowledged messages, and consumer utilization.
- Retry counts, redelivered message counts, and messages entering the DLQ.
- Age of the oldest message in the primary queue, retry queue, and DLQ.
- Listener processing latency and failure rate by event type.
- Incomplete publication counts in the Event Publication Registry.
- Replay counts and replay outcomes.

Logs should contain event ID, message ID, exchange, routing key, queue, attempt, redelivered flag, exception type, and correlation/trace ID. Do not log credentials or sensitive payloads. Keep metric label cardinality bounded; never attach order IDs or customer IDs as unbounded labels.

Alert when the DLQ spikes, queue backlog crosses thresholds, confirm NACK/timeouts climb, returned messages appear, or incomplete publications linger too long. Dashboards should distinguish producer, routing, listener, and dependency errors so on-call engineers know where to intervene.

## 16. Retry design checklist

- [ ] Distinguish publisher retries, consumer retries, and delayed retries.
- [ ] Classify transient vs. permanent exceptions.
- [ ] Configure and monitor publisher confirms and returns properly.
- [ ] Keep correlation/event IDs stable across retries and replays.
- [ ] Consumer acknowledgement occurs only after essential work completes.
- [ ] Bound requeues; poison messages do not loop endlessly.
- [ ] Backoff, jitter, max attempts, and total retry time align with SLAs.
- [ ] DLX/DLQ have bindings, retention, access controls, and investigation procedures.
- [ ] TTL retry queues have clear topology and attempt counters if used.
- [ ] Consumers are idempotent to handle redeliveries and replays.
- [ ] Transaction boundaries do not ack before database commits.
- [ ] Spring Modulith Registry and RabbitMQ confirms/DLQ maintain distinct semantics and are reconciled clearly.
- [ ] Prefetch/concurrency do not overload dependencies.
- [ ] Integration tests exist for confirms, returns, nacks, redelivery, DLX, and replay.
- [ ] Metrics, logs, and alerts exist for backlog, retries, and DLQ.

Retries with RabbitMQ require combining publisher confirms, consumer acknowledgements, retries with backoff, and dead-letter routing. Publisher confirms verify the broker handled the publish; consumer acks verify the listener completed per configuration; DLQs hold unprocessable messages for investigation. Keeping event IDs stable, bounding retries, and making consumers idempotent allow application event flows to recover from failures without creating infinite loops or duplicate business effects.
