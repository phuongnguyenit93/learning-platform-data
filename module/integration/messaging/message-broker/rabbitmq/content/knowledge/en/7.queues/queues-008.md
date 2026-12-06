# Active Declaration, Passive Declaration, and Attribute Mismatch Errors

In RabbitMQ, a **queue** receives messages routed from an **exchange** through a **binding**, then delivers them to consumers. Java or Spring AMQP applications often need to check or declare a queue before publishing/consuming. Two queue operations easily confused are **active declaration** and **passive declaration**. Confusing them can cause applications to create resources unintentionally, or repeatedly hit AMQP channel closures when a queue already exists with different attributes.

This lesson belongs to the **Queues** chapter of module `INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ`, supporting the goal of building asynchronous messaging systems with RabbitMQ. Alongside queue declarations, it connects this topic to routing, publisher confirms, consumer acknowledgements, retries/dead-lettering, quorum queues, permissions, and cluster operations.

After this lesson, you will be able to:

- Distinguish active `queue.declare` from `queue.declare(passive=true)` in AMQP 0-9-1.
- Explain when redeclaring a queue is valid and when `406 PRECONDITION_FAILED` occurs.
- Identify `404 NOT_FOUND` and `405 RESOURCE_LOCKED`, along with their channel-closing consequences.
- Determine which attributes must match across producers, consumers, Spring AMQP, and infrastructure.
- Check queues safely in Java Client and Spring AMQP without altering resources unintentionally.
- Plan safe changes to queue type/arguments when the system already holds messages.

## 1. Queues and the Role of Declaration

In AMQP 0-9-1, queues reside inside a **virtual host (vhost)**. Publishers do not need to send directly to a queue: normally they publish to an exchange with a routing key; the exchange applies bindings to decide which queues receive the message. Consumers subscribe to a queue using `basic.consume`.

```mermaid
flowchart LR
    P["Publisher / RabbitTemplate"] -->|"basic.publish"| E["Exchange"]
    E -->|"Binding + routing key"| Q["Queue"]
    Q -->|"basic.deliver"| C["Consumer / @RabbitListener"]
    ADMIN["Startup app / operations"] -.->|"queue.declare or passive check"| Q
```

**Declaring a queue** is a **topology** operation, distinct from publishing messages. It does not mean the queue has valid bindings, active consumers, or publisher confirms enabled. Nor does it mean the queue has quorum, zero backlog, or data persisted to disk.

A queue is identified by its name within a vhost, queue type, and associated attributes/arguments. Two services using the same name `billing.orders` while connecting to **two different vhosts** are accessing two separate logical resources.

## 2. Active Queue Declaration

Active declaration asks the broker to **create the queue if it does not exist**, or **verify equivalence** if it already exists. In RabbitMQ Java Client, the standard call is:

```java
AMQP.Queue.DeclareOk result = channel.queueDeclare(
    "billing.orders", // Queue name
    true,             // durable
    false,            // exclusive
    false,            // autoDelete
    null              // optional arguments
);
```

This call corresponds to `queue.declare` in `passive=false` mode (default in the API shown). If the declaration is valid, the broker replies with `queue.declare-ok`. The client can inspect the queue name and message/consumer counters at reply time. Those counters are only a **point-in-time snapshot** and can change immediately due to concurrent publishers and consumers.

### When the Queue Does Not Exist Yet

If `billing.orders` does not exist in the current vhost and the account has sufficient permissions, the broker creates the queue with the requested attributes. This suits **topology provisioning** steps or applications granted ownership of the resource lifecycle.

### When the Queue Already Exists

An active declaration with equivalent attributes normally succeeds without **deleting the queue, clearing messages, or creating a second queue**. This property allows topology declarations to be repeated safely when components restart.

However, **idempotent does not mean the broker accepts arbitrary configurations**. If one service declares `billing.orders` as durable while another declares the same name as non-durable, RabbitMQ typically rejects the second request with `406 PRECONDITION_FAILED` and closes the channel executing the command.

```text
Attempt 1: queue.declare(name=billing.orders, durable=true)
           → queue.declare-ok

Attempt 2: queue.declare(name=billing.orders, durable=true)
           → queue.declare-ok

Attempt 3: queue.declare(name=billing.orders, durable=false)
           → channel.close(406 PRECONDITION_FAILED)
```

