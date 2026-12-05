# Dead-letter Exchange

In a RabbitMQ-based system, a message may arrive at a queue yet the consumer cannot process it. A schema-invalid payload, invalid business data, a persistently failing external dependency, or an expired message can all prevent successful processing. If the message keeps returning to the primary queue and gets redelivered endlessly, the consumer can get stuck on the same error and degrade processing of other messages.

A dead-letter exchange (DLX) provides a separate routing path for messages removed from a queue under specific conditions. RabbitMQ forwards that message to the configured exchange; the exchange continues routing to one or more target queues, typically a dead-letter queue (DLQ) for inspection, reconciliation, or controlled reprocessing.

In a Spring Modulith application, the DLX typically sits on the RabbitMQ side after an integration event has been externalized and placed into a queue. The Event Publication Registry tracks sending events from the application to the externalizer; the DLX handles messages already inside the broker that get dead-lettered during consumption. Understanding these two boundaries clarifies where to retry, observe, and recover.

## Objectives

After this lesson, you can:

- Explain DLX, DLQ, and the conditions under which RabbitMQ dead-letters messages.
- Declare exchanges, queues, bindings, and routing keys for a dead-letter flow.
- Choose queue policies or queue arguments to configure a DLX.
- Combine Spring AMQP listener retries with reject/nack to route messages to a DLQ.
- Distinguish retry queues, DLQs, and Spring Modulith's Event Publication Registry.
- Control dead-letter loops, message loss risks, and redrive procedures.
- Test and observe failed messages in operational environments.

## 1. How do DLX and DLQ work?

A DLX is an exchange that RabbitMQ uses to republish messages dead-lettered from a source queue. A DLQ is a queue that receives messages routed by that exchange. A DLX is not a queue storing messages and does not automatically create target queues.

A basic topology may include:

- Business exchange `orders.exchange` receiving order messages.
- Source queue `orders.events` receiving messages under routing key `orders.created`.
- Dead-letter exchange `orders.dlx` receiving dead-lettered messages.
- Dead-letter queue `orders.failed` receiving messages under routing key `orders.failed`.

```mermaid
flowchart LR
    P[Publisher / Spring Modulith] --> X[orders.exchange]
    X -->|orders.created| Q[(orders.events)]
    Q -->|reject, expiry, limit| D[orders.dlx]
    D -->|orders.failed| L[(orders.failed)]
    L --> O[Operator / controlled redrive]
```

The source queue holds messages waiting for consumer processing. When a message becomes a dead letter, RabbitMQ uses the configured DLX and routing key to route the message to the target queue. If the DLX lacks a matching binding, the message may not reach the intended DLQ.

| Term | Role |
|---|---|
| Business exchange | Receives messages from publishers and routes into processing queues |
| Source queue | Holds messages for normal consumer processing |
| DLX | Exchange receiving dead-lettered messages |
| DLQ | Queue storing failed messages after routing by the DLX |
| Routing key | Determines which exchange binding receives the message |
| Redrive | Process of resending messages from the DLQ after investigation or fix |

## 2. Conditions that cause RabbitMQ to dead-letter a message

RabbitMQ can dead-letter a message from a queue when one of the following occurs:

1. The consumer rejects the message with `requeue=false`.
2. The consumer nacks the message with `requeue=false`.
3. The message's time-to-live (TTL) expires in the queue.
4. The queue exceeds length or byte limits and the overflow policy drops messages per queue semantics.
5. A quorum queue exceeds the configured or RabbitMQ-version-applicable delivery limit.

Rejecting/nacking with `requeue=true` puts the message back into the source queue for redelivery; that action does not trigger the DLX. Therefore, if a consumer always requeues an unrecoverable error message, the message can loop endlessly and consume resources.

Not every consumer error automatically sends a message to a DLQ. The listener must end the delivery by rejecting/nacking without requeue, or the message must hit another dead-letter condition such as TTL or delivery limit. If the queue has no DLX configured, dead-lettered messages may be dropped instead of stored in a DLQ.

## 3. Declaring DLX topology with Spring AMQP

