# Declaring, Checking Existence, and Deleting Exchanges in RabbitMQ

In RabbitMQ, an **exchange** is where publishers send messages before the broker routes them to one or more queues based on **exchange type**, **routing key**, and **bindings**. Because an exchange is a shared topology component, creating, checking, and deleting exchanges must be done deliberately: a declaration with wrong attributes can cause the **AMQP channel to be closed**; an accidental deletion can leave new messages **unrouted** even though queues still exist.

This lesson belongs to the **Exchange** chapter of the **INTEGRATION_MESSAGING_MESSAGE_BROKER_RABBITMQ** module, focusing on exchange lifecycle in Java/Spring AMQP applications and when operating asynchronous messaging systems. Examples connect to publisher confirms, consumer acknowledgements, dead-lettering, load limiting, and RabbitMQ clusters where they affect topology management decisions.

## 1. Understand Exchanges Before Managing Lifecycle

A message is not sent directly to a queue by queue name in the AMQP `basic.publish` operation. The publisher specifies an **exchange** and a **routing key**; the broker looks up bindings to determine destination queues. What is commonly called "publishing directly to a queue" actually uses the **default exchange** with the queue name as the routing key.

```mermaid
flowchart LR
    P[Publisher] -->|basic.publish / order.paid| X[Topic exchange: orders.events]
    X -->|Binding order.paid| Q1[Queue: billing.events]
    X -->|Binding order.*| Q2[Queue: analytics.events]
    Q1 --> C1[Billing consumer]
    Q2 --> C2[Analytics consumer]
```

Standard exchanges **do not store a message backlog**. Routed messages are stored in their corresponding queues; if no route matches, a message can become **unroutable**. Therefore, verifying that an exchange exists is a necessary condition, yet **not sufficient** to know messages will reach the right queue.

| Component | Responsibility | Lifecycle to Manage |
| --- | --- | --- |
| Exchange | Routes messages | Declare, verify attributes, bindings, delete |
| Queue | Holds messages waiting for consumers | Declare, resource limits, consume, ack/retry |
| Binding | Connects an exchange to a queue or another exchange | Create/remove with matching routing key and arguments |
| Publisher | Sends messages to an exchange | Check returns/confirms and routing contract |
| Consumer | Receives deliveries from a queue | Ack/nack, idempotency, retries, and dead-lettering |

## 2. Attributes Decided During Declaration

An exchange is normally identified by **name** within a **virtual host (vhost)**. Two exchanges with the same name in two different vhosts are two independent entities.

| Attribute | Meaning | Example |
| --- | --- | --- |
| `name` | Exchange name in the vhost | `orders.events` |
| `type` | Routing rule | `direct`, `fanout`, `topic`, `headers` |
| `durable` | Whether exchange metadata survives broker restarts | `true` for long-lived business topology |
| `autoDelete` | Automatically deleted after its last binding is removed, provided it once had a binding | `false` for long-lived shared exchanges |
| `internal` | Allows exchange to receive messages only via internal routing from another exchange; clients cannot publish directly | Used for certain intermediate topologies |
| `arguments` | Extended parameters by exchange type/feature | `alternate-exchange` or other appropriate arguments |

**Common exchange types:**

- **Direct:** routing key matches binding key exactly, suitable for commands/events routed by fixed names.
- **Fanout:** broadcasts to all bound queues, ignoring routing keys.
- **Topic:** supports dot-separated binding patterns with `*` (one word) and `#` (zero or more words).
- **Headers:** selects routes by header attributes and binding arguments instead of matching routing keys like direct/topic.

`durable: true` preserves the **exchange definition** across restarts, **not guaranteeing that messages themselves are stored durably**. Message durability also involves queue type, durability, message persistence, publisher confirms, and cluster state. Do not confuse an exchange's `autoDelete` with message or queue lifetimes.

### Special Names to Recognize

