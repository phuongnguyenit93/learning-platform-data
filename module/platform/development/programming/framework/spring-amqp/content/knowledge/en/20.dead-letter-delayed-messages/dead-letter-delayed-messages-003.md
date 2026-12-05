# Declaring a Dead Letter Exchange via policy or queue arguments in Spring AMQP

## 1. Goal and context

When integrating RabbitMQ with **Spring AMQP**, a message that fails processing sometimes should not be put back onto the main queue indefinitely. We can configure a **Dead Letter Exchange (DLX)** so RabbitMQ routes that message to another exchange, typically leading to a **Dead Letter Queue (DLQ)** for investigation, reprocessing, or alerting.

After this lesson, you will be able to:

- Distinguish a **DLX** (the exchange receiving dead-lettered messages) from a **DLQ** (the queue receiving messages after exchange routing).
- Declare a DLX for a queue using a **RabbitMQ policy** or **optional arguments** when declaring the queue in Spring AMQP.
- Explain the precedence rule when both a policy and queue arguments configure a DLX, and the impact on changing configuration in a running environment.
- Create the topology, test a case where a consumer rejects a message, verify the result, and recognize common operational errors.

Running example: an order-processing system receives messages from `orders.events` into `orders.work`. Unprocessable messages go through `orders.dlx` into `orders.dead`.

```mermaid
flowchart LR
    P["Producer / RabbitTemplate"] -->|"orders.created"| E["Direct exchange<br/>orders.events"]
    E -->|"orders.created"| W["Work queue<br/>orders.work"]
    W -->|"Dead-letter: reject, TTL, limits"| X["Direct DLX<br/>orders.dlx"]
    X -->|"orders.failed"| D["DLQ<br/>orders.dead"]
```

**Key takeaway:** A DLX **does not automatically create a DLQ**. A DLX is still a regular RabbitMQ exchange; you must declare the exchange, target queue, and appropriate binding. The **source queue** `orders.work` itself carries the configuration pointing to the DLX.

## 2. When is a message dead-lettered?

RabbitMQ can dead-letter a message when:

1. A consumer calls `basic.reject` or `basic.nack` with `requeue=false`.
2. The message's TTL expires (set per message or per queue).
3. The queue exceeds a length limit and a message is evicted according to the corresponding overflow policy.
4. A message in a **quorum queue** exceeds its delivery limit (`delivery-limit`).

**Not every exception triggers a DLX:** in a Spring AMQP listener, if a failure causes the message to be requeued (`requeue=true`), the message returns to the main queue. An **entire queue expiring** also does not dead-letter the messages inside it.

Example of a listener intentionally rejecting an invalid message:

```java
import org.springframework.amqp.AmqpRejectAndDontRequeueException;
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrderListener {

    @RabbitListener(queues = "orders.work")
    public void consume(String payload) {
        if (payload.startsWith("FAIL:")) {
            // AUTO ack mode: Spring will reject/nack without requeue.
            throw new AmqpRejectAndDontRequeueException("Invalid order");
        }
        System.out.println("Processed: " + payload);
    }
}
```

The pattern above assumes the listener container uses `AUTO` acknowledgment (the common setting). If using `MANUAL`, the application must handle ack/nack properly itself; do not assume throwing an exception will always behave identically. In real applications, reject permanently only for unrecoverable errors; transient errors should use a bounded retry strategy.

## 3. Preparing the shared topology with Spring AMQP