The example below creates a business direct exchange, a source queue, a direct DLX, and a DLQ. The source queue is configured to route dead-lettered messages to `orders.dlx` with routing key `orders.failed`:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersRabbitTopology {

    @Bean
    DirectExchange ordersExchange() {
        return new DirectExchange("orders.exchange", true, false);
    }

    @Bean
    DirectExchange ordersDeadLetterExchange() {
        return new DirectExchange("orders.dlx", true, false);
    }

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable("orders.events")
            .deadLetterExchange("orders.dlx")
            .deadLetterRoutingKey("orders.failed")
            .build();
    }

    @Bean
    Queue ordersDeadLetterQueue() {
        return QueueBuilder.durable("orders.failed").build();
    }

    @Bean
    Binding ordersBinding(Queue ordersQueue, DirectExchange ordersExchange) {
        return BindingBuilder.bind(ordersQueue)
            .to(ordersExchange)
            .with("orders.created");
    }

    @Bean
    Binding deadLetterBinding(
            Queue ordersDeadLetterQueue,
            DirectExchange ordersDeadLetterExchange) {
        return BindingBuilder.bind(ordersDeadLetterQueue)
            .to(ordersDeadLetterExchange)
            .with("orders.failed");
    }
}
```

In this example, `QueueBuilder.deadLetterExchange` and `deadLetterRoutingKey` declare the corresponding queue arguments. Exchange names and routing keys must match broker topology. When a queue already exists with different arguments, re-declaring it can fail with `PRECONDITION_FAILED`; queue configuration changes should be deployed with a plan.

For operational environments, RabbitMQ policies are often more flexible than hardcoding queue arguments in the application. Policies can be updated on the broker without redeploying the application or deleting the queue to re-declare it. Example policy applied to the queue named `orders.events`:

```bash
rabbitmqctl set_policy orders-dlx "^orders\\.events$" \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.failed"}' \
  --apply-to queues
```

Choose one authoritative configuration source for each queue. If both client-declared queue arguments and a policy set a value, RabbitMQ's precedence rules may prevent policy updates from taking effect as expected. Inspect the actual effective policy and queue arguments after deployment.

## 4. Configuring consumers to route failed messages to DLQ

With Spring AMQP, a listener can throw an exception when processing fails. `SimpleMessageListenerContainer` or the listener container factory decides whether the delivery is requeued or rejected. A retry interceptor can retry a few times within the same delivery; once exhausted, the recoverer rejects the message without requeue so RabbitMQ triggers the DLX.

```java
import org.springframework.amqp.rabbit.config.SimpleRabbitListenerContainerFactory;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.retry.RejectAndDontRequeueRecoverer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.amqp.rabbit.config.RetryInterceptorBuilder;
import org.springframework.retry.interceptor.RetryOperationsInterceptor;

@Configuration
class OrdersListenerConfiguration {

    @Bean
    RetryOperationsInterceptor ordersRetryInterceptor() {
        return RetryInterceptorBuilder.stateless()
            .maxAttempts(3)
            .backOffOptions(1_000, 2.0, 10_000)
            .recoverer(new RejectAndDontRequeueRecoverer())
            .build();
    }

    @Bean
    SimpleRabbitListenerContainerFactory rabbitListenerContainerFactory(
            ConnectionFactory connectionFactory,
            RetryOperationsInterceptor ordersRetryInterceptor) {
        var factory = new SimpleRabbitListenerContainerFactory();
        factory.setConnectionFactory(connectionFactory);
        factory.setAdviceChain(ordersRetryInterceptor);
        factory.setDefaultRequeueRejected(false);
        return factory;
    }
}
```

Listener handling the message:

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedConsumer {

    @RabbitListener(
        queues = "orders.events",
        containerFactory = "rabbitListenerContainerFactory"
    )
    void handle(OrderConfirmed message) {
        orderApplicationService.apply(message);
    }
}
```

In this configuration, `maxAttempts(3)` includes the initial attempt: at most three listener invocations within one retry interceptor cycle. Once exhausted, `RejectAndDontRequeueRecoverer` rejects the delivery without requeue. If the source queue has a valid DLX, RabbitMQ forwards the message to the DLQ.