- **Default exchange** has the empty string name `""`, is of type direct, and is pre-created by RabbitMQ for each vhost. Queues are automatically bound to it by queue name; applications can publish with `exchange=""` but do not manage it like a custom-created exchange.
- **Built-in exchanges**, such as `amq.direct`, `amq.fanout`, `amq.topic`, `amq.headers`, are pre-provided by the broker. Do not treat them as free resources to delete or repurpose arbitrarily.
- Names starting with `amq.` belong to the reserved broker namespace; for application exchanges, use names like `orders.events`, `notifications.fanout`, `payments.commands`.

## 3. Active Declaration (`active declare`)

**Active declare** asks RabbitMQ to ensure an exchange with the requested name and attributes exists: if it does not exist, the broker creates it; if it already exists **with compatible attributes**, the operation succeeds.

```mermaid
flowchart TD
    A["exchange.declare(name, type, flags, args)"] --> B{Exchange already exists?}
    B -->|No| C[Create exchange in vhost]
    B -->|Yes| D{Compatible attributes?}
    D -->|Yes| E[declare-ok]
    C --> E
    D -->|No| F["PRECONDITION_FAILED / channel closed"]
```

This is why you can **declare the same exchange across multiple startups** if applications share a consistent topology definition. However, active declare is not an "upsert" that lets you arbitrarily change exchange type or `durable`.

### Example Declaration with RabbitMQ Java Client

```java
import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;

public class ExchangeDeclareExample {
    public static void main(String[] args) throws Exception {
        ConnectionFactory factory = new ConnectionFactory();
        factory.setHost("rabbitmq.internal");
        factory.setVirtualHost("/orders");
        factory.setUsername(System.getenv("RABBITMQ_USER"));
        factory.setPassword(System.getenv("RABBITMQ_PASSWORD"));

        try (Connection connection = factory.newConnection("orders-topology-admin");
             Channel channel = connection.createChannel()) {
            channel.exchangeDeclare(
                    "orders.events",
                    BuiltinExchangeType.TOPIC,
                    true,     // durable
                    false,    // autoDelete
                    null);    // arguments

            // If the method returns normally, the broker responded declare-ok.
            System.out.println("Exchange declared");
        }
    }
}
```

The code assumes the vhost, credentials, and broker are configured and the application has appropriate **configure** permissions. In production, manage TLS, secrets, and connection lifecycles properly. Declaration is a topology management operation; **it does not create queues/bindings and does not publish messages**.

In the example, a `topic` exchange is declared durable for long-term use. To route `order.paid` to a queue, you must still declare/ensure the queue and binding exist:

```java
channel.queueDeclare("billing.events", true, false, false, null);
channel.queueBind("billing.events", "orders.events", "order.paid");
```

When a publisher calls `basicPublish("orders.events", "order.paid", ...)`, that binding causes the message to be routed to `billing.events`. If the binding is missing, the exchange still exists, yet messages may reach no queue.

### What If You Redeclare with Different Attributes?

Suppose `orders.events` already exists as **topic, durable**. Another service runs:

```java
// Mismatches the existing exchange:
channel.exchangeDeclare(
        "orders.events",
        BuiltinExchangeType.FANOUT,
        true,
        false,
        null);
```

RabbitMQ typically returns **`406 PRECONDITION_FAILED`** due to incompatible attribute declaration. **The channel is closed**; subsequent operations on the old channel are no longer valid. Never automatically delete and recreate the exchange just to let an application start up: doing so can wipe out all bindings serving other publishers.

The solution is to determine the **canonical topology definition**, fix the misconfigured service, or perform a planned migration. If you need to change the type or routing contract, consider creating a **newly named exchange** and migrating bindings and publishers in phases before cleaning up old resources.

## 4. Passive Declaration to Check Exchange Existence

**Passive declare** checks whether an exchange exists **without creating a new exchange** and without modifying attributes. In the Java client:

