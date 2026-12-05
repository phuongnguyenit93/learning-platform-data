# PRECONDITION_FAILED on Mismatched Queue/Exchange Declarations in Spring AMQP

## 1. Real-World Scenario and Diagnostic Goals

In **SPRING_AMQP**, applications publish with `RabbitTemplate` through exchanges, routing keys, and bindings, consume with `@RabbitListener`, and can declare queues, exchanges, and bindings via `RabbitAdmin`. These components work together to form a pipeline with publisher confirms, consumer acknowledgements, retries, dead-lettering, and transactions. Yet a new deployment sometimes fails to start its listeners even while RabbitMQ is running normally:

```text
Shutdown Signal: channel error
reply-code=406
reply-text=PRECONDITION_FAILED - inequivalent arg
  'durable' for queue 'orders.work' in vhost '/orders':
  received 'false' but current is 'true'
class-id=50, method-id=10
```

The broker already has queue `orders.work` with `durable=true`; the new application sends a `queue.declare` requesting `durable=false`. RabbitMQ **does not silently modify the existing queue**. The broker rejects the declaration, raises protocol error **`406 PRECONDITION_FAILED`**, and closes the offending **channel**. Existing messages in the queue remain intact; deleting the queue just so the application can start risks losing messages.

### Goals of This Article

- Read `inequivalent arg` errors to pinpoint **resource, vhost, attribute, received value, and current value**.
- Distinguish 406 caused by queue/exchange mismatches from 403 missing permissions, 404 missing resources, and 405 locked exclusive queues.
- Understand which properties **cannot be changed via redeclare**, which fields can be adjusted with RabbitMQ policies, and when migration is required.
- Locate the source of the incorrect declaration in Spring Boot: `RabbitAdmin`, `Declarables`, `@RabbitListener`, startup/reconnect auto-declaration, and multiple admins.
- Remediate without calling `purge` or `deleteQueue` on a queue holding data; plan a v2 queue/exchange migration when needed.
- Reproduce the error with RabbitMQ Testcontainers, verify channel closure, and prevent configuration drift through CI.

> **Safety rule:** In an environment containing messages, never resolve `PRECONDITION_FAILED` by deleting and recreating the queue/exchange. Gather evidence and compare the topology contract first.

## 2. Why Does RabbitMQ Return `406 PRECONDITION_FAILED`?

An AMQP 0-9-1 `queue.declare` or `exchange.declare` operation has two valid outcomes:

1. **Does not exist yet:** RabbitMQ creates the resource with the requested configuration, provided it is valid and the user has the required permissions.
2. **Already exists:** RabbitMQ checks **attribute equivalence**. If everything matches, redeclare succeeds as a no-op; if anything mismatches, it rejects with **406**.

```mermaid
flowchart TD
    A["Application / RabbitAdmin<br/>queue.declare / exchange.declare"] --> B{"Does the resource<br/>already exist?"}
    B -->|"No"| C["Check permissions and args<br/>then create new"]
    B -->|"Yes"| D{"Are attributes<br/>equivalent?"}
    D -->|"Yes"| E["Declare-Ok<br/>Resource unchanged"]
    D -->|"No"| F["406 PRECONDITION_FAILED<br/>Close channel"]
    F --> G["Read received/current<br/>compare broker and app"]
```

### 2.1. The Channel Closes, Not Necessarily the Connection

`406` is a **channel-level protocol exception**. The broker closes the offending channel. The TCP connection may remain open, but the client **cannot reuse that channel**; it must open a new one. Spring AMQP's `CachingConnectionFactory` can open another channel, yet will keep hitting `406` as long as the application keeps redeclaring the same mismatched configuration.

This explains repeating logs:

```text
RabbitAdmin declare orders.work
  -> broker 406, close channel
  -> container fails to complete startup
  -> connection/channel recovery
  -> RabbitAdmin declares orders.work again
  -> 406 again
```

Changing `recoveryInterval` or increasing the restart count only slows down the loop; it **does not make the two definitions equivalent**.

### 2.2. Distinguish from Similar Errors

| AMQP reply code | Example cause | Diagnostic direction |
| --- | --- | --- |
| **406 PRECONDITION_FAILED** | Queue/exchange has the same name but different flags/arguments. | Compare broker attributes with the request. |
| **403 ACCESS_REFUSED** | Application account lacks `configure` during declare. | Check user, vhost, and permission regexes. |
| **404 NOT_FOUND** | Queue/exchange does not exist; passive declare/binding fails. | Check name, vhost, and provisioning. |
| **405 RESOURCE_LOCKED** | Another connection owns the exclusive queue. | Check lifecycle/exclusive queue; do not confuse with 406. |
| **Connection timeout/refused** | DNS, TLS, network, broker down, or resource alarm. | Check connectivity; not yet proof of topology mismatch. |

Always start from the **earliest root error** in the timeline, not merely the last listener stack trace.

## 3. Queues: Which Attributes Must Match on Redeclare

A queue has a name, `durable`, `exclusive`, and `autoDelete` flags, and an `arguments` map. Many x-arguments directly govern durability and processing semantics.