`defaultRequeueRejected(false)` also causes exceptions escaping the listener without being handled by retry advice to be rejected rather than requeued. Classify errors carefully: permanent errors should go to the DLQ; transient errors should be retried with limits or use a retry queue with TTL. If you omit retry advice and set this default, even a brief transient error can be sent to the DLQ on the very first failure.

Spring AMQP also provides `AmqpRejectAndDontRequeueException` to request reject without requeue from a listener or recoverer. `ImmediateRequeueAmqpException` can request immediate requeue. Avoid infinite requeue for poison messages or data errors that cannot heal over time.

A stateless retry interceptor typically bounds attempts within a single delivery handled by the interceptor. If the consumer process dies, the broker redelivers the message and the application-side retry cycle can start over. When you need to bound deliveries across restarts, persist retry state durably or use quorum queue delivery limits according to the running RabbitMQ version and configuration.

## 5. Classifying errors before dead-lettering

Do not route every exception to the DLQ under the same rule. An appropriate policy should distinguish:

| Error type | Example | Handling approach |
|---|---|---|
| Transient errors | Service timeout, brief database disconnect | Retry with limits; if still failing, move to DLQ or retry queue |
| Data errors | Missing payload fields, incompatible schema | Reject without requeue and store in DLQ for investigation |
| Unprocessable business errors | Order already cancelled, invalid customer code | Move to DLQ or separate business workflow; do not retry indefinitely |
| Configuration errors | Wrong credentials, missing exchange or binding | Operational alerts; DLQ only holds messages if the broker received them and dead-letter queue is configured |
| Exceeded delivery count | Consumer repeatedly crashes or fails to ack | Apply appropriate delivery limit, especially with quorum queues |

A DLQ is a quarantine for messages needing investigation, not an automatic error fixer. Every message in a DLQ needs a decision workflow: fix data and redrive, fix consumer and replay, route to manual handling, or discard in a controlled manner per retention policy.

## 6. Retry queues and DLQs solve two different problems

A retry queue is used to delay a retry when an error is likely to resolve on its own. A DLQ is used to hold messages removed from normal processing flow that require investigation or controlled action.

A TTL-based retry model can work as follows:

1. Consumer receives a message from `orders.events` and fails processing.
2. Application or recoverer forwards the message to `orders.retry`.
3. Retry queue holds the message for a defined TTL.
4. When TTL expires, the retry queue dead-letters the message back to the business exchange with the primary queue's routing key.
5. If the message still fails after exhausting the retry budget, route it to `orders.failed` via the final DLX.

```mermaid
flowchart LR
    X[orders.exchange] --> Q[(orders.events)]
    Q -->|temporary failure| R[(orders.retry)]
    R -->|TTL expires| X
    Q -->|attempts exhausted / permanent error| D[orders.dlx]
    D --> L[(orders.failed)]
```

A retry queue needs its own TTL and dead-letter route. For example, a retry queue can be declared with `x-message-ttl` and `x-dead-letter-exchange` pointing back to the business exchange. Set the routing key back to the primary queue and store attempt counts in reliable metadata. Once the limit is exceeded, route the message to the final DLQ instead of returning to the primary queue forever.

Do not create a loop `orders.failed` → `orders.exchange` → `orders.events` → `orders.failed` without bounds and attempt tracking. RabbitMQ has cycle detection for certain dead-letter loops and may drop messages in cycles without rejects; do not rely on that mechanism as a retry policy. Use explicit attempt counts, delay durations, and redrive state.

## 7. Dead-letter metadata and message investigation

RabbitMQ adds an `x-death` header when a message is dead-lettered. This header contains dead-letter history, including source queue, exchange, routing key, reason, and timestamp. Repeated dead-letters with the same queue and reason can be merged into one entry with an incrementing counter.

Common reason values include:

- `rejected`: consumer rejected or nacked without requeue.
- `expired`: message or queue TTL expired.
- `maxlen`: queue exceeded length or byte limit.
- `delivery_limit`: message exceeded quorum queue delivery limit.

When investigating a DLQ, preserve both broker headers and application metadata such as event ID, correlation ID, schema version, aggregate ID, and occurrence timestamp. `x-death` helps understand which queues a message traversed and why it was dead-lettered; event ID links it to producer and consumer logs.