```java
channel.exchangeDeclarePassive("orders.events");
```

If the exchange exists and the operation is valid, the method returns normally. If the exchange does not exist, the broker typically responds with **`404 NOT_FOUND` and closes the AMQP channel**. The connection may remain alive, but the closed channel **must not be reused**.

Therefore, **do not use a channel actively publishing/consuming to probe an exchange that might not exist**. Create a short-lived channel dedicated to probing and close it afterward.

### Example Checking Existence and Distinguishing 404

```java
import com.rabbitmq.client.AMQP;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ShutdownSignalException;
import java.io.IOException;

public final class ExchangeProbe {
    private ExchangeProbe() {}

    public static boolean exists(Connection connection, String exchangeName)
            throws IOException {
        try (Channel probe = connection.createChannel()) {
            probe.exchangeDeclarePassive(exchangeName);
            return true;
        } catch (IOException exception) {
            if (isExchangeNotFound(exception)) {
                return false;
            }
            // Auth/permission, network, shutdown, or other errors are not "does not exist".
            throw exception;
        }
    }

    private static boolean isExchangeNotFound(Throwable error) {
        for (Throwable cause = error; cause != null; cause = cause.getCause()) {
            if (cause instanceof ShutdownSignalException signal
                    && signal.getReason() instanceof AMQP.Channel.Close close) {
                return close.getReplyCode() == 404;
            }
        }
        return false;
    }
}
```

The example uses **Java 17+** syntax and corresponding RabbitMQ Java client APIs; when testing on a specific client version, verify how exceptions are wrapped and how channels close. Avoid catching `Exception` and returning `false`, because permission errors, connection losses, or timeouts would be **disguised as a non-existent exchange**.

**Limitation of passive declare:** it proves an exchange **with that name** existed at the moment of the check, but **does not return useful type/durability/binding details**. If you need to verify exact topology, combine reading the Management API/UI or a compatible active declare; passive probing does not replace verifying the routing contract.

## 5. Choosing the Right Existence Check Method

| Need | Suitable Method | Advantages | Limitations |
| --- | --- | --- | --- |
| Application needs to ensure exchange is declared with standard config | **Active declare** with standard type/flags/args | Creates if missing, detects incompatibilities | Needs configure permission; mismatch closes channel |
| Only want to know if an exchange name exists | **Passive declare** on a separate channel | Does not modify topology | Missing exchange → 404 and channel closes |
| SRE needs to view type, flags, arguments, and message rates | **RabbitMQ Management UI/API** | Easy to cross-check many properties | Requires Management Plugin and access rights |
| Script inventorying topology on broker | **`rabbitmqctl list_exchanges`** | Lists exchanges per vhost | Ops CLI with permissions on the appropriate node |
| Verify messages route to the right queue | Inspect **bindings**, publisher returns, and queue/consumer metrics | Checks actual flow | Exchange existence alone is insufficient |

### Viewing Exchanges via CLI

Example for vhost `/orders`:

```bash
rabbitmqctl list_exchanges -p /orders name type durable auto_delete arguments
```

This command **reads** exchange definitions in the vhost; it does not alter topology. The CLI must run from an environment with permissions targeting the right broker node. Column names and display capabilities depend on the deployed RabbitMQ version.

### Viewing Exchanges via RabbitMQ Management HTTP API

When the Management Plugin is enabled, the API reads an exchange by vhost and name:

```http
GET /api/exchanges/%2Forders/orders.events
```

For the default `/` vhost, the path segment must be **URL-encoded** as `%2F`. Vhosts containing `/` such as `/orders` also need URL encoding per path rules. When writing tooling, use your HTTP client's encoder rather than ad-hoc string concatenation.

The response for an exchange can include `name`, `vhost`, `type`, `durable`, `auto_delete`, `internal`, `arguments`, and some metrics when enabled. **HTTP `404`** may indicate the resource does not exist in the queried context; check the URL, vhost, permissions, and Management API status before concluding. **HTTP `401`/`403`** relate to authentication or authorization, not proof that the exchange doesn't exist.