| Attribute | Mismatch example | Meaning and remediation |
| --- | --- | --- |
| `durable` | Broker `true`, app `false`. | Cannot change durability of an existing queue via redeclare; fix app or migrate. |
| `exclusive` | App uses a shared queue but declares it exclusive. | Exclusive queues belong to one connection; beyond mismatch, 405 can occur due to ownership. |
| `autoDelete` | Broker `false`, app `true`. | Different lifecycle; do not delete the queue just to test. |
| `x-queue-type` | Broker classic, code wants quorum. | Queue type is generally immutable; migration needed. Watch Default Queue Type and equivalence check policy. |
| `x-message-ttl` | Missing on broker, app adds `5000`. | Can return 406; consider a policy for dynamic adjustment where supported. |
| `x-dead-letter-exchange` | Broker `orders.dlx.v1`, code `orders.dlx.v2`. | Check hardcoded x-arguments vs policies; do not change arbitrarily while messages remain. |
| `x-dead-letter-routing-key` | Missing on broker, code adds key. | May not be equivalent; inspect DLX routing. |
| `x-max-priority` | Queue lacks priority, app adds `10`. | Creation-time queue property; plan a new queue. |
| `x-single-active-consumer` | Existing queue lacks SAC, code sets `true`. | Should not be treated as a live in-place parameter change. |
| `x-max-length`, queue TTL, overflow, delivery-limit | Client/broker values differ. | Some have separate management policies; verify queue type and version. |

### 3.1. Adding a New Argument Does Not Update an Existing Queue

Suppose the Management API shows:

```json
{
  "name": "orders.work",
  "durable": true,
  "auto_delete": false,
  "arguments": {}
}
```

New application version:

```java
@Bean
Queue ordersWork() {
    return QueueBuilder.durable("orders.work")
            .ttl(5_000)
            .build();
}
```

RabbitMQ will not automatically attach `x-message-ttl=5000` to an existing queue. This is an **optional-arguments mismatch**; Spring AMQP documentation specifically warns that adding TTL to an existing queue can trigger a declaration exception. The fix depends on the attribute: preserve the existing contract, apply a supported policy, or run a safe migration.

### 3.2. Argument Data Types Also Matter

AMQP field tables carry **types**, not just string representations. For instance, the integer `5000` may be encoded as Integer, Long, or String depending on how the map is built. Match the exact type shown in `reply-text`, such as `signedint`/`long`/`longstr`. Never coerce everything to String just to compare visually.

**Distinguish**: an absent argument, a null-valued argument (where API allows), and an argument with a concrete value are not equivalent by default.

### 3.3. Queue Type Cannot Be Changed by Editing `QueueBuilder`

Incorrect example:

```java
// orders.work already exists on the broker with type classic.
QueueBuilder.durable("orders.work").quorum().build();
```

There is no operation to upgrade classic to quorum via `queue.declare`. RabbitMQ has a **Default Queue Type (DQT)** and may permit **relaxed equivalence checks** for queue type depending on configuration; however, relaxing the check **does not convert existing queue data to another type**. When an actual type change is needed, create a new queue and migrate traffic in a controlled manner.

### 3.4. Temporary/Exclusive Queues: Do Not Hardcode Static Names Across Instances

Exclusive queues are bound to a single connection; if two JVMs both request `reply.shared` with the exclusive flag, the second connection can hit `RESOURCE_LOCKED` or race when the queue is deleted on disconnect. For temporary reply queues, use server-named queues or Spring's `AnonymousQueue`. Read the error code first; do not label every temporary queue declaration error as 406.

## 4. Exchanges: Type and Lifecycle Must Also Match

An exchange has `name`, `type`, `durable`, `autoDelete`, `internal`, and `arguments`. The following changes commonly cause 406:

| Existing on broker | Code requests | Issue |
| --- | --- | --- |
| `direct` | `topic` | Different exchange type; wildcard routing will not take effect. |
| `durable=true` | `durable=false` | Persistence attribute is not equivalent. |
| `autoDelete=false` | `autoDelete=true` | Lifecycle changed. |
| `internal=false` | `internal=true` | Client publishing path changed. |
| Existing alternate exchange or x-arguments | New arguments | May be inequivalent depending on the argument. |

```java
// DirectExchange("orders.events", true, false) already exists on the broker.
@Bean
TopicExchange ordersEvents() {
    return new TopicExchange("orders.events", true, false);
}
```

The new app is not allowed to "convert the exchange to topic" via redeclare; the broker preserves the existing resource and rejects the request. Do not change a binding key to `orders.*` expecting a direct exchange to understand wildcards: on a direct exchange, routing keys must match literally.

## 5. Reading `received/current` Systematically in Logs

Example (illustrative):

```text
Shutdown Signal: channel error
#method<channel.close>(
  reply-code=406,
  reply-text=PRECONDITION_FAILED - inequivalent arg
    'x-dead-letter-exchange' for queue 'orders.work' in vhost '/orders':
    received the value 'orders.dlx.v2' of type 'longstr'
    but current is the value 'orders.dlx.v1' of type 'longstr',
  class-id=50, method-id=10)
```

Key points to read:

1. **`406`**: inequivalence case.
2. **`queue orders.work`**: name of the requested resource.
3. **`vhost /orders`**: inspect the resource only in the **right vhost and right cluster**.
4. **`x-dead-letter-exchange`**: the mismatched field; do not guess other fields yet.
5. **`received orders.dlx.v2`**: the value the client sent.
6. **`current orders.dlx.v1`**: the value currently on the broker.
7. **`class-id / method-id`**: helps identify the AMQP method, e.g., queue.declare.