Do not arbitrarily modify or strip history headers when redriving. If creating a new message after fixing a payload, keep the original event ID or add a separate redrive ID so both the original message and the replay can be traced.

## 8. Reliability when RabbitMQ forwards messages to a DLX

An important detail in RabbitMQ is that default dead-lettering does not always guarantee the message is safely confirmed by the target exchange. With standard dead-lettering, RabbitMQ may republish the message internally without using publisher confirms to the destination. If the target exchange does not exist or the target queue is unavailable, the message may be lost during dead-lettering.

With quorum queues, RabbitMQ supports an at-least-once dead-lettering strategy in supporting versions. This configuration requires a quorum queue, `dead-letter-strategy=at-least-once`, `overflow=reject-publish`, and a declared DLX. Check documentation for the running RabbitMQ version before enabling; this strategy keeps messages waiting until the destination confirms, though it can consume extra resources when the destination is down.

This leads to several principles:

- Declare the DLX and DLQ bindings before bringing the source queue into service.
- Monitor target queue status, backlog counts, and alert when the DLQ fails to receive messages.
- Choose classic or quorum queues based on storage and delivery guarantees.
- If zero message loss during dead-lettering is required, verify and configure at-least-once dead-lettering for compatible quorum queues.
- Test scenarios where the DLX or DLQ is temporarily unavailable.

Publisher confirms for messages sent by the application to the business exchange and dead-lettering from the source queue are two separate legs. A successful publisher confirm does not automatically prove every subsequent dead-letter transition will succeed safely. If a publication must only complete after broker confirmation, enable publisher confirms and handle callbacks/confirms before treating the send as successful; a normal return from a send call may only indicate the client accepted the operation.

## 9. DLX in the Spring Modulith flow

When Spring Modulith externalizes an application event via the AMQP adapter, the adapter sends the message to RabbitMQ per target and routing configuration. The Event Publication Registry tracks when the externalizer finishes sending the message. Once the adapter's send call completes per configured semantics, the externalization publication can be marked complete. Treat this as broker confirmation only when publisher confirms are enabled and confirm results are awaited and checked.

Afterward, RabbitMQ routes the message to the consumer queue. If the consumer rejects the message without requeue or the message TTL expires, the broker can route the message via the DLX. A message appearing in the DLQ does not automatically mark the original Spring Modulith publication incomplete; the registry tracks the send leg from the application, not the entire processing lifecycle in external consuming systems.

Therefore, monitor separately:

| Stage | Signals to observe |
|---|---|
| Spring Modulith externalization | Incomplete publications, send errors, resubmission counts |
| RabbitMQ source exchange/queue | Publish rate, unroutable messages, ready/unacked counts |
| Consumer | Success rate, retries, reject/nack counts, processing duration |
| DLX/DLQ | Dead-lettered count, `x-death` reasons, message age, redrives |

If the application uses a persistent Event Publication Registry, the registry can help recover errors sending to the broker. DLX/DLQ helps operations investigate errors occurring after the message reached the queue. Both mechanisms complement each other and need dashboards or correlated logs linking event IDs across stages.

## 10. Redrive procedure from a DLQ

Do not automatically replay the entire DLQ back into the primary queue on an infinite schedule. Before redriving, identify the root cause of the dead-letter and confirm the issue is fixed. A safe redrive procedure may include:

1. Read the message along with `x-death`, event ID, and correlation ID.
2. Classify the failure: data, schema, consumer bug, dependency, or topology.
3. Fix the root cause or repair the payload via a controlled process.
4. Confirm the updated consumer can process the message and idempotency still prevents duplicate effects.
5. Resend in small batches with rate limits and monitor outcomes.
6. Record who triggered the redrive, timestamp, reason, and success/failure counts.
7. Retain or archive the original message per audit and retention policies.

If the payload cannot be safely repaired or the business action is no longer valid, move to manual handling or close out per business procedures. Do not delete a DLQ before determining what data must be retained and audit requirements.

## 11. Testing DLX and DLQ