## 6. Deleting an Exchange: Understand the Impact Before Calling the API

When deleting an exchange, the broker removes the **exchange definition and its associated bindings**. **Destination queues are not automatically deleted just because an exchange is deleted**, and messages already sitting in queues do not vanish from this action. However, publishers continuing to send to the **deleted exchange name** will fail; new messages will no longer be routed as before.

This can affect the entire system even if the exchange held no messages at deletion time:

- Publishers emitting `order.paid` to `orders.events` will hit errors because the exchange no longer exists.
- Consumers can still drain messages **already stored in queues** until empty, yet will no longer receive new messages via the deleted route.
- Exchange bindings are removed. Recreating an exchange with the **same name** does not guarantee old bindings automatically return, unless a reliable topology redeclaration mechanism exists.
- An application or topology manager might **recreate** the exchange after deletion due to auto-declaration config or topology recovery.

### Conditional Deletion with `ifUnused`

In the RabbitMQ Java client, there are two distinct calls:

```java
// Delete only if the exchange is no longer used by any bindings.
channel.exchangeDelete("orders.events", true);

// Delete regardless of whether the exchange still has bindings.
channel.exchangeDelete("orders.events");
```

The second parameter in the first overload is **`ifUnused`**. When set to `true` and the exchange is still in use (e.g., still acts as source for a binding to a queue or another exchange), the broker refuses the conditional delete; the operation can result in a **channel-level** error. With synchronous client APIs, a successful deletion returns `exchange.delete-ok`.

**Prefer `ifUnused=true` for safe conditional cleanup steps.** However, this condition only checks **binding status inside the broker at the moment of the call**. It **does not know** whether a publisher is configured with that exchange name and happens to be idle or scheduled to send in a few hours. An exchange might have zero bindings yet still be an intentional design resource to keep.

Do not confuse an exchange's `ifUnused` with a queue's `ifEmpty`: **exchanges do not hold message queues**, so there is no equivalent "delete if exchange has no messages" condition.

### Deleting via Management HTTP API

The HTTP Management API provides:

```http
DELETE /api/exchanges/%2Forders/orders.events?if-unused=true
```

According to the RabbitMQ HTTP API documentation, `if-unused=true` prevents the request from **performing the deletion** if the exchange still has bindings to queues or is the source of bindings to other exchanges. **Do not assume a successful HTTP response always means the exchange is gone** when using this parameter; follow up with a GET check afterward. How the HTTP API reports an unsatisfied `if-unused` check can differ from how **AMQP `exchange.delete`** reports errors over a channel.

Do not automatically switch to `if-unused=false` upon discovering the exchange still has bindings. That is a signal to audit and clarify who is using the resource.

### Default Exchange and Built-in Exchanges

**Do not delete/redeclare the empty-named default exchange `""`**; RabbitMQ creates and manages it as a special vhost component. Do not write scripts that bulk-delete built-in exchanges or names in the `amq.` namespace. When cleaning up organization-created exchanges, target only verified lists with clear ownership.

## 7. Auto-Delete Exchanges Are Not Manual Deletions

When declared with `autoDelete=true`, RabbitMQ can automatically delete an exchange **after the last binding for which the exchange is the source is removed**. This mechanism requires **at least one binding to have existed previously**; an exchange created with `autoDelete=true` that has never been bound does not disappear just because there are no consumers.

```mermaid
flowchart TD
    A["Declare autoDelete=true"] --> B{Ever had a binding?}
    B -->|No| C[Exchange remains; auto-delete condition not triggered]
    B -->|Yes| D[Binding exists]
    D --> E{Last binding removed?}
    E -->|No| D
    E -->|Yes| F[RabbitMQ auto-deletes exchange]
```