With Spring Boot, use the `spring-boot-starter-amqp` dependency and an available RabbitMQ broker. The example creates **two direct exchanges**, **two durable queues**, and **two bindings**. In this step, `orders.work` **does not yet have hard-coded DLX arguments**, because we will apply a policy in the next section.

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderRabbitTopology {

    @Bean
    public Declarables orderDeclarations() {
        DirectExchange ordersExchange =
                new DirectExchange("orders.events", true, false);
        DirectExchange deadLetterExchange =
                new DirectExchange("orders.dlx", true, false);

        // Variant A: queue does not declare DLX in x-arguments.
        Queue workQueue = QueueBuilder.durable("orders.work").build();
        Queue deadQueue = QueueBuilder.durable("orders.dead").build();

        return new Declarables(
                ordersExchange,
                deadLetterExchange,
                workQueue,
                deadQueue,
                BindingBuilder.bind(workQueue)
                        .to(ordersExchange).with("orders.created"),
                BindingBuilder.bind(deadQueue)
                        .to(deadLetterExchange).with("orders.failed")
        );
    }
}
```

With `RabbitAdmin` configured for auto-declaration (Spring Boot usually configures this automatically when using the starter), these `Declarables` objects will be declared when the application connects to RabbitMQ.

Each component has a dedicated role:

| Component | Role |
| --- | --- |
| `orders.events` | Direct exchange receiving initial business messages. |
| `orders.work` | Queue processed by the listener; **this is where DLX is configured**. |
| `orders.dlx` | Direct exchange receiving messages dead-lettered from the source queue. |
| `orders.dead` | DLQ holding failed messages for inspection or later handling. |
| Binding `orders.failed` | Allows `orders.dlx` to route messages to `orders.dead`. |

There is no need to write extra code publishing to the DLQ inside `OrderListener`: when the broker receives a nack/reject with `requeue=false`, the broker performs dead-lettering according to the source queue's configuration.

## 4. Approach A — Declaring a DLX via a RabbitMQ policy

A **policy** is configuration managed by RabbitMQ matching queue names (regular expressions). It is ideal when you want to change the DLX without modifying code or recreating queues.

In a Bash shell, run the following command on a machine with RabbitMQ admin privileges:

```bash
rabbitmqctl set_policy -p / \
  --apply-to queues \
  --priority 10 \
  orders-work-dlx \
  '^orders\.work$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.failed"}'
```

Explanation of each part:

- `-p /`: applies in virtual host `/`; replace with your actual vhost if different.
- `orders-work-dlx`: policy name, independent of the exchange name.
- `^orders\.work$`: matches **only** the exact queue name `orders.work`; the dot is escaped because this is a regex.
- `--apply-to queues`: limits scope to queues.
- `--priority 10`: precedence order when multiple **user policies** match; higher priority wins.
- `dead-letter-exchange`: target exchange, here `orders.dlx`.
- `dead-letter-routing-key`: routing key used when the broker republishes messages to the DLX, here `orders.failed`.

**Syntax note:** in a **policy**, the two keys **do not** have the `x-` prefix. In **queue arguments**, the corresponding two keys have the `x-` prefix.

To inspect existing policies:

```bash
rabbitmqctl list_policies -p /
```

Or open the RabbitMQ Management UI → **Admin → Policies** to view/edit policies. RabbitMQ applies policies to matching queues; you can update a policy while the queue still exists:

```bash
# Switch DLX to another exchange (the new exchange must have a valid route):
rabbitmqctl set_policy -p / \
  --apply-to queues --priority 10 \
  orders-work-dlx '^orders\.work$' \
  '{"dead-letter-exchange":"orders.dlx.v2","dead-letter-routing-key":"orders.failed"}'

# Restore the original example configuration:
rabbitmqctl set_policy -p / \
  --apply-to queues --priority 10 \
  orders-work-dlx '^orders\.work$' \
  '{"dead-letter-exchange":"orders.dlx","dead-letter-routing-key":"orders.failed"}'
```

When switching the target exchange, declare the exchange and destination binding before dead-lettering occurs, otherwise messages risk being lost. Policies do not automatically create exchanges/queues and cannot alter hard-coded x-arguments on a queue.

### 4.1. When dead-letter routing key is omitted

You can declare only:

```json
{"dead-letter-exchange": "orders.dlx"}
```

RabbitMQ then uses the **original routing key** (or original routing keys of the message) when publishing to the DLX. For instance, if the original message used `orders.created`, the destination binding must match `orders.created`; the `orders.failed` binding in the topology above would **not receive** the message. Explicitly setting `dead-letter-routing-key=orders.failed` keeps this example stable and easy to observe.

## 5. Approach B — Declaring a DLX via queue optional arguments

With Spring AMQP, you can declare the DLX directly on `QueueBuilder`:

```java
// Variant B: replace only the workQueue declaration inside orderDeclarations().
Queue workQueue = QueueBuilder.durable("orders.work")
        .deadLetterExchange("orders.dlx")
        .deadLetterRoutingKey("orders.failed")
        .build();
```

The builder methods above generate two optional arguments when declaring the queue:

```json
{
  "x-dead-letter-exchange": "orders.dlx",
  "x-dead-letter-routing-key": "orders.failed"
}
```

Without `QueueBuilder`, you can create the equivalent queue using a `Map<String, Object>`:

```java
import java.util.Map;
import org.springframework.amqp.core.Queue;