In particular, **redeclaring a queue is not a way to modify properties of an existing queue**. To change immutable characteristics, you generally must create a new queue and perform a controlled migration.

## 3. Passive Queue Declaration

Passive declaration sets `passive=true` to **check whether a queue already exists**, rather than requesting creation.

In RabbitMQ Java Client:

```java
AMQP.Queue.DeclareOk result =
        channel.queueDeclarePassive("billing.orders");

System.out.println("Queue: " + result.getQueue());
System.out.println("Messages at check time: " + result.getMessageCount());
System.out.println("Consumers at check time: " + result.getConsumerCount());
```

**If the queue exists and the caller is authorized**, the broker returns `queue.declare-ok`. **If the queue does not exist**, RabbitMQ typically returns `404 NOT_FOUND` and **closes the channel used for the check**. A passive command **never creates a missing queue**.

Passive declaration is useful for:

- Consumers or operational tools wanting to **confirm a required queue was already provisioned** by another component.
- Checking dependency readiness before starting a processing flow when operational policy forbids apps from auto-creating resources.
- Diagnosing a deleted queue or wrong vhost/queue name without mutating topology.

### What Does It Check, and What Does It Not Check?

Passive declaration confirms **existence and ability to operate in the current context**. It does not verify all desired attributes like `durable`, `x-queue-type`, TTL, or length limits, because `queueDeclarePassive(name)` supplies no attribute set to compare against.

| Question | Active `queueDeclare(...)` | Passive `queueDeclarePassive(name)` |
| --- | --- | --- |
| If queue is missing, can broker create it? | **Yes**, if valid and permitted | **No**; typically errors with `404` |
| If queue exists, does broker succeed? | Yes if declaration is equivalent and permitted | Yes if queue exists and is permitted |
| Checks caller-requested `durable/exclusive/autoDelete`? | Yes, per broker equivalence rules | **No**; caller does not pass those attributes |
| Creates binding to an exchange? | No | No |
| Reads message bodies? | No | No |
| Returns message and consumer counts? | Yes in declare-ok reply | Yes in declare-ok reply |
| When broker rejects, can the channel close? | Yes, e.g. `406` | Yes, e.g. `404` |

**Do not use passive declaration as a "queue schema validation" step.** To verify queue type, durability, or arguments before deployment, inspect topology through proper admin tools/APIs, definitions, policies, and approved configuration.

## 4. Attributes Commonly Causing Mismatch Errors

During active declarations, the following attributes must be aligned across services and infrastructure:

| Attribute / Argument | Meaning | Example Mismatch Causing Errors |
| --- | --- | --- |
| `durable` | Queue survives broker restart per queue type semantics | Side A declares `true`, side B declares `false` |
| `exclusive` | Queue reserved for owning connection with private access/lifecycle | Side A declares exclusive queue; side B accesses from another connection |
| `autoDelete` | Queue can self-delete after last consumer leaves per lifecycle rules | Side A declares `true`, side B declares `false` |
| `x-queue-type` | Queue type such as `classic` or `quorum` | One side requests classic, the other requests quorum |
| `x-max-priority` | Priority levels for a supporting queue type | One side declares a priority queue, the other declares inequivalent arguments |
| `x-message-ttl` | Max message lifetime in queue if configured and supported | One side sets TTL via client arguments, another declares a different value |
| `x-dead-letter-exchange` | Exchange handling dead-lettered messages per queue config | Sides pass different values or clash with inconsistent policies |
| `x-max-length` / `x-max-length-bytes` | Backlog limit by message count or bytes | Hardcoded values conflict with provisioned settings |

**Not every optional argument behaves identically across all versions.** RabbitMQ supports **policies** and **operator policies** for many limits/queue behaviors; some properties can be managed by policy without redeclaring. Check specific equivalence rules, precedence between client arguments and policies, and docs for **your running RabbitMQ version**.

### 4.1. Durable, Persistent Messages, and Quorum Queues Are Distinct Concepts

