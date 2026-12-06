# Immutable Properties and Why Not Everything Can Be Modified in Place

> **Chapter:** Configuration and Policies  
> **Scope:** RabbitMQ AMQP 0-9-1, Java/Spring AMQP, RabbitMQ policies, and safe topology change planning.

## 1. Practical Scenario: Config Changed, Application Fails to Start

An order-processing system has used queue `orders.jobs` for months. The old application version declared:

```java
Queue orders = QueueBuilder.durable("orders.jobs")
        .withArgument("x-queue-type", "classic")
        .build();
```

Operations wants higher durability via quorum queues and updates the code to:

```java
Queue orders = QueueBuilder.durable("orders.jobs")
        .withArgument("x-queue-type", "quorum")
        .build();
```

When the application boots, `RabbitAdmin` sends `queue.declare` with the **same name** `orders.jobs`. RabbitMQ sees the existing queue is type `classic`. Instead of converting it internally to quorum, the broker may return **`406 PRECONDITION_FAILED`** due to an inequivalent definition and close the declaring channel.

This is not "Spring AMQP failing to sync config." It is a fundamental RabbitMQ principle: **declaring a resource with the same name is not updating an existing resource**.

Some settings can be changed via **policies** while the broker runs, while certain attributes define a queue or exchange's storage structure, lifecycle, and behavior from creation and **cannot be modified in place**.

### Learning Objectives

After this lesson, you will be able to:

1. Explain `queue.declare` and `exchange.declare` as "create or verify equivalence" operations, not `ALTER` statements.
2. Distinguish immutable properties, policy-updatable parameters, and consumer-side configurations.
3. Analyze `PRECONDITION_FAILED`, `RESOURCE_LOCKED`, and permission errors when Spring AMQP declares topology.
4. Understand precedence among application `x-arguments`, user policies, and operator policies.
5. Choose accurately among **updating a policy**, **changing bindings**, and **creating a new queue and migrating**.
6. Write Java/Spring AMQP code and CLI commands demonstrated on a test broker/vhost.
7. Design migration plans that prevent message loss, duplicates, prolonged processing outages, or accidental deletion of production resources.

## 2. Concept: Declaration Is Not an Update

In AMQP 0-9-1, `queue.declare` supplies a name, `durable`, `exclusive`, `autoDelete`, and an `arguments` map. RabbitMQ handles two cases:

- **No queue with that name exists in the vhost:** creates a new queue with the valid attributes.
- **Already exists:** checks equivalence of the attributes being verified. If equivalent, returns `Declare-Ok` and leaves the old queue untouched. If any attribute is inequivalent, returns a **channel-level** error—typically `406 PRECONDITION_FAILED`—and the existing queue does not transform into the new configuration.

Similarly, `exchange.declare` cannot convert a `direct` exchange into `topic` simply by redeclaring it with the same name.

```mermaid
flowchart TD
    A["Client calls queue.declare"] --> B{"Name exists in vhost?"}
    B -->|"No"| C{"Attributes valid?"}
    C -->|"Yes"| D["Create new queue"]
    C -->|"No"| E["Declaration error"]
    B -->|"Yes"| F{"Checked attributes equivalent?"}
    F -->|"Yes"| G["Declare-Ok; queue unchanged"]
    F -->|"No"| H["406 PRECONDITION_FAILED; close channel"]
    D --> I["Application continues"]
    G --> I
```

**"Idempotent declaration"** means you can declare repeatedly with the **same equivalent definition** without creating duplicate resources. It does **not** mean you can send a new definition to make the broker morph the existing queue.

**Notable exception:** Equivalence checks for `x-queue-type` may be relaxed by RabbitMQ settings in certain cases, or queue type may come from the vhost's **default queue type (DQT)**. That only adjusts **how redeclaration checks behave**, **not a conversion from classic to quorum**. Always check the queue's actual type rather than inferring it merely because `declare` succeeded.

## 3. Which Attributes Are Fixed, and Which Can Be Adjusted?

Do not oversimplify into "all `x-arguments` are immutable" and "all policies can edit anything." In practice, each parameter has its own rules.