Queue workQueue = new Queue(
        "orders.work",
        true,   // durable
        false,  // exclusive
        false,  // autoDelete
        Map.of(
                "x-dead-letter-exchange", "orders.dlx",
                "x-dead-letter-routing-key", "orders.failed"
        )
);
```

The two examples in this section are **two equivalent syntaxes**—pick only **one** to declare `orders.work`. Likewise, **Approach A and Approach B are two alternative configurations in this exercise**: when testing policies, use a queue without DLX arguments; when testing arguments, use a fresh queue declared with DLX arguments.

The biggest limitation of x-arguments: DLX values belong to the queue declaration. If `orders.work` already exists with different arguments and the app attempts to redeclare the same name with incompatible arguments, the broker can close the channel with an error like `PRECONDITION_FAILED - inequivalent arg ...`. Editing Java and restarting is **not enough** to change the DLX of an existing queue. You must plan to create a new queue/migrate consumers and messages, or delete and recreate the queue after safely handling existing data.

Therefore, RabbitMQ recommends using **policies** for DLX parameters that need flexible operational updates.

## 6. Policy vs. queue arguments: which one takes effect?

| Criterion | RabbitMQ policy | Queue arguments in Spring AMQP |
| --- | --- | --- |
| Where is it declared? | RabbitMQ CLI, Management UI, or HTTP API. | In Java code when declaring the `Queue`. |
| Key names | `dead-letter-exchange`, `dead-letter-routing-key`. | `x-dead-letter-exchange`, `x-dead-letter-routing-key`. |
| Which queues are affected? | Queues matching regex in vhost, scope, and priority. | The queue declared by the app with those arguments. |
| Changing config on an existing queue | Can update policy and apply dynamically. | Usually requires a new queue or planned delete/recreate. |
| When both configure the same property | **Loses to explicit value declared via queue argument**. | **Takes precedence over user policy** for that property. |
| Best suited for | Production ops, many queues, centralized control. | Demos, exercises, new queues with fixed config. |

**Critical precedence rule:** if a policy sets `dead-letter-exchange=orders.dlx.v2` while `orders.work` was declared with `x-dead-letter-exchange=orders.dlx`, the explicit **queue arguments** configuration wins. Editing the policy will not move messages to `orders.dlx.v2` in this case. **Operator policies** may exist with additional admin-level rules; the table above describes standard **user policies**.

Do not confuse **priority between policies** with **precedence between a policy and x-arguments**. Raising `--priority` cannot override an x-argument hard-coded on the queue.

## 7. End-to-end testing

Choose **one** of the two setups from section 4 or 5; ensure `orders.events`, `orders.dlx`, `orders.work`, `orders.dead`, and the bindings are declared in the same vhost.

1. Run the Spring Boot app with `OrderRabbitTopology` and `OrderListener`.
2. If you chose **policy**, run the `set_policy` command from section 4. For **queue arguments**, create a new queue with the arguments from section 5 (avoid redeclaring an old queue with a different definition).
3. Use `RabbitTemplate` to send a valid message and an intentionally failing message:

   ```java
   rabbitTemplate.convertAndSend("orders.events", "orders.created", "ORDER-001");
   rabbitTemplate.convertAndSend("orders.events", "orders.created", "FAIL:ORDER-002");
   ```

4. The listener processes `ORDER-001` successfully. For `FAIL:ORDER-002`, the listener throws `AmqpRejectAndDontRequeueException`; RabbitMQ dead-letters the message through `orders.dlx` with routing key `orders.failed` into `orders.dead`.
5. Check **Queues and Streams → orders.dead → Get messages** in the RabbitMQ Management UI. Choose a non-destructive viewing mode and avoid acking/removing messages if you need to keep them for investigation. Inspect the `FAIL:ORDER-002` payload and the `x-death` header to see the related queue/reason (e.g., `rejected`).

You can check message counts with the RabbitMQ CLI:

```bash
rabbitmqctl list_queues -p / name messages_ready messages_unacknowledged
```

Expected: `orders.dead` holds the failed message; `orders.work` no longer holds that failed message after dead-lettering succeeds. If both queues are empty, check whether the listener is active, whether the policy actually matches `orders.work`, whether the DLX routing key has a matching binding, and whether another consumer is draining the DLQ.

### Testing the difference between policy and queue argument

On a **policy-only queue**, change `dead-letter-exchange` to another declared/bound target exchange; observe the next dead-lettered message arriving at the new target. On a **queue with hard-coded x-arguments**, changing the same policy will not replace `x-dead-letter-exchange`. To test both variants without declaration conflicts, use separate environments/brokers or different queue names.

## 8. Common errors and diagnostics

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Failed message keeps returning to `orders.work`. | Consumer nacks with `requeue=true` or listener container requeues after exception. | Check ack mode; for unrecoverable errors, use `AmqpRejectAndDontRequeueException` or reject after retry exhaustion. |
| `orders.dead` does not receive messages. | DLX does not exist yet, binding/routing key mismatch, policy doesn't match, or overridden by argument. | Check exchange, binding, source queue policy, and actual routing key. |
| App restart fails with `PRECONDITION_FAILED - inequivalent arg`. | Redeclaring an existing queue with different arguments. | Don't try to force a redeclare; design a queue/data migration plan before changing x-arguments. |
| Policy exists but DLX stays at old value. | Queue explicitly declared `x-dead-letter-exchange`. | Inspect existing arguments; to manage dynamically, migrate to a queue without hard-coded DLX. |
| Policy affects more queues than intended. | Overly broad regex, e.g., `.*`. | Use regex with `^`, `$`, and escaped `.`; verify vhost and scope. |
| Cannot declare queue with DLX. | Missing permissions or exchange name in wrong vhost. | Check `configure`/`read` on queue and `write` on DLX, within the same vhost. |
| Message lost during dead-lettering. | DLX did not exist at dead-letter time, unroutable to destination queue, or destination unavailable. | Declare and verify destination first; monitor DLQ and consider appropriate reliability mechanisms. |

Regarding permissions: when declaring a queue with a DLX configuration, RabbitMQ checks `read` permission on the source queue and `write` permission on the DLX, in addition to the `configure` permission required to declare the queue.

Regarding reliability: by default, the broker republishing a message to a DLX **does not use internal publisher confirms**. Thus, a standard DLX does not inherently guarantee zero-loss delivery when the destination is unavailable. For stricter requirements, study **quorum queue at-least-once dead-lettering** and its configuration prerequisites; that is separate from choosing policy vs. x-arguments.

## 9. Relation to TTL, delayed retry, and safe operations

A DLX does not create delay by itself. To introduce delay, you can send messages through a retry queue with a TTL; when the TTL expires, that queue dead-letters back to the work exchange. However, the retry chain needs an **attempt limit**, backoff, `x-death` header tracking, and a final route to a DLQ to prevent infinite loops. RabbitMQ also detects certain closed dead-letter cycles and may drop messages if a cycle lacks consumer rejections, so you should never rely on an unbounded loop as a retry strategy.

In a reliable asynchronous processing system, combine:

- **Error classification**: transient errors get bounded retries; malformed/unrecoverable errors go to the DLQ.
- **Idempotency**: consumers tolerate reprocessing the same message without duplicate side effects.
- **Observability**: track DLQ message counts, message age, `x-death` reasons, and threshold alerts.
- **DLQ operations**: maintain procedures to inspect, fix data, replay safely, or discard messages after investigation.
- **Routing verification**: ensure exchanges, bindings, and routing keys are properly declared before dead-lettering occurs.

## 10. Self-check

1. A queue has policy `dead-letter-exchange=orders.dlx.v2` but was declared with `x-dead-letter-exchange=orders.dlx`. Which DLX does a failed message go to? Why?
2. A message originally used routing key `orders.created`. If the DLX configuration omits `dead-letter-routing-key`, will a binding accepting only `orders.failed` receive the message?
3. Why can't you switch from x-arguments to a policy by simply removing `deadLetterExchange(...)` in code and restarting against the same existing queue?
4. When a consumer throws an exception and the message keeps coming back, what should you check around `requeue` before checking the DLX?
5. What metrics and procedures would you add to make a DLQ genuinely useful in production?

**Answer hints:** (1) `orders.dlx` because queue arguments take precedence over user policies; (2) no, unless another binding matches the original routing key; (3) existing queue arguments don't disappear automatically when code changes, and redeclaring can fail; (4) listener acknowledgment/requeue/retry settings; (5) DLQ depth, age/wait time, `x-death`, alerting, and controlled replay.

## References

- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-lettering mechanics, policies, x-arguments, routing, and safety limits.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): how policies match queues, precedence, and dynamic updates.
- [Spring AMQP — Resilience: Recovering from Errors and Broker Failures](https://docs.spring.io/spring-amqp/reference/amqp/resilience-recovering-from-errors-and-broker-failures.html): auto declaration, listener error handling, and `AmqpRejectAndDontRequeueException`.