- `durable=true` concerns the queue's declaration lifecycle; it **does not automatically guarantee individual message durability** in classic queues.
- In classic queues, message durability also involves `deliveryMode`, storage mechanics, and publisher confirms.
- **Quorum queues** are Raft-based replicated queues with built-in durable traits and specific config requirements; you cannot convert an existing classic queue into a quorum queue simply by redeclaring the same name with `x-queue-type=quorum`.
- A multi-node cluster **does not** automatically replicate every classic queue across all nodes; quorum queues require a majority of members online to continue consensus operations.

Example declaring a new quorum queue:

```java
Map<String, Object> arguments = Map.of("x-queue-type", "quorum");
channel.queueDeclare("billing.quorum", true, false, false, arguments);
```

This declares a **new** queue with the requested type. Do not run this directly against an existing production queue name without checking its type and migration plan. Some deployments use a **default queue type** and relaxed type equivalence checks; verify how your broker release/config handles `x-queue-type` rather than assuming every mismatch produces the same error.

### 4.2. Exclusive and Auto-Delete Do Not Mean "Always Clean Up Immediately"

**Exclusive queues** bind to their declaring connection and restrict access from other connections; when the owning connection closes, the queue is cleaned up under its lifecycle. Another connection attempting to touch an exclusive queue may hit `405 RESOURCE_LOCKED`, not necessarily `406`.

**Auto-delete queues** typically self-delete after having had consumers and the last consumer disappears, per queue type/version rules; this does not mean a queue deletes right upon creation before anyone consumes. For temporary reply queues, use non-durable queues matched to connection/consumer lifecycle.

RabbitMQ Java Client provides a shorthand API to request a **server-named temporary queue**:

```java
AMQP.Queue.DeclareOk result = channel.queueDeclare();
String temporaryQueue = result.getQueue();
// Use the broker-assigned name; never guess it or share it with business queues.
```

Do not use server-named/exclusive/auto-delete queues to store business events that must survive while clients are offline. With quorum queues, follow their durable, non-exclusive, and lifecycle constraints.

## 5. Typical Errors and Blast Radius

### `404 NOT_FOUND`: Passive Declare on a Nonexistent Queue

```text
channel.queueDeclarePassive("billing.orders")
→ broker: channel.close(reply-code=404, reply-text=NOT_FOUND ...)
```

Common causes: typo in queue name, wrong vhost, topology not yet deployed, temporary queue already deleted, or queue deleted by another process. Do not handle this by **retrying passive declare on the closed channel**; verify the cause, then recheck on a **new channel**.

### `406 PRECONDITION_FAILED`: Inequivalent Active Declare

```text
existing queue:  name=billing.orders, durable=true, autoDelete=false
client requests: name=billing.orders, durable=false, autoDelete=false

broker: channel.close(
    reply-code=406,
    reply-text="PRECONDITION_FAILED - inequivalent arg 'durable' ...")
```

This is a **topology contract error**. Restarting pods, opening new channels, or increasing retry counts just reproduces the error while code keeps declaring mismatched settings. The fix is to **align configurations or run a migration**, not to delete a queue holding messages just to "make the error go away."

### `405 RESOURCE_LOCKED`: Exclusive Queue Owned by Another Connection

```text
Connection A declares exclusive queue
Connection B tries to access/declare that queue
→ broker can close channel B with 405 RESOURCE_LOCKED
```

Inspect which connection owns the queue, whether it is another service's temporary queue, and whether the design mistakenly assigned a fixed name to an exclusive queue. Instead of trying to steal ownership by deleting the resource, use separate queues with appropriate lifecycles.

### Why Is Channel Closure an Important Detail?

AMQP 0-9-1 allows **multiple logical channels sharing one TCP connection**. The broker can close **only the channel issuing the invalid command** while other channels keep running. After `channel.close`, the closed channel cannot be used for further declare/publish/ACK operations.

```mermaid
flowchart TB
    CONN["AMQP connection / TCP"] --> A["Channel A: queue.declare"]
    CONN --> B["Channel B: publish"]
    CONN --> C["Channel C: consumer"]
    ERR["404 / 406 / 405 per scenario"] -->|"channel.close"| A
    A --> CLOSED["A is closed; must create a new channel"]
    B --> OK["B can still operate"]
    C --> OK
```

**Do not confuse this with connection loss.** If the TCP connection drops/closes, all channels on that connection become unusable, requiring reconnect and consumer recovery via client/framework mechanics. A queue declaration failure is just one of several reasons a channel can close.