With **exchange-to-exchange** bindings, distinguish an exchange acting as **source** (outbound paths) versus **destination** (receiving routes from another exchange). The auto-delete condition checks bindings where the exchange is the **source**; merely being a destination does not keep it alive indefinitely under auto-delete.

Do not carelessly use `autoDelete` on exchanges serving as long-lived event buses: topology changes, unbinds, or rolling deployments can make the exchange vanish unexpectedly. For shared business exchanges, the common configuration is **`durable=true`, `autoDelete=false`**; only temporary exchanges should have an explicit auto-delete lifecycle.

## 8. Managing Exchanges with Spring AMQP

In Spring AMQP, a maintainable way to manage topology is declaring **Spring beans** representing exchanges, queues, and bindings; `RabbitAdmin` can apply those declarations when the application connects to the broker.

### 8.1. Declaring Exchanges and Bindings with Beans

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.TopicExchange;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderExchangeConfiguration {
    @Bean
    TopicExchange ordersEvents() {
        // durable=true, autoDelete=false
        return new TopicExchange("orders.events", true, false);
    }

    @Bean
    Queue billingQueue() {
        return new Queue("billing.events", true);
    }

    @Bean
    Binding billingBinding(Queue billingQueue, TopicExchange ordersEvents) {
        return BindingBuilder.bind(billingQueue)
                .to(ordersEvents)
                .with("order.paid");
    }
}
```

In a Spring Boot environment with Spring AMQP configuration enabled, `RabbitAdmin` can be auto-created depending on version and auto-configuration conditions. When managing multiple `ConnectionFactory` instances or multiple brokers, identify **which admin declares onto which vhost/cluster** and avoid multiple admins accidentally applying incompatible declarations.

**Point to remember:** Spring beans describe the desired topology, whereas the actual exchange lives on the broker. Merely having beans in the application context **is not enough to conclude the broker declared them successfully**. Check startup errors, `configure` permissions, `RabbitAdmin`, and actual broker topology.

### 8.2. Explicit Declaration and Deletion with `AmqpAdmin`

Example of an administration component invoked in an appropriate bootstrap/maintenance workflow:

```java
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.TopicExchange;

public class ExchangeTopologyService {
    private final AmqpAdmin admin;

    public ExchangeTopologyService(AmqpAdmin admin) {
        this.admin = admin;
    }

    public void ensureOrdersExchange() {
        admin.declareExchange(new TopicExchange("orders.events", true, false));
    }