In Spring AMQP, the error is wrapped in exceptions such as `AmqpIOException`/shutdown signals depending on call path and version. Do not write diagnostic rules matching only one English log phrase; focus on the reply code and resource.

## 6. Why Can `RabbitAdmin` Widen the Blast Radius?

### 6.1. Sources of Auto-Declaration

Spring can automatically declare topology via:

- `Queue`/`Exchange`/`Binding` beans and `Declarables`.
- `RabbitAdmin`/`AmqpAdmin` when a connection is established.
- `@QueueBinding`/`@RabbitListener` annotations that declare objects.
- Listener containers requesting redeclaration of certain missing resources, depending on configuration.

Spring example:

```java
import org.springframework.amqp.core.Binding;
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrdersTopology {
    @Bean
    DirectExchange ordersEvents() {
        return new DirectExchange("orders.events", true, false);
    }

    @Bean
    Queue ordersWork() {
        return QueueBuilder.durable("orders.work").build();
    }

    @Bean
    Binding ordersCreated(
            @Qualifier("ordersWork") Queue work,
            @Qualifier("ordersEvents") DirectExchange exchange) {
        return BindingBuilder.bind(work).to(exchange)
                .with("orders.created");
    }
}
```

**You do not need to call `rabbitAdmin.declareQueue(...)` explicitly** to hit 406: simply having auto-declared topology beans is enough once the lifecycle runs.

### 6.2. Errors Appearing After Reconnect Even Long After Deploy

A typical sequence:

1. Broker queues were pre-provisioned by IaC.
2. App deploys a new version or switches profile/env with different `Queue` bean config.
3. Existing connections stay alive or declarations have not triggered yet.
4. After a reconnect, `RabbitAdmin` re-runs declarations.
5. The broker detects the mismatch and returns 406; listeners may fail as a result.

Thus **the network is not always the root cause**. Reconnect may simply be the trigger that exposes a pre-existing topology contract drift.

### 6.3. What Does `ignoreDeclarationExceptions` Mean?

```java
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.amqp.rabbit.core.RabbitAdmin;

RabbitAdmin admin = new RabbitAdmin(connectionFactory);
admin.setIgnoreDeclarationExceptions(false);
```

By default, `RabbitAdmin` may **abort the declaration chain** on the first error, leaving subsequent queues/bindings undeclared and causing cascading failures. Enabling `setIgnoreDeclarationExceptions(true)` allows the admin to **log the error and continue declaring remaining items**, **not** make the broker alter the mismatched queue/exchange.

Use this only alongside a clear migration plan, alerts, and verification of all critical topology. Do not use it merely to "make the app start green" while routing is broken. Spring publishes `DeclarationExceptionEvent` when a declaration exception occurs; instrument and alert on this event.

### 6.4. `spring.rabbitmq.dynamic=false` and Its Real Limits

```yaml
spring:
  rabbitmq:
    dynamic: false
    host: rabbitmq.internal
    virtual-host: /orders
    username: orders-runtime
    password: ${RABBITMQ_PASSWORD}
```

This property instructs Spring Boot **not to auto-create an `AmqpAdmin` bean**; it **does not remove custom admin beans defined by the application**. It makes sense for runtime producers/consumers when topology is managed by IaC/provisioners, **provided** you have readiness checks/alerts verifying that queues/exchanges/bindings exist. Do not use it to hide a broken deployment configuration without knowing the real routing state.

### 6.5. Multiple Admins or Multiple Brokers

If an application has multiple `RabbitAdmin`/`ConnectionFactory` beans, `Declarable` beans may be declared by multiple admins against different targets. Use `setExplicitDeclarationsOnly(true)` and `setAdminsThatShouldDeclare(...)` to scope them properly.

```java
// Scoping pattern (place in actual bean configuration).
RabbitAdmin admin = new RabbitAdmin(connectionFactory);
admin.setExplicitDeclarationsOnly(true);

Queue queue = QueueBuilder.durable("orders.work").build();
queue.setAdminsThatShouldDeclare(admin);
```

This snippet illustrates the API: to be auto-declared, actual objects must still be registered in the Spring context as beans or `Declarables`. `AbstractRoutingConnectionFactory` only selects the target connection; it **does not synchronize topology across brokers**.

## 7. Non-Destructive Evidence Collection Runbook

### Step 1. Record the Initial Error and Scope

Record the UTC timestamp, broker/cluster, vhost, user, queue/exchange name, release/config version, `received/current` reply-text, and first declaration stack trace. Capture queue depth/ready/unacked, DLQ, publisher confirms/returns, and consumer state **before restarting**.

### Step 2. Inspect Actual Broker Resources

On the broker via RabbitMQ CLI:

```bash
rabbitmqctl list_queues -p /orders \
  name type durable auto_delete arguments messages \
  messages_ready messages_unacknowledged consumers

rabbitmqctl list_exchanges -p /orders \
  name type durable auto_delete arguments

rabbitmqctl list_bindings -p /orders
```

Supported columns may vary by RabbitMQ version. If the CLI reports an invalid field, run `rabbitmqctl help list_queues`/`list_exchanges` to inspect capabilities for that version rather than assuming the broker lost data.