| Property / Setting | Example | Modifiable Directly on Existing Queue? | Appropriate Way to Change |
| --- | --- | --- | --- |
| Queue name in vhost | `orders.jobs` | **No** (no rename operation) | Create another queue and migrate traffic |
| `durable` | `true` / `false` | **No** | New queue, migrate data if needed |
| `exclusive` | `true` / `false` | **No** | New queue; consider server-named queues |
| `autoDelete` | `true` / `false` | **No** | New queue |
| Queue type | `x-queue-type=classic/quorum` | **No** | New queue with right type, migration |
| Classic max priorities | `x-max-priority=5` | **No** | New queue with different limit |
| Queue message TTL | `x-message-ttl` / policy `message-ttl` | **Yes via policy** when supported | User policy works unless overridden by hard-coded `x-argument` |
| Queue length limit | `x-max-length` / policy `max-length` | **Yes via policy** | Apply policy while controlling impact on messages |
| Max length bytes | `x-max-length-bytes` / policy `max-length-bytes` | **Yes via policy** | Apply policy |
| Queue expiration | `x-expires` / policy `expires` | **Yes via policy** on supporting queue types | Apply policy, verify unused conditions |
| Dead-letter exchange | `x-dead-letter-exchange` / policy `dead-letter-exchange` | **Yes via policy** | Apply policy and verify path to DLX |
| Dead-letter routing key | `x-dead-letter-routing-key` / policy `dead-letter-routing-key` | **Yes via policy** | Apply policy |
| Quorum delivery limit | `delivery-limit` via policy | Yes, depending on version/feature | Apply policy and verify effective value |
| Exchange type | `direct`, `topic`, `fanout` | **No** | New exchange and update publishers/bindings |
| Exchange `durable` / `autoDelete` | `true` / `false` | **No** via redeclaration | New exchange |
| Routing binding | `orders.created -> orders.q` | **Yes** via bind/unbind | Manage bindings; does not alter queue properties |
| Prefetch / concurrency | `prefetch=20`, `concurrency=4` | Not a fixed queue property | Listener/container config, may require listener restart |
| Publisher confirm / consumer ack | `publisher-confirm-type`, `acknowledge-mode` | Not a queue property | Client/container config depending on setup |

**Version note:** Policy-supported parameters and applicability differ across classic, quorum, and streams as well as RabbitMQ versions. Always consult documentation for the exact version and queue type running. "Updatable via policy" does not imply instantaneous effect on all existing messages or zero risk.

## 4. Why Are Some Properties Immutable?

### 4.1. Queue Type Changes the Storage and Replication Model

Classic queues and quorum queues differ by far more than a metadata label:

- **Classic queues** use a storage and scheduling model tailored to classic queues.
- **Quorum queues** use replication and consensus across a group of members/leader, with different constraints and handling options.
- Quorum queues require `durable=true` and do not support `exclusive` queues like classic queues do.

Changing `x-queue-type` requires preparing the new queue type, a strategy for existing messages, consumers, and publishers. The broker cannot safely preserve all attributes, ordering, and ACK states just from another `queue.declare`.

### 4.2. `durable` / `exclusive` / `auto-delete` Define Resource Lifecycle

- `durable` determines whether the queue definition survives broker restarts.
- `exclusive` binds the queue to the owning connection; closing that connection can delete the queue.
- `autoDelete` triggers deletion after having had at least one consumer and the last consumer leaves.

These are lifecycle contracts set at creation. Flipping `exclusive=false` to `true` while other connections are actively using the queue creates contradictions that cannot be solved by "updating a boolean."

### 4.3. Max Priorities Define Operational Structure

A classic priority queue builds internal priority dispatch queues for the declared levels. `x-max-priority` is not a dynamic length cap: it sets the supported priority level range at queue creation. Changing from 5 to 10 requires a new queue.

**Do not confuse** `x-max-priority` with a message's `priority` property. Message priority takes effect accordingly only when the queue supports priority.

### 4.4. Exchange Type Determines the Routing Algorithm

`direct` matches binding keys exactly, `topic` evaluates `*`/`#` wildcards, and `fanout` ignores routing keys. Changing an exchange type in place would alter the semantics of **every existing binding and publish**. The standard approach is creating a new exchange, configuring bindings, and deliberately pointing publishers to it.

## 5. `PRECONDITION_FAILED`: Reading the Error Accurately

Suppose a queue already exists with `durable=true`:

```text
queue = lab.config.orders.v1
durable = true
exclusive = false
auto_delete = false
arguments = {}
```

Another client redeclares:

```text
queue = lab.config.orders.v1
durable = false
exclusive = false
auto_delete = false
arguments = {}
```

The broker may respond with something like:

```text
PRECONDITION_FAILED - inequivalent arg 'durable'
for queue 'lab.config.orders.v1' in vhost '/':
received 'false' but current is 'true'
```

Exact wording depends on version and conflicting property, but the key sign is **channel closure with reply code 406**.

This leads to three consequences:

1. The existing queue **is not modified**. Existing messages in the queue are not deleted merely because of a declaration mismatch.
2. **The declaring channel is closed.** Further operations on that channel become invalid; Spring normally obtains a new channel from the connection factory for subsequent work.
3. If multiple applications declare the same queue with different definitions, the error can repeat on **every reconnect/startup**. Adding retries cannot fix this incompatibility.

Do not confuse `PRECONDITION_FAILED` with `RESOURCE_LOCKED` (e.g., accessing an exclusive queue from another connection) or `ACCESS_REFUSED` (insufficient permissions). Classify the error correctly before changing configurations.

## 6. Spring AMQP Example: Changing a Java File Does Not Change a Running Queue

### 6.1. Initial Queue Definition

In a Spring Boot app with the version-appropriate RabbitMQ AMQP 0-9-1 starter, a queue can be declared as a Spring bean:

```java
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class OrdersQueueConfig {
    public static final String QUEUE_NAME = "orders.jobs";

    @Bean
    Queue ordersQueue() {
        return QueueBuilder.durable(QUEUE_NAME)
                .withArgument("x-queue-type", "classic")
                .build();
    }
}
```

`RabbitAdmin` can automatically declare `Queue`, `Exchange`, and `Binding` beans on connection if auto-declaration is enabled. A `Queue` bean does not mean the queue exists only in the JVM: the actual object resides on the RabbitMQ broker inside the connection's **vhost**.

### 6.2. Changing `classic` to `quorum` Does Not Migrate

If you edit only one line:

```java
.withArgument("x-queue-type", "quorum")
```

and deploy with the same name `orders.jobs`, the existing queue stays `classic`. RabbitMQ does not change the type to match the new bean; when properties are inequivalent, declaration can fail with 406.

Likewise, changing to:

```java
QueueBuilder.nonDurable("orders.jobs").build();
```

does not turn an existing durable queue into non-durable. Never treat `RabbitAdmin.declareQueue` as an update-queue command.

**Note on relaxed checks:** Certain broker configurations relax queue-type comparison on redeclaration to assist version upgrades. Even if declaration succeeds, check actual broker metadata because the existing queue **was not converted**.

### 6.3. Deliberately Reproducing the Error on a Test Queue

On a **dedicated test broker/vhost**, run code using `AmqpAdmin`. Never use production queue names:

```java
import org.springframework.amqp.core.AmqpAdmin;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.amqp.AmqpException;

public class DeclarationMismatchDemo {
    public void run(AmqpAdmin admin) {
        String name = "lab.config.immutable.sample";

        // Create a new queue in the test vhost, initially durable.
        admin.declareQueue(QueueBuilder.durable(name).build());

        try {
            // Same name, different mandatory attribute.
            admin.declareQueue(QueueBuilder.nonDurable(name).build());
            throw new AssertionError("Expected mismatched declaration to fail");
        } catch (AmqpException expected) {
            System.out.println(
                    "Broker rejected inequivalent declaration: "
                    + expected.getMessage());
        }

        // Delete only if you own this queue on a test broker; never apply
        // this cleanup logic blindly to shared queues.
        admin.deleteQueue(name);
    }
}
```

In real code, use `try/finally` so cleanup runs even if assertions or declarations fail, while ensuring cleanup errors do not mask the original failure. This snippet illustrates the mechanism, not a complete unit test, and **must never run on a vhost with live data**.

A failed `queue.declare` can close the channel; `RabbitAdmin`/the connection factory opens a new channel for subsequent calls. Never keep using a `com.rabbitmq.client.Channel` that the broker closed.

## 7. Exchanges Also Have Properties That Cannot Change in Place

Example existing exchange:

```java
@Bean
DirectExchange ordersExchange() {
    return new DirectExchange("orders.events", true, false);
}
```

To get topic wildcards, you cannot simply change the bean to:

```java
@Bean
TopicExchange ordersExchange() {
    return new TopicExchange("orders.events", true, false);
}
```

and expect the broker to convert `direct` to `topic`. Since an exchange with that name already exists under the old type, declaration may be rejected due to type mismatch.

**However, bindings are separate resources:** you can add or remove bindings to adjust which queues receive messages from an existing exchange. Changing bindings can route new messages differently without deleting queues, but:

- It does not change the exchange type.
- It does not move messages already sitting in queues.
- It can create a window of duplicates or missed messages if deployed in the wrong order.
- It must account for multiple active publishers/consumers.

## 8. Which Problems Do Policies Solve?