| Scenario | Typical Response | Correct Recovery |
| --- | --- | --- |
| Passive queue missing | `404` and closes channel | Check vhost/name/provisioning; use a new channel |
| Active queue differs on `durable` | `406` and closes channel | Fix code/config or migrate queue |
| Exclusive queue from another connection | `405` and closes channel | Inspect ownership/lifecycle; use a separate queue |
| Wrong credentials or denied vhost | Connection establishment error | Fix authentication, TLS, vhost access |
| Insufficient `configure`/`read` permission | Rejected at channel/connection level per operation | Check exact permissions and broker logs |
| Broker resource alarm blocks publisher | `connection.blocked` / flow control | Address resource pressure; do not blame `queue.declare` |

**Exact error codes and texts** can depend on RabbitMQ version and protocol/client. When diagnosing, read the full `reply-code`, `reply-text`, operation type, vhost, and timestamp rather than guessing from a truncated exception line.

## 6. Java Client Example: Passive Check, Then Safely Reproduce a Mismatch

This example uses a randomly named queue in a **test environment**, avoiding collisions with live business queues. It demonstrates a successful active declaration, an inequivalent declaration producing `406`, and a passive check verifying the queue remains intact via another channel.

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

import java.io.IOException;
import java.util.UUID;

public class QueueDeclarationDemo {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("localhost"); // Configure appropriate vhost, TLS, and credentials.

        String queueName = "demo.queue-declare." + UUID.randomUUID();

        try (Connection connection = factory.newConnection()) {
            try (Channel setup = connection.createChannel()) {
                setup.queueDeclare(queueName, false, false, false, null);
                System.out.println("Created: " + queueName);
            }

            try {
                // Use a separate channel because 406 will close it.
                try (Channel conflicting = connection.createChannel()) {
                    conflicting.queueDeclare(queueName, true, false, false, null);
                }
            } catch (IOException expected) {
                System.out.println("Expected mismatch: " + expected.getMessage());
            }

            try {
                // New channel confirms the queue was not deleted by the 406 error.
                try (Channel probe = connection.createChannel()) {
                    AMQP.Queue.DeclareOk result =
                            probe.queueDeclarePassive(queueName);
                    System.out.println("Still exists: " + result.getQueue());
                }
            } finally {
                // Explicitly clean up the DEMO queue created.
                try (Channel cleanup = connection.createChannel()) {
                    cleanup.queueDelete(queueName);
                }
            }
        }
    }
}
```

In this example, `queueName` is non-static to prevent colliding with existing resources. Since the queue is `durable=false` and `exclusive=false`, closing the `setup` channel **does not delete the queue**. When the conflicting declare triggers `406`, the broker closes the `conflicting` channel, yet the connection remains open to create `probe`. The `finally` block deletes the test queue; in production code, never copy such deletion logic onto queues holding real messages.

### Passive Check on a Missing Queue

To simulate `404`, use a **dedicated channel**, handle the exception, and do not reuse that channel:

```java
try (Channel probe = connection.createChannel()) {
    probe.queueDeclarePassive("demo.queue-definitely-missing");
} catch (IOException ex) {
    // Expected when the queue does not exist.
    // Inspect reply-code/reply-text in shutdown cause and log it.
}

// Subsequent checks need a new channel if the broker closed probe.
```

Never treat a name as "definitely nonexistent" as a production assumption. Another service might have created it; use isolated test namespaces and a dedicated lab broker.

## 7. Spring AMQP: Auto-Declaration and Cross-Service Conflicts

Spring AMQP commonly uses `Queue`, `Exchange`, `Binding` beans and `RabbitAdmin` to declare topology. This is convenient, yet when multiple services declare **the same queue name**, they must agree on attributes and ownership.

### Active Queue Declaration in Spring

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BillingTopology {
    @Bean
    TopicExchange orderEvents() {
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingOrders() {
        return QueueBuilder.durable("billing.orders").build();
    }

    @Bean
    Binding billingOrdersBinding(Queue billingOrders,
                                 TopicExchange orderEvents) {
        return BindingBuilder.bind(billingOrders)
                .to(orderEvents)
                .with("orders.created");
    }
}
```