Management HTTP API (using an observer credential with appropriate permissions):

```text
GET /api/queues/%2Forders/orders.work
GET /api/exchanges/%2Forders/orders.events
GET /api/bindings/%2Forders
```

Vhost `/orders` must URL-encode the leading slash as `%2F`. Example:

```bash
curl -sS -u observer \
  'https://rabbitmq-management.internal/api/queues/%2Forders/orders.work' |
  jq '{
    name, vhost, type, durable, auto_delete, arguments,
    policy, operator_policy, effective_policy_definition,
    messages, messages_ready, messages_unacknowledged
  }'

curl -sS -u observer \
  'https://rabbitmq-management.internal/api/exchanges/%2Forders/orders.events' |
  jq '{name,vhost,type,durable,auto_delete,internal,arguments}'
```

Never pass hardcoded plaintext passwords in commands/logs. JSON fields may vary depending on broker version and queue type.

### Step 3. Find Who Is Sending the Mismatched Declaration

Inspect the **actual running deployment**, not just code on the current branch:

- `QueueBuilder.durable`/`nonDurable`, `.quorum()`, `.ttl()`, `.deadLetterExchange()`, `new Queue(...)`.
- `DirectExchange`/`TopicExchange`, auto-delete/internal, alternate exchange.
- `@RabbitListener(bindings=...)`, `@QueueBinding`, `Declarables` beans.
- Custom `RabbitAdmin` beans, `spring.rabbitmq.dynamic`, profiles, and startup/recovery lifecycle.
- IaC, RabbitMQ definitions, user policies/operator policies, vhost DQT, and queue types.

### Step 4. Compare Side by Side in a Table

| Attribute | Existing on broker | App attempts to declare | Assessment |
| --- | --- | --- | --- |
| Queue/vhost | `orders.work / /orders` | `orders.work / /orders` | Name matches. |
| Durable | `true` | `true` | Matches. |
| Auto-delete | `false` | `false` | Matches. |
| Type | `quorum` | `classic` | Critical mismatch. |
| `x-message-ttl` | None | `5000` | Argument mismatch. |
| `x-dead-letter-exchange` | `orders.dlx` | `orders.dlx` | Matches. |

**Even one wrong field** makes declaration fail. Check both **value and data type** of optional arguments.

## 8. Which Solutions Are Safe, and Which Are Dangerous?

```mermaid
flowchart TD
    A["406 inequivalent arg"] --> B{"Did client declare wrong<br/>vs active contract?"}
    B -->|"Yes"| C["Fix bean/config to standard contract<br/>then canary"]
    B -->|"No"| D{"Does attribute support policy<br/>and is not blocked by hardcoded arg?"}
    D -->|"Yes"| E["Controlled policy change<br/>verify effective config"]
    D -->|"No"| F["Queue/exchange v2<br/>migrate + cutover"]
    C --> G["Confirm + routing + consumer ack<br/>reconcile event IDs"]
    E --> G
    F --> G
```

### 8.1. When the New Code Is at Fault

The broker already has a durable queue, while the code declares:

```java
@Bean
Queue wrong() {
    return new Queue("orders.work", false);
}
```

If the **standard topology contract** is durable, simply fix it to:

```java
@Bean
Queue ordersWork() {
    return QueueBuilder.durable("orders.work").build();
}
```

Verify all accompanying arguments, deploy a canary, confirm 406 disappears, and confirm listeners work. **Do not delete the queue**: existing data belongs to the application.

### 8.2. RabbitMQ Policies for TTL/DLX

For attributes **supported dynamically via RabbitMQ policies**, prefer policies over hardcoding x-arguments in `QueueBuilder`. Illustrative controlled change command:

```bash
# Run only after approval in staging or via a change request!
rabbitmqctl set_policy -p /orders \
  orders-work-policy '^orders\.work$' \
  '{"message-ttl":30000,"dead-letter-exchange":"orders.dlx"}' \
  --apply-to queues
```

**Warning:** Policies can change message TTL/DLX immediately; evaluate retention, retries, DLQs, and existing payloads. If the client **already hardcoded the same key** in x-arguments, the client-provided value typically **takes precedence over user policies**. Operator policies have their own precedence/limit rules. Never set a policy and assume the new value took effect: inspect `arguments` and `effective_policy_definition`.

Queue type or max priority **cannot be converted to another type via policy**. Distinguish runtime policy changes from immutable structural changes.

### 8.3. `ignoreDeclarationExceptions` Is Not a Solution

| "Quick fix" | Risk |
| --- | --- |
| Delete queue and restart | Loses ready messages, affects unacked/retry/DLQ, risks business data loss. |
| `purgeQueue()` | Only deletes ready messages, **does not fix flags/args**; pointless data loss. |
| Permanently ignore exceptions | Topology remains mismatched; app may run with other resources undeclared. |
| Disable admin without verifying bindings | Declaration error disappears, yet publisher traffic may become unroutable. |
| Increase restart/recovery interval | Only prolongs the failure loop without fixing the contract. |
| Grant app `configure/write/read=.*` | Expands privileges without making properties equivalent. |
| Add infinite publisher retries | Can duplicate events and cause hot loops when topology is broken. |

**Never** edit `x-queue-type` on an old queue expecting the broker to migrate data. Use a controlled migration.