A **RabbitMQ policy** is a vhost-scoped configuration applying to matching queues/exchanges by pattern and resource group. It fits **parameters that the broker allows changing dynamically**, such as TTL, queue length limits, or dead-letter exchanges.

```mermaid
flowchart TD
    A["Need a configuration change?"] --> B{"Is it an immutable declaration property?"}
    B -->|"Yes: type, durable, exclusive..."| C["Create new resource + migrate"]
    B -->|"No"| D{"Supported by runtime policy?"}
    D -->|"Yes"| E["Evaluate x-arguments / operator policy"]
    E --> F["Update policy in right vhost + observe"]
    D -->|"No"| G["Change client config / create new resource / follow feature docs"]
    F --> H["Verify effective configuration and message flow"]
    C --> H
```

Advantages of policies:

- Avoids editing Java code across every service to change policy-supported TTL/limits.
- Applies uniformly by **pattern and vhost**, fitting operational governance.
- Can be updated and reapplied while the broker runs, though propagation across clusters with many queues can take a moment.
- Avoids deleting/redeclaring queues just to update dynamically adjustable values.

Crucial point: **policies are not a workaround for immutability**. You cannot convert a classic queue into a quorum queue with a `queue-type` policy, change `x-max-priority` via policy, or alter `durable` via policy.

## 9. Practice: Changing TTL and `max-length` via Policy

Suppose you have queue `lab.config.orders.v1` on a **test broker**, without hard-coding TTL/length at declaration:

```java
Queue q = QueueBuilder.durable("lab.config.orders.v1").build();
rabbitAdmin.declareQueue(q);
```

Apply a policy using RabbitMQ CLI on the **test broker/vhost**; the example below uses the test broker's default `/` vhost:

```bash
rabbitmqctl set_policy lab-config "^lab\.config\." \
  '{"message-ttl":60000,"max-length":1000}' \
  --apply-to queues --priority 10
```

This policy sets a 60,000 ms TTL and a 1,000-message limit on queues starting with `lab.config.` where supported by queue type. Update the policy by calling `set_policy` with the same name and new definition:

```bash
rabbitmqctl set_policy lab-config "^lab\.config\." \
  '{"message-ttl":120000,"max-length":2000}' \
  --apply-to queues --priority 10
```

You do not need to delete/redeclare the queue to change **policy-derived effective parameters**, provided client-supplied `x-arguments` or operator policies do not dictate otherwise.

Inspect state:

```bash
rabbitmqctl list_policies

rabbitmqctl list_queues name durable auto_delete arguments policy operator_policy \
  --formatter=pretty_table
```

The `list_queues` command above shows declared arguments and the attached policy/operator policy names. To confirm **effective values**, also inspect policy details and, where appropriate, the Management API/UI or queue metrics/behavior. Never inspect only the queue's `arguments` map and conclude the policy did not apply.

### 9.1. Risks When Changing TTL and `max-length`

- Lowering TTL can cause waiting messages to become expired; they may be discarded or dead-lettered depending on config.
- Lowering `max-length`/`max-length-bytes` can cause the broker to evict messages or reject publishes depending on `overflow`, queue type, and feature support.
- Changing DLX or routing keys can send subsequent rejected/expired messages to a **different destination**.
- Applying a policy with an overly broad pattern can affect hundreds of unrelated queues.
- Policy updates are **runtime** configuration changes, not atomic transactions guaranteeing every node/queue updates in the same microsecond.

**Never use `.*` on a shared vhost** just to test whether a policy works. In this lesson, use only the `lab.config.` prefix assigned for testing.

## 10. Policies, Client `x-arguments`, and Operator Policies: Precedence Order

A queue can be influenced by three configuration sources:

1. **Client `x-arguments`** in `queue.declare` (e.g., `x-message-ttl`).
2. **User policy** set by operators/app admins by regex and priority.
3. **Operator policy** used as a resource-limit guardrail.

For standard AMQP 0-9-1 queues, the main rules are:

| Scenario | Result |
| --- | --- |
| Only user policy sets `message-ttl=60000` | Queue uses 60,000 ms TTL from policy |
| Client declared `x-message-ttl=120000` and user policy sets `message-ttl=60000` | **Client `x-argument` usually wins**; policy does not override 120,000 |
| Operator policy sets a 30,000 ms TTL cap | Effective value is **capped** per operator policy rules, typically the smaller value |
| Two user policies match with different priorities | The **one** highest-priority policy is selected; they are not merged |
| Two user policies match with equal priority | Selection can be non-deterministic; fix priorities to remove conflict |