When Spring has `RabbitAdmin` configured to auto-declare beans on the appropriate connection, it declares the queue/exchange/binding on the broker. If `billing.orders` already exists with `durable=false`, the app declaring `QueueBuilder.durable(...)` can trigger `406 PRECONDITION_FAILED` during initialization. **Tweaking `missingQueuesFatal` or adding retries does not fix queue attribute mismatches.**

When multiple services share topology, designate one source of truth: provision via infrastructure/definitions, a shared contract module, or a dedicated provisioning service. Publishers and consumers can then verify/consume pre-provisioned queues instead of each declaring conflicting attributes.

### Passive Checking in Spring AMQP

To use `RabbitTemplate` to check a queue **without creating it**, execute a channel callback:

```java
import com.rabbitmq.client.AMQP;
import org.springframework.amqp.rabbit.core.RabbitTemplate;

public class QueueProbe {
    private final RabbitTemplate rabbitTemplate;

    public QueueProbe(RabbitTemplate rabbitTemplate) {
        this.rabbitTemplate = rabbitTemplate;
    }

    public AMQP.Queue.DeclareOk check(String queueName) {
        return rabbitTemplate.execute(channel ->
                channel.queueDeclarePassive(queueName));
    }
}
```

`RabbitTemplate.execute(...)` runs the callback on a framework-managed channel. If the broker closes the channel because the queue is missing, Spring may translate the exception into a corresponding AMQP exception. Handle it according to your **Spring version** rather than assuming a raw Java Client `IOException`. With Spring listener containers, checking missing queues and recovery/redeclaration can be managed by the container/`RabbitAdmin` according to settings like missing-queue checks, retries, and auto-declare; **do not assume every passive failure means queue data is permanently lost**.

In cached connection setups with channel caching, **channels closed by the broker are not reused**. A fresh channel only succeeds once the root cause is resolved. In particular, avoid enabling Java Client automatic recovery in a way that conflicts with Spring's own recovery mechanisms.

### Spring AMQP and Quorum Queues

With a Spring AMQP version supporting the corresponding builder, a new queue can be declared as quorum:

```java
@Bean
Queue billingQuorumQueue() {
    return QueueBuilder.durable("billing.orders.v2")
            .quorum()
            .build();
}
```

This example **creates a new queue with a different name**. Do not switch an existing queue bean to `quorum()` expecting RabbitMQ to convert the live queue in place. Evaluate fault tolerance, replication overhead, and cluster quorum requirements before picking a queue type.

## 8. When to Use Active vs. Passive?

| Scenario | Suitable Choice | Reason |
| --- | --- | --- |
| Bootstrap step of a service that **owns the queue** | Active | Creates queue if missing and verifies attribute equivalence |
| Application only **consumes an infra-provisioned queue** | Passive or framework existence check | Prevents auto-creating queues with non-contract defaults |
| Health/readiness check | Passive with safe error handling | Confirms queue exists; pair with type/permission checks if strict |
| Switching classic to quorum | Create new queue and migrate | Critical attributes should not be altered via redeclare |
| Changing TTL/limits per environment | Consider appropriate policies | Avoids hardcoded conflicting optional arguments across services |
| Temporary RPC pattern with reply queue | Server-named/exclusive/auto-delete per contract | Avoids occupying business queue names and simplifies cleanup |

**Operational rule:** active suits when the application owns the definition; passive suits when relying on pre-provisioned resources. Yet passive only checks existence. When strict control over **type, durable, arguments, dead-lettering, and policies** is required, enforce topology reconciliation and deployment verification tests.

## 9. Troubleshooting Runbook for `404`, `405`, `406`

### Step 1 — Capture the Original Error and Closure Scope

Record `reply-code`, `reply-text`, connection, channel, vhost, resource name, attempted operation, and timestamp. Logs often contain phrases like `NOT_FOUND`, `inequivalent arg`, or `RESOURCE_LOCKED`. Distinguish **channel-level** errors from TCP/TLS drops or authentication failures before handshake completion.

### Step 2 — Inspect the Exact Vhost and Resource State

If you have CLI access and broker permissions:

```bash
# List queues and key properties to inspect.
rabbitmqctl list_queues -p / name durable auto_delete arguments policy consumers

# Policies governing TTL, limits, and dead-lettering.
rabbitmqctl list_policies -p /

# Exchanges/bindings to verify routing once queue declaration succeeds.
rabbitmqctl list_exchanges -p / name type
rabbitmqctl list_bindings -p / source_name destination_name routing_key

# Check node/cluster health when errors coincide with failover.
rabbitmq-diagnostics status
rabbitmqctl cluster_status
```

Column names and CLI details can vary by RabbitMQ release. `list_queues` requires proper broker/CLI permissions and only reports **queues existing within the accessible scope**—it never creates missing queues. Inspect queue type and quorum members using tools matching your **exact release**; never infer type simply from `durable=true`.

### Step 3 — Compare Attributes Across Three Places

Place side by side:

1. **Code declaration:** Java `queueDeclare(...)`, Spring `QueueBuilder`, queue arguments.
2. **Current broker state:** existing queue, type, durable, auto-delete, optional arguments, active policies.
3. **Desired contract/infrastructure:** queue ownership, vhost, every publisher/consumer's config, deployment plan.

On `406`, distinguish **client declaration mismatch** from **broker policy difference**. Manage changeable optional arguments via policies where appropriate rather than letting multiple services hardcode conflicting values.

### Step 4 — Fix the Root Cause

- **`404`:** check for typos, wrong vhost, incomplete provisioning, or deleted temporary queues. Create the queue via the topology owner if it must exist.
- **`405`:** check if the queue is `exclusive`, which connection owns it, and whether consumers accidentally pointed at another service's temporary queue.
- **`406`:** align attributes or run a migration. Never "fix" it by reopening channels in a tight loop.

### Step 5 — Verify the End-to-End Processing Path

Once the queue is properly provisioned, check **exchange**, **binding**, **routing key**, publisher confirm/return status, consumer count, `messages_ready`, and `messages_unacknowledged`. Queue existence alone does not prove messages routed into it; nor does an empty queue prove publishes failed, since consumers may have already ACKed them.

## 10. Migrating When Queue Attributes or Type Must Change

Example: the system has classic queue `billing.orders` and wants to move to a quorum queue for better node fault tolerance. Changing the current declaration to `x-queue-type=quorum` on the **same name** is not a safe migration strategy.

A typical rollout process:

1. **Inventory:** snapshot current queue definition, policies, bindings, consumers, backlog, routing, and permissions. Review downtime tolerances and ordering requirements.
2. **Create the new queue:** e.g., `billing.orders.v2` with quorum type, durable, DLX, TTL, and arguments supported by your RabbitMQ version.
3. **Prepare consumers:** deploy a version understanding both old/new messages, with stable event IDs and idempotent handling. Benchmark throughput, retries, and consumer acknowledgements.
4. **Shift routing intentionally:** update bindings/publishers as planned. If both queues are simultaneously bound to the same publish stream, one event can land in **both queues**, requiring duplicate handling or a clean cutover point.
5. **Drain backlog:** plan to drain, move messages, or continue serving the old queue until empty. Never delete the old queue while unprocessed messages or uncertain outcomes remain.
6. **Monitor and reconcile:** watch publish confirms, unroutable returns, ready/unacked counts, consumer lag, DLQ, quorum health, and business outcomes.
7. **Finalize/rollback:** remove old bindings and queues only after confirming no dependent clients remain and data is processed. Prepare a rollback plan **without assuming you can convert queue types backward in place**.

### Why Is Idempotency Required During Migration?

A message published to the old queue might be forwarded/republished to the new queue; or a producer might retry after losing connection before getting a publisher confirm. If a consumer commits a business transaction but its ACK fails to reach the broker, the message can be redelivered. These cases can create duplicates **even when queues are declared flawlessly**.

Pass a stable `eventId`, record processing outcomes within an appropriate transaction, and separate transient errors (DB/KMS/API) from malformed messages. Use bounded retries, backoff, and dead-lettering per policy; quorum queues do not automatically guarantee business-level exactly-once execution.

## 11. Common Pitfalls in Java / Spring AMQP Systems