## 9. V2 Queue Migration When Attributes Cannot Change in Place

When you genuinely must switch classic to quorum, enable priority, change durability, or incompatibly change queue lifecycle, create **new resources** and shift traffic in stages.

### 9.1. Classic-to-Quorum Example

Initial topology:

```text
orders.events (direct)
    -- orders.created --> orders.work (classic)
                              |
                         consumer v1
```

New topology:

```text
orders.events.v2 (direct)
    -- orders.created --> orders.work.v2 (quorum)
                              |
                         consumer v2
```

In Spring AMQP, the new bean can be:

```java
@Bean
Queue ordersWorkV2() {
    return QueueBuilder.durable("orders.work.v2")
            .quorum()
            .build();
}
```

This is a **differently named queue** from the old one; the broker does not automatically copy messages between them.

### 9.2. Safe Cutover Procedure

1. **Inventory:** capture queue type, durable, arguments, TTL/DLX, ready/unacked, consumers, bindings, queue leader, DLQ, and outbox/accepted event counts.
2. **Provision v2:** create new queues/exchanges/bindings via IaC or a topology account with appropriate permissions, leaving v1 untouched.
3. **Canary:** publish a few test event IDs through the v2 path, await publisher confirms, verify returns/routing, consumer commits, and acks.
4. **Prepare rollback:** document how to revert routing back to v1 and how to handle events that already entered v2. Do not define rollback as "delete v2."
5. **Controlled ingress pause/throttle:** if the app persists durably into a transactional outbox, pausing outbox dispatch creates a clean cutover boundary. Do not declare success for requests held only in RAM.
6. **Drain v1:** let v1 consumers drain ready/unacked messages or explicitly record non-terminal events and a migration plan.
7. **Switch routing/producers:** point to the new target via feature flag or controlled rollout. If both targets receive events simultaneously, idempotency across both paths is mandatory.
8. **Reconcile:** match `eventId` values from accepted/outbox records against DB state; inspect v1, v2, retry queues, and DLQs.
9. **Ramp traffic gradually:** 10% -> 25% -> 50% -> 100% only when p95/p99, ack rate, queue backlog, DLQ, and broker quorum are stable (percentages are illustrative).
10. **Decommission:** delete v1 only after messages and business outcomes are processed/reconciled, with owner sign-off and archived evidence.

### 9.3. Preserving Ordering and Preventing Duplicate Processing

A **dual-route** phase can deliver the same `OrderCreated(eventId=E-101)` into two queues. If both v1 and v2 update the same DB without a unique `eventId`, side effects can happen **twice**. If strict ordering is required, shift traffic by aggregate key/partition, use a fenced cutover point, or pause and drain before cutover. **Never** assume RabbitMQ maintains global ordering across two separate queues.

A minimal idempotent consumer uses a unique constraint:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(128) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

The marker must be written **in the same DB transaction as the business mutation**, and during dual-route the same logical consumer group should share the same processing identifier or appropriately scoped idempotency key. If two consumer groups have independent purposes, separate their group names intentionally so they do not block legitimate processing.

### 9.4. Changing a Direct Exchange to Topic

The broker has `orders.events` of type `direct`; the app wants `topic`. Do not change it in place:

```text
orders.events       (direct, old)
orders.events.v2    (topic, new)
```

Create the v2 exchange, add intended wildcard bindings, run canary publishes with sample routing keys (matching, non-matching, multi-target), verify confirms/returns, and migrate publishers according to plan. Never delete the old exchange while producers still publish to it, and never treat `orders.*` as a wildcard on a direct exchange.

## 10. Spring AMQP Patterns with Clear Ownership

### 10.1. Dedicated Topology Provisioner

For runtime apps not allowed to create new resources, place topology inside a dedicated profile:

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@Profile("topology")
class OrdersV2Topology {
    @Bean
    Declarables ordersV2Declarables() {
        DirectExchange exchange =
                new DirectExchange("orders.events.v2", true, false);
        Queue work = QueueBuilder.durable("orders.work.v2")
                .quorum()
                .build();

        return new Declarables(
                exchange,
                work,
                BindingBuilder.bind(work).to(exchange)
                        .with("orders.created"));
    }
}
```

Run the provisioner deployment with the `topology` profile and credentials allowed to declare, verify results, and record the topology version. Runtime `producer` and `consumer` services do not need this profile and should hold minimal permissions. Avoid letting all three app roles silently declare different topologies.

### 10.2. Listeners Use Only Pre-Existing Queues

```java
import org.springframework.amqp.rabbit.annotation.RabbitListener;
import org.springframework.stereotype.Component;

@Component
public class OrdersConsumer {
    private final OrderProjectionService service;

    public OrdersConsumer(OrderProjectionService service) {
        this.service = service;
    }

    @RabbitListener(queues = "orders.work.v2")
    public void handle(OrderCreatedEvent event) {
        // service handles transactions and idempotency; returns on success.
        service.applyIdempotently(event);
        // With AUTO ack, the listener container acks after the method returns.
    }
}
```

`OrderProjectionService` and `OrderCreatedEvent` are illustrative domain classes; the application needs an appropriate message converter/schema. If the queue has not been provisioned beforehand, the listener may fail or retry startup. **This is a genuine topology defect**, not something to "fix" by granting the consumer full configure rights.

### 10.3. Prevent Multiple Admins from Redeclaring the Wrong Queue

Spring AMQP supports conditional declaration:

```java
RabbitAdmin admin = new RabbitAdmin(targetConnectionFactory);
admin.setExplicitDeclarationsOnly(true);