Testing should cover broker topology, listener behavior, and recoverability. A mock listener does not prove exchanges, bindings, or dead-letter policies are correct.

| Scenario | What to verify |
|---|---|
| Listener rejects without requeue | Message routes to DLX and DLQ under the right routing key |
| Listener nacks with requeue=true | Message returns to source queue, does not enter DLQ immediately |
| Message TTL expires | Message is dead-lettered with reason `expired` |
| Queue exceeds limit | Dead-letter/overflow behavior matches queue configuration |
| Retry interceptor exhausted | Recoverer rejects without requeue and message goes to DLQ |
| Wrong DLX or missing binding | Test detects message failing to reach target queue |
| DLQ temporarily unavailable | Message loss or retention behavior matches queue type and dead-letter strategy |
| Redrive | Message returns to processing with rate limits and idempotent consumer |
| Spring Modulith emits event | Registry reflects externalization outcome; DLQ is observed independently |

With Testcontainers RabbitMQ or an equivalent test broker, declare exchanges, queues, and bindings matching production. Publish a message with a known event ID, trigger a listener reject, then read the DLQ and verify both payload and `x-death`. Use bounded timeouts when awaiting messages; do not use fixed sleeps to guess when the broker finishes.

## 12. Observability and alerting

A DLQ should be treated as an operational queue with an owner. Monitor at minimum:

- Ready and unacked message counts in the source queue.
- Message count in the DLQ and growth rate over time.
- Age of the oldest message in the DLQ.
- Distribution of `x-death.reason`, source queues, and event types.
- Consumer reject, nack, redelivery, and retry exhaustion rates.
- Redrive counts and redrive success rate.
- Status of exchanges, bindings, queues, and dead-letter policies.

Alert when the DLQ receives new messages or grows rapidly, when message age exceeds business thresholds, or when the source queue experiences abnormal redeliveries. Logs should include event ID, source queue, DLX target, routing key, `x-death.reason`, and correlation ID. Avoid logging sensitive payloads and avoid using event IDs as high-cardinality metric labels.

## 13. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Rejecting without requeue when queue has no DLX | Messages may be discarded | Declare DLX, DLQ, and bindings before running consumers |
| DLX exists but binding is missing | Messages do not reach expected DLQ | Verify routing keys and actual topology |
| Always requeuing failed messages | Redelivery loop and consumer resource exhaustion | Bounded retries then reject without requeue |
| Retry queue looping back to primary queue endlessly | Failed messages repeat forever | Limit attempts and move to a final DLQ |
| Uncontrolled automatic DLQ replay | Creates dead-letter loops and traffic spikes | Approved, batched, rate-limited redrives |
| Assuming publisher confirms protect the DLX | Messages can be lost during dead-lettering | Choose suitable dead-letter strategy, test DLX unavailable |
| Treating DLQ as long-term storage | DLQ grows unbounded and becomes hard to manage | Establish retention, archiving, and clear ownership |
| Confusing DLQ with publication registry | Investigating the wrong failure stage | Observe registry, source queue, and DLQ separately |

## 14. Decision workflow

```mermaid
flowchart TD
    A[Consumer receives message] --> B[Execute processing]
    B --> C{Processing succeeded?}
    C -->|Yes| D[ACK]
    C -->|No| E{Retryable error?}
    E -->|Yes| F{Budget remaining?}
    F -->|Yes| G[Retry or route to retry queue]
    G --> B
    F -->|No| H[Reject/NACK without requeue]
    E -->|No| H
    H --> I[Dead-letter exchange]
    I --> J[Dead-letter queue]
    J --> K[Investigate and controlled redrive]
```

A DLX is the mechanism for isolating messages that can no longer proceed on the source queue. Design clear topology and bindings, classify errors before retrying, reject without requeue once the budget is exhausted, and operate the DLQ as an owned workflow. In a Spring Modulith system, monitor the Event Publication Registry for the externalization leg and monitor DLX/DLQ for the RabbitMQ consumption leg so you can pinpoint root causes accurately and recover safely.

## References

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [Spring AMQP — Exception Handling](https://docs.spring.io/spring-amqp/reference/amqp/exception-handling.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