| Symptom | Common Cause | How to Investigate |
| --- | --- | --- |
| `PRECONDITION_FAILED - inequivalent arg 'durable'` | Two services declare the same queue with different `durable` | Compare code, Spring beans, and existing queue |
| `inequivalent arg 'x-queue-type'` or unexpected type | Classic/quorum mismatch or default queue type difference | Check current type, policies/config, release; create new queue if needed |
| `NOT_FOUND - no queue ...` on passive | Wrong vhost/name or queue not yet provisioned | Check connection factory, vhost, queue name, deployment order |
| `RESOURCE_LOCKED` | Exclusive queue owned by another connection | Check lifecycle and queue names; avoid sharing exclusive queues |
| App starts fine yet consumers receive nothing | Queue exists but binding/routing key wrong or consumer not running | Check exchanges/bindings/consumers and listener status |
| App crash-loops on queue declaration | Fixed topology conflict retried repeatedly | Stop the loop, inspect first exception, fix contract |
| Queue vanishes when consumer leaves | Auto-delete/exclusive lifecycle triggered | Choose durable named queue to retain offline backlog |
| Durable queue still loses messages on failure | Confused queue lifecycle with message durability | Check delivery mode, confirms, queue type, storage, and cluster |
| Passive check passes yet DLX is missing | Passive only confirms existence | Cross-check arguments/policies and test redelivery/DLQ |
| Same topology behaves differently in staging vs. prod | Different default queue type, policies, or RabbitMQ version | Document version/contract, manage definitions, and run deploy tests |

## 12. Practice Scenarios and Self-Check

**Scenario A — Two services declaring the same queue:** Billing Service declares `billing.orders` as durable; Payment Service declares the same name as non-durable. What error can happen? Which channel closes? Why won't renaming temporarily or restarting pods solve topology ownership?

**Scenario B — Passive check for a missing queue:** A health check calls `queueDeclarePassive("billing.orders")` and gets `404 NOT_FOUND`. Does it create the queue so the service can proceed? Why is retrying on the newly closed channel invalid?

**Scenario C — Same name, different vhosts:** Publisher uses vhost `/production`, consumer uses `/staging`, both see a queue named `billing.orders`. Will the two services exchange messages? How do you locate the exact vhost from connection config?

**Scenario D — Changing queue type:** Ops wants to replace a classic queue with a quorum queue under the same name while 50,000 messages sit in backlog. Why is redeclaring not a migration step? Which measures reduce message loss/duplication?

**Scenario E — No declare errors yet data never arrives:** `queueDeclarePassive` succeeds and equivalent `queueDeclare` succeeds, yet the publisher sends `orders.created` and queue depth stays zero. What components beyond the queue must you inspect, and how should the publisher handle `basic.return`?

**Scenario F — Locked exclusive queue:** Two instances of the same application use a fixed-name exclusive queue. The first instance runs; the second hits `RESOURCE_LOCKED`. How would you redesign the queue so both instances act as workers?

**Quick Questions:**

1. Under what condition can an active queue declaration create a resource?
2. Does passive queue declaration check `durable`, `x-queue-type`, and `x-dead-letter-exchange` as expected?
3. Which three root causes do `404 NOT_FOUND`, `405 RESOURCE_LOCKED`, and `406 PRECONDITION_FAILED` typically suggest?
4. Why does a channel closed by `406` not mean the entire AMQP connection is lost?
5. When should you use temporary server-generated/exclusive queues? When do you need durable named queues?
6. What is the difference between a durable queue, a persistent message, a publisher confirm, and quorum replication?
7. In Spring AMQP, what roles do `Queue` beans, `RabbitAdmin`, and listener containers play on startup/reconnect?
8. Which mandatory steps come before deleting the old queue during a migration to quorum?

## 13. Key Takeaway

**Active declaration (`queue.declare` with `passive=false`) can create a queue or verify attribute equivalence against an existing queue; passive declaration (`passive=true`) only confirms existence and never creates a queue.** When an active declaration differs on required equivalent attributes, RabbitMQ typically closes the channel with `406 PRECONDITION_FAILED`; passive declaration on a missing queue typically produces `404 NOT_FOUND`; accessing an exclusive queue owned by another connection can cause `405 RESOURCE_LOCKED`. Do not fix these errors with infinite retries or by arbitrarily deleting production queues. Align topology ownership, versions, policies, and contracts across all services; create a new queue when immutable properties must change; and verify the entire exchange, binding, routing, publisher confirm, consumer ACK, retry/dead-letter, and queue fault-tolerance chain to protect business data.