    public void deleteRetiredExchange() {
        // Call only after inventorying and confirming migration.
        admin.deleteExchange("orders.events.legacy");
    }
}
```

`AmqpAdmin.deleteExchange(name)` can delete an exchange **regardless of whether it is still in use** per RabbitMQ implementation. Therefore, the example code belongs in a controlled administrative step, **never inside per-HTTP-request/message handling logic**. If conditional deletion `ifUnused=true` is required, use the RabbitMQ Java client or Management HTTP API appropriately and verify the result.

### 8.3. Auto-Declaration Lifecycle and Exchange Recreation Risk

`RabbitAdmin` typically declares configured topology upon opening a connection if automatic declaration is active. The RabbitMQ Java client also supports **topology recovery** after certain connection errors. Thus, a manually deleted exchange can **be recreated** if services are still running with configuration declaring that exchange.

To permanently retire an exchange, remove or update the definition in the **topology management source** and roll out affected services before deleting the broker resource. Do not rely on a one-off delete in the Management UI for lasting migrations.

## 9. Safe Workflow for Changing or Deleting an Exchange

In production, deleting an exchange can disrupt routing across many services. Here is a checklist to follow beforehand:

1. **Identify owner and scope:** exact exchange name, vhost, exchange type, all publishers/consumers using it, and configs across other environments.
2. **Inventory bindings:** list of destination queues or exchanges, routing keys, arguments, related dead-letter/alternate exchanges, and security rules. Do not infer usage solely from current queue count.
3. **Inspect traffic:** publish-in, publish-out, returned/unroutable messages, queue depth, consumer ack rate; check for scheduled batch publishers.
4. **Prepare replacement:** if changing name or type, create the new exchange and standard bindings, configure new publishers, and ensure consumers have a path to receive messages.
5. **Cut over in phases:** monitor publisher confirms and mandatory returns, observe backlogs and success rates; account for any window while old publishers still run.
6. **Stop referencing the old exchange:** update application configs, Spring beans/`RabbitAdmin`, and any automation using the old topology.
7. **Remove approved bindings**, verify the exchange is unused, then delete with `ifUnused=true`; verify via passive declare on a fresh channel or Management API.
8. **Monitor post-deployment:** publish errors to non-existent exchanges, unroutable returns, DLQs, consumer latency, and business metrics; keep a controlled recovery plan.

A topology change should be rolled out like an **API contract** change: with versioning, owners, and a compatibility plan. To change `orders.events` from topic to fanout, **do not redeclare the same name with the new type while old services are running**; create a new name, configure bindings accordingly, and migrate gradually.

### Before and After Deletion

```mermaid
flowchart LR
    subgraph Before["Before migration"]
      P1[Old publisher] --> X1["orders.events.v1 (topic)"]
      X1 --> Q1[Billing queue]
    end
    subgraph After["After migration"]
      P2[New publisher] --> X2["orders.events.v2 (fanout)"]
      X2 --> Q2[Billing queue]
    end