Queue queue = QueueBuilder.durable("orders.work.v2")
        .quorum().build();
queue.setAdminsThatShouldDeclare(admin);
```

This snippet demonstrates the APIs to use in real configuration. For `RabbitAdmin` to auto-declare them, these objects must still be registered as beans or `Declarables` in the application context; local variables inside a test method are not enough. In multi-broker systems, each `RabbitAdmin` must be bound to the **exact vhost/broker**, without sharing the same topology beans across targets with different contracts.

### 10.4. Observability and Alerting on Declaration Failures

When a declaration fails, `RabbitAdmin` can emit `DeclarationExceptionEvent`. Alert on this event and log **resource + vhost + reply code**, while checking:

- Did 406 happen at startup or after a reconnect?
- Which bean was the admin declaring when it failed?
- How many queues/consumers were affected because the admin aborted the declaration chain?
- Are backlog and DLQ growing or stable?
- Did a deployment, feature flag, or IaC change occur near the error timestamp?

**Do not** log secrets. Never treat `/actuator/health` returning UP as proof that all bindings and queues are healthy.

## 11. Testing 406 Against a Real RabbitMQ Broker with Testcontainers

Unit tests can verify that a builder produces expected arguments, yet **cannot** prove RabbitMQ returns 406 and closes the channel. Testcontainers starts a real broker to verify protocol behavior. Below is a JUnit 5 example using the RabbitMQ Java Client bundled with `spring-boot-starter-amqp`.

### 11.1. Maven Dependencies

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-amqp</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-test</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>rabbitmq</artifactId>
    <scope>test</scope>
</dependency>
<dependency>
    <groupId>org.testcontainers</groupId>
    <artifactId>junit-jupiter</artifactId>
    <scope>test</scope>
</dependency>
```

Select Spring Boot/Testcontainers versions from a compatible BOM. Docker/container runtime must be available locally and in CI.

### 11.2. Complete Example Reproducing Queue and Exchange Mismatches

The `DeclarationEquivalenceIT` class below uses `rabbitmq:4.1-management` strictly in a test environment. Credentials `it-user/it-pass` are sample isolated-container credentials, **never for production use**.

```java
package example.amqp;

import com.rabbitmq.client.BuiltinExchangeType;
import com.rabbitmq.client.Channel;
import com.rabbitmq.client.Connection;
import com.rabbitmq.client.ConnectionFactory;
import java.io.IOException;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.RabbitMQContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;
import static org.assertj.core.api.Assertions.*;

@Testcontainers
class DeclarationEquivalenceIT {

    @Container
    static RabbitMQContainer broker = new RabbitMQContainer(
            DockerImageName.parse("rabbitmq:4.1-management"))
            .withAdminUser("it-user")
            .withAdminPassword("it-pass");

    private Connection openConnection() throws Exception {
        ConnectionFactory cf = new ConnectionFactory();
        cf.setHost(broker.getHost());
        cf.setPort(broker.getAmqpPort());
        cf.setUsername(broker.getAdminUsername());
        cf.setPassword(broker.getAdminPassword());
        return cf.newConnection();
    }

    @Test
    void queueDurabilityMismatchClosesChannelNotConnection()
            throws Exception {
        try (Connection conn = openConnection()) {
            try (Channel first = conn.createChannel()) {
                first.queueDeclare("it.orders.q",
                        true, false, false, null);
            }

            Channel incompatible = conn.createChannel();
            try {
                assertThatThrownBy(() ->
                        incompatible.queueDeclare("it.orders.q",
                                false, false, false, null))
                        .isInstanceOf(IOException.class);

                assertThat(incompatible.isOpen()).isFalse();
            } finally {
                if (incompatible.isOpen()) incompatible.close();
            }

            // Original resource still exists; connection remains usable.
            try (Channel correct = conn.createChannel()) {
                correct.queueDeclare("it.orders.q",
                        true, false, false, null);
                assertThat(correct.isOpen()).isTrue();
            }
        }
    }

    @Test
    void exchangeTypeMismatchAlsoFails() throws Exception {
        try (Connection conn = openConnection()) {
            try (Channel first = conn.createChannel()) {
                first.exchangeDeclare("it.events.x",
                        BuiltinExchangeType.DIRECT, true);
            }

            Channel incompatible = conn.createChannel();
            try {
                assertThatThrownBy(() ->
                        incompatible.exchangeDeclare("it.events.x",
                                BuiltinExchangeType.TOPIC, true))
                        .isInstanceOf(IOException.class);

                assertThat(incompatible.isOpen()).isFalse();
            } finally {
                if (incompatible.isOpen()) incompatible.close();
            }

            try (Channel correct = conn.createChannel()) {
                correct.exchangeDeclare("it.events.x",
                        BuiltinExchangeType.DIRECT, true);
                assertThat(correct.isOpen()).isTrue();
            }
        }
    }
}
```