**There is no rule that "every operator policy overrides every key with any value."** Operator policies support a specific set of parameters and merge according to parameter/queue type. For many numeric limits, the effective value is the **stricter** (typically smaller) one. RabbitMQ docs also note exceptions, such as stream parameters and quorum queue `overflow`; verify behavior for your exact queue type and version.

Example where policies typically do not behave as expected:

```java
// Hard-code TTL into the queue declaration.
Queue queue = QueueBuilder.durable("lab.config.hardcoded")
        .ttl(120_000)
        .build();
```

Subsequently adding policy `message-ttl=30000` does not change the client-declared TTL to 30,000 ms. Unless an operator policy or specific exception applies, the client's `x-message-ttl` beats the user policy.

**How to handle:** For tunable parameters that were hard-coded, plan a transition to policies. Do not simply delete `.ttl(...)` and redeploy against the same queue assuming every broker accepts the new redeclaration: the existing queue may still carry the old argument and fail equivalence checks. Inspect queue state, parameters, and version, choose migration/queue renaming if needed, and apply changes through the proper administrative channel.

## 11. Operator Policies and Safety Limits

Operator policies allow operations teams to enforce guardrails preventing applications from consuming excessive resources. Example on a test broker/vhost setting message count/TTL caps:

```bash
rabbitmqctl set_operator_policy lab-guard "^lab\.config\." \
  '{"max-length":500,"message-ttl":30000}' \
  --apply-to queues --priority 20
```

If client/user policies request TTL 60,000 ms and max-length 1,000, the operator policy can bound them to 30,000 ms / 500 messages under numeric limit rules. This illustrates the principle, not a recommendation to apply these specific numbers in production.

Understand that:

- Operator policies **do not change queue type** and add no ability to alter `durable`.
- Operator policies differ from user policies in scope, supported keys, and merge rules.
- Administrative policies applied with wrong patterns can cause data loss via TTL/overflow. Review them as data-impacting operational changes.
- After updating policies, watch queue metrics, dead-lettering, publisher confirms, returns, and alarms to verify real effects.

## 12. Default Queue Type Does Not Convert Old Queues

RabbitMQ supports **default queue type (DQT)** per vhost or broker configuration. When a client creates a new queue without sending `x-queue-type`, the broker selects the configured default type.

Example scenario:

```text
Day 1: Vhost default type = classic
  queue orders.jobs created -> classic

Day 15: Vhost default type changed to quorum
  existing queue orders.jobs -> STILL classic
  newly created queue orders.reports -> can be quorum
```

DQT **applies only when creating new queues**; it never converts existing queues. When upgrading apps and changing DQT:

- Audit clients declaring queues **without** an explicit type.
- Inspect the actual queue type on the broker.
- Never rely on `queue.declare` succeeding as proof that a running queue is quorum.
- Plan compatibility if the new queue type requires `durable=true` or differs functionally from classic queues.

With Spring AMQP applications, standardize one source deciding queue types per topology—either explicit declarations in apps or governed vhost DQT—so services do not accidentally create mismatched types across environments.

## 13. Changing via Migration: Creating New Resources and Shifting Traffic

For immutable attributes, the right answer is usually **creating a new queue or exchange**, not deleting the old queue and claiming the fix is done. A migration plan must address **queued messages, unacked deliveries, retries, ordering, duplicates, acknowledgements, and rollback**.

### 13.1. Classic → Quorum Scenario

Example:

- Old: `orders.jobs.v1` (classic).
- New: `orders.jobs.v2` (quorum).
- Stable exchange: `orders.events`.
- Producer routing key: `orders.created`.

```mermaid
flowchart LR
    P["Publisher"] --> X{{"orders.events"}}
    X -->|"old route"| Q1[("orders.jobs.v1 - classic")]
    X -.->|"cutover / new route"| Q2[("orders.jobs.v2 - quorum")]
    Q1 --> C1["Consumer v1 (drain)"]
    Q2 --> C2["Consumer v2"]
    C1 --> DB[("DB + processed_event(eventId)")]
    C2 --> DB
```

**Controlled rollout steps:**