```

The diagram illustrates **two distinct phases**, and does not imply a new queue must always be created. When migrating using the same existing queue, you can temporarily bind the queue to both the old and new exchanges; **duplicate messages** and event ordering must be handled if a publisher sends to both paths. Never double-publish without designing idempotency.

## 10. Common Errors and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `404 NOT_FOUND` on passive declare | Exchange does not exist or wrong name/vhost | Check vhost, topology; open a new channel after the probe channel closes |
| `406 PRECONDITION_FAILED` on active declare | Exchange already exists with incompatible `type`, durability, autoDelete, or arguments | Compare against canonical definition; do not auto-delete to work around it |
| `ACCESS_REFUSED` on declare/delete | User lacks required permissions in vhost | Check RabbitMQ permissions and app/admin accounts |
| Exchange exists but messages don't reach queue | Missing binding, wrong routing key, wrong exchange type, or queue not ready | Inspect bindings, mandatory returns, queues, and consumer metrics |
| Publishing to a non-existent exchange | Broker returns a channel-level exception, not just `basic.return` | Recreate canonical topology, open a new channel, and handle uncertain publish states |
| `exchangeDelete(name, true)` does not delete | Exchange still has bindings | Inventory users, remove approved bindings, and retry |
| Exchange disappears on its own | `autoDelete=true` and last binding was removed | Change lifecycle policy if a long-lived exchange is needed |
| Deleted exchange reappears | `RabbitAdmin` or topology recovery redeclared it | Fix config/recovery source before final deletion |
| Recreated exchange still routes wrong | Old bindings were removed on deletion | Reapply full topology; verify bindings too |
| Confirm received but no delivery | Message was unroutable or consumer hasn't processed yet | Distinguish publisher confirms, `basic.return`, queue depth, and consumer acks |

### `basic.return` and Publisher Confirms Solve Different Problems

- **Publisher confirm**: broker confirms handling the publish at protocol level and for corresponding destination queues; **does not mean the consumer finished processing**.
- **`basic.return` with `mandatory=true`**: tells the publisher the message **was not routed to any queue** in supported cases, even though the exchange exists.
- **Error publishing to a non-existent exchange**: a **channel-level** error, unlike an **unroutable** message on a valid exchange with no matching binding.
- **Consumer ack**: confirms a delivery that the consumer processed per the application contract; unrelated to whether an exchange is declared or deleted.

Do not call `exchangeDeclarePassive()` on the main publisher channel to "verify safety before every message": the exchange could be deleted right after checking (time-of-check/time-of-use), and if missing, the probe closes the active channel. Manage topology systematically, monitor publish errors, and build recovery mechanisms.

## 11. Access Control, Reliability, and Cluster Operations

### Managing Permissions in a Vhost

Applications that declare, bind, and delete exchanges need **appropriate permissions** under RabbitMQ's user/vhost/permissions model. Use least-privilege accounts:

- **Publisher app:** only needs write permission on required exchanges; does not need topology deletion rights if topology is provisioned separately.
- **Consumer app:** allowed to read corresponding queues, not necessarily allowed to delete exchanges.
- **Topology manager:** granted `configure` permission for managed exchange/queue names with change-control procedures.
- **Operators:** use roles/Management API per security policy, with audit trails for modifications.

**Do not use a broad admin account** for every microservice just to declare exchanges conveniently. Where separation of duties is needed, deploy topology via IaC or a bootstrap job with configure rights, while publishers/consumers run with tighter accounts.

### Durable Exchange Differs from Durable Message

For a pipeline with proper reliability, combine:

1. Exchanges/queues declared with correct topology and durability when needed.
2. Messages carrying persistence attributes matching the usage model.
3. Queue type chosen per requirements, e.g., quorum queues for appropriate replication.
4. Publishers using confirms; handling **unroutable** messages with `mandatory`/returns when needed.
5. Consumers acking after processing, with idempotency, bounded retries, and dead-lettering.

An exchange existing or having `durable=true` **does not replace** any step above. In a cluster, exchange topology is cluster-managed metadata, whereas whether a queue leader or quorum is available must be monitored separately.

### Do Not Overuse `NoWait` Operations

The RabbitMQ Java client has **no-wait** variants of declare/delete that send commands without waiting for a broker response. These can fit high-frequency topology creation/deletion in specialized designs, but make it **hard to know immediately whether an operation succeeded**. When writing admin scripts, lab exercises, or controlled bootstraps, prefer `exchangeDeclare`, `exchangeDeclarePassive`, and `exchangeDelete` **with broker responses**.

## 12. Controlled Hands-On Lab

Run on a **development/test** RabbitMQ instance with an authorized user and a dedicated vhost; never test deleting production business exchanges. Record the exchange name, properties, command results, and channel state at every step.

### Exercise A: Declaring and Checking Existence

1. Open a connection to the test vhost and create a first channel.
2. Call `exchangeDeclare("lab.orders", BuiltinExchangeType.TOPIC, true, false, null)` twice with **identical parameters**; observe both succeed.
3. Using a **second channel**, call `exchangeDeclarePassive("lab.orders")`; verify success.
4. Using a **third channel**, probe `lab.nonexistent`; observe error `404` and confirm the third channel is no longer usable.
5. Create a new channel and continue; verify the initial connection did not necessarily close due to the 404 error on the probe channel.

**Acceptance criteria:** clearly distinguish active and passive declaration, and understand why protocol errors may close only the channel without auto-creating the exchange.

### Exercise B: Testing Declaration Compatibility

On a **new channel**, try declaring `lab.orders` as `fanout` instead of `topic`. Record `406 PRECONDITION_FAILED` and channel closure. Check in Management UI that `lab.orders` still retains its **original `topic` type**. Do not delete the exchange to mask the declaration error.

**Acceptance criteria:** explain that active declare creates **or verifies compatible attributes**, rather than acting as a type-editing API.

### Exercise C: Deleting an Exchange That Still Has Bindings

1. Create test queue `lab.orders.queue` and bind it from `lab.orders` with key `order.*`.
2. Open a **separate cleanup channel**, call `exchangeDelete("lab.orders", true)`; observe it is not deleted while bindings exist and inspect channel state after error.
3. On a new channel, remove the binding **created in the exercise**, e.g., `queueUnbind("lab.orders.queue", "lab.orders", "order.*")`.
4. Call `exchangeDelete("lab.orders", true)` on a valid channel and verify the exchange no longer exists.
5. Verify queue `lab.orders.queue` **still exists** and understand that existing messages in the queue (if any) are not automatically deleted with the exchange.

**Acceptance criteria:** do not confuse deleting an exchange with deleting a queue; know that `ifUnused` enforces a broker-level check but does not replace checking application dependencies.

### Exercise D: Exchange Exists but Has No Matching Binding

Create a direct exchange `lab.unroutable` with no binding for routing key `missing`. Enable `mandatory=true`, send a message, and inspect the **returned message** along with publisher confirm if enabled. Compare with publishing to a **non-existent** exchange name: the latter can trigger a channel error rather than a normal returned message.

**Acceptance criteria:** recognize that a successful passive declare does not guarantee a path to queues or consumers.

## 13. Review Questions

1. **An exchange already exists; what happens when calling active declare with the same name/type/attributes?** Why is this common during application startup?
2. **How does passive declare on a non-existent exchange affect the connection and channel?** Why must a separate channel be used to probe?
3. **Exchange `orders.events` is topic, yet a service declares it as direct.** What is the safe fix? Should you auto-delete/redeclare?
4. **An exchange has five bindings and five destination queues.** What happens to bindings, queues, and waiting messages if the exchange is deleted?
5. **An exchange is declared auto-delete and has never had a binding.** Does it auto-delete because there are no users? Why?
6. **An application receives a publisher confirm, yet consumers haven't seen the message.** What else should be checked besides exchange existence?
7. **Why is `ifUnused=true` insufficient proof that deleting an exchange is safe organization-wide?**
8. **Why might an exchange reappear right after being deleted in the Management UI?** Which mechanisms in the client and Spring AMQP should be checked?

**Suggested answers:** (1) succeeds if config is compatible; (2) `404` closes the channel, open a new channel; (3) align contract or versioned exchange migration; (4) bindings are removed, queues/stored messages remain; (5) auto-delete requires having had at least one binding; (6) routing key, bindings, mandatory returns, queues, and consumer acks; (7) broker doesn't know external dependencies or batch publishers; (8) `RabbitAdmin` auto-declare / topology recovery.

## 14. Key Takeaways

**Active declare** creates an exchange if missing and verifies compatible configuration if present. **Passive declare** only checks existence and should run on a **separate channel** because a missing exchange typically yields `404` and closes the channel. **Deleting an exchange** removes its definition and bindings without automatically deleting queues or messages already in queues; `ifUnused=true` helps prevent deleting an exchange that has bindings at the moment of the call.

To manage RabbitMQ safely, treat exchanges as **shared routing contracts across applications**: manage names/vhost/types/flags explicitly, inventory bindings, restrict configure permissions, monitor publisher returns/confirms, and make topology changes via verified migrations. Never treat a single successful API call as proof that the entire business send-and-process flow has completed.

### References

- [RabbitMQ – Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange types, durability, auto-deletion, and declaration parameters.
- [RabbitMQ – Java Client API Guide](https://www.rabbitmq.com/client-libraries/java-api-guide): active/passive declare, channel exceptions, and topology recovery.
- [RabbitMQ – Java Client Channel API](https://rabbitmq.github.io/rabbitmq-java-client/api/current/com/rabbitmq/client/Channel.html): signatures for `exchangeDeclarePassive`, `exchangeDelete`, and overloads.
- [RabbitMQ – Management HTTP API](https://www.rabbitmq.com/docs/http-api-reference): GET/PUT/DELETE exchange, `if-unused`, and bindings API.
- [Spring AMQP – Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `AmqpAdmin`, `RabbitAdmin`, declaring topology with Spring beans.