**Test goal:** assert that the non-equivalent request fails and closes the channel, while a **new** channel can declare with the right configuration, proving the existing resource was neither deleted nor altered. In some RabbitMQ Java Client versions, shutdown signals are wrapped in `IOException`; for deeper checks, additional tests should decode reply code `406` from the shutdown reason or logs instead of relying solely on message strings.

### 11.3. Expanding the Integration Test Suite

| Test | Setup | Expected |
| --- | --- | --- |
| Idempotent queue | Two declares with identical `durable/autoDelete/args`. | Both succeed. |
| Durable mismatch | `true` then `false` with the same name. | 406, channel closes, old queue intact. |
| TTL mismatch | Queue without TTL, then add `x-message-ttl`. | 406 under normal equivalence checks. |
| Exchange type mismatch | `direct` then `topic` with the same name. | 406, old exchange remains direct. |
| Queue type mismatch | Classic vs quorum. | Test under your environment's version/DQT policy; typically 406. |
| Spring reconnect | `RabbitAdmin` redeclares standard config. | Listener works, no `DeclarationExceptionEvent`. |
| Config drift | New manifest drifts from broker. | Deployment verification fails, **does not delete queue**. |
| Multi-broker | Each admin declares to its own target. | Does not touch another broker with a different queue type. |

For parallel test suites, use isolated broker instances/test vhosts or unique resource prefixes. Never run negative tests against queues containing production messages. `mvn test`/`gradle test` should only run in approved QA pipelines; this Markdown article **has not executed** these tests.

## 12. Quick Triage Matrix for On-Call Engineers

| Symptom | Primary hypothesis | Next step |
| --- | --- | --- |
| `406 inequivalent arg durable` | One app uses `nonDurable` while existing queue is durable. | Align bean with the running contract. |
| `406 x-message-ttl current none` | New app added hardcoded TTL. | Choose policy or migration; evaluate TTL impact on existing messages. |
| `406 x-queue-type` | Classic/quorum or DQT mismatch. | Compare actual queue type, vhost DQT, and version; plan v2. |
| `406 exchange type` | Direct/topic mismatch. | Inspect exchange bean and plan v2 rollout. |
| Error after reconnect | `RabbitAdmin` redeclaring drifted config. | Check initial declaration and most recent release/config. |
| Error only on broker B | Multi-admin wrong target or different topologies across brokers. | Scope `Declarable` and ConnectionFactory beans. |
| Listener restarts repeatedly | Earlier declaration failed with 406. | Find root exception; do not merely increase retries. |
| `403 ACCESS_REFUSED` | Missing declare permission. | Check user/vhost/permissions; do not tweak TTL to fix it. |
| `404 NOT_FOUND` | Resource does not exist or wrong vhost. | Check provisioner/bindings and URI. |
| `405 RESOURCE_LOCKED` | Exclusive queue held by another connection. | Use anonymous/server-named reply queues. |
| App UP but no business events | 406 ignored or wrong bindings. | Check publisher confirms/returns, routing, and consumer acks. |

## 13. Production Incident Runbook

### 13.1. Detection Phase

1. Capture the first `reply-code=406`, resource/vhost, and `received/current`.
2. Inspect live broker topology via **read-only** CLI/API alongside ready/unacked/DLQ counts.
3. Identify which deployment/config/owner issued the declaration; trace `RabbitAdmin` and beans.
4. Pause unnecessary topology changes; do not purge or delete.
5. If backlog grows large, throttle ingress cleanly and persist accepted events/outbox durably.

### 13.2. Remediation Phase

1. If the client is wrong: revert config to the active standard contract.
2. If changing a policy-supported attribute: open a change request, verify precedence/effective values, and evaluate existing messages.
3. If changing an immutable attribute: create queue/exchange v2, run canary, drain/cutover, and verify rollback.
4. Never use `ignoreDeclarationExceptions` as a substitute for fixing the defect.
5. On staging with the same RabbitMQ version, test declaration, publisher confirms, mandatory returns, routing, consumer acks, and DLQ.

### 13.3. Criteria to Reopen Traffic

Only when:

- No more 406 errors occur when declaring with the **approved config**.
- Queues/exchanges/bindings exist in the right vhost with the right types and arguments.
- Canary producer publishes are confirmed **and** not returned when routing is expected.
- Consumers receive, commit business state, and ack the broker; DLQ/retry counts do not spike abnormally.
- Old/v2 queues and outbox have **reconciled event IDs** with no orphaned messages.
- An owner is actively monitoring backlog, p95/p99 latency, redeliveries, and rollback readiness after cutover.

**An app process being healthy does not mean processing has recovered.** A queue might exist on an old broker or wrong vhost, or messages might not be routing to the intended queue.

## 14. Scenario Practice Exercises

### Scenario A — Adding TTL to a Live Queue

Queue `payments.work` currently has no x-arguments. A new app adds `QueueBuilder.durable("payments.work").ttl(10000)`. Explain why 406 can happen; propose a policy approach, evaluate impact on existing queued messages and DLX, without deleting the queue.

### Scenario B — Two Apps Co-Owning One Queue

Service A declares `QueueBuilder.durable("reports.work")`; Service B declares `QueueBuilder.nonDurable("reports.work")`. Both run `RabbitAdmin` against the same vhost. Whichever deploys first succeeds; the second hits 406. Design **a single topology contract** with a provisioner and split runtime app permissions.