1. **Inventory:** capture old queue definition, queue depth, unacked count, DLQ/TTL, policies, retry flows, consumer count, publisher bindings, and message schema.
2. **Choose a new name:** create `orders.jobs.v2` with `x-queue-type=quorum`, `durable=true`, and cluster-appropriate replication/availability. Quorum queues require suitable cluster sizing and config.
3. **Prepare consumer v2:** test on the new queue; verify schema, manual/auto ACK, retries, DLX, idempotency, and metrics. Do not shift traffic before it is ready.
4. **Execute cutover:** use routing/bindings or versioned producer config to **stop routing new messages to v1** and start sending them to v2. Plan timing carefully, because if both queues bind to the same routing key during overlap, **each queue receives a copy** of new messages.
5. **Drain v1:** keep consumer v1 running to drain ready/unacked messages, or use a message-moving tool like Shovel following a tested procedure. Never delete v1 while messages that must be kept remain.
6. **Protect against duplicates:** use a stable `eventId`, unique constraints/inbox, and idempotent handling so overlap/requeue/republish never causes duplicate side effects.
7. **Measure:** verify producer confirms, traffic arriving at the new queue, v1 backlog dropping to 0, consumer ACKs, DLQ, latency, and business metrics.
8. **Finalize:** delete v1 and legacy bindings/policies only after proving no needed data remains; retain rollback/backup plans during the cutover window.

**Do not blindly dual-bind every flow calling it a "message migration":** Fanout from an exchange to two queues creates **two new copies** of each publish during overlap. It does not "move" messages already sitting in v1. Only use dual-write/dual-bind when the business tolerates duplicates and idempotency is in place.

### 13.2. Direct → Topic Exchange Migration

To switch exchange `orders.events` from direct to topic:

1. Create `orders.events.v2` as a `TopicExchange`.
2. Create bindings with the new keys/patterns; verify `*`/`#` wildcards.
3. Move publishers to exchange v2 in a controlled rollout, watching unroutable returns and confirms.
4. Keep or migrate consumers on existing or new queues depending on topology; one queue can bind to both exchanges, provided you account for duplicates if publishers emit to both.
5. Retire the old exchange only once no producers target it and downstream is verified.

Bindings can change at runtime, yet still require coordinated rollout to avoid routing gaps.

### 13.3. Can You "Delete and Recreate with the Same Name"?

Technically, the broker allows deleting a queue and declaring a new queue with the **same name** and new attributes. However, deletion discards messages in the queue, disrupts consumers, and loses bindings that must be recreated. If the queue holds messages, this causes **direct data loss**.

Therefore, delete-and-recreate is viable only when the queue is **strictly experimental**, or already drained/backed up/migrated within an approved change window. Never use it on an active production queue without a migration plan.

## 14. Spring `RabbitAdmin` and Multi-Service Configuration Drift

Spring AMQP can auto-declare topology via `RabbitAdmin`. This is convenient when the whole system agrees on definitions, yet exposes **configuration drift** when multiple services declare the same queue differently.

Example:

```text
Service A:
  orders.jobs: durable=true, x-queue-type=classic

Service B (newly deployed):
  orders.jobs: durable=true, x-queue-type=quorum

Broker:
  already has orders.jobs=classic

Service B:
  RabbitAdmin re-declare -> 406 PRECONDITION_FAILED
```

On every reconnect, `RabbitAdmin` may re-run declarations from `Queue`, `Exchange`, and `Binding` beans, causing errors to **recur after an outage**. This is not self-healing sync—it is inconsistent definitions surfacing repeatedly.

### 14.1. Should You Enable `ignoreDeclarationExceptions`?

Spring provides `RabbitAdmin.setIgnoreDeclarationExceptions(true)` to log declaration errors and proceed with remaining declarables:

```java
import org.springframework.amqp.rabbit.core.RabbitAdmin;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;

RabbitAdmin admin = new RabbitAdmin(connectionFactory);
admin.setIgnoreDeclarationExceptions(true);
```

**Warning:** Enabling this flag **does not fix** the existing queue, does not turn classic into quorum, and does not verify topology correctness. It only changes how the app reacts to declaration errors. Where exact topology matters, ignoring errors masks configuration drift and leaves the app running against an unintended queue.

Maintain a single authoritative topology definition, prevent multiple services from altering attributes of existing queues, and detect drift prior to rollout. Use `DeclarationExceptionEvent` to emit metrics/alerts when Spring encounters declaration errors.

### 14.2. Distinguishing Declaration Errors from Consumer Errors

`missingQueuesFatal=false` on a listener container only adjusts behavior when a consumed queue does not exist; it **does not** resolve `PRECONDITION_FAILED` caused by an existing queue with mismatched properties.

Likewise, increasing connection recovery intervals, listener retries, lowering prefetch, or enabling publisher confirms does not alter immutable attributes. You must fix the definition or migrate the resource.

## 15. Production Configuration Change Workflow

Checklist to avoid errors when deploying code and policies:

| Phase | Questions to Answer |
| --- | --- |
| **Classify** | Is this property immutable or supported by runtime policy? |
| **Inventory** | What are the current name, vhost, queue type, `durable`/`exclusive`/`autoDelete`, arguments, policies, and bindings? |
| **Ownership** | Who declares the queue? App, IaC, Helm, operator, or broker team? |
| **Consistency** | Does code across all services declare identical definitions? |
| **Data impact** | Will changing TTL/length/DLX expire, dead-letter, or drop messages? |
| **Updatability** | Do hard-coded `x-arguments` or operator policies block a user policy from winning? |
| **Plan** | Update policy, change bindings, or create v2 + migrate? |
| **Test** | Reproduce on an isolated broker/vhost with representative topology and synthetic data |
| **Deploy** | Roll out in stages, monitoring confirms/returns, ready/unacked, DLQs, and errors |
| **Rollback** | Can the policy be reverted, or must queues/messages also be reconciled? |
| **Close change** | Verify v1 drained, downstream healthy, and no needed resources deleted |

**Rolling back a policy does not recover messages already expired by TTL or dropped by overflow.** Maintain backups or source replay capabilities if business rules forbid event loss.

Spring AMQP features such as `RabbitTemplate`, consumer acknowledgements, retries, dead-lettering, and publisher confirms provide reliability at other layers, yet **do not** replace migration procedures for immutable configurations.

## 16. Practical Incident Troubleshooting

| Symptom | Likely Cause | Action |
| --- | --- | --- |
| `406 PRECONDITION_FAILED` declaring queue | `durable`, `autoDelete`, arguments, or queue type differs from existing queue | Compare broker definition with code/IaC; do not delete queue immediately |
| `406` declaring exchange | Type/`durable`/`autoDelete`/arguments differ | Use exchange v2 and roll out bindings/publishers |
| `RESOURCE_LOCKED` | `exclusive` queue belongs to another connection | Use server-named/unique queue; inspect connection lifecycle |
| `ACCESS_REFUSED` | Missing `configure`/`read`/`write` permissions | Check user/vhost/permissions |
| User policy TTL has no effect | Hard-coded `x-message-ttl` or stricter operator policy | Check source/precedence and effective value |
| Policy does not match queue | Wrong vhost, pattern, `apply-to`, or priority | Run `list_policies`, check queue name/type |
| Changed DQT, queue still classic | DQT applies only to **newly created** queues | Create v2/migrate if quorum is needed |
| App boots, behaves wrongly | `ignoreDeclarationExceptions` hid config drift | Alert on declaration errors, verify topology |
| Repeated reconnects after deploy | `RabbitAdmin` redeclaration conflicts | Check for 406; fix definitions/migration |
| DLQ spikes after policy edit | New TTL/reject/DLX/routing key took effect | Inspect traffic, `x-death`, bindings, and rollback plan |
| Abnormal backlog after cutover | Publishers or consumers still on v1, or missing v2 binding | Check all replicas and queue depths |
| Duplicate processing | Dual-bind/dual-publish or redelivery during migration | Idempotency by `eventId` and measure duplicates |

**Do not mistake 406 errors for a broken broker.** The broker intentionally rejects declarations that violate the contract of an existing resource. Adding more retries without fixing definitions turns a static config error into an endless recovery loop.

## 17. Hands-On Practice on an Isolated Broker/Vhost

Perform only on a test RabbitMQ instance; never use queues with real user data or shared environments.

### Exercise A — Prove `queue.declare` Is Not `ALTER`

1. Create `lab.config.immutable.sample` as a durable queue using Spring `AmqpAdmin`.
2. Redeclare the same name with `durable=true`; verify success and no second queue.
3. Redeclare with `durable=false`; observe `PRECONDITION_FAILED`.
4. Verify the existing queue retains `durable=true` unchanged.
5. Clean up only that test queue when done.

**Criterion:** Distinguish equivalent from conflicting declarations.

### Exercise B — Runtime Policy Cannot Change Queue Type

1. Create a new classic queue `lab.config.orders.v1` with no hard-coded TTL.
2. Set policy `message-ttl=60000` for prefix `lab.config.`.
3. Update policy to 120,000 ms; observe it taking effect on the existing queue.
4. Try adding `queue-type=quorum` to the policy in test and verify the broker does not support changing type this way.
5. Verify the queue remains classic.

**Criterion:** TTL updates via policy; queue type does not change.

### Exercise C — Detect Precedence with Hard-Coded `x-argument`