### Scenario C — Switching Direct to Topic

The broker has direct exchange `orders.events`; code changes it to `TopicExchange("orders.events")`. Explain why 406 is the right behavior and write an `orders.events.v2` plan with a canary verifying wildcard routing and publisher returns.

### Scenario D — Policies and Hardcoded x-args

An operator sets policy message TTL `30000` while the app hardcodes `x-message-ttl=60000`. Inspect `arguments`, `effective_policy_definition`, and precedence; never assume from the policy name alone that the effective TTL changed.

### Scenario E — Failure Explodes Only on Reconnect

An app runs for a long time, and after a network hiccup 406 errors start appearing. Analyze `RabbitAdmin` auto-declaration and locate drift between the app release and broker, rather than assuming RabbitMQ changed queue types on its own.

### Scenario F — Exchange/Queue in the Wrong Vhost

Broker `/orders` has quorum queue `orders.work`, while the app accidentally connects to `/` and auto-creates a classic queue of the same name. A 406 error may **not appear on the wrong vhost** because the new resource succeeded; routing and consumption remain broken. Thus **the absence of 406 does not prove topology is correct**.

## 15. Self-Check Questions

1. When declaring an existing queue with a different `durable` flag, does the broker alter the queue or close the channel?
2. Which side do `received` and `current` in the reply text refer to?
3. Why can adding `x-message-ttl` to an existing queue bean cause a 406 failure?
4. Can a classic queue be converted to quorum simply using `QueueBuilder.quorum()`?
5. Why can a single 406 error trigger a cascade of listener startup failures?
6. Does `RabbitAdmin.setIgnoreDeclarationExceptions(true)` cause the existing resource to be updated?
7. Does `spring.rabbitmq.dynamic=false` remove custom-defined `RabbitAdmin` beans?
8. Why might a policy fail to override a hardcoded x-argument?
9. How does `406` differ from `403`, `404`, and `405`?
10. When switching a direct exchange to topic, should you rename it or redeclare with the same name?
11. During a v2 queue migration, how do you prevent processing the same event twice?
12. Why is observing `messages_ready=0` insufficient to prove cutover succeeded?
13. What does Testcontainers prove that Mockito cannot?
14. With multiple brokers, which Spring APIs scope declarables to the right admin?
15. When 406 appears after a reconnect, what is the first thing to inspect?

**Suggested answers:** (1) 406 and closes the channel, leaving the old queue untouched; (2) `received` is the new request, `current` is the broker; (3) equivalence of x-arguments; (4) no, migration is required; (5) admin may abort the declaration chain and containers retry; (6) no; (7) no, it only disables Boot's auto-created admin; (8) client args take precedence over user policies; (9) mismatch / missing permission / missing resource / exclusive lock respectively; (10) create a v2 exchange; (11) event IDs, idempotent DB transactions, controlled cutover; (12) unacked/DLQ/unroutable messages may still exist; (13) real 406 protocol errors and channel closures; (14) `setExplicitDeclarationsOnly` and `setAdminsThatShouldDeclare`; (15) the original declaration error and config drift.

## 16. Conclusion

**`PRECONDITION_FAILED - inequivalent arg`** is not RabbitMQ arbitrarily breaking deployments. It is a safeguard protecting **resource consistency**: existing queues and exchanges must not silently change durability, type, or optional arguments simply because a new app version asks for something different.

Effective diagnostic workflow:

1. Read `406` along with `resource/vhost/received/current`.
2. Inspect actual broker queues/exchanges via CLI/API and compare with Spring beans, config, IaC, and policies.
3. Identify `RabbitAdmin` auto-declarations and each admin's scope.
4. Fix the app if the app is wrong, use policies when dynamic changes are supported, or **migrate to v2 resources** when metadata is immutable.
5. Verify against a real broker, run canary publish/consume, and **reconcile message/event IDs** before closing the incident.

The goal is not merely removing 406 errors from logs, but restoring the **publish -> route -> consume -> ack** pipeline without losing messages, duplicating business execution, or accidentally destroying active topology.

## References

- [RabbitMQ — Queues](https://www.rabbitmq.com/docs/queues): property equivalence, code 406, optional arguments, default queue type, and immutable attributes.
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges): exchange type, durability, auto-delete, internal, and arguments.
- [RabbitMQ — Channels](https://www.rabbitmq.com/docs/channels): protocol errors 406/403/404/405 and channel closure.
- [RabbitMQ — Policies](https://www.rabbitmq.com/docs/policies): user/operator policies, precedence, and runtime configuration.
- [Spring AMQP — Configuring the Broker](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html): `RabbitAdmin`, automatic declaration, `ignoreDeclarationExceptions`, `DeclarationExceptionEvent`, and conditional declaration.
- [Spring AMQP — Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): `autoDeclare`, admin scoping, and listener recovery.
- [Spring Boot — Common Application Properties](https://docs.spring.io/spring-boot/appendix/application-properties/): `spring.rabbitmq.dynamic` and connection properties.
- [Testcontainers — RabbitMQ Module](https://java.testcontainers.org/modules/rabbitmq/): RabbitMQContainer and mapped ports in integration tests.
- [RabbitMQ — Reliability](https://www.rabbitmq.com/docs/reliability): publisher confirms, consumer acknowledgements, redelivery, and recovery.