1. Create `lab.config.hardcoded` with `x-message-ttl=120000`.
2. Set a user policy with `message-ttl=30000`.
3. Inspect the effective value and explain why client `x-arguments` generally win.
4. If your test environment allows operator policies, set a tighter TTL cap and observe the effect.
5. Clear test policies after the experiment.

**Criterion:** Explain how user policies and operator policies differ.

### Exercise D — Classic → Quorum via New Queue Name

1. Create classic queue `lab.config.tasks.v1` and quorum queue `lab.config.tasks.v2`.
2. Publish three events with stable `eventId`s into the test route.
3. Design a cutover/binding plan; simulate draining v1 while v2 takes new traffic.
4. Intentionally test dual-bind in the test broker and observe both queues receiving new copies.
5. Use idempotency to avoid duplicate side effects.
6. Clean up v1/v2 only after verifying queues are empty and no needed messages remain.

**Criterion:** Never treat dual-bind as "moving" messages already sitting in v1.

### Exercise E — Changing Exchange Type

1. Create direct exchange `lab.config.events.v1` and bind a queue with an exact key.
2. Create topic exchange `lab.config.events.v2` with binding `orders.*`.
3. Send keys `orders.created` and `orders.eu.created`; verify different routing behavior.
4. Describe the rollout sequence so publishers do not send to exchange v2 before bindings are ready.

**Criterion:** Create a new exchange instead of redeclaring the same name with another type.

### Exercise F — Test Spring AMQP Startup Under Topology Drift

1. On a test broker, create a queue using definition v1.
2. Configure an app `Queue` bean using definition v2 with **different attributes**.
3. Observe `RabbitAdmin`/`DeclarationExceptionEvent` or channel 406 logs.
4. Compare behavior with `ignoreDeclarationExceptions` enabled vs. disabled.
5. Document the proper fix and the risks of swallowing errors.

**Criterion:** Never treat "the application started" as proof that topology is valid.

## 18. Self-Check

1. When `queue.declare` sends the same name and matching properties, what does RabbitMQ do?
2. When `durable` mismatches, which error typically occurs and does it affect the queue or the channel?
3. Why doesn't changing `.withArgument("x-queue-type", "classic")` to `"quorum"` in a Spring bean convert an existing queue?
4. How do `x-max-priority` and `x-max-length` differ in mutability?
5. How do `autoDelete`, `exclusive`, and `durable` govern queue lifecycle?
6. Why can't a `direct` exchange become `topic` simply by redeclaring the same name?
7. How does updating bindings differ from updating queue properties?
8. When should TTL/queue length/DLX be set via policies instead of hard-coded `x-arguments`?
9. If a client sets `x-message-ttl=120000` and a user policy sets `message-ttl=60000`, which value typically wins?
10. Does an operator policy necessarily override every parameter with a larger value?
11. When two user policies match one queue, does RabbitMQ apply both or pick one? Based on what?
12. Does changing a vhost's DQT to quorum convert existing classic queues?
13. Why can't `RabbitAdmin.setIgnoreDeclarationExceptions(true)` be considered a fix for configuration drift?
14. Why shouldn't an existing queue be deleted immediately when switching from classic to quorum?
15. Does dual-binding queues v1 and v2 move old messages over to v2? What is its effect on new messages?
16. Can rolling back a TTL policy restore already-expired messages?
17. What should be measured to confirm a v1/v2 cutover succeeded?
18. If an error appears only after reconnect, which queue declaration sources will you inspect?

## References

- [RabbitMQ — Queues: Properties, Declaration and Property Equivalence](https://www.rabbitmq.com/docs/queues)
- [RabbitMQ — Policies and Operator Policies](https://www.rabbitmq.com/docs/policies)
- [RabbitMQ — Virtual Hosts and Default Queue Type](https://www.rabbitmq.com/docs/vhosts)
- [RabbitMQ — Classic Queues](https://www.rabbitmq.com/docs/classic-queues)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [RabbitMQ — Priority Queues](https://www.rabbitmq.com/docs/priority)
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx)
- [RabbitMQ — Exchanges](https://www.rabbitmq.com/docs/exchanges)
- [RabbitMQ — rabbitmqctl CLI Manual](https://www.rabbitmq.com/docs/man/rabbitmqctl.8)
- [Spring AMQP — Configuring the Broker and RabbitAdmin](https://docs.spring.io/spring-amqp/reference/amqp/broker-configuration.html)
- [RabbitMQ — Migration from Mirrored Classic Queues to Quorum Queues](https://www.rabbitmq.com/blog/2023/03/02/quorum-queues-migration)
